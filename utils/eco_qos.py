"""
utils/eco_qos.py - Windows' own way to slow a program down (2026-12-12)

EcoQoS ("efficiency mode" in Task Manager) asks Windows to run a process on
less power: slower cores, lower clocks. The program keeps working, so nothing
that talks to it hangs, which a full pause cannot promise.

    state(pid)            (control, state) of the execution-speed setting, or None
    slow_down(pid)        turn it on; False when Windows refused
    restore(pid, before)  put back what state() returned (None = Windows decides)

https://learn.microsoft.com/windows/win32/api/processthreadsapi/ns-processthreadsapi-process_power_throttling_state
"""
from __future__ import annotations

import ctypes

_PROCESS_POWER_THROTTLING = 4            # PROCESS_INFORMATION_CLASS
_EXECUTION_SPEED = 0x1
_SET_INFORMATION = 0x0200
_QUERY_LIMITED = 0x1000


class _State(ctypes.Structure):
    _fields_ = [("Version", ctypes.c_ulong), ("ControlMask", ctypes.c_ulong),
                ("StateMask", ctypes.c_ulong)]


def _k32():
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.OpenProcess.argtypes = [ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
    k.CloseHandle.argtypes = [ctypes.c_void_p]
    for f in (k.SetProcessInformation, k.GetProcessInformation):
        f.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong]
        f.restype = ctypes.c_int
    return k


def _call(pid: int, access: int, fn):
    try:
        k = _k32()
        h = k.OpenProcess(access, 0, int(pid))
        if not h:
            return None
        try:
            return fn(k, h)
        finally:
            k.CloseHandle(h)
    except Exception:
        return None


def state(pid: int):
    def _get(k, h):
        s = _State(1, 0, 0)
        if not k.GetProcessInformation(h, _PROCESS_POWER_THROTTLING, ctypes.byref(s), ctypes.sizeof(s)):
            return None
        return [s.ControlMask & _EXECUTION_SPEED, s.StateMask & _EXECUTION_SPEED]
    return _call(pid, _QUERY_LIMITED, _get)


def _set(pid: int, control: int, value: int) -> bool:
    def _do(k, h):
        s = _State(1, control, value)
        return bool(k.SetProcessInformation(h, _PROCESS_POWER_THROTTLING, ctypes.byref(s), ctypes.sizeof(s)))
    return bool(_call(pid, _SET_INFORMATION, _do))


def slow_down(pid: int) -> bool:
    return _set(pid, _EXECUTION_SPEED, _EXECUTION_SPEED)


def restore(pid: int, before) -> bool:
    control, value = (before or [0, 0])[:2] if isinstance(before, (list, tuple)) and len(before) >= 2 else (0, 0)
    return _set(pid, control, value)
