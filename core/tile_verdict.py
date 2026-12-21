"""core.tile_verdict - the line under each dashboard tile (2026-12-13).

It said "✓ All good · Standard load", from the load of that second and the same
limits for every PC. 60% of RAM is a quiet evening on one machine and a record
on another. Now the line compares the last half a minute with what THIS PC
usually does (the minute history, up to 7 days) and says both:

    ✓ Normal · usually up to 35%
    ▲ Above usual · usually up to 35%
    ⚠ Always high · usually 88%        memory that never comes down
    ⚠ Hot · 92°C                       measured only, never the estimate
    Learning your normal · 2 of 5 h

"Usually" is the 90th percentile: nine minutes out of ten are below it.
A busy processor or graphics card is work, not a fault, so it is never ⚠.
"""
from __future__ import annotations

import threading
import time

NEED_MIN = 300            # minutes of history before there is a norm
REFRESH_S = 600
MARGIN = 8.0              # points above the norm before it is "more"
HOT = {"cpu": 90.0, "gpu": 85.0}
RAM_FULL = 93.0
RAM_ALWAYS = 85.0

GREEN, YELLOW, AMBER, GREY = "#10b981", "#eab308", "#f59e0b", "#94a3b8"

TEXT = {
    "pl": {"ok": "✓ W normie · zwykle do {p90}%", "more": "▲ Więcej niż zwykle · do {p90}%",
           "always": "⚠ Stale wysoko · zwykle {p50}%", "full": "⚠ Prawie pełna · {v}%",
           "hot": "⚠ Gorąco · {t}°C", "learn": "Poznaję normę · {h} z {need} h"},
    "en": {"ok": "✓ Normal · usually up to {p90}%", "more": "▲ Above usual · up to {p90}%",
           "always": "⚠ Always high · usually {p50}%", "full": "⚠ Almost full · {v}%",
           "hot": "⚠ Hot · {t}°C", "learn": "Learning normal · {h} of {need} h"},
}
COLOR = {"ok": GREEN, "more": YELLOW, "always": AMBER, "full": AMBER, "hot": AMBER, "learn": GREY}

_norms: dict = {}
_read_at = float("-inf")
_busy = threading.Lock()


def norm_of(values: list) -> dict:
    v = sorted(float(x) for x in values if x is not None)
    if not v:
        return {"n": 0}
    return {"n": len(v), "p50": v[len(v) // 2], "p90": v[min(len(v) - 1, int(len(v) * .9))]}


def read_norms() -> dict:
    """From the minute history. Off the window's thread."""
    from hck_stats_engine.db_manager import db_manager
    con = db_manager.get_connection()
    if not con:
        return {}
    rows = con.execute("SELECT cpu_avg, ram_avg, gpu_avg FROM minute_stats WHERE timestamp <= ?",
                       (time.time(),)).fetchall()
    return {k: norm_of([r[i] for r in rows]) for i, k in enumerate(("cpu", "ram", "gpu"))}


def norms() -> dict:
    """What is known now; asks for a fresh reading in the background."""
    global _read_at
    if time.monotonic() - _read_at > REFRESH_S and _busy.acquire(blocking=False):
        _read_at = time.monotonic()

        def work():
            try:
                _norms.update(read_norms())
            except Exception:
                pass
            finally:
                _busy.release()
        threading.Thread(target=work, daemon=True, name="tile-norms").start()
    return _norms


def judge(key: str, recent: list, norm: dict | None, temp: float | None = None) -> tuple:
    """(kind, numbers). recent = the last half a minute, so one busy second
    does not flip the line. temp = a measured temperature or None."""
    v = sum(recent) / len(recent) if recent else 0.0
    n = dict(norm or {"n": 0})
    out = {"v": round(v), "t": round(temp or 0), "h": n["n"] // 60, "need": NEED_MIN // 60,
           "p50": round(n.get("p50", 0)), "p90": max(1, round(n.get("p90", 0)))}
    if temp and temp >= HOT.get(key, 1000):
        return "hot", out
    if key == "ram" and v >= RAM_FULL:
        return "full", out
    if n["n"] < NEED_MIN:
        return "learn", out
    if key == "ram" and n["p50"] >= RAM_ALWAYS and v >= RAM_ALWAYS:
        return "always", out
    return ("more" if v > n["p90"] + MARGIN else "ok"), out


def line(key: str, recent: list, lang: str = "pl", temp: float | None = None, norm=None) -> tuple:
    """(text, colour) for a tile."""
    kind, n = judge(key, recent, norm if norm is not None else norms().get(key), temp)
    return TEXT["pl" if lang == "pl" else "en"][kind].format(**n), COLOR[kind]
