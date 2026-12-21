"""hck_gpt.answer_shape - the answer first, the rest on request (2026-12-19).

An answer used to come with everything attached: the offer of a guide in two
lines, the same steps "here" in a third, the offer of the optimization guide
although its button was already on the screen, and any number of details. The
answer itself was somewhere at the top, scrolled out of sight.

shape() changes nothing about what is said, only how it is laid out:
the links go to one line at the end, a repeated offer goes away when its
button is there, and what is past the first dozen lines waits under "Pokaż
więcej". Nothing is folded that asks the person for something.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from hck_gpt import guide_links as _gl

MOST = 11          # lines of text shown at once
LEAST_HIDDEN = 4   # folding two lines helps nobody

_LEADS = set(_gl._LEAD.values())
_MARKER = re.compile(r"^\s*\[-> ([^\]]+)\]\s*$")
_HERE = re.compile(r"^(To samo tutaj|The same here).*\[-> ([^\]]+)\]\s*$")
_ASKS = re.compile(r"(wpisz|napisz|odpowiedz|type |write |reply|answer|tak\s*/|yes\s*/|\(tak|\(yes|[abc]\)\s)", re.I)
_BOX = set("│┌┐└┘├┤┬┴┼━═║╔╗╚╝█▓▒░")


@dataclass
class Shaped:
    head: list = field(default_factory=list)
    rest: list = field(default_factory=list)
    links: list = field(default_factory=list)     # names of [-> Name] links


def _tidy(lines: list) -> list:
    """No empty line at either end, never two in a row."""
    out = []
    for x in lines:
        if not str(x).strip() and (not out or not str(out[-1]).strip()):
            continue
        out.append(x)
    while out and not str(out[-1]).strip():
        out.pop()
    return out


def is_table(line: str) -> bool:
    """Lines drawn with characters keep the fixed-width font."""
    return any(c in _BOX for c in line) or "<- " in line or bool(re.search(r"\S {4,}\S.* {4,}\S", line))


def shape(lines: list, offers_guide: bool = False, whole: bool = False) -> Shaped:
    """offers_guide: the button that starts the optimization guide is shown.
    whole: a guide, a quiz or a form is open - show everything."""
    out, links, i = [], [], 0
    lines = [x for x in lines if isinstance(x, str)]
    while i < len(lines):
        s = lines[i]
        if s.strip() in _LEADS:
            m = _MARKER.match(lines[i + 1]) if i + 1 < len(lines) else None
            if m:
                links.append(m.group(1))
                i += 2
                continue
        m = _HERE.match(s.strip())
        if m:
            links.append(m.group(2))
            i += 1
            continue
        if offers_guide and s.startswith("§NOTE ⚡"):
            i += 1
            continue
        out.append(s)
        i += 1
    out = _tidy(out)
    said = [n for n, x in enumerate(out) if x.strip()]
    if whole or len(said) < MOST + LEAST_HIDDEN:
        return Shaped(out, [], links)
    tail = [x for x in out if x.strip()][-2:]
    if any(_ASKS.search(x) for x in tail) or any(c in _BOX for x in out for c in x):
        return Shaped(out, [], links)
    # a natural end of a part is better than the twelfth line exactly
    cut = said[MOST]
    for n in range(cut, said[5], -1):
        if not out[n].strip() or out[n].startswith("§STEP"):
            cut = n
            break
    return Shaped(_tidy(out[:cut]), _tidy(out[cut:]), links)
