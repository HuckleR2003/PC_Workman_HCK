"""core.did_it_help - "Did it help?" a week after a change (2.1.0, B12).

Every optimiser says "faster now". This waits a week and compares the week
before a change with the week after it, on this PC's own records, and says
one of three things:

    helped        a difference bigger than the noise, in the right direction
    noise         a difference smaller than the noise: "no measurable change"
    little        too little data on one side to say anything

What is compared:
    startup entry off   Windows' own start time (Diagnostics-Performance
                        event 100, core/boot_cost), median of up to 5 boots
                        on each side, at least MIN_BOOTS; needs admin to read
    service / power     processor and memory load at the same kind of work
                        (core/learned_profile.workload_norms), at least
                        MIN_MINUTES of that work on each side

Nothing here changes anything. The verdict is kept once it is final, so the
card does not change its mind from day to day (data/cache/did_it_help.json).
"""
from __future__ import annotations

import time

DAY = 86400.0
WAIT_DAYS = 7
SHOW_DAYS = 7                 # the card is offered for a week after it is due
MIN_BOOTS = 3
BOOT_NOISE_S = 3.0            # and 10 %: Windows start time moves by itself
BOOT_NOISE_PCT = 0.10
MIN_MINUTES = 120
LOAD_NOISE_PP = 3.0           # week averages at the same work


def _path() -> str:
    import os
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "did_it_help.json")


def _load() -> dict:
    try:
        from utils.prefs_io import load_json
        return load_json(_path(), {}) or {}
    except Exception:
        return {}


def _save(d: dict) -> None:
    try:
        from utils.prefs_io import save_json
        save_json(_path(), d)
    except Exception:
        pass


def boot_verdict(windows: list, ts: float) -> dict:
    """windows: [{"ts", "boot_s"}] from boot_cost. Lower is better."""
    before = [x["boot_s"] for x in windows if ts - WAIT_DAYS * DAY <= x["ts"] < ts][-5:]
    after = [x["boot_s"] for x in windows if ts < x["ts"] <= ts + WAIT_DAYS * DAY][:5]
    if len(before) < MIN_BOOTS or len(after) < MIN_BOOTS:
        return {"verdict": "little", "what": "boot", "n": (len(before), len(after))}
    import statistics
    b, a = statistics.median(before), statistics.median(after)
    noise = max(BOOT_NOISE_S, b * BOOT_NOISE_PCT)
    v = "helped" if b - a >= noise else "noise"
    return {"verdict": v, "what": "boot", "before": round(b, 1), "after": round(a, 1), "n": (len(before), len(after))}


def load_verdict(before: dict, after: dict) -> dict:
    """before / after: workload_norms() of the week before and after. The
    kind of work with the most minutes on both sides is compared."""
    best, minutes = None, 0
    for w, b in (before or {}).items():
        a = (after or {}).get(w) or {}
        m = min(b.get("minutes", 0), a.get("minutes", 0))
        if m > minutes:
            best, minutes = w, m
    if best is None or minutes < MIN_MINUTES:
        return {"verdict": "little", "what": "load", "minutes": minutes}
    b, a = before[best], after[best]
    rows, helped = [], False
    for k in ("cpu", "ram"):
        bv, av = b.get(k), a.get(k)
        if not isinstance(bv, (int, float)) or not isinstance(av, (int, float)):
            continue
        rows.append((k, round(bv), round(av)))
        helped = helped or (bv - av) >= LOAD_NOISE_PP
    if not rows:
        return {"verdict": "little", "what": "load", "minutes": minutes}
    return {"verdict": "helped" if helped else "noise", "what": "load", "work": best, "rows": rows,
            "minutes": minutes}


def _norms(ts_end: float) -> dict:
    from hck_stats_engine.db_manager import db_manager
    from core.learned_profile import workload_norms
    con = db_manager.get_connection() if db_manager.is_ready else None
    if con is None:
        return {}
    return workload_norms(con, days=WAIT_DAYS, now=ts_end)


def judge(rec: dict, windows=None, norms=None) -> dict:
    """One gpt_actions record. windows / norms(ts_end) can be passed by tests."""
    ts = float(rec.get("ts") or 0)
    if rec.get("kind") == "startup":
        if windows is None:
            from core import boot_cost
            windows = boot_cost._load().get("windows") or []
        if not windows:
            return {"verdict": "little", "what": "boot", "n": (0, 0), "no_access": True}
        return boot_verdict(windows, ts)
    norms = norms or _norms
    return load_verdict(norms(ts), norms(ts + WAIT_DAYS * DAY))


def due(now: float | None = None, history=None) -> list:
    """Changes still in effect whose week is over and whose card is still
    offered, newest first."""
    now = time.time() if now is None else now
    if history is None:
        try:
            from core import gpt_actions
            history = gpt_actions.history()
        except Exception:
            history = []
    out = []
    for r in history:
        if not isinstance(r, dict) or r.get("status") != "applied" or not r.get("id"):
            continue
        try:
            age = now - float(r.get("ts") or 0)
        except (TypeError, ValueError):
            continue
        if WAIT_DAYS * DAY <= age <= (WAIT_DAYS + SHOW_DAYS) * DAY:
            out.append(r)
    return out


def verdicts(now: float | None = None, history=None, judge_fn=None) -> list:
    """[(record, verdict)] for the due changes. Final verdicts are kept;
    "little" is asked again next time (more boots may have come)."""
    store = _load()
    judge_fn = judge_fn or judge
    out, changed = [], False
    for r in due(now, history):
        v = store.get(r["id"])
        if v is None:
            try:
                v = judge_fn(r)
            except Exception:
                v = {"verdict": "little", "what": "?"}
            if v.get("verdict") != "little":
                store[r["id"]] = v
                changed = True
        out.append((r, v))
    if changed:
        _save(store)
    return out


def text(rec: dict, v: dict, lang: str = "pl") -> str:
    """One sentence for the card. Never "faster" without the numbers."""
    pl = lang == "pl"
    name = rec.get("label") or rec.get("target") or ""
    head = (f"Tydzień po: {name}. " if pl else f"A week after: {name}. ")
    if v.get("verdict") == "little":
        if v.get("no_access"):
            return head + ("Czas startu Windows czyta tylko administrator, więc nie mam porównania."
                           if pl else "Only an administrator can read Windows' start time, so there is no comparison.")
        return head + ("Za mało danych, żeby powiedzieć, czy pomogło." if pl
                       else "Too little data to say whether it helped.")
    if v.get("what") == "boot":
        nums = f"{v['before']:.0f} s → {v['after']:.0f} s"
        if v["verdict"] == "helped":
            return head + (f"Windows startuje szybciej: {nums}." if pl else f"Windows starts faster: {nums}.")
        return head + (f"Start Windows bez mierzalnej różnicy ({nums}, w granicach szumu)." if pl
                       else f"Windows start time: no measurable change ({nums}, within the noise).")
    rows = ", ".join(f"{'procesor' if k == 'cpu' and pl else ('CPU' if k == 'cpu' else 'RAM')} {b}% → {a}%"
                     for k, b, a in v.get("rows") or [])
    if v["verdict"] == "helped":
        return head + (f"Przy tej samej pracy: {rows}." if pl else f"At the same kind of work: {rows}.")
    return head + (f"Bez mierzalnej różnicy przy tej samej pracy ({rows})." if pl
                   else f"No measurable change at the same kind of work ({rows}).")
