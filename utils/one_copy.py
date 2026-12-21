"""utils.one_copy - one running PC Workman, and a second start that shows it
(2026-12-13).

Two copies would write the same history and fight over the same settings, so
the second one hands over and ends. What went wrong before:
  * a copy started "as administrator" hid its lock from a normal start
    (Windows answers "access denied", not "already exists"): two copies ran;
  * a normal copy may not raise the window of an administrator copy, so
    nothing seemed to happen. Now it asks, and the running copy shows itself;
  * a start right after closing met the lock of the copy still saving its data
    and gave up. Now it waits for that copy to end;
  * a copy on another Windows account was met with silence.
"""
from __future__ import annotations

import ctypes
import sys
import threading
import time

LOCK = "Global\\PC_Workman_HCK_SingleInstance"       # the same name since 1.8
SHOW = "Local\\PC_Workman_HCK_Show"
SHOWN = "Local\\PC_Workman_HCK_Shown"
WAIT_S = 20.0

_EXISTS, _DENIED = 183, 5
_SIGNAL_WAIT = 0x0002 | 0x00100000                   # EVENT_MODIFY_STATE | SYNCHRONIZE
# system and administrators: all; the person signed in: signal and wait
_SDDL = "D:(A;;GA;;;SY)(A;;GA;;;BA)(A;;0x100002;;;IU)"


class _SA(ctypes.Structure):
    _fields_ = [("n", ctypes.c_ulong), ("sd", ctypes.c_void_p), ("inherit", ctypes.c_int)]


def _k32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    for name, args, res in (
            ("CreateMutexW", [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p], ctypes.c_void_p),
            ("CreateEventW", [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p], ctypes.c_void_p),
            ("OpenEventW", [ctypes.c_ulong, ctypes.c_int, ctypes.c_wchar_p], ctypes.c_void_p),
            ("SetEvent", [ctypes.c_void_p], ctypes.c_int),
            ("CloseHandle", [ctypes.c_void_p], ctypes.c_int),
            ("WaitForSingleObject", [ctypes.c_void_p, ctypes.c_ulong], ctypes.c_ulong)):
        f = getattr(k, name)
        f.argtypes, f.restype = args, res
    return k


def take(name: str = LOCK):
    """The lock's handle (keep it), or None when another copy has it."""
    k = _k32()
    ctypes.set_last_error(0)
    h = k.CreateMutexW(None, 1, name)
    err = ctypes.get_last_error()
    if h and err != _EXISTS:
        return h
    if h:
        k.CloseHandle(h)                             # or we would keep it alive ourselves
        return None
    return None if err == _DENIED else True          # anything else: rather run than not


def _event(k, name: str):
    sd = ctypes.c_void_p()
    ctypes.windll.advapi32.ConvertStringSecurityDescriptorToSecurityDescriptorW(
        ctypes.c_wchar_p(_SDDL), 1, ctypes.byref(sd), None)
    sa = _SA(ctypes.sizeof(_SA), sd, 0)
    return k.CreateEventW(ctypes.byref(sa) if sd else None, 0, 0, name)


def listen(show, show_name: str = SHOW, shown_name: str = SHOWN) -> bool:
    """In the running copy: call show() each time another start asks for it.
    show() runs on this thread and must only queue work for the window."""
    try:
        k = _k32()
        ask, done = _event(k, show_name), _event(k, shown_name)
        if not ask or not done:
            return False
    except Exception:
        return False

    def loop():
        while k.WaitForSingleObject(ask, 0xFFFFFFFF) == 0:
            try:
                show()
                k.SetEvent(done)
            except Exception:
                pass
    threading.Thread(target=loop, daemon=True, name="one-copy").start()
    return True


def ask_to_show(wait_s: float = 3.0, show_name: str = SHOW, shown_name: str = SHOWN) -> str:
    """"shown", "silent" (it is there but did not answer) or "nobody" (no copy
    of this version listens in this Windows session)."""
    k = _k32()
    ask = k.OpenEventW(_SIGNAL_WAIT, 0, show_name)
    if not ask:
        return "nobody"
    done = k.OpenEventW(_SIGNAL_WAIT, 0, shown_name)
    try:
        try:
            ctypes.windll.user32.AllowSetForegroundWindow(0xFFFFFFFF)
        except Exception:
            pass
        k.SetEvent(ask)
        if done and k.WaitForSingleObject(done, int(wait_s * 1000)) == 0:
            return "shown"
        return "silent"
    finally:
        k.CloseHandle(ask)
        if done:
            k.CloseHandle(done)


def raise_older(prefix: str = "PC Workman HCK") -> bool:
    """A copy from before 2.0.0 does not listen: find its window by title."""
    found = []
    u = ctypes.windll.user32
    proto = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)

    def one(hwnd, _):
        buf = ctypes.create_unicode_buffer(120)
        u.GetWindowTextW(ctypes.c_void_p(hwnd), buf, 120)
        cls = ctypes.create_unicode_buffer(60)
        u.GetClassNameW(ctypes.c_void_p(hwnd), cls, 60)
        if buf.value.startswith(prefix) and cls.value.startswith("Tk"):
            found.append(hwnd)
        return 1
    u.EnumWindows(proto(one), None)
    for hwnd in found[:1]:
        u.ShowWindow(ctypes.c_void_p(hwnd), 9)
        u.SetForegroundWindow(ctypes.c_void_p(hwnd))
    return bool(found)


TEXT = {
    "busy": {"pl": "PC Workman już działa, ale nie odpowiada.\n\nZakończ go w Menedżerze zadań "
                   "i uruchom jeszcze raz.",
             "en": "PC Workman is already running, but it does not answer.\n\nEnd it in Task Manager "
                   "and start it again."},
    "elsewhere": {"pl": "PC Workman działa już na innym koncie Windows na tym komputerze.\n\n"
                        "Naraz może działać jedna kopia. Zamknij go tam (ikona przy zegarze, Wyjdź) "
                        "albo wyloguj tamto konto.",
                  "en": "PC Workman is already running on another Windows account on this PC.\n\n"
                        "One copy can run at a time. Close it there (the icon by the clock, Exit) "
                        "or sign that account out."},
}


def start(wait_s: float = WAIT_S, tell=None, take=take, ask=ask_to_show, older=raise_older,
          sleep=time.sleep, clock=time.monotonic):
    """The lock when this copy may run, None when it should end."""
    if sys.platform != "win32":
        return True
    try:
        end = clock() + wait_s
        answer = ""
        while True:
            h = take()
            if h is not None:
                return h
            answer = ask()
            if answer == "shown" or (answer == "nobody" and older()):
                return None
            if clock() >= end:
                break
            sleep(0.5)                               # it may be closing right now
        (tell or _tell)("busy" if answer == "silent" else "elsewhere")
        return None
    except Exception:
        return True


def _tell(which: str) -> None:
    lang = "en"
    try:
        from utils.i18n import get_lang
        lang = "pl" if str(get_lang()).startswith("pl") else "en"
    except Exception:
        pass
    ctypes.windll.user32.MessageBoxW(None, TEXT[which][lang], "PC Workman HCK", 0x40 | 0x10000)
