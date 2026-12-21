"""Sleep, a changed clock, two copies at once and half a year of data
(list item 33, 2026-12-13)."""
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests import _isolate  # noqa: F401
from core import clock
from utils import log_trim, one_copy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8", newline="") as f:
        return f.read()


class Clock(unittest.TestCase):
    def setUp(self):
        self._kept = clock._newest, clock._steady_from

    def tearDown(self):
        clock._newest, clock._steady_from = self._kept

    def test_sleep_and_a_changed_clock_are_two_things(self):
        self.assertEqual(clock.step(1.0, 1.0), "")
        self.assertEqual(clock.step(8 * 3600, 8 * 3600 + 2), "sleep")
        self.assertEqual(clock.step(7 * 365 * 86400, 1.0), "clock")
        self.assertEqual(clock.step(-3600, 1.0), "clock")

    def test_a_moment_from_the_future_is_long_ago(self):
        self.assertEqual(clock.since(100, 400), 300)
        self.assertEqual(clock.since(10_000_000, 400), float("inf"))

    def test_a_clock_years_ahead_deletes_nothing_at_once(self):
        now = time.time()
        clock._newest = None
        clock.note_newest(now - 3600)
        clock.moved()
        self.assertTrue(clock.safe_to_prune(now))
        self.assertFalse(clock.safe_to_prune(now + 10 * 365 * 86400))
        clock._steady_from = time.monotonic() - clock.STEADY_S
        self.assertTrue(clock.safe_to_prune(now + 90 * 86400), "a real long break must not block it for good")

    def test_scheduler_keeps_a_night_and_ignores_the_clock(self):
        from core import scheduler as s
        sch = s.Scheduler.__new__(s.Scheduler)
        sch._last_sample_ts, sch._last_ticks = 1000.0, 50.0
        with mock.patch.object(s, "_record_sleep") as rec:
            sch._look_at_clock(1000.0 + 7 * 365 * 86400, 51.0)       # the date was corrected
            rec.assert_not_called()
            at = sch._last_sample_ts
            sch._look_at_clock(at + 8 * 3600, 51.0 + 8 * 3600)
            rec.assert_called_once()
            a, b = rec.call_args[0]
            self.assertAlmostEqual(b - a, 8 * 3600, delta=2)


class HistoryUnderAWrongClock(unittest.TestCase):
    def test_rows_survive_a_wrong_date_and_roll_up_goes_on(self):
        code = r'''
import time, sys
from core import clock
from hck_stats_engine.db_manager import db_manager as d
c = d.get_connection()
real = time.time(); h = int(real // 3600) * 3600
for k in range(1, 6):
    c.execute("INSERT INTO minute_stats (timestamp,cpu_avg,cpu_min,cpu_max,ram_avg,ram_min,ram_max,gpu_avg,gpu_min,gpu_max,sample_count) VALUES (?,5,1,9,40,39,41,0,0,0,60)", (h - k * 3600 + 60,))
c.execute("INSERT INTO hourly_stats (timestamp,cpu_avg,cpu_min,cpu_max,cpu_p95,ram_avg,ram_min,ram_max,gpu_avg,gpu_min,gpu_max,sample_count) VALUES (?,5,1,9,9,40,39,41,0,0,0,60)", (h - 7 * 3600,))
c.commit()
from hck_stats_engine.aggregator import aggregator as a
a._init_boundaries()                 # the next start, with this history in place
n = lambda: c.execute("SELECT COUNT(*) FROM minute_stats WHERE timestamp < ?", (real,)).fetchone()[0]
years = real + 9 * 365 * 86400
time.time = lambda: years
a.on_minute_tick(int(years), 5, 40, 0)
print("kept", n())
time.time = lambda: real
a.on_minute_tick(int(real), 5, 40, 0)
print("boundary", a._last_hour_boundary == h)
'''
        with tempfile.TemporaryDirectory() as tmp:
            env = dict(os.environ, PCW_APP_DIR=tmp, PYTHONUTF8="1")
            out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, text=True,
                                 capture_output=True, encoding="utf-8", timeout=120)
        self.assertIn("kept 5", out.stdout, out.stdout + out.stderr)
        self.assertIn("boundary True", out.stdout, out.stdout + out.stderr)

    def test_days_with_23_and_25_hours(self):
        import datetime as dt
        for day in (dt.datetime(2026, 3, 29), dt.datetime(2026, 10, 25), dt.datetime(2026, 6, 1)):
            noon = day.replace(hour=12).timestamp()
            a, b = clock.day_start(noon), clock.day_start(noon, 1)
            for ts in (a, b):
                self.assertEqual(dt.datetime.fromtimestamp(ts).hour, 0)
            from hck_gpt.time_window import parse
            w = parse("co było wczoraj", now=b + 3600)
            self.assertEqual((w["since"], w["until"]), (a, b), day)


class NightIsNotIdle(unittest.TestCase):
    def test_an_app_is_not_idle_for_the_hours_the_pc_slept(self):
        from core.app_activity_tracker import AppActivityTracker, SAMPLE_INTERVAL
        t = AppActivityTracker()
        t._last_fg, t._first_seen = {7: 1000.0}, {7: 500.0}
        t._skip_away(1000.0)
        t._skip_away(1000.0 + SAMPLE_INTERVAL)
        self.assertEqual(t._last_fg[7], 1000.0)
        woke = 1000.0 + SAMPLE_INTERVAL + 8 * 3600
        t._skip_away(woke)
        self.assertLess(woke - t._last_fg[7], 60)


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class OneCopy(unittest.TestCase):
    def test_the_lock_is_free_again_after_the_first_copy_ends(self):
        name = f"Local\\pcw_test_{os.getpid()}"
        code = ("import sys,time; sys.path.insert(0, r'%s'); from utils.one_copy import take; "
                "h=take(r'%s'); print('got', bool(h), flush=True); sys.stdin.readline()" % (ROOT, name))
        p = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, text=True)
        try:
            self.assertIn("got True", p.stdout.readline())
            self.assertIsNone(one_copy.take(name))
            self.assertIsNone(one_copy.take(name))
        finally:
            p.communicate("\n", timeout=20)
        self.assertTrue(one_copy.take(name))

    def test_a_lock_we_may_not_open_is_still_a_lock(self):
        """The administrator copy: Windows says "access denied"."""
        class K:
            def CreateMutexW(self, *a):
                import ctypes
                ctypes.set_last_error(5)
                return None
        with mock.patch.object(one_copy, "_k32", return_value=K()):
            self.assertIsNone(one_copy.take("x"))

    def test_the_running_copy_is_asked_and_answers(self):
        a, b = (f"Local\\pcw_{w}_{os.getpid()}" for w in ("ask", "done"))
        self.assertEqual(one_copy.ask_to_show(0.1, a, b), "nobody")
        seen = threading.Event()
        self.assertTrue(one_copy.listen(seen.set, a, b))
        self.assertEqual(one_copy.ask_to_show(3, a, b), "shown")
        self.assertTrue(seen.is_set())

    def test_a_window_that_hangs_is_silent(self):
        a, b = (f"Local\\pcw2_{w}_{os.getpid()}" for w in ("ask", "done"))

        def hung():
            raise TimeoutError
        self.assertTrue(one_copy.listen(hung, a, b))
        self.assertEqual(one_copy.ask_to_show(0.3, a, b), "silent")

    def _start(self, locks, answers, older=False):
        told, t = [], [0.0]
        locks, answers = iter(locks), iter(answers)

        def sleep(s):
            t[0] += s
        r = one_copy.start(3, told.append, lambda: next(locks, None), lambda: next(answers, "silent"),
                           lambda: older, sleep, lambda: t[0])
        return r, told

    def test_what_a_second_start_does(self):
        self.assertEqual(self._start([7], []), (7, []))
        self.assertEqual(self._start([None], ["shown"]), (None, []))
        self.assertEqual(self._start([None], ["nobody"], older=True), (None, []))
        # the first copy is just closing: wait for it, then run
        self.assertEqual(self._start([None, None, 9], ["silent", "nobody"]), (9, []))
        self.assertEqual(self._start([], []), (None, ["busy"]))
        self.assertEqual(self._start([], ["nobody"] * 99), (None, ["elsewhere"]))

    def test_startup_uses_it(self):
        src = _read("startup.py")
        self.assertIn("from utils.one_copy import start", src)
        self.assertIn("_listen(lambda: mode_mgr.show_from_thread())", src)
        self.assertLess(src.index("ask_to_show as"), src.index("diag_console.setup()"))


class HalfAYear(unittest.TestCase):
    def test_growing_logs_are_cut_at_a_line(self):
        with tempfile.TemporaryDirectory() as d:
            csv, log, raw = (os.path.join(d, n) for n in ("minute_avg.csv", "startup.log", "raw_usage.csv"))
            for p in (csv, raw):
                with open(p, "w", newline="") as f:
                    f.write("minute_ts,cpu\n" + "".join(f"{i},1.0\n" for i in range(9000)))
            with open(log, "w") as f:
                f.write("small\n")
            self.assertEqual(log_trim.trim_folder(d, 20_000), ["minute_avg.csv"])
            rows = _read(csv).split("\n")
            self.assertEqual((rows[0], rows[-2]), ("minute_ts,cpu", "8999,1.0"))
            self.assertTrue(all(len(r.split(",")) == 2 for r in rows[:-1]))
            self.assertLess(os.path.getsize(csv), 11_000)
            self.assertEqual(sorted(os.listdir(d)), ["minute_avg.csv", "raw_usage.csv", "startup.log"])

    def test_every_table_filled_all_the_time_has_a_limit(self):
        src = _read("hck_stats_engine", "aggregator.py")
        for table in ("minute_stats", "hourly_stats", "process_hourly_stats"):
            self.assertIn(f"DELETE FROM {table} WHERE timestamp", src)


if __name__ == "__main__":
    unittest.main()
