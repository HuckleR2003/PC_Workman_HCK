"""core.learned_profile - what PC Workman knows about this PC, in five answers (2026-11-28).

The Monitoring page showed one thing it learned (temperature per workload)
while the data behind it holds much more. Each function here reads what
is already recorded and returns plain numbers for one question:

    day_rhythm      when is this PC used: hours x weekdays, hours a day,
                    when it usually falls asleep and wakes up
    workload_norms  per workload: minutes, CPU / RAM / GPU load, temperatures
    games           per game: sessions, time, load and temperature, and what
                    held it back (RAM, the card, the processor, or nothing)
    daily_programs  what runs every day and what it usually takes, and what
                    is new this week
    stability       sleeps, sudden shutdowns, shutdowns, Windows and driver
                    changes, each with when

Nothing here writes anything. Every function takes the statistics
connection (sqlite3) so tests can hand it a small database.
"""
from __future__ import annotations

import json
import os
import statistics
import time
from collections import Counter, defaultdict
from datetime import datetime
from typing import Dict, List, Optional

DAY = 86400.0

# what a game "is held back by", from its own minutes
RAM_LIMIT = 85.0
GPU_LIMIT = 90.0
CPU_LIMIT = 85.0


def _rows(con, sql, args=()):
    try:
        return con.execute(sql, args).fetchall()
    except Exception:
        return []


# ── 1. day rhythm ─────────────────────────────────────────────────────────────
def day_rhythm(con, days: int = 14, now: Optional[float] = None, power: Optional[list] = None) -> dict:
    """{"grid": 7x24 recorded minutes (Mon..Sun x 0..23), "days_seen", "hours_per_day",
    "busiest": [hour, ...] top 3, "quietest": hour, "sleep_from", "sleep_to" (median hours or None)}"""
    now = time.time() if now is None else now
    start = now - days * DAY
    grid = [[0] * 24 for _ in range(7)]
    seen = set()
    total = 0
    for (ts,) in _rows(con, "SELECT timestamp FROM minute_stats WHERE timestamp >= ? AND timestamp <= ?", (start, now)):
        dt = datetime.fromtimestamp(ts)
        grid[dt.weekday()][dt.hour] += 1
        seen.add(dt.date())
        total += 1
    by_hour = [sum(grid[d][h] for d in range(7)) for h in range(24)]
    busiest = [h for h, _ in sorted(enumerate(by_hour), key=lambda x: -x[1])[:3] if by_hour[h] > 0]
    quiet = min(range(24), key=lambda h: by_hour[h]) if total else None
    sleep_from = sleep_to = None
    if power:
        # sleeps / shutdowns of at least 3 h that began in the evening or at night
        nights = [s for s in power if s.get("kind") in ("sleep", "off") and s.get("start")
                  and s["end"] - s["start"] >= 3 * 3600 and s["start"] >= start]
        if nights:
            def _h(ts):
                d = datetime.fromtimestamp(ts)
                return d.hour + d.minute / 60
            # hours after midnight count as 24+ so 23:30 and 00:30 average sensibly
            starts = [(_h(s["start"]) + (24 if _h(s["start"]) < 12 else 0)) for s in nights]
            ends = [_h(s["end"]) for s in nights]
            sleep_from = statistics.median(starts) % 24
            sleep_to = statistics.median(ends)
    return {"grid": grid, "days_seen": len(seen),
            "hours_per_day": round(total / 60 / max(len(seen), 1), 1),
            "busiest": busiest, "quietest": quiet,
            "sleep_from": sleep_from, "sleep_to": sleep_to, "minutes": total}


# ── 2. workload norms ────────────────────────────────────────────────────────
WORKLOADS = ("idle", "light", "medium", "heavy", "gaming")


def workload_norms(con, days: int = 30, now: Optional[float] = None, classify=None, game_spans=()) -> Dict[str, dict]:
    """Per workload: minutes and the average CPU / RAM / GPU load and temperatures of those minutes.
    classify(cpu, gpu) -> workload; a minute inside a game session is "gaming"."""
    now = time.time() if now is None else now
    if classify is None:
        from core.thermal_baseline import thermal_baseline
        classify = thermal_baseline.classify
    acc = {w: defaultdict(list) for w in WORKLOADS}
    spans = sorted(game_spans)
    for ts, cpu, ram, gpu, ct, gt in _rows(
            con, "SELECT timestamp, cpu_avg, ram_avg, gpu_avg, cpu_temp, gpu_temp FROM minute_stats "
                 "WHERE timestamp >= ? AND timestamp <= ?", (now - days * DAY, now)):
        w = "gaming" if any(a <= ts <= b for a, b in spans) else classify(cpu or 0.0, gpu or 0.0)
        a = acc[w]
        a["cpu"].append(cpu or 0.0)
        a["ram"].append(ram or 0.0)
        a["gpu"].append(gpu or 0.0)
        if ct is not None and 15 <= ct <= 110:
            a["cpu_temp"].append(ct)
        if gt is not None and 15 <= gt <= 110:
            a["gpu_temp"].append(gt)
    out = {}
    for w in WORKLOADS:
        a = acc[w]
        n = len(a["cpu"])
        row = {"minutes": n}
        for k in ("cpu", "ram", "gpu", "cpu_temp", "gpu_temp"):
            row[k] = round(statistics.fmean(a[k]), 1) if a[k] else None
        row["gpu_temp_max"] = round(max(a["gpu_temp"]), 0) if a["gpu_temp"] else None
        out[w] = row
    return out


# ── 3. games ──────────────────────────────────────────────────────────────────
def _game_names() -> set:
    try:
        from core.game_library import load
        return {g["name"].lower() for g in load().get("games", [])}
    except Exception:
        return set()


def real_games(names, known: Optional[set] = None) -> list:
    """Keep only names in the game library: installers and helpers were recorded
    as game sessions too (dotnetfx40_full_x86). Kept as they are when the
    library cannot be read."""
    known = _game_names() if known is None else known
    return [n for n in names if n and (not known or str(n).lower() in known)]


def top_game_limit(games: list, share: float = 0.4):
    """(part, game) that holds back most of the game time: "ram" | "gpu" | "cpu"
    and the most played game it holds back, or (None, None) when no part holds
    back at least `share` of the minutes played."""
    mins = {}
    for g in games or []:
        if g.get("held_back") in ("ram", "gpu", "cpu"):
            mins[g["held_back"]] = mins.get(g["held_back"], 0) + (g.get("minutes") or 0)
    total = sum(g.get("minutes") or 0 for g in games or [])
    if not mins or not total:
        return None, None
    k = max(mins, key=mins.get)
    if mins[k] < share * total:
        return None, None
    return k, max((g for g in games if g.get("held_back") == k), key=lambda g: g.get("minutes") or 0)


def held_back_by(ram: Optional[float], gpu: Optional[float], cpu: Optional[float]) -> str:
    """"ram" | "gpu" | "cpu" | "none": the first limit the game's own average reached."""
    if ram is not None and ram >= RAM_LIMIT:
        return "ram"
    if gpu is not None and gpu >= GPU_LIMIT:
        return "gpu"
    if cpu is not None and cpu >= CPU_LIMIT:
        return "cpu"
    return "none"


# what the watcher in the game saw -> the word used for the part
_VERDICT_PART = {"gpu": "gpu", "cpu": "cpu", "ram": "ram", "vram": "vram", "heat": "heat", "cap": "cap",
                 "free": "none", "mixed": "mixed"}


def _verdicts(since: float) -> Dict[str, str]:
    """{game family: part} from the newest measurement made during play
    (core/game_verdict.py). It looks every three seconds and sees one busy
    thread; minute averages do not. Both used to answer for the same game, and
    the Games view said "memory" where hck_GPT said "nothing" (2026-12-18)."""
    out: Dict[str, str] = {}
    try:
        from core.game_detect import display_name
        from core.game_verdict import last
        for r in last(60):                       # newest first
            part = _VERDICT_PART.get((r.get("verdict") or {}).get("kind"))
            if part and (r.get("end") or 0) >= since:
                out.setdefault(display_name(r.get("game") or "").lower(), part)
    except Exception:
        pass
    return out


def hardest(rows: List[dict], least: int = 10) -> List[dict]:
    """The games in the order of how hard they work this PC: the higher of the
    card's and the processor's average, then both together. Games with fewer
    than `least` measured minutes are left out."""
    def _key(g):
        a, b = g.get("gpu") or 0, g.get("cpu") or 0
        return max(a, b), a + b
    return sorted((g for g in rows or [] if (g.get("measured") or 0) >= least
                   and (g.get("gpu") is not None or g.get("cpu") is not None)), key=_key, reverse=True)


def games(con, days: int = 30, now: Optional[float] = None, known: Optional[set] = None) -> List[dict]:
    """One row per game, most played first: sessions, minutes, last played, average and
    highest RAM / GPU / CPU and GPU temperature during its sessions, and what held it back."""
    now = time.time() if now is None else now
    known = _game_names() if known is None else known
    sessions = defaultdict(list)
    for ts, end, name in _rows(
            con, "SELECT timestamp, COALESCE(resolved_at, timestamp), process_name FROM events "
                 "WHERE event_type = 'game_session' AND timestamp >= ?", (now - days * DAY,)):
        if not name:
            continue
        # installers and helpers were recorded as sessions too (dotnetfx40_full_x86)
        if known and name.lower() not in known:
            continue
        sessions[name].append((ts, max(end, ts)))
    out = []
    seen = _verdicts(now - days * DAY) if sessions else {}
    if seen:
        from core.game_detect import display_name
    for name, ss in sessions.items():
        mins = []
        for a, b in ss:
            mins += _rows(con, "SELECT ram_avg, ram_max, gpu_avg, cpu_avg, gpu_temp FROM minute_stats "
                               "WHERE timestamp >= ? AND timestamp <= ?", (a, b + 60))
        total = sum(max(1, round((b - a) / 60)) for a, b in ss)
        def avg(i):
            v = [m[i] for m in mins if m[i] is not None]
            return round(statistics.fmean(v), 1) if v else None
        def mx(i):
            v = [m[i] for m in mins if m[i] is not None]
            return round(max(v), 1) if v else None
        temps = [m[4] for m in mins if m[4] is not None and 15 <= m[4] <= 110]
        row = {"name": name, "sessions": len(ss), "minutes": total, "last": max(b for _, b in ss),
               "ram": avg(0), "ram_peak": mx(1), "gpu": avg(2), "cpu": avg(3),
               "gpu_temp": round(statistics.fmean(temps), 0) if temps else None,
               "gpu_temp_max": round(max(temps), 0) if temps else None, "measured": len(mins)}
        row["held_back"] = held_back_by(row["ram"], row["gpu"], row["cpu"]) if mins else "unknown"
        row["held_from"] = "averages"
        part = seen.get(display_name(name).lower()) if seen else None
        if part:
            row["held_back"], row["held_from"] = part, "play"
        out.append(row)
    out.sort(key=lambda r: -r["minutes"])
    return out


# ── 4. programs that are always there ─────────────────────────────────────────
_SYSTEM = {"system", "registry", "idle", "system idle process", "memory compression", "svchost.exe",
           "csrss.exe", "smss.exe", "wininit.exe", "services.exe", "lsass.exe", "winlogon.exe",
           "dwm.exe", "fontdrvhost.exe", "explorer.exe", "conhost.exe", "sihost.exe", "ctfmon.exe",
           "runtimebroker.exe", "taskhostw.exe", "searchindexer.exe", "searchhost.exe",
           "startmenuexperiencehost.exe", "textinputhost.exe", "shellexperiencehost.exe",
           "aggregatorhost.exe", "wmiprvse.exe", "audiodg.exe", "spoolsv.exe", "dllhost.exe",
           "lsaiso.exe", "msmpeng.exe", "nissrv.exe", "securityhealthservice.exe", "smartscreen.exe",
           "python.exe", "pythonw.exe", "pc workman hck.exe", "unknown", "memcompression"}


def daily_programs(con, days: int = 7, now: Optional[float] = None, top: int = 8) -> dict:
    """{"daily": [{name, days, cpu, ram_mb}], "new": [{name, first}], "days": n}
    Daily = seen on most of the recorded days. New = first seen in the last 7 days and not before.
    Games are left out (they have their own answer), and so are updaters, installers and
    crash reporters. Hours a day are not given: a browser runs as many processes, and their
    seconds add up past 24 h."""
    games_known = _game_exes()
    now = time.time() if now is None else now
    start = now - days * DAY
    rows = _rows(con, "SELECT date_str, timestamp, process_name, display_name, cpu_avg, ram_avg_mb, "
                      "total_active_seconds FROM process_daily_stats WHERE timestamp >= ?", (start,))
    dates = sorted({r[0] for r in rows})
    per = defaultdict(lambda: {"days": set(), "cpu": [], "ram": [], "secs": 0.0, "label": ""})
    for date_str, _ts, pname, disp, cpu, ram, secs in rows:
        key = (pname or "").lower()
        if not key or key in _SYSTEM or key in games_known or _is_helper(key):
            continue
        p = per[key]
        p["days"].add(date_str)
        p["cpu"].append(cpu or 0.0)
        p["ram"].append(ram or 0.0)
        p["secs"] += secs or 0.0
        p["label"] = disp or pname
    need = max(1, int(round(len(dates) * 0.7)))
    daily = []
    for key, p in per.items():
        if len(p["days"]) >= need:
            daily.append({"name": _nice(p["label"]), "exe": key, "days": len(p["days"]),
                          "cpu": round(statistics.fmean(p["cpu"]), 1),
                          "ram_mb": round(statistics.fmean(p["ram"]))})
    daily.sort(key=lambda r: -r["ram_mb"])
    before = {(r[0] or "").lower() for r in _rows(
        con, "SELECT DISTINCT process_name FROM process_daily_stats WHERE timestamp < ?", (start,))}
    new = []
    if before:      # without older days everything would look "new"
        first = {}
        for date_str, ts, pname, disp, *_ in rows:
            key = (pname or "").lower()
            if key and key not in _SYSTEM and key not in before and key not in games_known and not _is_helper(key):
                first[key] = min(first.get(key, (ts, disp)), (ts, disp or pname))
        new = [{"name": _nice(d), "first": ts} for ts, d in sorted(first.values())]
    return {"daily": daily[:top], "all": daily, "new": new[:top], "days": len(dates)}


_HELPER_WORDS = ("update", "installer", "setup", "crashreport", "crashhandler", "splash", "_patch", "uninst")


def _is_helper(key: str) -> bool:
    return any(w in key for w in _HELPER_WORDS)


def _game_exes() -> set:
    try:
        from core.game_library import load
        return {e.lower() for g in load().get("games", []) for e in g.get("exe", [])}
    except Exception:
        return set()


def _nice(name: str) -> str:
    """Library display name when the process is known ("discord.exe" -> "Discord")."""
    n = (name or "").strip()
    try:
        from hck_gpt.process_library import process_library
        info = process_library.get_process_info(n)
        if info and info.get("name"):
            return info["name"]
    except Exception:
        pass
    return n[:-4] if n.lower().endswith(".exe") else n


# ── 5. stability and changes ──────────────────────────────────────────────────
def stability(con, days: int = 14, now: Optional[float] = None, power: Optional[list] = None) -> dict:
    """{"sleeps", "sleep_hours", "offs", "crashes": [ts...], "changes": [{ts, text}], "days"}"""
    now = time.time() if now is None else now
    start = now - days * DAY
    power = [s for s in (power or []) if s["end"] >= start]
    sleeps = [s for s in power if s["kind"] == "sleep"]
    out = {"days": days,
           "sleeps": len(sleeps),
           "sleep_hours": round(sum(s["end"] - s["start"] for s in sleeps) / 3600, 1),
           "offs": sum(1 for s in power if s["kind"] == "off"),
           "crashes": sorted(s["end"] for s in power if s["kind"] == "crash"),
           "changes": []}
    for ts, desc in _rows(con, "SELECT timestamp, description FROM events WHERE event_type = 'system_change' "
                               "AND timestamp >= ? ORDER BY timestamp DESC", (start,)):
        out["changes"].append({"ts": ts, "text": desc or ""})
    return out


# ── the last 24 hours, for the small charts (2026-11-28) ────────────────────
def recent_series(con, hours: float = 24.0, points: int = 96, now: Optional[float] = None) -> dict:
    """{"cpu": [...], "ram": [...], "gpu": [...], "start", "end"}: the recorded minutes of the last
    hours, averaged into at most `points` equal slots (None where nothing was recorded)."""
    now = time.time() if now is None else now
    start = now - hours * 3600
    step = (now - start) / points
    sums = {k: [0.0] * points for k in ("cpu", "ram", "gpu")}
    cnt = [0] * points
    for ts, cpu, ram, gpu in _rows(con, "SELECT timestamp, cpu_avg, ram_avg, gpu_avg FROM minute_stats "
                                        "WHERE timestamp >= ? AND timestamp <= ?", (start, now)):
        i = min(points - 1, int((ts - start) / step))
        sums["cpu"][i] += cpu or 0.0
        sums["ram"][i] += ram or 0.0
        sums["gpu"][i] += gpu or 0.0
        cnt[i] += 1
    out = {k: [round(v[i] / cnt[i], 1) if cnt[i] else None for i in range(points)] for k, v in sums.items()}
    out["start"], out["end"] = start, now
    return out


# ── everything learned, for the "everything" view (2026-11-28) ────────────────
def everything(con, tb=None, volt=None, power: Optional[list] = None, now: Optional[float] = None) -> List[dict]:
    """Tiles of what is learned and stored, each {"key", "head", "rows": [(label, value)]}.
    head is the one figure shown on the closed tile. Labels are plain keys the page
    translates (monitoring.all.*), values are plain strings."""
    now = time.time() if now is None else now
    tiles = []

    if tb is not None:
        try:
            rows = []
            for metric in ("cpu_temp", "gpu_temp", "cpu_load"):
                unit = "%" if metric == "cpu_load" else " °C"
                for b in WORKLOADS:
                    r = tb.get_range(b, metric)
                    if r.n:
                        rows.append((f"{metric}:{b}", f"n={r.n} · {r.mean:.1f}{unit} ±{r.sigma:.1f} · "
                                                      f"{r.p5:.0f}-{r.p95:.0f}{unit} · {r.training_level}"))
            tiles.append({"key": "norms", "head": f"{tb.overall_training_pct()}%", "rows": rows or [("none", "-")]})
            tiles.append({"key": "observed", "head": f"{tb.total_observed_hours():.0f} h",
                          "rows": [("since", tb.learning_since_str("en")), ("last_rebuild", tb.last_update_str()),
                                   ("primary", tb.primary_metric()), ("game_spans", str(len(tb.game_spans())))]})
        except Exception as e:
            tiles.append({"key": "norms", "head": "?", "rows": [("error", str(e))]})

    if volt is not None:
        try:
            if volt.is_data_available():
                rows = []
                for k, st in (volt.get_rail_stats() or {}).items():
                    lo, hi = st.normal_band()
                    rows.append((f"rail:{k}", f"n={st.n} · {lo:.3f}-{hi:.3f} V · {st.health_label()[0]}"))
                tiles.append({"key": "voltage", "head": f"{volt.overall_health_score()}%", "rows": rows or [("none", "-")]})
            else:
                tiles.append({"key": "voltage", "head": "LHM", "rows": [("needs_lhm", "-")]})
        except Exception as e:
            tiles.append({"key": "voltage", "head": "?", "rows": [("error", str(e))]})

    def one(sql, args=()):
        r = _rows(con, sql, args)
        return r[0][0] if r and r[0] else None
    first = one("SELECT MIN(timestamp) FROM minute_stats")
    rows = [("minutes", f"{one('SELECT COUNT(*) FROM minute_stats') or 0:,}".replace(",", " ")),
            ("hours", str(one("SELECT COUNT(*) FROM hourly_stats") or 0)),
            ("days", str(one("SELECT COUNT(*) FROM daily_stats") or 0)),
            ("snapshots", str(one("SELECT COUNT(*) FROM deepmonitor_snapshots") or 0)),
            ("process_days", str(one("SELECT COUNT(*) FROM process_daily_stats") or 0)),
            ("processes", str(one("SELECT COUNT(DISTINCT process_name) FROM process_daily_stats") or 0))]
    if first:
        rows.append(("first_record", datetime.fromtimestamp(first).strftime("%Y-%m-%d %H:%M")))
    tiles.append({"key": "stored", "head": rows[0][1], "rows": rows})

    ev = _rows(con, "SELECT event_type, COUNT(*) FROM events GROUP BY event_type ORDER BY 2 DESC")
    tiles.append({"key": "events", "head": str(sum(n for _, n in ev)),
                  "rows": [(f"event:{k}", str(n)) for k, n in ev] or [("none", "0")]})

    if power is not None:
        c = Counter(s["kind"] for s in power)
        tiles.append({"key": "power", "head": str(len(power)),
                      "rows": [(f"power:{k}", str(c.get(k, 0))) for k in ("sleep", "off", "crash")]})

    rows, total = [], 0
    for d in range(6, -1, -1):
        day0 = datetime.fromtimestamp(now - d * DAY).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        n = one("SELECT COUNT(*) FROM minute_stats WHERE timestamp >= ? AND timestamp < ?", (day0, day0 + DAY)) or 0
        total += n
        rows.append((datetime.fromtimestamp(day0).strftime("%d.%m"), f"{n} min ({n / 14.4:.0f}%)"))
    # the tile says "last 7 days": its number is the 7 days, not today's
    # minutes (it read "0 min" on a morning with 73 h recorded, 2026-11-29)
    tiles.append({"key": "coverage", "head": f"{total / 60:.1f} h", "rows": rows})
    return tiles


def _tb():
    try:
        from core.thermal_baseline import thermal_baseline
        return thermal_baseline
    except Exception:
        return None


def _volt():
    try:
        from core.voltage_analyzer import voltage_analyzer
        return voltage_analyzer
    except Exception:
        return None


# ── all of it, for the page ───────────────────────────────────────────────────
def collect(now: Optional[float] = None) -> dict:
    """Everything for the Monitoring page, read on a worker thread."""
    now = time.time() if now is None else now
    from hck_stats_engine.db_manager import db_manager
    con = db_manager.get_connection() if db_manager.is_ready else None
    if con is None:
        return {}
    try:
        from core.power_timeline import spans
        power = spans(now - 30 * DAY, now, days=32)
    except Exception:
        power = []
    spans_g = [(a, b) for a, b in _rows(
        con, "SELECT timestamp, COALESCE(resolved_at, timestamp) FROM events "
             "WHERE event_type = 'game_session' AND timestamp >= ?", (now - 30 * DAY,))]
    out = {}
    for key, fn in (("rhythm", lambda: day_rhythm(con, now=now, power=power)),
                    ("norms", lambda: workload_norms(con, now=now, game_spans=spans_g)),
                    ("games", lambda: games(con, now=now)),
                    ("programs", lambda: daily_programs(con, now=now)),
                    ("stability", lambda: stability(con, now=now, power=power)),
                    ("everything", lambda: everything(con, tb=_tb(), volt=_volt(), power=power, now=now)),
                    ("recent", lambda: recent_series(con, now=now))):
        try:
            out[key] = fn()
        except Exception as e:      # one broken answer never hides the others
            out[key] = {"error": str(e)}
    # what is under pressure here all the time (core/standing_issues, 2026-12-05)
    try:
        from core.standing_issues import standing_issues
        out["standing"] = standing_issues()
    except Exception:
        out["standing"] = []
    # small true facts about this PC (core/curiosities, 2026-12-18)
    try:
        from core.curiosities import facts
        out["facts"] = facts(now)
    except Exception:
        out["facts"] = []
    # warmer or cooler than before, today against a usual day, how it all went
    # (core/monitor_facts, 2026-12-18)
    from core import monitor_facts as mf
    for key, fn in (("shift", mf.norm_shift), ("today", mf.today), ("story", mf.story)):
        try:
            out[key] = fn()
        except Exception:
            out[key] = None
    return out
