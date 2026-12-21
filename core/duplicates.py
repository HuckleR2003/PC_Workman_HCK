"""
Duplicates  -  PC Workman
=========================
Finds the same file kept more than once in the user's own folders
(2026-11-21, Cleanup). Promised on pcworkman.dev as: to the Recycle Bin,
the oldest copy stays, nothing ticked by itself.

    1. size      files of the same size only (from MIN_SIZE up)
    2. sample    SHA-256 of the first and last 64 KB
    3. full      SHA-256 of the whole file, 1 MB at a time

Only Desktop, Documents, Downloads, Pictures, Videos and Music (where
Windows really keeps them, OneDrive-moved too). Program folders, AppData
and hidden folders are never read: a "duplicate" DLL there is not the
user's to delete. Nothing is deleted here; the window moves what the user
ticks to the Recycle Bin through core.cleanup.to_recycle_bin.

One file seen twice is not a duplicate (2026-12-12): links to other folders
are not entered, and two paths with the same file number (a hard link, or a
folder reached two ways) count as one. Right before the Recycle Bin,
still_safe() checks again that the copy that stays is there, is another file
and did not change.
"""
from __future__ import annotations

import hashlib
import os
import time

from utils import safe_paths

MIN_SIZE = 1024 * 1024
_SAMPLE = 64 * 1024
_SKIP_DIRS = {"node_modules", "$recycle.bin", "appdata", "__pycache__", ".git", ".venv", "venv",
              "steamapps", "windowsapps"}


class Progress:
    def __init__(self):
        self.files = 0
        self.bytes_hashed = 0
        self.stage = "list"
        self.stop = False


def _known_folder(guid: str) -> str | None:
    try:
        import ctypes
        from ctypes import wintypes

        class GUID(ctypes.Structure):
            _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]
        import uuid
        u = uuid.UUID(guid)
        g = GUID(u.time_low, u.time_mid, u.time_hi_version,
                 (ctypes.c_ubyte * 8).from_buffer_copy(u.bytes[8:]))
        p = ctypes.c_wchar_p()
        if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), 0, None, ctypes.byref(p)) != 0:
            return None
        path = p.value
        ctypes.windll.ole32.CoTaskMemFree(p)
        return path
    except Exception:
        return None


_FOLDERS = {
    "desktop": "{B4BFCC3A-DB2C-424C-B029-7FE99A87C641}",
    "documents": "{FDD39AD0-238F-46AF-ADB4-6C85480369C7}",
    "downloads": "{374DE290-123F-4565-9164-39C4925E467B}",
    "pictures": "{33E28130-4E1E-4676-835A-98395C3BC3BB}",
    "videos": "{18989B1D-99B5-455B-841C-AB7C74E4DDFC}",
    "music": "{4BD8D571-6D19-48D3-BE97-422220080E43}",
}


def user_folders() -> list:
    """[(key, path)] that exist, no folder twice and none inside another."""
    out = []
    for key, guid in _FOLDERS.items():
        p = _known_folder(guid) or os.path.join(os.path.expanduser("~"), key.capitalize())
        if p and os.path.isdir(p):
            out.append((key, os.path.normpath(p)))
    keep = []
    for key, p in out:
        low = p.lower() + os.sep
        if any(low.startswith(q.lower() + os.sep) or low == q.lower() + os.sep for _k, q in keep):
            continue
        keep.append((key, p))
    return keep


def _walk(folders, pr: Progress, min_size: int):
    seen = set()                                # (volume, file number)
    for root in folders:
        for dp, dn, fn in os.walk(root):
            if pr.stop:
                return
            dn[:] = [d for d in dn if not d.startswith(".") and d.lower() not in _SKIP_DIRS
                     and not safe_paths.is_link(os.path.join(dp, d))]
            for f in fn:
                p = os.path.join(dp, f)
                try:
                    st = os.stat(p, follow_symlinks=False)
                except OSError:
                    continue
                if st.st_size < min_size or safe_paths.stat_is_link(st):
                    continue
                if st.st_ino:
                    if (st.st_dev, st.st_ino) in seen:
                        continue
                    seen.add((st.st_dev, st.st_ino))
                # files only on OneDrive (not downloaded) would be pulled down
                # by reading them: FILE_ATTRIBUTE_RECALL_ON_DATA_ACCESS / OFFLINE
                attrs = getattr(st, "st_file_attributes", 0)
                if attrs & (0x400000 | 0x1000):
                    continue
                pr.files += 1
                yield p, st.st_size, st.st_mtime


def _hash(path: str, pr: Progress, sample: bool) -> str | None:
    h = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            if sample:
                h.update(f.read(_SAMPLE))
                try:
                    f.seek(-_SAMPLE, os.SEEK_END)
                except OSError:
                    pass
                h.update(f.read(_SAMPLE))
                pr.bytes_hashed += 2 * _SAMPLE
            else:
                while True:
                    if pr.stop:
                        return None
                    b = f.read(1024 * 1024)
                    if not b:
                        break
                    h.update(b)
                    pr.bytes_hashed += len(b)
    except OSError:
        return None
    return h.hexdigest()


def scan(folders=None, pr: Progress | None = None, min_size: int = MIN_SIZE) -> dict:
    """{"groups": [{"size", "files": [{"path", "mtime"}] oldest first, "waste"}],
    "files", "seconds", "folders", "stopped"}. Groups by wasted bytes, largest first."""
    pr = pr or Progress()
    t0 = time.time()
    folders = folders if folders is not None else [p for _k, p in user_folders()]
    by_size: dict = {}
    for p, size, mtime in _walk(folders, pr, min_size):
        by_size.setdefault(size, []).append((p, mtime))
    groups = []
    pr.stage = "hash"
    for size, items in by_size.items():
        if pr.stop or len(items) < 2:
            continue
        by_sample: dict = {}
        for p, m in items:
            k = _hash(p, pr, sample=True)
            if k:
                by_sample.setdefault(k, []).append((p, m))
        for cand in by_sample.values():
            if len(cand) < 2:
                continue
            by_full: dict = {}
            for p, m in cand:
                # files up to 128 KB were read whole by the sample already
                k = _hash(p, pr, sample=size <= 2 * _SAMPLE)
                if k:
                    by_full.setdefault(k, []).append((p, m))
            for same in by_full.values():
                if len(same) < 2:
                    continue
                same.sort(key=lambda x: (x[1], x[0].lower()))
                groups.append({"size": size, "waste": size * (len(same) - 1),
                               "files": [{"path": p, "mtime": m} for p, m in same]})
    groups.sort(key=lambda g: g["waste"], reverse=True)
    pr.stage = "done"
    return {"groups": groups, "files": pr.files, "seconds": round(time.time() - t0, 1),
            "folders": folders, "stopped": pr.stop}


def still_safe(group: dict, paths: list) -> list:
    """Of the paths about to go, those that may: a copy that stays exists, is
    a different file, and neither changed since the scan."""
    size = group["size"]
    mtimes = {f["path"]: f["mtime"] for f in group["files"]}

    def _now(p):
        try:
            st = os.lstat(p)
        except OSError:
            return None
        same = st.st_size == size and st.st_mtime == mtimes.get(p) and not safe_paths.stat_is_link(st)
        return st if same else None

    going = set(paths)
    stays = [st for f in group["files"] if f["path"] not in going for st in [_now(f["path"])] if st]
    if not stays:
        return []
    ids = {(st.st_dev, st.st_ino) for st in stays if st.st_ino}
    real = {safe_paths.real(f["path"]) for f in group["files"] if f["path"] not in going}
    out = []
    for p in paths:
        st = _now(p)
        if st and (st.st_dev, st.st_ino) not in ids and safe_paths.real(p) not in real:
            out.append(p)
    return out


def removable(group: dict, ticked: set) -> list:
    """The ticked paths of a group that may go: never the oldest copy, and
    never every copy, whatever was ticked."""
    files = [f["path"] for f in group["files"]]
    keep = files[0]
    out = [p for p in files[1:] if p in ticked]
    if not os.path.exists(keep):
        # the copy that should stay is gone: keep the next one instead
        out = out[1:] if out else out
    return out
