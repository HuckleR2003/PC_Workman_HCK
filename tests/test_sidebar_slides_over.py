"""tests.test_sidebar_slides_over (2026-12-18)

The sidebar that hides itself slides out OVER the page: the page next to it is
laid out once, for the width of the icon rail, and never again.
"""
import time
import unittest


class TestSlidesOver(unittest.TestCase):

    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            raise unittest.SkipTest("no display available")
        self.root.geometry("900x600+-4000+0")
        from ui.components.sidebar_nav import SidebarNav
        self.went = []
        self.sb = SidebarNav(self.root, width=196, on_navigate=lambda p, s=None: self.went.append((p, s)))
        self.sb.pack(side="left", fill="y")
        self.inside = False
        self.sb._pointer_inside = lambda: self.inside
        self.page = tk.Frame(self.root)
        self.page.pack(side="left", fill="both", expand=True)
        self.sb._clip.lift()
        self._pump(0.2)

    def tearDown(self):
        self.sb.destroy()
        self.root.destroy()

    def _pump(self, s):
        end = time.time() + s
        while time.time() < end:
            self.root.update()
            time.sleep(0.005)

    def test_page_stands_still(self):
        self.assertEqual(self.page.winfo_x(), 196)
        self.sb.set_auto_hide(True, delay_ms=100)
        self._pump(0.6)
        self.assertTrue(self.sb._collapsed)
        self.assertEqual((self.page.winfo_x(), self.sb._clip.winfo_width()), (48, 48))
        moved = []
        self.page.bind("<Configure>", lambda e=None: moved.append(1))
        self.inside = True
        self.sb._on_sidebar_enter()
        self._pump(0.3)
        self.assertEqual((self.page.winfo_x(), self.sb._clip.winfo_width()), (48, 196))
        self._pump(0.4)
        self.assertFalse(self.sb._collapsed, "open as long as the pointer is there")
        self.inside = False
        self._pump(0.7)
        self.assertTrue(self.sb._collapsed, "closes by itself, without any <Leave>")
        self.assertEqual(moved, [], "the page was laid out again")
        self.sb.set_auto_hide(False)
        self._pump(0.2)
        self.assertEqual((self.page.winfo_x(), self.sb._clip.winfo_width()), (196, 196))

    def test_text_and_arrow_are_two_buttons(self):
        w = self.sb.item_widgets["optimization"]
        row = w["btn"]
        edge = row.arrow_x()
        for x in (3, 24, 60, edge - 1):                  # the ground, the icon, the name, up to the arrow
            self.went.clear()
            row.event_generate("<Button-1>", x=x, y=5)
            self.assertEqual(self.went, [("optimization", None)], x)
            self.assertEqual(self.sb.expanded_categories, set(), x)
        self.went.clear()
        row.event_generate("<Button-1>", x=edge + 2, y=row.winfo_height() - 2)
        self.assertEqual((self.went, self.sb.expanded_categories), ([], {"optimization"}))
        self.assertGreaterEqual(row.winfo_width() - edge, 22, "wide enough to hit")

    def test_closed_section_shows_where_you_are(self):
        self.sb.set_active_page("optimization", "startup_mgr")
        def look(k):
            r = self.sb.item_widgets[k]["btn"]
            return r.active, r.expanded
        self.assertEqual(self.sb.expanded_categories, set())
        self.assertEqual(look("optimization"), (True, False))
        self.sb._toggle_category("optimization")
        self.assertEqual(look("optimization"), (False, True))
        self.assertTrue(look("optimization.startup_mgr")[0])
        self.sb._toggle_category("optimization")
        self.assertEqual(look("optimization"), (True, False))

    def test_no_word_is_split(self):
        import tkinter.font as tkf
        from utils.i18n import set_lang
        try:
            for lang in ("pl", "en"):
                set_lang(lang)
                self._pump(0.1)
                for iid, w in self.sb.item_widgets.items():
                    row = w["btn"]
                    f = tkf.Font(root=self.root, font=row.font)
                    self.assertEqual(" ".join(row.lines), row.label, "no letter is lost")
                    for line in row.lines:
                        self.assertLessEqual(f.measure(line), row.text_room(), (lang, line))
        finally:
            set_lang("en")


if __name__ == "__main__":
    unittest.main()
