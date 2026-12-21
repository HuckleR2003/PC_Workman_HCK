"""hck_gpt/time_window.py - the time a question asks about (2.0.0 week 2,
2026-12-07).

"Jak wysoka była temperatura wczoraj wieczorem", "co obciążało komputer
ostatniej nocy", "was my pc busy at 3 am", "the last 10 minutes" all got the
state of right now (audit 2.0, pattern 3). The data is already kept: the
DeepMonitor history (a sample every 5 min) and the per-process hourly stats.
This module only turns the words into a window:

    parse(text, now=None) -> {"since", "until", "pl", "en", "kind"} or None

kind: "window" (one span) or "compare" (this week against the one before;
then "prev_since"/"prev_until" hold the earlier span). Text is folded
(lowercase, no Polish letters). A window ending in the future is cut at now.
"""
from __future__ import annotations

import datetime as _dt
import re
import time
import unicodedata

from core.clock import day_start

_PL_DAYPART = {"rano": (6, 12), "rana": (6, 12), "przed poludniem": (6, 12),
               "po poludniu": (12, 18), "popoludniu": (12, 18),
               "wieczorem": (18, 24), "wieczor": (18, 24)}
_EN_DAYPART = {"morning": (6, 12), "afternoon": (12, 18), "evening": (18, 24)}


def _fold(text: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", (text or "").lower())
                if unicodedata.category(c) != "Mn").replace("ł", "l")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s:]", " ", t)).strip()


def _midnight(ts: float) -> float:
    d = _dt.datetime.fromtimestamp(ts)
    return _dt.datetime(d.year, d.month, d.day).timestamp()


def _at(day0: float, hour: int) -> float:
    """A clock hour of the day that starts at day0 (24 = its end)."""
    d = _dt.datetime.fromtimestamp(day0)
    return day_start(day0, 1) if hour >= 24 else d.replace(hour=hour).timestamp()


def _hhmm(ts: float) -> str:
    return _dt.datetime.fromtimestamp(ts).strftime("%H:%M")


def _num(word: str):
    words = {"jedna": 1, "jeden": 1, "jedną": 1, "dwie": 2, "dwa": 2, "trzy": 3, "piec": 5,
             "cztery": 4, "szesc": 6, "siedem": 7, "dziesiec": 10, "czternascie": 14, "pietnascie": 15, "dwadziescia": 20, "trzydziesci": 30,
             "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "fourteen": 14, "ten": 10, "fifteen": 15,
             "twenty": 20, "thirty": 30, "a": 1, "an": 1}
    if word.isdigit():
        return int(word)
    return words.get(word)


def _span(since, until, pl, en, now, kind="window"):
    until = min(until, now)
    if until <= since:
        return None
    return {"since": since, "until": until, "pl": pl, "en": en, "kind": kind}


_DAYS_PL = ("poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela")
_DAY_RX = (r"poniedzial\w*|monday", r"wtor\w*|tuesday", r"srod\w*|wednesday", r"czwart\w*|thursday",
           r"piat(ek|ku)|friday", r"sobot\w*|saturday", r"niedziel\w*|sunday")


def _days_back(t: str, now: float) -> int:
    """"two days ago", "on Monday" (the last one that passed), 0 when neither.
    A weekday counts only next to a past tense: "I buy RAM on Friday" is not
    a question about the history (2026-12-18)."""
    m = re.search(r"\b(\w+) (dni temu|days? ago)\b", t)
    if m and _num(m.group(1)):
        return min(_num(m.group(1)), 366)
    if re.search(r"\b(robil\w*|dzial\w*|byl\w*|mial\w*|gral\w*|did|was|were|happened|played)\b", t):
        today = _dt.datetime.fromtimestamp(now).weekday()
        for i, rx in enumerate(_DAY_RX):
            if re.search(r"\b(" + rx + r")\b", t):
                return (today - i) % 7 or 7
    return 0


def parse(text: str, now: float | None = None):
    now = time.time() if now is None else now
    t = _fold(text)
    today0 = _midnight(now)
    yday0 = day_start(now, -1)

    # this week vs the previous one
    if re.search(r"(ten|tym|obecny|biezacy) tydz\w* .{0,25}(poprzedni|zeszl|ubiegl)|"
                 r"(poprzedni|zeszl|ubiegl)\w* tydz\w* .{0,25}(ten|tym|obecn)|"
                 r"this week\w*.{0,30}(last|previous|prior) week|(last|previous) week.{0,30}this week|"
                 r"tydzien do tygodnia|week over week|week on week|zmienil\w* .{0,16}od (zeszlego )?tygodnia|"
                 r"changed .{0,12}(since last|this) week", t):
        s = now - 7 * 86400
        out = _span(s, now, "z ostatnich 7 dni", "over the last 7 days", now, "compare")
        out.update(prev_since=s - 7 * 86400, prev_until=s,
                   prev_pl="z 7 dni wcześniej", prev_en="the 7 days before")
        return out

    # the last N minutes / hours, the last hour, half an hour
    m = re.search(r"(ostatni\w*|last|past|przez|w ciagu|in the|over the)\s+(\w+)\s*"
                  r"(minut\w*|min\b|minutes?|godzin\w*|godz\b|h\b|hours?)", t)
    if m and _num(m.group(2)):
        n = _num(m.group(2))
        sec = n * (60 if m.group(3).startswith("min") else 3600)
        pl = f"z ostatnich {n} min" if m.group(3).startswith("min") else \
             ("z ostatniej godziny" if n == 1 else f"z ostatnich {n} h")
        en = f"over the last {n} min" if m.group(3).startswith("min") else \
             ("over the last hour" if n == 1 else f"over the last {n} h")
        return _span(now - sec, now, pl, en, now)
    if re.search(r"ostatni\w* godzin\w*|\blast hour\b|past hour|w ciagu godziny", t):
        return _span(now - 3600, now, "z ostatniej godziny", "over the last hour", now)
    if re.search(r"pol godziny|half an hour|30 min", t):
        return _span(now - 1800, now, "z ostatnich 30 min", "over the last 30 min", now)
    # the last N days ("przez ostatnie 7 dni", "last 3 days")
    m = re.search(r"(ostatni\w*|last|past|przez)\s+(\w+)\s+(dni|dnia|days?)\b", t)
    if m and _num(m.group(2)):
        n = _num(m.group(2))
        return _span(now - n * 86400, now, f"z ostatnich {n} dni" if n > 1 else "z ostatniej doby",
                     f"over the last {n} days" if n > 1 else "over the last day", now)

    # a clock hour: "o 3 rano", "o 15", "at 3 am", "at 15:00", "around 2am"
    m = re.search(r"\b(?:o|okolo|at|around|about)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm|rano|w nocy|nad ranem|wieczorem|po poludniu)?\b", t)
    if m and (m.group(2) or m.group(3) or re.search(r"\b(wczoraj\w*|yesterday) (o|at|around|okolo) \d{1,2}$", t) or re.search(r"\b(godzin\w*|o'?clock)\b", t)):
        h = int(m.group(1)) % 24
        suf = m.group(3) or ""
        if suf in ("pm", "wieczorem", "po poludniu") and h < 12:
            h += 12
        if suf == "am" and h == 12:
            h = 0
        back = "wczoraj" in t or "yesterday" in t or _at(today0, h) > now
        start = _at(yday0 if back else today0, h)
        return _span(start, start + 3600, f"około {h:02d}:00 ({_day_word(start, now, 'pl')})",
                     f"around {h:02d}:00 ({_day_word(start, now, 'en')})", now)

    # last night / at night
    if re.search(r"ostatni\w* nocy|dzisiejszej nocy|tej nocy|w nocy|w noc\b|last night|overnight|during the night|at night", t):
        # the night that ended this morning (or the one still going before 6:00)
        return _span(_at(yday0, 22), _at(today0, 6), "z nocy (22:00-6:00)", "overnight (22:00-6:00)", now)

    # yesterday / the day before, with a part of the day
    day0 = None
    if re.search(r"przedwczoraj|day before yesterday", t):
        day0, dpl, den = day_start(now, -2), "przedwczoraj", "the day before yesterday"
    elif re.search(r"\bwczoraj\w*|\byesterday", t):
        day0, dpl, den = yday0, "wczoraj", "yesterday"
    elif re.search(r"\bdzis\w*|\btoday\b|this (morning|afternoon|evening)", t):
        day0, dpl, den = today0, "dziś", "today"
    if day0 is None:
        back = _days_back(t, now)
        if back:
            day0 = day_start(now, -back)
            d = _dt.datetime.fromtimestamp(day0)
            dpl, den = f"{_DAYS_PL[d.weekday()]} {d:%d.%m}", f"{d:%A %d %b}"
    if day0 is not None:
        for word, (a, b) in list(_PL_DAYPART.items()) + list(_EN_DAYPART.items()):
            if re.search(r"\b" + word + r"\b", t):
                return _span(_at(day0, a), _at(day0, b),
                             f"{dpl} {_pl_part(a)} ({a:02d}:00-{b % 24:02d}:00)",
                             f"{den} {_en_part(a)} ({a:02d}:00-{b % 24:02d}:00)", now)
        if day0 == today0:
            if re.search(r"\bco (sie )?(dzis\w* )?(sie )?(robil|dzial)|what (did|has|was|happened)", t):
                return _span(today0, now, "dziś", "today", now)
            return None          # plain "today" stays with the existing period answer
        return _span(day0, day_start(day0, 1), dpl, den, now)
    return None


def _pl_part(a):
    return {6: "rano", 12: "po południu", 18: "wieczorem"}.get(a, "")


def _en_part(a):
    return {6: "morning", 12: "afternoon", 18: "evening"}.get(a, "")


def _day_word(ts, now, lang):
    if ts >= _midnight(now):
        return "dziś" if lang == "pl" else "today"
    return "wczoraj" if lang == "pl" else "yesterday"


def span_text(w: dict, lang: str) -> str:
    """'22:00-06:00' style clock span of a window; "" for a whole day or more
    (its name already says it: "yesterday", "the last 7 days")."""
    if w["until"] - w["since"] >= 86400 - 3601:               # a 23 h day in March too
        return ""
    return f"{_hhmm(w['since'])}-{_hhmm(w['until'])}"
