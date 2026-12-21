"""core/gpu_limits.py - what the graphics card itself allows (2026-12-18).

The numbers behind the sliders of MSI Afterburner, read from the driver with
nvidia-smi (read-only, no administrator): the power limit now, its factory
value and the range it can be moved in, the highest clocks, and the three
temperatures the card reacts to. NVIDIA only; other cards give {}.

    read() -> {"power", "power_default", "power_min", "power_max", "clk_max", "mem_max",
               "t_target", "t_slow", "t_off"}   missing values are left out
Blocking (about 0.1 s), kept for ten minutes: call it off the UI thread.
"""
from __future__ import annotations

import re
import subprocess
import threading
import time

_FIELDS = (("power", "power.limit"), ("power_default", "power.default_limit"), ("power_min", "power.min_limit"),
           ("power_max", "power.max_limit"), ("clk_max", "clocks.max.gr"), ("mem_max", "clocks.max.mem"))
_TEMPS = (("t_target", r"GPU Target Temperature[^:]*"), ("t_slow", r"GPU Slowdown Temp"), ("t_off", r"GPU Shutdown Temp"))
KEEP_S = 600
_lock = threading.Lock()
_kept: dict = {"ts": 0.0, "v": None}


def parse_row(text: str) -> dict:
    out = {}
    cells = [c.strip() for c in (text or "").strip().splitlines()[0].split(",")] if (text or "").strip() else []
    for (key, _), cell in zip(_FIELDS, cells):
        try:
            v = float(cell)
        except ValueError:
            continue                    # "[N/A]": laptops often keep the limit to themselves
        if v > 0:
            out[key] = v
    return out


def parse_temps(text: str) -> dict:
    out = {}
    for key, rx in _TEMPS:
        m = re.search(rx + r"\s*:\s*(\d+)\s*C", text or "")
        if m:
            out[key] = float(m.group(1))
    return out


def _run(*args) -> str:
    from utils.win_tools import win_tool
    r = subprocess.run([win_tool("nvidia-smi"), *args], capture_output=True, text=True, errors="replace", timeout=4,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return r.stdout if r.returncode == 0 else ""


def read() -> dict:
    with _lock:
        if _kept["v"] is not None and time.time() - _kept["ts"] < KEEP_S:
            return dict(_kept["v"])
        out = {}
        try:
            out = parse_row(_run("--query-gpu=" + ",".join(f for _, f in _FIELDS), "--format=csv,noheader,nounits"))
            if out:
                out.update(parse_temps(_run("-q", "-d", "TEMPERATURE")))
        except Exception:
            pass
        _kept.update(ts=time.time(), v=out)
        return dict(out)


def forget() -> None:
    _kept.update(ts=0.0, v=None)
