"""tests.test_everyday_sweep_2026_11_28 - 542 everyday questions reach an answer.

Before this work: 198 of 320, 65 of 138 and 27 of 84 (the third set was
written after the rules and measured once). 22 subjects had no answer at
all (hck_gpt/responses/r_everyday4.py). The parser only here, plus every
new answer built once in both languages on this machine (read only:
registry values, the hardware scan, psutil).
"""
import unittest

from hck_gpt_everyday_sweep_bank import FIRST, SECOND, THIRD

NEW_ANSWERS = ("power_cost", "psu_size", "sleep_vs_shutdown", "fast_startup", "game_mode", "hags",
               "cpu_cores", "ssd_vs_hdd", "defrag", "monitor_no_signal", "mouse_lag", "laptop_charging",
               "bios_update", "resizable_bar", "dpc_latency", "wifi_vs_cable", "screen_tearing",
               "shader_stutter", "browser_heavy", "cpu_100_idle", "disk_100", "gpu_not_used")


class TestSweep(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from hck_gpt.intents.parser import IntentParser
        cls.p = IntentParser()

    def _check(self, bank):
        wrong = []
        for q, ok in bank:
            got = self.p.parse(q).intent
            if got not in ok:
                wrong.append((q, got, ok))
        self.assertEqual(wrong, [])

    def test_first_set(self):
        self._check(FIRST)

    def test_second_set(self):
        self._check(SECOND)

    def test_third_set(self):
        self._check(THIRD)

    def test_game_question_with_a_card_is_still_a_game(self):
        """"pojdzie na moj" made fit questions; a game on a card stays a game."""
        self.assertEqual(self.p.parse("czy pójdzie mi cyberpunk na rtx 3060").intent, "game_can_run")
        self.assertEqual(self.p.parse("czy ryzen 7 5800x3d pójdzie na mojej płycie").intent, "upgrade_compat")

    def test_found_in_the_real_chat_panel(self):
        """The walk-through in the real window (2026-11-28): watts without the word "zasilacz"."""
        for q, want in (("ile watów do rtx 4070", "psu_size"), ("how many watts for rtx 4090", "psu_size"),
                        ("ile watów bierze mój pc", "power_cost")):
            with self.subTest(q=q):
                self.assertEqual(self.p.parse(q).intent, want)

    def test_last_topic_is_readable(self):
        from hck_gpt.responses.r_everyday4 import topic_label
        self.assertEqual(topic_label("psu_size", "pl"), "zasilacz")
        self.assertEqual(topic_label("psu_size", "en"), "power supply")
        self.assertIsNone(topic_label("hw_cpu"))

    def test_stock_question_is_still_not_a_pc_question(self):
        self.assertEqual(self.p.parse("ile kosztują akcje nvidii").intent, "unknown")


class TestNewAnswersBuild(unittest.TestCase):

    def test_each_answers_in_both_languages(self):
        from hck_gpt.responses.builder import ResponseBuilder
        from hck_gpt.intents.parser import ParseResult
        b = ResponseBuilder()
        for intent in NEW_ANSWERS:
            for lang in ("pl", "en"):
                with self.subTest(intent=intent, lang=lang):
                    out = getattr(b, f"_resp_{intent}")(ParseResult(intent, 1.0, raw_text="rtx 4070"), lang)
                    self.assertTrue(out and all(isinstance(x, str) and x for x in out))
                    self.assertTrue(out[0].startswith(b.PREFIX))
                    self.assertNotIn("—", "\n".join(out))


class TestEstimates(unittest.TestCase):

    def test_power_model(self):
        from hck_gpt.responses.r_everyday4 import estimate_watts
        idle = estimate_watts(65, 130, 0, 0)
        full = estimate_watts(65, 130, 100, 100)
        self.assertAlmostEqual(full, 45 + 65 + 130)
        self.assertLess(idle, 70)
        self.assertLess(estimate_watts(28, 0, 10, 0, laptop=True), 20)

    def test_psu(self):
        from hck_gpt.responses.r_everyday4 import recommended_psu
        self.assertEqual(recommended_psu(650, 65), 650)
        self.assertEqual(recommended_psu(750, 170), 850)
        self.assertEqual(recommended_psu(0, 65), 450)


if __name__ == "__main__":
    unittest.main()
