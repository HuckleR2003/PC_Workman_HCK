"""core.power_timeline - when the PC was off or asleep, from Windows' own log (2026-11-28).

The history charts left blank holes where nothing was recorded, and on a PC
used now and then the holes took most of the chart. PC Workman records a
sleep only while it runs (core/scheduler._record_sleep); for the time it
was closed it knew nothing. Windows does: the System event log keeps every
start, shutdown, sleep and wake for weeks.

    sleep   Power-Troubleshooter 1 carries SleepTime and WakeTime itself;
            Kernel-Power 42 (going to sleep) is the fallback start;
            Kernel-Power 506 / 507: Modern Standby (laptops) in and out
    off     Kernel-General 13 / EventLog 6006 (shutdown) -> Kernel-General 12
            / EventLog 6005 (start)
    crash   a start after Kernel-Power 41 / EventLog 6008 (the previous
            shutdown was unexpected: power loss, freeze, hard reset)

Reading the log changes nothing. Off Windows, or without pywin32, the list
is empty and the charts keep their old blank gaps.
"""
from __future__ import annotations

import re
import threading
import time
from datetime import datetime, timezone
from typing import List, Optional

_CACHE = {"t": 0.0, "days": 0, "spans": []}
_LOCK = threading.Lock()
TTL_S = 600

_IDS = (1, 12, 13, 41, 42, 506, 507, 6005, 6006, 6008)
_RX_ID = re.compile(r"<EventID[^>]*>(\d+)</EventID>")
_RX_PROV = re.compile(r"<Provider Name='([^']+)'")
_RX_TIME = re.compile(r"<TimeCreated SystemTime='([^']+)'")
_RX_DATA = re.compile(r"<Data Name='(\w+)'>([^<]*)</Data>")


def _iso(s: str) -> Optional[float]:
    """'2026-11-25T12:25:20.7566098Z' -> epoch seconds."""
    if not s:
        return None
    s = s.strip().rstrip("Z")
    if "." in s:
        head, frac = s.split(".", 1)
        s = head + "." + (frac + "000000")[:6]
    try:
        fmt = "%Y-%m-%dT%H:%M:%S.%f" if "." in s else "%Y-%m-%dT%H:%M:%S"
        return datetime.strptime(s, fmt).replace(tzinfo=timezone.utc).timestamp()
    except ValueError:
        return None


def parse_event(xml: str) -> Optional[dict]:
    m = _RX_ID.search(xml or "")
    p = _RX_PROV.search(xml or "")
    tm = _RX_TIME.search(xml or "")
    if not (m and p and tm):
        return None
    ts = _iso(tm.group(1))
    if ts is None:
        return None
    return {"id": int(m.group(1)), "prov": p.group(1), "ts": ts,
            "data": dict(_RX_DATA.findall(xml))}


def _read_events(days: int) -> list:
    try:
        import win32evtlog  # pywin32
    except Exception:
        return []
    ids = " or ".join(f"EventID={i}" for i in _IDS)
    xpath = f"*[System[({ids}) and TimeCreated[timediff(@SystemTime) <= {int(days * 86400000)}]]]"
    out = []
    try:
        q = win32evtlog.EvtQuery("System", win32evtlog.EvtQueryChannelPath, xpath)
        while True:
            batch = win32evtlog.EvtNext(q, 100)
            if not batch:
                break
            for e in batch:
                ev = parse_event(win32evtlog.EvtRender(e, win32evtlog.EvtRenderEventXml))
                if ev:
                    out.append(ev)
    except Exception:
        return out
    return out


def build_spans(events: list) -> List[dict]:
    """Events (any order) -> [{"kind": "off"|"sleep"|"crash", "start", "end"}].

    "crash" has start None when nothing tells when the power went; the
    chart then starts it at the last recorded minute."""
    evs = sorted(events, key=lambda e: e["ts"])
    spans: List[dict] = []
    sleep_at = None
    standby_at = None
    off_at = None
    unexpected = False
    for e in evs:
        i, prov, ts = e["id"], e["prov"], e["ts"]
        if i == 42 and "Kernel-Power" in prov:
            sleep_at = ts
        elif i == 1 and "Power-Troubleshooter" in prov:
            a = _iso(e["data"].get("SleepTime", ""))
            a = sleep_at if a is None else a
            b = _iso(e["data"].get("WakeTime", "")) or ts
            if a is not None and b > a:
                spans.append({"kind": "sleep", "start": a, "end": b})
            sleep_at = None
        elif i == 506 and "Kernel-Power" in prov:
            standby_at = ts
        elif i == 507 and "Kernel-Power" in prov:
            if standby_at is not None and ts - standby_at >= 60:
                spans.append({"kind": "sleep", "start": standby_at, "end": ts})
            standby_at = None
        elif (i == 13 and "Kernel-General" in prov) or (i == 6006 and prov == "EventLog"):
            off_at = off_at or ts
        elif (i == 41 and "Kernel-Power" in prov) or (i == 6008 and prov == "EventLog"):
            unexpected = True
        elif (i == 12 and "Kernel-General" in prov) or (i == 6005 and prov == "EventLog"):
            if off_at is not None and ts > off_at:
                spans.append({"kind": "off", "start": off_at, "end": ts})
            elif off_at is None and (unexpected or sleep_at is not None):
                # no shutdown logged before this start: it went down hard
                spans.append({"kind": "crash", "start": sleep_at, "end": ts})
            off_at, sleep_at, unexpected = None, None, False
    # one start logs both 12 and 6005 seconds apart: merge touching spans
    merged: List[dict] = []
    for s in spans:
        if merged and merged[-1]["kind"] == s["kind"] and s["start"] is not None and \
                merged[-1]["end"] >= s["start"] - 5:
            merged[-1]["end"] = max(merged[-1]["end"], s["end"])
        elif merged and s["kind"] == "crash" and merged[-1]["kind"] == "crash" and \
                abs(merged[-1]["end"] - s["end"]) < 120:
            continue
        else:
            merged.append(dict(s))
    return merged


def spans(start: float, end: float, days: int = 35) -> List[dict]:
    """Off / sleep / crash spans overlapping [start, end], cached 10 min."""
    with _LOCK:
        fresh = time.time() - _CACHE["t"] < TTL_S and _CACHE["days"] >= days
        if not fresh:
            _CACHE["spans"] = build_spans(_read_events(days))
            _CACHE["t"] = time.time()
            _CACHE["days"] = days
        all_ = list(_CACHE["spans"])
    return [s for s in all_ if s["end"] >= start and (s["start"] or s["end"]) <= end]


def classify_gap(g0: float, g1: float, power: list, app_sleeps: list = ()) -> dict:
    """What a hole in the recording was: {"kind": "off"|"sleep"|"crash"|"none", ...}.

    The span covering most of the hole wins when it covers at least 60 % of
    it; otherwise PC Workman simply was not running while the PC was on
    ("none"). 30 % was too little (2026-11-28, the built .exe on a fresh
    folder): the day before the first record read "asleep, 23 h 56 min"
    while the PC had slept 7 of those hours and worked the rest. A sleep or
    shutdown PC Workman lived through covers its hole almost whole."""
    best, best_cover = None, 0.0
    cands = list(power) + [{"kind": "sleep", "start": s["start"], "end": s["end"]} for s in app_sleeps]
    inside = []
    for s in cands:
        if s["start"] is None:
            continue
        cover = min(g1, s["end"]) - max(g0, s["start"])
        if cover > 0:
            inside.append(s)
        if cover > best_cover:
            best, best_cover = s, cover
    if best is not None and best_cover >= 0.6 * max(g1 - g0, 1):
        return {"kind": best["kind"], "start": g0, "end": g1}
    # a sudden shutdown has no logged start: it explains the hole only when
    # nothing else happened in it (2026-11-28: the two days before the first
    # record read "sudden shutdown, 2 d" because one ended inside them)
    crash = [s for s in cands if s["start"] is None and g0 < s["end"] <= g1 + 120]
    if crash and not inside:
        return {"kind": "crash", "start": g0, "end": g1}
    return {"kind": "none", "start": g0, "end": g1}
