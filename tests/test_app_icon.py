"""tests.test_app_icon (2026-12-07): the PC Workman logo, not Tk's feather,
on the taskbar and in the title bar.

Every build since the splash screen showed the feather: the splash is the
first tk.Tk() of the process, and after it is destroyed the main window's
iconphoto no longer reaches Windows. The icon must be set on the FIRST root."""
import gc
import inspect
import os
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _src(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


class TestIconFiles(unittest.TestCase):

    def test_ico_has_taskbar_sizes(self):
        from PIL import Image
        from utils.app_icon import paths
        ico, png = paths()
        self.assertTrue(os.path.exists(ico) and os.path.exists(png))
        sizes = set(Image.open(ico).info.get("sizes", []))
        for s in ((16, 16), (32, 32), (48, 48), (256, 256)):
            self.assertIn(s, sizes)

    def test_exe_and_bundle_use_it(self):
        spec = _src("PCWorkman.spec")
        self.assertIn("'PCWorkman.ico'", spec)                   # exe icon
        self.assertIn("os.path.join('data', 'icons')", spec)    # bundled for the windows


class TestEveryRootGetsTheIcon(unittest.TestCase):

    def test_splash_sets_it_right_after_its_tk(self):
        from ui import splash_screen
        src = inspect.getsource(splash_screen)
        i = src.index("self.root = tk.Tk()")
        self.assertIn("app_icon", src[i:i + 500])

    def test_main_and_minimal_windows_set_it(self):
        self.assertIn("from utils.app_icon import apply", _src("ui/windows/main_window_expanded.py"))
        self.assertIn("from utils.app_icon import apply", _src("ui/windows/main_window.py"))

    def test_apply_on_a_real_window(self):
        import tkinter as tk
        from utils.app_icon import apply
        try:
            r = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            r.withdraw()
            apply(r)                      # must not raise
            self.assertTrue(hasattr(r, "_pcw_icon_img"))
        finally:
            r.destroy()
            gc.collect()

    def test_missing_files_never_raise(self):
        import tkinter as tk
        import utils.app_icon as ai
        orig = ai.paths
        ai.paths = lambda: ("C:/nope/x.ico", "C:/nope/x.png")
        try:
            r = tk.Tk()
        except tk.TclError:
            ai.paths = orig
            self.skipTest("no display")
        try:
            r.withdraw()
            ai.apply(r)
        finally:
            ai.paths = orig
            r.destroy()
            gc.collect()


if __name__ == "__main__":
    unittest.main()
