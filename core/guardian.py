"""
core/guardian.py - wakes paused apps if PC Workman disappears (2026-12-12)
=========================================================================
"The next start fixes it" assumes there is a next start. Until it comes, an
app we paused would stay paused. So while at least one app is paused, a second
tiny process waits next to PC Workman. It does one thing:

    PC Workman ended -> read core/change_journal.py -> wake what it left paused
    or slowed down -> exit

It has no window, no network, no settings, and it writes nothing: the entries
stay for the next start, which clears them (waking twice does no harm).
PC Workman ends it as soon as nothing is paused any more.

    ensure()       called right before an app is paused
    release()      called after an app was woken; ends the process when no
                   paused app is left
    main(argv)     the process itself: startup.py --guardian <pid> <created>

ensure() does nothing until startup.py sets `enabled`, so tests and scripts
never start a process by accident.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading

FLAG = "--guardian"
enabled = False
_lock = threading.Lock()
_proc = None


def command(pid: int, created: float) -> list:
    args = [FLAG, str(pid), repr(float(created))]
    if getattr(sys, "frozen", False):
        return [sys.executable] + args
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [sys.executable, os.path.join(root, "startup.py")] + args


def spawn(pid: int, created: float):
    """Start the waiting process. None when it could not be started."""
    env = dict(os.environ)
    # the same data folder as ours, and a process of its own for PyInstaller
    from utils.paths import APP_DIR
    env["PCW_APP_DIR"] = APP_DIR
    env["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    no_window, breakaway = 0x08000000, 0x01000000
    for flags in (no_window | breakaway, no_window):     # some jobs do not allow leaving
        try:
            return subprocess.Popen(command(pid, created), env=env, creationflags=flags, close_fds=True,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL)
        except OSError:
            continue
    return None


def ensure() -> bool:
    global _proc
    if not enabled:
        return False
    with _lock:
        if _proc is not None and _proc.poll() is None:
            return True
        try:
            import psutil
            _proc = spawn(os.getpid(), psutil.Process().create_time())
        except Exception:
            _proc = None
        return _proc is not None


def release() -> None:
    """Nothing is paused any more: the waiting process can go."""
    global _proc
    with _lock:
        if _proc is None:
            return
        from core.change_journal import entries
        if any(e["before"].get("behavior") == "freeze" for e in entries("process")):
            return
        try:
            _proc.kill()
            _proc.wait(timeout=2)
        except Exception:
            pass
        _proc = None


# ── the waiting process ───────────────────────────────────────────────────────
def wait_for_end(pid: int, created: float) -> None:
    """Return when the process with this number AND start time is gone."""
    import psutil
    try:
        proc = psutil.Process(pid)
        if abs(proc.create_time() - created) < 2.0:
            proc.wait()                      # waits on the Windows handle, no polling
    except Exception:
        pass


def wake_after(pid: int) -> int:
    from core import change_journal as journal
    return sum(journal.wake(e) for e in journal.entries("process")
               if int((e.get("owner") or {}).get("pid") or 0) == pid)


def main(argv: list) -> int:
    try:
        i = argv.index(FLAG)
        pid, created = int(argv[i + 1]), float(argv[i + 2])
    except (ValueError, IndexError):
        return 2
    wait_for_end(pid, created)
    wake_after(pid)
    return 0
