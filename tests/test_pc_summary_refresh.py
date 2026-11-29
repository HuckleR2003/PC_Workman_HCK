"""My PC's 'PC Workman on this PC' card refreshes itself (2026-11-22: it said
'Learning since 20 min' after five hours, because My PC lives all session)."""
import time
import tkinter as tk
import unittest
from unittest import mock

import ui.components.pc_summary as ps


class RefreshTest(unittest.TestCase):
    def test_card_recomputes(self):
        calls = {"n": 0}

        def fake(lang=None):
            calls["n"] += 1
            return {"pct": 10 * calls["n"], "hours": float(calls["n"]),
                    "facts": [f"fact {calls['n']}"]}
        root = tk.Tk()
        root.withdraw()
        try:
            with mock.patch.object(ps, "compute_facts", fake), \
                    mock.patch.object(ps, "REFRESH_S", 0), mock.patch.object(ps, "ROTATE_MS", 50):
                ps.build_summary_card(root)
                end = time.time() + 3
                while time.time() < end and calls["n"] < 3:
                    root.update()
                    time.sleep(0.02)
            self.assertGreaterEqual(calls["n"], 3, "the facts are computed again while the card lives")
        finally:
            root.destroy()

    def test_texts_both_languages(self):
        for k in ("norm", "cpu_week", "top_proc", "hour", "stab", "flush"):
            self.assertTrue(ps._TX[k]["pl"] and ps._TX[k]["en"], k)
        for b in ("idle", "light", "medium", "heavy", "gaming"):
            self.assertIn(b, ps._BUCKET["pl"])


if __name__ == "__main__":
    unittest.main()
