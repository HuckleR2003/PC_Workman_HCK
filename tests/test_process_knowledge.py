"""tests.test_process_knowledge - Phase 4 of the next version (2026-11-28).

The process library knows 124 more processes (taken from the processes that
really ran on Marcin's PC and from popular games), finds a process by the
names the program shows (not only the exact file name), and hck_GPT knows
PC Workman itself.
"""
import unittest


class _R:
    def __init__(self, text):
        self.raw_text = text
        self.intent = "process_identity"
        self.entities = {}
        self.confidence = 1.0


class TestLibrary(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from hck_gpt.process_library import process_library
        cls.pl = process_library

    def test_size_and_schema(self):
        self.assertGreaterEqual(len(self.pl.processes), 640)
        need = {"name", "vendor", "category", "description", "description_pl", "power_usage", "safety",
                "typical_cpu", "typical_ram"}
        for k, v in self.pl.processes.items():
            # "source" and "package": where a name added in 2.0.0 comes from
            self.assertEqual(set(v) - {"source", "package"}, need, k)
            self.assertEqual(k, k.lower(), k)

    def test_found_by_the_names_the_program_shows(self):
        for name in ("PC Workman HCK.exe", "PC Workman HCK", "pc_workman_hck.exe",
                     "chrome", "Google Chrome", "C:\\Program Files\\Google\\Chrome\\chrome.exe",
                     "Discord", "7DaysToDie.exe", "Stardew Valley.exe"):
            with self.subTest(name=name):
                self.assertIsNotNone(self.pl.get_process_info(name))
        self.assertIsNone(self.pl.get_process_info("definitely-not-a-process"))
        self.assertIsNone(self.pl.get_process_info(""))

    def test_pc_workman_knows_itself(self):
        info = self.pl.get_process_info("PC Workman HCK.exe")
        self.assertIn("HCK_Labs", info["vendor"])
        self.assertIn("hck_GPT", info["description"])

    def test_the_games_marcin_played(self):
        for exe in ("7daystodie.exe", "rimworld.exe", "stardew valley.exe",
                    "supermarket together.exe", "democracy4.exe"):
            with self.subTest(exe=exe):
                self.assertEqual(self.pl.get_process_info(exe)["category"], "gaming")


class TestIdentityAnswer(unittest.TestCase):

    def test_names_with_spaces_are_read_whole(self):
        """'czym jest PC Workman HCK.exe' was read as 'hck.exe'."""
        from hck_gpt.responses.builder import ResponseBuilder
        out = "\n".join(ResponseBuilder()._resp_process_identity(_R("czym jest PC Workman HCK.exe"), "pl"))
        self.assertIn("pc workman hck.exe", out)
        self.assertIn("PC Workman HCK", out)
        self.assertNotIn("- hck.exe", out)


class TestMyPcTiles(unittest.TestCase):

    def test_process_center_and_turbo_tiles(self):
        import os
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        src = open(os.path.join(root, "ui", "components", "yourpc_page.py"), encoding="utf-8").read()
        self.assertIn('self.open_process_center()', src)
        from ui.components.mypc_home import TILES           # My PC's Centre since 2026-12-19
        self.assertTrue({"process_center", "turbo_boost"} <= {t[0] for t in TILES})
        from utils import i18n
        for lang in ("pl", "en"):
            i18n.set_lang(lang)
            self.assertNotEqual(i18n.t("my_pc.process_center"), "my_pc.process_center")
        i18n.set_lang("pl")


if __name__ == "__main__":
    unittest.main()
