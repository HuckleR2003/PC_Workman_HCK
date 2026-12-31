"""core.change_timeline - every change PC Workman made, in one list (2.1.0, B21).

"What did PC Workman do to my PC and how do I take it back?" had its answer
in five places. This reads them, it stores nothing of its own:

    core/gpt_actions.py    lasting changes with UNDO (startup, service, power
                           plan), from hck_GPT's cards, the Health Center and
                           the right-click window. One confirmation = one group
    core/change_journal    temporary changes still in effect (paused, slowed,
                           services and plan switched by TURBO): put back
                           together by core/undo_all
    core/activity_log      what can never be undone (files deleted, shredded,
                           caches cleaned) and changes made by hand in the
                           Startup and Services managers

entries() -> newest first:
    {"ts", "src", "who", "what": (pl, en), "target", "state", "id", "group"}
state: "undo" (UNDO restores the state before) | "undone" | "temp" (put back
with "Put everything back") | "never" (cannot be undone) | "done" (a change
made elsewhere, shown so the list is complete).
"""
from __future__ import annotations

import time

DAYS = 30

WHO = {"hck_GPT": ("hck_GPT, za Twoją zgodą", "hck_GPT, with your yes"),
       "health": ("Centrum zdrowia, za Twoją zgodą", "Health Center, with your yes"),
       "popup": ("okno hck_GPT (prawy przycisk)", "the hck_GPT window (right click)"),
       "user": ("Ty, w PC Workmanie", "you, in PC Workman"),
       "auto": ("PC Workman sam (włączone przez Ciebie)", "PC Workman on its own (you turned it on)"),
       "turbo": ("TURBO", "TURBO")}

_KIND = {"startup": ("wyłączony z autostartu", "turned off at startup"),
         "service": ("usługa na ręczny start", "service set to manual"),
         "power": ("plan zasilania zmieniony", "power plan changed")}

# activity log lines that can never be taken back
_NEVER = {("sure_delete", "deleted"): ("usunięte na pewno", "deleted for sure"),
          ("sure_delete", "shredded"): ("zniszczone (nadpisane)", "shredded (overwritten)"),
          ("health_center", "cleaned"): ("wyczyszczone", "cleaned"),
          ("auto_cleanup", "cleaned"): ("wyczyszczone co tydzień", "weekly cleanup")}
# changes made by hand elsewhere, undone where they were made
_DONE = {("startup", "disabled"): ("wyłączony z autostartu (Menedżer autostartu)", "turned off at startup (Startup Manager)"),
         ("startup", "enabled"): ("włączony w autostarcie (Menedżer autostartu)", "turned on at startup (Startup Manager)"),
         ("services", "stopped"): ("usługa zatrzymana (Menedżer usług)", "service stopped (Services Manager)"),
         ("explorer_menu", "on"): ("menu Eksploratora włączone", "Explorer menu turned on"),
         ("explorer_menu", "off"): ("menu Eksploratora usunięte", "Explorer menu removed")}
_TEMP = {"paused": ("wstrzymany na chwilę", "paused for a while"),
         "slowed": ("spowolniony na chwilę", "slowed for a while"),
         "service": ("usługa zatrzymana na chwilę", "service stopped for a while"),
         "power": ("plan zasilania na chwilę", "power plan for a while")}


def _gpt() -> list:
    try:
        from core import gpt_actions
        h = gpt_actions.history()
    except Exception:
        return []
    try:                                   # B12: verdicts already given a week after
        from core import did_it_help
        helped = did_it_help._load()
    except Exception:
        helped = {}
    if not isinstance(helped, dict):
        helped = {}
    out = []
    for r in h:
        st = r.get("status")
        if st not in ("applied", "undone"):
            continue
        try:                               # one damaged record skips itself, not the timeline (26.12)
            out.append(_gpt_row(r, st, helped))
        except Exception:
            continue
    return out


def _gpt_row(r: dict, st: str, helped: dict) -> dict:
    return {"ts": float(r.get("ts") or 0), "src": "gpt", "who": r.get("by") or "hck_GPT",
                "what": _KIND.get(r.get("kind"), (r.get("kind", ""), r.get("kind", ""))),
                "target": r.get("label") or r.get("target", ""),
                "state": "undo" if st == "applied" else "undone",
                "id": r.get("id"), "group": r.get("group") or "",
                "undone_ts": r.get("undone_ts"), "help": helped.get(r.get("id")), "rec": r}


def _temp() -> list:
    try:
        from core import undo_all
        items = undo_all.open_changes()
    except Exception:
        return []
    out = []
    for it in items:
        try:
            label = it.get("label", "")
            if it.get("count", 1) > 1:
                label = f"{label} ×{it['count']}"
            out.append({"ts": float(it.get("ts") or 0), "src": "journal", "who": "turbo",
                        "what": _TEMP.get(it.get("what"), (it.get("what", ""), it.get("what", ""))),
                        "target": label, "state": "temp", "id": None, "group": ""})
        except Exception:
            continue
    return out


def _log(since: float) -> list:
    try:
        from core import activity_log
        eps = activity_log.episodes(since=since)
    except Exception:
        return []
    out = []
    for e in eps:
        try:
            out.extend(_log_row(e))
        except Exception:
            continue
    return out


def _log_row(e: dict) -> list:
    out = []
    k = (e.get("f"), e.get("a"))
    if k in _NEVER:
        out.append({"ts": float(e.get("start") or 0), "src": "log",
                    "who": "auto" if e.get("f") == "auto_cleanup" else
                    ("health" if e.get("f") == "health_center" else "user"),
                    "what": _NEVER[k], "target": e.get("tg", ""), "state": "never", "id": e.get("id"),
                    "group": "", "d": e.get("d") or {}})
    elif k in _DONE:
        out.append({"ts": float(e.get("start") or 0), "src": "log", "who": "user", "what": _DONE[k],
                    "target": e.get("tg", ""), "state": "done", "id": e.get("id"), "group": ""})
    return out


def entries(days: int = DAYS, now: float | None = None) -> list:
    now = time.time() if now is None else now
    since = now - days * 86400
    rows = [r for r in _gpt() + _log(since) if r["ts"] >= since] + _temp()
    # a startup change made through hck_GPT is also in the log as "startup"
    # by gpt_actions: keep the line that can be undone
    rows.sort(key=lambda r: r["ts"], reverse=True)
    return rows


def groups(rows: list) -> dict:
    """{group id: [rows]} for groups of two or more changes still undoable."""
    out: dict = {}
    for r in rows:
        if r.get("group") and r["state"] == "undo":
            out.setdefault(r["group"], []).append(r)
    return {g: rs for g, rs in out.items() if len(rs) > 1}


def undo_group(group: str) -> tuple:
    """Undo every change of one confirmation, newest first (reverse order).
    (undone, total). Each goes through gpt_actions.undo, which checks the
    state really came back."""
    from core import gpt_actions
    todo = [r for r in gpt_actions.history() if r.get("group") == group and r.get("status") == "applied"]
    todo.sort(key=gpt_actions._ts, reverse=True)
    ok = 0
    for r in todo:
        try:
            ok += 1 if gpt_actions.undo(r["id"]) else 0
        except Exception:
            pass
    return ok, len(todo)


def counts(rows: list) -> dict:
    out = {"undo": 0, "undone": 0, "temp": 0, "never": 0, "done": 0}
    for r in rows:
        out[r["state"]] = out.get(r["state"], 0) + 1
    return out


def last(lang: str = "pl", rows: list | None = None) -> dict | None:
    """The newest change, for the Dashboard's Today strip."""
    rows = entries(days=7) if rows is None else rows
    if not rows:
        return None
    r = rows[0]
    i = 0 if lang == "pl" else 1
    return {"ts": r["ts"], "text": f"{r['target']}: {r['what'][i]}" if r["target"] else r["what"][i],
            "state": r["state"]}


def who_text(who: str, lang: str = "pl") -> str:
    return WHO.get(who, (who, who))[0 if lang == "pl" else 1]
