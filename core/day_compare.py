"""core.day_compare - what is different since yesterday, against this PC's own normal (2026-12-18).

The old answer listed the top programs of two days, the power plan and the
number of startup entries, also when nothing had changed. This one compares
the last 24 hours with the two weeks before them, the same kind of work with
the same kind of work, and returns only real differences:

    crash       a sudden shutdown since yesterday
    warmer      the graphics card at the same load, 4 °C or more
    load        memory or processor at the same kind of work, 10 points or more
    version     Windows, the graphics driver, Memory Integrity
    startup     a new program that starts with Windows
    installed   a newly installed program
    new         a program seen for the first time
    gone        runs every day, not since yesterday
    disk        free space on a drive, 5 GB or more

compare() -> {"ready", "hours", "usual_hours", "items": [{"kind", ...}], "checked": [...]}
Nothing here writes anything.
"""
from __future__ import annotations

import re
import time
from datetime import datetime

DAY = 86400.0
NORM_DAYS = 14
MIN_MINUTES = 20            # of the same kind of work, on both sides
WARMER_C = 4.0
LOAD_PP = 10.0
DISK_GB = 5.0
ORDER = ("crash", "warmer", "load", "version", "startup", "installed", "new", "disk", "gone")


def _rows(con, sql, args=()):
    try:
        return con.execute(sql, args).fetchall()
    except Exception:
        return []


def midnight(now: float, days_back: int = 0) -> float:
    d = datetime.fromtimestamp(now - days_back * DAY)
    return d.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()


def loads(recent: dict, usual: dict) -> list:
    """Same kind of work against the same kind of work (learned_profile.workload_norms)."""
    out = []
    for w in ("gaming", "heavy", "medium", "light", "idle"):
        a, b = recent.get(w) or {}, usual.get(w) or {}
        if min(a.get("minutes") or 0, b.get("minutes") or 0) < MIN_MINUTES:
            continue
        ta, tb = a.get("gpu_temp"), b.get("gpu_temp")
        # in games a cooler card is usually just another game
        if ta is not None and tb is not None and abs(ta - tb) >= WARMER_C and (ta > tb or w != "gaming"):
            out.append({"kind": "warmer", "work": w, "now": ta, "usual": tb})
        for part in ("ram", "cpu"):
            va, vb = a.get(part), b.get(part)
            if va is not None and vb is not None and abs(va - vb) >= LOAD_PP and not (part == "cpu" and w not in ("idle", "light")):
                out.append({"kind": "load", "part": part, "work": w, "now": va, "usual": vb})
    return out


_NOT_NEWS = {"system", "development"}      # Windows' own parts and command line tools
_JUNK = re.compile(r"\.tmp$|_\d|\d+\.\d+|redist|driverquery|errorhandler|helper|^(ls|tr|du|sh|sed|cat|uniq|file|grep|find|head|tail|basename|timeout)(\.exe)?$")


def worth_telling(key: str, seconds: float, info=None) -> bool:
    """A program a person would recognise: described in the library and not a part
    of Windows, or unknown but running for a quarter of an hour."""
    if _JUNK.search(key):
        return False
    if info is None:
        try:
            from hck_gpt.process_library import process_library
            info = process_library.get_process_info(key)
        except Exception:
            info = None
    if info:
        return str(info.get("category", "")).lower() not in _NOT_NEWS
    return seconds >= 900


def programs(con, since: float, start: float) -> tuple:
    """(new names, names that run every day and did not since `since`)."""
    from core.learned_profile import _SYSTEM, _game_exes, _is_helper, _nice
    games = _game_exes()
    rows = _rows(con, "SELECT date_str, timestamp, LOWER(process_name), display_name, total_active_seconds "
                      "FROM process_daily_stats WHERE timestamp >= ?", (start,))
    day0 = datetime.fromtimestamp(since).strftime("%Y-%m-%d")
    before_days, per, late, label, secs = set(), {}, set(), {}, {}
    for date_str, _ts, key, disp, sec in rows:
        if not key or key in _SYSTEM or _is_helper(key):
            continue
        label[key] = disp or key
        if date_str >= day0:
            late.add(key)
            secs[key] = secs.get(key, 0) + (sec or 0)
        else:
            before_days.add(date_str)
            per.setdefault(key, set()).add(date_str)
    if len(before_days) < 3:
        return [], []
    older = {r[0] for r in _rows(con, "SELECT DISTINCT LOWER(process_name) FROM process_daily_stats WHERE date_str < ?", (day0,))}
    new = sorted((k for k in late if k not in older and worth_telling(k, secs.get(k, 0))), key=lambda k: -secs.get(k, 0))
    gone = [k for k, d in per.items() if len(before_days) >= 4 and len(d) >= len(before_days) and k not in late and k not in games
            and worth_telling(k, 0)] if late else []
    uniq = lambda ks: list(dict.fromkeys(_nice(label[k]) for k in ks))
    return uniq(new), uniq(sorted(gone))


def disks(days: dict, now: float) -> list:
    """days: {"2026-12-18": {"C:": [free, total]}}: the last sample before yesterday against the newest."""
    day0 = datetime.fromtimestamp(midnight(now, 1)).strftime("%Y-%m-%d")
    old = [d for d in sorted(days) if d < day0]
    new = [d for d in sorted(days) if d >= day0]
    if not old or not new:
        return []
    out = []
    for drv, v in (days[new[-1]] or {}).items():
        b = (days[old[-1]] or {}).get(drv)
        if not b:
            continue
        diff = (v[0] - b[0]) / 1024 ** 3
        if abs(diff) >= DISK_GB:
            out.append({"kind": "disk", "drive": drv, "gb": round(diff), "free": round(v[0] / 1024 ** 3), "since": old[-1]})
    return out


def compare(con=None, now: float | None = None, power: list | None = None, versions: list | None = None,
            found: list | None = None, disk_days: dict | None = None) -> dict:
    now = time.time() if now is None else now
    if con is None:
        from hck_stats_engine.db_manager import db_manager
        con = db_manager.get_connection() if db_manager.is_ready else None
    since = midnight(now, 1)
    out = {"ready": False, "hours": 0.0, "usual_hours": None, "items": [], "since": since}
    if con is None:
        return out
    from core.learned_profile import workload_norms, day_rhythm
    spans = [(a, b) for a, b in _rows(con, "SELECT timestamp, COALESCE(resolved_at, timestamp) FROM events "
                                          "WHERE event_type = 'game_session' AND timestamp >= ?", (now - (NORM_DAYS + 1) * DAY,))]
    last, usual = now - DAY, now - DAY
    recent = workload_norms(con, days=1, now=now, game_spans=spans)
    normal = workload_norms(con, days=NORM_DAYS, now=usual, game_spans=spans)
    out["hours"] = round(sum(v["minutes"] for v in recent.values()) / 60, 1)
    r = day_rhythm(con, days=NORM_DAYS, now=last)
    if r["days_seen"] >= 2:
        out["usual_hours"] = r["hours_per_day"]
    out["known"] = sum(v["minutes"] for v in normal.values()) >= 120
    out["ready"] = sum(v["minutes"] for v in normal.values()) >= 120 and out["hours"] > 0
    items = loads(recent, normal)

    if power is None:
        try:
            from core.power_timeline import spans as _spans
            power = _spans(since, now, days=32)
        except Exception:
            power = []
    items += [{"kind": "crash", "ts": s["end"]} for s in power if s.get("kind") == "crash" and s["end"] >= since]
    if versions is None:
        try:
            from core.system_changes import history
            versions = history()
        except Exception:
            versions = []
    items += [{"kind": "version", **v} for v in versions if v.get("ts", 0) >= since]
    if found is None:
        try:
            from core.startup_watcher import found as _found
            found = _found(since)
        except Exception:
            found = []
    for kind in ("startup", "installed"):
        names = list(dict.fromkeys(f["name"] for f in found if f.get("kind") == kind and f.get("ts", 0) >= since))
        if names:
            items.append({"kind": kind, "names": names})
    new, gone = programs(con, since, now - (NORM_DAYS + 1) * DAY)
    if new:
        items.append({"kind": "new", "names": new})
    if gone:
        items.append({"kind": "gone", "names": gone})
    if disk_days is None:
        try:
            from core import disk_history
            disk_days = disk_history._load()["days"]
        except Exception:
            disk_days = {}
    items += disks(disk_days, now)
    items.sort(key=lambda i: ORDER.index(i["kind"]))
    out["items"] = items
    if items:
        out["ready"] = True
    return out
