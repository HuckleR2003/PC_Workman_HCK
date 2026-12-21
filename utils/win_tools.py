"""
utils/win_tools.py - Windows' tools by their full address (2026-12-12)
======================================================================
Given a short name ("sc"), Windows looks in the program's own folder first,
then in the current one. A file with the right name in the wrong place would
run instead, with our rights. So every command starts from here:

    subprocess.run([win_tool("sc"), "query", ...])

    win_tool(name)    full path of a tool from the short list below
    ps_quote(text)    text as ONE PowerShell string: file names may contain
                      quotes, also the typographic ones PowerShell accepts
    restart(admin)    start PC Workman again; the caller closes this copy

No shell=True anywhere: tests/test_win_tools.py fails when new code goes
around this file.
"""
from __future__ import annotations

import os
import subprocess
import sys

_SYSTEM32 = ("sc", "powercfg", "wevtutil", "ipconfig", "pnputil", "schtasks", "dism", "taskmgr",
             "dfrgui", "control", "nvidia-smi", "msinfo32", "msconfig")
_CONSOLES = ("devmgmt.msc", "services.msc", "taskschd.msc")        # for os.startfile
_CACHE: dict = {}


def _system_dir() -> str:
    """Asked from Windows, not from an environment variable anyone can set."""
    if "sys" not in _CACHE:
        path = ""
        try:
            import ctypes
            buf = ctypes.create_unicode_buffer(260)
            if ctypes.windll.kernel32.GetSystemDirectoryW(buf, 260):
                path = buf.value
        except Exception:
            pass
        _CACHE["sys"] = path or r"C:\Windows\System32"
    return _CACHE["sys"]


def win_tool(name: str) -> str:
    """Full path. The file may be missing (no NVIDIA card, no wmic): then
    starting it fails the same way as before. Unknown names raise."""
    if name in _CACHE:
        return _CACHE[name]
    sysdir = _system_dir()
    if name in _SYSTEM32:
        path = os.path.join(sysdir, name + ".exe")
        if name == "nvidia-smi" and not os.path.isfile(path):      # older drivers
            old = os.path.join(os.path.dirname(os.path.dirname(sysdir)), "Program Files",
                               "NVIDIA Corporation", "NVSMI", "nvidia-smi.exe")
            path = old if os.path.isfile(old) else path
    elif name == "powershell":
        path = os.path.join(sysdir, "WindowsPowerShell", "v1.0", "powershell.exe")
    elif name == "wmic":
        path = os.path.join(sysdir, "wbem", "WMIC.exe")
    elif name == "explorer":
        path = os.path.join(os.path.dirname(sysdir), "explorer.exe")
    elif name in _CONSOLES:
        path = os.path.join(sysdir, name)
    else:
        raise ValueError(f"not on the list of Windows tools: {name}")
    _CACHE[name] = path
    return path


def ps_quote(text: str) -> str:
    """'text' for PowerShell. It ends a string at ' and also at the curly
    quotes, so each of them is doubled; line breaks go away."""
    s = str(text).replace("\r", " ").replace("\n", " ")
    return "'" + "".join(c * 2 if c in "'\u2018\u2019\u201a\u201b" else c for c in s) + "'"


# ── starting PC Workman again ─────────────────────────────────────────────────
WAIT_FLAG = "--after"


def restart_command(extra=()) -> list:
    """Our own command line. The new copy waits for this one to end first
    (one running copy is allowed), see wait_for_previous()."""
    args, skip = [], False
    for a in sys.argv[1:]:
        if skip or a in (WAIT_FLAG, "--open"):         # each has one value after it
            skip = not skip
            continue
        args.append(a)
    base = [sys.executable] if getattr(sys, "frozen", False) else [sys.executable, os.path.abspath(sys.argv[0])]
    return base + args + list(extra) + [WAIT_FLAG, str(os.getpid())]


def restart(admin: bool = False, extra=()) -> bool:
    """True when the new copy was started (with admin: the user said yes to
    Windows' question). The caller closes this copy right after."""
    cmd = restart_command(extra)
    try:
        if admin:
            import ctypes
            f = ctypes.windll.shell32.ShellExecuteW
            f.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                          ctypes.c_wchar_p, ctypes.c_int]
            f.restype = ctypes.c_void_p
            return int(f(None, "runas", cmd[0], subprocess.list2cmdline(cmd[1:]), os.getcwd(), 1) or 0) > 32
        subprocess.Popen(cmd, cwd=os.getcwd(), close_fds=True,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return True
    except Exception:
        return False


def wait_for_previous(argv: list, timeout: float = 30.0) -> None:
    """At start, before the one-copy check: let the copy that started us end."""
    try:
        pid = int(argv[argv.index(WAIT_FLAG) + 1])
    except (ValueError, IndexError):
        return
    try:
        import psutil
        p = psutil.Process(pid)
        if p.create_time() <= psutil.Process().create_time():      # a reused number is not it
            p.wait(timeout=timeout)
    except Exception:
        pass
