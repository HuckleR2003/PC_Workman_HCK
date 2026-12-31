"""core/net_ping.py - ping for the in-game overlay (2.0.0, 2026-12-07).

Only runs while someone asks for it: the overlay calls want() on every
refresh while its NET row shows ping; with no request for 20 s the thread
stops by itself. Nothing is pinged when ping is not in the overlay.

Windows' own IcmpSendEcho (iphlpapi), the same echo `ping` sends: no admin,
no console window, no subprocess. One small echo every 2 s to TARGET; the
packet carries 8 fixed bytes and nothing about the user or the PC.

    want()      -> keep (or start) measuring
    last_ms()   -> the last round trip in ms, or None (no answer / not running)

The echo leaves the PC, so it obeys the Network Access switch like every
other outbound call (2026-12-22): with the switch off want() starts nothing
and a running thread stops before its next echo.
"""
from __future__ import annotations

import socket
import sys
import threading
import time

TARGET = "1.1.1.1"
INTERVAL_S = 2.0
TIMEOUT_MS = 1000
IDLE_STOP_S = 20.0

_lock = threading.Lock()
_state = {"last": None, "ts": 0.0, "want": 0.0, "thread": None}


def _echo(addr: str, timeout_ms: int = TIMEOUT_MS):
    """One echo; round trip in ms or None. Never raises."""
    if not sys.platform.startswith("win"):
        return None
    try:
        import ctypes
        from ctypes import wintypes
        ip = int.from_bytes(socket.inet_aton(addr), "little")
        iph = ctypes.windll.iphlpapi
        iph.IcmpCreateFile.restype = wintypes.HANDLE
        iph.IcmpSendEcho.argtypes = [wintypes.HANDLE, wintypes.ULONG, ctypes.c_void_p, wintypes.WORD,
                                     ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD]
        iph.IcmpCloseHandle.argtypes = [wintypes.HANDLE]
        h = iph.IcmpCreateFile()
        if not h or h == wintypes.HANDLE(-1).value:
            return None
        try:
            data = ctypes.create_string_buffer(b"PCWping!", 8)
            reply = ctypes.create_string_buffer(256)
            n = iph.IcmpSendEcho(h, ip, data, 8, None, reply, ctypes.sizeof(reply), int(timeout_ms))
            if n <= 0:
                return None
            raw = reply.raw
            status = int.from_bytes(raw[4:8], "little")
            rtt = int.from_bytes(raw[8:12], "little")
            return float(rtt) if status == 0 else None
        finally:
            iph.IcmpCloseHandle(h)
    except Exception:
        return None


def _allowed() -> bool:
    """The master Network Access switch. Any doubt means no."""
    try:
        from core.network import network_allowed
        return bool(network_allowed())
    except Exception:
        return False


def _loop():
    while True:
        ok = _allowed()
        with _lock:
            if not ok or time.time() - _state["want"] > IDLE_STOP_S:
                _state["thread"] = None
                _state["last"] = None
                return
        ms = _echo(TARGET)
        with _lock:
            _state["last"], _state["ts"] = ms, time.time()
        time.sleep(INTERVAL_S)


def want() -> None:
    if not _allowed():
        return
    with _lock:
        _state["want"] = time.time()
        if _state["thread"] is None:
            t = threading.Thread(target=_loop, daemon=True, name="OverlayPing")
            _state["thread"] = t
            t.start()


def last_ms():
    with _lock:
        if _state["last"] is None or time.time() - _state["ts"] > 3 * INTERVAL_S + 2:
            return None
        return _state["last"]


def running() -> bool:
    with _lock:
        return _state["thread"] is not None
