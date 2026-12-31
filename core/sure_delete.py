"""
core/sure_delete.py - "Delete for sure" from the Explorer menu (2.1.0, Marcin 24.12)
====================================================================================
Two kinds, both permanent (past the Recycle Bin), both only after a yes:

    stubborn   what Explorer cannot delete: a name or a path too long
               (on 24.12 a PDF on Marcin's desktop with a 255-character name
               beat Explorer and Advanced SystemCare; the \\\\?\\ form removed it
               at once), a reserved name (CON, NUL, COM1), a name ending in a
               dot or a space, a read-only file, a file another program holds
    shred      overwrite once, then delete. One pass is enough on a hard disk.
               On an SSD the drive itself decides where data lands, so
               overwriting is no guarantee: the window says so and points to
               TRIM (Windows does it) and BitLocker. No 7 or 35 passes.

Never: a whole drive, the Windows folder, Program Files, ProgramData, the
user profile itself, PC Workman's own folder, a file marked as a system file.
A link inside a folder (a junction, a symbolic link) is removed as a link: the
place it points to is never entered (utils/safe_paths.py).

Deleting is the one thing PC Workman cannot undo, and the window says so. Every
run goes to the activity log, with the file's name only.

    refused(path)            "" or the reason key
    problems(path)           what makes it stubborn: long, reserved, trailing, readonly, locked
    holders(path)            [(pid, program name)] holding it (Restart Manager)
    delete(path, progress)   {"ok", "files", "failed", "error"}
    shred(path, progress)    the same, overwriting each file first
    drive_kind(path)         "ssd" | "hdd" | "unknown"
"""
from __future__ import annotations

import ctypes
import os
import time
import stat as _stat

from core.file_check import long_path
from utils import safe_paths

MAX_PATH = 260
CHUNK = 1024 * 1024
_RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in "123456789¹²³"} | {f"lpt{i}" for i in "123456789¹²³"}
_SYSTEM_ATTR = 0x4


def _norm(p: str) -> str:
    return os.path.normcase(os.path.normpath(p.replace("/", "\\")))


def _own_folders() -> list:
    out = []
    try:
        from utils.paths import APP_DIR
        out.append(APP_DIR)
    except Exception:
        pass
    import sys
    out.append(os.path.dirname(sys.executable) if getattr(sys, "frozen", False)
               else os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    return out


def _never() -> list:
    e = os.environ.get
    return [x for x in (e("WINDIR") or r"C:\Windows", e("ProgramFiles"), e("ProgramFiles(x86)"), e("ProgramW6432"),
                        e("PROGRAMDATA")) if x]


_USERS_SPECIAL = ("public", "default", "default user", "all users")
_HOME_FOLDERS = ("desktop", "documents", "downloads", "pictures", "music", "videos", "appdata", "favorites",
                 "contacts", "links", "saved games", "searches", "3d objects", "onedrive")


def _plain(path: str) -> str:
    """The \\\\?\\ and \\\\?\\UNC\\ forms written the ordinary way; "" for a form
    that names something else than a file (a stream, a device, GLOBALROOT)."""
    p = str(path).replace("/", "\\")
    low = p.lower()
    if low.startswith("\\\\?\\unc\\"):
        p = "\\\\" + p[8:]
    elif low.startswith("\\\\?\\"):
        p = p[4:]
    if p.startswith("\\\\.\\") or p.lower().startswith("globalroot") or p.startswith("\\\\?"):
        return ""
    if ":" in p[2:]:                                  # C:\Windows::$INDEX_ALLOCATION, file:stream
        return ""
    return p


def _long_name(path: str) -> str:
    """C:\\PROGRA~1 -> C:\\Program Files (the short name hid it from every check)."""
    try:
        buf = ctypes.create_unicode_buffer(32768)
        n = ctypes.windll.kernel32.GetLongPathNameW(long_path(path) if len(path) >= MAX_PATH else path, buf, 32768)
        if 0 < n < 32768:
            v = buf.value
            return v[4:] if v.startswith("\\\\?\\") and not v.lower().startswith("\\\\?\\unc\\") else v
    except Exception:
        pass
    return path


def _shell_folders() -> list:
    """Where Windows keeps this user's own folders, wherever they were moved (read only)."""
    out = []
    e = os.environ.get
    out += [x for x in (e("APPDATA"), e("LOCALAPPDATA"), e("OneDrive"), e("OneDriveConsumer"), e("OneDriveCommercial"),
                        e("PUBLIC")) if x]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
            i = 0
            while True:
                try:
                    _n, v, _t = winreg.EnumValue(k, i)
                except OSError:
                    break
                i += 1
                if isinstance(v, str) and v:
                    out.append(os.path.expandvars(v))
    except Exception:
        pass
    return out


def _refused_form(p: str, path: str) -> str:
    if os.path.dirname(p) == p or len(p.rstrip("\\")) <= 2:
        return "drive"
    if p.startswith("\\\\"):
        parts = p[2:].split("\\")
        if len(parts) >= 2 and parts[1].endswith("$"):   # \\\\localhost\\C$\\Windows: an administrator share
            return "system"
    for root in _never():
        r = _norm(root)
        if safe_paths.inside(p, r) or safe_paths.inside(r, p):
            return "system"
    home = _norm(os.path.expanduser("~"))
    users = os.path.dirname(home)
    for wide in (home, users):
        if safe_paths.inside(wide, p):
            return "profile"
    # the user's own folders as a whole (Documents, AppData, a OneDrive) and the
    # shared profiles next to them; what is inside them is the user's to delete
    own = [os.path.join(home, n) for n in _HOME_FOLDERS] + [os.path.join(users, n) for n in _USERS_SPECIAL]
    for f in own + _shell_folders():
        if safe_paths.inside(_norm(f), p):
            return "account_folder"
    return ""


def refused(path: str) -> str:
    """Why this path must not be deleted from here, or ""."""
    if not path:
        return "missing"
    plain = _plain(path)
    if not plain:
        return "odd"
    # the same place written three ways: as given, with its long names, and
    # where its links lead; any of them protected protects the path (26.12)
    forms = [_norm(plain), _norm(_long_name(plain))]
    real = safe_paths.real(plain)
    if real:
        forms.append(real)
    for f in dict.fromkeys(forms):
        why = _refused_form(f, path)
        if why:
            return why
    path = plain
    p = forms[0]
    for own in _own_folders():
        o = _norm(own)
        if safe_paths.inside(p, o) or safe_paths.inside(o, p):
            return "ours"
    try:
        st = os.lstat(long_path(path))
    except OSError:
        return "missing"
    if getattr(st, "st_file_attributes", 0) & _SYSTEM_ATTR and not safe_paths.stat_is_link(st):
        return "system_file"
    return ""


def problems(path: str) -> list:
    """What would stop Explorer. Empty: an ordinary file (this still deletes it)."""
    out = []
    name = os.path.basename(path.rstrip("\\/"))
    if len(path) >= MAX_PATH or len(name) > 200:
        out.append("long")
    if name.split(".")[0].lower().rstrip(" ") in _RESERVED:
        out.append("reserved")
    if name.endswith((".", " ")):
        out.append("trailing")
    try:
        st = os.lstat(long_path(path))
        if not _stat.S_ISDIR(st.st_mode) and not st.st_mode & _stat.S_IWRITE:
            out.append("readonly")
        if not _stat.S_ISDIR(st.st_mode) and holders(path):
            out.append("locked")
    except OSError:
        pass
    return out


# ── who holds a file (Restart Manager, no administrator needed) ──────────────
class _RmUniqueProcess(ctypes.Structure):
    # FILETIME is two DWORDs: 4-byte aligned, 12 bytes in all
    _fields_ = [("dwProcessId", ctypes.c_ulong), ("StartLow", ctypes.c_ulong), ("StartHigh", ctypes.c_ulong)]


class _RmProcessInfo(ctypes.Structure):
    _fields_ = [("Process", _RmUniqueProcess), ("strAppName", ctypes.c_wchar * 256),
                ("strServiceShortName", ctypes.c_wchar * 64), ("ApplicationType", ctypes.c_int),
                ("AppStatus", ctypes.c_ulong), ("TSSessionId", ctypes.c_ulong), ("bRestartable", ctypes.c_int)]


def holders(path: str) -> list:
    """[(pid, name)] of the programs that have this file open. [] when none or unknown."""
    try:
        rm = ctypes.WinDLL("rstrtmgr")
    except OSError:
        return []
    session, key = ctypes.c_ulong(), ctypes.create_unicode_buffer(64)
    if rm.RmStartSession(ctypes.byref(session), 0, key) != 0:
        return []
    try:
        files = (ctypes.c_wchar_p * 1)(long_path(path) if len(path) >= MAX_PATH else os.path.abspath(path))
        if rm.RmRegisterResources(session, 1, files, 0, None, 0, None) != 0:
            return []
        need, have, reasons = ctypes.c_uint(0), ctypes.c_uint(0), ctypes.c_ulong(0)
        rc = rm.RmGetList(session, ctypes.byref(need), ctypes.byref(have), None, ctypes.byref(reasons))
        if rc not in (0, 234) or need.value == 0:          # 234: ERROR_MORE_DATA
            return []
        arr = (_RmProcessInfo * need.value)()
        have = ctypes.c_uint(need.value)
        if rm.RmGetList(session, ctypes.byref(need), ctypes.byref(have), arr, ctypes.byref(reasons)) != 0:
            return []
        out = []
        for i in range(have.value):
            pid = int(arr[i].Process.dwProcessId)
            name = arr[i].strAppName or ""
            try:
                import psutil
                name = psutil.Process(pid).name() or name
            except Exception:
                pass
            out.append((pid, name))
        return out
    finally:
        rm.RmEndSession(session)


def may_close(pid: int, name: str) -> bool:
    """Only an ordinary program, never Windows, a protected one or ourselves."""
    try:
        if pid in (0, 4, os.getpid()):
            return False
        from core.protected_processes import is_protected, may_touch
        return not is_protected(name, "") and may_touch(pid, name, "")
    except Exception:
        return False


def close_holder(pid: int, name: str) -> bool:
    if not may_close(pid, name):
        return False
    try:
        import psutil
        p = psutil.Process(pid)
        p.terminate()
        p.wait(5)
        _story("closed", name)
        return True
    except Exception:
        return False


# ── the kind of drive ─────────────────────────────────────────────────────────
class _Query(ctypes.Structure):
    _fields_ = [("PropertyId", ctypes.c_int), ("QueryType", ctypes.c_int), ("Extra", ctypes.c_ubyte * 1)]


class _Seek(ctypes.Structure):
    _fields_ = [("Version", ctypes.c_ulong), ("Size", ctypes.c_ulong), ("IncursSeekPenalty", ctypes.c_ubyte)]


def drive_kind(path: str) -> str:
    """A spinning disk pays for seeking, an SSD does not. Asked of the volume
    itself, which needs no administrator."""
    try:
        drive = os.path.splitdrive(os.path.abspath(path))[0]
        if not drive or drive.startswith("\\\\"):
            return "unknown"
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = ctypes.c_void_p
        k.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p,
                                  ctypes.c_ulong, ctypes.c_ulong, ctypes.c_void_p]
        h = k.CreateFileW("\\\\.\\" + drive, 0, 3, None, 3, 0, None)
        if not h or h == ctypes.c_void_p(-1).value:
            return "unknown"
        try:
            q, out, got = _Query(7, 0), _Seek(), ctypes.c_ulong()
            k.DeviceIoControl.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_ulong,
                                          ctypes.c_void_p, ctypes.c_ulong, ctypes.c_void_p, ctypes.c_void_p]
            if not k.DeviceIoControl(h, 0x2D1400, ctypes.byref(q), ctypes.sizeof(q), ctypes.byref(out),
                                     ctypes.sizeof(out), ctypes.byref(got), None):
                return "unknown"
            return "hdd" if out.IncursSeekPenalty else "ssd"
        finally:
            k.CloseHandle(ctypes.c_void_p(h))
    except Exception:
        return "unknown"


# ── deleting ──────────────────────────────────────────────────────────────────
def _writable(lp: str) -> None:
    try:
        os.chmod(lp, _stat.S_IWRITE | _stat.S_IREAD)
    except OSError:
        pass


def _overwrite(lp: str, size: int) -> None:
    """One pass of random bytes over the whole file, then to the disk."""
    with open(lp, "r+b", buffering=0) as f:
        left = size
        while left > 0:
            n = min(CHUNK, left)
            f.write(os.urandom(n))
            left -= n
        f.flush()
        os.fsync(f.fileno())


def _items(path: str):
    """Every file and link to remove, deepest first, then the folders. Never
    through a link: a junction is removed as a junction."""
    lp = long_path(path)
    st = os.lstat(lp)
    if safe_paths.stat_is_link(st):
        yield ("link", lp)
        return
    if not _stat.S_ISDIR(st.st_mode):
        yield ("file", lp)
        return
    folders = []
    for root, names in safe_paths.walk(lp):
        folders.append(root)
        for n in names:
            yield ("file", os.path.join(root, n))
        try:
            with os.scandir(root) as it:
                for e in it:
                    try:
                        if safe_paths.stat_is_link(e.stat(follow_symlinks=False)):
                            yield ("link", e.path)
                    except OSError:
                        continue
        except OSError:
            continue
    for f in reversed(folders):
        yield ("folder", f)


def _remove(kind: str, lp: str) -> None:
    if kind == "file":
        _writable(lp)
        os.remove(lp)
    elif kind == "link":
        try:
            os.rmdir(lp)                      # a junction or a folder link
        except OSError:
            os.remove(lp)                     # a file link
    else:
        _writable(lp)
        os.rmdir(lp)


def _run(path: str, overwrite: bool, progress=None) -> dict:
    why = refused(path)
    if why:
        return {"ok": False, "files": 0, "failed": 0, "error": why}
    try:
        todo = list(_items(path))
    except OSError:
        return {"ok": False, "files": 0, "failed": 0, "error": "missing"}
    total, done, failed, first_error = len(todo), 0, 0, ""
    for i, (kind, lp) in enumerate(todo):
        try:
            if overwrite and kind == "file":
                _writable(lp)
                size = os.lstat(lp).st_size
                if size:
                    _overwrite(lp, size)
                # the old name stays in the folder's records otherwise
                hidden = os.path.join(os.path.dirname(lp), "pcw_" + os.urandom(6).hex())
                os.replace(lp, hidden)
                lp = hidden
            try:
                _remove(kind, lp)
            except PermissionError as ex:
                # Defender or the indexer often holds a file that was just
                # written for a fraction of a second: one short second try
                if getattr(ex, "winerror", 0) not in (32, 33):
                    raise
                time.sleep(0.4)
                _remove(kind, lp)
            if kind == "file":
                done += 1
        except PermissionError as ex:
            failed += 1
            first_error = first_error or ("locked" if getattr(ex, "winerror", 0) in (32, 33) else "denied")
        except OSError as ex:
            failed += 1
            first_error = first_error or ("locked" if getattr(ex, "winerror", 0) in (32, 33) else "failed")
        if progress:
            try:
                progress(i + 1, total)
            except Exception:
                pass
    ok = not os.path.lexists(long_path(path))
    _story("shredded" if overwrite else "deleted", os.path.basename(path.rstrip("\\/")), ok=ok, files=done, failed=failed)
    return {"ok": ok, "files": done, "failed": failed, "error": "" if ok else (first_error or "failed")}


def delete(path: str, progress=None) -> dict:
    return _run(path, False, progress)


def shred(path: str, progress=None) -> dict:
    return _run(path, True, progress)


def size_of(path: str) -> tuple:
    """(files, bytes), never through a link; stops counting at 200 000 files."""
    files = total = 0
    try:
        for kind, lp in _items(path):
            if kind == "file":
                files += 1
                try:
                    total += os.lstat(lp).st_size
                except OSError:
                    pass
                if files >= 200_000:
                    break
    except OSError:
        pass
    return files, total


def _story(action: str, name: str, **data) -> None:
    try:
        from core import activity_log
        activity_log.event("sure_delete", name or "?", action if data.get("ok", True) else "failed",
                           why="explorer_menu", **{k: v for k, v in data.items() if k != "ok"})
    except Exception:
        pass
