"""One answer to "what is it, and do I need it" (core/what_is.py)."""
import json
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import recommendations, what_is  # noqa: E402
from core.what_is import look  # noqa: E402


def _src(*rel):
    with open(os.path.join(ROOT, *rel), encoding="utf-8") as f:
        return f.read()


class TestLook(unittest.TestCase):
    def setUp(self):
        what_is._CACHE.clear()
        p = mock.patch.object(what_is, "paths_of", return_value=[])
        p.start()
        self.addCleanup(p.stop)

    def test_the_verdict_fits_the_program(self):
        for exe, level, word in (("lsass.exe", "keep", "część Windows"), ("vgk.sys", "keep", "gra"), ("steam.exe", "off", "gdy chcesz zagrać"),
                                 ("discord.exe", "off", "Nie musi"), ("chrome.exe", "fine", "Zwykły program"), ("pc workman hck.exe", "keep", "ten program"),
                                 ("python.exe", "fine", "jaki program"), ("steamservice.exe", "fine", "Część większego"),
                                 ("eurotrucks2.exe", "fine", "To gra"), ("vlc.exe", "fine", "Zwykły program"), ("msmpeng.exe", "keep", "Zostaw")):
            with self.subTest(exe=exe):
                c = look(exe)
                self.assertEqual(c["level"], level, c)
                self.assertIn(word.lower(), c["verdict"].lower())

    def test_a_system_name_outside_windows_is_a_warning(self):
        c = look("svchost.exe", r"C:\Users\me\AppData\Roaming\svchost.exe")
        self.assertEqual(c["level"], "warn")
        self.assertIn("AppData", c["verdict"])
        good = look("svchost.exe", os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "svchost.exe"))
        self.assertEqual(good["level"], "keep")

    def test_unknown_program_says_whose_it_is_and_promises_nothing(self):
        with mock.patch.object(what_is, "paths_of", return_value=[r"D:\X\zzqqtool.exe"]), \
             mock.patch.object(what_is, "file_says", return_value=("Zzqq Tool", "Zzqq Ltd")):
            c = look("zzqqtool.exe")
        self.assertEqual((c["level"], c["known"], c["title"], c["vendor"]), ("unknown", False, "Zzqq Tool", "Zzqq Ltd"))
        self.assertIn("Według pliku", c["what"])
        self.assertNotIn("bezpieczn", c["what"] + c["verdict"])

    def test_a_startup_entry_gets_the_startup_pages_advice(self):
        from ui.pages.startup_manager import _known_or_guess
        for exe, name in (("scheduler.exe", "Driver Booster Scheduler"), ("", "MSTeams"), ("steam.exe", "Steam")):
            rec, why = _known_or_guess(exe, name)[1:]
            c = look(exe, label=name)
            self.assertEqual(c["level"], "off" if rec in ("disable", "delay") else "keep", (name, rec))
            self.assertIn(recommendations.why_text(why), c["verdict"])

    def test_store_names_and_task_names_read_like_a_person(self):
        self.assertEqual(look("", label="MSTeams")["title"], "Microsoft Teams")
        self.assertEqual(look("", label="PCWorkman")["verdict"], "To ten program.")
        self.assertEqual(look("zzqq.exe", label="NvNodeLauncher_{B2FE1952-0186-46C3-BAEC-A80AA35AC5B8}")["title"], "NvNodeLauncher")
        c = look("", label="LinkedInforWindows")
        self.assertNotIn("bazie", c["what"])
        self.assertEqual(look("", label="YourPhone")["title"], "Phone Link")
        self.assertIn("autostarcie", look("", label="Claude")["verdict"])

    def test_a_game_is_never_opened_for_its_path(self):
        what_is._CACHE.clear()
        mock.patch.stopall()
        with mock.patch("psutil.Process") as P:
            what_is.paths_of("cs2.exe")
            what_is.paths_of("vgc.exe")
        P.assert_not_called()


class TestBothLanguages(unittest.TestCase):
    def test_every_library_entry_has_a_polish_description(self):
        lib = json.loads(_src("data", "process_library.json"))
        self.assertEqual([k for k, v in lib.items() if not (v.get("description_pl") or "").strip()], [])

    def test_only_games_are_called_a_game(self):
        lib = json.loads(_src("data", "process_library.json"))
        odd = [k for k, v in lib.items() if v["description_pl"] == "Gra." and re.search(
            r"service|handler|proxy|query|updater|widget|helper|agent", (k + v["name"]).lower())]
        self.assertEqual(odd, [])

    def test_every_reason_has_polish(self):
        whys = {v[2] for v in recommendations.STARTUP_KNOWN.values()} | {r[3] for r in recommendations.STARTUP_NAME_RULES}
        whys |= {recommendations.recommend("lsass.exe")["why"], recommendations.recommend("cortana.exe")["why"]}
        self.assertEqual({w for w in whys if w} - set(recommendations.WHY_PL), set())

    def test_no_english_in_the_polish_card(self):
        with mock.patch.object(what_is, "paths_of", return_value=[]):
            for exe in ("steam.exe", "searchhost.exe", "nvcontainer.exe", "onedrive.exe", "lsass.exe"):
                c = look(exe, lang="pl")
                self.assertIsNone(re.search(r"\b(the|when|needed|keep|start)\b", c["what"] + " " + c["verdict"]), c)


class TestTheSameEverywhere(unittest.TestCase):
    def test_every_list_uses_the_one_card(self):
        for rel in (("ui", "windows", "main_window_expanded.py"), ("ui", "components", "yourpc_page.py"), ("ui", "pages", "gaming_home.py"),
                    ("ui", "pages", "activity_memory.py"), ("ui", "windows", "minimal_dashboard.py"), ("ui", "overlay_mini_monitor.py"),
                    ("ui", "pages", "startup_manager.py"), ("hck_gpt", "panel.py")):
            self.assertIn("process_ref", _src(*rel), rel)
        for rel in (("ui", "pages", "process_center.py"), ("hck_gpt", "responses", "r_system.py"), ("ui", "components", "process_ref.py")):
            self.assertIn("core.what_is import look", _src(*rel), rel)

    def test_chat_says_the_same_words(self):
        from hck_gpt.responses.builder import ResponseBuilder

        class R:
            raw_text, entities, intent = "co to jest searchhost.exe", {}, "process_info"
        with mock.patch.object(what_is, "paths_of", return_value=[]):
            lines = ResponseBuilder()._resp_process_info(R(), "pl")
            c = look("searchhost.exe")
        self.assertIn("  " + c["what"], lines)
        self.assertIn("  " + c["verdict"], lines)

    def test_startup_rows_all_have_it(self):
        src = _src("ui", "pages", "startup_manager.py")
        self.assertGreaterEqual(src.count("    _what_is("), 3)       # registry, task / Store / folder, disabled
        self.assertNotIn('f"Startup folder shortcut', src)


class TestPlace(unittest.TestCase):
    def test_the_card_stays_on_the_screen(self):
        from ui.components.process_ref import place
        self.assertEqual(place(100, 100, 340, 200, 0, 0, 1920, 1080), (118, 114))
        x, y = place(1900, 1070, 340, 200, 0, 0, 1920, 1080)
        self.assertTrue(x + 340 <= 1900 and y + 200 <= 1070)


if __name__ == "__main__":
    unittest.main()
