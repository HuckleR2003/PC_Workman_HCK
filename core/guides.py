"""
core/guides.py - the full step-by-step guides, with ticking (2026-12-18)
================================================================================
RAM, processor, graphics card, disk and XMP: the same steps as on pcworkman.dev
(data/guides.json is written by HCK_Labs/scripts/guides/ticklists.py). The
website can only show a list; here the program looks at this PC first
(core/guide_checks.py).

    load()                      {"ram": {title, intro, skip, stages, steps}, ...}
    check(step_id)              what this PC says about one step, or None
    run(guide, on_result)       every check of a guide, one after another (worker thread)
    view(guide, results)        steps with their state, counts, what to start with
    tick(step_id, on)           the user's own tick, with its date
    before_after(guide)         the number before the first change and since the last one

The state of a step:
    ok     the program measured it and it is fine: "CHECKED", cannot be ticked
    todo   the program measured it and sees a problem
    na     does not apply to this PC (a laptop step on a desktop), not counted
    info   a number to look at, the user decides and ticks
    None   the program cannot see it, the user ticks
A missing reading is never green. Nothing here changes a setting of Windows.
Progress lives in settings/guide_progress.json and goes away with "Delete my data".
"""
from __future__ import annotations

import json
import logging
import os
import statistics
import threading
import time

_log = logging.getLogger(__name__)

ORDER = ("ram", "cpu", "gpu", "disk", "xmp")
DAY = 86400.0
CACHE_S = 600.0
IN_ORDER = ("disk", "xmp")       # copy first, BIOS before the test: here the order matters

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_lock = threading.RLock()
_data: dict = {}
_cache: dict = {}


# ── the texts ─────────────────────────────────────────────────────────────────
def load() -> dict:
    if not _data:
        try:
            with open(os.path.join(_ROOT, "data", "guides.json"), encoding="utf-8") as f:
                _data.update(json.load(f))
        except (OSError, ValueError) as ex:
            _log.warning("guides: %r", ex)
    return _data


def guide_of(step_id: str) -> str:
    return step_id.split(".", 1)[0]


# ── what a step may open: a closed list, never a command from the file ────────
OPENS = frozenset({
    "taskmgr.exe", "SystemPropertiesAdvanced.exe", "SystemPropertiesPerformance.exe", "devmgmt.msc",
    "dfrgui.exe", "mdsched.exe", "powercfg.cpl",
    "ms-settings:about", "ms-settings:appsfeatures", "ms-settings:deviceencryption",
    "ms-settings:display-advanced", "ms-settings:display-advancedgraphics", "ms-settings:gaming-gamebar",
    "ms-settings:powersleep", "ms-settings:startupapps", "ms-settings:storagerecommendations",
    "ms-settings:storagesense", "ms-settings:taskbar", "ms-settings:windowsdefender",
    "ms-settings:windowsupdate"})

# the page of PC Workman that does the same job better than a Windows window
GO = {
    "ram.who": "process", "ram.tray": "process", "ram.startup": "startup", "ram.uninstall": "programs",
    "ram.leak": "process", "ram.speed": "xmp", "ram.buy": "upgrade",
    "cpu.idle": "process", "cpu.unknown": "process", "cpu.startup": "startup", "cpu.fans": "fans",
    "cpu.bios": "drivers", "cpu.memory": "xmp", "cpu.buy": "upgrade",
    "gpu.limit": "games", "gpu.driver": "drivers", "gpu.heat": "games", "gpu.power": "stability",
    "gpu.buy": "upgrade",
    "disk.space": "cleanup", "disk.clean": "cleanup", "disk.apps": "programs", "disk.busy": "process",
}


def open_target(target: str, start=None) -> bool:
    """Open a Windows screen from the closed list."""
    if target not in OPENS:
        return False
    start = start or os.startfile
    if not target.startswith("ms-settings:"):
        full = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", target)
        target = full if os.path.exists(full) else target
    try:
        start(target)
        return True
    except OSError as ex:
        _log.warning("guides: cannot open %s: %r", target, ex)
        return False


# ── progress ──────────────────────────────────────────────────────────────────
def _path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = _ROOT
    return os.path.join(APP_DIR, "settings", "guide_progress.json")


def progress() -> dict:
    from utils.prefs_io import load_json
    d = load_json(_path(), {})
    return d if isinstance(d, dict) else {}


def _edit(fn) -> dict:
    from utils.prefs_io import edit_json
    return edit_json(_path(), fn)


def tick(step_id: str, on: bool = True, now: float | None = None) -> None:
    now = time.time() if now is None else now

    def _do(d):
        t = d.setdefault("ticks", {})
        if on:
            t[step_id] = now
            d.setdefault("changed", {})[guide_of(step_id)] = now
        else:
            t.pop(step_id, None)
    _edit(_do)


def _note(step_id: str, state, now: float) -> None:
    """Remember a problem the program saw; when it is gone, the date it went."""
    d = progress()
    seen, fixed = d.get("seen") or {}, d.get("fixed") or {}
    if state == "todo" and (step_id not in seen or step_id in fixed):
        def _do(x):
            x.setdefault("seen", {})[step_id] = now
            x.setdefault("fixed", {}).pop(step_id, None)
        _edit(_do)
    elif state == "ok" and step_id in seen and step_id not in fixed:
        def _do(x):
            x.setdefault("fixed", {})[step_id] = now
            x.setdefault("changed", {})[guide_of(step_id)] = now
        _edit(_do)


# ── looking at this PC ────────────────────────────────────────────────────────
def check(step_id: str, force: bool = False, now: float | None = None) -> dict | None:
    """The answer of this PC, kept ten minutes. A check that fails is "I do not
    know", never green. The same question under two names is asked once."""
    from core import guide_checks as gc
    fn = gc.CHECKS.get(step_id)
    if fn is None:
        return None
    now = time.time() if now is None else now
    with _lock:
        hit = _cache.get(fn)
    if force or hit is None or now - hit[0] > CACHE_S:
        try:
            res = fn()
        except Exception as ex:
            _log.warning("guides: %s: %r", step_id, ex)
            res = None
        hit = (now, res)
        with _lock:
            _cache[fn] = hit
        if res and getattr(fn, "__name__", "") in HEAVY:
            _edit(lambda d: d.setdefault("last", {}).__setitem__(step_id, res))
    if hit[1]:
        _note(step_id, "todo" if hit[1].get("bad") else hit[1]["state"], now)
    return hit[1]


# up to half a minute of disk work: read when its own guide is open, not on every visit
HEAVY = ("disk_clean",)
WAIT = ("updates", "unused", "ram_unused", "gpu_driver", "disk_health", "disk_clean")


def quick(guide: str) -> dict:
    """The checks for a chat answer: the slow ones only when already read."""
    from core import guide_checks as gc
    out = {}
    for s in (load().get(guide) or {}).get("steps") or []:
        fn = gc.CHECKS.get(s["id"])
        with _lock:
            hit = _cache.get(fn)
        if getattr(fn, "__name__", "") in WAIT:
            out[s["id"]] = hit[1] if hit else None
        else:
            out[s["id"]] = check(s["id"])
    return out


def forget(visit: bool = False) -> None:
    """Read everything again: the "Check again" button, and each visit to the
    page, because the user comes back from switching something off. A visit
    keeps the heavy readings until they are ten minutes old or outdated (drop)."""
    from core import guide_checks as gc, unused_programs, windows_care
    with _lock:
        stay = {f: h for f, h in _cache.items() if visit and getattr(f, "__name__", "") in HEAVY}
        _cache.clear()
        _cache.update(stay)
    gc.forget()
    unused_programs.forget()
    windows_care.forget()


def drop(*step_ids) -> None:
    """These answers are out of date, the rest stays."""
    from core import guide_checks as gc
    with _lock:
        for i in step_ids:
            _cache.pop(gc.CHECKS.get(i), None)


def _heavy(step_id: str):
    """What a heavy check said last time, when it has not been read since."""
    from core import guide_checks as gc
    fn = gc.CHECKS.get(step_id)
    if getattr(fn, "__name__", "") not in HEAVY:
        return False
    with _lock:
        hit = _cache.get(fn)
    return False if hit and time.time() - hit[0] <= CACHE_S else True


# seconds, not milliseconds: asked last, so the rest of the page is ready at once
SLOW = ("updates", "startup", "unused", "ram_unused", "memory_speed", "gpu_driver", "disk_health", "disk_clean")


def run(guide: str, on_result=None, stop=None, light: bool = False) -> dict:
    """Every check of one guide. on_result(step_id, result) after each, so the
    page can light the rows one by one. Call it on a worker thread. light: only
    the count for a tab is needed, so a heavy check keeps its last answer."""
    from core import guide_checks as gc
    out = {}

    def _slow(s):
        name = getattr(gc.CHECKS.get(s["id"]), "__name__", "")
        return SLOW.index(name) + 1 if name in SLOW else 0
    for s in sorted((load().get(guide) or {}).get("steps") or [], key=_slow):
        if stop and stop():
            return out
        out[s["id"]] = r = (progress().get("last") or {}).get(s["id"]) if light and _heavy(s["id"]) else check(s["id"])
        if on_result:
            on_result(s["id"], r)
    remember_counts(guide, view(guide, out))
    _start(guide)
    return out


# ── what the page shows ───────────────────────────────────────────────────────
def state_of(step_id: str, result, prog: dict) -> str:
    """"ok" | "todo" | "na" | "done" (ticked by the user) | "open"."""
    s = (result or {}).get("state")
    if s in ("ok", "todo", "na"):
        return s
    return "done" if step_id in (prog.get("ticks") or {}) else "open"


def view(guide: str, results: dict, prog: dict | None = None) -> dict:
    g = load().get(guide) or {}
    prog = progress() if prog is None else prog
    rows = []
    for s in g.get("steps") or []:
        r = results.get(s["id"])
        rows.append({"step": s, "result": r, "state": state_of(s["id"], r, prog),
                     "ticked": (prog.get("ticks") or {}).get(s["id"]),
                     "fixed": (prog.get("fixed") or {}).get(s["id"])})
    use = [r for r in rows if r["state"] != "na"]
    todo = sum(1 for r in rows if r["state"] == "todo")
    left = [r for r in rows if r["state"] in ("todo", "open")]
    if guide not in IN_ORDER:
        # what the program saw goes first, then the free steps, the bigger effect before the smaller
        left.sort(key=lambda r: (r["state"] != "todo", r["step"].get("stage") or 0, -(r["step"].get("effect") or 0)))
    stages = []
    for i, st in enumerate(g.get("stages") or [None]):
        mine = [r for r in rows if r["step"].get("stage") == (i if st else None)]
        count = [r for r in mine if r["state"] != "na"]
        stages.append({"stage": st, "rows": mine, "total": len(count),
                       "done": sum(1 for r in count if r["state"] in ("ok", "done")),
                       "todo": sum(1 for r in mine if r["state"] == "todo")})
    return {"rows": rows, "stages": stages, "total": len(use),
            "done": sum(1 for r in use if r["state"] in ("ok", "done")),
            "checked": sum(1 for r in use if r["state"] == "ok"),
            "yours": sum(1 for r in use if r["state"] == "done"),
            "todo": todo, "na": len(rows) - len(use), "first": left[:3]}


def remember_counts(guide: str, v: dict) -> None:
    """Keep the numbers of a view for the tiles that show them at once."""
    c = {"done": v["done"], "total": v["total"], "todo": v["todo"]}
    if counts(guide) != c:
        _edit(lambda d: d.setdefault("counts", {}).__setitem__(guide, c))


def counts(guide: str) -> dict | None:
    """{"done", "total", "todo"} from the last time the guide was read, at once."""
    return (progress().get("counts") or {}).get(guide)


# ── before and after ──────────────────────────────────────────────────────────
UNIT = {"ram": "%", "cpu": "%", "gpu": "°C", "disk": " GB", "xmp": " MHz"}


def number(guide: str, since: float, until: float | None = None) -> float | None:
    """The one number a guide is about, None while there is too little of it."""
    from core import guide_checks as gc
    if guide in ("ram", "cpu"):
        v = gc.minutes(f"{guide}_avg", since, until, gaming=False)
    elif guide == "gpu":
        v = [x for x in gc.minutes("gpu_temp", since, until, gaming=True) if 15 <= x <= 110]
    elif guide == "disk":
        return gc.free_gb()
    else:
        return float(gc.ram_facts().get("running") or 0) or None
    return round(statistics.median(v), 1) if len(v) >= (30 if guide == "gpu" else gc.MIN_MINUTES) else None


def _start(guide: str, now: float | None = None) -> None:
    """Keep the number from before the first change, once."""
    now = time.time() if now is None else now
    d = progress()
    if guide in (d.get("before") or {}) or (d.get("changed") or {}).get(guide):
        return
    n = number(guide, now - 7 * DAY, now)
    if n is not None:
        _edit(lambda x: x.setdefault("before", {}).__setitem__(guide, {"ts": now, "value": n}))


def restart_measuring(guide: str) -> None:
    """"Measure from now": today's number becomes the new "before"."""
    def _do(d):
        (d.get("before") or {}).pop(guide, None)
        (d.get("changed") or {}).pop(guide, None)
    _edit(_do)
    _start(guide)


def before_after(guide: str, now: float | None = None) -> dict:
    """{"before", "since", "after", "changed", "better"}; after is None until
    the PC has worked long enough since the last change."""
    now = time.time() if now is None else now
    d = progress()
    b = (d.get("before") or {}).get(guide)
    ch = (d.get("changed") or {}).get(guide)
    out = {"before": (b or {}).get("value"), "since": (b or {}).get("ts"), "changed": ch,
           "after": None, "better": None}
    if b and ch and ch >= b["ts"]:
        out["after"] = number(guide, max(ch, now - 7 * DAY), now)
        if out["after"] is not None:
            diff = out["after"] - b["value"]
            if abs(diff) >= (2 if guide in ("ram", "cpu", "gpu") else 1):
                out["better"] = diff > 0 if guide in ("disk", "xmp") else diff < 0
    return out
