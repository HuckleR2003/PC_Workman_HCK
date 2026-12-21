"""core.curiosities - small true facts about this PC (2026-12-18).

Not advice and not an alarm: something nice to know. Used by hck_GPT (the
CIEKAWOSTKA strip, at most once a day, and "tell me something about my PC")
and by Monitoring & Learning. Every fact comes from what PC Workman recorded
on this PC; a fact without enough data behind it is simply not there.

    facts()        -> [{"id", "big": (pl, en), "text": (pl, en)}]
    next_fact()    -> the one shown longest ago; remembers that it was shown

The startup fact says time only when Windows itself measured it (its boot
times before and after the change). With 0-4 entries left there is almost
nothing to save, and it says exactly that.
"""
from __future__ import annotations

import os
import time
from datetime import datetime

DAY = 86400.0
FEW_ENTRIES = 4             # this many startup entries or fewer: nothing left to gain
MIN_SAVED_S = 1.0           # a smaller difference between boots is noise
_MONTH_PL = ("sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru")


# ── words ────────────────────────────────────────────────────────────────────
def plural(n: int, one: str, few: str, many: str) -> str:
    n = abs(int(n))
    if n == 1:
        return one
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return few
    return many


def hm(minutes: float) -> str:
    h, m = divmod(int(round(minutes)), 60)
    return f"{h} h {m} min" if h and m else f"{h} h" if h else f"{m} min"


def _date(ts: float) -> tuple:
    d = datetime.fromtimestamp(ts)
    return f"{d.day} {_MONTH_PL[d.month - 1]}", f"{d.day} {d.strftime('%b')}"


def _dec(v: float) -> str:
    return f"{v:.1f}".replace(".", ",")


def _fact(fid, big, pl, en) -> dict:
    return {"id": fid, "big": big if isinstance(big, tuple) else (big, big), "text": (pl, en)}


# ── the startup ──────────────────────────────────────────────────────────────
def startup_fact(on: int | None, summary: dict | None) -> dict | None:
    """Time a cleaner startup saves, measured by Windows, or that nothing is left to gain."""
    s = summary or {}
    before, after = s.get("before_s"), s.get("after_s")
    if before and after and before - after >= MIN_SAVED_S:
        gain, boots = before - after, int(s.get("boots_after") or 0)
        pl = f"Czystszy autostart: Windows wstaje o {_dec(gain)} s szybciej ({before:.0f} s, teraz {after:.0f} s)."
        en = f"A cleaner startup: Windows is ready {gain:.1f} s sooner ({before:.0f} s, now {after:.0f} s)."
        total = gain * boots
        if boots >= 2 and total >= 60:
            pl += f" Przez {boots} {plural(boots, 'start', 'starty', 'startów')} uzbierało się {hm(total / 60)}."
            en += f" Over {boots} starts that adds up to {hm(total / 60)}."
        return _fact("startup", (f"−{_dec(gain)} s", f"−{gain:.1f} s"), pl, en)
    if on is None:
        return None
    if on <= FEW_ENTRIES:
        word = plural(on, "wpis", "wpisy", "wpisów")
        return _fact("startup", str(on),
                     f"W autostarcie {'nie ma żadnego wpisu' if on == 0 else f'{on} {word}'}. Tu nie ma prawie nic do oszczędzenia ;)",
                     f"{'No startup entries' if on == 0 else f'{on} startup ' + ('entry' if on == 1 else 'entries')}. There is almost nothing left to save here ;)")
    return None


# ── from the recorded history ────────────────────────────────────────────────
def _one(con, sql, args=()):
    try:
        r = con.execute(sql, args).fetchone()
        return r[0] if r else None
    except Exception:
        return None


def _rows(con, sql, args=()):
    try:
        return con.execute(sql, args).fetchall()
    except Exception:
        return []


def _game_name(exe: str) -> str:
    try:
        from core.game_detect import display_name
        return display_name(exe)
    except Exception:
        return exe


def game_facts(con, now: float, games: list | None = None) -> list:
    out = []
    if games is None:
        try:
            from core.learned_profile import games as _games
            games = _games(con, now=now)
        except Exception:
            games = []
    if games and games[0]["minutes"] >= 60:
        g = games[0]
        n = g["sessions"]
        out.append(_fact("top_game", hm(g["minutes"]),
                         f"Najdłużej działająca gra z ostatnich 30 dni: {g['name']}, {hm(g['minutes'])} w {n} "
                         f"{'sesji' if n == 1 else 'sesjach'}.",
                         f"The game that ran longest in the last 30 days: {g['name']}, {hm(g['minutes'])} in {n} "
                         f"{'session' if n == 1 else 'sessions'}."))
    names = {g["name"] for g in games}
    best = None
    for ts, end, name in _rows(con, "SELECT timestamp, COALESCE(resolved_at, timestamp), process_name FROM events "
                                    "WHERE event_type = 'game_session' AND timestamp >= ?", (now - 60 * DAY,)):
        if name and (not names or name in names) and (best is None or end - ts > best[0]):
            best = (end - ts, ts, name)
    if best and best[0] >= 2 * 3600:
        pl_d, en_d = _date(best[1])
        out.append(_fact("long_session", hm(best[0] / 60),
                         f"Najdłuższa sesja bez przerwy: {_game_name(best[2])}, {hm(best[0] / 60)} ({pl_d}).",
                         f"The longest single session: {_game_name(best[2])}, {hm(best[0] / 60)} ({en_d})."))
    return out


def rhythm_fact(rhythm: dict | None) -> dict | None:
    r = rhythm or {}
    if (r.get("days_seen") or 0) < 4 or not r.get("busiest") or r.get("quietest") is None:
        return None
    h, q = r["busiest"][0], r["quietest"]
    return _fact("rhythm", f"{h:02d}:00",
                 f"O tej godzinie ten komputer pracuje najczęściej. Najspokojniej jest koło {q:02d}:00. "
                 f"W dniu, w którym jest włączony, działa średnio {_dec(r.get('hours_per_day') or 0)} h.",
                 f"The hour this PC is on most often. The quietest one is around {q:02d}:00. "
                 f"On a day it is used, it runs {r.get('hours_per_day') or 0:.1f} h on average.")


def programs_fact(con, known=None) -> dict | None:
    names = [r[0] for r in _rows(con, "SELECT DISTINCT LOWER(process_name) FROM process_daily_stats") if r[0]]
    if len(names) < 30:
        return None
    if known is None:
        try:
            from hck_gpt.process_library import process_library
            known = process_library.get_process_info
        except Exception:
            known = lambda n: None
    k = sum(1 for n in names if known(n))
    return _fact("programs", str(len(names)),
                 f"Tyle różnych procesów widziałem na tym komputerze. {k} z nich potrafię opisać, zapytaj „co to jest nazwa.exe”.",
                 f"That many different processes ran on this PC. I can describe {k} of them, ask \"what is name.exe\".")


def coolness_fact(stats: dict | None) -> dict | None:
    """The hottest the card got in 30 days: nice to know only while it is fine."""
    s = stats or {}
    t = s.get("temp_max")
    if t is None or not 30 <= t < 80 or (s.get("recorded_hours") or 0) < 10:
        return None
    pl_d, en_d = _date(s["temp_max_ts"])
    return _fact("gpu_peak", f"{t:.0f} °C",
                 f"Cieplej karta graficzna nie miała przez 30 dni ({pl_d}). Do 83 °C, gdzie karty zwykle zwalniają, zostaje {83 - t:.0f} °C zapasu.",
                 f"The hottest the graphics card got in 30 days ({en_d}). That leaves {83 - t:.0f} °C to 83 °C, where cards usually slow down.")


def sleep_fact(power: list | None) -> dict | None:
    sl = [s for s in power or [] if s.get("kind") == "sleep" and s.get("start")]
    h = sum(s["end"] - s["start"] for s in sl) / 3600
    if len(sl) < 3 or h < 5:
        return None
    n = len(sl)
    return _fact("sleeps", f"{h:.0f} h",
                 f"Tyle ten komputer przespał w ostatnich 30 dniach, w {n} drzemkach.",
                 f"That is how long this PC slept in the last 30 days, in {n} naps.")


def _day(date: str) -> tuple:
    """"2026-12-07" -> ("7 gru", "7 Dec")."""
    try:
        return _date(datetime.strptime(date, "%Y-%m-%d").timestamp())
    except ValueError:
        return date, date


def disk_fact(points: list | None) -> dict | None:
    """points: [(date, free, total)] of drive C."""
    p = points or []
    if len(p) < 5:
        return None
    d = (p[-1][1] - p[0][1]) / 1024 ** 3
    if abs(d) < 2:
        return None
    pl_d, en_d = _day(p[0][0])
    if d > 0:
        return _fact("disk", f"+{d:.0f} GB", f"O tyle więcej wolnego miejsca ma dysk C niż {pl_d}.",
                     f"That much more free space on drive C than on {en_d}.")
    return _fact("disk", f"−{-d:.0f} GB", f"O tyle mniej wolnego miejsca ma dysk C niż {pl_d}.",
                 f"That much less free space on drive C than on {en_d}.")


def known_fact(hours: float, since_ts: float | None, now: float) -> dict | None:
    if not hours or hours < 10 or not since_ts:
        return None
    days = max(1, int((now - since_ts) / DAY))
    return _fact("known", f"{hours:.0f} h",
                 f"Tyle pracy tego komputera już poznałem, w {days} {plural(days, 'dzień', 'dni', 'dni')}. Z każdą godziną lepiej wiem, co jest tu normalne.",
                 f"That much of this PC's work I have learned from, in {days} {'day' if days == 1 else 'days'}. Every hour I know better what is normal here.")


def chat_fact(count: int) -> dict | None:
    if count < 25:
        return None
    return _fact("chat", str(count), f"Tyle pytań padło już w tym czacie. Dziennik rozmów zostaje na tym komputerze.",
                 f"That many questions were asked in this chat. The chat log stays on this PC.")


# ── together ─────────────────────────────────────────────────────────────────
def _chat_count() -> int:
    from utils.paths import APP_DIR
    n = 0
    with open(os.path.join(APP_DIR, "data", "logs", "hck_gpt_chat.jsonl"), encoding="utf-8") as f:
        for _ in f:
            n += 1
    return n


def _startup():
    from core import boot_cost
    from core.startup_state import read, on
    ents = read()
    ts = boot_cost.last_startup_change()
    s = boot_cost.boot_summary(change_ts=ts)
    if ts:
        s["boots_after"] = sum(1 for w in boot_cost._load().get("windows", []) if w.get("ts", 0) > ts)
    return startup_fact(None if ents is None else len(on(ents)), s)


def facts(now: float | None = None) -> list:
    """Every fact this PC has enough data for. Reads the disk: worker thread only."""
    now = time.time() if now is None else now
    con = None
    try:
        from hck_stats_engine.db_manager import db_manager
        con = db_manager.get_connection() if db_manager.is_ready else None
    except Exception:
        pass
    power = []
    try:
        from core.power_timeline import spans
        power = spans(now - 30 * DAY, now, days=32)
    except Exception:
        pass

    def _known():
        from core.thermal_baseline import thermal_baseline as tb
        return known_fact(tb.total_observed_hours(), _one(con, "SELECT MIN(timestamp) FROM daily_stats") if con else None, now)

    def _rhythm():
        from core.learned_profile import day_rhythm
        return rhythm_fact(day_rhythm(con, now=now)) if con else None

    def _cool():
        from hck_stats_engine.history import stats
        return coolness_fact(stats("gpu", now - 30 * DAY, now))

    def _disk():
        from core import disk_history
        return disk_fact(disk_history.series((os.environ.get("SystemDrive") or "C:").upper()))

    out = []
    for fn in (_startup, lambda: game_facts(con, now) if con else None, _rhythm, _cool,
               lambda: programs_fact(con) if con else None, lambda: sleep_fact(power), _disk, _known,
               lambda: chat_fact(_chat_count())):
        try:
            got = fn()
        except Exception:
            continue
        out += got if isinstance(got, list) else [got] if got else []
    return out


# ── which one now ────────────────────────────────────────────────────────────
def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "curiosities.json")


def pick(items: list, shown: dict) -> dict | None:
    """Never shown first (in the order of facts()), then the one shown longest ago."""
    return min(items, key=lambda f: shown.get(f["id"], 0)) if items else None


def next_fact(now: float | None = None, items: list | None = None, quiet_days: float = 0.0,
              unasked: bool = False) -> dict | None:
    """The next fact, remembered as shown. quiet_days: skip facts shown within that
    many days (the unasked strip does not repeat itself)."""
    from utils.prefs_io import load_json, update_json
    now = time.time() if now is None else now
    old = load_json(_path(), {}) or {}
    shown = dict(old.get("shown") or {})
    items = facts(now) if items is None else items
    if quiet_days:
        items = [f for f in items if now - shown.get(f["id"], 0) >= quiet_days * DAY]
    f = pick(items, shown)
    if f:
        shown[f["id"]] = now
        update_json(_path(), shown=shown, unasked=now if unasked else old.get("unasked"))
    return f


def shown_today(now: float | None = None) -> bool:
    """A fact was already shown unasked today (kept over restarts)."""
    from utils.prefs_io import load_json
    ts = (load_json(_path(), {}) or {}).get("unasked") or 0
    return _date(ts) == _date(time.time() if now is None else now)


def line(f: dict, lang: str = "en") -> str:
    """One sentence for the chat: the figure first when the text does not hold it."""
    i = 0 if lang == "pl" else 1
    big, text = f["big"][i], f["text"][i]
    return text if big.lstrip("−+") in text else f"{big}. {text}"
