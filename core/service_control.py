"""
core/service_control.py - starting a service, and being sure of it (2026-12-21)
===============================================================================
Asked to start a service that is still stopping, Windows answers "already
running" and then finishes stopping it. An UNDO clicked a second after the
change read that answer as success, and the service stayed off.

    start(name, run)   run() sends "sc start" and returns the exit code; this
                       waits out a stop in progress, checks that the service
                       really runs and asks once more when it does not
    start(..., hurry)  the program is closing: one try and at most HURRY_S, a
                       service still stopping is left to the next start
    state(name)        running | stopped | start_pending | stop_pending | ...
                       or "" when Windows does not answer
"""
from __future__ import annotations

import time

ALREADY_RUNNING = 1056
WAIT_S = 20.0
HURRY_S = 2.0
STILL_STOPPING = 1061             # Windows' own code: it cannot take commands now
_STEP_S = 0.2


def state(name: str) -> str:
    try:
        import psutil
        return str(psutil.win_service_get(name).status() or "")
    except Exception:
        return ""


def _while(name: str, busy: str, seconds: float) -> str:
    """Wait while the service is in the state *busy*; the state after that."""
    end = time.monotonic() + seconds
    now = state(name)
    while now == busy and time.monotonic() < end:
        time.sleep(_STEP_S)
        now = state(name)
    return now


def start(name: str, run, hurry: bool = False) -> int:
    """The exit code of the last "sc start": 0 or 1056 mean it is started."""
    if hurry:
        return STILL_STOPPING if _while(name, "stop_pending", HURRY_S) == "stop_pending" else run()
    code = 0
    for _try in range(2):
        _while(name, "stop_pending", WAIT_S)
        code = run()
        if code not in (0, ALREADY_RUNNING):
            return code
        if _while(name, "start_pending", WAIT_S) not in ("stopped", "stop_pending"):
            return code
    # started twice and stopped by itself: Windows has nothing for it to do
    return code
