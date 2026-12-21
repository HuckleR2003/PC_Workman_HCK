"""Places with fixed sizes where the letters of a 1440p or 4K screen did not
fit (2026-12-21): benchmark modes, keys of Overclock, the header of a page and
the process rows of the dashboard."""
import tkinter as tk
import unittest
from unittest import mock

from utils import fonts

fonts.load()


class BigLetters(unittest.TestCase):
    K = 1.35 * 1.1

    def setUp(self):
        self.root = tk.Tk()
        self.root.geometry("1400x600+0+0")
        self.addCleanup(self.root.destroy)
        self.normal = 96 / 72                  # 100 % in Windows; Tk keeps it for the next window
        self._scale(self.normal)
        self.addCleanup(self._scale, self.normal)

    def _scale(self, k):
        self.root.tk.call("tk", "scaling", k)

    def _big(self):
        """What utils.ui_scale does on such a screen: every size grows."""
        self._scale(self.normal * self.K)

    def _boxes(self, cv):
        return [cv.bbox(i) for i in cv.find_all() if cv.type(i) == "text"]

    def _apart(self, cv):
        b = sorted(self._boxes(cv), key=lambda x: x[1])
        for i, p in enumerate(b):
            for q in b[i + 1:]:
                across = min(p[2], q[2]) - max(p[0], q[0])
                down = min(p[3], q[3]) - max(p[1], q[1])
                self.assertFalse(across > 2 and down > 5, (p, q))

    def test_benchmark_modes(self):
        from ui.pages import benchmark_page as bp
        for big in (False, True):
            if big:
                self._big()
            c = bp._Choice(self.root, "all" if "all" in bp.COLOR else next(iter(bp.COLOR)), lambda m: None)
            c.pack()
            c.set(on=True, sub="965 pts")
            self.root.update()
            c.draw()
            self._apart(c)
            self.assertLess(max(b[3] for b in self._boxes(c)), c.tall)

    def test_overclock_keys(self):
        from ui.pages import overclock_lab as ol
        self._big()
        k = ol._Key(self.root, mock.Mock())
        k.pack()
        k.set("XMP", "2133 → 3200", "MHz, room to grow", "#f59e0b", [])
        self.root.update()
        self._apart(k)
        self.assertGreaterEqual(k.W, max(b[2] for b in self._boxes(k)))

    def test_page_header(self):
        from ui.components.hero_banner import hero_banner
        self._big()
        cv = hero_banner(self.root, "Optimization steps center", "Step-by-step guides with thorough research.", height=104,
                         crumbs=[("MY PC", None, False), None, ("Here", None, True)])
        self.root.update()
        cv.after(60, lambda: None)
        self.root.update()
        self._apart(cv)
        self.assertLess(max(b[3] for b in self._boxes(cv)), int(float(cv.cget("height"))))

    def test_process_rows(self):
        from ui.windows.main_window_expanded import ExpandedMainWindow as W
        from ui.components.soft_tile import line_h
        w = W.__new__(W)
        w.root = self.root
        self.assertEqual(W._proc_row_h(w), 40)
        self._big()
        self.assertGreaterEqual(W._proc_row_h(w), line_h(self.root, (fonts.HDR, 8)) + line_h(self.root, (fonts.UI, 7, "bold")) + 10)


if __name__ == "__main__":
    unittest.main()
