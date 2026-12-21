"""utils/process_table.py against psutil, and what the monitor makes of it."""
import os
import subprocess
import sys
import time
import unittest
from unittest import mock

import psutil

from core.monitor import Monitor
from utils import process_table


@unittest.skipUnless(sys.platform == "win32" and sys.maxsize > 2**32, "64-bit Windows")
class TestTable(unittest.TestCase):

    def test_says_the_same_as_psutil(self):
        table, me = process_table.read(), psutil.Process()
        name, created, cpu, rss = table[os.getpid()]
        self.assertEqual(name.lower(), me.name().lower())
        self.assertAlmostEqual(created / 1e7 - 11644473600, me.create_time(), delta=1)
        self.assertAlmostEqual(cpu, sum(me.cpu_times()[:2]), delta=1)
        self.assertAlmostEqual(rss / 1e6, me.memory_info().rss / 1e6, delta=30)
        self.assertGreater(len(set(table) & set(psutil.pids())), len(table) * 0.8)

    def test_grows_when_the_list_is_long(self):
        with mock.patch.object(process_table, "_size", 1024):
            self.assertIn(os.getpid(), process_table.read())
            self.assertGreater(process_table._size, 1024)


class TestLoad(unittest.TestCase):

    def test_load_is_time_spent_since_the_last_look(self):
        m = Monitor()
        a = {0: ("", 0, 999.0, 0), 4: ("System", 1, 5.0, 1 << 20), 8: ("gone.exe", 1, 1.0, 1)}
        b = {0: ("", 0, 999.9, 0), 4: ("System", 1, 6.0, 1 << 20), 8: ("new.exe", 2, 90.0, 1)}
        with mock.patch("utils.process_table.read", side_effect=[a, b]), \
                mock.patch("core.monitor.time.perf_counter", side_effect=[100.0, 102.0]):
            self.assertEqual([p["cpu_percent"] for p in m._from_table(4, set())], [0.0, 0.0])
            rows = {p["name"]: p for p in m._from_table(4, set())}
        self.assertEqual(rows["System"]["cpu_percent"], 12.5)     # 1 s in 2 s, on one of 4 cores
        self.assertEqual(rows["System"]["ram_MB"], 1.0)
        self.assertEqual(rows["new.exe"]["cpu_percent"], 0.0, "a reused number is another program")
        self.assertEqual(len(rows), 2, "the idle process is not a program")

    def test_one_look_is_cheap(self):
        """It runs every second for days: 0.77 s of processor time each before."""
        m = Monitor()
        if m._from_table(1, set()) is None:
            self.skipTest("no table here")
        t = time.process_time()
        for _ in range(20):
            m._from_table(1, set())
        self.assertLess((time.process_time() - t) / 20, 0.08)


class TestOtherPlaces(unittest.TestCase):
    """Every few seconds, or every check: nobody asks about each program alone."""

    def test_home_list_and_guard_use_the_table(self):
        from hck_gpt.memory import proactive_monitor as pm
        from ui.windows.main_window_expanded import ExpandedMainWindow as W
        rows = [(4, "System", 10.0, 1.0), (50, "busy.exe", 900.0, 5.0), (60, "", 1.0, 1.0)]
        with mock.patch("utils.process_table.Load.look", return_value=rows), \
                mock.patch("psutil.process_iter", side_effect=AssertionError("asked about everyone")):
            user, system = W._collect_top_processes()
        self.assertEqual([p["name"] for p in user], ["busy.exe", "unknown"])
        self.assertEqual(user[0]["cpu_percent"], 900.0)        # percent of one core, the window divides
        self.assertEqual([p["name"] for p in system], ["System"])
        self.assertIn("Load()", open(pm.__file__, encoding="utf-8").read())

    def test_psutil_still_answers_without_the_table(self):
        from ui.windows.main_window_expanded import ExpandedMainWindow as W
        with mock.patch("utils.process_table.Load.look", return_value=None):
            user, _ = W._collect_top_processes()
        self.assertTrue(user)


class TestTracker(unittest.TestCase):

    def test_asks_only_about_windows_that_were_in_front(self):
        from core import app_activity_tracker as a
        c = subprocess.Popen(["ping", "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.addCleanup(c.wait, 5)
        self.addCleanup(c.kill)
        t = a.AppActivityTracker()
        with mock.patch.object(t, "_foreground_pid", return_value=c.pid), \
                mock.patch.object(t, "_is_protected", return_value=False), \
                mock.patch.object(a.psutil, "process_iter", side_effect=AssertionError("asked about everyone")):
            t._sample()
            t._sample()
            t._prune_dead()
        self.assertEqual(t._pid_names[c.pid].lower(), "ping.exe")
        self.assertEqual(len(t._cpu_samples[c.pid]), 2)


if __name__ == "__main__":
    unittest.main()
