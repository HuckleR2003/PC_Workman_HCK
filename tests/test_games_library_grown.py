"""tests.test_games_library_grown - every game the process library knows is a game PC Workman greets (2026-11-28).

The process library had 60 "gaming" entries the game detector never saw.
Most were real games under a second exe name (bg3_dx11.exe, r5apex_dx12.exe,
valorant-win64-shipping.exe), some were new games. Launchers, overlays and
helpers stay out: a session in Steam is not a game session.
"""
import json
import os
import unittest
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# In the library as "gaming", but not a game: launchers, stores, overlays, services, tools.
NOT_GAMES = {
    "steam.exe", "steamwebhelper.exe", "steamservice.exe", "steamsysinfo.exe", "steamcmd.exe",
    "gameoverlayui64.exe", "epicgameslauncher.exe", "epicwebhelper.exe",
    "riotclientservices.exe", "riotclientux.exe", "leagueclientux.exe",
    "galaxyclient.exe", "galaxyclientservice.exe", "galaxycommunication.exe",
    "upc.exe", "uplaywebcore.exe", "eadesktop.exe", "eabackgroundservice.exe",
    "rockstarservice.exe", "socialclubhelper.exe", "rockstarerrorhandler.exe", "launcher.exe",
    "agent.exe", "battle.net helper.exe",
    "gamingservices.exe", "gamingservicesnet.exe", "xblgamesave.exe", "xboxpcappft.exe",
    "xboxservice.exe", "gameinputredistservice.exe", "gameinputrawinputproxy.exe",
    "gamebar.exe", "gamebarftserver.exe", "gamebarpresencewriter.exe", "xboxgamebarwidgets.exe",
    "playnite.exe", "overwolf.exe", "curseforge.exe", "prismlauncher.exe", "tlauncher.exe",
    "lunarclient.exe", "minecraftlauncher.exe", "wemod.exe", "medal.exe",
    "geforcenow.exe", "moonlight.exe", "vrserver.exe",
    "unitycrashhandler64.exe", "vulkandriverquery64.exe", "vulkandriverquery.exe",
    "gldriverquery64.exe", "nvidia share.exe", "nvidia web helper.exe",
    "nvprofileupdater64.exe", "nvtmrep.exe",
}


def _load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


class TestGamesLibrary(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.lib = _load("process_library.json")
        cls.games = _load("games.json")
        cls.exes = {e.lower() for g in cls.games["games"] for e in g["exe"]}

    def test_grew_by_more_than_sixty(self):
        self.assertGreaterEqual(len(self.games["games"]), 228 + 60)

    def test_every_library_game_is_detected(self):
        missing = [exe for exe, v in self.lib.items()
                   if isinstance(v, dict) and str(v.get("category", "")).lower() == "gaming"
                   and exe.lower() not in NOT_GAMES and exe.lower() not in self.exes]
        self.assertEqual(missing, [])

    def test_launchers_are_not_games(self):
        self.assertEqual(sorted(NOT_GAMES & self.exes), [])

    def test_entries_are_well_formed(self):
        genres = self.games["genres"]
        for g in self.games["games"]:
            with self.subTest(name=g.get("name")):
                self.assertTrue(g["exe"] and g["name"])
                self.assertIn(g["genre"], genres)
                self.assertTrue(g.get("appid") is None or isinstance(g["appid"], int))
                for e in g["exe"]:
                    self.assertEqual(e, e.lower())
                    self.assertTrue(e.endswith(".exe"))

    def test_one_exe_one_game(self):
        c = Counter(e for g in self.games["games"] for e in g["exe"])
        self.assertEqual([e for e, n in c.items() if n > 1], [])

    def test_one_game_one_entry(self):
        c = Counter(g["name"].lower() for g in self.games["games"])
        self.assertEqual([n for n, k in c.items() if k > 1], [])

    def test_second_exe_names_reach_the_same_game(self):
        from core import game_library as gl
        for exe, name in {"bg3_dx11.exe": "Baldur's Gate 3", "r5apex_dx12.exe": "Apex Legends",
                          "cities2.exe": "Cities: Skylines II", "cities.exe": "Cities: Skylines",
                          "tslgame.exe": "PUBG", "gta5_enhanced.exe": "GTA V"}.items():
            with self.subTest(exe=exe):
                self.assertEqual(gl.by_exe(exe)["name"], name)


class TestDefinitionsComeFromTheLibrary(unittest.TestCase):
    """The process tooltip knew 58 processes; the library knows 648."""

    def test_library_process_gets_a_real_definition(self):
        from core.process_definitions import get_process_definition
        d = get_process_definition("discord.exe")
        self.assertEqual(d["full_name"], "Discord")
        self.assertEqual(d["developer"], "Discord Inc.")
        self.assertIn("CPU", d["normal_behavior"])

    def test_every_library_process_has_one(self):
        from core.process_definitions import get_process_definition
        lib = _load("process_library.json")
        unknown = [k for k, v in lib.items() if isinstance(v, dict)
                   and get_process_definition(k)["full_name"] == "Unknown Process"]
        self.assertEqual(unknown, [])

    def test_written_definitions_still_win_and_unknown_stays_unknown(self):
        from core.process_definitions import get_process_definition, PROCESS_DEFINITIONS
        self.assertIs(get_process_definition("chrome.exe"), PROCESS_DEFINITIONS["chrome.exe"])
        self.assertEqual(get_process_definition("zzz_not_a_process.exe")["full_name"], "Unknown Process")
        self.assertEqual(get_process_definition(None)["full_name"], "Unknown Process")


if __name__ == "__main__":
    unittest.main()
