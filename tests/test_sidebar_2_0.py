"""tests.test_sidebar_2_0 (2026-12-18)

The new sidebar, the dots on it, the quick search, "Hide the sidebar?" and the
2.5D buttons: what they must do, in both languages.
"""
import json
import os
import re
import time
import unittest
from unittest import mock

from test_phase4_navigation import _WindowCase

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _f(code, sev=1, **data):
    return {"code": code, "sev": sev, "data": data}


class TestDots(unittest.TestCase):

    def test_red_stays_until_fixed(self):
        from core import attention as a
        f = [_f("whea", 2)]
        self.assertEqual(a.dots(f)["my_pc"][0], 2)
        seen = a.opened("my_pc", f, [])
        self.assertEqual(a.dots(f, seen)["my_pc"][0], 2, "opening the page fixes nothing")
        self.assertEqual(a.dots([]), {})

    def test_amber_goes_after_the_page_was_opened_and_can_return(self):
        from core import attention as a
        f = [_f("c_full", 1, free_gb=9)]
        self.assertEqual(a.dots(f)["cleanup"][0], 1)
        seen = a.opened("cleanup", f, [])
        self.assertEqual(a.dots(f, seen), {})
        self.assertEqual(a.keep([], seen), [], "gone: forget it, so it may come back")

    def test_what_cannot_be_changed_gets_no_dot(self):
        from core import attention as a
        self.assertEqual(a.dots([_f("ram_small"), _f("xmp_off"), _f("guide_step")]), {})

    def test_two_programs_are_two_findings(self):
        from core import attention as a
        x, y = _f("process_up", 1, name="a.exe", comp="cpu"), _f("process_up", 1, name="b.exe", comp="cpu")
        self.assertIn("process_center", a.dots([x, y], a.opened("process_center", [x], [])))

    def test_every_page_is_in_the_sidebar(self):
        from core import attention as a
        src = open(os.path.join(_ROOT, "ui", "components", "sidebar_nav.py"), encoding="utf-8").read()
        for page in set(a.PAGE.values()) | {"my_pc"}:
            self.assertIn(f'"id": "{page}"', src)


class TestIconsAndTiles(unittest.TestCase):

    def test_every_icon_draws_something(self):
        from ui.components import app_icons as ic
        for name in ic.DRAW:
            im = ic.draw(name, 24, "#ffffff")
            self.assertGreater(sum(im.getchannel("A").histogram()[128:]), 15, name)

    def test_places_use_icons_that_exist(self):
        from ui.components import app_icons as ic
        from ui.components.quick_search import PLACES
        for p in PLACES:
            self.assertIsNotNone(ic.draw(p["icon"], 20, "#ffffff").getbbox(), p["id"])

    def test_a_tile_answers_to_press_and_release(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display available")
        try:
            from ui.components.soft_tile import PillButton, SoftTile
            got = []
            root.geometry("300x200+-4000+0")
            tile = SoftTile(root, "My PC", "Centre", "pc", "#3b82f6", lambda: got.append("tile"))
            tile.pack(fill="x")
            btn = PillButton(root, "Go", "#333333", "#8b5cf6", lambda: got.append("btn"))
            btn.pack()
            root.update()
            tile.event_generate("<ButtonPress-1>", x=9, y=9)
            self.assertEqual(tile.state_, "press")
            tile.event_generate("<ButtonRelease-1>", x=9, y=9)
            btn.event_generate("<ButtonRelease-1>", x=5, y=5)
            self.assertEqual(got, ["tile", "btn"])
            tile.event_generate("<ButtonPress-1>", x=9, y=9)
            tile.event_generate("<ButtonRelease-1>", x=9, y=900)        # let go outside: no click
            self.assertEqual(got, ["tile", "btn"])
            btn.config(text="Other")
            self.assertEqual(btn.cget("text"), "Other")
        finally:
            root.destroy()


class TestCornerButtons(unittest.TestCase):
    """The Dashboard's buttons: red corners and an icon with no ground (2026-12-19)."""

    def test_every_icon_stands_on_its_own(self):
        from ui.components import app_icons as ic
        for name in ic.DRAW:
            im = ic.glow(name, 48, "#3b82f6")
            self.assertEqual(im.size, (48, 48), name)
            a = im.getchannel("A")
            self.assertLess(max(a.getpixel(p) for p in ((0, 0), (47, 0), (0, 47), (47, 47))), 40, name)   # no plate under it
            self.assertGreater(sum(a.histogram()[160:]), 55, name)      # a plain arrow is the lightest of them

    def test_the_corners_are_red_and_grow_warmer_under_the_mouse(self):
        from ui.components.soft_tile import corner_plate
        rest, hover = (corner_plate(200, 60, "#3b82f6", s).convert("RGB") for s in ("rest", "hover"))
        red = lambda im: sum(1 for p in im.getdata() if p[0] > 120 and p[0] > 2 * max(p[1], p[2]))
        self.assertGreater(red(rest), 20)
        self.assertGreaterEqual(red(hover), red(rest))


class TestSearchResults(unittest.TestCase):

    def _first(self, q, lang="pl"):
        from ui.components.quick_search import results
        return results(q, lang)[0]["id"]

    def test_everyday_words_lead_to_the_page(self):
        for q, want in (("miejsce", "cleanup"), ("głośno", "fans"), ("glosno", "fans"), ("autostart", "startup"), ("xmp", "g_xmp"),
                        ("fps", "overlay"), ("nagłe wyłączenie", "alerts"), ("turbo", "turbo"), ("co zmienił", "changes")):
            self.assertIn(want, [r["id"] for r in __import__("ui.components.quick_search", fromlist=["x"]).results(q, "pl")], q)
        self.assertEqual(self._first("settings", "en"), "settings")
        self.assertEqual(self._first("cleanup", "en"), "cleanup")

    def test_never_empty(self):
        from ui.components.quick_search import results
        for lang in ("pl", "en"):
            self.assertEqual([r["id"] for r in results("qwxzzz", lang)], ["in_settings", "ask"])
            self.assertEqual(len(results("", lang)), 6)

    def test_no_place_twice(self):
        from ui.components.quick_search import FIRST, PLACES
        ids = [p["id"] for p in PLACES]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(FIRST) <= set(ids))


class TestInTheWindow(_WindowCase):

    def _arrive(self, done):
        """An overlay counts as open once its 250 ms slide is over."""
        import time
        end = time.time() + 3
        self.win.root.update()
        while not done() and time.time() < end:
            time.sleep(0.02)
            self.win.root.update()

    def test_every_place_opens(self):
        from ui.components import quick_search as qs
        win = self.win
        for p in qs.PLACES:
            kind = p["go"][0]
            if kind == "update":                     # asks the network
                self.assertTrue(callable(win._show_update_dialog))
                continue
            if kind == "nav":
                self.assertIn(p["go"][1], win.gpt_panel._nav_callbacks, p["id"])
                continue
            with self.subTest(place=p["id"]):
                qs.go(win, p["go"])
                self._arrive(lambda: win.active_overlay or win.current_view != "dashboard")
                self.assertNotEqual((win.current_view, win.active_overlay), (None, None))
                if p["id"] not in ("dashboard",):
                    self.assertFalse(win.current_view == "dashboard" and not win.active_overlay, p["id"])

    def test_the_open_page_stays_open(self):
        win = self.win
        for page, overlay in (("my_pc", "your_pc"), ("settings", "settings")):
            for _ in range(3):
                win._handle_sidebar_navigation(page)
                self._arrive(lambda: win.active_overlay == overlay)
                self.assertEqual(win.active_overlay, overlay)

    def test_ctrl_k_opens_and_closes(self):
        from ui.components import quick_search as qs
        win = self.win
        win.open_quick_search()
        box = win._quick_search
        self.assertTrue(box.box.winfo_exists())
        box.var.set("turbo")
        box.show()
        box.move(1)
        self.assertEqual(box.at, 1)
        win.open_quick_search()
        self.assertIsNone(win._quick_search)
        self.assertFalse(box.box.winfo_exists())
        self.assertTrue(win.root.bind("<Control-k>"))
        # the question goes to the chat, word for word
        with mock.patch.object(win.gpt_panel, "ask") as ask:
            qs.go(win, ("ask", "dlaczego mam 100%?"))
        ask.assert_called_once_with("dlaczego mam 100%?")

    def test_closing_the_search_leaves_other_clicks_alone(self):
        win = self.win
        got = []
        win.root.bind("<Button-1>", lambda e=None: got.append(1), add="+")
        win.open_quick_search()
        win._quick_search.close()
        win.root.event_generate("<Button-1>", x=1, y=1)
        self.assertEqual(got, [1], "closing it removed somebody else's binding")

    def test_the_sidebar_follows_pages_opened_elsewhere(self):
        win, sb = self.win, self.win.sidebar
        for page, row in (("cleanup", "cleanup"), ("turbo_boost", "optimization.turbo"), ("health_report", "my_pc.health_report")):
            win._open_page_fresh(page)
            win.root.update()
            self.assertEqual(sb.active_item, row)

    def test_dots_from_findings(self):
        win = self.win
        win._att = {"found": [_f("c_full", 1, free_gb=9), _f("whea", 2)], "gen": None, "busy": False}
        win._attention_show()
        self.assertEqual(set(win.sidebar._dots), {"cleanup", "my_pc"})
        self.assertIsNotNone(win.sidebar.item_widgets["cleanup"]["btn"].dot)
        win._attention_show("cleanup")
        self.assertEqual(set(win.sidebar._dots), {"my_pc"})
        self.assertIsNone(win.sidebar.item_widgets["cleanup"]["btn"].dot)

    def test_asks_once_on_the_fifth_day(self):
        from utils.prefs_io import load_json, update_json
        win, path = self.win, self.settings_path
        answers = []
        with mock.patch.object(win, "_app_settings_file", lambda: path), \
                mock.patch.object(win.sidebar, "ask_to_hide", lambda fn: answers.append(fn)):
            for day in ("2026-12-01", "2026-12-01", "2026-12-02", "2026-12-03", "2026-12-04"):
                with mock.patch.object(time, "strftime", lambda *_a, d=day: d):
                    win._ask_about_hiding()
            self.assertEqual(answers, [], "four days: not yet")
            win._ask_about_hiding()
            self.assertEqual(len(answers), 1)
            self.assertFalse((load_json(path, {}) or {}).get("sidebar_auto_hide"), "off until the user says yes")
            answers[0](False)
            win._ask_about_hiding()
            self.assertEqual(len(answers), 1, "never again after an answer")
            self.assertFalse((load_json(path, {}) or {}).get("sidebar_auto_hide"))
            update_json(path, sidebar_asked=None)


class TestFeatureTiles(_WindowCase):

    def test_the_button_does_what_it_says(self):
        import ui.pages.optimization_services as op
        self.win._open_page_fresh("optimization")
        self._pump(0.3)
        tiles = {f["key"]: w for w, f in op.TOUR["cards"]}
        self.assertEqual(len(tiles), 9)
        with mock.patch.object(op, "_do_ram_flush", return_value=(True, "ok", 100, 356)) as flush:
            tiles["ram_flush"].button.command()
            end = time.time() + 5
            while time.time() < end and tiles["ram_flush"].button.text == "...":
                self.win.root.update()
                time.sleep(0.01)
            self.assertEqual(flush.call_count, 1, "the RAM button opens the card instead of freeing the RAM")
        places = [w.grid_info() for w in tiles.values()]
        wide = len({int(p["column"]) for p in places if p})          # three columns, two on a small screen
        self.assertIn(wide, (2, 3))
        for key in ("proc_guard", "turbo_svc", "app_hibernation", "receipts", "upgrade_advisor", "turbo_pp"):
            tiles[key].toggle()
            self.win.root.update()
            self.assertEqual(int(tiles[key].grid_info()["columnspan"]), wide, key)
            tiles[key].toggle()
            self.win.root.update()
            self.assertEqual(int(tiles[key].grid_info()["columnspan"]), 1, key)

    def test_button_words_in_both_languages(self):
        import ui.pages.optimization_services as op
        for word in set(op._TILE_BUTTON.values()) | {"SET UP", "CLOSE", "DONE", "DEACTIVATE"}:
            self.assertIn(word, op._RUN_TX)
        src = open(op.__file__, encoding="utf-8").read()
        used = set(re.findall(r'_w\("((?:[^"\\]|\\.)*)"', src))
        self.assertEqual({u for u in used if json.loads(f'"{u}"') not in op._PANEL["pl"]}, set())


if __name__ == "__main__":
    unittest.main()
