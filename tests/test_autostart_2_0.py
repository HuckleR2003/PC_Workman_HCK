"""tests.test_autostart_2_0 (2026-12-07): the first launch of a new version
turns PC Workman's own autostart on, unless the user turned it off himself.

The real registry is never touched: winreg is replaced by a dict-backed fake
and the settings file is a temporary one."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

from core import autostart as au


def _fake_winreg(store: dict):
    m = types.ModuleType("winreg")
    m.HKEY_CURRENT_USER = 1
    m.KEY_SET_VALUE = 2
    m.KEY_QUERY_VALUE = 1
    m.REG_SZ = 1

    class _Key:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    m.OpenKey = lambda *a, **k: _Key()

    def _query(k, name):
        if name not in store:
            raise FileNotFoundError(name)
        return store[name], 1

    def _set(k, name, _r, _t, val):
        store[name] = val

    def _del(k, name):
        if name not in store:
            raise FileNotFoundError(name)
        del store[name]

    m.QueryValueEx = _query
    m.SetValueEx = _set
    m.DeleteValue = _del
    return m


class TestAutostart(unittest.TestCase):

    def setUp(self):
        self.reg = {}
        self.tmp = tempfile.mkdtemp(prefix="pcw_autostart_")
        self.path = os.path.join(self.tmp, "app_settings.json")
        self._p = [
            mock.patch.dict(sys.modules, {"winreg": _fake_winreg(self.reg)}),
            mock.patch.object(au, "_settings_file", lambda: self.path),
            mock.patch.object(au, "command", lambda: '"C:\\PCW\\2.0.0\\PC_Workman_HCK.exe"'),
        ]
        for p in self._p:
            p.start()

    def tearDown(self):
        for p in self._p:
            p.stop()

    def test_source_run_and_store_never_write(self):
        self.assertEqual(au.check_new_version("2.0.0", frozen=False, store=False), "skip")
        self.assertEqual(au.check_new_version("2.0.0", frozen=True, store=True), "skip")
        self.assertEqual(self.reg, {})

    def test_new_version_turns_it_on_once(self):
        self.assertEqual(au.check_new_version("2.0.0", frozen=True, store=False), "enabled")
        self.assertIn("2.0.0", self.reg[au.VALUE_NAME])
        self.assertTrue(au._load()["launch_at_startup"])
        # second launch of the same version: no toast again
        self.assertEqual(au.check_new_version("2.0.0", frozen=True, store=False), "skip")

    def test_user_choice_off_is_respected_and_asked_once(self):
        au.set_enabled(False, by_user=True)
        self.assertEqual(au.check_new_version("2.0.0", frozen=True, store=False), "ask")
        self.assertNotIn(au.VALUE_NAME, self.reg)
        self.assertEqual(au.check_new_version("2.0.0", frozen=True, store=False), "skip")
        # turning it on by hand clears the "off by the user" mark
        au.set_enabled(True, by_user=True)
        self.assertFalse(au._load()["launch_at_startup_user_off"])

    def test_old_folder_value_is_replaced(self):
        self.reg[au.VALUE_NAME] = '"C:\\PCW\\1.9.8\\PC_Workman_HCK.exe" "C:\\PCW\\1.9.8\\PC_Workman_HCK.exe"'
        self.assertFalse(au.points_here())
        au.check_new_version("2.0.0", frozen=True, store=False)
        self.assertTrue(au.points_here())

    def test_same_version_repairs_a_moved_folder(self):
        au.check_new_version("2.0.0", frozen=True, store=False)
        self.reg[au.VALUE_NAME] = '"D:\\old\\PC_Workman_HCK.exe"'
        self.assertEqual(au.check_new_version("2.0.0", frozen=True, store=False), "skip")
        self.assertTrue(au.points_here())

    def test_frozen_command_has_no_script_argument(self):
        for p in self._p[2:]:
            p.stop()
        try:
            with mock.patch.object(sys, "frozen", True, create=True), \
                    mock.patch.object(sys, "executable", "C:\\x\\PC_Workman_HCK.exe"):
                self.assertEqual(au.command(), '"C:\\x\\PC_Workman_HCK.exe"')
        finally:
            self._p[2].start()


if __name__ == "__main__":
    unittest.main()
