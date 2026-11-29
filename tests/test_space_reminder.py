"""Low space reminder (core/space_reminder.py), 2026-11-21."""
import os
import tempfile
import unittest
from unittest import mock

from core import space_reminder as sr

GB = 1024 ** 3
T = 500 * GB


class DecideTest(unittest.TestCase):
    def test_once_per_episode(self):
        st = {}
        self.assertEqual(sr.decide("C:", 40 * GB, T, st, 1000), "low")
        self.assertIsNone(sr.decide("C:", 39 * GB, T, st, 2000))
        self.assertIsNone(sr.decide("C:", 38 * GB, T, st, 1000 + 86400))

    def test_again_after_7_days(self):
        st = {}
        sr.decide("C:", 40 * GB, T, st, 0)
        self.assertEqual(sr.decide("C:", 40 * GB, T, st, 8 * 86400), "low")

    def test_critical_once_more(self):
        st = {}
        sr.decide("C:", 40 * GB, T, st, 0)
        self.assertEqual(sr.decide("C:", 2 * GB, T, st, 100), "critical")
        self.assertIsNone(sr.decide("C:", 1.5 * GB, T, st, 200))

    def test_new_episode_after_room(self):
        st = {}
        sr.decide("C:", 40 * GB, T, st, 0)
        self.assertIsNone(sr.decide("C:", 120 * GB, T, st, 100))
        self.assertEqual(st, {})
        self.assertEqual(sr.decide("C:", 40 * GB, T, st, 200), "low")

    def test_not_low(self):
        st = {}
        self.assertIsNone(sr.decide("D:", 200 * GB, T, st, 0))
        self.assertEqual(st, {})
        # a small drive is judged by percent only
        self.assertIsNone(sr.decide("E:", 8 * GB, 32 * GB, {}, 0))
        self.assertEqual(sr.decide("E:", 2 * GB, 32 * GB, {}, 0), "critical")

    def test_messages(self):
        pl = sr.message("C:", 8.2 * GB, T, "low", "pl")
        en = sr.message("C:", 8.2 * GB, T, "critical", "en")
        self.assertIn("8,2 GB", pl)
        self.assertIn("Niczego nie usuwam", pl)
        self.assertIn("[-> Cleanup]", en)
        self.assertIn("delete nothing", en)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(tempfile.mkdtemp(), "space.json")
        self.m = mock.patch.object(sr, "_path", lambda: self.p)
        self.m.start()

    def tearDown(self):
        self.m.stop()

    def test_said_once_across_restarts(self):
        dl = [("C:", 20 * GB, T)]
        self.assertEqual(len(sr.check("pl", 0, dl)), 1)
        self.assertEqual(sr.check("pl", 60, dl), [])

    def test_held_message_is_tried_again(self):
        dl = [("C:", 20 * GB, T)]
        self.assertEqual(sr.check("pl", 0, dl, say=lambda m: False), [])
        self.assertEqual(len(sr.check("pl", 60, dl, say=lambda m: True)), 1)


if __name__ == "__main__":
    unittest.main()
