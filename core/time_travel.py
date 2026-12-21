"""core/time_travel.py - DeepMonitor time travel (2.0.0, 2026-12-06).

MIN / MAX / average of every stored sensor over a chosen period, read from
the DeepMonitor history (hck_gpt.data.metrics_store, table
deepmonitor_snapshots, one row every 5 minutes, kept 183 days).

Periods: "today" (since local midnight), "3d", "7d", "month" (30 days), "all".
The answer also says where the data really begin, so "ALL" can say
"since 7 July" instead of pretending to know more.

Spikes between samples (2026-12-07): since then each row also carries
`peaks_json`, the min and max seen every 2 s since the row before
(hck_gpt.data.live_sensors.take_peaks). Min and Max use them, the average
stays the average of the samples. Older rows have none: there a spike
shorter than 5 minutes can be missing, and the answers say so
("peak_rows" counts the rows that have them).

Read only. Never raises: an empty dict when there is nothing.
"""
from __future__ import annotations

import datetime as _dt
import json
import os
import sqlite3
import time

PERIODS = ("today", "3d", "7d", "month", "all")
_DAYS = {"3d": 3, "7d": 7, "month": 30}

# snapshot column -> unit, for every sensor DeepMonitor stores
COLUMNS = {
    "cpu_load": "%", "cpu_temp": "C", "cpu_mhz": "MHz", "cpu_power": "W",
    "gpu_temp": "C", "gpu_load": "%", "gpu_vram_pct": "%", "gpu_power": "W",
    "ram_pct": "%", "ram_used_gb": "GB", "swap_pct": "%",
    "mb_temp_sys": "C", "mb_temp_vrm": "C",
    "mb_volt_12v": "V", "mb_volt_5v": "V", "mb_volt_33v": "V",
    "mb_volt_vcore": "V", "mb_volt_gpu": "V",
}

# How people name each stored sensor: (pl, en). The DeepMonitor menu asks
# hck_GPT with these words and the chat handler finds them back.
NAMES = {
    "cpu_temp": ("temperatura procesora", "CPU temperature"),
    "cpu_load": ("obciążenie procesora", "CPU load"),
    "cpu_mhz": ("taktowanie procesora", "CPU clock"),
    "cpu_power": ("pobór mocy procesora", "CPU power draw"),
    "gpu_temp": ("temperatura karty graficznej", "GPU temperature"),
    "gpu_load": ("obciążenie karty graficznej", "GPU load"),
    "gpu_vram_pct": ("zajętość VRAM", "VRAM usage"),
    "gpu_power": ("pobór mocy karty graficznej", "GPU power draw"),
    "ram_pct": ("zajętość RAM", "RAM usage"),
    "ram_used_gb": ("użyta pamięć RAM", "RAM used"),
    "swap_pct": ("zajętość pliku wymiany", "swap usage"),
    "mb_temp_sys": ("temperatura płyty głównej", "motherboard temperature"),
    "mb_temp_vrm": ("temperatura VRM", "VRM temperature"),
    "mb_volt_12v": ("napięcie 12V", "12V rail"),
    "mb_volt_5v": ("napięcie 5V", "5V rail"),
    "mb_volt_33v": ("napięcie 3.3V", "3.3V rail"),
    "mb_volt_vcore": ("napięcie Vcore", "Vcore voltage"),
    "mb_volt_gpu": ("napięcie GPU", "GPU voltage"),
}

# A reading outside these is a sensor glitch, not a value (sensor_sanity
# keeps the live table honest the same way).
_SANE = {
    "C": (1.0, 125.0), "%": (0.0, 100.0), "W": (0.5, 1000.0), "GB": (0.0, 4096.0),
    "MHz": (100.0, 9000.0),
}
_SANE_VOLT = {"mb_volt_12v": (9.0, 15.0), "mb_volt_5v": (3.5, 6.5),
              "mb_volt_33v": (2.5, 4.2), "mb_volt_vcore": (0.4, 2.0),
              "mb_volt_gpu": (0.4, 2.0)}


def period_start(period: str, now: float | None = None) -> float:
    now = time.time() if now is None else now
    if period == "today":
        d = _dt.datetime.fromtimestamp(now)
        return _dt.datetime(d.year, d.month, d.day).timestamp()
    if period in _DAYS:
        return now - _DAYS[period] * 86400
    return 0.0


def _db_path() -> str:
    try:
        from hck_gpt.data.metrics_store import metrics_store
        return metrics_store._db_path
    except Exception:
        return ""


def _sane(col: str, v) -> bool:
    if v is None:
        return False
    try:
        v = float(v)
    except (TypeError, ValueError):
        return False
    if col in _SANE_VOLT:
        lo, hi = _SANE_VOLT[col]
    else:
        lo, hi = _SANE.get(COLUMNS.get(col, ""), (float("-inf"), float("inf")))
    return lo <= v <= hi


def _peaks(raw) -> dict:
    """peaks_json of one row -> {col: (lo, hi, lo_ts, hi_ts)}, sane values only."""
    if not raw:
        return {}
    try:
        d = json.loads(raw) or {}
    except Exception:
        return {}
    out = {}
    for col, p in d.items():
        if col not in COLUMNS or not isinstance(p, (list, tuple)) or len(p) < 4:
            continue
        lo, hi = p[0], p[1]
        if _sane(col, lo) and _sane(col, hi):
            out[col] = (float(lo), float(hi), p[2], p[3])
    return out


def _limits(raw) -> dict:
    """peaks_json["limits"] of one row -> {"gpu_power": (seconds, last_ts)}."""
    if not raw:
        return {}
    try:
        d = (json.loads(raw) or {}).get("limits") or {}
    except Exception:
        return {}
    out = {}
    for k, v in d.items():
        try:
            secs, last = float(v[0]), float(v[1])
        except (TypeError, ValueError, IndexError):
            continue
        if 0 < secs <= 900:          # one row covers about 5 minutes
            out[str(k)] = (secs, last)
    return out


def stats(period: str = "today", db_path: str | None = None,
          now: float | None = None, since: float | None = None,
          until: float | None = None) -> dict:
    """{"period", "since": ts, "first": ts of the oldest row in the period,
    "samples": n, "cols": {col: {"min", "max", "avg", "n", "min_ts", "max_ts"}},
    "disks": {mount: {"pct": {...}, "free_gb": {...}}}}"""
    path = db_path or _db_path()
    if not path or not os.path.exists(path):
        return {}
    # an explicit span ("yesterday evening", "the last hour"; hck_GPT, 2026-12-07)
    since = period_start(period, now) if since is None else since
    until = float("inf") if until is None else until
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(deepmonitor_snapshots)")]
            use = [c for c in COLUMNS if c in cols]
            has_pk = "peaks_json" in cols
            sel = ", ".join(["ts"] + use + (["peaks_json"] if has_pk else [])
                            + (["disk_json"] if "disk_json" in cols else []))
            rows = conn.execute(
                f"SELECT {sel} FROM deepmonitor_snapshots WHERE ts >= ? AND ts < ? ORDER BY ts",
                (since, until if until != float("inf") else 1e12)).fetchall()
        finally:
            conn.close()
    except Exception:
        return {}
    out = {"period": period, "since": since, "first": rows[0][0] if rows else None,
           "samples": len(rows), "cols": {}, "disks": {}, "peak_rows": 0,
           "limits": {}}
    peak_list: list = []
    acc: dict = {}

    def _add(key, v, ts, bucket):
        a = bucket.setdefault(key, {"min": v, "max": v, "sum": 0.0, "n": 0,
                                    "min_ts": ts, "max_ts": ts})
        if v < a["min"]:
            a["min"], a["min_ts"] = v, ts
        if v > a["max"]:
            a["max"], a["max_ts"] = v, ts
        a["sum"] += v
        a["n"] += 1

    disk_acc: dict = {}
    for row in rows:
        ts = row[0]
        for i, c in enumerate(use, start=1):
            v = row[i]
            if _sane(c, v):
                _add(c, float(v), ts, acc)
        if has_pk:
            raw = row[len(use) + 1]
            pk = _peaks(raw)
            if raw:
                out["peak_rows"] += 1
            if pk:
                peak_list.append(pk)
            # clock limits (core/throttle.py): seconds per reason in the period
            for k, (secs, last) in _limits(raw).items():
                e = out["limits"].setdefault(k, {"secs": 0.0, "last_ts": last, "rows": 0})
                e["secs"] += secs
                e["rows"] += 1
                e["last_ts"] = max(e["last_ts"], last)
        if len(row) > len(use) + 1 + has_pk and row[-1]:
            try:
                dj = json.loads(row[-1]) or {}
            except Exception:
                dj = {}
            for mount, d in dj.items():
                b = disk_acc.setdefault(str(mount), {})
                for k in ("pct", "free_gb", "temp"):
                    v = (d or {}).get(k)
                    if isinstance(v, (int, float)) and v >= 0 and (k != "temp" or 1 <= v <= 125):
                        _add(k, float(v), ts, b)

    # the 2-second extremes widen min and max; the average stays the samples'
    for pk in peak_list:
        for c, (lo, hi, lo_ts, hi_ts) in pk.items():
            a = acc.get(c)
            if a is None:
                continue
            if lo < a["min"]:
                a["min"], a["min_ts"] = lo, lo_ts
            if hi > a["max"]:
                a["max"], a["max_ts"] = hi, hi_ts

    def _fin(a):
        return {"min": a["min"], "max": a["max"], "avg": a["sum"] / a["n"], "n": a["n"],
                "min_ts": a["min_ts"], "max_ts": a["max_ts"]}

    out["cols"] = {k: _fin(a) for k, a in acc.items()}
    out["disks"] = {m: {k: _fin(a) for k, a in b.items()} for m, b in disk_acc.items()}
    return out


def series(key, period: str = "today", db_path: str | None = None,
           now: float | None = None, buckets: int = 240) -> dict:
    """One sensor over the period, for a graph.

    key: a COLUMNS name, or ("disk", mount, "pct" | "free_gb").
    Returns {"points": [(ts, avg, lo, hi) or None, ...], "n", "first", "last"}.
    Samples are grouped into at most `buckets` equal time slices; each keeps
    its average and its own min and max, so a peak is never averaged away.
    None marks a gap (PC Workman was not running): the line breaks there.
    {} when there is nothing to draw."""
    path = db_path or _db_path()
    if not path or not os.path.exists(path):
        return {}
    since = period_start(period, now)
    is_disk = isinstance(key, (tuple, list))
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=5)
        try:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(deepmonitor_snapshots)")]
            col = "disk_json" if is_disk else key
            if col not in cols:
                return {}
            pk = ", peaks_json" if not is_disk and "peaks_json" in cols else ", NULL"
            rows = conn.execute(
                f"SELECT ts, {col}{pk} FROM deepmonitor_snapshots WHERE ts >= ? ORDER BY ts",
                (since,)).fetchall()
        finally:
            conn.close()
    except Exception:
        return {}
    vals = []
    for ts, v, praw in rows:
        if is_disk:
            try:
                v = ((json.loads(v or "{}") or {}).get(key[1]) or {}).get(key[2])
            except Exception:
                v = None
            if isinstance(v, (int, float)) and v >= 0:
                vals.append((ts, float(v), float(v), float(v)))
        elif _sane(key, v):
            p = _peaks(praw).get(key)
            v = float(v)
            vals.append((ts, v, min(v, p[0]) if p else v, max(v, p[1]) if p else v))
    if not vals:
        return {}
    first, last = vals[0][0], vals[-1][0]
    span = max(last - first, 1.0)
    width = max(span / max(buckets, 1), 300.0)
    groups: list = []
    cur_i, cur = None, []
    for item in vals:
        i = int((item[0] - first) // width)
        if i != cur_i and cur:
            groups.append(cur)
            cur = []
        cur_i = i
        cur.append(item)
    if cur:
        groups.append(cur)
    points: list = []
    prev_ts = None
    gap = max(3 * width, 1800.0)
    for g in groups:
        ts = sum(it[0] for it in g) / len(g)
        if prev_ts is not None and ts - prev_ts > gap:
            points.append(None)
        vs = [it[1] for it in g]
        points.append((ts, sum(vs) / len(vs), min(it[2] for it in g), max(it[3] for it in g)))
        prev_ts = ts
    return {"points": points, "n": len(vals), "first": first, "last": last}


def export_csv(period: str, path: str, db_path: str | None = None,
               now: float | None = None) -> int:
    """Every stored sample of the period to a CSV file (local time, one
    column per sensor, disks as '<mount> used %' / '<mount> free GB').
    Returns the number of rows written; 0 and no file when there is nothing."""
    src = db_path or _db_path()
    if not src or not os.path.exists(src):
        return 0
    since = period_start(period, now)
    try:
        conn = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=5)
        try:
            cols = [r[1] for r in conn.execute("PRAGMA table_info(deepmonitor_snapshots)")]
            use = [c for c in COLUMNS if c in cols]
            has_disk = "disk_json" in cols
            has_pk = "peaks_json" in cols
            sel = ", ".join(["ts"] + use + (["peaks_json"] if has_pk else [])
                            + (["disk_json"] if has_disk else []))
            rows = conn.execute(
                f"SELECT {sel} FROM deepmonitor_snapshots WHERE ts >= ? ORDER BY ts",
                (since,)).fetchall()
        finally:
            conn.close()
    except Exception:
        return 0
    if not rows:
        return 0
    mounts: list = []
    parsed = []
    pks = [(_peaks(row[len(use) + 1]) if has_pk else {}) for row in rows]
    pk_cols = [c for c in use if any(c in p for p in pks)]
    for row in rows:
        dj = {}
        if has_disk and row[-1]:
            try:
                dj = json.loads(row[-1]) or {}
            except Exception:
                dj = {}
        for m in dj:
            if m not in mounts:
                mounts.append(m)
        parsed.append(dj)
    import csv
    head = ["time"] + [f"{c} ({COLUMNS[c]})" for c in use]
    for c in pk_cols:   # the 2-second extremes since the row before
        head += [f"{c} min 2s ({COLUMNS[c]})", f"{c} max 2s ({COLUMNS[c]})"]
    for m in mounts:
        head += [f"{m} used %", f"{m} free GB"]
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(head)
        for row, dj, pk in zip(rows, parsed, pks):
            line = [_dt.datetime.fromtimestamp(row[0]).strftime("%Y-%m-%d %H:%M")]
            for i, c in enumerate(use, start=1):
                v = row[i]
                line.append(round(float(v), 3) if _sane(c, v) else "")
            for c in pk_cols:
                p = pk.get(c)
                line += [round(p[0], 3), round(p[1], 3)] if p else ["", ""]
            for m in mounts:
                d = dj.get(m) or {}
                line += [d.get("pct", ""), d.get("free_gb", "")]
            w.writerow(line)
    return len(rows)


def when_text(ts, lang: str = "pl") -> str:
    """'3 gru 21:14' / '3 Dec 21:14' for the moment a min or max happened."""
    if not ts:
        return ""
    d = _dt.datetime.fromtimestamp(ts)
    pl = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
    en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    m = (pl if lang == "pl" else en)[d.month - 1]
    return f"{d.day} {m} {d:%H:%M}"


def merge_live(hist: dict | None, live_min, live_max):
    """Period numbers with the live table's own extremes (per second, since
    the window opened) folded in: (min, max)."""
    lo = hist.get("min") if hist else None
    hi = hist.get("max") if hist else None
    if live_min is not None:
        lo = live_min if lo is None else min(lo, live_min)
    if live_max is not None:
        hi = live_max if hi is None else max(hi, live_max)
    return lo, hi


def describe(period: str, lang: str = "pl") -> str:
    pl = {"today": "od dzisiaj", "3d": "z 3 dni", "7d": "z 7 dni",
          "month": "z miesiąca", "all": "z całej historii"}
    en = {"today": "since today", "3d": "over 3 days", "7d": "over 7 days",
          "month": "over a month", "all": "over all history"}
    return (pl if lang == "pl" else en).get(period, period)


def first_day_text(st: dict, lang: str = "pl") -> str:
    """'od 7 lip' / 'since 7 Jul': where the data of this period really begin."""
    ts = (st or {}).get("first")
    if not ts:
        return ""
    d = _dt.datetime.fromtimestamp(ts)
    pl = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
    en = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    m = (pl if lang == "pl" else en)[d.month - 1]
    return f"od {d.day} {m}" if lang == "pl" else f"since {d.day} {m}"
