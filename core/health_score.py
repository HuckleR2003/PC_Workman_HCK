"""core.health_score - one health score from what is actually known
(2026-11-20; the single source since 2026-11-28).

My PC's "Health score 95" came from a formula on the live load. This one is
built from the findings hck_GPT already reads (core/pc_insight): seven parts,
each with a score 0-100, a reason and the place where it is fixed. A part
with no data is left out of the total instead of being counted as fine.

    score(data) -> {"total": 87, "parts": [{"key", "score", "why", "go",
                                             "factors": [...]}, ...]}

2026-11-28: the ONE health score. hck_GPT's "system health" and Monitoring &
Alerts each had a formula of their own (the chat's was on the load of that
second and answered "EXCELLENT 100/100" on a PC whose RAM reached 99.9% every
day). They now read this. Each part also lists its FACTORS, what moved the
score and how far, for the bars in the Health report and the Health centre:

    {"key": "ram_75", "value": 0.43, "fill": 0.57, "state": "warn"}

`fill` is how good the factor is (1 = no problem), `state` is ok/warn/bad,
`value` is the raw number the label is written with.

Memory now counts how long the RAM was under pressure in the last 7 days
(minute history), not only its average: an 8 GB PC at 75% on average spent
43% of its time above 75%.

`data` is what collect() gathers; score() is pure, so the rules are tested
without touching the PC.
"""
from __future__ import annotations

import time

WEIGHTS = {"stability": 25, "drives": 20, "temps": 20, "memory": 20,   # memory 15 -> 20 (Marcin, 2026-11-28)
           "drivers": 10, "startup": 10, "software": 10}

# where each part is fixed (page ids of the main window)
GO = {"stability": "stability", "drives": "process_center", "temps": "activity_hardware",
      "memory": "upgrade_readiness", "drivers": "first_setup", "startup": "startup_manager",
      "software": "cleanup"}

# minutes of history the RAM pressure needs before it counts (2 h)
PRESSURE_MIN_MINUTES = 120


def collect() -> dict:
    """Everything score() needs. Slow (the event log, the drives): call it
    from a background thread."""
    data = {"findings": [], "gaming": {}, "disks": []}
    try:
        from core.pc_insight import findings, gaming_profile, disks
        data["findings"] = findings(deep=True)
        data["gaming"] = gaming_profile()
        data["disks"] = disks()
    except Exception:
        pass
    # programs and their leftovers in AppData (2026-11-22, core/system_footprint)
    try:
        from core.system_footprint import footprint
        data["footprint"] = footprint()
    except Exception:
        pass
    # how long the RAM was under pressure in the last 7 days (2026-11-28)
    try:
        from hck_stats_engine import history
        now = time.time()
        data["ram_pressure"] = history.share_above("ram", now - 7 * 86400, now, (75.0, 90.0))
    except Exception:
        pass
    return data


# with something ignored a part gets its points back, but not all of them, and
# the total never says 100 (core/ignored, 2026-12-18)
IGNORED_PART = 90
IGNORED_TOTAL = 99


def _by_code(findings) -> dict:
    """What counts; the ignored findings are handled on their own."""
    return {f["code"]: f.get("data") or {} for f in findings or [] if not f.get("ignored")}


def _state(fill: float) -> str:
    return "ok" if fill >= 0.8 else "warn" if fill >= 0.5 else "bad"


def _f(key, value, fill, ignored=False) -> dict:
    fill = max(0.0, min(1.0, float(fill)))
    out = {"key": key, "value": value, "fill": round(fill, 3), "state": _state(fill)}
    return {**out, "ignored": True} if ignored else out


def _given_back(s: float) -> int:
    """Half of what an ignored choice cost, at most IGNORED_PART."""
    return min(IGNORED_PART, round((s + 100) / 2))


def score(data: dict) -> dict:
    f = _by_code(data.get("findings"))
    left = {x["code"]: x.get("data") or {} for x in data.get("findings") or [] if x.get("ignored")}
    parts = []

    # stability: the Windows event log (no log, no score)
    off = next((k for k in ("hw_errors", "restarts") if k in left), None)
    if off or any(k in f for k in ("hw_errors", "disk_errors", "restarts", "no_errors")):
        if "hw_errors" in f:
            s, why = 30, "hw_errors"
        elif "disk_errors" in f:
            s, why = 40, "disk_errors"
        elif "restarts" in f:
            s, why = 70, "restarts"
        elif off:
            s, why = IGNORED_PART, "ignored"
        else:
            s, why = 100, "no_errors"
        err = f.get(why) or left.get(off) or {}
        # one sudden shutdown is below the threshold of 2 but not "none"
        if why == "no_errors" and int(err.get("restart", 0) or 0) == 1:
            why = "one_restart"
        n_hw = int(err.get("whea", 0) or 0) + int(err.get("bsod", 0) or 0)
        n_disk = int(err.get("disk", 0) or 0) + int(err.get("ntfs", 0) or 0)
        n_rst = int(err.get("restart", 0) or 0)
        parts.append({"key": "stability", "score": s, "why": why, "factors": [
            _f("hw_errors", n_hw, 1.0 if n_hw == 0 else 0.9 if "hw_errors" in left else 0.2,
               "hw_errors" in left),
            _f("disk_errors", n_disk, 1.0 if n_disk == 0 else 0.3),
            _f("restarts", n_rst, 1.0 if n_rst == 0 else 0.9 if "restarts" in left else
               0.7 if n_rst < 2 else 0.5, "restarts" in left),
        ]})

    # drives: SMART state and room on C:
    if data.get("disks") or "c_full" in f or "disk_health" in f:
        if "disk_health" in f:
            s, why = 20, "disk_health"
        elif "c_full" in f:
            s, why = 50, "c_full"
        elif "system_hdd" in f:
            s, why = 75, "system_hdd"
        else:
            s, why = 100, "drives_ok"
        free = (f.get("c_full") or {}).get("free_gb")
        parts.append({"key": "drives", "score": s, "why": why, "factors": [
            _f("disk_health", "disk_health" not in f, 0.1 if "disk_health" in f else 1.0),
            _f("c_free", free, 1.0 if free is None else free / 15.0),
            _f("system_ssd", "system_hdd" not in f, 0.6 if "system_hdd" in f else 1.0),
        ]})

    # temperatures: the GPU in recorded gaming
    gp = data.get("gaming") or {}
    t = gp.get("gpu_temp_max")
    if t:
        s = 100 if t < 75 else 80 if t < 82 else 55 if t < 88 else 30
        parts.append({"key": "temps", "score": s, "why": "gpu_temp", "value": t, "factors": [
            _f("gpu_game_max", t, s / 100),
        ]})

    # memory: how long the RAM was under pressure (minute history), size,
    # XMP, virtual memory. Without 2 h of history: the 7-day average rule.
    rp = data.get("ram_pressure") or {}
    sh = rp.get("share") or {}
    has_pressure = int(rp.get("minutes", 0) or 0) >= PRESSURE_MIN_MINUTES
    if has_pressure or "ram_small" in f or "ram_ok" in f:
        factors = []
        if has_pressure:
            s75, s90 = float(sh.get(75.0, 0) or 0), float(sh.get(90.0, 0) or 0)
            s = 100 - round(40 * s75) - round(60 * s90)
            if "ram_small" in f:
                s -= 15
            why = "ram_pressure" if (s75 >= 0.25 or s90 >= 0.05) else \
                ("ram_small" if "ram_small" in f else "ram_ok")
            factors += [_f("ram_75", s75, 1 - s75), _f("ram_90", s90, 1 - 4 * s90)]
        else:
            s = 60 if "ram_small" in f else 100
            why = "ram_small" if "ram_small" in f else "ram_ok"
        gb = (f.get("ram_small") or f.get("ram_ok") or {}).get("gb")
        if gb:
            factors.append(_f("ram_size", round(gb), 0.5 if "ram_small" in f else 1.0))
        if "xmp_off" in f:
            s -= 10
            why = why if why in ("ram_small", "ram_pressure") else "xmp_off"
        factors.append(_f("xmp", "xmp_off" not in f, 0.6 if "xmp_off" in f else 1.0))
        if "no_pagefile" in f:
            s = min(s, 50)
            why = "no_pagefile"
        factors.append(_f("pagefile", "no_pagefile" not in f, 0.3 if "no_pagefile" in f else 1.0))
        parts.append({"key": "memory", "score": max(s, 0), "why": why, "factors": factors,
                      "value": round(float(sh.get(75.0, 0) or 0) * 100) if has_pressure else None})

    # drivers: the graphics driver's age
    if "gpu_driver" in f or "gpu_driver" in left:
        m = (f.get("gpu_driver") or left.get("gpu_driver") or {}).get("months", 0)
        s = 100 if m < 6 else 85 if m < 12 else 60 if m < 24 else 40
        ign = "gpu_driver" in left
        s = _given_back(s) if ign else s
        parts.append({"key": "drivers", "score": s, "why": "ignored" if ign else "gpu_driver", "value": m, "factors": [
            _f("driver_age", m, s / 100, ign),
        ]})

    # startup: programs that slow the boot
    if "startup_heavy" in f or "startup_heavy" in left:
        n = (f.get("startup_heavy") or left.get("startup_heavy") or {}).get("n", 0)
        s = max(50, 100 - n * 8)
        ign = "startup_heavy" in left
        s = _given_back(s) if ign else s
        parts.append({"key": "startup", "score": s, "why": "ignored" if ign else "startup_heavy",
                      "value": n, "factors": [_f("startup_n", n, s / 100, ign)]})
    elif data.get("findings"):
        parts.append({"key": "startup", "score": 100, "why": "startup_ok",
                      "factors": [_f("startup_n", 0, 1.0)]})

    # software: how much has piled up (programs, leftovers, the install's age)
    fp = data.get("footprint")
    if fp:
        s, n_left = 100, len(fp.get("leftovers") or [])
        age = (fp.get("windows") or {}).get("age_days") or 0
        progs = fp.get("programs", 0) or 0
        if progs >= 150:
            s -= 15
        s -= 20 if n_left >= 60 else 10 if n_left >= 30 else 0
        if age >= 3 * 365:
            s -= 15
        parts.append({"key": "software", "score": s,
                      "why": "software_heavy" if s < 100 else "software_ok",
                      "value": n_left, "factors": [
                          _f("programs", progs, 0.7 if progs >= 150 else 1.0),
                          _f("leftovers", n_left, 0.5 if n_left >= 60 else 0.75 if n_left >= 30 else 1.0),
                          _f("win_age", round(age / 365, 1), 0.6 if age >= 3 * 365 else 1.0),
                      ]})

    for p in parts:
        p["go"] = GO[p["key"]]
    weight = sum(WEIGHTS[p["key"]] for p in parts)
    total = round(sum(p["score"] * WEIGHTS[p["key"]] for p in parts) / weight) if weight else None
    # process_up never lowered the score, so ignoring it does not touch it
    gone = [k for k in ("hw_errors", "restarts", "gpu_driver", "startup_heavy") if k in left]
    if gone and total is not None:
        total = min(total, IGNORED_TOTAL)
    return {"total": total, "parts": parts, "ignored": gone}


_cache = {"ts": 0.0, "scored": None}


def cached_score(max_age: float = 1800.0) -> dict:
    """score(collect()) reused for max_age seconds. collect() reads the
    event log and the drives (seconds), so the chat and the Monitoring page
    share one result instead of each paying for it. Off the UI thread."""
    import threading
    lock = _cache.setdefault("lock", threading.Lock())
    with lock:
        if _cache["scored"] is not None and time.time() - _cache["ts"] < max_age:
            return _cache["scored"]
    s = score(collect())
    with lock:
        _cache["ts"], _cache["scored"] = time.time(), s
    return s


def forget() -> None:
    """Something was ignored or brought back: count again at the next question."""
    _cache["ts"], _cache["scored"] = 0.0, None
    _cache["gen"] = generation() + 1


def generation() -> int:
    """Grows with every forget(): whoever shows findings knows they are old."""
    return _cache.get("gen", 0)


def verdict(total) -> str:
    """excellent / good / fair / poor / unknown, the same words everywhere."""
    if total is None:
        return "unknown"
    return "excellent" if total >= 90 else "good" if total >= 75 else "fair" if total >= 55 else "poor"


def worst_factors(scored: dict, n: int = 6) -> list:
    """The factors that cost the most, worst first, each with its part key:
    [{"part", "key", "value", "fill", "state"}, ...]. Factors with no
    problem come last and only fill the list when there is room."""
    out = []
    for p in scored.get("parts") or []:
        for fc in p.get("factors") or []:
            out.append({"part": p["key"], **fc})
    out.sort(key=lambda x: (x["fill"], -WEIGHTS.get(x["part"], 0)))
    return out[:n]
