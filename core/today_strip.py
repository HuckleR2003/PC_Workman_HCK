"""core.today_strip - the Dashboard's "Today" strip (2.1.0, B2).

Six Dashboard tiles repeated the sidebar (My PC, Monitoring, DeepMonitor,
Fans, Labs, Guide). Four answers took their place, each from data the program
already records, each saying plainly when there is nothing to say:

    normal    what is normal for THIS PC (core/tile_verdict minute history)
    changed   what changed since yesterday (core/day_compare)
    todo      worth doing: the top finding (core/pc_insight)
    last      the last change PC Workman made, with undo (core/change_timeline);
              a week after a change, "Did it help?" instead (core/did_it_help)

build(lang) reads the database: call it off the window's thread (ui.bg.run).
Each tile: {"title", "text", "color", "go": ("page", id) | ("ask", (pl, en)) | ("changes",)}
"""
from __future__ import annotations

import time

GREEN, AMBER, GREY, BLUE, VIOLET = "#10b981", "#f59e0b", "#94a3b8", "#60a5fa", "#a78bfa"

TITLE = {"normal": ("NORMA TEGO PC", "NORMAL FOR THIS PC"),
         "changed": ("OD WCZORAJ", "SINCE YESTERDAY"),
         "todo": ("WARTO ZROBIĆ", "WORTH DOING"),
         "last": ("OSTATNIA ZMIANA", "LAST CHANGE")}


def _t(lang, pl, en):
    return pl if lang == "pl" else en


def normal(lang: str, norms: dict | None = None) -> dict:
    from core import tile_verdict as tv
    if norms is None:
        try:
            norms = tv.read_norms()
        except Exception:
            norms = {}
    cpu, ram = norms.get("cpu") or {"n": 0}, norms.get("ram") or {"n": 0}
    n = cpu.get("n", 0)
    if n < tv.NEED_MIN:
        text = _t(lang, f"Poznaję normę: {n // 60} z {tv.NEED_MIN // 60} h zapisu",
                  f"Learning the normal: {n // 60} of {tv.NEED_MIN // 60} h recorded")
        return {"text": text, "color": GREY, "go": ("page", "sensors")}
    text = _t(lang, f"Procesor zwykle do {round(cpu['p90'])}%, RAM zwykle {round(ram.get('p50', 0))}%",
              f"CPU usually up to {round(cpu['p90'])}%, RAM usually {round(ram.get('p50', 0))}%")
    return {"text": text, "color": GREEN, "go": ("page", "sensors")}


def _item(i: dict, lang: str) -> str:
    k = i.get("kind")
    names = ", ".join((i.get("names") or [])[:2])
    if k == "crash":
        return _t(lang, "Nagłe wyłączenie ", "Sudden shutdown ") + time.strftime("%d.%m %H:%M", time.localtime(i["ts"]))
    if k == "warmer":
        return _t(lang, f"Karta {i['now']:.0f}°C, zwykle {i['usual']:.0f}°C", f"GPU {i['now']:.0f}°C, usually {i['usual']:.0f}°C")
    if k == "load":
        part = {"ram": "RAM", "cpu": _t(lang, "Procesor", "CPU")}.get(i.get("part"), "")
        return _t(lang, f"{part} {i['now']:.0f}%, zwykle {i['usual']:.0f}%", f"{part} {i['now']:.0f}%, usually {i['usual']:.0f}%")
    if k == "version":
        return _t(lang, "Nowa wersja: ", "New version: ") + str(i.get("what", ""))
    if k == "startup":
        return _t(lang, "Nowe w autostarcie: ", "New at startup: ") + names
    if k == "installed":
        return _t(lang, "Doinstalowane: ", "Installed: ") + names
    if k == "new":
        return _t(lang, "Pierwszy raz: ", "First time: ") + names
    if k == "disk":
        sign = "+" if i["gb"] > 0 else "-"
        return _t(lang, f"Dysk {i['drive']} {sign}{abs(i['gb'])} GB wolnego", f"Drive {i['drive']} {sign}{abs(i['gb'])} GB free")
    if k == "gone":
        return _t(lang, "Dziś nie: ", "Not today: ") + names
    return ""


def changed(lang: str, d: dict | None = None) -> dict:
    if d is None:
        try:
            from core.day_compare import compare
            d = compare()
        except Exception:
            d = {"ready": False, "items": []}
    ask = ("Co się zmieniło od wczoraj?", "What changed since yesterday?")
    if not d.get("ready"):
        return {"text": _t(lang, "Jeszcze nie mam z czym porównać: potrzeba kilku dni zapisu",
                           "Nothing to compare with yet: a few recorded days are needed"),
                "color": GREY, "go": ("ask", ask)}
    items = [x for x in d.get("items") or [] if x.get("kind") != "gone"]
    if not items:
        return {"text": _t(lang, "Nic ważnego. Komputer trzyma swoją normę",
                           "Nothing important. The PC keeps to its normal"), "color": GREEN, "go": ("ask", ask)}
    text = _item(items[0], lang)
    if len(items) > 1:
        text += _t(lang, f" · i {len(items) - 1} więcej", f" · and {len(items) - 1} more")
    warn = items[0].get("kind") in ("crash", "warmer")
    return {"text": text, "color": AMBER if warn else BLUE, "go": ("ask", ask)}


def todo(lang: str, found: list | None = None) -> dict:
    if found is None:
        try:
            from core import pc_insight
            found = pc_insight.findings(deep=False)
        except Exception:
            found = []
    top = next((f for f in found if f.get("sev", 0) > 0), None)
    if top is None:
        return {"text": _t(lang, "Nic pilnego. Pełne sprawdzenie w Centrum zdrowia",
                           "Nothing urgent. Full check in the Health Center"),
                "color": GREEN, "go": ("page", "health_report")}
    try:
        from core import finding_info, attention
        title = finding_info.info(top, lang).get("title") or top["code"]
        page = attention.PAGE.get(top["code"]) or "health_report"
    except Exception:
        title, page = top.get("code", ""), "health_report"
    return {"text": title, "color": AMBER if top.get("sev") == 2 else BLUE, "go": ("page", page)}


def last(lang: str, rows: list | None = None) -> dict:
    try:
        from core import change_timeline as ct
        x = ct.last(lang, rows=rows)
    except Exception:
        x = None
    if not x:
        return {"text": _t(lang, "W tym tygodniu PC Workman niczego nie zmieniał",
                           "PC Workman changed nothing this week"), "color": GREY, "go": ("changes",)}
    when = time.strftime("%H:%M", time.localtime(x["ts"])) if x["ts"] else ""
    tail = {"undo": _t(lang, " · można cofnąć", " · can be undone"),
            "temp": _t(lang, " · na chwilę", " · for a while")}.get(x["state"], "")
    return {"text": (f"{when} · " if when else "") + x["text"] + tail,
            "color": VIOLET if x["state"] in ("undo", "temp") else GREY, "go": ("changes",)}


def helped(lang: str, found: list | None = None) -> dict | None:
    """B12: a week after a change, its verdict takes the last tile's place."""
    if found is None:
        try:
            from core import did_it_help
            found = did_it_help.verdicts()
        except Exception:
            found = []
    if not found:
        return None
    from core import did_it_help
    order = {"helped": 0, "noise": 1, "little": 2}
    rec, v = sorted(found, key=lambda x: order.get(x[1].get("verdict"), 3))[0]
    return {"text": did_it_help.text(rec, v, lang),
            "color": GREEN if v.get("verdict") == "helped" else GREY, "go": ("changes",),
            "title": _t(lang, "CZY TO POMOGŁO?", "DID IT HELP?")}


def build(lang: str = "pl") -> dict:
    out = {}
    for key, fn in (("normal", normal), ("changed", changed), ("todo", todo), ("last", last)):
        try:
            tile = fn(lang)
        except Exception:
            tile = {"text": "", "color": GREY, "go": None}
        tile["title"] = TITLE[key][0 if lang == "pl" else 1]
        out[key] = tile
    try:
        h = helped(lang)
        if h:
            out["last"] = h
    except Exception:
        pass
    return out
