"""tests.test_protected_processes
Tests for core.protected_processes - the anti-cheat guard that every
suspend / kill / priority / memory-trim primitive must consult.
The list must never shrink by accident, so it is regression-tested exhaustively.
"""
import unittest

from core.protected_processes import is_protected


class TestAntiCheatProtected(unittest.TestCase):
    """Every major anti-cheat engine must be refused by the primitives."""

    ANTI_CHEATS = [
        # Riot Vanguard (Valorant / League of Legends)
        "vgc.exe", "vgtray.exe", "vgk.sys", "RiotClientServices.exe",
        # EasyAntiCheat
        "EasyAntiCheat.exe", "EasyAntiCheat_EOS.exe", "easyanticheat_x64.exe",
        # BattlEye
        "BEService.exe", "BEService_x64.exe", "bedaisy.sys",
        # FACEIT
        "faceitclient.exe", "faceitservice.exe",
        # Others
        "PnkBstrA.exe", "PnkBstrB.exe", "mhyprot2.sys", "mhyprot3.sys",
    ]

    def test_known_anticheat_exes_are_protected(self):
        for name in self.ANTI_CHEATS:
            with self.subTest(name=name):
                self.assertTrue(is_protected(name),
                                f"{name} must be protected")

    def test_case_insensitive(self):
        self.assertTrue(is_protected("VGC.EXE"))
        self.assertTrue(is_protected("beservice.exe"))

    def test_full_path_as_name(self):
        self.assertTrue(is_protected(r"C:\Riot Games\VALORANT\vgc.exe"))
        self.assertTrue(is_protected("C:/Riot Games/VALORANT/vgc.exe"))

    def test_keyword_match_on_exe_path(self):
        self.assertTrue(
            is_protected("helper.exe", r"C:\Program Files\EasyAntiCheat\x.exe"))
        self.assertTrue(is_protected("SomeAntiCheatHelper.exe"))


class TestNormalProcessesNotProtected(unittest.TestCase):
    """Games and everyday apps must stay optimizable - no false positives."""

    NORMAL = [
        "chrome.exe", "discord.exe", "steam.exe", "spotify.exe",
        "notepad.exe", "teams.exe", "slack.exe", "obs64.exe",
        # the GAMES themselves are not anti-cheats - they may be optimized
        "LeagueClient.exe", "VALORANT.exe", "cs2.exe", "FortniteClient.exe",
    ]
    # NB: python.exe / svchost.exe / explorer.exe are intentionally NOT here -
    # they are OS-critical / self and must be protected.

    def test_normal_apps_not_protected(self):
        for name in self.NORMAL:
            with self.subTest(name=name):
                self.assertFalse(is_protected(name),
                                 f"{name} must NOT be protected")

    def test_when_in_doubt_the_answer_is_no(self):
        # a nameless process is one Windows does not let us see (2026-12-12)
        for bad in ("", "   ", None, object()):
            self.assertTrue(is_protected(bad))
        self.assertTrue(is_protected("", r"C:\Games\some.exe"))


class TestSystemCriticalAndSelfProtected(unittest.TestCase):
    """Regression for the 'total system freeze after 5-15 min' bug: App
    Hibernation could suspend an OS-critical process or PC Workman itself.
    Freezing dwm.exe/explorer.exe white-screens the desktop."""

    CRITICAL = [
        "explorer.exe", "dwm.exe", "System", "csrss.exe", "winlogon.exe",
        "services.exe", "lsass.exe", "svchost.exe", "wininit.exe",
        "RuntimeBroker.exe", "MsMpEng.exe", "audiodg.exe",
    ]
    SELF = ["PC Workman HCK.exe", "python.exe", "pythonw.exe"]

    def test_os_critical_are_protected(self):
        from core.protected_processes import is_protected
        for name in self.CRITICAL + self.SELF:
            with self.subTest(name=name):
                self.assertTrue(is_protected(name), f"{name} must be protected")

    def test_critical_full_path(self):
        from core.protected_processes import is_protected
        self.assertTrue(is_protected(r"C:\Windows\explorer.exe"))
        self.assertTrue(is_protected(r"C:\Windows\System32\dwm.exe"))

    def test_is_self_pid(self):
        import os
        from core.protected_processes import is_self
        self.assertTrue(is_self(os.getpid()))
        self.assertFalse(is_self(999999))

    def test_hibernation_refuses_self_and_critical(self):
        import os
        from core.hibernation_manager import hibernation_manager as H
        self.assertFalse(H.sleep_app(os.getpid(), "python.exe", "", "freeze"),
                         "sleep_app suspended ITSELF")
        self.assertFalse(H.sleep_app(999901, "explorer.exe",
                                     r"C:\Windows\explorer.exe", "freeze"),
                         "sleep_app suspended explorer")
        self.assertFalse(H.sleep_app(999902, "dwm.exe", "", "low"),
                         "sleep_app idle-prioritised dwm")


class TestGuardFailsClosed(unittest.TestCase):
    """2026-12-12: a guard that breaks must refuse, not wave everything through.
    The only process used here is a child this test starts itself."""

    def setUp(self):
        import subprocess, sys
        import psutil
        # ping.exe: a real, harmless, unprotected program that just waits
        self.child = subprocess.Popen(["ping", "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.addCleanup(self.child.wait)
        self.addCleanup(self.child.kill)
        self.proc = psutil.Process(self.child.pid)
        self.name = self.proc.name()

    def _broken(self):
        from unittest import mock
        return mock.patch("core.protected_processes.is_protected", side_effect=RuntimeError("broken"))

    def _running(self):
        import psutil
        return self.proc.status() != psutil.STATUS_STOPPED

    def test_may_touch_reads_the_live_process(self):
        import os
        from core.protected_processes import may_touch
        self.assertTrue(may_touch(self.child.pid))
        self.assertTrue(may_touch(self.child.pid, self.name.upper()))
        self.assertFalse(may_touch(self.child.pid, "discord.exe"), "the number belongs to another program")
        self.assertFalse(may_touch(os.getpid()))
        self.assertFalse(may_touch(4))
        self.assertFalse(may_touch(0))
        self.assertFalse(may_touch(99999999), "already gone")

    def test_a_hidden_path_is_judged_by_the_name(self):
        from unittest import mock
        import psutil
        from core.protected_processes import may_touch
        with mock.patch.object(psutil.Process, "exe", side_effect=psutil.AccessDenied(1)):
            self.assertTrue(may_touch(self.child.pid))
            with mock.patch.object(psutil.Process, "name", return_value="vgc.exe"):
                self.assertFalse(may_touch(self.child.pid))

    def test_sleep_refuses_when_the_guard_is_broken(self):
        from core.hibernation_manager import hibernation_manager as H
        with self._broken():
            self.assertFalse(H.sleep_app(self.child.pid, self.name, "", "freeze"))
        self.assertTrue(self._running())

    def test_turbo_refuses_when_the_guard_is_broken(self):
        import core.turbo_manager as tm
        cls = next(c for c in vars(tm).values() if isinstance(c, type) and hasattr(c, "_is_whitelisted"))
        s = cls.__new__(cls)
        with self._broken():
            self.assertTrue(cls._is_whitelisted(s, self.name, ""))
            cls._suspend(s, self.proc)
        self.assertTrue(self._running())

    def test_overlay_refuses_when_the_guard_is_broken(self):
        from ui.overlay_mini_monitor import OverlayMiniMonitor as O
        self.assertFalse(O._is_anticheat(self.child.pid))
        with self._broken():
            self.assertTrue(O._is_anticheat(self.child.pid))

    def test_ram_flush_skips_what_the_guard_cannot_answer(self):
        import inspect
        import core.auto_optimizer as ao
        src = inspect.getsource(ao)
        self.assertNotIn("return False\n\n_PREFS_PATH", src)
        self.assertIn("if name in exclude or _is_protected(name)", src)


if __name__ == "__main__":
    unittest.main()
