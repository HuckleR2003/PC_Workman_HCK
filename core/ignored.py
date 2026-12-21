"""
core/ignored.py - findings the user decided to leave alone (2026-12-18)
=======================================================================
A single hardware error from three weeks ago, with no explanation and never
seen again, kept the health score at 75. The user can now ignore it. What
stays true all the time:

    * it is ONE event, or one decision, never "all errors of this kind"
    * when it happens again, everything counts again, the ignored one too
    * the score says that something is ignored and never shows 100
    * memory, drives, temperatures and security holes cannot be ignored

    can_ignore(finding)        -> True when the window may offer it
    ignore(finding) / restore(key)
    apply(findings)            marks them: {"ignored": key, "was": old severity, "sev": 0}
    items()                    what is ignored now, newest first

Four kinds, with the moment each one comes back:
    hw_errors      one WHEA error or blue screen in 30 days; back at the second one
    restarts       one of two sudden restarts; back at the third one
    gpu_driver     an older driver kept on purpose; back after 180 days
    startup_heavy  programs meant to start with Windows; back when there are more
    process_up     a program that uses more than it did; back after 30 days, or
                   when it takes half as much again
Kept in settings/ignored.json. No Tk here.
"""
from __future__ import annotations

import os
import time

DAY = 86400.0
EVENT_DAYS = 30
DRIVER_DAYS = 180
PROCESS_DAYS = 30
PROCESS_MORE = 1.5
SAME = 2.0            # seconds: the log is read in two ways, one of them without fractions


def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "ignored.json")


def _load() -> dict:
    from utils.prefs_io import load_json
    d = load_json(_path(), {})
    d = d.get("items") if isinstance(d, dict) else None
    return {k: v for k, v in d.items() if isinstance(v, dict)} if isinstance(d, dict) else {}


def _edit(fn) -> None:
    from utils.prefs_io import edit_json

    def _do(d):
        if not isinstance(d.get("items"), dict):
            d["items"] = {}
        fn(d["items"])
    edit_json(_path(), _do)
    try:
        from core.health_score import forget
        forget()
    except Exception:
        pass


def _num(v) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def key_of(f: dict) -> str | None:
    code = f.get("code")
    if code == "process_up":
        return "process_up:" + str((f.get("data") or {}).get("name") or "").lower()
    return code if code in ("hw_errors", "restarts", "gpu_driver", "startup_heavy") else None


def _events(f: dict) -> list:
    """Times of the events this finding counts, oldest first."""
    kinds = {"hw_errors": ("whea", "bsod"), "restarts": ("restart",)}.get(f.get("code"), ())
    return sorted(_num(e.get("ts")) for e in (f.get("data") or {}).get("events") or [] if e.get("kind") in kinds)


def _event_to_ignore(f: dict) -> float | None:
    """The one event that may be ignored, None when they repeat. Two sudden
    restarts make a finding, so the newest of exactly two can go."""
    d, ev = f.get("data") or {}, _events(f)
    if f.get("code") == "hw_errors":
        n = int(_num(d.get("whea")) + _num(d.get("bsod")))
        return ev[-1] if n == 1 and len(ev) == 1 else None
    if f.get("code") == "restarts":
        return ev[-1] if int(_num(d.get("restart"))) == 2 and ev else None
    return None


def can_ignore(f: dict, hw=None) -> bool:
    """hw: core.hw_events.details(), read here when it is needed."""
    if f.get("ignored"):
        return False
    code = f.get("code")
    if code in ("hw_errors", "restarts"):
        ts = _event_to_ignore(f)
        if ts is None:
            return False
        if code == "hw_errors":
            if hw is None:
                from core.hw_events import details
                hw = details(EVENT_DAYS)
            if hw is None:
                return False                           # not known what it was about
            # an error the memory itself reported is never left alone
            return not any(e["area"] == "memory" and abs(e["ts"] - ts) <= SAME for e in hw)
        return True
    if code == "gpu_driver":
        return f.get("sev", 0) >= 1
    return code in ("startup_heavy", "process_up")


def ignore(f: dict, now: float | None = None) -> bool:
    key = key_of(f)
    if key is None or not can_ignore(f):
        return False
    now, d = time.time() if now is None else now, f.get("data") or {}
    it = {"ts": now, "code": f["code"]}
    if f["code"] in ("hw_errors", "restarts"):
        it["event"] = _event_to_ignore(f)
    elif f["code"] == "startup_heavy":
        it["n"] = int(_num(d.get("n")))
    elif f["code"] == "process_up":
        it.update(name=d.get("name"), levels={**(_load().get(key) or {}).get("levels", {}), d.get("comp"): _num(d.get("now"))})
    _edit(lambda items: items.__setitem__(key, it))
    return True


def restore(key: str) -> None:
    _edit(lambda items: items.pop(key, None))


def items(now: float | None = None) -> list:
    """What is ignored and still could matter: [{"key", "ts", ...}], newest first."""
    now = time.time() if now is None else now
    out = []
    for k, v in _load().items():
        age = now - _num(v.get("ts"))
        limit = {"gpu_driver": DRIVER_DAYS, "process_up": PROCESS_DAYS}.get(v.get("code"))
        if limit and age > limit * DAY:
            continue
        if "event" in v and now - _num(v["event"]) > EVENT_DAYS * DAY:
            continue                                   # the log of 30 days no longer holds it
        out.append({"key": k, **v})
    return sorted(out, key=lambda x: -_num(x.get("ts")))


def _still(f: dict, it: dict) -> bool:
    """Is this finding still the thing that was ignored?"""
    d, code = f.get("data") or {}, f["code"]
    if code in ("hw_errors", "restarts"):
        # the same number as when it was ignored; one more event and all count
        return _event_to_ignore(f) is not None and any(abs(t - _num(it.get("event"))) <= SAME for t in _events(f))
    if code == "startup_heavy":
        return _num(d.get("n")) <= _num(it.get("n"))
    if code == "process_up":
        levels = it.get("levels") or {}
        # a program ignored for its memory may still surprise with the processor
        return d.get("comp") in levels and _num(d.get("now")) <= _num(levels[d["comp"]]) * PROCESS_MORE
    return code == "gpu_driver"


def apply(findings: list, now: float | None = None) -> list:
    """The same findings; the ignored ones with severity 0 and marked."""
    kept = {i["key"]: i for i in items(now)}
    if not kept:
        return findings
    out = []
    for f in findings:
        it = kept.get(key_of(f) or "") if f.get("sev", 0) >= 1 else None
        out.append({**f, "ignored": it["key"], "was": f["sev"], "sev": 0} if it and _still(f, it) else f)
    return out
