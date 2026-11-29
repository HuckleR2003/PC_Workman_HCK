"""Startup cost per program and Windows start time (core/boot_cost.py), 2026-11-21."""
import os
import tempfile
import unittest
from unittest import mock

from core import boot_cost as bc


class SnapshotTest(unittest.TestCase):
    def test_only_startup_window_and_not_windows_itself(self):
        boot = 1000.0
        procs = [("Discord.exe", 1020, 2.0), ("Discord.exe", 1030, 1.5), ("svchost.exe", 1005, 9.0),
                 ("Steam.exe", 1040, 4.0), ("game.exe", 1000 + 3600, 50.0)]
        s = bc.snapshot(boot, procs)
        self.assertEqual(set(s), {"discord.exe", "steam.exe"})
        self.assertEqual(s["discord.exe"]["cpu_s"], 3.5)
        self.assertEqual(s["discord.exe"]["after_s"], 20)


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(tempfile.mkdtemp(), "boot.json")
        self.m = mock.patch.object(bc, "_path", lambda: self.p)
        self.m.start()

    def tearDown(self):
        self.m.stop()

    def test_record_once_per_boot_and_not_late(self):
        procs = [("Discord.exe", 1020, 2.0)]
        self.assertTrue(bc.record(1000, now=1180, procs=procs))
        self.assertFalse(bc.record(1000, now=1200, procs=procs))
        self.assertFalse(bc.record(5000, now=5000 + 3600, procs=procs), "hours after boot says nothing")

    def test_entry_cost_is_the_median(self):
        for i, cpu in enumerate((2.0, 9.0, 3.0)):
            b = 10_000 * (i + 1)
            bc.record(b, now=b + 180, procs=[("Discord.exe", b + 20, cpu)])
        c = bc.entry_cost(r"C:\Users\x\AppData\Local\Discord\Discord.exe")
        self.assertEqual(c["cpu_s"], 3.0)
        self.assertEqual(c["boots"], 3)
        self.assertIsNone(bc.entry_cost("nothing.exe"))

    def test_boot_summary_before_after(self):
        d = {"windows_access": True, "windows": [
            {"ts": t, "boot_s": s} for t, s in ((1, 50), (2, 54), (3, 52), (10, 38), (11, 36))]}
        s = bc.boot_summary(d, change_ts=5)
        self.assertEqual(s["before_s"], 52)
        self.assertEqual(s["after_s"], 37)
        self.assertTrue(s["access"])
        self.assertFalse(bc.boot_summary({"windows": []})["access"])


class EventTest(unittest.TestCase):
    def test_parse_event_100(self):
        xml = ("<Events><Event xmlns='x'><System><TimeCreated SystemTime='2026-11-20T07:12:33.1234567Z'/>"
               "</System><EventData><Data Name='BootTime'>38123</Data><Data Name='MainPathBootTime'>"
               "20000</Data><Data Name='BootPostBootTime'>18123</Data></EventData></Event></Events>")

        class R:
            returncode = 0
            stdout = xml
        with mock.patch("subprocess.run", lambda *a, **k: R()):
            ev = bc.read_boot_events()
        self.assertEqual(ev[0]["boot_s"], 38.1)
        self.assertEqual(ev[0]["main_s"], 20.0)

    def test_no_access_is_none(self):
        class R:
            returncode = 5
            stdout = ""
        with mock.patch("subprocess.run", lambda *a, **k: R()):
            self.assertIsNone(bc.read_boot_events())


if __name__ == "__main__":
    unittest.main()
