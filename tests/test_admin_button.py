"""ui/components/admin_button.py: ask Windows, come back to the same page (2026-12-12)."""
import sys
import unittest
from unittest import mock

from ui.components import admin_button as ab
from utils import win_tools


class TestAsk(unittest.TestCase):

    def setUp(self):
        self.addCleanup(ab.set_close, None)

    def test_yes_closes_this_copy(self):
        close = mock.Mock()
        ab.set_close(close)
        with mock.patch.object(win_tools, "restart", return_value=True) as r:
            self.assertTrue(ab.ask("cleanup"))
        r.assert_called_once_with(admin=True, extra=["--open", "cleanup"])
        close.assert_called_once()

    def test_no_changes_nothing(self):
        close = mock.Mock()
        ab.set_close(close)
        with mock.patch.object(win_tools, "restart", return_value=False):
            self.assertFalse(ab.ask("cleanup"))
        close.assert_not_called()


class TestAvailable(unittest.TestCase):

    def _is(self, admin, exe):
        with mock.patch("utils.admin.is_admin", return_value=admin), mock.patch.object(sys, "executable", exe):
            return ab.available()

    def test_only_where_it_can_work(self):
        self.assertTrue(self._is(False, r"C:\Apps\PC_Workman_HCK.exe"))
        self.assertFalse(self._is(True, r"C:\Apps\PC_Workman_HCK.exe"))
        self.assertFalse(self._is(False, r"C:\Program Files\WindowsApps\x\PC_Workman_HCK.exe"))


class TestArrive(unittest.TestCase):

    def test_only_known_pages(self):
        self.assertEqual(ab.page_from(["x", "--open", "cleanup"]), "cleanup")
        for argv in (["x"], ["x", "--open"], ["x", "--open", "..\\evil"], []):
            self.assertEqual(ab.page_from(argv), "")

    def test_opens_the_page_and_says_what_works(self):
        root, nav = mock.Mock(), mock.Mock()
        with mock.patch("utils.admin.is_admin", return_value=True), \
                mock.patch("ui.components.system_toast.show_note_toast") as t:
            self.assertTrue(ab.arrive(root, nav, ["x", "--open", "driver_center"]))
        root.after.call_args[0][1]()
        nav.assert_called_once_with("driver_center")
        self.assertEqual(t.call_args[0][2], ab.note("driver_center"))

    def test_the_page_is_not_carried_into_later_restarts(self):
        with mock.patch.object(sys, "argv", ["startup.py", "--after", "12", "--open", "cleanup", "--keep"]):
            cmd = win_tools.restart_command(["--open", "driver_center"])
        flat = " ".join(map(str, cmd if isinstance(cmd, (list, tuple)) else [cmd]))
        self.assertNotIn("cleanup", flat)
        self.assertIn("--keep", flat)

    def test_every_page_exists_in_the_window(self):
        import os
        import re
        here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(here, "ui", "windows", "main_window_expanded.py"), encoding="utf-8") as f:
            src = f.read()
        for page in ab.PAGES:
            self.assertTrue(re.search(rf'"{page}":\s*"', src), page)


if __name__ == "__main__":
    unittest.main()
