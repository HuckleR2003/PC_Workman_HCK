"""The process that wakes paused apps when PC Workman disappears: tried for
real, on processes this test starts itself (2026-12-12)."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

import psutil

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# stands in for PC Workman: pauses (or slows down) the app and then waits
_FAKE_APP = """
import sys, time
sys.path.insert(0, sys.argv[1])
from core import guardian
guardian.enabled = True
from core.hibernation_manager import hibernation_manager as h
print("ok" if h.sleep_app(int(sys.argv[2]), "ping.exe", "", sys.argv[3]) else "no", flush=True)
print(guardian._proc.pid if guardian._proc else 0, flush=True)
if sys.argv[4] == "wake":
    h.wake_app(int(sys.argv[2])); print(guardian._proc, flush=True)
time.sleep(60)
"""


def _wait(check, seconds=15):
    end = time.time() + seconds
    while time.time() < end:
        if check():
            return True
        time.sleep(0.1)
    return check()


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class TestGuardian(unittest.TestCase):

    def setUp(self):
        self.app = subprocess.Popen(["ping", "-n", "90", "127.0.0.1"], stdout=subprocess.DEVNULL,
                                    creationflags=_NO_WINDOW)
        self.proc = psutil.Process(self.app.pid)
        self.env = dict(os.environ, PCW_APP_DIR=tempfile.mkdtemp(prefix="pcw_guardian_"))
        self.pcw = None
        self.guard = 0

    def tearDown(self):
        if self.pcw is not None:
            self.pcw.kill()
            self.pcw.wait(timeout=5)
            self.pcw.stdout.close()
        try:
            self.proc.resume()
        except Exception:
            pass
        self.app.kill()
        self.app.wait(timeout=5)
        if self.guard:
            _wait(lambda: not psutil.pid_exists(self.guard), 5)

    def _start(self, behavior, then="stay"):
        self.pcw = subprocess.Popen([sys.executable, "-c", _FAKE_APP, _ROOT, str(self.app.pid), behavior, then],
                                    stdout=subprocess.PIPE, text=True, env=self.env, creationflags=_NO_WINDOW)
        self.assertEqual(self.pcw.stdout.readline().strip(), "ok")
        self.guard = int(self.pcw.stdout.readline())

    def test_killed_program_leaves_nothing_paused(self):
        self._start("freeze")
        self.assertEqual(self.proc.status(), psutil.STATUS_STOPPED)
        self.assertTrue(psutil.pid_exists(self.guard), "nobody is waiting")
        self.pcw.kill()                      # the worst day: no exit code runs
        self.assertTrue(_wait(lambda: self.proc.status() != psutil.STATUS_STOPPED),
                        "PC Workman is gone and the app is still paused")
        self.assertTrue(_wait(lambda: not psutil.pid_exists(self.guard)), "the guardian stayed")

    def test_no_second_process_for_a_gentle_slow_down(self):
        self._start("low")
        self.assertEqual(self.guard, 0)

    def test_guardian_goes_when_nothing_is_paused(self):
        self._start("freeze", "wake")
        self.assertEqual(self.pcw.stdout.readline().strip(), "None")
        self.assertTrue(_wait(lambda: not psutil.pid_exists(self.guard)))
        self.assertNotEqual(self.proc.status(), psutil.STATUS_STOPPED)


class TestGuardianIsQuietElsewhere(unittest.TestCase):

    def test_tests_and_scripts_never_start_it(self):
        from core import guardian
        self.assertFalse(guardian.enabled)
        with mock.patch.object(guardian, "spawn") as sp:
            self.assertFalse(guardian.ensure())
        sp.assert_not_called()

    def test_wrong_arguments_do_nothing(self):
        from core import guardian
        self.assertEqual(guardian.main(["x", "--guardian"]), 2)
        self.assertEqual(guardian.main(["x", "--guardian", "abc", "1"]), 2)

    def test_a_reused_number_is_not_waited_for(self):
        from core import guardian
        t = time.time()
        guardian.wait_for_end(os.getpid(), 1.0)     # our number, another start time
        self.assertLess(time.time() - t, 1.0)

    def test_startup_hands_over_before_anything_else(self):
        with open(os.path.join(_ROOT, "startup.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertLess(src.index('"--guardian" in sys.argv'), src.index("import diag_console"))


if __name__ == "__main__":
    unittest.main()
