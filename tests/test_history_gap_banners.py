"""tests.test_history_gap_banners - long holes in the history become banners (2026-11-28).

Marcin: on a PC used now and then the hours it was off took most of the
chart. A hole of 30 min or more is squeezed into a banner of fixed width
(wide and light blue: off, medium: asleep, red: sudden shutdown, narrow
grey: PC Workman closed), read from Windows' own log.
"""
import unittest

from core import power_timeline as pt
from ui.pages import activity_memory as am

H = 3600.0


def _ev(i, prov, ts, **data):
    return {"id": i, "prov": prov, "ts": ts, "data": data}


class TestWindowsLog(unittest.TestCase):

    def test_parse_real_xml(self):
        xml = ("<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System>"
               "<Provider Name='Microsoft-Windows-Power-Troubleshooter' Guid='{x}'/><EventID>1</EventID>"
               "<TimeCreated SystemTime='2026-11-27T16:54:55.1234567Z'/></System><EventData>"
               "<Data Name='SleepTime'>2026-11-27T14:29:41.5000000Z</Data>"
               "<Data Name='WakeTime'>2026-11-27T16:54:53.0000000Z</Data></EventData></Event>")
        e = pt.parse_event(xml)
        self.assertEqual((e["id"], e["prov"]), (1, "Microsoft-Windows-Power-Troubleshooter"))
        s = pt.build_spans([e])
        self.assertEqual(s[0]["kind"], "sleep")
        self.assertAlmostEqual(s[0]["end"] - s[0]["start"], 2 * H + 25 * 60 + 11.5, places=0)

    def test_shutdown_then_start_is_off(self):
        s = pt.build_spans([_ev(13, "Microsoft-Windows-Kernel-General", 100.0),
                            _ev(6006, "EventLog", 101.0),
                            _ev(12, "Microsoft-Windows-Kernel-General", 5000.0),
                            _ev(6005, "EventLog", 5010.0)])
        self.assertEqual(s, [{"kind": "off", "start": 100.0, "end": 5000.0}])

    def test_start_without_shutdown_is_a_crash(self):
        s = pt.build_spans([_ev(41, "Microsoft-Windows-Kernel-Power", 5000.0),
                            _ev(12, "Microsoft-Windows-Kernel-General", 5001.0),
                            _ev(6008, "EventLog", 5012.0), _ev(6005, "EventLog", 5013.0)])
        self.assertEqual([x["kind"] for x in s], ["crash"])
        self.assertIsNone(s[0]["start"])

    def test_modern_standby(self):
        s = pt.build_spans([_ev(506, "Microsoft-Windows-Kernel-Power", 0.0),
                            _ev(507, "Microsoft-Windows-Kernel-Power", 2 * H)])
        self.assertEqual(s[0]["kind"], "sleep")

    def test_kernel_general_1_is_a_clock_change_not_a_wake(self):
        self.assertEqual(pt.build_spans([_ev(42, "Microsoft-Windows-Kernel-Power", 0.0),
                                         _ev(1, "Microsoft-Windows-Kernel-General", 10.0)]), [])


class TestClassify(unittest.TestCase):

    def test_mostly_covered(self):
        g = pt.classify_gap(0, 10 * H, [{"kind": "off", "start": 1 * H, "end": 9 * H}])
        self.assertEqual(g["kind"], "off")

    def test_fresh_install_day_before_is_not_asleep(self):
        """The built .exe on a fresh folder: 24 h before the first record, 10 of
        them asleep in three stretches, read "asleep, 23 h 56 min"."""
        sleeps = [{"kind": "sleep", "start": 0.2 * H, "end": 7.5 * H},
                  {"kind": "sleep", "start": 8 * H, "end": 8.7 * H},
                  {"kind": "sleep", "start": 12 * H, "end": 14.4 * H}]
        self.assertEqual(pt.classify_gap(0, 24 * H, sleeps)["kind"], "none")

    def test_barely_covered_is_program_closed(self):
        g = pt.classify_gap(0, 10 * H, [{"kind": "sleep", "start": 0, "end": 1 * H}])
        self.assertEqual(g["kind"], "none")

    def test_crash_only_when_nothing_else_happened(self):
        crash = {"kind": "crash", "start": None, "end": 5 * H}
        self.assertEqual(pt.classify_gap(0, 6 * H, [crash])["kind"], "crash")
        # Marcin's history: two days before the first record read "sudden shutdown, 2 d"
        sleep = {"kind": "sleep", "start": 10 * H, "end": 12 * H}
        self.assertEqual(pt.classify_gap(0, 50 * H, [crash, sleep])["kind"], "none")

    def test_app_recorded_sleep_counts(self):
        g = pt.classify_gap(0, 4 * H, [], [{"start": 0, "end": 4 * H}])
        self.assertEqual(g["kind"], "sleep")


class TestAxis(unittest.TestCase):

    def _pts(self, hours):
        return [{"ts": h * H} for h in hours]

    def test_gaps_found(self):
        g = am.find_gaps(self._pts([0, 1, 2, 10, 11]), 0, 12 * H, H, now=100 * H)
        self.assertEqual(g, [(3 * H, 10 * H)])

    def test_short_holes_stay(self):
        self.assertEqual(am.find_gaps(self._pts([0, 1, 2, 3]), 0, 4 * H, H, now=100 * H), [])

    def test_banner_widths_and_continuity(self):
        gaps = [{"kind": "off", "start": 10 * H, "end": 24 * H},
                {"kind": "sleep", "start": 30 * H, "end": 40 * H}]
        p = am.build_axis(0, 48 * H, 1000, gaps)
        banners = [(g["kind"], round(x1 - x0)) for t0, t1, x0, x1, g in p if g]
        self.assertEqual(banners, [("off", 64), ("sleep", 40)])
        self.assertAlmostEqual(p[-1][3], 1000)
        for a, b in zip(p, p[1:]):
            self.assertAlmostEqual(a[3], b[2])
            self.assertEqual(a[1], b[0])

    def test_x_and_ts_round_trip(self):
        gaps = [{"kind": "off", "start": 10 * H, "end": 24 * H}]
        p = am.build_axis(0, 48 * H, 1000, gaps)
        for ts in (0, 5 * H, 10 * H, 17 * H, 24 * H, 40 * H, 48 * H):
            self.assertAlmostEqual(am.axis_ts(p, am.axis_x(p, ts)), ts, delta=1)
        self.assertEqual(am.gap_at(p, am.axis_x(p, 17 * H))["kind"], "off")
        self.assertIsNone(am.gap_at(p, am.axis_x(p, 5 * H)))

    def test_recorded_time_gets_the_room(self):
        """Squeezing two thirds of the view gives the recorded hours ~3x the width."""
        gaps = [{"kind": "off", "start": 16 * H, "end": 48 * H}]
        p = am.build_axis(0, 48 * H, 960, gaps)
        self.assertGreater(am.axis_x(p, 16 * H), 850)

    def test_narrow_gap_is_not_squeezed(self):
        gaps = [{"kind": "sleep", "start": 10 * H, "end": 11 * H}]
        self.assertEqual(len(am.build_axis(0, 7 * 24 * H, 1000, gaps)), 1)

    def test_banners_never_take_half_the_chart(self):
        gaps = [{"kind": "off", "start": i * 10 * H, "end": i * 10 * H + 8 * H} for i in range(20)]
        p = am.build_axis(0, 200 * H, 600, gaps)
        self.assertLessEqual(sum(x1 - x0 for t0, t1, x0, x1, g in p if g), 0.45 * 600 + 1)


if __name__ == "__main__":
    unittest.main()
