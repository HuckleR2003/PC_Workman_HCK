"""core.gpu_engine_load - GPU load on any GPU, from Windows' own counters (2026-11-28).

GPU load came only from nvidia-smi (GPUtil, live_collector). On AMD and
Intel graphics it read 0 %, so "gaming" was never learned there and every
GPU chart sat flat: about half the PCs out there.

Windows 10 1709+ keeps "GPU Engine" performance counters for every GPU
(WDDM 2.x drivers), the ones Task Manager uses. One instance per process
and engine, named like
    pid_1234_luid_0x00000000_0x0000D1B2_phys_0_eng_0_engtype_3D
Task Manager's GPU figure is: per adapter and engine type, the sum over
processes; the busiest engine type wins. The same here.

Reading counters changes nothing on the PC. The counter is a rate, so the
first read after opening returns None; instances come and go with
processes, so the list is expanded again every few seconds.
"""
from __future__ import annotations

import re
import threading
import time
from typing import Dict, Optional

_PATH = r"\GPU Engine(*)\Utilization Percentage"
_REEXPAND_S = 10.0
_RX = re.compile(r"luid_(0x[0-9a-f]+_0x[0-9a-f]+).*engtype_(\w+)", re.I)


def busiest(values: Dict[str, float]) -> Optional[float]:
    """Instance name -> % : Task Manager's figure (0..100), None if empty."""
    per: Dict[tuple, float] = {}
    for name, v in values.items():
        m = _RX.search(name or "")
        if not m or v is None or v < 0:
            continue
        key = (m.group(1).lower(), m.group(2).lower())
        per[key] = per.get(key, 0.0) + float(v)
    if not per:
        return None
    return round(min(100.0, max(per.values())), 1)


class GpuEngineLoad:

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._query = None
        self._counters: Dict[str, object] = {}
        self._expanded = 0.0
        self._primed = False
        self._broken = False

    def _open(self) -> bool:
        import win32pdh  # pywin32
        if self._query is None:
            self._query = win32pdh.OpenQuery()
        if time.time() - self._expanded < _REEXPAND_S and self._counters:
            return True
        paths = win32pdh.ExpandCounterPath(_PATH)
        wanted = set(paths)
        for p in list(self._counters):
            if p not in wanted:
                try:
                    win32pdh.RemoveCounter(self._counters.pop(p))
                except Exception:
                    self._counters.pop(p, None)
        for p in paths:
            if p not in self._counters:
                try:
                    self._counters[p] = win32pdh.AddCounter(self._query, p)
                    self._primed = False
                except Exception:
                    pass
        self._expanded = time.time()
        return bool(self._counters)

    def read(self) -> Optional[float]:
        """GPU load in % (0..100), or None (not Windows, no counters, first read)."""
        if self._broken:
            return None
        with self._lock:
            try:
                import win32pdh
                if not self._open():
                    return None
                win32pdh.CollectQueryData(self._query)
                if not self._primed:
                    self._primed = True
                    return None
                vals = {}
                for p, h in list(self._counters.items()):
                    try:
                        _t, v = win32pdh.GetFormattedCounterValue(h, win32pdh.PDH_FMT_DOUBLE)
                        vals[p] = v
                    except Exception:
                        continue    # the process ended since the last expand
                return busiest(vals)
            except ImportError:
                self._broken = True
                return None
            except Exception:
                return None


gpu_engine_load = GpuEngineLoad()
