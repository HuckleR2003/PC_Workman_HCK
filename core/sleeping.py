"""core.sleeping - sleeping apps, always visible (2.1.0, B10).

The biggest complaint about other tools' "sleep" features is an app that fell
asleep without the person knowing and will not wake. PC Workman puts apps to
sleep in two places: Sleeping apps (core.hibernation_manager, chosen by the
person) and TURBO's idle-process pause (core.turbo_manager.turbo_processes).
This module is the one view over both:

    count(), rows()              who sleeps now, since when, by what
    wake(pid), wake_all()        through the owner, so the change journal and
                                 the activity log record it as before
    never(pid)                   wake it and put it on the never-touch list
                                 (the same list both places already respect)
    watch_foreground()           a click on a frozen app's window wakes it

Honest line, said wherever the list is shown: sleeping saves processor time
and battery, not RAM. Windows takes the memory back only when it needs it.
"""
from __future__ import annotations

import threading
import time

_watch = {"on": False}


def _hib():
    try:
        from core.hibernation_manager import hibernation_manager
        return hibernation_manager
    except Exception:
        return None


def _turbo():
    try:
        from core.turbo_manager import turbo_processes
        return turbo_processes
    except Exception:
        return None


def rows() -> list:
    """[{pid, name, exe, by: 'sleep'|'turbo', frozen: bool, minutes}] newest first."""
    out = []
    hib = _hib()
    if hib is not None:
        try:
            for r in hib.get_sleeping():
                out.append({"pid": r["pid"], "name": r.get("name") or "?", "exe": r.get("exe") or "",
                            "by": "sleep", "frozen": r.get("behavior") == "freeze",
                            "minutes": int(r.get("sleep_min") or 0)})
        except Exception:
            pass
    tp = _turbo()
    if tp is not None:
        try:
            for r in tp.suspended_list:
                if any(x["pid"] == r["pid"] for x in out):
                    continue
                out.append({"pid": r["pid"], "name": r.get("name") or "?", "exe": "",
                            "by": "turbo", "frozen": r.get("mode", "pause") == "pause",
                            "minutes": int(r.get("idle_seconds", 0)) // 60})
        except Exception:
            pass
    out.sort(key=lambda r: r["minutes"])
    return out


def count() -> int:
    return len(rows())


def wake(pid: int, how: str = "user") -> bool:
    hib, tp = _hib(), _turbo()
    try:
        if hib is not None and hib.is_sleeping(pid):
            return bool(hib.wake_app(pid, how=how))
    except Exception:
        pass
    try:
        if tp is not None and any(r["pid"] == pid for r in tp.suspended_list):
            return bool(tp.resume(pid, how=how))
    except Exception:
        pass
    return False


def wake_all(how: str = "user") -> int:
    n = 0
    hib, tp = _hib(), _turbo()
    try:
        if hib is not None:
            n += int(hib.wake_all(how=how) or 0)
    except Exception:
        pass
    try:
        if tp is not None:
            n += int(tp.resume_all(how=how) or 0)
    except Exception:
        pass
    return n


def never(pid: int, name: str = "", exe: str = "") -> bool:
    """Wake it and never put it to sleep again (both places read this list)."""
    row = next((r for r in rows() if r["pid"] == pid), None)
    key = exe or (row or {}).get("exe") or name or (row or {}).get("name") or ""
    if not key and pid:
        try:
            import psutil
            key = psutil.Process(pid).exe() or psutil.Process(pid).name()
        except Exception:
            key = ""
    hib = _hib()
    if hib is None or not key:
        return False
    try:
        hib.add_ignored(key)
    except Exception:
        return False
    wake(pid, how="user")
    return True


def is_never(exe_or_name: str) -> bool:
    hib = _hib()
    try:
        return bool(hib is not None and hib.is_ignored(exe_or_name))
    except Exception:
        return False


def honest_line(lang: str = "en") -> str:
    if lang == "pl":
        return ("Uśpienie oszczędza procesor i baterię, a nie RAM. Windows zabiera pamięć "
                "z powrotem dopiero, kiedy jej potrzebuje.")
    return ("Sleeping saves processor time and battery, not RAM. Windows takes the memory "
            "back only when it needs it.")


def badge(n: int, lang: str = "en") -> str:
    if n <= 0:
        return ""
    if lang == "pl":
        word = "program śpi" if n == 1 else ("programy śpią" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14
                                             else "programów śpi")
        return f"{n} {word}"
    return f"{n} app sleeping" if n == 1 else f"{n} apps sleeping"


# ---- wake on a click in the window ------------------------------------------

def _foreground_pid() -> int:
    try:
        import ctypes
        from ctypes import wintypes
        u = ctypes.windll.user32
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return 0
        pid = wintypes.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return int(pid.value)
    except Exception:
        return 0


def check_foreground(fg_pid: int | None = None) -> int:
    """Wake the frozen app whose window just came to the front. Returns its pid or 0."""
    pid = _foreground_pid() if fg_pid is None else fg_pid
    if not pid:
        return 0
    for r in rows():
        if r["pid"] == pid and r["frozen"]:
            return pid if wake(pid, how="window") else 0
    return 0


def watch_foreground(period: float = 0.5) -> None:
    """Start once: a light thread that wakes a frozen app clicked by the person.
    It only looks while something is frozen."""
    if _watch["on"]:
        return
    _watch["on"] = True

    def loop():
        while _watch["on"]:
            try:
                if any(r["frozen"] for r in rows()):
                    check_foreground()
                    time.sleep(period)
                else:
                    time.sleep(2.0)
            except Exception:
                time.sleep(2.0)
    threading.Thread(target=loop, daemon=True, name="sleep-wake-on-click").start()


def stop_watch() -> None:
    _watch["on"] = False
