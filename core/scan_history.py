"""
core/scan_history.py - every full scan, to compare with the last one (2.1.0, 2026-12-23)

    save(summary)          keeps it (data/cache/health_scans.json, last KEEP)
    all_scans()            oldest first
    last()                 the newest, or None
    compare(new, old)      {"total": (old, new), "parts": {key: (old, new)}, "freed": ...}

A summary comes from core.health_scan.summary(): numbers only, no file names.
The fixes done after a scan are added to it (freed bytes, changes kept) with
mark_fixed(), so the Overview can say "3.1 GB freed, 2 changes you can undo".
"""
from __future__ import annotations

import os
import threading
import time

KEEP = 60
_lock = threading.Lock()


def _path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "health_scans.json")


def all_scans() -> list:
    try:
        from utils.prefs_io import load_json
        items = load_json(_path(), [])
        return [x for x in items if isinstance(x, dict) and x.get("ts")] if isinstance(items, list) else []
    except Exception:
        return []


def last():
    items = all_scans()
    return items[-1] if items else None


def save(summary: dict) -> dict:
    s = dict(summary)
    s.setdefault("ts", time.time())
    s.setdefault("freed", 0)
    s.setdefault("changes", 0)
    with _lock:
        items = all_scans() + [s]
        try:
            from utils.prefs_io import save_json
            save_json(_path(), items[-KEEP:], indent=0)
        except Exception:
            pass
    return s


def mark_fixed(ts: float, freed: int = 0, changes: int = 0) -> bool:
    """Add what a fix did to the scan it came from."""
    with _lock:
        items = all_scans()
        for s in reversed(items):
            if abs(float(s.get("ts", 0)) - float(ts)) < 0.5:
                s["freed"] = int(s.get("freed", 0) or 0) + int(freed or 0)
                s["changes"] = int(s.get("changes", 0) or 0) + int(changes or 0)
                try:
                    from utils.prefs_io import save_json
                    save_json(_path(), items[-KEEP:], indent=0)
                except Exception:
                    return False
                return True
    return False


def compare(new: dict, old) -> dict:
    """What moved between two summaries. Parts present in both only."""
    if not old:
        return {"total": (None, new.get("total")), "parts": {}, "first": True}
    a, b = old.get("parts") or {}, new.get("parts") or {}
    moved = {k: (a[k], b[k]) for k in b if k in a and a[k] != b[k]}
    return {"total": (old.get("total"), new.get("total")), "parts": moved, "first": False,
            "since": old.get("ts")}


def scores(n: int = 6) -> list:
    """(ts, total) of the last n scans with a score, for the small chart."""
    return [(s["ts"], s["total"]) for s in all_scans() if s.get("total") is not None][-n:]
