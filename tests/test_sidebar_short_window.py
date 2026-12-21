"""tests.test_sidebar_short_window (2026-12-05)

On a short window (a Hyper-V VM, an old laptop) the Settings entry at the bottom of
the sidebar was cut off and could not be reached: Tk hands out room in packing order,
and Settings was packed after the page list. It is packed first now, so the list
gives way. Also after a language change, which rebuilds both parts.
"""
import os
import tempfile
import unittest

os.environ.setdefault("PCW_LOG_DIR", tempfile.mkdtemp(prefix="pcw_test_logs_"))


class TestSettingsStaysOnShortWindow(unittest.TestCase):

    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
            self.root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display available")
        from ui.components.sidebar_nav import SidebarNav
        self.sb = SidebarNav(self.root, on_navigate=lambda p, s=None: None)

    def tearDown(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def _settings_frame(self):
        # the bottom container is the side="bottom" slave that is not the 1 px separator
        for w in self.sb.frame.pack_slaves():
            if w.pack_info().get("side") == "bottom" and w.winfo_reqheight() > 5:
                return w
        self.fail("no Settings container in the sidebar")

    def _assert_inside(self, height):
        if self.sb._slot is None:
            self.sb.pack(side="left", fill="y")
        # a withdrawn window gets no geometry: show it, invisible and off the screen
        try:
            self.root.attributes("-alpha", 0.0)
        except Exception:
            pass
        self.root.geometry(f"300x{height}+-4000+0")
        self.root.deiconify()
        self.root.update_idletasks()
        self.root.update()
        box = self._settings_frame()
        bottom = box.winfo_y() + box.winfo_height()
        self.assertGreater(box.winfo_height(), 10, f"Settings squeezed to nothing at {height} px")
        self.assertLessEqual(bottom, self.sb.frame.winfo_height(),
                             f"Settings below the sidebar's edge at {height} px")

    def test_short_window_keeps_settings(self):
        for h in (300, 360, 420, 900):
            with self.subTest(height=h):
                self._assert_inside(h)

    def test_after_a_language_change_too(self):
        self.sb.rebuild_nav()
        self._assert_inside(320)

    def test_settings_is_packed_before_the_list(self):
        order = self.sb.frame.pack_slaves()
        bottom = [i for i, w in enumerate(order) if w.pack_info().get("side") == "bottom"]
        nav = order.index(self.sb._nav_view)
        self.assertTrue(bottom and max(bottom) < nav, "Settings must be packed before the page list")

    def test_an_open_section_scrolls_instead_of_being_cut(self):
        # 1024x768 (a Hyper-V default) gives a 501 px window; an open section needs more
        self._assert_inside(420)
        sec = max((k for k, v in self.sb.item_widgets.items() if v.get("has_subitems")),
                  key=lambda k: len(self.sb.item_widgets[k].get("subitems_spec") or []))
        self.sb._expand_category(sec)
        self.root.update()
        view = self.sb._nav_view.winfo_height()
        need = self.sb.nav_container.winfo_reqheight()
        self.assertGreater(need, view, "the test needs a list taller than the window")
        self.assertTrue(self.sb._nav_more.winfo_ismapped() or self.sb._nav_off < 0,
                        "something must show that the list goes on")
        self.sb._nav_scroll(-50)          # all the way down
        self.root.update()
        self.assertEqual(self.sb._nav_off, view - need, "the bottom of the list must be reachable")
        self.assertFalse(self.sb._nav_more.winfo_ismapped(), "no arrow once at the bottom")
        self.sb._nav_scroll(50)           # and back up
        self.root.update()
        self.assertEqual(self.sb._nav_off, 0)
        self._assert_inside(420)          # Settings stays where it was


if __name__ == "__main__":
    unittest.main()
