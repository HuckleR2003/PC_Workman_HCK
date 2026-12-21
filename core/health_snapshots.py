"""core.health_snapshots - the health score kept over time (2026-11-28).

The Health report remembered a score only when it was saved as HTML, so the
"since the last report" comparison needed a file on the Desktop every time.
Now a snapshot is one entry in PC Workman's own data:

    save(scored, reason)   reason: "manual" | "auto" | "change" | "html"
    latest(), load_all()   newest last, at most KEEP entries

and snapshots can be taken by themselves:

    schedule   {"mode": "off" | "days" | "monthly", "days": N}
               every N days, or on the first start in a new month
    change     right after Windows or the graphics driver changed
               (core/system_changes calls on_system_change), so the report
               can say what an update did to the score

Everything runs in background threads; score() is the one in
core/health_score.py.
"""
from __future__ import annotations

import os
import threading
import time

KEEP = 120
DAY = 86400
QUICK_DAYS = (1, 2, 3, 5, 7, 14, 30)


def _app_dir() -> str:
    try:
        from utils.paths import APP_DIR
        return APP_DIR
    except Exception:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def history_path() -> str:
    # the file the Health report has used since 2026-11-20
    return os.path.join(_app_dir(), "data", "cache", "health_reports.json")


def schedule_path() -> str:
    return os.path.join(_app_dir(), "settings", "health_schedule.json")


# ── the snapshots ─────────────────────────────────────────────────────────────

def load_all() -> list:
    try:
        from utils.prefs_io import load_json
        items = load_json(history_path(), [])
        return [x for x in items if isinstance(x, dict) and "ts" in x] if isinstance(items, list) else []
    except Exception:
        return []


def latest():
    items = load_all()
    return items[-1] if items else None


def entry_from(scored: dict, reason: str = "manual", note: str = "", now=None) -> dict:
    return {"ts": now or time.time(), "total": scored.get("total"),
            "parts": {p["key"]: p["score"] for p in scored.get("parts") or []},
            "reason": reason, "note": note, "ignored": len(scored.get("ignored") or [])}


def save(scored: dict, reason: str = "manual", note: str = "", now=None) -> dict:
    """Append one snapshot. A score with no data at all is not kept."""
    e = entry_from(scored, reason, note, now)
    if e["total"] is None:
        return e
    try:
        from utils.prefs_io import save_json
        items = load_all()
        items.append(e)
        os.makedirs(os.path.dirname(history_path()), exist_ok=True)
        save_json(history_path(), items[-KEEP:], indent=0)
    except Exception:
        pass
    return e


def trend(days: float = 30, now=None) -> dict:
    """{"points": [(ts, total)], "first", "last", "delta"} over the last
    `days`; delta is None with fewer than two snapshots."""
    now = now or time.time()
    pts = [(x["ts"], x["total"]) for x in load_all()
           if x.get("total") is not None and x["ts"] >= now - days * DAY]
    if len(pts) < 2:
        return {"points": pts, "first": None, "last": None, "delta": None}
    return {"points": pts, "first": pts[0][1], "last": pts[-1][1], "delta": pts[-1][1] - pts[0][1]}


# ── the schedule ──────────────────────────────────────────────────────────────

def get_schedule() -> dict:
    try:
        from utils.prefs_io import load_json
        s = load_json(schedule_path(), {}) or {}
    except Exception:
        s = {}
    mode = s.get("mode") if s.get("mode") in ("off", "days", "monthly") else "off"
    try:
        days = max(1, min(365, int(s.get("days", 7))))
    except Exception:
        days = 7
    return {"mode": mode, "days": days}


def set_schedule(mode: str, days: int = 7) -> dict:
    s = {"mode": mode if mode in ("off", "days", "monthly") else "off",
         "days": max(1, min(365, int(days or 7)))}
    try:
        from utils.prefs_io import save_json
        os.makedirs(os.path.dirname(schedule_path()), exist_ok=True)
        save_json(schedule_path(), s)
    except Exception:
        pass
    return s


def is_due(sched: dict, last_auto_ts, now=None) -> bool:
    """Pure: does the schedule want a snapshot now? last_auto_ts is the
    newest snapshot of any kind (a manual one also counts as recent)."""
    now = now or time.time()
    if last_auto_ts is not None and last_auto_ts > now + DAY:
        last_auto_ts = None                  # saved by a clock that ran ahead
    mode = sched.get("mode")
    if mode == "days":
        return last_auto_ts is None or now - last_auto_ts >= sched.get("days", 7) * DAY - 3600
    if mode == "monthly":
        if last_auto_ts is None:
            return True
        a, b = time.localtime(last_auto_ts), time.localtime(now)
        return (b.tm_year, b.tm_mon) != (a.tm_year, a.tm_mon)
    return False


def run_now(reason: str = "manual", note: str = "") -> dict:
    """Collect, score and keep one snapshot (slow: off the UI thread)."""
    from core.health_score import collect, score
    return save(score(collect()), reason, note)


# ── background ───────────────────────────────────────────────────────────────

_started = False


def start_background(first_delay: float = 120.0, every: float = 3600.0) -> None:
    """Check the schedule a little after start-up, then every hour."""
    global _started
    if _started:
        return
    _started = True

    def _loop():
        time.sleep(first_delay)
        while True:
            try:
                last = latest()
                if is_due(get_schedule(), last["ts"] if last else None):
                    run_now("auto")
            except Exception:
                pass
            time.sleep(every)
    threading.Thread(target=_loop, daemon=True, name="health-snapshots").start()


def on_system_change(changes) -> None:
    """Windows or the graphics driver changed (core/system_changes): keep a
    snapshot now, so the report shows what the update did. The snapshot
    before it is whatever was kept last (manual or scheduled)."""
    if not changes:
        return
    try:
        from core.system_changes import describe
        note = "; ".join(describe(w, a, b, "en") for w, a, b in changes)
    except Exception:
        note = ""

    def _run():
        try:
            time.sleep(60)          # let the start-up settle first
            run_now("change", note)
        except Exception:
            pass
    threading.Thread(target=_run, daemon=True, name="health-after-change").start()
