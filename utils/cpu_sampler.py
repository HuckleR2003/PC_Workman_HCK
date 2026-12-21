"""utils.cpu_sampler - CPU load with a measuring window per caller (2026-11-21).

psutil.cpu_percent(interval=None) keeps ONE "last sample" for the whole
process. Four modules called it (the dashboard monitor, the live collector,
hardware_sensors and the DeepMonitor table), and every call reset the window
for the others: whoever asked a moment after someone else measured over a few
milliseconds and got 0.0 % or noise. That is why DeepMonitor showed 0.0 % on
every core while RAM updated fine.

Here each caller passes its own key and gets its own window. Only
core/monitor.py still uses psutil's shared one, so nobody shares it.

    percent(key, percpu=False, min_interval=0.5) -> float | [float]

A call sooner than `min_interval` after the previous one for the same key
returns the previous value instead of measuring a sliver of time.
"""
from __future__ import annotations

import threading
import time

_lock = threading.Lock()
_state: dict = {}          # (key, percpu) -> (monotonic ts, times, value)


def _busy_total(t) -> tuple:
    """(busy, total) seconds from one psutil cpu_times tuple, the way psutil
    computes it: total of all fields, busy = total - idle (and iowait)."""
    total = float(sum(t))
    idle = float(getattr(t, "idle", 0.0)) + float(getattr(t, "iowait", 0.0))
    return total - idle, total


def _pct(a, b) -> float:
    b0, t0 = _busy_total(a)
    b1, t1 = _busy_total(b)
    dt = t1 - t0
    if dt <= 0:
        return 0.0
    return round(max(0.0, min(100.0, 100.0 * (b1 - b0) / dt)), 1)


def percent(key: str, percpu: bool = False, min_interval: float = 0.5):
    import psutil
    now = time.monotonic()
    k = (key, bool(percpu))
    with _lock:
        prev = _state.get(k)
        if prev is not None and now - prev[0] < min_interval:
            return list(prev[2]) if percpu else prev[2]
    if prev is None:
        # first call: measure a short window instead of returning 0.0. The
        # 0.1 s wait is outside the lock (2.0.0): inside it, every other
        # caller, the UI thread included, waited for this one.
        prev_times = psutil.cpu_times(percpu=percpu)
        time.sleep(0.1)
    else:
        prev_times = prev[1]
    times = psutil.cpu_times(percpu=percpu)
    now = time.monotonic()
    if percpu:
        value = [_pct(a, b) for a, b in zip(prev_times, times)]
    else:
        value = _pct(prev_times, times)
    with _lock:
        _state[k] = (now, times, value)
    return list(value) if percpu else value


def reset() -> None:
    """Forget every window (tests)."""
    with _lock:
        _state.clear()
