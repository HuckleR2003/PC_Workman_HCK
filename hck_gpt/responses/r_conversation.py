"""Conversation Director responses.

These handlers operate on SessionMemory's bounded ConversationFrame. They do
not replace category handlers or guided flows. Their job is to keep a diagnosis
coherent when the user corrects a subject, supplies a short missing detail, or
returns after trying advice.
"""
from __future__ import annotations

import re
import unicodedata

from hck_gpt.responses.common import List, ParseResult, _t

# Where each kind of answer gets its facts, for a bare "why" after it (2026-11-29).
_ANSWER_SOURCES = {
    "why_slow": ("Z odczytów na żywo (CPU, RAM, procesy) porównanych z Twoją średnią z 7 dni i z tego, ile pamięci ma ten komputer.",
                 "From live readings (CPU, RAM, processes) compared with your own 7-day average and the memory this PC has."),
    "performance": ("Z odczytów na żywo i z historii tego komputera: RAM, procesy, ustawienia pamięci (XMP).",
                    "From live readings and this PC's history: RAM, processes, memory settings (XMP)."),
    "temperature": ("Z zakresów, których nauczyłem się na tym komputerze dla każdego obciążenia: 5-95% jego własnych odczytów.",
                    "From the ranges I learned on this PC for each workload: 5-95% of its own readings."),
    "games_held_back": ("Z pomiaru co 3 sekundy w czasie gry. Gdzie go nie mam, ze średnich minuta po minucie: RAM od 85%, potem GPU od 90%, potem CPU od 85%.",
                        "Measured every 3 seconds while you play. Where I have no such measurement, from minute averages: RAM at 85%, then GPU at 90%, then CPU at 85%."),
    "upgrade_advice": ("Z 14 dni Twojego użytkowania i z tego, co ogranicza Twoje gry, ważone czasem grania.",
                       "From 14 days of your use and from what holds back your games, weighted by the time played."),
    "restart_check": ("Z dziennika systemowego Windows: Kernel-Power 41 (restart bez zamknięcia) i BugCheck 1001 (niebieski ekran).",
                      "From the Windows System log: Kernel-Power 41 (restart without shutdown) and BugCheck 1001 (blue screen)."),
    "health_check": ("Z jednej oceny zdrowia: stabilność z dziennika Windows, pamięć z 7 dni, dyski, temperatury w grach.",
               "From one health score: stability from the Windows log, memory over 7 days, drives, temperatures in games."),
    "process_identity": ("Z biblioteki ponad 1800 opisanych procesów i, gdy proces działa, z jego podpisu i lokalizacji.",
                         "From the library of over 1,800 described processes and, when it runs, its signature and location."),
    "virus_check": ("Z podpisów cyfrowych działających programów, ich nazw i folderów. To nie jest skan plików na dysku.",
                    "From the digital signatures of running programs, their names and folders. It is not a scan of the files on the disk."),
    "pc_changes": ("Z porównania ostatniej doby z wcześniejszymi dniami: zapisy co minutę, dziennik Windows i lista programów.",
                   "From comparing the last day with the days before: records every minute, the Windows log and the program list."),
    "history_window": ("Z zapisów PC Workmana: co minutę, a starsze dni co 5 minut i co godzinę.",
                       "From PC Workman's own records: every minute, older days every 5 minutes and every hour."),
    "game_can_run": ("Z wymagań podanych przez twórców gry i z tego, co masz w komputerze. Moc kart porównuję tabelą, nie testem.",
                     "From the requirements the game's makers publish and what this PC has. Cards are compared by a table, not a test."),
    "upgrade_compat": ("Z tabeli płyt, chipsetów i gniazd oraz z tego, co Windows mówi o Twojej płycie.",
                       "From a table of boards, chipsets and sockets and what Windows reports about your board."),
    "xmp_check": ("Z numeru części Twoich kości RAM i prędkości, z jaką Windows je widzi.",
                  "From your RAM sticks' part number and the speed Windows reports them at."),
    "power_cost": ("To model z mocy Twoich części i obciążenia z 7 dni, nie pomiar. Dokładnie zmierzy to tylko watomierz w gniazdku.",
                   "A model from your parts' power and 7 days of load, not a measurement. Only a plug-in meter measures it exactly."),
}


def _fold(text: str) -> str:
    value = "".join(
        char for char in unicodedata.normalize("NFD", (text or "").lower())
        if unicodedata.category(char) != "Mn"
    ).translate(str.maketrans({"ł": "l", "ø": "o", "đ": "d"}))
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s.-]", " ", value)).strip()


def _subject(frame: dict, lang: str) -> str:
    value = frame.get("subject_value") or ""
    kind = frame.get("subject_kind") or ""
    if value and value != "game":
        return value
    labels = {
        "component": ("podzespół", "component"),
        "process": ("proces", "process"),
        "part": ("część", "part"),
        "game": ("gra", "game"),
    }
    pl, en = labels.get(kind, ("ten problem", "this issue"))
    return en if lang == "en" else pl


def _outcome(raw: str) -> str:
    text = _fold(raw)
    if any(x in text for x in (
            "jest lepiej", "pomoglo", "dziala lepiej", "it is better",
            "works better", "that helped")):
        return "better"
    if any(x in text for x in (
            "jest gorzej", "pogorszylo", "worse", "got worse")):
        return "worse"
    if any(x in text for x in (
            "bez zmian", "nie pomoglo", "tak samo", "no change",
            "did not help", "same as before")):
        return "same"
    return "done"


def _delta_lines(deltas: dict, lang: str) -> List[str]:
    labels = {
        "cpu_pct": "CPU", "ram_pct": "RAM", "gpu_pct": "GPU",
        "cpu_temp": "CPU temp", "gpu_temp": "GPU temp",
    }
    lines = []
    for key in ("cpu_pct", "ram_pct", "gpu_pct", "cpu_temp", "gpu_temp"):
        if key not in deltas:
            continue
        delta = float(deltas[key])
        unit = "°C" if "temp" in key else " pp"
        direction = (_t(lang, "wyżej", "higher") if delta > 0
                     else _t(lang, "niżej", "lower") if delta < 0
                     else _t(lang, "bez zmiany", "unchanged"))
        lines.append(
            f"  {labels[key]}: {abs(delta):.1f}{unit} {direction}"
            if delta else f"  {labels[key]}: {direction}"
        )
    return lines


def _missing_question(key: str, lang: str, attempt: int = 1) -> str:
    questions = {
        "where_it_happens": (
            "Gdzie dokładnie to występuje: w grze, przeglądarce, przy starcie czy na pulpicie?",
            "Where exactly does it happen: in a game, browser, at startup, or on the desktop?",
        ),
        "when_during_game": (
            "Czy zaczyna się od razu, czy dopiero po kilku lub kilkunastu minutach gry?",
            "Does it start immediately, or only after several minutes of play?",
        ),
        "lag_type": (
            "Czy spadają FPS i obraz przycina, czy raczej rośnie ping i postać przeskakuje?",
            "Do FPS drop and the image stutter, or does ping rise and movement rubber-band?",
        ),
        "target_part": (
            "Jaki dokładny model części bierzesz pod uwagę?",
            "Which exact part model are you considering?",
        ),
        "workload": (
            "Do czego komputer ma służyć najczęściej: gry, praca, montaż czy programowanie?",
            "What is the PC mainly for: gaming, office work, editing, or development?",
        ),
        "budget": (
            "Jaki jest maksymalny budżet i w jakiej walucie?",
            "What is the maximum budget and currency?",
        ),
        "recurrence": (
            "Czy ten problem pojawił się pierwszy raz, czy już wcześniej wracał?",
            "Is this the first occurrence, or has the problem returned before?",
        ),
    }
    pl, en = questions.get(key, (
        "Jaki jeden szczegół zauważyłeś tuż przed problemem?",
        "What one detail did you notice just before the issue?",
    ))
    if attempt > 1:
        retry_questions = {
            "where_it_happens": (
                "Wybierz najbliższe: gra, przeglądarka, start Windows czy sam pulpit?",
                "Pick the closest match: game, browser, Windows startup, or the desktop?",
            ),
            "when_during_game": (
                "Wybierz najbliższe: od razu, po kilku minutach, w połowie czy pod koniec meczu?",
                "Pick the closest match: immediately, after a few minutes, mid-match, or near the end?",
            ),
            "lag_type": (
                "Jedno rozróżnienie: skacze ping lub postać, czy rwie obraz, FPS albo sterowanie?",
                "One distinction: does ping or movement jump, or do the image, FPS, or controls hitch?",
            ),
        }
        pl, en = retry_questions.get(key, (pl, en))
    return en if lang == "en" else pl



_CONTEXT_WORDS = {
    "gaming":  ("w grze", "in a game"),
    "desktop": ("na pulpicie", "on the desktop"),
    "browser": ("w przeglądarce", "in the browser"),
    "startup": ("przy starcie", "at startup"),
    "work":    ("przy pracy", "while working"),
}


# stored values -> words (2026-11-17: "częstotliwość: consistent",
# "rodzaj: network" were shown raw)
_VALUE_WORDS = {
    "fps": ("spadki FPS", "FPS drops"), "stutter": ("przycięcia", "stutter"),
    "network": ("sieć / ping", "network / ping"), "freeze": ("zawieszanie", "freezing"),
    "hitching": ("szarpanie", "hitching"), "latency": ("opóźnienie", "latency"),
    "rubberband": ("przeskakiwanie postaci", "rubber-banding"),
    "slow": ("ogólne spowolnienie", "general slowness"), "unclear": ("niejasny", "unclear"),
    "consistent": ("cały czas", "all the time"), "constantly": ("cały czas", "all the time"),
    "intermittent": ("od czasu do czasu", "now and then"), "sometimes": ("czasami", "sometimes"),
    "occasionally": ("czasami", "now and then"), "randomly": ("losowo", "randomly"),
    "recurring": ("powtarza się", "keeps coming back"), "first_time": ("pierwszy raz", "first time"),
    "immediately": ("od razu", "right away"), "after_a_while": ("po chwili", "after a while"),
    "mid_session": ("w trakcie", "midway"), "late_session": ("po dłuższym czasie", "after a long time"),
    "windows_update": ("po aktualizacji Windows", "after a Windows update"),
    "game_update": ("po aktualizacji gry", "after a game update"),
    "new_install": ("po instalacji programu", "after an install"),
    "settings_change": ("po zmianie ustawień", "after a settings change"),
    "all_games": ("wszystkie gry", "all games"), "one_game": ("jedna gra", "one game"),
    "system_wide": ("cały system", "the whole system"),
}


def _human_detail(key, label, value, lang):
    """One remembered detail as words: "w grze", "gra: GTA 5"."""
    pl = lang != "en"
    if key == "context" and value in _CONTEXT_WORDS:
        return _CONTEXT_WORDS[value][0 if pl else 1]
    if value in _VALUE_WORDS:
        return f"{label}: {_VALUE_WORDS[value][0 if pl else 1]}"
    if key == "game":
        name = " ".join(w.upper() if len(w) <= 3 else w.capitalize()
                        for w in str(value).split())
        return f"{label}: {name}"
    return f"{label}: {value}"

_ALT_SETS = (
    (("hw_storage", "disk_health", "free_space", "disk_usage_why"),
     (("stan zdrowia dysku", "disk health"), ("co zapisuje na dysk", "what is using my disk"),
      ("co spowalnia komputer", "why is my pc slow"))),
    (("hw_ram", "ram_why_high", "daily_ram_usage", "ram_compare", "ram_flush"),
     (("co zjada RAM", "what is using my ram"), ("czy mogę dołożyć RAM", "can i add more ram"),
      ("co spowalnia komputer", "why is my pc slow"))),
    (("hw_cpu", "cpu_why_high"),
     (("temperatura procesora", "cpu temperature"), ("co obciąża procesor", "what is using my cpu"),
      ("czy mój procesor wystarczy do gier", "is my cpu good enough for games"))),
    (("hw_gpu", "gpu_temp_why", "gpu_not_used", "vram_check"),
     (("temperatura karty graficznej", "gpu temperature"), ("temperatury z wczoraj", "temperatures yesterday"),
      ("co spowalnia komputer", "why is my pc slow"))),
    (("temperature", "temp_drift", "history_window", "sensor_history"),
     (("temperatury z wczoraj", "temperatures yesterday"), ("co grzeje komputer", "what is heating my pc"),
      ("czy wentylatory działają", "are my fans working"))),
    (("top_resource_hog", "processes", "process_identity", "process_kill", "process_usage", "process_info"),
     (("co zjada RAM", "what is using my ram"), ("co obciąża procesor", "what is using my cpu"),
      ("co spowalnia komputer", "why is my pc slow"))),
)
_ANSWERED_ABOUT = {
    "hw_storage": ("listę dysków i wolne miejsce", "your drives and free space"),
    "hw_ram": ("pamięć RAM, którą masz", "the RAM you have"),
    "hw_cpu": ("model procesora", "your processor model"),
    "hw_gpu": ("model karty graficznej", "your graphics card model"),
    "hw_all": ("specyfikację komputera", "your PC specs"),
    "temperature": ("temperatury z tej chwili", "the temperatures right now"),
    "gpu_temp_why": ("temperaturę karty graficznej", "the GPU temperature"),
    "top_resource_hog": ("programy, które zużywają najwięcej", "the programs using the most"),
    "processes": ("procesy, które najbardziej obciążają procesor", "the processes loading the CPU most"),
    "history_window": ("historię z tego czasu", "the history for that time"),
    "process_usage": ("zużycie jednego programu", "one program's usage"),
    "process_identity": ("co to za proces", "what that process is"),
    "process_kill": ("czy można zamknąć ten program", "whether that program can be closed"),
    "why_slow": ("diagnozę spowolnienia", "a slowdown diagnosis"),
    "disk_health": ("stan zdrowia dysków", "the health of your drives"),
}
_ALT_DEFAULT = (("specyfikacja komputera", "my pc specs"), ("co spowalnia komputer", "why is my pc slow"),
                ("temperatura procesora", "cpu temperature"))


class ConversationResponses:
    def _resp_clarify_alternatives(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """'nie o to pytałem' / 'that's not what I asked' (2.0.0 week 2,
        pattern 7): say what the last answer was about and offer the nearest
        other questions, instead of the fallback."""
        from hck_gpt.memory.session_memory import session_memory
        prev = [t for t in session_memory.recent_turn_context(4)
                if t.get("intent") not in session_memory._CONTROL_INTENTS
                and t.get("intent") not in ("clarify_alternatives", "small_talk")]
        last = prev[-1] if prev else {}
        intent = last.get("intent", "")
        asked = (last.get("raw_text") or "").strip()
        alts = next((a for keys, a in _ALT_SETS if intent in keys), _ALT_DEFAULT)
        what = _ANSWERED_ABOUT.get(intent)
        if asked and what:
            head = _t(lang, f" Przepraszam, chybiłem. Na „{asked}” pokazałem {what[0]}.",
                      f" Sorry, I missed. For \"{asked}\" I showed {what[1]}.")
        else:
            head = _t(lang, " Przepraszam, chybiłem.", " Sorry, I missed.")
        lines = [self.PREFIX + head, _t(lang, "  Może chodziło Ci o jedno z tych:", "  Maybe you meant one of these:")]
        for pl, en in alts:
            lines.append(f"  • {_t(lang, pl, en)}")
        lines.append(_t(lang,
            "  Albo napisz to innymi słowami, najlepiej z nazwą podzespołu, programu albo czasu (np. „wczoraj wieczorem”).",
            "  Or put it in other words, best with the name of the part, the program or the time (e.g. \"last night\")."))
        return lines

    def _resp_correct_subject(self, r: ParseResult,
                              lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        before = session_memory.frame_snapshot()
        kind, value = session_memory.correct_subject_from_text(r.raw_text)
        if not value:
            return [
                self.PREFIX + _t(
                    lang,
                    " Rozumiem, że poprawiasz temat, ale nie widzę nowego podzespołu, procesu ani części.",
                    " I understand that you are correcting the subject, but I cannot identify the new component, process, or part.",
                ),
                _t(lang, "  Napisz np. „nie GPU, tylko CPU”.",
                         "  Write, for example, 'not the GPU, the CPU'."),
            ]
        # The same question about the corrected component, answered now
        # (2.0.0 week 2, pattern 7): "jaki mam procesor" -> "nie to, chodziło
        # mi o kartę graficzną" gets the graphics card, not "Now diagnosing".
        if kind == "component":
            from hck_gpt.memory.session_memory import swap_intent
            prev = [t.get("intent", "") for t in session_memory.recent_turn_context(4)
                    if t.get("intent") not in session_memory._CONTROL_INTENTS
                    and t.get("intent") not in ("unknown", "small_talk", "clarify_alternatives")]
            target = swap_intent(prev[-1], value) if prev else ""
            handler = getattr(self, f"_resp_{target}", None) if target else None
            if handler:
                names = {"cpu": ("procesor", "the processor"), "gpu": ("kartę graficzną", "the graphics card"),
                         "ram": ("pamięć RAM", "the RAM"), "storage": ("dysk", "the drive"),
                         "motherboard": ("płytę główną", "the motherboard")}
                pl, en = names.get(value, (value, value))
                sub = ParseResult(intent=target, confidence=0.95, entities={value: value},
                                  tokens=[], raw_text=f"{r.raw_text} {value}")
                try:
                    body = list(handler(sub, lang))
                except Exception:
                    body = []
                if body:
                    note = self.PREFIX + _t(lang, f" Jasne, chodzi o {pl}:", f" Got it, you meant {en}:")
                    first = str(body[0])
                    if first.startswith(self.PREFIX):
                        body[0] = "  " + first[len(self.PREFIX):].lstrip()
                    return [note] + body
        old = before.get("subject_value") or _t(lang, "poprzedni temat", "the previous subject")
        return [
            self.PREFIX + _t(lang, " Poprawione.", " Corrected."),
            _t(lang, f"  Było: {old}", f"  Before: {old}"),
            _t(lang, f"  Teraz diagnozuję: {value}", f"  Now diagnosing: {value}"),
            _t(lang, "  Zachowuję cel rozmowy i zebrane fakty, ale nie przenoszę założeń o starym podzespole.",
                     "  I am keeping the goal and confirmed facts, but not assumptions about the old subject."),
        ]

    def _resp_explain_previous_advice(self, r: ParseResult,
                                      lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        frame = session_memory.frame_snapshot()
        prev = [t for t in session_memory.topic_history() if t not in
                ("explain_previous_advice", "unknown", "small_talk")]
        src = _ANSWER_SOURCES.get(prev[-1]) if prev else None
        # The last answer's own sources first; the frame's stored advice was the
        # whole answer glued with " | " (2026-11-29, "why" after upgrade advice)
        if src or not frame or not frame.get("advice"):
            # No advice in the frame: say where the last answer came from
            # (2026-11-29: a bare "why" after an answer got "I do not have an
            # active piece of advice", while the answer had its reasons).
            figures = []
            try:
                figures = session_memory.thread.evidence(3)
            except Exception:
                pass
            if not src and figures:
                return [self.PREFIX + _t(lang, " Zdecydowały te liczby:", " These figures decided:"),
                        *[f"  · {x}" for x in figures],
                        _t(lang, "  To odczyty tego komputera. Nic tu nie pochodzi z internetu.",
                           "  These are this PC's own readings. Nothing here comes from the internet.")]
            if src:
                return [self.PREFIX + _t(lang, " Skąd ta odpowiedź:", " Where that answer came from:"),
                        "  " + _t(lang, src[0], src[1]),
                        *([_t(lang, "  Zdecydowało: ", "  What decided: ") + " | ".join(figures[:2])] if figures else []),
                        _t(lang, "  Nic tu nie jest zgadywane ani pobierane z internetu: to odczyty tego komputera.",
                           "  Nothing here is guessed or fetched from the internet: these are this PC's own readings.")]
            return [self.PREFIX + _t(
                lang,
                " Nie mam w tej sesji aktywnej porady do wyjaśnienia. Najpierw opisz problem albo wskaż wcześniejszy krok.",
                " I do not have an active piece of advice to explain in this session. Describe the issue or name the earlier step first.",
            )]
        evidence = frame.get("evidence") or {}
        facts = ", ".join(f"{k}={v}" for k, v in list(evidence.items())[:4])
        lines = [
            self.PREFIX + _t(lang, " Poprzednia porada nie była strzałem w ciemno:",
                             " The previous advice was not a blind guess:"),
            f"  {_subject(frame, lang)}: {frame['advice']}",
        ]
        if facts:
            lines.append(_t(lang, f"  Oparłem ją na: {facts}.",
                                  f"  It was based on: {facts}."))
        else:
            lines.append(_t(
                lang,
                "  Oparłem ją na rodzaju objawu, ale brakuje jeszcze pomiaru potwierdzającego przyczynę.",
                "  It was based on the symptom type, but a confirming measurement is still missing.",
            ))
        if frame.get("missing_evidence"):
            lines.append(_t(
                lang,
                "  To nadal hipoteza robocza, bo nie mam jeszcze: " + ", ".join(frame["missing_evidence"][:3]) + ".",
                "  It is still a working hypothesis because I still lack: " + ", ".join(frame["missing_evidence"][:3]) + ".",
            ))
        return lines

    def _resp_verify_after_action(self, r: ParseResult,
                                  lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        frame = session_memory.frame_snapshot()
        if not frame or not frame.get("advice"):
            return [self.PREFIX + _t(
                lang,
                " Nie mam aktywnego kroku do weryfikacji. Powiedz, co zostało zmienione, a zbuduję nowy punkt odniesienia.",
                " I do not have an active step to verify. Tell me what changed and I will establish a new baseline.",
            )]
        result = _outcome(r.raw_text)
        current = session_memory.collect_live_evidence()
        deltas = session_memory.compare_frame_evidence(current)
        if result == "done":
            session_memory.set_advice_state("accepted", "waiting")
            lines = [self.PREFIX + _t(
                lang,
                " Mam ten krok jako wykonany. Nie ogłoszę sukcesu tylko dlatego, że kliknięcie się udało.",
                " I have marked the step as completed. I will not call it a success just because the action ran.",
            )]
            lines.extend(_delta_lines(deltas, lang))
            lines.append(_t(lang, "  Jest odczuwalnie lepiej, bez zmian czy gorzej?",
                                  "  Does it feel better, unchanged, or worse?"))
            return lines

        session_memory.record_verification(result, current)
        heads = {
            "better": ("To ważny sygnał: objaw osłabł.", "That matters: the symptom eased."),
            "same": ("Dobrze, nie będziemy bronić porady, która nie pomogła.",
                     "Good, we will not defend advice that did not help."),
            "worse": ("Cofnij tę zmianę, jeśli jest odwracalna i bezpieczna.",
                      "Revert that change if it is reversible and safe."),
        }
        pl, en = heads[result]
        lines = [self.PREFIX + (en if lang == "en" else pl)]
        lines.extend(_delta_lines(deltas, lang))
        if result == "better":
            lines.append(_t(
                lang,
                "  Zostawmy stan na kilka minut i sprawdźmy, czy poprawa utrzyma się pod tym samym obciążeniem.",
                "  Keep this state for a few minutes and check whether the improvement holds under the same workload.",
            ))
        elif result == "same":
            missing, attempt = session_memory.next_frame_question(mark_asked=True)
            lines.append("  " + _missing_question(
                missing or "next_evidence", lang, attempt,
            ))
        else:
            lines.append(_t(
                lang,
                "  Po cofnięciu porównamy stan ponownie, zanim przejdziemy do innej przyczyny.",
                "  After reverting, we will compare again before testing another cause.",
            ))
        return lines

    def _resp_compare_after_change(self, r: ParseResult,
                                   lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        frame = session_memory.frame_snapshot()
        if not frame or not frame.get("baseline"):
            return [self.PREFIX + _t(
                lang,
                " Nie mam uczciwego pomiaru sprzed zmiany, więc nie wymyślę różnicy. Mogę zapisać stan teraz jako nowy punkt odniesienia.",
                " I do not have an honest pre-change measurement, so I will not invent a difference. I can save the current state as a new baseline.",
            )]
        current = session_memory.collect_live_evidence()
        deltas = session_memory.compare_frame_evidence(current)
        session_memory.record_verification("measured", current)
        lines = [self.PREFIX + _t(
            lang,
            " Porównanie z pomiarem zapisanym przy poprzedniej poradzie:",
            " Comparison with the measurement saved alongside the previous advice:",
        )]
        measured = _delta_lines(deltas, lang)
        if measured:
            lines.extend(measured)
            lines.append(_t(
                lang,
                "  To chwilowy odczyt, nie dowód przyczynowy. Najważniejsze jest porównanie przy podobnym obciążeniu.",
                "  This is an instantaneous reading, not proof of causation. Compare under a similar workload.",
            ))
        else:
            lines.append(_t(
                lang,
                "  Brakuje wspólnych, wiarygodnych metryk przed i po zmianie.",
                "  There are no shared reliable metrics before and after the change.",
            ))
        return lines

    def _resp_continue_diagnosis(self, r: ParseResult,
                                 lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        details = session_memory.conversation_details(r.raw_text)
        frame = session_memory.active_frame()
        if frame is None:
            return [
                self.PREFIX + _t(lang, " Zacznijmy bez zgadywania.", " Let us start without guessing."),
                "  " + _missing_question("where_it_happens", lang),
            ]
        before = session_memory.frame_snapshot()
        if details.get("game"):
            session_memory.set_frame_subject("game", str(details["game"]))
        if details:
            session_memory.record_frame_evidence(details, frame.goal,
                                                 "continue_diagnosis")
        frame_data = session_memory.frame_snapshot()
        evidence = frame_data.get("evidence") or {}
        lines = [self.PREFIX + _t(
            lang,
            " Dopisuję ten szczegół do tej samej diagnozy, nie zaczynam od zera.",
            " I am adding that detail to the same diagnosis, not starting over.",
        )]
        accepted = []
        for key, label in (
            ("context", _t(lang, "miejsce", "context")),
            ("game", _t(lang, "gra", "game")),
            ("timing", _t(lang, "moment", "timing")),
            ("lag_kind", _t(lang, "rodzaj", "type")),
            ("recurrence", _t(lang, "powtarzalność", "recurrence")),
            ("frequency", _t(lang, "częstotliwość", "frequency")),
            ("scope", _t(lang, "zakres", "scope")),
            ("trigger", _t(lang, "punkt startowy", "trigger")),
        ):
            if key in details:
                accepted.append(_human_detail(key, label, details[key], lang))
        if accepted:
            # read as a sentence, not "miejsce=gaming, gra=gta 5" (second
            # long test, 2026-11-17)
            lines.append(_t(lang, "  Zapisane: ", "  Noted: ") + ", ".join(accepted) + ".")

        previous_evidence = before.get("evidence") or {}
        revised = [
            key for key, value in details.items()
            if key in previous_evidence and previous_evidence[key] != value
        ]
        if revised:
            changes = ", ".join(
                f"{key}: {previous_evidence[key]} -> {details[key]}"
                for key in revised[:3]
            )
            lines.append(_t(
                lang,
                f"  Aktualizuję wcześniejsze ustalenie: {changes}.",
                f"  I am revising the earlier detail: {changes}.",
            ))

        missing = frame_data.get("missing_evidence") or []
        if missing:
            question, attempt = session_memory.next_frame_question(
                mark_asked=True,
            )
            lines.append("  " + _missing_question(
                question or missing[0], lang, attempt,
            ))
        elif evidence.get("context") == "gaming":
            # with the picture complete, check what is checkable now instead
            # of only asking to reproduce it (2026-11-17)
            lines.append(_t(lang,
                "  Mamy już miejsce, moment i typ problemu. Co sprawdziłem na tym komputerze:",
                "  We have the context, timing and issue type. What I checked on this PC:"))
            try:
                lines += self._fps_checklist(lang)
            except Exception:
                pass
            lines.append(_t(lang,
                "  Po zmianach odtwórz problem w tej samej grze i napisz „sprawdź ponownie”.",
                "  After changes, reproduce it in the same game and say 'check again'."))
            lines.append("§OFFER optimize")
        else:
            lines.append(_t(lang,
                "  Co sprawdziłem na tym komputerze:", "  What I checked on this PC:"))
            try:
                lines += self._fps_checklist(lang)
            except Exception:
                pass
            lines.append(_t(
                lang,
                "  Powtórz objaw, a potem napisz „sprawdź ponownie”, porównam pomiary.",
                "  Reproduce the issue, then say 'check again' and I compare the readings.",
            ))
        return lines

    def _resp_decline_advice(self, r: ParseResult,
                             lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        if not session_memory.set_advice_state("declined", "none"):
            return [self.PREFIX + _t(lang, " Jasne. Nie mam teraz aktywnej operacji do pominięcia.",
                                           " Understood. There is no active operation to skip." )]
        return [
            self.PREFIX + _t(lang, " Jasne, odkładamy ten krok. Nie wykonam go ani nie będę naciskał.",
                             " Understood, we are leaving that step alone. I will not run it or push it."),
            _t(lang, "  Zachowuję samą diagnozę. Możemy szukać wariantu tylko obserwacyjnego albo całkowicie odwracalnego.",
                     "  I am keeping the diagnosis. We can look for an observation-only or fully reversible alternative."),
        ]

    def _resp_explain_confidence(self, r: ParseResult,
                                 lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        frame = session_memory.frame_snapshot()
        if not frame:
            return [self.PREFIX + _t(
                lang,
                " Nie mam aktywnej diagnozy, więc nie podam sztucznego procentu pewności.",
                " There is no active diagnosis, so I will not give you a made-up confidence percentage.",
            )]
        confidence = float(frame.get("confidence") or 0)
        evidence = frame.get("evidence") or {}
        missing = frame.get("missing_evidence") or []
        if confidence >= 0.9 and evidence and not missing:
            level = _t(lang, "wysoka", "high")
        elif confidence >= 0.65 and (evidence or not missing):
            level = _t(lang, "umiarkowana", "moderate")
        else:
            level = _t(lang, "wstępna", "preliminary")
        lines = [
            self.PREFIX + _t(lang, f" Pewność diagnozy: {level}.",
                             f" Diagnostic confidence: {level}."),
            _t(lang,
               "  Pewność routingu pytania nie jest tym samym co pewność przyczyny problemu.",
               "  Confidence in understanding the question is not confidence in the root cause."),
        ]
        if evidence:
            lines.append(_t(lang, f"  Potwierdzone w rozmowie: {len(evidence)} fakt(y).",
                                  f"  Confirmed in the conversation: {len(evidence)} fact(s)."))
        if missing:
            lines.append(_t(lang, "  Brakuje: " + ", ".join(missing[:3]) + ".",
                                  "  Missing: " + ", ".join(missing[:3]) + "."))
        return lines

    def _resp_compat_missing_details(self, r: ParseResult,
                                     lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        frame = session_memory.ensure_frame("upgrade", "compat_missing_details")
        snap = session_memory.frame_snapshot()
        known = []
        try:
            from core import hardware_compat as hc
            platform = hc.current_platform()
            for key in ("board", "socket", "chipset", "ram_actual"):
                if platform.get(key):
                    known.append(f"{key}={platform[key]}")
        except Exception:
            platform = {}
        if snap.get("subject_value"):
            known.append(_t(lang, "część=", "part=") + snap["subject_value"])
        missing = list(snap.get("missing_evidence") or [])
        if not platform.get("board"):
            missing.insert(0, "motherboard")
        lines = [self.PREFIX + _t(
            lang,
            " Sprawdzę kompatybilność tylko z danych, które naprawdę znam.",
            " I will check compatibility only from data I actually know.",
        )]
        if known:
            lines.append(_t(lang, "  Już mam: ", "  Already known: ") + ", ".join(known))
        if missing:
            lines.append(_t(lang, "  Nadal potrzebuję: ", "  Still needed: ")
                         + ", ".join(dict.fromkeys(missing)))
        lines.append(_t(
            lang,
            "  Przy karcie graficznej dodatkowo potwierdź model zasilacza i miejsce w obudowie. Tych danych Windows zwykle nie wykrywa.",
            "  For a graphics card, also confirm the PSU model and case clearance. Windows usually cannot detect those facts.",
        ))
        return lines

    def _resp_upgrade_budget(self, r: ParseResult,
                             lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        details = session_memory.conversation_details(r.raw_text)
        budget = details.get("budget")
        if not budget:
            session_memory.ensure_frame("upgrade", "upgrade_budget")
            return [
                self.PREFIX + _t(lang, " Uwzględnię budżet bez naciągania go pod droższe części.",
                                 " I will respect the budget instead of stretching it toward pricier parts."),
                "  " + _missing_question("budget", lang),
            ]
        session_memory.record_frame_evidence(
            {"budget": budget}, "upgrade", "upgrade_budget")
        steps = self._budget_steps(r, lang)      # r_everyday7: the first step for this PC
        if steps:
            return steps
        return [
            self.PREFIX + _t(lang, f" Zapisuję budżet tej rozmowy: {budget}.",
                             f" Budget saved for this conversation: {budget}."),
            _t(lang,
               "  Będę liczył cały koszt zmiany platformy, nie tylko cenę jednego podzespołu.",
               "  I will account for the full platform-change cost, not only one component."),
        ]

    def _resp_upgrade_workload(self, r: ParseResult,
                               lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        details = session_memory.conversation_details(r.raw_text)
        workload = details.get("workload")
        if not workload:
            session_memory.ensure_frame("upgrade", "upgrade_workload")
            return [self.PREFIX + " " + _missing_question("workload", lang)]
        session_memory.record_frame_evidence(
            {"workload": workload}, "upgrade", "upgrade_workload")
        return [
            self.PREFIX + _t(lang, f" Priorytet modernizacji: {workload}.",
                             f" Upgrade priority: {workload}."),
            _t(lang,
               "  To zmienia kolejność zakupów. Wniosek oprę jeszcze na obecnym sprzęcie, historii obciążenia i budżecie.",
               "  That changes the purchase order. I will also use the current hardware, workload history, and budget."),
        ]

    def _resp_desktop_recurrence(self, r: ParseResult,
                                 lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        frame = session_memory.record_frame_evidence(
            {"recurrence": "recurring"}, "repair_desktop",
            "desktop_recurrence")
        frame.symptom = "desktop_recurrent"
        return [
            self.PREFIX + _t(
                lang,
                " Skoro problem z pulpitem wraca, nie traktuję go już jako jednorazowego zawieszenia Explorer.exe.",
                " Because the desktop issue returned, I am no longer treating it as a one-off Explorer.exe hang.",
            ),
            _t(
                lang,
                "  Najpierw zbierzemy dowód: Explorer/DWM, moment zaniku ikon lub paska oraz zdarzenia sprzed awarii. Nie restartuję niczego automatycznie.",
                "  First we will gather evidence: Explorer/DWM state, when the icons or taskbar vanished, and events before the failure. Nothing is restarted automatically.",
            ),
            _t(lang, "  Zdarzenia z dziennika są w widoku Stabilność: [-> Monitoring]",
                     "  The events from the log are in the Stability view: [-> Monitoring]"),
            _t(lang,
               "  Co znika jako pierwsze: ikony, pasek zadań czy cały obraz poza kursorem?",
               "  What disappears first: icons, the taskbar, or everything except the cursor?"),
        ]


__all__ = ["ConversationResponses"]
