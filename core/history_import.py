"""core/history_import.py - one DeepMonitor history across PC Workman folders
(2.0.0, 2026-12-07).

Every PC Workman build keeps its data next to its exe (Store installs: in
%LOCALAPPDATA%\\PC_Workman_HCK). Moving to a new version folder started the
DeepMonitor history from zero: on the author's PC the history was split
between AppData (07.07-21.11) and the newest build folder (29.11-05.12).

At startup this copies the samples of older PC Workman folders into the
current history:
  * sources are only opened read-only, never changed or deleted;
  * a sample already present (another sample within 30 s) is skipped, so
    running it every start adds only what is new;
  * samples older than the retention (183 days) are not copied;
  * only columns both databases have are copied.

Where it looks: %LOCALAPPDATA%\\PC_Workman_HCK, and the folders named
PC_Workman* next to the current one (and their dist* build folders).
"""
from __future__ import annotations

import glob
import os
import sqlite3
import time

TABLE = "deepmonitor_snapshots"
SAME_SAMPLE_S = 30
MAX_SOURCES = 40
_REL = os.path.join("data", "logs", "hck_stats.db")


def _same(a: str, b: str) -> bool:
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def candidates(app_dir: str, local_appdata: str | None = None) -> list[str]:
    """History databases of other PC Workman folders, newest file first."""
    found: list[str] = []
    la = local_appdata if local_appdata is not None else os.environ.get("LOCALAPPDATA", "")
    if la:
        found.append(os.path.join(la, "PC_Workman_HCK", _REL))
    app_dir = os.path.abspath(app_dir)
    parent = os.path.dirname(app_dir)
    roots = [parent]
    # a build running from <project>\dist\<build>: look beside the project too
    if os.path.basename(parent).lower().startswith("dist"):
        roots.append(os.path.dirname(os.path.dirname(parent)))
        found += glob.glob(os.path.join(parent, "*", _REL))
    for root in roots:
        found += glob.glob(os.path.join(root, "PC_Workman*", _REL))
        found += glob.glob(os.path.join(root, "PC_Workman*", "dist*", "*", _REL))
    own = os.path.join(app_dir, _REL)
    out: list[str] = []
    for p in found:
        if not os.path.isfile(p) or _same(p, own) or any(_same(p, q) for q in out):
            continue
        out.append(p)
    out.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return out[:MAX_SOURCES]


def _uri(path: str, ro: bool) -> str:
    from urllib.parse import quote
    u = "file:" + quote(os.path.abspath(path).replace("\\", "/"), safe="/:")
    return u + ("?mode=ro" if ro else "")


def _cols(conn, schema: str) -> list[str]:
    return [r[1] for r in conn.execute(f"PRAGMA {schema}.table_info({TABLE})")]


def import_one(dst: str, src: str, retention_days: int = 183, now: float | None = None) -> int:
    """Copy the samples of src missing from dst. Returns how many were added."""
    now = time.time() if now is None else now
    cutoff = now - retention_days * 86400
    # URI mode on the main connection, or ATTACH would not read "?mode=ro"
    # and could create an empty file where the source path was wrong
    conn = sqlite3.connect(_uri(dst, False), uri=True, timeout=10)
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("ATTACH DATABASE ? AS src", (_uri(src, True),))
        try:
            mine, theirs = _cols(conn, "main"), _cols(conn, "src")
            if not mine or "ts" not in theirs:
                return 0
            cols = [c for c in theirs if c in mine and c != "id"]
            sel = ", ".join(f"s.{c}" for c in cols)
            cur = conn.execute(
                f"INSERT INTO main.{TABLE} ({', '.join(cols)}) "
                f"SELECT {sel} FROM src.{TABLE} s WHERE s.ts >= ? AND NOT EXISTS ("
                f"SELECT 1 FROM main.{TABLE} m WHERE m.ts BETWEEN s.ts - ? AND s.ts + ?) "
                f"ORDER BY s.ts",
                (cutoff, SAME_SAMPLE_S, SAME_SAMPLE_S))
            added = cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0
            conn.commit()
            return added
        finally:
            try:
                conn.execute("DETACH DATABASE src")
            except Exception:
                pass
    except Exception:
        return 0
    finally:
        conn.close()


def import_all(dst: str, app_dir: str, lock=None, local_appdata: str | None = None,
               retention_days: int = 183) -> dict:
    """{source path: samples added} for every other PC Workman folder."""
    result: dict = {}
    if not dst or not os.path.isfile(dst):
        return result
    for src in candidates(app_dir, local_appdata):
        if lock is not None:
            with lock:
                n = import_one(dst, src, retention_days)
        else:
            n = import_one(dst, src, retention_days)
        result[src] = n
    return result


def run_at_startup() -> dict:
    """Called once from startup.py in a background thread."""
    try:
        from hck_gpt.data.metrics_store import metrics_store as ms, RETENTION_DAYS
        from utils.paths import APP_DIR
    except Exception:
        return {}
    res = import_all(ms._db_path, APP_DIR, lock=getattr(ms, "_lock", None),
                     retention_days=RETENTION_DAYS)
    added = sum(res.values())
    if added:
        try:
            ms._load_historical_baselines()
        except Exception:
            pass
    return res
