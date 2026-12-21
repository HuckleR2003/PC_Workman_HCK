"""Asking for a review: calm places only, rarely, and "no" means no
(list item 30, 2026-12-13)."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tests import _isolate  # noqa: F401
from core import review_ask as r

NOW = 2_000_000_000.0
DAY = 86400


class Rules(unittest.TestCase):
    def ok(self, state=None, days=30):
        return r.may_ask(NOW, state or {}, NOW - days * DAY)

    def test_not_in_the_first_week(self):
        self.assertFalse(self.ok(days=6))
        self.assertTrue(self.ok(days=8))

    def test_not_twice_in_a_month_and_three_times_at_most(self):
        self.assertFalse(self.ok({"last": NOW - 20 * DAY, "times": 1}))
        self.assertTrue(self.ok({"last": NOW - 31 * DAY, "times": 1}))
        self.assertFalse(self.ok({"last": NOW - 400 * DAY, "times": 3}))

    def test_an_answer_ends_it(self):
        self.assertFalse(self.ok({"done": True}))

    def test_no_history_no_question(self):
        with mock.patch.object(r, "first_day", return_value=None):
            self.assertFalse(r.may_ask(NOW, {}))

    def test_settings_that_cannot_be_read_mean_no(self):
        with mock.patch("utils.prefs_io.load_json", side_effect=OSError):
            self.assertFalse(r.may_ask(NOW, None, NOW - 90 * DAY))

    def test_the_answer_is_remembered_next_to_other_settings(self):
        from utils.prefs_io import load_json, update_json
        before = load_json(r._path(), {}) or {}
        try:
            update_json(r._path(), {}, some_key=1, review_ask=None)
            r.asked()
            r.stop()
            s = load_json(r._path())
            self.assertEqual((s["some_key"], s["review_ask"]["times"], s["review_ask"]["done"]), (1, 1, True))
            self.assertFalse(r.may_ask(NOW, None, NOW - 90 * DAY))
        finally:
            update_json(r._path(), {}, some_key=before.get("some_key"), review_ask=before.get("review_ask"))

    def test_each_copy_goes_where_it_came_from(self):
        with mock.patch("utils.install_kind.is_store", return_value=True):
            self.assertTrue(r.target().startswith("ms-windows-store://review/"))
        with mock.patch("utils.install_kind.is_store", return_value=False):
            self.assertIn("sourceforge.net", r.target())

    def test_thanks_in_the_chat(self):
        with mock.patch.object(r, "may_ask", return_value=True), mock.patch.object(r, "asked") as a:
            self.assertIn("{{act:review|go|", r.chat_line("pl"))
            self.assertIn("{{act:review|no|", r.chat_line("en"))
            self.assertEqual(a.call_count, 2)
        with mock.patch.object(r, "may_ask", return_value=False):
            self.assertEqual(r.chat_line("pl"), "")

    def test_the_words_of_a_real_user_reach_it(self):
        """The chat answers "thanks" before the intents do; the line was
        only in the intent's answer and nobody would have seen it."""
        from hck_gpt.chat_handler import ChatHandler
        for q, lang in (("dzięki", "pl"), ("thanks", "en")):
            for may in (True, False):
                with mock.patch.object(r, "may_ask", return_value=may), mock.patch.object(r, "asked"):
                    text = "\n".join(ChatHandler().process_message(q, ui_lang=lang))
                self.assertEqual("{{act:review|go|" in text, may, q)

    def test_never_a_window_or_a_notification(self):
        for p in (("core", "review_ask.py"), ("ui", "components", "review_line.py")):
            with open(os.path.join(ROOT, *p), encoding="utf-8") as f:
                src = f.read()
            for bad in ("Toplevel", "toast", "messagebox"):
                self.assertNotIn(bad, src.replace("a notification", ""))


if __name__ == "__main__":
    unittest.main()
