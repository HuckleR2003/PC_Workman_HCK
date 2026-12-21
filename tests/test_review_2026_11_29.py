"""tests.test_review_2026_11_29 - found asking the real chat before the 1.9.8 release.

1. "jaka temperatura gpu jest u mnie normalna" answered "no temperature data"
   while the ranges were learned (no CPU sensor skipped the learned block).
2. "w co gram najwiecej" named an installer (dotnetfx40_full_x86) as a game.
3. "czy moj komputer sie wylaczal" got a greeting, and the greeting bet on an
   updater ("opera_gx_..._patch_x64.exe") as the favourite app.
"""
import unittest
from unittest import mock

from hck_gpt.intents.parser import intent_parser


class TestShutdownQuestions(unittest.TestCase):

    def test_reach_the_windows_log_answer(self):
        for q in ("czy moj komputer sie wylaczal", "czy mój komputer się wyłączał",
                  "czy komputer sie nagle wylaczyl", "ile razy sie wylaczyl w tym tygodniu",
                  "did my pc crash", "nagle wylaczenia"):
            self.assertEqual(intent_parser.parse(q).intent, "restart_check", q)

    def test_neighbours_keep_their_answers(self):
        self.assertEqual(intent_parser.parse("czy wylaczac czy usypiac komputer").intent, "sleep_vs_shutdown")
        self.assertEqual(intent_parser.parse("w co gram najwiecej").intent, "game_suggest")


class TestGamesAreGames(unittest.TestCase):

    def test_installer_left_out(self):
        from core.learned_profile import real_games
        self.assertEqual(real_games(["7DaysToDie.exe", "dotnetfx40_full_x86"], known={"7daystodie.exe"}),
                         ["7DaysToDie.exe"])

    def test_kept_when_library_unreadable(self):
        from core.learned_profile import real_games
        self.assertEqual(real_games(["a.exe"], known=set()), ["a.exe"])


class TestLearnedRanges(unittest.TestCase):

    def test_ranges_in_the_answer(self):
        from hck_gpt.responses import r_thermal

        class TB:
            def primary_metric(self):
                return "gpu_temp"

            def training_status(self, m):
                return {"idle": {"n": 900, "p5": 36, "p95": 50}, "gaming": {"n": 900, "p5": 57, "p95": 65}}

            def metric_unit(self, m):
                return "°C"

            def metric_label(self, m, lang):
                return "temp. GPU"
        with mock.patch("core.thermal_baseline.thermal_baseline", TB()):
            text = "\n".join(r_thermal._learned_ranges("pl"))
        self.assertIn("36–50°C", text)
        self.assertIn("57–65°C", text)


class TestEventTimes(unittest.TestCase):
    """4. The chat put every restart an hour late: wevtutil's text format prints
    local time with a "Z", read as UTC. The XML's SystemTime is real UTC."""

    def test_xml_time_is_utc_turned_local(self):
        import datetime as dt
        from core.pc_insight import parse_event_xml
        xml = ("<Event xmlns='x'><System><Provider Name='Microsoft-Windows-Kernel-Power' Guid='{1}'/>"
               "<EventID>41</EventID><TimeCreated SystemTime='2026-11-26T12:31:15.4151217Z'/></System></Event>")
        (when, eid, prov), = parse_event_xml(xml)
        want = dt.datetime(2026, 11, 26, 12, 31, 15, tzinfo=dt.timezone.utc).astimezone().replace(tzinfo=None)
        self.assertEqual((when, eid, prov), (want, 41, "microsoft-windows-kernel-power"))

    def test_no_text_format_left(self):
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel in ("core/pc_insight.py", "hck_gpt/responses/r_everyday2.py"):
            src = open(os.path.join(root, rel), encoding="utf-8").read()
            self.assertNotIn('"/f:text"', src, rel)


class TestEnglishStartupAndPrograms(unittest.TestCase):
    """5. English lagged behind Polish: "turn off teams in startup" got the general
    list (Polish got the decision card), "what is teams" was not understood."""

    def test_startup_decisions_in_english(self):
        for q in ("turn off teams in startup", "turn off opera gx in startup", "disable discord at startup",
                  "stop spotify from starting with windows", "wyłącz teams z autostartu"):
            self.assertEqual(intent_parser.parse(q).intent, "startup_disable_ask", q)
        for q in ("what is teams in my startup", "can i disable steam at startup", "co to jest teams w autostarcie"):
            self.assertEqual(intent_parser.parse(q).intent, "startup_entry_ask", q)

    def test_known_program_names(self):
        for q in ("what is teams", "what is microsoft teams", "whats discord", "co to jest teams"):
            self.assertEqual(intent_parser.parse(q).intent, "process_identity", q)
        # not programs: their own answers stay
        self.assertEqual(intent_parser.parse("what is xmp").intent, "xmp_check")
        self.assertEqual(intent_parser.parse("what is ram").intent, "what_is_part")
        self.assertEqual(intent_parser.parse("what is a bottleneck").intent, "bottleneck")


class TestGamesHeldBack(unittest.TestCase):
    """6. "what holds back my games" got "I am adding that detail to the same
    diagnosis" while the Games view knew the answer."""

    def test_routes(self):
        for q in ("what holds back my games", "what limits my games", "co ogranicza moje gry", "co spowalnia mi w grach"):
            self.assertEqual(intent_parser.parse(q).intent, "games_held_back", q)
        self.assertEqual(intent_parser.parse("czy mam bottleneck").intent, "bottleneck")

    def test_answer_from_learned_games(self):
        from hck_gpt.responses.builder import ResponseBuilder
        games = [{"name": "7DaysToDie.exe", "minutes": 445, "ram": 88.0, "ram_peak": 100.0, "gpu": 56.0, "cpu": 41.0,
                  "held_back": "ram"},
                 {"name": "Stardew Valley.exe", "minutes": 117, "ram": 76.0, "ram_peak": 93.0, "gpu": 31.0, "cpu": 11.0,
                  "held_back": "none"}]
        from hck_stats_engine.db_manager import db_manager
        with mock.patch("core.learned_profile.games", lambda con, days=30: games), \
                mock.patch.object(db_manager, "get_connection", lambda: object()), \
                mock.patch.object(type(db_manager), "is_ready", new_callable=mock.PropertyMock, return_value=True):
            text = "\n".join(ResponseBuilder()._resp_games_held_back(None, "en"))
        self.assertIn("memory (RAM)", text)
        self.assertIn("RAM 88% (peak 100%)", text)
        self.assertIn("more RAM", text)


class TestScreenshotRound(unittest.TestCase):
    """7. Found while taking the site's screenshots: the startup answer named the
    first entry with any word of the question ("opera gx browser assistant" took
    Opera GX Stable), a bare "why" was not understood, and "more RAM or a new
    graphics card" showed the card's specs."""

    E = [{"name": "Opera GX Stable", "exe": "launcher.exe"},
         {"name": "Opera GX Browser Assistant", "exe": "browser_assistant.exe"},
         {"name": "Riot Vanguard", "exe": "vgtray.exe"},
         {"name": "MicrosoftEdgeAutoLaunch", "exe": "msedge.exe"}]

    def test_startup_entry_is_the_closest_name(self):
        from hck_gpt.responses.r_everyday3 import best_startup_entry as b
        self.assertEqual(b("turn off opera gx browser assistant in startup", self.E)["name"],
                         "Opera GX Browser Assistant")
        self.assertEqual(b("turn off opera gx in startup", self.E)["name"], "Opera GX Stable")
        self.assertEqual(b("wyłącz operę z autostartu", self.E)["name"], "Opera GX Stable")
        self.assertEqual(b("wylacz edge z autostartu", self.E)["name"], "MicrosoftEdgeAutoLaunch")
        self.assertIsNone(b("turn off teams in startup", self.E))

    def test_bare_why_asks_about_the_last_answer(self):
        for q in ("why", "dlaczego", "czemu", "why did you recommend that", "how do you know"):
            self.assertEqual(intent_parser.parse(q).intent, "explain_previous_advice", q)
        self.assertEqual(intent_parser.parse("why is my pc slow").intent, "why_slow")

    def test_ram_or_graphics_card(self):
        for q in ("should i buy more ram or a new graphics card", "ram czy karta graficzna", "gpu or ram first"):
            self.assertEqual(intent_parser.parse(q).intent, "upgrade_advice", q)
        self.assertEqual(intent_parser.parse("how much ram do i have").intent, "hw_ram")


class TestConversationThread(unittest.TestCase):
    """8. "my pc lags when i play" after a temperature question joined "the same
    diagnosis"; alone it was not understood. A bare "why" now says where the last
    answer's facts came from, and the upgrade advice reads the games first."""

    def test_polish_is_my_pc_ok(self):
        for q in ("czy moj komputer jest sprawny", "czy mój komputer jest sprawny", "czy moj komputer jest w dobrym stanie"):
            self.assertEqual(intent_parser.parse(q).intent, "health_check", q)

    def test_a_full_question_is_not_a_detail(self):
        import importlib
        import inspect
        sm = importlib.import_module("hck_gpt.memory.session_memory")
        self.assertIn('current_intent in ("unknown", "small_talk", "continue_diagnosis")', inspect.getsource(sm))

    def test_lag_in_games_in_english(self):
        for q in ("my pc lags when i play", "pc stutters in games", "my laptop is slow when gaming"):
            self.assertEqual(intent_parser.parse(q).intent, "why_slow", q)

    def test_why_names_the_sources_of_the_last_answer(self):
        from hck_gpt.responses.builder import ResponseBuilder
        from hck_gpt.memory.session_memory import session_memory
        with mock.patch.object(session_memory, "topic_history", lambda: ["temperature"]), \
                mock.patch.object(session_memory, "frame_snapshot", lambda: {}):
            text = "\n".join(ResponseBuilder()._resp_explain_previous_advice(None, "en"))
        self.assertIn("learned on this PC", text)

    def test_one_peak_is_not_a_bottleneck(self):
        import inspect
        from hck_gpt.responses import r_hardware
        src = inspect.getsource(r_hardware)
        self.assertNotIn("cpu_avg >= 70 or cpu_max >= 99", src)
        self.assertIn("_game_limit_lines", src)

    def test_part_that_holds_back_most_game_time(self):
        from core.learned_profile import top_game_limit
        games = [{"name": "7DaysToDie.exe", "minutes": 445, "held_back": "ram", "ram": 88},
                 {"name": "Stardew.exe", "minutes": 117, "held_back": "none"},
                 {"name": "Super.exe", "minutes": 67, "held_back": "ram"}]
        part, g = top_game_limit(games)
        self.assertEqual((part, g["name"]), ("ram", "7DaysToDie.exe"))
        self.assertEqual(top_game_limit([{"name": "a", "minutes": 100, "held_back": "none"},
                                         {"name": "b", "minutes": 10, "held_back": "gpu"}]), (None, None))


class TestQuestionCatalogue(unittest.TestCase):
    """9. The question catalogue for pcworkman.dev, asked in the real window:
    the other language or a common wording was not understood, the weather got
    the Today report, "can i close opera" with Opera closed asked for ".exe",
    and the GPU reading was not judged against the learned normal."""

    def test_routes(self):
        from hck_gpt.responses.builder import ResponseBuilder as B
        want = {
            "what did you learn about my computer": "ai_context",
            "what do i play most": "game_suggest",
            "is my game running on integrated graphics": "gpu_not_used",
            "czemu komputer restartuje się w grach": "restart_check",
            "why does my pc restart while gaming": "restart_check",
            "z czego korzystam najwięcej": "usage_top",
            "does hck_gpt need the internet": "privacy_data",
            "czy hck_gpt potrzebuje internetu": "privacy_data",
            "is svchost a virus": "svchost_safety",
        }
        for q, intent in want.items():
            self.assertEqual(B._redirect(intent_parser.parse(q).intent, q), intent, q)
        self.assertEqual(intent_parser.parse("restart turbo").intent, "turbo_boost")

    def test_weather_is_out_of_scope(self):
        from hck_gpt.intents.semantic_rules import is_explicit_out_of_domain
        self.assertTrue(is_explicit_out_of_domain("what is the weather today"))
        self.assertTrue(is_explicit_out_of_domain("jaka będzie jutro pogoda"))
        self.assertFalse(is_explicit_out_of_domain("is my pc ok"))

    def test_known_program_not_running(self):
        from hck_gpt.responses.r_system import SystemResponses as S
        self.assertEqual(S._known_not_running("can i close opera")[0], "opera.exe")
        self.assertEqual(S._known_not_running("czy moge zamknac discorda")[0], "discord.exe")
        self.assertIsNone(S._known_not_running("can i close foobarxyz"))

    def test_gpu_reading_judged_against_its_normal(self):
        from hck_gpt.responses import r_thermal

        class TB:
            def classify(self, c, g):
                return "idle"

            def training_status(self, m):
                return {"idle": {"n": 900, "p5": 36, "p95": 50}}
        with mock.patch("core.thermal_baseline.thermal_baseline", TB()):
            self.assertIn("inside your normal for idle (36–50°C)", r_thermal._gpu_verdict(48, 5, 2, "en"))
            self.assertIn("12°C above", r_thermal._gpu_verdict(62, 5, 2, "en"))


if __name__ == "__main__":
    unittest.main()
