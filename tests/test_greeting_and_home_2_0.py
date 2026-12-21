"""The first message of the chat with its chart, the higher chat, the figure of
My PC that fills up, and a sidebar that answers at once (2026-12-19)."""
import os
import sys
import time
import tkinter as tk
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from hck_gpt import greeting as g

NOW = datetime(2026, 12, 19, 22, 30).timestamp()


def _rows(hours, cpu=30.0, ram=80.0, gpu=40.0, end=NOW):
    return [{"timestamp": end - m * 60, "cpu_avg": cpu, "ram_avg": ram, "gpu_avg": gpu} for m in range(int(hours * 60), 0, -1)]


class TestGreeting(unittest.TestCase):

    def test_the_hour_and_the_language(self):
        for hour in range(24):
            self.assertTrue(g.hello("pl", hour))
            self.assertNotEqual(g.hello("pl", hour), g.hello("en", hour))
        self.assertEqual(g.hello("pl", 19), "Dobry wieczór!")

    def test_little_history_says_so_and_draws_nothing(self):
        for lang, word in (("pl", "Dopiero"), ("en", "getting to know")):
            d = g.compose(lang, NOW, _rows(0.5))
            self.assertEqual(d["points"], [])
            self.assertIn(word, d["hello"])

    def test_slices_are_averages_and_a_pause_is_a_hole(self):
        rows = _rows(5, end=NOW - 10 * 3600) + _rows(2, cpu=90.0)
        pts = g.slices(rows, NOW)
        self.assertEqual([p[0] for p in pts], sorted(p[0] for p in pts))
        self.assertAlmostEqual(pts[0][1], 30.0)
        self.assertAlmostEqual(pts[-1][1], 90.0)
        self.assertGreater(max(b[0] - a[0] for a, b in zip(pts, pts[1:])), 7 * 3600)

    def test_the_line_tells_what_was_measured(self):
        rows = _rows(20)
        for r in rows[-75:-60]:
            r["cpu_avg"] = 97.0
        with mock.patch.object(g, "_app_name", return_value="Blender"):
            pl, en = g.compose("pl", NOW, rows)["about"], g.compose("en", NOW, rows)["about"]
        self.assertIn("20 z 48", pl)
        self.assertIn("dziś", pl)
        self.assertIn("97%", pl)
        self.assertIn("Blender", pl)
        self.assertIn("20 of the 48", en)
        for s in (pl, en):
            self.assertNotIn("—", s)

    def test_days_have_words(self):
        self.assertEqual([g.day_word(NOW - d * 86400, NOW, "pl") for d in (0, 1, 2)], ["dziś", "wczoraj", "czw. 17.12"])


class TestWidgets(unittest.TestCase):

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.geometry("900x600+0+0")
        self.root.configure(bg="#0f1114")

    def tearDown(self):
        self.root.destroy()

    def _pump(self, s):
        end = time.time() + s
        while time.time() < end:
            self.root.update()
            time.sleep(0.01)

    def test_the_chart_breaks_hovers_and_fits(self):
        from ui.components.two_days import TwoDays
        rows = _rows(5, end=NOW - 10 * 3600) + _rows(2)
        c = TwoDays(self.root, {"points": g.slices(rows, NOW), "now": NOW}, "pl", g.SPAN, g.SLICE)
        c.pack()
        for w in (1000, 330):
            c.lay(w)
            self.root.update()
            self.assertEqual(len(c.runs(1)), 2, "two pieces: the PC was off between them")
            said = [c.itemcget(i, "text") for i in c.find_withtag("leg") if c.type(i) == "text"]
            self.assertTrue(any("RAM" in s and "80%" in s for s in said))
            c._over(mock.Mock(x=int(c.x(c.points[-1][0]))))
            self.assertTrue([i for i in c.find_withtag("leg") if c.type(i) == "oval"])
            for i in c.find_all():
                if c.type(i) == "text":
                    x0, _y0, x1, _y1 = c.bbox(i)
                    self.assertTrue(0 <= x0 and x1 <= w, c.itemcget(i, "text"))

    def test_no_graphics_reading_no_green_line(self):
        from ui.components.two_days import TwoDays
        c = TwoDays(self.root, {"points": g.slices(_rows(3, gpu=0.0), NOW), "now": NOW}, "en", g.SPAN, g.SLICE)
        c.lay(600)
        self.assertFalse(any("GPU" in c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"))

    def test_the_chat_grows_and_comes_back(self):
        from hck_gpt import panel as p
        box = tk.Frame(self.root)
        box.pack(fill="both", expand=True)
        self.root.update()
        with mock.patch.object(p.HCKGPTPanel, "_save_place") as saved:
            chat = p.HCKGPTPanel(box, 900, collapsed_h=34, expanded_h=322, max_h=438, host=self.root, on_dock=lambda on: None)
            self._pump(0.6)                     # it slides in first
            chat.open()
            self._pump(0.5)
            low = chat.frame.winfo_height()
            self.assertTrue(chat.tall_btn.winfo_ismapped())
            self.assertGreater(chat.tall_btn.winfo_x() + chat.tall_btn.winfo_width(), chat._clear_btn.winfo_x())
            self.assertLess(chat.tall_btn.winfo_x(), chat.expand_btn.winfo_x(), "beside On the side")
            chat._toggle_tall()
            self._pump(0.5)
            high = chat.frame.winfo_height()
            self.assertGreater(high, 34 + 438, "a little more than the old Maximize")
            self.assertLessEqual(high, box.winfo_height())
            self.assertEqual(saved.call_args.kwargs, {"tall": True})
            chat._toggle_tall()
            self._pump(0.5)
            self.assertEqual(chat.frame.winfo_height(), low)

    def test_the_first_screen_has_no_hint_and_no_tiles(self):
        with open(os.path.join(os.path.dirname(__file__), "..", "hck_gpt", "panel_view.py"), encoding="utf-8") as f:
            src = f.read()
        for gone in ("Wybierz temat", "Napisz własnymi słowami", "def _hello"):
            self.assertNotIn(gone, src)

    def test_the_header_gradient_is_one_picture(self):
        from ui.components.hero_banner import STOPS_GAMING, paint_gradient
        c = tk.Canvas(self.root)
        paint_gradient(c, 900, 150, STOPS_GAMING)
        self.assertLessEqual(len(c.find_all()), 2)


class TestFigure(unittest.TestCase):

    def test_it_fills_from_the_bottom(self):
        from ui.components.pc_figure import picture

        def light(im, part):
            w, h = im.size
            box = im.convert("L").crop((0, 0, w, h // 2) if part == "top" else (0, h // 2, w, h))
            return sum(i * n for i, n in enumerate(box.histogram()))
        shots = [picture(s, "92", "h pracy", 150) for s in (0, 0.4, 1)]
        self.assertEqual(shots[0].size[0], 150)
        self.assertLess(light(shots[0], "low"), light(shots[1], "low"))
        self.assertLess(light(shots[1], "top") * 1.3, light(shots[2], "top"))
        self.assertLess(light(shots[1], "top"), light(shots[0], "top") * 1.15, "40 % does not reach the upper half")

    def test_the_long_learning_goes_to_180_hours(self):
        from core.thermal_baseline import DEEP_HOURS, thermal_baseline as tb
        self.assertEqual(DEEP_HOURS, 180)
        want = {0: (0, 0), 20: (0.11, 1), 92: (0.51, 2), 130: (0.72, 3), 180: (1.0, 4), 500: (1.0, 4)}
        for hours, (share, stage) in want.items():
            with mock.patch.object(type(tb), "total_observed_hours", return_value=float(hours)):
                d = tb.deep_learning()
            self.assertAlmostEqual(d["share"], share, places=2)
            self.assertEqual(d["stage"], stage)

    def test_every_stage_has_words(self):
        from ui.components.pc_summary import _TX
        for lang in ("pl", "en"):
            self.assertEqual(len(_TX["stages"][lang]), 5)


class TestSidebarAnswersFirst(unittest.TestCase):

    def test_the_click_is_painted_before_the_page_is_built(self):
        from ui.components.sidebar_nav import SidebarNav
        seen = []
        me = mock.Mock(spec=SidebarNav)
        me.frame = mock.Mock()
        me.frame.update_idletasks.side_effect = lambda: seen.append("painted")
        me._set_active.side_effect = lambda _id: seen.append("marked")
        me.on_navigate = lambda *a: seen.append("built")
        SidebarNav._open(me, "my_pc")
        self.assertEqual([s for s in seen], ["marked", "painted", "built"])


if __name__ == "__main__":
    unittest.main()
