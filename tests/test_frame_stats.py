"""1% / 0.1% low FPS (core/frame_stats.py), 2026-11-21."""
import time
import unittest

from core import frame_stats as fs


class LowsTest(unittest.TestCase):
    def test_steady_120(self):
        r = fs.lows([1000 / 120] * 2000)
        self.assertAlmostEqual(r["avg_fps"], 120, delta=0.5)
        self.assertAlmostEqual(r["low1"], 120, delta=0.5)
        self.assertAlmostEqual(r["low01"], 120, delta=0.5)

    def test_stutter_shows_in_lows_not_in_average(self):
        ft = [1000 / 120] * 1980 + [40.0] * 20          # 1% of frames are 40 ms hitches
        r = fs.lows(ft)
        self.assertGreater(r["avg_fps"], 110)
        self.assertAlmostEqual(r["low1"], 25, delta=0.5)
        self.assertAlmostEqual(r["low01"], 25, delta=0.5)

    def test_too_few_frames(self):
        self.assertIsNone(fs.lows([10.0] * 50)["low1"])
        r = fs.lows([10.0] * 500)
        self.assertIsNotNone(r["low1"])
        self.assertIsNone(r["low01"])


class SamplerTest(unittest.TestCase):
    def test_live_window_and_session(self):
        s = fs.FrameSampler()
        now = time.time()
        for i in range(300):
            s.add(30.0, ts=now - 600)        # ten minutes ago
        for i in range(300):
            s.add(10.0, ts=now)
        self.assertAlmostEqual(s.live()["avg_fps"], 100, delta=0.5)
        self.assertAlmostEqual(s.session()["low1"], 1000 / 30, delta=0.5)

    def test_without_rtss_nothing_breaks(self):
        s = fs.FrameSampler()
        s.start()
        time.sleep(0.1)
        self.assertEqual(s.stop()["frames"], 0)


if __name__ == "__main__":
    unittest.main()
