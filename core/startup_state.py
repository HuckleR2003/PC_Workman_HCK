"""
core/startup_state.py - what starts with Windows, as Windows sees it (2026-12-18)
================================================================================
One reader for the whole program. Until now the chat counted the raw Run keys in
five places, so an entry the user had switched off (here, in Task Manager or in
Windows Settings) was still listed and even recommended for switching off: the
Run value stays in the registry, only a flag next to it changes.

    read()              every entry, switched off or not; None: cannot be read
    on(ents)            the ones that really start
    worth_off(ents)     of those, the ones worth turning off or delaying
    find(text, ents)    the entry a sentence names, or None
    clean(name)         the name without the code some programs append to it

The list is read again for every question. Only the scheduled tasks are kept for
ten minutes (they need PowerShell, about a second) and forgotten after a change.
"""
from __future__ import annotations

import logging
import re

# words of the command, not of a program's name
COMMAND_WORDS = frozenset({
    "wyłącz", "wylacz", "wyłączyć", "wylaczyc", "zablokuj", "usuń", "usun", "autostartu", "autostart",
    "autostarcie", "startu", "przy", "starcie", "proszę", "prosze", "turn", "off", "disable", "remove",
    "stop", "block", "from", "startup", "boot", "the", "with", "windows", "please", "starting", "running",
    "launching", "automatically", "itself", "program", "app", "don", "let", "opening", "can", "should",
    # every entry runs an .exe: "wyłącz rdr2.exe" used to find Opera by it
    "exe", "com", "bat", "cmd", "lnk"})

_IMPACT = {"high": 0, "medium": 1, "low": 2}


def read():
    """Every startup entry with its real state in "_enabled"."""
    try:
        from ui.pages.startup_manager import _read_startup_entries
        return list(_read_startup_entries())
    except Exception as ex:
        logging.getLogger(__name__).warning("startup list: %r", ex)
        return None


def is_on(e: dict) -> bool:
    return bool(e.get("_enabled", True))


def on(ents=None) -> list:
    ents = read() if ents is None else ents
    return [e for e in ents or [] if is_on(e)]


def worth_off(ents=None) -> list:
    """Switched on, with a noticeable effect, and not needed at the start."""
    out = [e for e in on(ents) if e.get("rec") in ("disable", "delay") and e.get("impact") in ("high", "medium")]
    return sorted(out, key=lambda e: _IMPACT.get(e.get("impact"), 2))


def clean(name) -> str:
    """"MicrosoftEdgeAutoLaunch_6BE24301AD05CA3C..." -> "MicrosoftEdgeAutoLaunch"."""
    n = re.sub(r"[_ ]?(\{[0-9A-Fa-f-]{8,}\}?.*|_?[0-9A-Fa-f]{12,})$", "", str(name or ""))
    n = re.sub(r"[-_ ]S-1-5-[\d-]+$", "", n)
    return (n or str(name or ""))[:32]


def _words(text: str) -> list:
    return [w for w in re.split(r"[^\w]+|_", (text or "").lower()) if len(w) >= 3]


def find(text: str, ents) -> dict | None:
    """The entry the text names: most of its words, then the closest name.
    A Polish ending does not hide it ("operę", "teamsa", "discorda")."""
    words = [w for w in _words(text) if w not in COMMAND_WORDS]
    if not words:
        return None

    def _same(w, parts, hay):
        if w in hay:
            return True
        stem = w[:max(4, len(w) - 2)]
        return len(w) >= 4 and any(p.startswith(stem) for p in parts)

    best, best_key = None, None
    for e in ents or []:
        hay = f"{e.get('name') or ''} {re.sub(r'[.]exe$', '', (e.get('exe') or '').lower())}".lower()
        parts = _words(hay)
        hits = sum(1 for w in words if _same(w, parts, hay))
        if not hits:
            continue
        name = _words(e.get("name") or "") or [""]
        covered = sum(1 for n in name if any(n in w or w in n for w in words)) / len(name)
        if best_key is None or (hits, covered) > best_key:
            best, best_key = e, (hits, covered)
    return best
