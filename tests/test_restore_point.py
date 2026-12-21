"""A restore point counts only when it is on Windows' own list (2026-12-12)."""
import time
import unittest

from core import driver_updates as du

NOW = time.mktime((2026, 12, 12, 18, 0, 0, 0, 0, -1))


class TestVerdict(unittest.TestCase):

    def test_a_new_point(self):
        r = du.restore_verdict({"before": 4, "after": 5, "date": "2026-12-12 17:59", "error": ""}, NOW)
        self.assertEqual((r["ok"], r["created"], r["date"]), (True, True, "2026-12-12 17:59"))

    def test_windows_kept_quiet_but_made_none(self):
        """The command ended well; the newest point is a month old."""
        r = du.restore_verdict({"before": 4, "after": 4, "date": "2026-11-10 09:00", "error": ""}, NOW)
        self.assertFalse(r["ok"])

    def test_one_from_this_morning_is_good_enough(self):
        r = du.restore_verdict({"before": 4, "after": 4, "date": "2026-12-12 08:00", "error": ""}, NOW)
        self.assertEqual((r["ok"], r["created"]), (True, False))

    def test_protection_off_or_nonsense(self):
        for d in ({"before": 0, "after": 0, "date": "", "error": "off"}, {}, {"after": "x", "date": "y"}):
            self.assertFalse(du.restore_verdict(d, NOW)["ok"])


if __name__ == "__main__":
    unittest.main()
