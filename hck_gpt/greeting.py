"""hck_gpt.greeting - the first message of the chat (2.0.0, 2026-12-19).

A greeting by the hour, the last two days as a chart (ui/components/two_days.py)
and one line about them. Everything comes from the minute history this PC
measured itself. No Tk here: it runs on a worker thread.
"""
from __future__ import annotations

import time
from datetime import datetime

SPAN = 48 * 3600
SLICE = 900                     # a quarter of an hour: 192 points, a calm line
ENOUGH = 60                     # minutes of history below which there is no chart

_HELLO = ((5, "Dobranoc za późno, dzień dobry za wcześnie. Witaj!", "Up late or up early? Welcome!"),
          (12, "Dzień dobry!", "Good morning!"), (18, "Miłego popołudnia!", "Good afternoon!"),
          (22, "Dobry wieczór!", "Good evening!"), (25, "Nocna sesja, szacunek!", "Late night session, respect!"))
AVERAGE = ("średnio", "average")
_DAYS = (("pon.", "wt.", "śr.", "czw.", "pt.", "sob.", "niedz."), ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"))


def hello(lang: str, hour: int) -> str:
    return next((en if lang == "en" else pl) for upto, pl, en in _HELLO if hour < upto)


def day_word(ts: float, now: float, lang: str) -> str:
    """dziś / wczoraj / pt. 18.12"""
    d, n = datetime.fromtimestamp(ts), datetime.fromtimestamp(now)
    back = (n.date() - d.date()).days
    if back == 0:
        return "today" if lang == "en" else "dziś"
    if back == 1:
        return "yesterday" if lang == "en" else "wczoraj"
    return f"{_DAYS[lang == 'en'][d.weekday()]} {d.day}.{d.month:02d}"


def slices(rows, now: float) -> list:
    """[(middle of the slice, cpu, ram, gpu)] in time order; a slice without a
    measurement is not there, so the line breaks where the PC was off."""
    start, box = now - SPAN, {}
    for r in rows:
        k = int((r["timestamp"] - start) // SLICE)
        if 0 <= k < SPAN // SLICE:
            box.setdefault(k, []).append((r["cpu_avg"] or 0, r["ram_avg"] or 0, r["gpu_avg"] or 0))
    return [(start + (k + .5) * SLICE, *(sum(v[i] for v in box[k]) / len(box[k]) for i in range(3))) for k in sorted(box)]


def _app_name(now: float):
    """What kept this PC busy yesterday: load times time."""
    try:
        from hck_stats_engine.query_api import query_api
        rows = query_api.get_process_daily_breakdown(datetime.fromtimestamp(now - 86400).strftime("%Y-%m-%d"), top_n=10)
        best = max(rows, key=lambda r: (r.get("cpu_avg") or 0) * (r.get("total_active_seconds") or 0))
        from core.game_detect import display_name
        return (display_name(best.get("process_name") or "") or best.get("display_name") or best.get("process_name") or "").replace(".exe", "").strip() or None
    except Exception:
        return None


def about(points, minutes: int, app, now: float, lang: str) -> str:
    """One line about the two days."""
    en, said = lang == "en", []
    hours = round(minutes / 60)
    if hours >= 47:
        said.append("It was on for both whole days." if en else "Był włączony przez całe dwie doby.")
    else:
        said.append(f"It was on for {hours} of the 48 hours." if en else f"Był włączony przez {hours} z 48 godzin.")
    top = max(points, key=lambda p: p[1])
    if top[1] >= 40:
        day, at = day_word(top[0], now, lang), datetime.fromtimestamp(top[0] - SLICE / 2).strftime("%H:%M")
        said.append(f"The busiest moment: {day} around {at}, CPU at {top[1]:.0f}%." if en else
                    f"Najwięcej pracy: {day} około {at}, CPU na {top[1]:.0f}%.")
    else:
        said.append("The processor had an easy time." if en else "Procesor miał spokojny czas.")
    if app:
        said.append(f"Yesterday it mostly worked for {app}." if en else f"Wczoraj najwięcej zajmował się programem {app}.")
    return " ".join(said)


def compose(lang: str = "pl", now: float = None, rows=None) -> dict:
    """{"hello": str, "points": [...], "about": str, "now": float}; points is
    empty while there is too little history."""
    now = now or time.time()
    if rows is None:
        try:
            from hck_stats_engine.query_api import query_api
            rows = query_api.get_usage_for_range(now - SPAN, now, max_points=4000)
        except Exception:
            rows = []
    en, first = lang == "en", hello(lang, datetime.fromtimestamp(now).hour)
    if len(rows) < ENOUGH:
        return {"hello": first + (" I am just getting to know this PC. After an hour of measurements, a chart of its last two days will stand here."
                                  if en else " Dopiero poznaję ten komputer. Po godzinie pomiarów stanie tu wykres jego ostatnich dwóch dób."),
                "points": [], "about": "", "now": now}
    points = slices(rows, now)
    return {"hello": first + (" This is how your PC spent the last two days:" if en else " Tak Twój komputer spędził ostatnie dwie doby:"),
            "points": points, "about": about(points, len(rows), _app_name(now) if rows else None, now, lang), "now": now}
