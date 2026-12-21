"""The line under the dashboard tiles: a verdict against this PC's own norm
(list item 32, 2026-12-13)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests import _isolate  # noqa: F401
from core import tile_verdict as t

QUIET = t.norm_of([5] * 800 + [20] * 100 + [35] * 100)         # usually up to 35%
FULL_RAM = t.norm_of([88] * 900 + [91] * 100)


def kind(key, v, norm, temp=None):
    return t.judge(key, [v] * 30, norm, temp)[0]


class Verdict(unittest.TestCase):
    def test_the_same_load_differs_by_pc(self):
        busy = t.norm_of([60] * 900 + [75] * 100)
        self.assertEqual(kind("cpu", 60, QUIET), "more")
        self.assertEqual(kind("cpu", 60, busy), "ok")

    def test_one_busy_second_does_not_flip_it(self):
        self.assertEqual(t.judge("cpu", [5] * 29 + [100], QUIET)[0], "ok")

    def test_no_norm_is_said(self):
        self.assertEqual(kind("cpu", 99, t.norm_of([5] * 130)), "learn")
        self.assertEqual(kind("cpu", 99, None), "learn")
        self.assertIn("2 z 5 h", t.line("cpu", [9], "pl", None, t.norm_of([5] * 130))[0])

    def test_a_full_load_is_work_not_a_fault(self):
        for key in ("cpu", "gpu"):
            text, colour = t.line(key, [100] * 30, "en", None, QUIET)
            self.assertNotIn("⚠", text)
            self.assertNotEqual(colour, t.AMBER)

    def test_memory_that_never_comes_down_is_not_fine(self):
        self.assertEqual(kind("ram", 88, FULL_RAM), "always")
        self.assertEqual(kind("ram", 95, QUIET), "full")
        self.assertEqual(kind("ram", 70, FULL_RAM), "ok")

    def test_heat_first_and_only_when_measured(self):
        self.assertEqual(kind("cpu", 5, QUIET, 93.0), "hot")
        self.assertEqual(kind("gpu", 5, QUIET, 84.0), "ok")
        from ui.windows.main_window_expanded import ExpandedMainWindow as W
        from unittest import mock
        for src, want in (("est", None), ("sensor", 95.0)):
            with mock.patch("hck_gpt.data.live_sensors.snapshot",
                            return_value={"cpu_temp": 95.0, "cpu_temp_src": src}):
                self.assertEqual(W._card_reading("cpu", 50)["measured"], want)

    def test_every_line_is_short_in_both_languages(self):
        for lang in ("pl", "en"):
            self.assertEqual(set(t.TEXT[lang]), set(t.COLOR))
            for k, s in t.TEXT[lang].items():
                self.assertLessEqual(len(s.format(p50=100, p90=100, v=100, t=100, h=4, need=5)), 34, (lang, k))


if __name__ == "__main__":
    unittest.main()
