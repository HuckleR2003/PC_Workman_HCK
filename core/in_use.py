"""
core/in_use.py - is someone using this program right now? (2026-12-12)
=====================================================================
Asked before PC Workman slows down or pauses an app. Nobody forgives an
optimizer that cuts off a call, so an app is left alone when any process of
the same name:

    "sound"    plays or records sound (Windows' audio sessions)
    "mic"      has the microphone open (what Settings > Privacy shows)
    "camera"   has the camera open
    "files"    moves files or data (more than FILES_BPS over a short look)
    "unsaved"  a window title carries an editor's mark of unsaved changes
    "unknown"  Windows did not answer, so we do not know: leave it alone

    reasons(names, files=False) -> {name_lower: reason}   only the busy ones

Browsers and chat apps run many processes under one name: the one that plays
sound is not the one with the window. That is why the answer is per NAME.
"""
from __future__ import annotations

import ctypes
import os
import time

FILES_BPS = 512 * 1024          # bytes a second, read + written + other
FILES_LOOK_S = 0.7

_CONSENT = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore"


# ── sound ─────────────────────────────────────────────────────────────────────
class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort),
                ("d", ctypes.c_ubyte * 8)]


def _guid(s: str) -> _GUID:
    import uuid
    u = uuid.UUID(s)
    return _GUID(u.fields[0], u.fields[1], u.fields[2], (ctypes.c_ubyte * 8)(*u.bytes[8:]))


_CLSID_ENUM = "bcde0395-e52f-467c-8e3d-c4579291692e"     # MMDeviceEnumerator
_IID_ENUM = "a95664d2-9614-4f35-a746-de8db63617e6"
_IID_MGR2 = "77aa99a0-1bd6-484f-8bc7-2c654c9a9b6f"       # IAudioSessionManager2
_IID_CTL2 = "bfb7ff88-7239-4fc9-8fa2-07c950be9c6d"       # IAudioSessionControl2
_SERVICE_NOT_RUNNING = 0x88890010                        # no audio service: nobody plays


def _m(obj, index, *argtypes):
    """Method number *index* of a COM object."""
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
    proto = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)
    return proto(vtbl[index])


def _release(*objs):
    for o in objs:
        if o:
            try:
                _m(o, 2)(o)
            except Exception:
                pass


def sound_pids() -> set:
    """PIDs with an ACTIVE audio session, playing or recording, on any device.
    Raises OSError when Windows does not answer."""
    VP, PVP, UINT = ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_uint
    ole = ctypes.WinDLL("ole32")
    ole.CoInitializeEx.argtypes = [VP, ctypes.c_ulong]
    ole.CoInitializeEx.restype = ctypes.c_long
    ole.CoCreateInstance.argtypes = [VP, VP, ctypes.c_ulong, VP, PVP]
    ole.CoCreateInstance.restype = ctypes.c_long
    started = ole.CoInitializeEx(None, 0) >= 0
    out, enum, coll = set(), VP(), VP()
    try:
        if ole.CoCreateInstance(ctypes.byref(_guid(_CLSID_ENUM)), None, 23,
                                ctypes.byref(_guid(_IID_ENUM)), ctypes.byref(enum)) < 0:
            raise OSError("no audio device list")
        if _m(enum, 3, ctypes.c_int, ctypes.c_ulong, PVP)(enum, 2, 1, ctypes.byref(coll)) < 0:
            raise OSError("no audio device list")
        n = UINT()
        _m(coll, 3, ctypes.POINTER(UINT))(coll, ctypes.byref(n))
        for i in range(n.value):
            dev, mgr, sess = VP(), VP(), VP()
            try:
                if _m(coll, 4, UINT, PVP)(coll, i, ctypes.byref(dev)) < 0:
                    raise OSError("audio device gone")
                hr = _m(dev, 3, VP, ctypes.c_ulong, VP, PVP)(
                    dev, ctypes.byref(_guid(_IID_MGR2)), 23, None, ctypes.byref(mgr))
                if hr < 0:
                    if (hr & 0xFFFFFFFF) == _SERVICE_NOT_RUNNING:
                        continue
                    raise OSError("audio device does not answer")
                if _m(mgr, 5, PVP)(mgr, ctypes.byref(sess)) < 0:
                    raise OSError("no audio session list")
                count = ctypes.c_int()
                _m(sess, 3, ctypes.POINTER(ctypes.c_int))(sess, ctypes.byref(count))
                for j in range(count.value):
                    ctl, ctl2 = VP(), VP()
                    try:
                        if _m(sess, 4, ctypes.c_int, PVP)(sess, j, ctypes.byref(ctl)) < 0:
                            continue
                        st = ctypes.c_int()
                        _m(ctl, 3, ctypes.POINTER(ctypes.c_int))(ctl, ctypes.byref(st))
                        if st.value != 1:                       # 1 = active
                            continue
                        if _m(ctl, 0, VP, PVP)(ctl, ctypes.byref(_guid(_IID_CTL2)), ctypes.byref(ctl2)) < 0:
                            continue
                        pid = ctypes.c_ulong()
                        _m(ctl2, 14, ctypes.POINTER(ctypes.c_ulong))(ctl2, ctypes.byref(pid))
                        if pid.value:
                            out.add(int(pid.value))
                    finally:
                        _release(ctl2, ctl)
            finally:
                _release(sess, mgr, dev)
        return out
    finally:
        _release(coll, enum)
        if started:
            ole.CoUninitialize()


# ── microphone and camera ─────────────────────────────────────────────────────
def _open_devices(cap: str) -> set:
    """Who has *cap* ("microphone" / "webcam") open: exe names (lower-case)
    for desktop programs, "pkg:<name>" for Store apps. The same list
    Settings > Privacy shows as "currently in use": no stop time yet."""
    import winreg
    out = set()

    def _walk(path, packaged):
        try:
            key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)
        except FileNotFoundError:
            return
        with key:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(key, i)
                except OSError:
                    return
                i += 1
                if sub == "NonPackaged":
                    continue
                try:
                    with winreg.OpenKey(key, sub) as k:
                        start = winreg.QueryValueEx(k, "LastUsedTimeStart")[0]
                        stop = winreg.QueryValueEx(k, "LastUsedTimeStop")[0]
                except OSError:
                    continue
                if start and not stop:
                    out.add("pkg:" + sub.split("_")[0].lower() if packaged
                            else sub.split("#")[-1].lower())
    _walk(f"{_CONSENT}\\{cap}", True)
    _walk(f"{_CONSENT}\\{cap}\\NonPackaged", False)
    return out


def _match(name: str, exes: set, opened: set) -> bool:
    if name in opened:
        return True
    pkgs = [o[4:] for o in opened if o.startswith("pkg:")]
    return any(f"\\windowsapps\\{p}_" in e for e in exes for p in pkgs)


# ── unsaved work ──────────────────────────────────────────────────────────────
def unsaved_title(title: str) -> bool:
    """Editors mark a changed document in the title: "*notes.txt - Notepad",
    "● main.py - VS Code", "photo.psd * - Paint". A star inside a word
    (a nickname, a rating) is not that mark."""
    t = str(title or "").strip()
    if not t:
        return False
    if t[0] in "●•" or (t[0] == "*" and t[1:2] not in ("", "*", " ")):
        return True
    head = t.replace(" \u2013 ", " - ").replace(" \u2014 ", " - ").split(" - ")
    return any(any(c.isalnum() for c in p) and p.endswith("*") and not p.endswith("**") for p in head)


def unsaved_pids() -> set:
    """Processes with a visible window whose title says: not saved yet."""
    import win32api
    import win32gui
    import win32process
    out = set()

    def _one(hwnd, _):
        try:
            if win32gui.IsWindowVisible(hwnd) and unsaved_title(win32gui.GetWindowText(hwnd)):
                out.add(win32process.GetWindowThreadProcessId(hwnd)[1])
        except Exception:
            pass
        return True
    # With no window at all Windows answers "no" and leaves an old error code from
    # something else behind; cleared first, only a real refusal raises.
    win32api.SetLastError(0)
    win32gui.EnumWindows(_one, None)
    return out


# ── the question ──────────────────────────────────────────────────────────────
def reasons(names, files: bool = False) -> dict:
    """{name: reason} for the busy ones among *names* (exe names)."""
    import psutil
    want = {str(n).lower() for n in names if n}
    if not want:
        return {}
    procs, exes = {}, {}
    try:
        for p in psutil.process_iter(["pid", "name", "exe"]):
            n = (p.info.get("name") or "").lower()
            if n in want:
                procs[p.pid] = (n, p)
                exes.setdefault(n, set()).add((p.info.get("exe") or "").lower())
    except Exception:
        return {n: "unknown" for n in want}

    out = {}
    try:
        for pid in sound_pids():
            if pid in procs:
                out.setdefault(procs[pid][0], "sound")
    except Exception:
        return {n: "unknown" for n in want}
    for cap, reason in (("microphone", "mic"), ("webcam", "camera")):
        try:
            opened = _open_devices(cap)
        except Exception:
            return {n: "unknown" for n in want}
        for n in want:
            if _match(n, exes.get(n, set()), opened):
                out.setdefault(n, reason)
    try:
        for pid in unsaved_pids():
            if pid in procs:
                out.setdefault(procs[pid][0], "unsaved")
    except Exception:
        return {n: "unknown" for n in want}

    if files:
        def _io():
            total = {}
            for pid, (n, p) in procs.items():
                try:
                    c = p.io_counters()
                    total[n] = total.get(n, 0) + c.read_bytes + c.write_bytes + getattr(c, "other_bytes", 0)
                except Exception:
                    continue
            return total
        t0, a = time.time(), _io()
        time.sleep(FILES_LOOK_S)
        b, took = _io(), max(0.1, time.time() - t0)
        for n, v in b.items():
            if (v - a.get(n, v)) / took > FILES_BPS:
                out.setdefault(n, "files")
    return out


def text(reason: str, lang: str = "en") -> str:
    """Why an app was left alone, in one short phrase."""
    pl = {"sound": "gra albo nagrywa dźwięk", "mic": "używa mikrofonu", "camera": "używa kamery",
          "files": "przesyła pliki", "unsaved": "ma niezapisany dokument",
          "unknown": "nie wiem, czy jest używany"}
    en = {"sound": "is playing or recording sound", "mic": "is using the microphone",
          "camera": "is using the camera", "files": "is moving files",
          "unsaved": "has an unsaved document", "unknown": "may be in use"}
    return (pl if lang == "pl" else en).get(reason, "")
