"""core.disk_history - free space on every fixed drive, one sample a day,
kept for years (2026-11-21).

Why: "my disk is full again" has a history. With a sample a day the
Cleanup page can say how fast the free space goes, since when, and when the
drive would be full at this pace: time travel for the disk, the same idea
as Activity Memory for CPU and RAM.

    record(now=None)            -> store today's free space (cheap; the stats
                                   aggregator calls it every hour, the last
                                   sample of a day wins)
    series(drive, days=None)    -> [(date "YYYY-MM-DD", free, total)]
    trend(drive, days=21)       -> {"per_day": bytes (+ grows, - shrinks),
                                    "days": samples used, "full_in": days or None}
    drives()                    -> drive letters with history
    mark(drive, free_before, free_after, freed, now=None)
                                -> a cleanup on that day (shown on the chart)

Stored in data/cache/disk_history.json:
    {"v": 1, "days": {"2026-11-21": {"C:": [free, total], ...}},
     "cleanups": [{"date", "drive", "before", "after", "freed"}]}
Only numbers: no file or folder names. Nothing leaves the PC.
"""
from __future__ import annotations

import os
import time

KEEP_DAYS = 3 * 366          # three years of daily points (~100 KB)
KEEP_CLEANUPS = 200


def _path():
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "disk_history.json")


def _load() -> dict:
    try:
        from utils.prefs_io import load_json
        d = load_json(_path(), None)
        if isinstance(d, dict) and isinstance(d.get("days"), dict):
            d.setdefault("cleanups", [])
            return d
    except Exception:
        pass
    return {"v": 1, "days": {}, "cleanups": []}


def _save(d: dict) -> None:
    try:
        from utils.prefs_io import save_json
        save_json(_path(), d, indent=0)
    except Exception:
        pass


def _date(ts: float) -> str:
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def fixed_drives() -> dict:
    """{"C:": (free, total)} for local fixed drives (no DVD, network, USB stick)."""
    out = {}
    try:
        import psutil
        for p in psutil.disk_partitions(all=False):
            opts = (p.opts or "").lower()
            if "cdrom" in opts or "removable" in opts or not p.fstype:
                continue
            try:
                u = psutil.disk_usage(p.mountpoint)
            except Exception:
                continue
            out[p.mountpoint.rstrip("\\/").upper()] = (int(u.free), int(u.total))
    except Exception:
        pass
    if not out:
        try:
            import shutil
            d = (os.environ.get("SystemDrive") or "C:").upper()
            u = shutil.disk_usage(d + "\\")
            out[d] = (int(u.free), int(u.total))
        except Exception:
            pass
    return out


def record(now: float | None = None, sample: dict | None = None) -> dict:
    """Store today's free space. `sample` ({"C:": (free, total)}) is for the
    tests; normally the drives are read here."""
    now = now or time.time()
    sample = sample if sample is not None else fixed_drives()
    if not sample:
        return {}
    d = _load()
    day = d["days"].setdefault(_date(now), {})
    for drv, (free, total) in sample.items():
        day[drv] = [int(free), int(total)]
    if len(d["days"]) > KEEP_DAYS:
        for k in sorted(d["days"])[:-KEEP_DAYS]:
            del d["days"][k]
    _save(d)
    return sample


def mark(drive: str, before: int, after: int, freed: int, now: float | None = None) -> None:
    now = now or time.time()
    d = _load()
    d["cleanups"].append({"date": _date(now), "drive": drive.upper(), "before": int(before),
                          "after": int(after), "freed": int(freed)})
    d["cleanups"] = d["cleanups"][-KEEP_CLEANUPS:]
    day = d["days"].setdefault(_date(now), {})
    day[drive.upper()] = [int(after), day.get(drive.upper(), [0, 0])[1] or int(after)]
    _save(d)


def drives() -> list:
    seen = set()
    for v in _load()["days"].values():
        seen.update(v)
    return sorted(seen)


def series(drive: str, days: int | None = None, now: float | None = None) -> list:
    drive = drive.upper()
    d = _load()["days"]
    keys = sorted(d)
    if days:
        cut = _date((now or time.time()) - days * 86400)
        keys = [k for k in keys if k >= cut]
    return [(k, d[k][drive][0], d[k][drive][1]) for k in keys if drive in d[k]]


def cleanups(drive: str | None = None) -> list:
    c = _load()["cleanups"]
    return [x for x in c if drive is None or x.get("drive") == drive.upper()]


def _day_no(date: str) -> float:
    return time.mktime(time.strptime(date, "%Y-%m-%d")) / 86400


def trend(drive: str, days: int = 21, now: float | None = None) -> dict:
    """Least-squares slope of free space over the last `days` days. Days with
    a cleanup start a new stretch: freeing 9 GB is not "the disk grows".
    Needs 5 points over at least 5 days, else per_day is None."""
    pts = series(drive, days, now)
    marks = {x["date"] for x in cleanups(drive)}
    # keep only the stretch after the last cleanup inside the window
    for i in range(len(pts) - 1, 0, -1):
        if pts[i][0] in marks:
            pts = pts[i:]
            break
    out = {"per_day": None, "days": len(pts), "full_in": None,
           "free": pts[-1][1] if pts else None, "total": pts[-1][2] if pts else None}
    if len(pts) < 5:
        return out
    xs = [_day_no(p[0]) for p in pts]
    if xs[-1] - xs[0] < 4:
        return out
    ys = [p[1] for p in pts]
    mx, my = sum(xs) / len(xs), sum(ys) / len(ys)
    den = sum((x - mx) ** 2 for x in xs)
    if not den:
        return out
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    out["per_day"] = slope
    if slope < 0 and out["free"]:
        out["full_in"] = int(out["free"] / -slope)
    return out


def verdict(t: dict) -> str:
    """"shrinks" (more than 200 MB a day), "grows", "steady" or "unknown"."""
    pd = t.get("per_day")
    if pd is None:
        return "unknown"
    if pd < -200 * 1024 ** 2:
        return "shrinks"
    if pd > 200 * 1024 ** 2:
        return "grows"
    return "steady"
