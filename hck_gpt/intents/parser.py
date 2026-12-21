# hck_gpt/intents/parser.py
"""
Intent Parser

Converts a free-form user message into a structured ParseResult containing:
  - intent   : best matching intent name (str)
  - confidence: 0.0–1.0
  - entities : extracted component/metric names
  - tokens   : cleaned token list

Algorithm:
  1. Lowercase + strip punctuation
  2. Remove stopwords
  3. Score every intent against the token list and full text
     (multi-word phrases score higher)
  4. ML classifier blending:
       ML conf >= 0.70  -> ML result wins outright
       ML conf 0.35–0.69 -> 65% ML + 35% keyword blend
       ML conf < 0.35   -> pure keyword scoring (unchanged behaviour)
  5. Return the highest-scoring intent + all entities found
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Tuple

from hck_gpt.intents.vocabulary import ENTITY_MAP, INTENT_PATTERNS, STOPWORDS


# ── Result data class ─────────────────────────────────────────────────────────

@dataclass
class ParseResult:
    intent:     str
    confidence: float
    entities:   Dict[str, str]        = field(default_factory=dict)
    tokens:     List[str]             = field(default_factory=list)
    raw_text:   str                   = ""

    def has_entity(self, entity: str) -> bool:
        return entity in self.entities

    def is_confident(self, threshold: float = 0.5) -> bool:
        return self.confidence >= threshold

    def __repr__(self) -> str:
        return (f"ParseResult(intent={self.intent!r}, "
                f"conf={self.confidence:.2f}, "
                f"entities={self.entities})")


# ── Parser ────────────────────────────────────────────────────────────────────

class IntentParser:
    """
    Hybrid intent classifier: keyword scoring + ML Naive Bayes blend.
    No heavy external dependencies. Supports PL + EN simultaneously.
    """

    # Lazily populated once per instance on first parse() call.
    # INTENT_PATTERNS is static, so this cache is built once and reused forever.
    _folded_cache: Dict[str, List[str]] = {}
    _canonical_patterns: set[str] = set()

    def _get_folded_cache(self) -> Dict[str, List[str]]:
        if not self._folded_cache:
            IntentParser._folded_cache = {
                intent: [self._ascii_fold(p) for p in patterns]
                for intent, patterns in INTENT_PATTERNS.items()
            }
            IntentParser._canonical_patterns = {
                self._canonical_phrase(self._ascii_fold(
                    self._normalize_accents(pattern.lower())
                ))
                for patterns in INTENT_PATTERNS.values()
                for pattern in patterns
            }
        return self._folded_cache

    def parse(self, text: str) -> ParseResult:
        if not text or not text.strip():
            return ParseResult("unknown", 0.0, raw_text=text)

        clean_text = text.lower().strip()
        clean_text = self._normalize_accents(clean_text)
        folded_text   = self._ascii_fold(clean_text)
        tokens        = self._tokenize(clean_text)
        folded_tokens = self._tokenize(folded_text)
        scores: Dict[str, float] = {}

        folded_patterns_cache = self._get_folded_cache()

        for intent, patterns in INTENT_PATTERNS.items():
            score        = self._score_intent(tokens, clean_text, patterns)
            folded_score = self._score_intent(
                folded_tokens, folded_text, folded_patterns_cache[intent]
            )
            combined = max(score, folded_score)
            if combined > 0:
                scores[intent] = combined

        # ── Keyword result ────────────────────────────────────────────────────
        if scores:
            kw_intent = max(scores, key=lambda k: scores[k])
            kw_conf   = min(1.0, scores[kw_intent] / 3.0)
        else:
            kw_intent, kw_conf = "unknown", 0.0
        folded_key = self._canonical_phrase(folded_text)
        exact_pattern_match = folded_key in self._canonical_patterns

        # ── ML blend ──────────────────────────────────────────────────────────
        final_intent, final_conf = self._blend_with_ml(
            text, kw_intent, kw_conf
        )

        # ── Domain rule: Upgrade Readiness (2026-07) ─────────────────────────
        # A concrete part model ("i5 11400f", "rtx 4070", "ddr5") next to
        # fit/swap wording beats any generic hw_* token score - the part name
        # sits mid-sentence, so phrase patterns alone cannot catch it.
        forced = self._upgrade_compat_override(folded_text)
        if forced:
            final_intent = forced
            final_conf   = max(final_conf, 0.9)

        # Relationship-aware PL/EN rules. These require multiple semantic cues
        # and protect the open set from confident but irrelevant ML guesses.
        try:
            from hck_gpt.intents.semantic_rules import (
                is_explicit_out_of_domain,
                route_semantic,
            )
            semantic_intent = route_semantic(text)
            if semantic_intent is not None:
                if semantic_intent == "unknown":
                    # A known, strong vocabulary phrase remains authoritative.
                    # Explicit non-PC requests are the only forced rejection.
                    if not exact_pattern_match or is_explicit_out_of_domain(text):
                        final_intent, final_conf = "unknown", 0.0
                elif semantic_intent == kw_intent or not exact_pattern_match:
                    # Semantic rules fill gaps and resolve weak ambiguity. They
                    # must not steal exact phrases from established intents.
                    final_intent = semantic_intent
                    final_conf = max(final_conf, 0.93)
        except Exception:
            pass

        # ── Domain rule: Fan Dashboard consult (2026-07-18) ──────────────────
        # The chart's [AI] button pastes a fixed greeting-flavoured question;
        # an over-confident ML greeting guess must never eat it.
        if final_intent != "fan_consult" and (
                ("konfigurowa" in folded_text and "wentylator" in folded_text)
                or ("configure" in folded_text and "fan" in folded_text)):
            final_intent, final_conf = "fan_consult", max(final_conf, 0.9)

        # ── Domain rule: one named program's usage (2.0.0 week 2) ────────────
        # "how much ram is spotify using" landed on the hardware card (hw_ram):
        # "ram" outweighs a program name the vocabulary cannot know.
        usage_exe = ""
        # "dlaczego chrome tyle ram" stays the "why" answer (process_deep_dive)
        if final_intent in self._USAGE_LANDINGS and not (
                final_intent == "process_deep_dive"
                and re.search(r"\b(dlaczego|czemu|why|what is .{1,25} doing)\b", folded_text)):
            try:
                from hck_gpt import process_usage as _pu
                if _pu.asks_usage(text):
                    usage_exe = _pu.name_in_text(text)
            except Exception:
                usage_exe = ""
            if usage_exe:
                final_intent, final_conf = "process_usage", max(final_conf, 0.9)

        # ── Domain rule: "zamknij chrome", "close discord for me" (week 2) ───
        # A command to close a named program fell to the fallback. It goes to
        # process_kill, which names the process and says whether it is safe
        # to end; the chat itself still never kills anything.
        if not usage_exe and final_intent != "process_kill" \
                and self._RX_CLOSE_CMD.search(folded_text) \
                and not self._RX_CLOSE_NOT.search(folded_text):
            try:
                from hck_gpt import process_usage as _pu
                close_exe = _pu.name_in_text(text)
            except Exception:
                close_exe = ""
            if close_exe:
                final_intent, final_conf = "process_kill", max(final_conf, 0.9)

        # ── Domain rule: a question about a moment in the past (week 2) ──────
        # "temperatura wczoraj wieczorem", "busy at 3 am", "the last 10 min"
        # got the state of right now. A span in the words + something the
        # history holds = the history for that span.
        if not usage_exe and final_intent in self._HISTORY_LANDINGS \
                and self._RX_HISTORY_CUE.search(folded_text):
            try:
                from hck_gpt import time_window as _tw
                if _tw.parse(text):
                    final_intent, final_conf = "history_window", max(final_conf, 0.9)
            except Exception:
                pass

        entities = self._extract_entities(tokens, clean_text)
        if usage_exe:
            entities["process"] = usage_exe

        return ParseResult(
            intent=final_intent,
            confidence=final_conf,
            entities=entities,
            tokens=tokens,
            raw_text=text,
        )

    # intents a "how much does <program> use" question wrongly lands on
    _USAGE_LANDINGS = frozenset({
        "unknown", "hw_ram", "hw_cpu", "hw_all", "ram_why_high", "cpu_why_high",
        "process_deep_dive", "top_resource_hog", "processes", "performance",
        "small_talk", "ram_compare", "daily_ram_usage",
    })

    _RX_CLOSE_CMD = re.compile(
        r"^(prosze |please |can you |could you |mozesz |czy mozesz )?(mi )?"
        r"(zamknij|zakoncz|ubij|zabij|close|kill|end|quit|terminate|exit)\b")
    # "wyłącz X" is the per-program startup card here (startup_disable_ask),
    # so it is not a close command; "zamknij X z autostartu" neither
    _RX_CLOSE_NOT = re.compile(
        r"autostart|\bstartu\b|startup|on boot|przy starcie|uslug|service|aktualizac|update|"
        r"powiadom|notification|overlay|nakladk|turbo")

    _HISTORY_LANDINGS = frozenset({
        "unknown", "temperature", "cpu_temp", "gpu_temp", "gpu_temp_why", "top_resource_hog",
        "processes", "hw_ram", "hw_cpu", "hw_gpu", "ram_why_high", "sensor_history",
        "performance", "small_talk", "health_check", "temp_drift", "cpu_usage", "gpu_usage",
    })
    _RX_HISTORY_CUE = re.compile(
        r"temperatur|\btemp|stopni|grzal|goraco|\bhot\b|obciaz|\bload|zajet|uzyci|usage|"
        r"\bram\b|ramu|pamiec|memory|\bcpu\b|\bgpu\b|procesor|karta|karty|graphics|"
        r"busy|happen|dzial|robil|running|was going on|pracowal|activity|aktywnos|"
        r"porownaj|compare|wentylator|\bfan")

    # ── Upgrade Readiness override ────────────────────────────────────────────

    _RX_PART_MODEL = re.compile(
        r"\b(i[3579][- ]?\d{4,5}[a-z]{0,2}|ryzen\s?[3579]\s?\d{4}[a-z0-9]{0,3}"
        r"|ultra\s?[579]\s?\d{3}[a-z]{0,2}|fx[- ]?\d{4}"
        r"|[3-9]\d{3}x3d|rtx\s?\d{4}|gtx\s?\d{3,4}|rx\s?\d{3,4}|arc\s?[ab]\d{3}|ddr[2345])\b")
    _UPGRADE_WORDS = (
        "pasuje", "pasowa", "wejdzie", "wymien", "wymian", "zmien", "zmian",
        "kupic", "kupie", "zakup", "upgrade", "kompatybil", "socket",
        "zadziala", "zadziała", "fit", "compatible", "compatib", "swap",
        "replace", "will work", "work with", "work on my", "work in my",
        # "czy ryzen 7 5800x3d pojdzie na mojej plycie" (2026-11-28); not a
        # bare "pojdzie": "czy pojdzie mi cyberpunk na rtx 3060" is a game
        "pojdzie na moj", "pojdzie z moj", "pojdzie w moj")
    # a card for this processor / this PC, or a named processor (2026-12-13)
    _RX_CARD_FOR = re.compile(r"do moj\w+|z moim|with my|for my|hamowa|hold back|bottleneck")
    _RX_HOLDS_BACK = re.compile(r"hamowa|hold .{0,12}back|bottleneck")
    _RX_NOT_A_PAIR = re.compile(r"\bw gr|\bgame|\bgr[aey]\b|fps|zasilacz|\bpsu\b|\bwat|past[aey]|chlodz|cooler|sterownik|driver")

    @classmethod
    def card_for_cpu(cls, folded_text: str, loose: bool = True) -> bool:
        """A card next to a processor model, or (loose) "for my PC"."""
        cards = [x.group(1)[:2] in ("rt", "gt", "rx", "ar") for x in cls._RX_PART_MODEL.finditer(folded_text)]
        if True not in cards or cls._RX_NOT_A_PAIR.search(folded_text):
            return False
        return False in cards or bool((cls._RX_CARD_FOR if loose else cls._RX_HOLDS_BACK).search(folded_text))

    def _upgrade_compat_override(self, folded_text: str):
        """'upgrade_compat'/'ram_compat' when a concrete part model appears
        next to fit/swap wording, else None. Runs on folded text."""
        m = self._RX_PART_MODEL.search(folded_text)
        if not m:
            return None
        if not any(w in folded_text for w in self._UPGRADE_WORDS):
            # "czy i5-12400f wystarczy do rtx 5070": a processor and a card
            if not self.card_for_cpu(folded_text):
                return None
        return "ram_compat" if m.group(1).startswith("ddr") else "upgrade_compat"

    # ── ML integration ────────────────────────────────────────────────────────

    def _blend_with_ml(
        self, text: str, kw_intent: str, kw_conf: float
    ) -> Tuple[str, float]:
        """
        Blends keyword score with ML classifier output.

        Returns (intent, confidence) pair using the tiered strategy:
          ML conf >= 0.70  -> ML wins outright
          ML conf 0.35–0.69 -> weighted blend
          ML conf < 0.35   -> keyword-only (unchanged)
        """
        try:
            from hck_gpt.intents.ml_classifier import ml_classifier
            if not ml_classifier.is_ready:
                return kw_intent, kw_conf

            ml_intent, ml_conf = ml_classifier.predict(text)

            if ml_conf >= 0.70:
                # ML is very confident - trust it outright, UNLESS a strong
                # keyword phrase disagrees. A high keyword score (>=0.85) means a
                # deliberate multi-word phrase matched (e.g. "czy mój komputer jest
                # przegrzany") - that exact-phrase signal is more reliable than an
                # over-confident Naive Bayes guess on a short query.
                if ml_intent != kw_intent and kw_conf >= 0.85:
                    return kw_intent, kw_conf
                return ml_intent, ml_conf

            if ml_conf >= 0.35:
                # Blend zone: 65% ML + 35% keyword
                if ml_intent == kw_intent:
                    # Agreement -> boost
                    blended = 0.65 * ml_conf + 0.35 * kw_conf
                    return ml_intent, min(1.0, blended)
                else:
                    # Disagreement -> compare weighted scores, pick winner
                    ml_score  = 0.65 * ml_conf
                    kw_score  = 0.35 * kw_conf
                    if ml_score >= kw_score:
                        return ml_intent, min(1.0, ml_score + 0.15 * kw_score)
                    else:
                        return kw_intent, min(1.0, kw_score + 0.15 * ml_score)

        except Exception:
            pass  # ML unavailable -> fall through to keyword

        return kw_intent, kw_conf

    # ── Internal ──────────────────────────────────────────────────────────────

    # Polish accent normalization map (typed without diacritics -> with)
    _PL_ACCENT = str.maketrans(
        "aeosnzcl",
        "aeosnzcl",   # identity - real mapping done via replace below
    )

    _ACCENT_MAP = [
        # without -> with (most common user typos / accent-stripped input)
        ("specyfikacje", "specyfikacja"),
        ("wydajnosc",    "wydajność"),
        ("pamieci",      "pamięci"),
        ("pamicc",       "pamięci"),
        ("procesora",    "procesora"),  # already fine
        ("plyte",        "płytę"),
        ("plyta",        "płyta"),
        ("diagnostike",  "diagnostykę"),
        ("diagnostika",  "diagnostyka"),
        ("temperaturze", "temperaturze"),
        ("temperatur",   "temperatura"),
        ("zdrowia",      "zdrowie"),
        ("procesy",      "procesy"),    # already fine
        ("wydajnosci",   "wydajności"),
        ("specyfokacja", "specyfikacja"),
        ("specyf",       "specyfikacja"),
    ]

    def _normalize_accents(self, text: str) -> str:
        """
        Best-effort Polish accent restoration.
        Maps common accent-stripped words to their accented form.
        Uses word-boundary (\b) matching to avoid replacing within longer words
        (e.g. 'temperatur' must not corrupt 'temperatura' -> 'temperaturaa').
        """
        for stripped, accented in self._ACCENT_MAP:
            text = re.sub(r'\b' + re.escape(stripped) + r'\b', accented, text)
        return text

    # NFD strips ą/ę/ó/ś/ż/ź/ć/ń, but ł/Ł have NO canonical decomposition and
    # survive it untouched - so "było" never folded to "bylo" and every ł-word
    # typed without the stroke (byl, wylacz, plyta, chlodzenie) missed. Map the
    # non-decomposing letters explicitly after the NFD pass.
    _FOLD_EXTRA = str.maketrans({"ł": "l", "Ł": "L", "ø": "o", "Ø": "O",
                                 "đ": "d", "Đ": "D"})

    def _ascii_fold(self, text: str) -> str:
        """Remove diacritics for fuzzy matching (ą->a, ę->e, ł->l, etc.)."""
        import unicodedata
        stripped = "".join(
            c for c in unicodedata.normalize("NFD", text)
            if unicodedata.category(c) != "Mn"
        )
        return stripped.translate(self._FOLD_EXTRA)

    def _tokenize(self, text: str) -> List[str]:
        text = re.sub(r"[^\w\s]", " ", text)
        stop = self._folded_stopwords()
        return [
            t for t in text.split()
            if t not in STOPWORDS and t not in stop and len(t) > 1
        ]

    _FOLDED_STOP = None

    def _folded_stopwords(self) -> set:
        """STOPWORDS without diacritics too (2026-12-06, blind bank 2.0): the folded
        text kept "sie" (from "się"), and "sie" is the start of siema, siemka,
        siemasz and siemano, so "komp się wyłącza" scored 1.6 for greeting."""
        if IntentParser._FOLDED_STOP is None:
            IntentParser._FOLDED_STOP = {self._ascii_fold(w) for w in STOPWORDS}
        return IntentParser._FOLDED_STOP

    @staticmethod
    def _canonical_phrase(text: str) -> str:
        """Normalize punctuation/spacing for exact vocabulary precedence."""
        return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", text)).strip()

    def _score_intent(self, tokens: List[str], full_text: str,
                      patterns: List[str]) -> float:
        score = 0.0
        for pattern in patterns:
            if " " in pattern:
                # Multi-word phrase -> higher reward, check in full text
                if pattern in full_text:
                    score += len(pattern.split()) * 1.5
            else:
                if pattern in tokens:
                    score += 1.0
                elif any(
                    t.startswith(pattern) or (len(t) >= 4 and pattern.startswith(t))
                    for t in tokens
                    if len(t) >= 3 and len(pattern) >= 3
                ):
                    # A short word is no evidence for every longer pattern it
                    # begins: "tak" is not "taktowanie", "dla" not "dlawienie"
                    # (2026-12-06, blind bank 2.0).
                    score += 0.4
                elif len(pattern) >= 5 and any(
                    self._edit_distance(t, pattern) <= 1
                    for t in tokens
                    if abs(len(t) - len(pattern)) <= 2 and len(t) >= 4
                ):
                    # Typo tolerance: 1-character edit distance for longer words
                    score += 0.6
        return score

    def _edit_distance(self, s1: str, s2: str) -> int:
        """Levenshtein distance - fast 1-row DP, early exit if delta > 2."""
        if abs(len(s1) - len(s2)) > 2:
            return 99
        m, n = len(s1), len(s2)
        dp = list(range(n + 1))
        for i in range(1, m + 1):
            prev = dp[0]
            dp[0] = i
            for j in range(1, n + 1):
                temp = dp[j]
                dp[j] = prev if s1[i-1] == s2[j-1] else 1 + min(prev, dp[j], dp[j-1])
                prev = temp
        return dp[n]

    def _extract_entities(self, tokens: List[str],
                          full_text: str) -> Dict[str, str]:
        entities: Dict[str, str] = {}
        # Multi-word entities first
        for phrase, entity in ENTITY_MAP.items():
            if " " in phrase and phrase in full_text:
                entities[entity] = phrase
        # Single-word entities
        for token in tokens:
            if token in ENTITY_MAP:
                ent = ENTITY_MAP[token]
                if ent not in entities:
                    entities[ent] = token
        return entities


# ── Singleton ─────────────────────────────────────────────────────────────────
intent_parser = IntentParser()


def names_card_and_cpu(folded_text: str) -> bool:
    """For the rules: "will a ryzen 5 1600 keep up with an rtx 5070"."""
    return IntentParser.card_for_cpu(folded_text, loose=False)
