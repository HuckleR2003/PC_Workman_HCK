"""hck_gpt.intents.health_center_rules - questions from the Health Center (2.1.0, 2026-12-23)

The Health Center sends ready questions ("Ask hck_GPT" chips, "Continue in
the chat" under a stage or a step). They name topics that broader rules take
for something else ("What is a WHEA error?" read as the Windows name, "Is it
safe to delete temporary files?" as well), so semantic_rules checks these
first, next to the other "Ask hck_GPT" rules.

    hc_explain            "What does the scan stage "X" check?", "Co zmienia krok „X”?",
                          "Explain: <step>", "Wyjaśnij: <step>"
    hc_full_scan          what the full scan / the Health Center does
    hc_temp_safe          is deleting temporary files safe
    hc_never              why PC Workman does not clean the registry (cookies, ...)
    hc_no_driver_download why PC Workman downloads no drivers
    hc_restart_waiting    why a restart waits after an update
    hc_whea               what a WHEA error is
    hc_startup_safe       is switching off startup programs safe
    activity_why          why was <program> frozen / slowed / stopped (the activity
                          log's right-click, 2.1.0); "why is my PC frozen" is a hang
                          and stays out: the question needs "was" / "byl", or a
                          feature named before "zamrozil" / "uspil" (24.12)
    hc_auto_cleanup       what automatic cleanup (once a week) does (24.12)
    activity_log_what     what the activity log shows (24.12)

Text arrives folded (lower case, no Polish letters, no punctuation).
"""
from __future__ import annotations

import re
from typing import Optional

_EXPLAIN = re.compile(r"\b(co sprawdza etap|co zmienia krok|what does the scan stage|what does the step)\b|"
                      r"^(explain|wyjasnij) .{3,80} (worth a look|warto zerknac)$")

_ACTION_WORDS = (r"(frozen|paused|suspended|slowed|stopped|put to sleep|"
                 r"zamrozon\w*|wstrzyman\w*|uspion\w*|spowolnion\w*|zatrzyman\w*)")
_ACTIVITY = re.compile(
    r"^why was .{2,90}\bby (process guard|app hibernation|freezer|sleeping apps|turbo|auto.optimizer|services|ram flush|hck.gpt actions|"
    r"health cent(?:er|re)|startup|fan control)\b|"
    r"^dlaczego (process guard|app hibernation|zamrazarka|uspione aplikacje|turbo|auto.optymalizacja|uslugi|czyszczenie ram|akcje hck.gpt|"
    r"centrum zdrowia|autostart|sterowanie wentylatorami)\b.{2,90}\bbyl\b|"
    r"\bwhy (was|did pc workman (freeze|pause|slow))\b.{1,60}\b" + _ACTION_WORDS + r"|"
    r"\b(dlaczego|czemu)\b.{1,50}\b(byl|zostal|zostala)\b.{0,12}\b" + _ACTION_WORDS + r"|"
    r"^(dlaczego|czemu) (process guard|app hibernation|hibernacja aplikacji|turbo|auto.optymalizacja)\b.{0,20}"
    r"\b(zamrozil\w*|uspil\w*|wstrzymal\w*|spowolnil\w*|zatrzymal\w*)")

_RULES = (
    # a WHEA error in general; the stop code WHEA_UNCORRECTABLE_ERROR keeps its own answer
    ("hc_whea", re.compile(r"^(?!.*\buncorrectable\b)(?:.*\bwhea\b.{0,40}\b(co to|czym jest|znaczy|oznacza|mean|means)\b|"
                           r".*\b(co to|czym jest|what is|what s|whats|explain|wyjasnij)\b.{0,25}\bwhea\b)")),
    ("hc_full_scan", re.compile(
        r"\b(co|jak|czy|what|how|is|does)\b.{0,40}\b(pelny skan|pelnego skanu|full scan|centrum zdrowia|health cent(?:er|re))\b|"
        r"\b(pelny skan|full scan|centrum zdrowia|health cent(?:er|re))\b.{0,40}\b(sprawdza|robi|dziala|zmienia|checks?|does|works?|changes?)\b")),
    ("hc_temp_safe", re.compile(
        r"\b(bezpieczn\w*|safe|moge|can i|should i|warto)\b.{0,40}\b(plik\w* tymczasow\w*|temporary files?|temp files?)\b|"
        r"\b(plik\w* tymczasow\w*|temporary files?|temp files?)\b.{0,40}\b(bezpieczn\w*|safe)\b")),
    ("hc_never", re.compile(
        r"\b(dlaczego|czemu|why)\b.{0,40}\b(nie czysci\w*|nie usuwa\w*|not clean\w*|not delete\w*|doesn t clean|does not clean)\b"
        r".{0,30}\b(rejestr\w*|registry|ciasteczk\w*|cookies|skrot\w*|shortcuts|prefetch)\b")),
    ("hc_no_driver_download", re.compile(
        r"\b(dlaczego|czemu|why)\b.{0,40}\b(nie pobiera\w*|not download\w*|doesn t download|does not download)\b.{0,20}"
        r"\b(sterownik\w*|drivers?)\b")),
    ("hc_restart_waiting", re.compile(
        r"\b(dlaczego|czemu|why)\b.{0,30}\b(czeka\w*|waiting|pending)\b.{0,20}\brestart\w*|"
        r"\b(dlaczego|czemu|why)\b.{0,30}\brestart\w*\b.{0,10}\b(czeka\w*|waiting|pending)\b|"
        r"\brestart\w*\b.{0,15}\b(czeka\w*|waiting|pending)\b.{0,30}\b(aktualizac\w*|update)")),
    ("hc_auto_cleanup", re.compile(
        r"\b(automatyczn\w* (czyszczeni\w*|sprzatani\w*)|samo sie czysci|automatic clean(ing|up)|auto clean(ing|up)?|"
        r"clean(s)? by itself|cleaning by itself|weekly clean(ing|up))\b")),
    ("activity_log_what", re.compile(
        r"\b(co|jak|czy|po co|what|how|why|is|does)\b.{0,30}\b(dziennik\w* aktywnosci|activity log)\b|"
        r"\b(dziennik\w* aktywnosci|activity log)\b.{0,30}\b(pokazuje|zapisuje|to|shows?|records?|keeps?|is)\b")),
    ("hc_startup_safe", re.compile(
        r"\b(czy|is)\b.{0,20}\b(wylaczenie autostartu|turn(ing)? off startup programs|disabling startup programs)\b.{0,20}"
        r"\b(bezpieczn\w*|safe)\b|"
        r"\bis it safe to (turn off|disable) (my )?startup programs\b|"
        r"\bczy (bezpiecznie|mozna bezpiecznie) wylaczyc programy z autostartu\b")),
)


def route_health_center(text: str) -> Optional[str]:
    t = (text or "").strip()
    if not t:
        return None
    if _EXPLAIN.search(t):
        return "hc_explain"
    if _ACTIVITY.search(t):
        return "activity_why"
    for intent, rx in _RULES:
        if rx.search(t):
            return intent
    return None


INTENTS = ("hc_explain", "hc_full_scan", "hc_temp_safe", "hc_never", "hc_no_driver_download",
           "hc_restart_waiting", "hc_whea", "hc_startup_safe", "activity_why", "hc_auto_cleanup",
           "activity_log_what")
