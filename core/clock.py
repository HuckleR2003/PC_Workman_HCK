"""core.clock - sleep, a changed clock and the history (2026-12-13).

Two things look the same from inside a loop that samples every second: the PC
slept, or somebody moved the clock (a dead board battery, Windows correcting
the time, a manual change). They need different answers:

  step(wall, ticks)      "sleep", "clock" or "" for one turn of a loop.
                         GetTickCount64 counts sleep and ignores the clock.
  since(then, now)       seconds since a remembered moment; a moment from the
                         future (the clock went back) counts as long ago, so a
                         "not again for an hour" never becomes "never again"
  safe_to_prune(now)     may old history be deleted by this clock? With a wrong
                         date far ahead, everything looks old. A jump from the
                         last remembered row waits until the program has run for
                         half an hour on the same clock: Windows corrects the
                         time within minutes of getting online.
  day_start(ts, shift)   local midnight, also on the days with 23 and 25 hours
"""
from __future__ import annotations

import datetime as _dt
import time

GAP_S = 120                  # a loop that samples every second was away
MOVED_S = 60                 # wall clock and ticks disagree by this much
JUMP_S = 45 * 86400          # no history for so long: is the date right?
STEADY_S = 1800

_newest: float | None = None
_steady_from = time.monotonic()


def ticks() -> float:
    """Seconds since Windows started, sleep included, whatever the clock says."""
    try:
        import ctypes
        f = ctypes.windll.kernel32.GetTickCount64
        f.restype = ctypes.c_ulonglong
        return f() / 1000.0
    except Exception:
        return time.monotonic()


def step(wall: float, tick: float) -> str:
    if abs(wall - tick) > MOVED_S:
        moved()
        return "clock"
    return "sleep" if tick > GAP_S else ""


def moved() -> None:
    global _steady_from
    _steady_from = time.monotonic()


def since(then: float, now: float | None = None) -> float:
    now = time.time() if now is None else now
    return float("inf") if then > now + MOVED_S else now - then


def note_newest(ts) -> None:
    """The newest row a database had when the program started."""
    global _newest
    if ts and (_newest is None or ts > _newest):
        _newest = float(ts)


def safe_to_prune(now: float | None = None) -> bool:
    now = time.time() if now is None else now
    if _newest is None or now - _newest < JUMP_S:
        return True
    return time.monotonic() - _steady_from >= STEADY_S


def day_start(ts: float | None = None, shift: int = 0) -> float:
    d = _dt.datetime.fromtimestamp(time.time() if ts is None else ts).date()
    d += _dt.timedelta(days=shift)
    return _dt.datetime(d.year, d.month, d.day).timestamp()
