"""'Delete my data' (core/data_wipe.py), 2026-11-21. A temp folder only."""
import os
import tempfile
import unittest
from unittest import mock

from core import data_wipe as dw


def _touch(path, text="x"):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class WipeTest(unittest.TestCase):
    def setUp(self):
        self.app = tempfile.mkdtemp()
        j = lambda *p: os.path.join(self.app, *p)  # noqa: E731
        self.user = [j("data", "logs", "hck_stats.db"), j("data", "logs", "errors.log"),
                     j("data", "cache", "thermal_baseline.json"),
                     j("data", "observations", "obs_1.json"),
                     j("settings", "app_settings.json"), j("settings", "network.json"),
                     j("know", "user_knowledge.db")]
        self.program = [j("data", "fonts", "InterVariable.ttf"), j("data", "icons", "app_icon.png"),
                        j("data", "games.json"), j("data", "process_library.json"),
                        j("data", "services_config.json"), j("data", "process_info", "process_patterns.json"),
                        j("settings", "config.json"), j("settings", "paths.json")]
        for f in self.user + self.program:
            _touch(f)
        self.patches = [mock.patch.object(dw, "_app_dir", lambda: self.app),
                        mock.patch.object(dw, "_log_dir", lambda: j("data", "logs")),
                        mock.patch.object(dw, "_knowledge_db", lambda: j("know", "user_knowledge.db"))]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()

    def test_targets_are_user_data_only(self):
        t = set(dw.targets())
        self.assertEqual(t, set(self.user))

    def test_nothing_happens_without_request(self):
        self.assertIsNone(dw.run_if_requested())
        self.assertTrue(all(os.path.exists(f) for f in self.user))

    def test_request_then_start_removes_user_data_keeps_program(self):
        self.assertTrue(dw.request())
        self.assertTrue(dw.pending())
        r = dw.run_if_requested()
        self.assertEqual(r["removed"], len(self.user))
        self.assertFalse(any(os.path.exists(f) for f in self.user))
        self.assertTrue(all(os.path.exists(f) for f in self.program))
        self.assertFalse(dw.pending(), "the request is used up")

    def test_cancel(self):
        dw.request()
        dw.cancel()
        self.assertIsNone(dw.run_if_requested())
        self.assertTrue(all(os.path.exists(f) for f in self.user))

    def test_summary_counts(self):
        s = dw.summary()
        self.assertEqual(s["files"], len(self.user))

    def test_profile_page_has_the_button(self):
        import ui.pages.profile_page as pp
        for k in ("del_btn", "del_ask", "del_pending", "del_cancel"):
            self.assertIn("{n}" if k == "del_ask" else "", pp._TX[k]["pl"])
            self.assertTrue(pp._TX[k]["en"])
        self.assertTrue(callable(pp._delete_row))


if __name__ == "__main__":
    unittest.main()
