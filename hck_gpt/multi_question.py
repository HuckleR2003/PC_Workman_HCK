"""hck_gpt/multi_question.py - two questions in one message (2.0.0 week 2,
2026-12-07).

"Jaka jest temperatura procesora i ile mam wolnego miejsca na dysku" got
only the first half answered, or neither (audit 2.0, pattern 4). This
splits a message into two parts when, and only when, each part is a clear
question of its own about a different thing. Everything else stays whole:
"laguje i się zacina" is one complaint, "temperatura wczoraj i dzisiaj"
has a one-word half.

    split(text, parse) -> [part1, part2] or None
"""
from __future__ import annotations

import re

_SEPARATORS = (
    re.compile(r"\?\s+(?=\S)"),                                  # "jaki procesor? a karta?"
    re.compile(r"\s*;\s*"),
    re.compile(r",?\s+(?:a także|a takze|oraz|and also|plus|as well as)\s+", re.I),
    re.compile(r",\s*(?:a|i|and)\s+", re.I),
    re.compile(r"\s+(?:i|and)\s+(?=(?:ile|jaka|jaki|jakie|czy|co|gdzie|kiedy|how|what|what's|whats|"
               r"which|is|are|do|does|can|show|pokaz|pokaż|sprawdz|sprawdź)\b)", re.I),
)
# intents that are not a question of their own
_WEAK = {"unknown", "small_talk", "greeting", "thanks", "reaction", "continue_diagnosis",
         "correct_subject", "vague_problem"}
_DIAG = {"why_slow", "fps_degradation", "symptom_freeze", "performance", "slowdown_cause"}
_LEAD = re.compile(r"^(?:a|i|and|also|oraz|to|so)\s+", re.I)


def _words(s: str) -> int:
    return len(re.findall(r"\w+", s))


def split(text: str, parse) -> list | None:
    t = (text or "").strip()
    if _words(t) < 5 or len(t) > 240:
        return None
    for rx in _SEPARATORS:
        m = rx.search(t)
        if not m:
            continue
        a = t[:m.start()].strip(" ,;")
        b = _LEAD.sub("", t[m.end():].strip(" ,;"))
        if m.group(0).strip().startswith("?"):
            a += "?"
        if _words(a) < 2 or _words(b) < 2:
            continue
        try:
            pa, pb = parse(a), parse(b)
        except Exception:
            return None
        ia, ib = pa.intent, pb.intent
        if ia in _WEAK or ib in _WEAK or ia == ib:
            continue
        if ia in _DIAG and ib in _DIAG:
            continue
        if min(pa.confidence, pb.confidence) < 0.5:
            continue
        return [a, b]
    return None
