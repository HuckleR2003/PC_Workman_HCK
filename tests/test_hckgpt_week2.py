"""tests.test_hckgpt_week2 (2026-12-07): the five week-2 patterns of the
2.0.0 audit (local_notes/AUDYT_2.0.0_2026-12-06.md).

  2  a named program's usage     "ile ramu bierze opera"
  3  a moment in the past        "temperatura wczoraj wieczorem", "at 3 am"
  4  two questions in one        "jaki mam procesor i ile mam wolnego miejsca"
  6  commands                    "włącz turbo", "zamknij chrome", "clear my browser cache"
  7  conversation repair         "nie to, chodziło mi o kartę", "a to drugie?", "nie o to pytałem"

Every phrasing here is our own; none comes from the blind question bank.
Nothing is closed or changed: the chat never kills processes and never
switches TURBO itself."""
import datetime as dt
import unittest
from unittest import mock

from hck_gpt import multi_question, process_usage, time_window
from hck_gpt.intents.parser import IntentParser, ParseResult


def _ts(y, mo, d, h=0, mi=0):
    return dt.datetime(y, mo, d, h, mi).timestamp()


_NOW = _ts(2026, 12, 7, 14, 30)      # a Monday afternoon


class TestTimeWindow(unittest.TestCase):

    def test_yesterday_evening(self):
        w = time_window.parse("jak gorąco było wczoraj wieczorem", now=_NOW)
        self.assertEqual((w["since"], w["until"]), (_ts(2026, 12, 6, 18), _ts(2026, 12, 7, 0)))

    def test_last_n_minutes_and_hours(self):
        w = time_window.parse("what loaded the cpu in the last 20 minutes", now=_NOW)
        self.assertEqual(w["until"] - w["since"], 20 * 60)
        w = time_window.parse("przez ostatnie dwie godziny", now=_NOW)
        self.assertEqual(w["until"] - w["since"], 2 * 3600)

    def test_clock_hour_in_the_past(self):
        w = time_window.parse("did anything run at 3 am", now=_NOW)
        self.assertEqual(w["since"], _ts(2026, 12, 7, 3))
        # 20:00 has not come yet today: it is yesterday's
        w = time_window.parse("co działało o 20:00", now=_NOW)
        self.assertEqual(w["since"], _ts(2026, 12, 6, 20))

    def test_overnight_and_week_compare(self):
        w = time_window.parse("czy coś mieliło w nocy", now=_NOW)
        self.assertEqual(w["since"], _ts(2026, 12, 6, 22))
        w = time_window.parse("compare this week with last week", now=_NOW)
        self.assertEqual(w["kind"], "compare")
        self.assertEqual(w["prev_until"], w["since"])

    def test_plain_today_and_no_time(self):
        self.assertIsNone(time_window.parse("jaka jest dziś temperatura", now=_NOW))
        self.assertIsNone(time_window.parse("ile mam ramu", now=_NOW))

    def test_span_text_only_below_a_day(self):
        w = time_window.parse("the last 3 days", now=_NOW)
        self.assertEqual(time_window.span_text(w, "en"), "")


class TestProcessUsageWords(unittest.TestCase):

    def test_names_with_polish_endings(self):
        self.assertEqual(process_usage.name_in_text("ile pamięci zjada steama"), "steam.exe")
        self.assertEqual(process_usage.name_in_text("how much cpu does discord use"), "discord.exe")
        self.assertEqual(process_usage.name_in_text("zamknij okno"), "")

    def test_plain_words_are_not_programs(self):
        # "services", "photos", "launcher", "system" are words in a question,
        # not services.exe & co.; the explicit file name still counts
        for text in ("which services use the most ram", "photos app using a lot of memory",
                     "is the launcher eating my cpu", "obciążenie całego systemu"):
            self.assertEqual(process_usage.name_in_text(text), "", text)
        self.assertEqual(process_usage.name_in_text("is services.exe using a lot of cpu"), "services.exe")
        self.assertEqual(process_usage.name_in_text("how much ram does davinci use"), "resolve.exe")

    def test_usage_question(self):
        self.assertTrue(process_usage.asks_usage("ile ramu bierze opera"))
        self.assertTrue(process_usage.asks_usage("how much memory is spotify taking"))


class TestTwoQuestions(unittest.TestCase):

    def setUp(self):
        self.p = IntentParser()

    def test_two_subjects_split(self):
        parts = multi_question.split("jaki mam procesor i ile mam wolnego miejsca na dysku", self.p.parse)
        self.assertEqual(len(parts or []), 2)
        parts = multi_question.split("what gpu do i have and how hot is it running", self.p.parse)
        self.assertEqual(len(parts or []), 2)

    def test_one_complaint_stays_whole(self):
        self.assertIsNone(multi_question.split("laguje mi i się zacina w grach", self.p.parse))
        self.assertIsNone(multi_question.split("temperatura wczoraj i dzisiaj", self.p.parse))


class TestParserRoutes(unittest.TestCase):

    def setUp(self):
        self.p = IntentParser()

    def _i(self, text):
        return self.p.parse(text).intent

    def test_usage_history_and_commands(self):
        self.assertEqual(self._i("how much ram is spotify eating"), "process_usage")
        self.assertEqual(self._i("jak gorąca była karta wczoraj wieczorem"), "history_window")
        self.assertEqual(self._i("zamknij steama"), "process_kill")
        self.assertEqual(self._i("please close discord"), "process_kill")
        self.assertEqual(self._i("uruchom tryb turbo"), "turbo_boost")
        self.assertEqual(self._i("turn off turbo"), "turbo_boost")
        self.assertEqual(self._i("wyczyść cache przeglądarki"), "browser_cache")
        self.assertEqual(self._i("delete the chrome cache"), "browser_cache")
        self.assertEqual(self._i("cofnij ostatnią zmianę"), "undo_help")
        self.assertEqual(self._i("revert my last startup change"), "undo_help")

    def test_close_rule_leaves_startup_and_services_alone(self):
        self.assertNotEqual(self._i("wyłącz discorda z autostartu"), "process_kill")
        self.assertNotEqual(self._i("disable the spotify startup entry"), "process_kill")


class TestRepair(unittest.TestCase):
    """resolve_followup on a fresh SessionMemory seeded with one answered turn."""

    def _mem(self, intent, raw):
        from hck_gpt.memory.session_memory import SessionMemory
        m = SessionMemory()
        m.remember_turn(ParseResult(intent=intent, confidence=1.0, entities={}, tokens=[], raw_text=raw), ["x"])
        return m

    def _res(self, m, text, intent="unknown", conf=0.0):
        return m.resolve_followup(text, ParseResult(intent=intent, confidence=conf, entities={},
                                                    tokens=[], raw_text=text))

    def test_ordinal_against_the_last_list(self):
        m = self._mem("top_resource_hog", "co zjada najwięcej ramu")
        m.note_reference("process_list", "game.exe,opera.exe,claude.exe", "top_resource_hog")
        r = self._res(m, "a ten drugi?")
        self.assertEqual((r.intent, r.entities.get("process")), ("process_identity", "opera.exe"))
        r = self._res(m, "is it safe to close the first one")
        self.assertEqual((r.intent, r.entities.get("process")), ("process_kill", "game.exe"))

    def test_same_question_about_another_component(self):
        m = self._mem("gpu_temp_why", "how hot is my graphics card")
        self.assertEqual(self._res(m, "and the processor?", "hw_cpu", 0.33).intent, "temperature")
        m = self._mem("hw_cpu", "jaki mam procesor")
        self.assertEqual(self._res(m, "a karta?").intent, "hw_gpu")
        # a full question of its own is not an ellipsis
        m = self._mem("temperature", "temperatura")
        self.assertEqual(self._res(m, "a jaki mam procesor", "hw_cpu", 1.0).intent, "hw_cpu")

    def test_missed_answer(self):
        for text in ("nie o to mi chodziło", "that's not what i meant", "you misunderstood me"):
            m = self._mem("hw_storage", "jaki mam dysk")
            self.assertEqual(self._res(m, text).intent, "clarify_alternatives", text)

    def test_correction_recognises_cases_and_english(self):
        from hck_gpt.memory.session_memory import SessionMemory
        m = SessionMemory()
        self.assertEqual(m.correct_subject_from_text("nie, chodziło mi o kartę graficzną"), ("component", "gpu"))
        self.assertEqual(m.correct_subject_from_text("no, i meant the processor"), ("component", "cpu"))


class TestAnswers(unittest.TestCase):

    def _b(self):
        from hck_gpt.responses.builder import ResponseBuilder
        return ResponseBuilder()

    def test_turbo_command_points_to_play_and_switches_nothing(self):
        from ui.pages import optimization_services as osv
        with mock.patch.object(osv, "is_turbo_active", lambda: False), \
                mock.patch.object(osv, "set_turbo_active") as flip, \
                mock.patch.object(osv, "launch_turbo", create=True) as launch:
            out = "\n".join(self._b()._resp_turbo_boost(
                ParseResult(intent="turbo_boost", confidence=1, entities={}, tokens=[], raw_text="turn on turbo"), "en"))
        self.assertIn("TURBO is off right now", out)
        self.assertIn("PLAY", out)
        self.assertIn("[-> Turbo Boost]", out)
        flip.assert_not_called()
        launch.assert_not_called()

    def test_clear_browser_cache_points_to_cleanup(self):
        out = "\n".join(self._b()._resp_browser_cache(
            ParseResult(intent="browser_cache", confidence=1, entities={}, tokens=[],
                        raw_text="wyczyść cache przeglądarki"), "pl"))
        self.assertIn("[-> Cleanup]", out)
        self.assertIn("Hasła, historia i ciasteczka zostają", out)

    def test_clarify_names_the_last_question(self):
        from hck_gpt.memory.session_memory import session_memory
        with mock.patch.object(session_memory, "recent_turn_context",
                               lambda n=4: [{"intent": "hw_storage", "raw_text": "jaki mam dysk"}]):
            out = "\n".join(self._b()._resp_clarify_alternatives(
                ParseResult(intent="clarify_alternatives", confidence=1, entities={}, tokens=[],
                            raw_text="nie o to pytałem"), "pl"))
        self.assertIn("„jaki mam dysk”", out)
        self.assertIn("stan zdrowia dysku", out)


if __name__ == "__main__":
    unittest.main()
