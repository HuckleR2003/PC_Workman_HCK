"""core/clock_map.py - where the clocks of this PC really live (2026-12-18).

MSI Afterburner draws the curve a card was given at the factory (voltage and
clock). This is the curve the PC shows in use: how many seconds each clock was
held at each power draw (graphics card) or each load (processor). The live
collector adds one sample every 2 s; only real readings count, and only under
load: a resting chip saves power and says nothing about its limits.

    gpu   x = watts measured by the card (5 W a step), y = MHz (15 a step)
    cpu   x = load in % (5 a step),                    y = MHz (50 a step)

Kept in data/cache/clock_map.json. When a part has more than 40 h, all of it
is halved, so a new cooler or an undervolt shows up after some days; "start
over" (forget) shows it at once.

    add(patch, dt)   from the collector         view(part) -> {"cells": {(x, y): s}, "busy", "limit", ...}
    curve(view)      [(x, middle y)]            facts(view) -> the place where it spends the most time
"""
from __future__ import annotations

import os
import threading
import time

STEP = {"gpu": (5.0, 15.0), "cpu": (5.0, 50.0)}
LOAD_MIN = {"gpu": 30.0, "cpu": 10.0}
FULL_S = 40 * 3600
SAVE_S = 300
ENOUGH_S = 600              # ten minutes make a picture

_lock = threading.Lock()
_data: dict | None = None
_dirty = [False, 0.0]


def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "clock_map.json")


def _empty() -> dict:
    return {"cells": {}, "busy": 0.0, "limit": {}, "since": 0.0}


def _open() -> dict:
    global _data
    if _data is None:
        raw = {}
        try:
            from utils.prefs_io import load_json
            raw = load_json(_path(), {}) or {}
        except Exception:
            pass
        _data = {}
        for part in STEP:
            p, clean = raw.get(part) if isinstance(raw, dict) else None, _empty()
            if isinstance(p, dict):
                try:
                    clean["cells"] = {str(k): float(v) for k, v in (p.get("cells") or {}).items() if len(str(k).split(",")) == 2}
                    clean["limit"] = {str(k): float(v) for k, v in (p.get("limit") or {}).items()}
                    clean["busy"], clean["since"] = float(p.get("busy") or 0), float(p.get("since") or 0)
                except (TypeError, ValueError, AttributeError):
                    clean = _empty()
            _data[part] = clean
    return _data


def sample(part: str, s: dict):
    """(x, y) of one reading, or None when it is not a real one under load."""
    def num(k):
        v = s.get(k)
        return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None
    load = num(f"{part}_load")
    if load is None or load < LOAD_MIN[part]:
        return None
    x, y = (num("gpu_power"), num("gpu_clk_gr")) if part == "gpu" else (load, num("cpu_mhz"))
    if part == "gpu" and not s.get("gpu_ok"):
        return None
    return (x, y) if x is not None and y is not None else None


def add(patch: dict, dt: float = 2.0, now: float | None = None) -> None:
    now = time.time() if now is None else now
    dt = dt if 0 < dt <= 10 else 2.0
    with _lock:
        d = _open()
        for part, (sx, sy) in STEP.items():
            at = sample(part, patch)
            if at is None:
                continue
            p = d[part]
            key = f"{int(at[0] // sx)},{int(at[1] // sy)}"
            p["cells"][key] = p["cells"].get(key, 0.0) + dt
            p["busy"] += dt
            p["since"] = p["since"] or now
            for why in patch.get(f"{part}_limit") or ():
                p["limit"][why] = p["limit"].get(why, 0.0) + dt
            if p["busy"] > FULL_S:
                p["cells"] = {k: v / 2 for k, v in p["cells"].items() if v >= 8}
                p["limit"] = {k: v / 2 for k, v in p["limit"].items()}
                p["busy"] = sum(p["cells"].values())
            _dirty[0] = True
        due = _dirty[0] and now - _dirty[1] > SAVE_S
    if due:
        save(now)


def save(now: float | None = None) -> None:
    with _lock:
        if _data is None or not _dirty[0]:
            return
        import copy
        out = copy.deepcopy(_data)
        _dirty[0], _dirty[1] = False, time.time() if now is None else now
    for p in out.values():
        p["cells"] = {k: round(v, 1) for k, v in p["cells"].items()}
    try:
        from utils.prefs_io import save_json
        os.makedirs(os.path.dirname(_path()), exist_ok=True)
        save_json(_path(), out)
    except Exception as e:
        print(f"[clock_map] not saved: {e}")


def forget(part: str) -> None:
    with _lock:
        _open()[part] = _empty()
        _dirty[0] = True
    save()


def view(part: str) -> dict:
    sx, sy = STEP[part]
    with _lock:
        p = _open()[part]
        cells = {tuple(int(v) for v in k.split(",")): s for k, s in p["cells"].items()}
        return {"part": part, "cells": cells, "busy": p["busy"], "limit": dict(p["limit"]), "since": p["since"],
                "sx": sx, "sy": sy, "coarse": False}


def from_history(rows) -> dict:
    """The processor's map from the saved history (one sample in 5 minutes),
    for the first days. The clock was the base clock in old rows: a value that
    repeats to the last digit is not a measurement."""
    sx, sy = STEP["cpu"]
    good = [(float(r["cpu_load"]), float(r["cpu_mhz"])) for r in rows or []
            if (r.get("cpu_load") or -1) >= LOAD_MIN["cpu"] and (r.get("cpu_mhz") or -1) > 0]
    seen: dict = {}
    for _, y in good:
        seen[y] = seen.get(y, 0) + 1
    cells: dict = {}
    n = 0
    for x, y in good:
        if seen[y] > 3:
            continue
        k = (int(x // sx), int(y // sy))
        cells[k] = cells.get(k, 0.0) + 300.0
        n += 1
    return {"part": "cpu", "cells": cells, "busy": n * 300.0, "limit": {}, "since": 0.0, "sx": sx, "sy": sy, "coarse": True}


def curve(v: dict, least_s: float = 10.0) -> list:
    """The middle clock for every column with enough time in it."""
    cols: dict = {}
    for (x, y), s in v["cells"].items():
        cols.setdefault(x, []).append((y, s))
    out = []
    for x in sorted(cols):
        total = sum(s for _, s in cols[x])
        if total < least_s:
            continue
        half, run = total / 2, 0.0
        for y, s in sorted(cols[x]):
            run += s
            if run >= half:
                out.append(((x + 0.5) * v["sx"], (y + 0.5) * v["sy"]))
                break
    return out


def facts(v: dict) -> dict:
    """{"x", "y"} the most usual place, {"top"} the highest clock held for a
    minute in all, {"limited", "why"} the share of time something held it."""
    if not v["cells"] or v["busy"] <= 0:
        return {}
    cells = v["cells"]                          # with its neighbours, so one lucky cell does not win over a cloud
    x, y = max(cells, key=lambda c: (sum(cells.get((c[0] + i, c[1] + j), 0.0) for i in (-1, 0, 1) for j in (-1, 0, 1)), cells[c]))
    by_y: dict = {}
    for (_, cy), s in v["cells"].items():
        by_y[cy] = by_y.get(cy, 0.0) + s
    run, top = 0.0, max(by_y)
    for cy in sorted(by_y, reverse=True):
        run += by_y[cy]
        if run >= 60:
            top = cy
            break
    why, held = max(v["limit"].items(), key=lambda kv: kv[1]) if v["limit"] else ("", 0.0)
    return {"x": (x + 0.5) * v["sx"], "y": (y + 0.5) * v["sy"], "top": (top + 0.5) * v["sy"],
            "why": why, "limited": min(1.0, held / v["busy"])}
