"""The window after hours of use: no widget and no timer stays behind a page
that was left, and opening a page asks nothing slow (list item 34, 2026-12-13).

Measured on the real window before the fix: 12 labels more with every visit to
Setup & Drivers, one 30-second refresh more with every visit to Monitoring,
0.3 s of PowerShell on the window's thread in the Driver Center."""
import os
import re
import sys
import tkinter as tk
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tests import _isolate  # noqa: F401


def _sources():
    for top in ("ui", "hck_gpt"):
        for d, _, files in os.walk(os.path.join(ROOT, top)):
            for f in files:
                if f.endswith(".py"):
                    with open(os.path.join(d, f), encoding="utf-8") as fh:
                        yield f, fh.read()


class NothingStays(unittest.TestCase):
    def test_no_widget_without_a_parent(self):
        """tk.Label() with no parent lands on the main window and stays."""
        bad = [f for f, s in _sources() if re.search(r"\btk\.(Label|Frame|Canvas|Button)\(\)", s)]
        self.assertEqual(bad, [])

    def test_a_missing_label_is_skipped(self):
        from ui.pages.first_setup_drivers import _set
        _set({}, "lbl_boot", text="x")

    def test_the_refresh_of_monitoring_ends_with_its_page(self):
        from ui.pages import monitoring_alerts as m
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        root.withdraw()
        try:
            area = tk.Frame(root)                      # lives as long as the window
            ran = []
            with mock.patch.object(m, "_facts", lambda: ran.append("facts")), \
                    mock.patch.object(m, "_score", lambda: ran.append("score")):
                for _ in range(4):
                    page = tk.Frame(area)
                    part = mock.Mock(refresh=lambda: ran.append("part"))
                    m._start_refresh(page, part, part, part, part, tk.Frame(page))
                    page.destroy()
                root.after(700, root.quit)
                root.mainloop()
            self.assertEqual(ran, [], "a page that is gone was refreshed")
            waiting = [root.tk.call("after", "info", a)[0] for a in root.tk.splitlist(root.tk.call("after", "info"))]
            self.assertEqual([w for w in waiting if str(w).endswith("_do")], [])
        finally:
            root.destroy()

    def test_the_board_is_read_from_the_registry(self):
        from core import driver_updates as du
        with mock.patch.dict(du._BOARD, {}, clear=True), \
                mock.patch.object(du, "_board_from_registry", return_value={"manufacturer": "A", "product": "B"}), \
                mock.patch.object(du, "_board_from_wmi", side_effect=AssertionError("PowerShell on the window's thread")):
            self.assertEqual(du.board_info(), {"manufacturer": "A", "product": "B"})


if __name__ == "__main__":
    unittest.main()
