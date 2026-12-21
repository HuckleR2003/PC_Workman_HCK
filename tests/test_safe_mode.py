"""core/safe_mode.py: three failed starts, then one with less (2026-12-12)."""
import os
import tempfile
import unittest
from unittest import mock

from core import change_journal, safe_mode as sm


class SafeModeCase(unittest.TestCase):

    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "starts.json")
        for p in (mock.patch.object(sm, "_path", lambda: self.path), mock.patch.object(sm, "active", False)):
            p.start()
            self.addCleanup(p.stop)


class TestCounting(SafeModeCase):

    def test_fourth_start_after_three_failures(self):
        self.assertEqual([sm.begin() for _ in range(5)], [False, False, False, True, True])

    def test_a_good_start_forgets_the_bad_ones(self):
        sm.begin(), sm.begin()
        sm.healthy()
        self.assertEqual([sm.begin() for _ in range(3)], [False] * 3)

    def test_safe_mode_itself_does_not_count_as_good(self):
        for _ in range(4):
            sm.begin()
        sm.healthy()
        self.assertTrue(sm.begin())

    def test_a_new_version_starts_from_zero(self):
        for _ in range(4):
            sm.begin()
        with mock.patch.object(sm, "_version", return_value="next"):
            self.assertFalse(sm.begin())

    def test_damaged_file_is_a_normal_start(self):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("{oops")
        self.assertFalse(sm.begin())

    def test_start_normally(self):
        for _ in range(4):
            sm.begin()
        with mock.patch("utils.win_tools.restart", return_value=True) as r:
            self.assertTrue(sm.leave())
        r.assert_called_once()
        self.assertFalse(sm.begin())


class TestNothingIsChanged(SafeModeCase):

    def setUp(self):
        super().setUp()
        sm.active = True

    def test_nothing_is_written_so_nothing_is_changed(self):
        self.assertIsNone(change_journal.begin("service", "DemoSvc", {}, by="turbo"))

    def test_turbo_and_hck_gpt_stay_off(self):
        from core import gpt_actions as ga
        from ui.pages import optimization_services as osvc
        with mock.patch.object(osvc, "_set_turbo_flag") as flag:
            self.assertEqual(osvc.set_turbo_active(True)["on"], False)
        flag.assert_not_called()
        with mock.patch.object(ga, "_path", lambda: self.path + ".gpt"), \
                mock.patch.object(ga, "_backend") as b:
            rec = ga.apply({"kind": "power", "target": "x", "from": {"guid": "y"}})
        self.assertEqual((rec["status"], rec["error"]), ("failed", "safe_mode"))
        b.power_set.assert_not_called()

    def test_no_overlay(self):
        from ui.components import ingame_overlay as igo
        with mock.patch.object(igo.tk, "Toplevel") as top:
            self.assertIsNone(igo.launch_ingame_overlay(None, ["fps"]))
        top.assert_not_called()


class TestRestoreOnExitSetting(unittest.TestCase):

    def test_the_switch_is_read(self):
        from core import turbo_manager as tm
        s = tm.TurboServiceManager()
        s._stopped = {"DemoSvc": "id"}
        for value, times in ((True, 1), (False, 0)):
            with mock.patch.object(tm, "_is_admin", return_value=True), mock.patch.object(s, "restore_all") as r, \
                    mock.patch("utils.prefs_io.load_json", return_value={"turbo_restore_on_exit": value}):
                s.restore_on_exit()
            self.assertEqual(r.call_count, times)


if __name__ == "__main__":
    unittest.main()
