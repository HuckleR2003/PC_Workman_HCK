"""core.monitor_facts - the answers behind Monitoring & Learning (2026-12-18).

The page used to show numbers; each function here answers a question with
what is already recorded on this PC:

    deck            load and temperature of a period, what was unusual in it
    headroom        how far each part is from its limit, now and at the worst
                    moment of the week
    repeats         which programs put this PC under load again and again
    month, day      the calendar: what each day was, and one day in detail
    norm_shift      is the PC warmer or cooler than it was, same workload
    today           today against a usual day
    story           how the learning went: first day, first game, records

Read-only, and only on worker threads (the page asks through ui/bg.py).
Estimated temperatures never appear: history.series() leaves them out.
"""
from __future__ import annotations

import statistics
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta

DAY = 86400.0
TEMP_LIMIT = 85.0           # the page always called 85 °C the safe limit
COMPS = ("cpu", "ram", "gpu")


def _con():
    from hck_stats_engine.db_manager import db_manager
    return db_manager.get_connection() if db_manager.is_ready else None


def _rows(con, sql, args=()):
    try:
        return con.execute(sql, args).fetchall() if con is not None else []
    except Exception:
        return []


def _runs(points, over) -> list:
    """Consecutive points for which over(p): (first, last, highest) indexes.
    Forty hot minutes in a row are one event, not forty."""
    out, start, best, last = [], None, None, None
    for i, p in enumerate(points):
        if over(p):
            if start is None:
                start = best = i
            elif p["v"] > points[best]["v"]:
                best = i
            last = i
        elif start is not None:
            out.append((start, last, best))
            start = None
    if start is not None:
        out.append((start, last, best))
    return out


# ── the two charts ────────────────────────────────────────────────────────────
def load_spikes(points: list) -> dict:
    """CPU above the period's own average + 2 sigma, the rule the page always
    used. {"n": events, "minutes", "limit", "marks": [(ts, value)]}"""
    vals = [p["avg"] for p in points if p.get("avg") is not None]
    if len(vals) < 5:
        return {"n": 0, "points": 0, "limit": None, "marks": []}
    limit = statistics.fmean(vals) + 2 * (statistics.pstdev(vals) or 1.0)
    pts = [{"ts": p["ts"], "v": p["avg"] if p.get("avg") is not None else 0.0} for p in points]
    rs = _runs(pts, lambda p: p["v"] > limit)
    return {"n": len(rs), "points": sum(b - a + 1 for a, b, _ in rs), "limit": limit,
            "marks": [(pts[i]["ts"], pts[i]["v"]) for _a, _b, i in rs]}


def workload(ts, cpu, gpu, games, tb) -> str:
    """The learned workload of one moment, by the rule the learning itself
    uses: while a game runs it is gaming, however light the game. The card
    stays warm for a few minutes after it, so those count as well."""
    if any(a <= ts <= b + 300 for a, b in games):
        return "gaming"
    return tb.classify(cpu or 0.0, gpu or 0.0)


def temp_spikes(temps: list, cpu: list, gpu: list, tb, metric: str, games=()) -> dict:
    """Minutes hotter than the PC usually is AT THAT LOAD. Each minute is
    judged by its own workload: judged by what runs now, every evening of
    gaming looked like a fever once the PC went back to idle."""
    load = {p["ts"]: p["avg"] for p in cpu}
    gload = {p["ts"]: p["avg"] for p in gpu}
    ranges = {}
    pts = []
    for p in temps:
        v = p.get("temp")
        bad = False
        if v is not None and tb is not None:
            b = workload(p["ts"], load.get(p["ts"]), gload.get(p["ts"]), games, tb)
            if b not in ranges:
                ranges[b] = tb.get_range(b, metric)
            r = ranges[b]
            bad = r.is_usable and r.classify_temp(v) in ("high", "critical") and v - r.mean >= 5
        pts.append({"ts": p["ts"], "v": v or 0.0, "bad": bad})
    rs = _runs(pts, lambda p: p["bad"])
    return {"n": len(rs), "points": sum(b - a + 1 for a, b, _ in rs),
            "marks": [(pts[i]["ts"], pts[i]["v"]) for _a, _b, i in rs]}


def deck(start: float, end: float, tb=None, max_points: int = 900) -> dict:
    """Everything the two charts and their tiles show for [start, end)."""
    from hck_stats_engine import history as h
    from hck_stats_engine.game_sessions import sessions
    from hck_stats_engine.load_periods import periods, sleeps
    out = {"start": start, "end": end, "series": {}, "stats": {}, "resolution": h.resolution_for(end - start)}
    for c in COMPS:
        out["series"][c] = h.series(c, start, end, max_points=max_points)["points"]
        out["stats"][c] = h.stats(c, start, end)
    # the three lines keep the same minutes, so the crosshair finds a value on each
    if len({tuple(p["ts"] for p in v) for v in out["series"].values()}) > 1:
        full = {c: {p["ts"]: p for p in h.series(c, start, end, max_points=10 ** 9)["points"]} for c in COMPS}
        keep = sorted({p["ts"] for v in out["series"].values() for p in v})
        out["series"] = {c: [full[c][ts] for ts in keep if ts in full[c]] for c in COMPS}
    out["sessions"], out["sleeps"] = sessions(start, end), sleeps(start, end)
    per = periods(start, end, "cpu") + periods(start, end, "gpu")
    out["periods"] = sorted(per, key=lambda p: -p["timestamp"])
    try:
        from core.power_timeline import spans
        out["power"] = spans(start - DAY, end, days=int(min(400, max(2, (time.time() - start) / DAY + 2))))
    except Exception:
        out["power"] = []
    out["spikes"] = load_spikes(out["series"]["cpu"])
    out["temp_of"] = next((c for c in ("cpu", "gpu") if out["stats"][c].get("temp_avg") is not None), None)
    c = out["temp_of"]
    played = [(x["timestamp"], x["end"]) for x in out["sessions"]]
    out["temp_spikes"] = (temp_spikes(out["series"][c], out["series"]["cpu"], out["series"]["gpu"], tb, c + "_temp", played)
                          if c else {"n": 0, "points": 0, "marks": []})
    out["prev"] = h.stats(c, start - (end - start), start) if c else {}
    now_ = out["now"] = latest()
    if now_ and tb is not None:
        near = [(x["timestamp"], x["end"]) for x in sessions(now_["ts"] - 3600, now_["ts"] + 60)]
        now_["workload"] = workload(now_["ts"], now_["cpu"], now_["gpu"], near, tb)
    return out


def latest(max_age: float = 300.0) -> dict:
    """The last recorded minute, and whether it is fresh enough to say "now"."""
    r = _rows(_con(), "SELECT timestamp, cpu_avg, ram_avg, gpu_avg, cpu_temp, gpu_temp FROM minute_stats "
                      "ORDER BY timestamp DESC LIMIT 1")
    if not r:
        return {}
    from hck_stats_engine.history import _is_fake_cpu_temp
    ts, cpu, ram, gpu, ct, gt = r[0]
    if ct is not None and _is_fake_cpu_temp(ct, cpu):
        ct = None
    return {"ts": ts, "fresh": time.time() - ts <= max_age, "cpu": cpu, "ram": ram, "gpu": gpu,
            "cpu_temp": ct, "gpu_temp": gt}


# ── headroom ──────────────────────────────────────────────────────────────────
def headroom(days: int = 7) -> list:
    """Per part: what is measured ("temp" or "load"), the value now, the limit,
    the worst hour of the week and when. A part with a temperature sensor is
    judged by heat, one without by load; RAM always by how full it is."""
    now_ = time.time()
    last = latest()
    out = []
    con = _con()
    for c in COMPS:
        tf = {"cpu": "cpu_temp", "gpu": "gpu_temp"}.get(c)
        kind = "temp" if tf and last.get(tf) is not None else "load"
        value = last.get(tf) if kind == "temp" else last.get(c)
        limit = TEMP_LIMIT if kind == "temp" else 100.0
        col = tf if kind == "temp" else f"{c}_avg"
        # an hour, not a minute: every PC touches 100 % for a moment
        r = _rows(con, f"SELECT AVG({col}) AS v, MIN(timestamp) FROM minute_stats WHERE timestamp >= ? "
                       f"AND {col} IS NOT NULL GROUP BY CAST(timestamp / 3600 AS INTEGER) HAVING COUNT(*) >= 20 "
                       f"ORDER BY v DESC LIMIT 1", (now_ - days * DAY,))
        out.append({"part": c, "kind": kind, "value": value, "limit": limit,
                    "worst": r[0][0] if r else None, "worst_ts": r[0][1] if r else None,
                    "fresh": bool(last.get("fresh"))})
    return out


# ── what keeps coming back ────────────────────────────────────────────────────
def repeats(days: int = 30, top: int = 3) -> list:
    """Programs that most often put this PC under load: how many times, on how
    many days, for how long, at what hour, and which part they press."""
    from hck_stats_engine.load_periods import periods
    now_ = time.time()
    by = defaultdict(list)
    for p in periods(now_ - days * DAY, now_):
        if p.get("process_name"):
            by[p["process_name"]].append(p)
    games = {str(r[0]).lower() for r in _rows(
        _con(), "SELECT DISTINCT process_name FROM events WHERE event_type = 'game_session'")}
    out = []
    for name, ps in by.items():
        # CPU and GPU periods of one evening are one occasion
        merged = []
        for p in sorted(ps, key=lambda p: p["timestamp"]):
            if merged and p["timestamp"] <= merged[-1][1] + 600:
                merged[-1][1] = max(merged[-1][1], p["end"])
            else:
                merged.append([p["timestamp"], p["end"]])
        hours = Counter()
        for a, b in merged:
            t = a
            while t < b:
                hours[datetime.fromtimestamp(t).hour] += 1
                t += 600
        mets = Counter()
        for p in ps:
            mets[p["metric"]] += p["minutes"]
        press = max(mets, key=mets.get)
        out.append({"name": name, "times": len(merged), "minutes": int(sum(b - a for a, b in merged) / 60),
                    "days": len({datetime.fromtimestamp(a).date() for a, _b in merged}),
                    "hour": hours.most_common(1)[0][0] if hours else None, "press": press,
                    "peak": max((p["peak"] or 0) for p in ps if p["metric"] == press),
                    "game": name.lower() in games, "last": max(p["end"] for p in ps)})
    out.sort(key=lambda r: (-r["times"], -r["minutes"]))
    return out[:top]


# ── calendar ──────────────────────────────────────────────────────────────────
def _day_bounds(d) -> tuple:
    a = datetime(d.year, d.month, d.day)
    return a.timestamp(), (a + timedelta(days=1)).timestamp()     # 23 and 25 h days too


def months_recorded() -> tuple:
    """((year, month) of the first record, (year, month) of today)."""
    from hck_stats_engine.history import available_since
    first = datetime.fromtimestamp(available_since() or time.time())
    n = datetime.now()
    return (first.year, first.month), (n.year, n.month)


def month(year: int, mon: int, power=None) -> dict:
    """{day: {"hours", "spikes", "crashes", "heavy", "games": [...], "level"}}.

    level: none (nothing recorded), calm, some, many. What counts is what the
    program itself recorded as out of the ordinary that day: sudden jumps of
    load and sudden shutdowns. The old cells counted readings above the same
    day's average, so every day with a game on it had some, and a day older
    than a week was judged from 24 points instead of 1440."""
    a = datetime(year, mon, 1)
    b = datetime(year + mon // 12, mon % 12 + 1, 1)
    t0, t1 = a.timestamp(), b.timestamp()
    con = _con()
    days = defaultdict(lambda: {"hours": 0.0, "spikes": 0, "crashes": 0, "heavy": 0, "games": set()})

    def d(ts):
        return datetime.fromtimestamp(ts).day
    hourly = set()
    for ts, n in _rows(con, "SELECT timestamp, sample_count FROM hourly_stats WHERE timestamp >= ? AND timestamp < ?",
                       (t0, t1)):
        days[d(ts)]["hours"] += min(n or 0, 3600) / 3600
        hourly.add(int(ts // 3600))
    for ts, n in _rows(con, "SELECT timestamp, sample_count FROM minute_stats WHERE timestamp >= ? AND timestamp < ?",
                       (t0, t1)):
        if int(ts // 3600) not in hourly:              # this hour has no row of its own yet
            days[d(ts)]["hours"] += min(n or 0, 60) / 3600
    seen = {}
    from core.game_detect import is_helper
    for ts, end, kind, who in _rows(
            con, "SELECT timestamp, COALESCE(resolved_at, timestamp), event_type, process_name FROM events "
                 "WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp", (t0, t1)):
        x = days[d(ts)]
        if kind == "spike":
            if ts - seen.get("spike", 0) > 600:        # CPU and GPU of one moment are one jump
                x["spikes"] += 1
            seen["spike"] = ts
        elif kind == "load_period":
            x["heavy"] += 1
        elif kind == "game_session" and who and not is_helper(who):
            x["games"].add(who)
    for s in power or []:
        if s.get("kind") == "crash" and t0 <= s["end"] < t1:
            days[d(s["end"])]["crashes"] += 1
    out = {}
    for k, x in days.items():
        n = x["spikes"] + 3 * x["crashes"]
        x["games"] = sorted(x["games"])
        x["level"] = ("many" if n >= 3 else "some" if n else "calm" if x["hours"] > 0.05 else "none")
        out[k] = x
    return out


def day(year: int, mon: int, dom: int, power=None) -> dict:
    """One day for the banner: averages, peaks and when, what ran, what broke
    the pattern. Empty "hours" = nothing recorded."""
    from hck_stats_engine import history as h
    from hck_stats_engine.game_sessions import sessions
    from hck_stats_engine.load_periods import periods
    a, b = _day_bounds(datetime(year, mon, dom))
    out = {"start": a, "end": b, "stats": {c: h.stats(c, a, b) for c in COMPS}}
    out["hours"] = out["stats"]["cpu"].get("recorded_hours") or 0
    games = defaultdict(int)
    for s in sessions(a, b):
        games[s["process_name"]] += max(1, int((min(s["end"], b) - max(s["timestamp"], a)) / 60))
    out["games"] = sorted(games.items(), key=lambda x: -x[1])
    out["heavy"] = sorted({p["process_name"] for p in periods(a, b)
                           if p.get("process_name") and p["process_name"] not in games})
    sp = []
    for ts, metric, v, base in _rows(_con(), "SELECT timestamp, metric, value, baseline FROM events "
                                             "WHERE event_type = 'spike' AND timestamp >= ? AND timestamp < ? "
                                             "ORDER BY timestamp", (a, b)):
        if sp and ts - sp[-1]["ts"] <= 600:
            if (v or 0) > (sp[-1]["value"] or 0):
                sp[-1].update(metric=metric, value=v, base=base)
            continue
        sp.append({"ts": ts, "metric": metric, "value": v, "base": base})
    out["spikes"] = sp
    out["changes"] = [r[0] for r in _rows(_con(), "SELECT description FROM events WHERE event_type = 'system_change' "
                                                  "AND timestamp >= ? AND timestamp < ?", (a, b)) if r[0]]
    out["crashes"] = [s["end"] for s in power or [] if s.get("kind") == "crash" and a <= s["end"] < b]
    out["sleep_h"] = round(sum(min(s["end"], b) - max(s["start"], a) for s in power or []
                               if s.get("kind") == "sleep" and s.get("start") and s["end"] > a and s["start"] < b)
                           / 3600, 1)
    n = len(sp) + 3 * len(out["crashes"])
    out["level"] = "many" if n >= 3 else "some" if n else "calm" if out["hours"] else "none"
    return out


# ── warmer or cooler than before ──────────────────────────────────────────────
MIN_HOURS = 4


def norm_shift(classify=None, recent_days: int = 7, before_days: int = 30) -> dict:
    """{"delta": °C, "part", "hours"} for the same workloads, the last week
    against the weeks before; {"days_left"} while there is too little before.

    Hours are compared only with hours of the same workload, so a week with
    more gaming does not read as a PC that runs hotter."""
    if classify is None:
        from core.thermal_baseline import thermal_baseline
        classify = thermal_baseline.classify
    now_ = time.time()
    cut = now_ - recent_days * DAY
    con = _con()
    for part in ("cpu", "gpu"):
        col = f"{part}_temp_avg"
        new, old = defaultdict(list), defaultdict(list)
        first = None
        for ts, cpu, gpu, temp, n in _rows(
                con, f"SELECT timestamp, cpu_avg, gpu_avg, {col}, sample_count FROM hourly_stats "
                     f"WHERE timestamp >= ? AND {col} IS NOT NULL ORDER BY timestamp", (cut - before_days * DAY,)):
            if (n or 0) < 1200 or not 15 <= temp <= 110:
                continue
            if part == "cpu" and abs(temp - (35 + (cpu or 0) * 0.5)) < 0.6:
                continue                                    # the old placeholder
            first = first or ts
            (new if ts >= cut else old)[classify(cpu or 0.0, gpu or 0.0)].append(temp)
        if first is None:
            continue
        both = [(min(len(new[b]), len(old[b])), statistics.median(new[b]) - statistics.median(old[b]))
                for b in new if len(new[b]) >= MIN_HOURS and len(old.get(b, ())) >= MIN_HOURS]
        if both:
            w = sum(n for n, _ in both)
            return {"part": part, "delta": round(sum(n * d for n, d in both) / w, 1), "hours": w}
        return {"part": part, "delta": None,
                "days_left": max(1, int(round(recent_days + 3 - (now_ - first) / DAY)))}
    return {"part": None, "delta": None, "days_left": None}


# ── today against a usual day ─────────────────────────────────────────────────
def today() -> dict:
    """{"hours", "usual_hours", "cpu": (today, usual), ..., "peak": {...}, "top"}."""
    from hck_stats_engine import history as h
    now_ = time.time()
    a, _b = _day_bounds(datetime.now())
    con = _con()
    out = {"hours": 0.0, "usual_hours": None, "parts": {}}
    st = {c: h.stats(c, a, now_) for c in COMPS}
    if not st["cpu"].get("has_data"):
        return out
    out["hours"] = round(st["cpu"]["recorded_hours"], 1)
    prev = _rows(con, "SELECT cpu_avg, ram_avg, gpu_avg, uptime_minutes, date_str FROM daily_stats "
                      "WHERE date_str < ? ORDER BY date_str DESC LIMIT 14", (datetime.now().strftime("%Y-%m-%d"),))
    for i, c in enumerate(COMPS):
        v = [(r[i], max(r[3] or 0, 1)) for r in prev if r[i] is not None]
        usual = sum(x * w for x, w in v) / sum(w for _x, w in v) if v else None
        out["parts"][c] = (st[c]["avg"], round(usual, 1) if usual is not None else None)
    if prev:
        out["usual_hours"] = round(statistics.median((r[3] or 0) for r in prev) / 60, 1)
    out["days"] = len(prev)
    hard = _rows(con, "SELECT CAST(timestamp / 3600 AS INTEGER) * 3600, AVG(cpu_avg), AVG(gpu_avg), AVG(ram_avg) "
                      "FROM minute_stats WHERE timestamp >= ? GROUP BY 1 HAVING COUNT(*) >= 10", (a,))
    if hard:
        x = max(hard, key=lambda r: max(r[1] or 0, r[2] or 0))
        out["peak"] = {"ts": x[0], "cpu": x[1], "gpu": x[2], "ram": x[3]}
        from hck_stats_engine.game_sessions import sessions
        g = sessions(x[0], x[0] + 3600)
        if g:
            out["peak"]["who"] = max(g, key=lambda s: s["end"] - s["timestamp"])["process_name"]
        else:
            top = h.top_processes("cpu", x[0], x[0] + 3600, 1)
            out["peak"]["who"] = top[0]["name"] if top else None
    return out


# ── the story of the learning ─────────────────────────────────────────────────
def story(limit: int = 10) -> list:
    """[{"key", "ts", ...}] oldest first: the first record, the first game,
    changes of Windows and the graphics driver, the records of this PC."""
    from hck_stats_engine.history import available_since
    con = _con()
    out = []
    first = available_since()
    if not first:
        return out
    out.append({"key": "first", "ts": first})
    from core.game_detect import is_helper
    games = [r for r in _rows(con, "SELECT timestamp, process_name, COALESCE(resolved_at, timestamp) FROM events "
                                   "WHERE event_type = 'game_session' ORDER BY timestamp")
             if r[1] and not is_helper(r[1])]
    if games:
        out.append({"key": "game", "ts": games[0][0], "who": games[0][1]})
        longest = max(games, key=lambda r: r[2] - r[0])
        if longest[2] - longest[0] >= 3600:
            out.append({"key": "longest", "ts": longest[0], "who": longest[1],
                        "min": int((longest[2] - longest[0]) / 60)})
    hot = _rows(con, "SELECT timestamp, gpu_temp FROM minute_stats WHERE gpu_temp BETWEEN 15 AND 110 "
                     "ORDER BY gpu_temp DESC, timestamp LIMIT 1")
    if hot:
        out.append({"key": "hot", "ts": hot[0][0], "temp": hot[0][1]})
    busy = _rows(con, "SELECT timestamp, uptime_minutes, date_str FROM daily_stats ORDER BY uptime_minutes DESC LIMIT 1")
    if busy and (busy[0][1] or 0) >= 60:
        out.append({"key": "busiest", "ts": datetime.strptime(busy[0][2], "%Y-%m-%d").timestamp() + 43200,
                    "min": int(busy[0][1])})
    for ts, desc, what in _rows(con, "SELECT timestamp, description, process_name FROM events "
                                     "WHERE event_type = 'system_change' ORDER BY timestamp DESC LIMIT 4"):
        out.append({"key": "change", "ts": ts, "text": desc or "", "what": what})
    out.sort(key=lambda e: e["ts"])
    return out[:1] + out[1:][-(limit - 1):]
