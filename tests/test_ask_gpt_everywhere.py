"""tests.test_ask_gpt_everywhere - Phase 2 of the next version (2026-11-28).

"Ask hck_GPT" next to each item of the Health report's "What to do first"
and in the Startup Manager's click menu: the question reaches the right
answer, the answer uses this PC's numbers, and nothing runs by itself.
"""
import unittest
from unittest import mock


class _R:
    def __init__(self, text):
        self.raw_text = text
        self.intent = ""
        self.entities = {}
        self.confidence = 1.0


class TestRouting(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from hck_gpt.intents.parser import IntentParser
        cls.p = IntentParser()

    def test_report_questions_reach_health_fix_and_the_right_part(self):
        from hck_gpt.intents.insight_rules import fold
        from hck_gpt.responses.r_health_fix import part_from_text
        from ui.pages.health_report import fix_question
        names = [("Pamięć", "memory"), ("Autostart", "startup"), ("Oprogramowanie", "software"),
                 ("Stabilność", "stability"), ("Dyski", "drives"), ("Temperatury w grach", "temps"),
                 ("Sterownik grafiki", "drivers"), ("Memory", "memory"), ("Graphics driver", "drivers"),
                 ("Software", "software"), ("Drives", "drives")]
        for name, key in names:
            for q in fix_question(name):
                with self.subTest(q=q):
                    self.assertEqual(self.p.parse(q).intent, "health_fix")
                    self.assertEqual(part_from_text(fold(q)), key)

    def test_startup_questions(self):
        from ui.pages.startup_manager import ask_question
        for q in ask_question({"name": "Discord"}) + ("czy mogę wyłączyć discord ze startu",):
            with self.subTest(q=q):
                self.assertEqual(self.p.parse(q).intent, "startup_entry_ask")

    def test_old_misroutes(self):
        self.assertEqual(self.p.parse("co wyłączyć żeby gry chodziły lepiej").intent, "closable_apps")
        self.assertEqual(self.p.parse("wyłącz opera").intent, "startup_disable_ask")


class TestAnswers(unittest.TestCase):

    def setUp(self):
        from hck_gpt.responses.builder import ResponseBuilder
        self.rb = ResponseBuilder()

    def test_memory_steps_use_this_pcs_numbers(self):
        from core.health_score import score
        scored = score({"findings": [{"sev": 1, "code": "ram_small", "data": {"gb": 8, "avg": 75}},
                                     {"sev": 1, "code": "xmp_off", "data": {"mhz": 2133}}],
                        "ram_pressure": {"minutes": 3285, "share": {75.0: 0.433, 90.0: 0.023}}})
        with mock.patch("core.health_score.cached_score", return_value=scored):
            out = "\n".join(self.rb._resp_health_fix(_R("Jak poprawić: pamięć? Prowadź mnie krok po kroku."), "pl"))
        self.assertIn("43% czasu", out)
        self.assertIn("8 GB", out)
        self.assertIn("XMP", out)
        self.assertIn("[-> Upgrade Readiness]", out)
        self.assertIn("[-> Health Report]", out)

    def test_never_suggests_closing_protected_processes(self):
        """The first real sample listed MsMpEng.exe (the Windows antivirus)
        under "close what you are not using"."""
        from collections import namedtuple
        Mem = namedtuple("Mem", "rss")

        class P:
            def __init__(self, name, mb):
                self.info = {"name": name, "memory_info": Mem(mb * 1024 ** 2)}
        fake = [P("MsMpEng.exe", 900), P("dwm.exe", 800), P("chrome.exe", 700),
                P("PC Workman HCK.exe", 650), P("Discord.exe", 300), P("Spotify.exe", 200)]
        with mock.patch("psutil.process_iter", return_value=fake):
            steps = "\n".join(self.rb._fix_memory({}, "en"))
        self.assertIn("chrome.exe", steps)
        self.assertIn("Discord.exe", steps)
        for bad in ("MsMpEng", "dwm.exe", "PC Workman HCK"):
            self.assertNotIn(bad, steps)

    def test_no_part_named_takes_the_weakest(self):
        scored = {"total": 70, "parts": [{"key": "drivers", "score": 40, "factors": []},
                                         {"key": "memory", "score": 90, "factors": []}]}
        with mock.patch("core.health_score.cached_score", return_value=scored):
            out = "\n".join(self.rb._resp_health_fix(_R("how do i fix it step by step"), "en"))
        self.assertIn("Graphics driver", out)

    def test_startup_entry_answer(self):
        e = {"id": "HKCU:discord", "name": "Discord", "exe": "Discord.exe", "impact": "high",
             "rec": "disable", "desc": "", "_enabled": True}
        with mock.patch("ui.pages.startup_manager._read_startup_entries", return_value=[e]), \
                mock.patch("core.boot_cost.entry_cost",
                           return_value={"cpu_s": 2.5, "after_s": 14, "boots": 6}), \
                mock.patch("core.gpt_actions.program_info",
                           return_value={"known": True, "name": "Discord", "vendor": "Discord Inc.",
                                         "description": "Voice and text chat."}):
            out = "\n".join(self.rb._resp_startup_entry_ask(
                _R("Co to jest Discord w autostarcie i czy mogę to wyłączyć?"), "pl"))
        self.assertIn("Voice and text chat. (Discord Inc.)", out)
        self.assertIn("2.5 s procesora", out)
        self.assertIn("Można wyłączyć", out)
        self.assertIn("{{act:startup|HKCU:discord|", out)     # the card, one click away
        self.assertNotIn("§CARD", out)                        # never opened by itself

    def test_longest_name_wins(self):
        from hck_gpt.responses.r_health_fix import HealthFixResponses
        ents = [{"name": "Steam", "exe": "steam.exe"},
                {"name": "Steam Client WebHelper", "exe": "steamwebhelper.exe"}]
        hit = HealthFixResponses.find_startup_entry("co to jest steam client webhelper w autostarcie", ents)
        self.assertEqual(hit["name"], "Steam Client WebHelper")


class TestUiHelpers(unittest.TestCase):

    def test_ask_sends_in_the_interface_language(self):
        from ui.components import ask_gpt
        sent = []
        app = type("A", (), {"gpt_panel": type("P", (), {"ask": lambda self, t: sent.append(t)})()})()
        with mock.patch.object(ask_gpt, "lang", return_value="en"):
            self.assertTrue(ask_gpt.ask(app, "pytanie", "question"))
        with mock.patch.object(ask_gpt, "lang", return_value="pl"):
            ask_gpt.ask(app, "pytanie", "question")
        self.assertEqual(sent, ["question", "pytanie"])
        self.assertFalse(ask_gpt.ask(object(), "x", "y"))

    def test_click_on_a_queued_entry_unqueues_without_a_menu(self):
        from ui.pages import startup_manager as sm
        got = []
        sm._click_menu(None, {"id": "a"}, got.append, {"a"})
        self.assertEqual(got, [{"id": "a"}])

    def test_click_without_the_chat_queues_as_before(self):
        from ui.pages import startup_manager as sm
        got = []
        old = sm._HOST["app"]
        sm._HOST["app"] = None
        try:
            sm._click_menu(None, {"id": "b"}, got.append, set())
        finally:
            sm._HOST["app"] = old
        self.assertEqual(got, [{"id": "b"}])


if __name__ == "__main__":
    unittest.main()
