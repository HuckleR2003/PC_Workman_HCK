"""
utils/process_table.py - every process in one question (2026-12-12)

psutil asks Windows about each process on its own, and for the ones an
ordinary user may not open it reads the whole system table again, every time.
With 230 processes, once a second, that was a quarter of a processor core in
the background. Windows hands out the same table in one call.

    read()  -> {pid: (name, created, cpu_seconds, rss_bytes)} or None when it
               cannot be read (32-bit, not Windows): use psutil then
    read_threads(pid) -> (name, {thread id: (created, cpu_seconds)}), from the
               same table, so the process itself is not opened
    Load()  -> .look() every so often: what each process did since the last one
"""
from __future__ import annotations

import ctypes
import struct
import sys
import time

_SYSTEM_PROCESS_INFORMATION = 5
_TOO_SMALL = 0xC0000004
_size = 512 * 1024                        # grows when Windows asks for more


def read():
    return _ask(_parse)


def read_threads(pid: int) -> tuple:
    """("", {}) when the process is gone or the table cannot be read."""
    return _ask(lambda raw, base: _threads(raw, base, pid)) or ("", {})


def _ask(parse):
    global _size
    if sys.platform != "win32" or ctypes.sizeof(ctypes.c_void_p) != 8:
        return None
    try:
        ask = ctypes.WinDLL("ntdll").NtQuerySystemInformation
        ask.argtypes = [ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
        ask.restype = ctypes.c_long
        need = ctypes.c_ulong()
        for _ in range(6):
            buf = ctypes.create_string_buffer(_size)
            status = ask(_SYSTEM_PROCESS_INFORMATION, buf, _size, ctypes.byref(need)) & 0xFFFFFFFF
            if status != _TOO_SMALL:
                break
            _size = max(_size * 2, need.value + 64 * 1024)
        if status != 0:
            return None
        return parse(buf.raw[:need.value or _size], ctypes.addressof(buf))
    except Exception:
        return None


class Load:
    """The load of a process is its processor time since the previous look;
    one seen for the first time has none yet, as in psutil. Keep one Load for
    each place that asks, or they would cut each other's time short."""

    def __init__(self):
        self._at, self._old = 0.0, {}

    def look(self):
        """[(pid, name, percent of one core, ram in MB)], or None: use psutil."""
        now, table = time.perf_counter(), read()
        if not table:
            return None
        took, old = max(now - self._at, 0.001), self._old
        self._at, self._old = now, table
        out = []
        for pid, (name, created, cpu_s, rss) in table.items():
            if pid == 0:                       # the idle process is not a program
                continue
            was = old.get(pid)                 # same number, other start time: another program
            load = (cpu_s - was[2]) / took * 100.0 if was and was[1] == created else 0.0
            out.append((pid, name.strip(), max(load, 0.0), rss / 1048576))
        return out


def _threads(raw: bytes, base: int, pid: int) -> tuple:
    """SYSTEM_THREAD_INFORMATION: 80 bytes each, right after the 256 of the
    process they belong to (64-bit layout)."""
    at = 0
    while True:
        step, count = struct.unpack_from("<II", raw, at)
        if struct.unpack_from("<Q", raw, at + 80)[0] == pid:
            length, name_at = struct.unpack_from("<H6xQ", raw, at + 56)
            i = name_at - base
            name = raw[i:i + length].decode("utf-16-le", "replace") if length and name_at else ""
            out = {}
            for k in range(count):
                kernel, user, born = struct.unpack_from("<qqq", raw, at + 256 + 80 * k)
                tid = struct.unpack_from("<Q", raw, at + 256 + 80 * k + 48)[0]
                out[tid] = (born, (kernel + user) / 1e7)
            return name, out
        if not step:
            return "", {}
        at += step


def _parse(raw: bytes, base: int) -> dict:
    """SYSTEM_PROCESS_INFORMATION, 64-bit layout."""
    out, at = {}, 0
    while True:
        step = struct.unpack_from("<I", raw, at)[0]
        created, user, kernel = struct.unpack_from("<qqq", raw, at + 32)
        length, name_at = struct.unpack_from("<H6xQ", raw, at + 56)
        pid = struct.unpack_from("<Q", raw, at + 80)[0]
        rss = struct.unpack_from("<Q", raw, at + 144)[0]
        name = ""
        if length and name_at:
            i = name_at - base
            name = raw[i:i + length].decode("utf-16-le", "replace")
            if name == "Memory Compression":       # the name Task Manager and psutil use
                name = "MemCompression"
        out[pid] = (name, created, (user + kernel) / 1e7, rss)
        if not step:
            return out
        at += step
