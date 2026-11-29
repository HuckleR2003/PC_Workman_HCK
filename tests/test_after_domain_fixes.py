"""Bugs found while building the pcworkman.dev feature pages (2026-11-21)."""
import unittest
from unittest import mock


class TestGameNamesWithSpaces(unittest.TestCase):
    """Steam installs "Stardew Valley.exe"; the library knows "stardewvalley.exe".
    The game note said "stardew valley" in lower case."""

    def test_library_matches_without_spaces(self):
        from core import game_library as gl
        g = gl.by_exe("Stardew Valley.exe")
        self.assertIsNotNone(g)
        self.assertEqual(g["name"], "Stardew Valley")
        self.assertEqual(gl.squash("Stardew Valley.exe"), "stardewvalley.exe")

    def test_detected_and_named(self):
        from core import game_detect as gd
        self.assertTrue(gd.is_game("Stardew Valley.exe"))
        self.assertEqual(gd.display_name("Stardew Valley.exe"), "Stardew Valley")

    def test_note_uses_the_proper_name(self):
        from core import game_library as gl
        _title, subtitle, _accent = gl.message("stardew valley.exe", "en", first=False)
        self.assertNotIn("stardew valley", (subtitle or "") + _title)


class TestStartupImpactLetters(unittest.TestCase):

    def test_polish_letters_match_the_polish_header(self):
        from ui.pages import startup_manager as sm
        with mock.patch("utils.i18n.get_lang", return_value="pl"):
            self.assertEqual([sm._il(x) for x in ("high", "medium", "low")], ["D", "Ś", "M"])
        with mock.patch("utils.i18n.get_lang", return_value="en"):
            self.assertEqual([sm._il(x) for x in ("high", "medium", "low")], ["H", "M", "L"])

    def test_tab_counts_active_entries_and_says_so(self):
        from ui.components import page_titles as pt
        self.assertEqual(pt._TITLES["sm_tab_menu"]["pl"][0], "Aktywne")
        self.assertEqual(pt._TITLES["sm_tab_menu"]["en"][0], "Active")


class TestDeepMonitorClock(unittest.TestCase):
    """psutil reports the base clock on Windows; DeepMonitor's "Current"
    takes the collector's measured clock when it is fresh."""

    def test_uses_the_collector_clock(self):
        import inspect
        from ui.components import pro_info_table as pit
        src = inspect.getsource(pit.DeepMonitorTable._upd_cpu)
        self.assertIn('_ls.get("cpu_mhz")', src)
        self.assertIn("cpu_sampler", src)


if __name__ == "__main__":
    unittest.main()


class DriverAgePerClassTest(unittest.TestCase):
    """C5 (2026-11-21): the drivers page promised age rated per device class."""

    def test_limits_differ_by_class(self):
        from ui.pages.first_setup_drivers import _age_info, _is_old
        from datetime import date, timedelta
        d400 = (date.today() - timedelta(days=400)).strftime("%m-%d-%Y")
        gpu = {"cat": "GPU", "date": d400, "provider": "NVIDIA"}
        audio = {"cat": "AUDIO", "date": d400, "provider": "Realtek"}
        self.assertTrue(_is_old(gpu))
        self.assertFalse(_is_old(audio))
        self.assertEqual(_age_info(400, audio)[0], "CURRENT")
        self.assertNotEqual(_age_info(200, gpu)[0], "CURRENT")

    def test_windows_inbox_driver_is_not_old(self):
        from ui.pages.first_setup_drivers import _age_info, _is_old
        usb = {"cat": "USB", "date": "6-21-2006", "provider": "Microsoft"}
        self.assertFalse(_is_old(usb))
        self.assertEqual(_age_info(7000, usb)[0], "WINDOWS")
        gpu_ms = {"cat": "GPU", "date": "6-21-2006", "provider": "Microsoft"}
        self.assertTrue(_is_old(gpu_ms))


class ReceiptsEverywhereTest(unittest.TestCase):
    """C5 (2026-11-21): 'every change leaves a receipt' (Optimization Guide page)."""

    def test_startup_and_services_record_receipts(self):
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for rel in ("ui/pages/startup_manager.py", "ui/pages/services_manager.py",
                    "core/auto_optimizer.py"):
            src = open(os.path.join(root, rel), encoding="utf-8").read()
            self.assertIn("from core.opt_receipts import record", src, rel)
