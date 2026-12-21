"""hck_gpt.responses.r_step_guide - the step-by-step guides in the chat (2026-12-18).

    step_guide     "poradnik ram", "co mam jeszcze zrobić z pamięcią",
                   "optymalizacja karty krok po kroku", "xmp krok po kroku"

Two sizes of the answer. The short one: what this PC already has, the first
steps with its own numbers, and whether the short or the full process makes
sense here. The full one ("pełny", "wszystkie kroki"): every stage with what
is left in it. Both end with the link to the page with ticking.

The steps and the states come from core.guides. Checks that take seconds
(updates, drives, unused programs) are not waited for in a chat; when the
page has read them already, the answer uses them.
"""
from __future__ import annotations

import re

from hck_gpt.responses.common import List, ParseResult, _t

LINK = {"ram": "RAM guide", "cpu": "CPU guide", "gpu": "GPU guide", "disk": "Disk guide", "xmp": "XMP guide"}
NAME = {"ram": ("RAM", "RAM"), "cpu": ("Procesor", "Processor"), "gpu": ("Karta graficzna", "Graphics card"),
        "disk": ("Dysk", "Disk"), "xmp": ("XMP / EXPO", "XMP / EXPO")}

# folded text (no accents, lower case); XMP first, it is also "pamiec"
_TOPIC = (
    ("xmp", r"\b(xmp|expo|docp|d o c p)\b"),
    ("gpu", r"\b(gpu|kart\w* graficzn\w*|grafik\w*|graphics|video card|karty?|karte)\b"),
    ("cpu", r"\b(cpu|procesor\w*|processor)\b"),
    ("disk", r"\b(dysk\w*|ssd|hdd|nvme|disks?|drives?|storage)\b"),
    ("ram", r"\b(ram\w*|pamiec\w*|memory)\b"),
)
_FULL = re.compile(r"\b(peln\w*|cal[aey]\w*|wszystk\w*|rozszerzon\w*|dokladn\w*|szczegolow\w*|full|whole|complete|every|all|extended|detailed)\b")


def topic_of(folded: str) -> str | None:
    for key, rx in _TOPIC:
        if re.search(rx, folded or ""):
            return key
    return None


def advice(v: dict) -> str:
    """"full" | "short" | "none": which process this PC needs."""
    bad = sum(1 for r in v["rows"] if (r["result"] or {}).get("bad"))
    if v["todo"] >= 3 or (bad and v["todo"]):
        return "full"
    return "short" if v["todo"] else "none"


class StepGuideResponses:

    def _resp_step_guide(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core import guides as G, guide_checks as gc
        from hck_gpt.intents.insight_rules import fold
        text = fold(getattr(r, "raw_text", "") or "")
        topic = topic_of(text)
        i = 1 if lang == "en" else 0
        P = self.PREFIX
        if topic is None:
            out = [_t(lang, f"{P} Mam pięć poradników z odhaczaniem. Część kroków sprawdzam sam:",
                      f"{P} I have five guides with ticking. Some of the steps I check myself:")]
            for g in G.ORDER:
                c = G.counts(g)
                n = len(G.load()[g]["steps"])
                state = _t(lang, f"{c['done']} z {c['total']} gotowe", f"{c['done']} of {c['total']} done") if c else \
                    _t(lang, f"{n} kroków", f"{n} steps")
                out.append(f"  {NAME[g][i]}: {state}  [-> {LINK[g]}]")
            return out
        v = G.view(topic, G.quick(topic))
        key = "en" if lang == "en" else "pl"
        out = [_t(lang, f"{P} {NAME[topic][0]}, krok po kroku: gotowe {v['done']} z {v['total']}"
                  + (f", z tego {v['checked']} sprawdził program." if v["checked"] else "."),
                  f"{P} {NAME[topic][1]}, step by step: {v['done']} of {v['total']} done"
                  + (f", {v['checked']} of them checked by the program." if v["checked"] else "."))]
        link = f"  [-> {LINK[topic]}]"
        if _FULL.search(text):
            for n, st in enumerate(v["stages"], 1):
                left = [x for x in st["rows"] if x["state"] in ("todo", "open")]
                title = f"{n}. {st['stage']['title'][key]}" if st["stage"] else _t(lang, "Kroki", "Steps")
                head = f"  {title} ({_t(lang, f'{st["done"]} z {st["total"]}', f'{st["done"]} of {st["total"]}')})"
                out.append(head + (": " + "; ".join(x["step"]["title"][key] for x in left) + "." if left else
                                   _t(lang, ": gotowe.", ": done.")))
            out.append(_t(lang, "  Odhaczasz i widzisz wynik przed i po:", "  Tick them off and see the number before and after:") + link)
            return out
        todo = [x for x in v["first"] if x["state"] == "todo"] or v["first"]
        for n, x in enumerate(todo, 1):
            said = (x["result"] or {}).get(key)
            out.append(f"  {n}. {x['step']['title'][key]}" + (f": {said}" if said else "."))
        unread = any(getattr(gc.CHECKS.get(x["step"]["id"]), "__name__", "") in G.WAIT and x["result"] is None
                     for x in v["rows"])
        if unread:
            out.append(_t(lang, "  Aktualizacji, dysków i starych programów tu nie czytam, bo to trwa. Zrobi to poradnik.",
                          "  Updates, drives and old programs take a while to read, so the guide does that."))
        want = advice(v)
        if topic in G.IN_ORDER:
            out.append(_t(lang, "  Tu kolejność ma znaczenie, więc idź po kolei:", "  The order matters here, so go one by one:") + link)
        elif want == "full":
            out.append(_t(lang, "  Polecam pełny proces: jest tu więcej niż jedna rzecz do poprawy. Wszystkie kroki, z odhaczaniem:",
                          "  I suggest the full process: there is more than one thing to improve here. All steps, with ticking:") + link)
        elif want == "short":
            out.append(_t(lang, "  Wystarczy proces podstawowy, czyli te kroki. Reszta czeka w pełnej liście:",
                          "  The short process is enough, just these steps. The rest waits in the full list:") + link)
        else:
            out.append(_t(lang, "  Nie widzę nic pilnego. Jeśli komputer działa dobrze, zostaw go w spokoju. Pełna lista:",
                          "  I see nothing urgent. If the PC works well, leave it alone. The full list:") + link)
        return out
