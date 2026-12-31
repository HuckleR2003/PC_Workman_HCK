"""core/data_import.py - load the data exported by core/data_export.py
(2026-11-28, Marcin's list: "Load data from PC Workman" next to "Export my
data" in Your profile).

The running app holds its history database open, so an import is done in
two steps, and nothing is lost if anything goes wrong:

  1. stage(zip)      checks the ZIP (it must be PC Workman's own export:
                     README_IMPORT.txt, only the known files, no path that
                     leaves the folder, a sane size, valid JSON and SQLite)
                     and unpacks it into data/import_pending/
  2. apply_pending() runs at the very start of the next launch, before any
                     database is opened (startup.py): the current files are
                     copied to data/backup_before_import_<date>/, then the
                     imported ones take their place. The backup stays.

inspect() is the check alone, for the confirmation the page shows first.
relaunch() starts PC Workman again (the page offers it after staging).
"""
from __future__ import annotations

import json
import os
import shutil
import time
import zipfile

MAX_TOTAL_MB = 2048            # a history of years is well below this
_SQLITE_MAGIC = b"SQLite format 3\x00"


def _app_dir() -> str:
    try:
        from utils.paths import APP_DIR
        return APP_DIR
    except Exception:
        return os.getcwd()


def knowledge_db_path() -> str:
    """Where hck_GPT's knowledge base lives, computed like
    hck_gpt/memory/user_knowledge.py without importing it (importing it
    early could open the database we are about to replace)."""
    if os.environ.get("PCW_APP_DIR"):
        return os.path.join(os.environ["PCW_APP_DIR"], "data", "user_knowledge.db")
    return os.path.join(os.path.expanduser("~"), "AppData", "Local", "PC_Workman_HCK",
                        "user_knowledge.db")


def pending_dir() -> str:
    return os.path.join(_app_dir(), "data", "import_pending")


def _allowed(name: str) -> bool:
    """Only the files export_zip() writes."""
    if name in ("README_IMPORT.txt", "user_knowledge.db", "data/logs/hck_stats.db"):
        return True
    for folder in ("data/cache/", "data/observations/", "settings/"):
        if name.startswith(folder):
            rest = name[len(folder):]
            return rest.endswith(".json") and "/" not in rest and rest not in ("", ".json")
    return False


# Settings that guard the PC, not data about it (2026-12-22): they stay as
# they are on THIS PC. The network switch and telemetry consent, the debug
# centre (fan control switch, its PIN), and "run as administrator".
KEEP_LOCAL_FILES = frozenset({"settings/network.json", "settings/debug_center.json"})
KEEP_LOCAL_KEYS = {"settings/app_settings.json": ("run_as_admin",)}


def _keep_local_keys(rel: str, cur: str) -> None:
    """After the imported file is in place: put this PC's values back."""
    keys = KEEP_LOCAL_KEYS.get(rel)
    if not keys:
        return
    backup_vals = _keep_local_keys.before.get(rel, {})
    def _put_back(d):
        for k in keys:
            if k in backup_vals:
                d[k] = backup_vals[k]
            else:
                d.pop(k, None)
    try:
        from utils.prefs_io import edit_json
        edit_json(cur, _put_back)
    except Exception:
        pass


_keep_local_keys.before = {}


def _safe(name: str) -> bool:
    return not (name.startswith("/") or name.startswith("\\") or ":" in name
                or ".." in name.replace("\\", "/").split("/"))


def inspect(path: str) -> dict:
    """{"ok": True, "files": n, "history": bool, "knowledge": bool,
    "settings": n, "mb": x} or {"ok": False, "error": key}. error keys:
    not_zip, not_ours, unsafe, too_big, bad_file."""
    try:
        z = zipfile.ZipFile(path)
    except Exception:
        return {"ok": False, "error": "not_zip"}
    with z:
        names = [i.filename for i in z.infolist() if not i.is_dir()]
        if "README_IMPORT.txt" not in names:
            return {"ok": False, "error": "not_ours"}
        if not all(_safe(n) for n in names):
            return {"ok": False, "error": "unsafe"}
        if not all(_allowed(n) for n in names):
            return {"ok": False, "error": "not_ours"}
        total = sum(i.file_size for i in z.infolist())
        if total > MAX_TOTAL_MB * 1024 ** 2:
            return {"ok": False, "error": "too_big"}
        for n in names:
            try:
                if n.endswith(".json"):
                    json.loads(z.read(n).decode("utf-8"))
                elif n.endswith(".db"):
                    with z.open(n) as f:
                        if f.read(16) != _SQLITE_MAGIC:
                            return {"ok": False, "error": "bad_file"}
            except Exception:
                return {"ok": False, "error": "bad_file"}
        return {"ok": True, "files": len(names) - 1,
                "history": "data/logs/hck_stats.db" in names,
                "knowledge": "user_knowledge.db" in names,
                "settings": sum(1 for n in names if n.startswith("settings/")),
                "mb": round(total / 1024 ** 2, 1)}


def stage(path: str) -> dict:
    """Check the ZIP and unpack it into the waiting room. Returns inspect()'s
    result; with ok=True the import happens on the next start."""
    res = inspect(path)
    if not res.get("ok"):
        return res
    dest = pending_dir()
    if os.path.isdir(dest):
        shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest, exist_ok=True)
    with zipfile.ZipFile(path) as z:
        for n in z.namelist():
            if n.endswith("/") or n == "README_IMPORT.txt":
                continue
            target = os.path.join(dest, *n.split("/"))
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(n) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
    with open(os.path.join(dest, "READY"), "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S"))
    return res


def has_pending() -> bool:
    return os.path.exists(os.path.join(pending_dir(), "READY"))


def cancel_pending() -> None:
    shutil.rmtree(pending_dir(), ignore_errors=True)


def _target_of(rel: str) -> str:
    """Where one staged file goes."""
    if rel == "user_knowledge.db":
        return knowledge_db_path()
    return os.path.join(_app_dir(), *rel.split("/"))


def apply_pending() -> dict:
    """At start-up, before any database is open. {"applied": n, "backup": dir}
    or {} when there is nothing waiting. Never raises: a failed import leaves
    the current data as it was and keeps the waiting room for a retry."""
    if not has_pending():
        return {}
    src_root = pending_dir()
    staged = []
    for folder, _dirs, files in os.walk(src_root):
        for f in files:
            if f == "READY":
                continue
            full = os.path.join(folder, f)
            rel = os.path.relpath(full, src_root).replace("\\", "/")
            if rel not in KEEP_LOCAL_FILES:
                staged.append(rel)
    _keep_local_keys.before = {}
    for rel, keys in KEEP_LOCAL_KEYS.items():
        try:
            with open(_target_of(rel), encoding="utf-8") as f:
                d = json.load(f)
            _keep_local_keys.before[rel] = {k: d[k] for k in keys if isinstance(d, dict) and k in d}
        except Exception:
            _keep_local_keys.before[rel] = {}
    stamp = time.strftime("%Y-%m-%d_%H%M%S")
    backup = os.path.join(_app_dir(), "data", f"backup_before_import_{stamp}")
    existed = {}
    try:
        # 1. back up what is there now (everything the import will replace)
        for rel in staged:
            cur = _target_of(rel)
            existed[rel] = os.path.exists(cur)
            if existed[rel]:
                dst = os.path.join(backup, *rel.split("/"))
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(cur, dst)
    except Exception as e:
        return {"applied": 0, "error": str(e), "backup": backup}
    done = []
    try:
        # 2. put the imported files in place (a WAL/journal of the old
        #    database must not be replayed over the new one)
        for rel in staged:
            cur = _target_of(rel)
            os.makedirs(os.path.dirname(cur), exist_ok=True)
            shutil.copy2(os.path.join(src_root, *rel.split("/")), cur)
            _keep_local_keys(rel, cur)
            done.append(rel)
            for side in ("-wal", "-shm", "-journal"):
                if cur.endswith(".db") and os.path.exists(cur + side):
                    os.remove(cur + side)
    except Exception as e:
        # All or nothing: a file in use (2026-11-28, found by the test) must
        # not leave half the data imported. Put back what was replaced.
        for rel in done:
            cur = _target_of(rel)
            try:
                if existed.get(rel):
                    shutil.copy2(os.path.join(backup, *rel.split("/")), cur)
                else:
                    os.remove(cur)
            except Exception:
                pass
        return {"applied": 0, "error": str(e), "backup": backup}
    shutil.rmtree(src_root, ignore_errors=True)
    return {"applied": len(staged), "backup": backup if os.path.isdir(backup) else None}


def relaunch() -> bool:
    """Start PC Workman again; the caller closes this copy right after. The
    new copy waits for it to end (utils/win_tools.py), because only one may
    run."""
    from utils.win_tools import restart
    return restart()
