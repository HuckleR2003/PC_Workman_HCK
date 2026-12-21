"""Small talk, sums, one-word requests and facts about this PC (2026-12-19).

Routes, the sums, the riddle and its answer, and the cards that name a thing.
Nothing here starts, stops or changes anything.
"""
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hck_gpt import calc, knowledge, talk
from hck_gpt.intents.parser import ParseResult
from hck_gpt.intents.semantic_rules import _fold, route_semantic


def ask(text, intent, lang="pl"):
    from hck_gpt.responses.builder import ResponseBuilder
    r = ParseResult(intent=intent, confidence=0.93, raw_text=text)
    return getattr(ResponseBuilder(), f"_resp_{intent}")(r, lang)


class TestSums(unittest.TestCase):
    def test_sums_and_units(self):
        for q, want in (("ile to 15% z 240", "36"), ("what is 2 to the power of 10", "1 024"), ("ile gb ma terabajt", "1 000 GB"),
                        ("ile to 60 stopni celsjusza w fahrenheitach", "140°F"), ("what is 100 mbps in MB/s", "12.5 MB/s"),
                        ("ile to 17*3+2", "53"), ("ile to jest 12 gb w mb", "12 000 MB"), ("ile to 2 + 3 * 4", "14")):
            self.assertEqual(calc.solve(q)[1], want, q)

    def test_what_is_not_a_sum(self):
        for q in ("ile to 8 gb ramu", "co to 5800x3d", "2026-12-19", "1440p", "ile to 5 / 0", "90", "czy 16 gb wystarczy",
                  "ile to 9 do potęgi 999999", "3070 vs 5060", "0xc0000005", "192.168.1.1"):
            self.assertIsNone(calc.solve(q), q)


class TestRoutes(unittest.TestCase):
    CASES = {
        "pc_name": ("jak się nazywa mój komputer", "how to rename my pc"),
        "my_ip": ("jaki mam adres ip", "what is my ip address"),
        "has_bluetooth": ("czy mój komputer ma bluetooth", "does this pc have bluetooth"),
        "process_count": ("ile procesów działa", "how many processes are running"),
        "gpu_release": ("kiedy wyszła moja karta graficzna", "how old is my gpu"),
        "upgrade_budget": ("co kupić za 500 zł żeby było szybciej", "i have 500 dollars, what should i upgrade",
                           "what would you change in my pc for $500", "co byś zmienił w moim komputerze za 500 zł"),
        "usage_hours": ("when is this pc busiest", "how many hours a day does this pc work", "ile godzin dziennie działa ten komputer"),
        "history_games": ("how many hours a day do i play",),
        "card_resolution": ("jaki monitor do mojej karty", "can my card handle 4k"),
        "one_tip": ("daj mi jedną radę", "give me one tip"),
        "rate_pc": ("oceń mój komputer od 1 do 10", "rate my pc from 1 to 10"),
        "do_it_all": ("napraw", "just do everything for me"),
        "free_space": ("posprzątaj", "i am low on space and do not know what to delete"),
        "quit_app": ("jak cię wyłączyć", "how do i turn you off"),
        "miner_check": ("czy mam koparkę kryptowalut", "is there a crypto miner on my pc"),
        "watch_for_me": ("pilnuj temperatury jak gram", "watch my temps while i play"),
        "talk": ("czy śpisz w nocy", "merry christmas", "mój komputer to ziemniak", "dobranoc", "???"),
        "calc": ("ile to 15% z 240",),
        # words inside other words must not catch: "kawał" is not "kawa"
        "joke": ("opowiedz kawał o komputerach", "tell me a computer joke"),
        "history_window": ("co się dziś działo z komputerem",),
        "knowledge": ("co to jest bios", "what is tdp", "co oznacza k w i7 12700k", "jak zmienić rozdzielczość",
                      "dzwoni do mnie microsoft że mam wirusa", "jak naprawić vcruntime140.dll"),
        # the older answers keep their questions
        "about_assistant": ("jak masz na imię", "jesteś mądrzejszy od chatgpt?"),
        "services_advice": ("zrób porządek z usługami",),
        "connected_devices": ("co mam podłączone do komputera",),
    }

    def test_each_question_finds_its_answer(self):
        for want, questions in self.CASES.items():
            for q in questions:
                self.assertEqual(route_semantic(q), want, q)

    def test_a_card_that_names_a_thing(self):
        for q, cid in (("czym się różni gb od gib", "what_gib"), ("what is smart on a disk", "what_smart"), ("co to 1% low", "what_onelow"),
                       ("pendrive się nie otwiera", "usb_wont_open"), ("mam nowy monitor", "new_monitor")):
            self.assertEqual((knowledge.route_first(_fold(q)) or {}).get("id"), cid, q)
        self.assertIsNone(knowledge.route_first(_fold("czy rtx 4070 ti super jest lepsza od rtx 4080")))

    def test_whole_questions_are_not_old_commands(self):
        from hck_gpt.chat_handler import _asks_plainly
        for q in ("co nowego w tej wersji", "pokaż raport z tego tygodnia", "cześć co potrafisz", "guess what i am playing"):
            self.assertTrue(_asks_plainly(q), q)
        for q in ("raport", "co nowego", "alerts", "hej", "status"):
            self.assertFalse(_asks_plainly(q), q)


class TestTalk(unittest.TestCase):
    def test_every_line_can_be_said_in_both_languages(self):
        known = {"cpu": 6, "threads": 12, "ram": 16, "disk": 500, "gpu": "RTX 3060", "cpu_name": "i5", "hours": 10, "top": "Game"}
        ids = [e[0] for e in talk.TALK]
        self.assertEqual(len(ids), len(set(ids)))
        for pid, _rx, pl, en in talk.TALK:
            self.assertEqual(len(pl), len(en), pid)
            for line in pl + en:
                self.assertTrue(talk.fill(line, known), pid)
                self.assertNotRegex(line, "[—–]", pid)

    def test_unknown_numbers_are_left_out(self):
        self.assertIsNone(talk.fill("{hours} h", {}))
        entry = next(e for e in talk.TALK if e[0] == "age")
        old = talk.facts
        talk.facts = lambda: {}
        try:
            for lang in ("pl", "en"):
                self.assertNotIn("{", " ".join(talk.answer(entry, lang)))
        finally:
            talk.facts = old

    def test_a_riddle_and_its_answer(self):
        old = talk.questions
        talk.questions = lambda: [("Ile wątków?", "How many threads?", [6, 12, 24], 12, "Tyle.", "That many.")]
        try:
            lines = talk.quiz_start("pl")
            self.assertIn("B) 12", lines[1])
            self.assertTrue(talk.quiz_open())
            self.assertEqual(route_semantic("b"), "quiz_answer")
            from hck_gpt.thread import Thread
            self.assertIsNone(Thread().before("b", "pl"))            # an answer, not half a sentence
            self.assertTrue(talk.quiz_check("b", "pl")[0].startswith("Tak!"))
            self.assertFalse(talk.quiz_open())
            self.assertNotEqual(route_semantic("b"), "quiz_answer")
            talk.quiz_start("en")
            self.assertIn("12", talk.quiz_check("1", "en")[0])
        finally:
            talk.questions = old
            talk._quiz.clear()

    def test_the_options_differ_and_hold_the_truth(self):
        for n in (1, 2, 3, 12, 250):
            got = talk._number(n, (0.5, 2))
            self.assertEqual(len(set(got)), 3)
            self.assertIn(n, got)


class TestAnswers(unittest.TestCase):
    def test_no_answer_is_empty_or_unfinished(self):
        for intent, q in (("pc_name", "jak się nazywa mój komputer"), ("my_ip", "jaki mam ip"), ("wifi_or_cable", "wifi czy kabel"),
                          ("process_count", "ile procesów"), ("self_usage", "ile ramu bierzesz"), ("where_charts", "gdzie wykresy"),
                          ("version_news", "co nowego"), ("vs_others", "porównaj z innymi"), ("card_resolution", "jaki monitor"),
                          ("cooler_pick", "jakie chłodzenie"), ("miner_check", "koparka"), ("watch_for_me", "daj znać gdy 80 stopni"),
                          ("gpu_busy", "czy karta się nudzi"), ("drive_unseen", "nie widzi dysku"), ("hottest_day", "najgorętszy dzień")):
            for lang in ("pl", "en"):
                lines = ask(q, intent, lang)
                text = "\n".join(lines)
                self.assertTrue(lines and len(lines[0]) > 15, intent)
                self.assertNotRegex(text, r"None|\{|—|–", intent)

    def test_the_public_address_is_never_asked_for(self):
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "hck_gpt", "responses", "r_everyday7.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIsNone(re.search(r"import (urllib|requests|socket)|https?://", src))

    def test_a_limit_of_his_own_is_not_promised(self):
        self.assertIn("80", ask("ustaw alarm gdy procesor przekroczy 80 stopni", "watch_for_me")[0])
        self.assertIn("jeszcze nie ustawię", ask("ustaw alarm gdy procesor przekroczy 80 stopni", "watch_for_me")[0])


if __name__ == "__main__":
    unittest.main()
