"""
Delete my data  -  PC Workman
=============================
"Usuń moje dane" on the profile page (2026-11-21).

The history database is open while PC Workman runs, so the button only
asks for it: request() writes a marker, and the next start removes the data
before anything opens it (run_if_requested(), called first in startup.py).
cancel() takes the request back.

What goes (what PC Workman learned and remembers about this PC and you):
    <log_dir>/            history database (hck_stats.db, -wal, -shm), logs
    data/cache/           learning, normals, receipts, notes, last results
    data/observations/    observation recordings
    data/simulation/      what the Debug centre made up (2026-12-19)
    settings/             settings, except the two shipped defaults
                          (config.json, paths.json)
    user_knowledge.db     what hck_GPT knows (%LOCALAPPDATA%)
    data/recovery/        the copies of both databases (never
                          change_journal.json: the way back for Windows)
    data/backup_before_import_*/   what was here before an import
What stays: the program and its own files (data/fonts, data/icons,
games.json, process_library.json, services_config.json, process_info/),
and anything on the Desktop (exported ZIPs, observation notes are the
user's files).
"""
from __future__ import annotations

import json
import os
import time

MARKER = ".delete_my_data"
KEEP_SETTINGS = {"config.json", "paths.json"}


def _app_dir() -> str:
    try:
        from utils.paths import APP_DIR
        return APP_DIR
    except Exception:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _marker() -> str:
    return os.path.join(_app_dir(), "data", MARKER)


def _log_dir() -> str:
    try:
        from utils.paths import log_dir
        return log_dir()
    except Exception:
        return os.path.join(_app_dir(), "data", "logs")


def _knowledge_db() -> str | None:
    """Same rule as hck_gpt/memory/user_knowledge.py, without importing it
    (that module is not loaded yet when the wipe runs)."""
    try:
        if os.environ.get("PCW_APP_DIR"):
            return os.path.join(os.environ["PCW_APP_DIR"], "data", "user_knowledge.db")
        return os.path.join(os.path.expanduser("~"), "AppData", "Local", "PC_Workman_HCK",
                            "user_knowledge.db")
    except Exception:
        return None


def targets() -> list:
    """Every file that would be removed, for the confirmation and tests."""
    app = _app_dir()
    out = []

    def _files(folder, keep=()):
        if not os.path.isdir(folder):
            return
        for dp, _dn, fn in os.walk(folder):
            for f in fn:
                if f in keep or f == MARKER:
                    continue
                out.append(os.path.join(dp, f))

    _files(_log_dir())
    _files(os.path.join(app, "data", "cache"))
    _files(os.path.join(app, "data", "observations"))
    _files(os.path.join(app, "data", "simulation"))
    _files(os.path.join(app, "settings"), keep=KEEP_SETTINGS)
    # copies of the same data: the daily ones, a damaged file kept aside, and
    # what was here before an import (2026-12-12)
    _files(os.path.join(app, "data", "recovery", "db"))
    _files(os.path.join(app, "data", "recovery", "damaged"))
    _files(os.path.join(app, "data", "import_pending"))
    try:
        for d in os.listdir(os.path.join(app, "data")):
            if d.startswith("backup_before_import_"):
                _files(os.path.join(app, "data", d))
    except OSError:
        pass
    kdb = _knowledge_db()
    if kdb:
        for suffix in ("", "-wal", "-shm"):
            if os.path.exists(kdb + suffix):
                out.append(kdb + suffix)
    return out


def summary() -> dict:
    files = targets()
    size = 0
    for f in files:
        try:
            size += os.path.getsize(f)
        except OSError:
            pass
    return {"files": len(files), "mb": round(size / 1024 ** 2, 1)}


def request() -> bool:
    try:
        os.makedirs(os.path.dirname(_marker()), exist_ok=True)
        with open(_marker(), "w", encoding="utf-8") as f:
            f.write(json.dumps({"requested": time.time()}))
        return True
    except OSError:
        return False


def pending() -> bool:
    return os.path.exists(_marker())


def cancel() -> None:
    try:
        os.remove(_marker())
    except OSError:
        pass


def run_if_requested() -> dict | None:
    """At start-up, before the database opens. {"removed", "failed"} or None."""
    if not pending():
        return None
    removed, failed = 0, 0
    for f in targets():
        try:
            os.remove(f)
            removed += 1
        except OSError:
            failed += 1
    cancel()
    return {"removed": removed, "failed": failed}
