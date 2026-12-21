"""core.memory_integrity - Windows 11's Memory Integrity and what it cost in
this PC's own games (2026-12-05).

From the November 2026 update (KB5132061, after the October preview
KB5127936) Windows turns Memory Integrity (HVCI, Core isolation) on by
itself on eligible 25H2/26H2 PCs, gradually, unless the user had turned it
off. Reviews: usually under 5% FPS in games, around 10% in some, 1% lows
sometimes more than 10% lower, most in CPU-limited games.

What PC Workman adds:
- the state, read from the registry (no WMI): on / off;
- the day it changed, through core/system_changes (the same list as Windows
  and driver updates, with a health snapshot);
- the FPS of every game session measured through RTSS, kept small in
  data/cache/game_fps.jsonl, so "did it cost me FPS?" is answered from this
  PC's own games: average FPS and 1% low before and after the change.

It never turns the setting on or off: that is the user's choice between
security and frame rate, made in Windows Security.

    state() -> "on" | "off"
    record_session(game, ts, avg_fps, low1, low01)
    before_after(change_ts, sessions) -> [{"game", "before", "after", ...}]
    report(now) -> {"state", "change", "games"}
"""
from __future__ import annotations

import json
import os
import time

KEY = r"SYSTEM\CurrentControlSet\Control\DeviceGuard\Scenarios\HypervisorEnforcedCodeIntegrity"
SETTINGS_URI = "windowsdefender://coreisolation"
MAX_LINES = 3000
# sessions shorter than this say little about a game's frame rate
MIN_SESSION_S = 300
# a game needs this many sessions on each side to be compared
MIN_SESSIONS = 1
COMPARE_DAYS = 30


def state() -> str:
    """"on" when Windows has Memory Integrity enabled, else "off" (also when
    the key is missing: never configured means off)."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, KEY) as k:
            v = winreg.QueryValueEx(k, "Enabled")[0]
        return "on" if int(v) == 1 else "off"
    except Exception:
        return "off"


# ── FPS of game sessions ──────────────────────────────────────────────────────

def _fps_path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "game_fps.jsonl")


def record_session(game: str, ts: float, seconds: float, avg_fps, low1=None, low01=None,
                   path: str | None = None) -> bool:
    """One line per game session with an FPS reading (RTSS). Short sessions
    and sessions without FPS are not kept."""
    if not game or not avg_fps or seconds < MIN_SESSION_S:
        return False
    path = path or _fps_path()
    row = {"ts": round(float(ts), 1), "game": game, "s": int(seconds),
           "fps": round(float(avg_fps), 1),
           "low1": round(float(low1), 1) if low1 else None,
           "low01": round(float(low01), 1) if low01 else None,
           "hvci": state()}
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        try:
            if os.path.getsize(path) > MAX_LINES * 160:
                with open(path, encoding="utf-8") as f:
                    keep = f.readlines()[-(MAX_LINES // 2):]
                with open(path, "w", encoding="utf-8") as f:
                    f.writelines(keep)
        except OSError:
            pass
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        return True
    except Exception:
        return False


def sessions(path: str | None = None) -> list:
    path = path or _fps_path()
    out = []
    try:
        with open(path, encoding="utf-8") as f:
            for ln in f:
                try:
                    out.append(json.loads(ln))
                except Exception:
                    continue
    except OSError:
        pass
    return out


def _pct(a, b):
    return round((b - a) / a * 100, 1) if a and b else None


def before_after(change_ts: float, rows: list, days: int = COMPARE_DAYS) -> list:
    """Per game played on both sides of the change (within `days`): average
    FPS and 1% low before and after, and the change in %. Weighted by
    session length. Most played first."""
    span = days * 86400
    by = {}
    for r in rows or []:
        ts = r.get("ts") or 0
        if change_ts - span <= ts < change_ts:
            side = "before"
        elif change_ts <= ts < change_ts + span:
            side = "after"
        else:
            continue
        by.setdefault(r.get("game"), {"before": [], "after": []})[side].append(r)
    out = []
    for game, s in by.items():
        if len(s["before"]) < MIN_SESSIONS or len(s["after"]) < MIN_SESSIONS:
            continue

        def avg(side, key):
            pts = [(x.get(key), x.get("s") or 1) for x in s[side] if x.get(key)]
            w = sum(p[1] for p in pts)
            return round(sum(v * n for v, n in pts) / w, 1) if w else None
        fb, fa = avg("before", "fps"), avg("after", "fps")
        lb, la = avg("before", "low1"), avg("after", "low1")
        out.append({"game": game, "sessions": (len(s["before"]), len(s["after"])),
                    "fps": (fb, fa), "fps_pct": _pct(fb, fa),
                    "low1": (lb, la), "low1_pct": _pct(lb, la),
                    "minutes": int(sum((x.get("s") or 0) for x in s["before"] + s["after"]) / 60)})
    out.sort(key=lambda g: -g["minutes"])
    return out


def last_change():
    """{"ts", "before", "after"} of the newest recorded change, or None."""
    try:
        from core.system_changes import history
        for c in history():
            if c.get("what") == "memory_integrity":
                return c
    except Exception:
        pass
    return None


def report(now: float | None = None) -> dict:
    ch = last_change()
    games = before_after(ch["ts"], sessions()) if ch else []
    return {"state": state(), "change": ch, "games": games,
            "measured_sessions": len(sessions())}


def describe_games(games: list, lang: str = "pl", n: int = 4) -> list:
    """Lines like "RimWorld: 60 → 55 FPS (-8%), 1% low 45 → 39 (-13%)"."""
    out = []
    for g in games[:n]:
        fb, fa = g["fps"]
        s = f"{g['game']}: {fb:.0f} → {fa:.0f} FPS ({g['fps_pct']:+.0f}%)"
        lb, la = g["low1"]
        if lb and la:
            s += f", 1% low {lb:.0f} → {la:.0f} ({g['low1_pct']:+.0f}%)"
        out.append(s)
    return out
