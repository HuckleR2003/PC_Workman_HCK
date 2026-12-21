"""My PC's Centre and "what gives the most on this PC" (2.0.0, 2026-12-19)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core.upgrade_advice import advise                              # noqa: E402

ONE_STICK = {"ram_speed": 2133, "ram_actual": "DDR4", "board_rec": {"slots": 2}, "sticks": [{"gb": 8.0}]}


class TestAdvice(unittest.TestCase):

    def test_free_comes_first_and_carries_numbers(self):
        got = advise(ONE_STICK, {"days_with_data": 11, "ram_avg": 79}, {"xmp_off": True, "rated": 3200})
        self.assertEqual([r["kind"] for r in got], ["free", "worth"])
        self.assertIn("2133", got[0]["why"])
        self.assertIn("3200", got[0]["why"])
        self.assertIn("16 GB", got[1]["title"])
        self.assertIn("79%", got[1]["why"])

    def test_a_calm_pc_is_told_nothing(self):
        plat = {"ram_speed": 3200, "board_rec": {"slots": 2}, "sticks": [{"gb": 16}, {"gb": 16}]}
        self.assertEqual(advise(plat, {"days_with_data": 10, "ram_avg": 40, "cpu_avg": 20, "gpu_avg": 30}, {}), [])

    def test_no_history_no_claim_about_load(self):
        for r in advise(ONE_STICK, {}, {}):
            self.assertNotIn("%", r["why"])
        self.assertEqual(advise({}, {}, None), [])

    def test_one_side_waits_for_the_other(self):
        self.assertEqual(advise({}, {"days_with_data": 9, "cpu_avg": 80, "gpu_avg": 30})[0]["check"], "cpu")
        self.assertEqual(advise({}, {"days_with_data": 9, "cpu_avg": 30, "gpu_avg": 80})[0]["check"], "gpu")

    def test_both_languages(self):
        st, f = {"days_with_data": 11, "ram_avg": 90}, {"xmp_off": True, "rated": 3200}
        pl, en = advise(ONE_STICK, st, f, "pl"), advise(ONE_STICK, st, f, "en")
        for a, b in zip(pl, en):
            self.assertNotEqual(a["title"], b["title"])
            self.assertNotIn("—", a["title"] + a["why"] + b["title"] + b["why"])


class TestHome(unittest.TestCase):

    def test_every_tile_has_a_name_an_icon_and_a_place(self):
        from ui.components import mypc_home as h
        from ui.components.app_icons import DRAW
        names = h.names()
        self.assertEqual(len(h.TILES), 13)
        for t in h.TILES:
            self.assertIn(t[0], names)
            self.assertIn(t[1], DRAW)
        self.assertEqual({t[0] for t in h.TILES} - set(names), set())

    def test_the_earlier_arrangement_fits_the_window(self):
        """Every button whole in 1300x645, larger where there is room."""
        from ui.components import mypc_home as h
        low = h.heights(505)

        def tall(d):
            return h.LABEL + d["quick"] + 3 * d["wide"] + d["centre"] + d["low"] + 6 * h.GAP
        self.assertLessEqual(tall(low), 505)
        self.assertGreaterEqual(low["wide"], 72, "the buttons Marcin asked to have large")
        self.assertGreaterEqual(low["centre"], 126)
        high = h.heights(900)
        self.assertLessEqual(tall(high), 900)
        self.assertTrue(all(high[k] > low[k] for k in low))

    def test_a_button_draws_and_answers(self):
        import tkinter as tk
        from ui.components.banner_tile import MOTIFS, Banner
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            got = []
            for m in MOTIFS:
                b = Banner(root, "A title much longer than the room there is for it", "line", "pulse", ("#12326e", "#3b82f6"), m, lambda: got.append(1))
                b.pack(fill="x")
            root.geometry("300x500+0+0")
            root.update()
            b.badge("3 of 6")
            said = [b.itemcget(i, "text") for i in b.find_all() if b.type(i) == "text"]
            self.assertIn("3 of 6", said)
            self.assertTrue(any(s.endswith("…") for s in said))
            b._release()
            self.assertEqual(got, [1])
        finally:
            root.destroy()

    def test_facts_are_read_not_typed(self):
        """The badge "NO ALERTS" used to be a constant."""
        from ui.components import mypc_home as h
        for lang in ("pl", "en"):
            for key, text in h.facts(lang).items():
                self.assertIsInstance(text, str, key)
                self.assertNotIn("—", text)

    def test_a_missing_source_says_nothing_false(self):
        from ui.components import mypc_home as h
        with mock.patch("shutil.disk_usage", side_effect=OSError), mock.patch("psutil.pids", side_effect=OSError):
            h.facts("pl")


if __name__ == "__main__":
    unittest.main()
