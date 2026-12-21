"""core/bench_state.py - "a benchmark is running" (2.0.0, 2026-12-19).

A benchmark loads the PC on purpose. Those minutes must not teach PC Workman
what is normal here, and nobody wants an alert about a load they started
themselves. Whoever learns or warns asks this small module first.

    begin() / end()        core/benchmark.py
    active(now)            running, or ended less than COOL_S ago
    spans()                [(start, end or None)] of the last runs, for learning
                           that reads its minutes later (core/thermal_baseline.py)
"""
from __future__ import annotations

import os
import threading
import time

COOL_S = 90                 # the parts are still warm, the averages still high
KEEP = 60
LONGEST_S = 1500            # a run cut short by a power failure never ends by itself

_lock = threading.Lock()
_spans = None


def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "bench_spans.json")


def _all() -> list:
    global _spans
    if _spans is None:
        from utils.prefs_io import load_json
        got = load_json(_path(), [])
        _spans = [[float(a), float(b) if b is not None else float(a) + LONGEST_S] for a, b in got] if isinstance(got, list) else []
    return _spans


def _save() -> None:
    from utils.prefs_io import save_json
    try:
        os.makedirs(os.path.dirname(_path()), exist_ok=True)
        save_json(_path(), _spans[-KEEP:])
    except OSError:
        pass


def begin(now: float | None = None) -> None:
    with _lock:
        _all().append([time.time() if now is None else now, None])
        _save()


def end(now: float | None = None) -> None:
    with _lock:
        for s in _all():
            if s[1] is None:
                s[1] = (time.time() if now is None else now) + COOL_S
        _save()


def spans() -> list:
    try:
        with _lock:
            return [tuple(s) for s in _all()]
    except Exception:
        return []


def active(now: float | None = None) -> bool:
    now = time.time() if now is None else now
    return any(a <= now and (b is None or now <= b) for a, b in spans()[-3:])
