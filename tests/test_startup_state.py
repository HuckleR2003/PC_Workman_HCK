"""tests.test_startup_state (2026-12-18)

A program switched off at startup must not come back in an answer: the chat
counted the raw Run keys, where a switched off entry still sits.
"""
import os
import re
import unittest
from unittest import mock

from core import startup_state as st

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _e(name, exe, on=True, rec="keep", impact="low", hive="HKCU", **kw):
    return dict({"id": f"{hive}:{name.lower()}", "name": name, "exe": exe, "value": exe, "hive": hive,
                 "rec": rec, "impact": impact, "desc": "", "_enabled": on}, **kw)


ENTRIES = [
    _e("Opera GX Stable", "opera.exe", on=False, rec="delay", impact="medium"),
    _e("Opera GX Browser Assistant", "browser_assistant.exe", on=False, rec="disable"),
    _e("Discord", "update.exe", rec="disable", impact="high"),
    _e("OneDrive", "onedrive.exe", rec="delay", impact="medium"),
    _e("SecurityHealth", "securityhealthsystray.exe", hive="HKLM"),
]


def _say(intent, lang="pl", raw=""):
    from hck_gpt.intents.parser import ParseResult
    from hck_gpt.responses.builder import response_builder
    with mock.patch("ui.pages.startup_manager._read_startup_entries", lambda: [dict(e) for e in ENTRIES]):
        return "\n".join(getattr(response_builder, "_resp_" + intent)(ParseResult(intent, 1.0, raw_text=raw), lang))


class TestState(unittest.TestCase):

    def test_off_is_off(self):
        self.assertEqual([e["name"] for e in st.on(ENTRIES)], ["Discord", "OneDrive", "SecurityHealth"])
        self.assertEqual([e["name"] for e in st.worth_off(ENTRIES)], ["Discord", "OneDrive"])

    def test_exe_names_nothing(self):
        self.assertIsNone(st.find("wyłącz rdr2.exe", ENTRIES), "'exe' is in every entry")
        self.assertIsNone(st.find("wyłącz z autostartu", ENTRIES))
        from core import gpt_actions as ga
        self.assertIsNone(ga.find_startup("rdr2.exe", ENTRIES))

    def test_polish_endings(self):
        for q, name in (("wyłącz operę z autostartu", "Opera GX Stable"), ("wyłącz discorda", "Discord"),
                        ("wyłącz onedrive.exe", "OneDrive"), ("turn off opera browser assistant", "Opera GX Browser Assistant")):
            self.assertEqual((st.find(q, ENTRIES) or {}).get("name"), name, q)

    def test_names_without_codes(self):
        self.assertEqual(st.clean("MicrosoftEdgeAutoLaunch_6BE24301AD05CA3C4A62FD6F29F2087D"), "MicrosoftEdgeAutoLaunch")
        self.assertEqual(st.clean("OneDrive Startup Task-S-1-5-21-391238644-1-1001"), "OneDrive Startup Task")
        self.assertEqual(st.clean("NvNodeLauncher_{B2FE1952-0186-46C3-BAEC-A80AA35AC5B8}"), "NvNodeLauncher")
        self.assertEqual(st.clean("Discord"), "Discord")


class TestChat(unittest.TestCase):

    def test_no_answer_recommends_what_is_off(self):
        for intent in ("startup_check", "startup_slowdown", "startup_cleanup"):
            for lang in ("pl", "en"):
                text = _say(intent, lang)
                self.assertIn("Discord", text, (intent, lang))
                self.assertNotIn("Opera", text, (intent, lang))

    def test_counts_what_starts(self):
        self.assertIn("startują z Windows: 3 (wyłączone: 2)", _say("startup_check"))

    def test_program_that_does_not_start_with_windows(self):
        text = _say("startup_disable_ask", raw="wyłącz rdr2.exe")
        self.assertIn("nie startuje z Windows", text)
        self.assertNotIn("§CARD", text)

    def test_one_reader(self):
        """Nobody else reads the raw Run keys: the raw key does not know what is off."""
        allowed = {"core/autostart.py", "core/startup_watcher.py", "ui/pages/startup_manager.py"}
        found = set()
        for top in ("core", "hck_gpt", "ui", "hck_stats_engine"):
            for base, _d, files in os.walk(os.path.join(_ROOT, top)):
                for f in files:
                    if f.endswith(".py"):
                        p = os.path.join(base, f)
                        with open(p, encoding="utf-8") as fh:
                            if re.search(r"CurrentVersion\\{1,2}Run\b", fh.read()):
                                found.add(os.path.relpath(p, _ROOT).replace("\\", "/"))
        self.assertEqual(found - allowed, set())

    def test_questions_find_the_answer(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        for q, want in (("co zwalnia uruchamianie komputera", "startup_slowdown"),
                        ("wyłącz onedrive z autostartu", "startup_disable_ask"),
                        ("which game pushes my hardware the hardest", "game_hardware_stress"),
                        ("która gra najbardziej męczy sprzęt", "game_hardware_stress")):
            self.assertEqual(p.parse(q).intent, want, q)


class TestReader(unittest.TestCase):

    def test_startup_folder_has_its_flag(self):
        import tempfile
        from ui.pages import startup_manager as sm
        tmp = tempfile.mkdtemp()
        folder = os.path.join(tmp, "Microsoft", "Windows", "Start Menu", "Programs", "Startup")
        os.makedirs(folder)
        for f in ("Macro.lnk", "run.cmd", "desktop.ini"):
            open(os.path.join(folder, f), "w").close()
        flags = {"STARTUP_USER": {"macro.lnk": False}}
        with mock.patch.dict(os.environ, {"APPDATA": tmp, "ALLUSERSPROFILE": tmp + "x"}), \
                mock.patch.object(sm, "_REG_PATHS", []), mock.patch.object(sm, "_tasks", list), \
                mock.patch.object(sm, "_read_uwp_startup", list), \
                mock.patch.object(sm, "_read_startup_approved", lambda h: flags.get(h, {})):
            got = {e["name"]: e for e in sm._read_startup_entries()}
        self.assertEqual(set(got), {"Macro", "run"})
        self.assertFalse(got["Macro"]["_enabled"])
        self.assertTrue(got["run"]["_enabled"])
        self.assertEqual(sm._approved_name(got["Macro"]), "Macro.lnk")

    def test_tasks_are_read_once_and_again_after_a_change(self):
        from ui.pages import startup_manager as sm
        n = []
        with mock.patch.object(sm, "_read_scheduled_tasks", lambda: n.append(1) or [{"id": "TASK:x"}]):
            sm._forget_tasks()
            sm._tasks()
            sm._tasks()
            self.assertEqual(len(n), 1)
            sm._forget_tasks()
            sm._tasks()
            self.assertEqual(len(n), 2)
        sm._forget_tasks()


class TestGames(unittest.TestCase):

    def test_hardest_first(self):
        from core import learned_profile as lp
        rows = [{"name": "a", "gpu": 60, "cpu": 20, "measured": 99}, {"name": "b", "gpu": 95, "cpu": 30, "measured": 40},
                {"name": "c", "gpu": 99, "cpu": 99, "measured": 2}, {"name": "d", "gpu": None, "cpu": 80, "measured": 50}]
        self.assertEqual([g["name"] for g in lp.hardest(rows)], ["b", "d", "a"])

    def test_what_was_measured_in_the_game_wins(self):
        import sqlite3
        import time
        from core import learned_profile as lp
        now = time.time()
        con = sqlite3.connect(":memory:")
        con.execute("CREATE TABLE events (timestamp, resolved_at, process_name, event_type)")
        con.execute("CREATE TABLE minute_stats (timestamp, ram_avg, ram_max, gpu_avg, cpu_avg, gpu_temp)")
        con.execute("INSERT INTO events VALUES (?,?,?,'game_session')", (now - 600, now, "thegame"))
        con.executemany("INSERT INTO minute_stats VALUES (?,90,95,60,20,60)", [(now - 60 * i,) for i in range(1, 10)])
        with mock.patch("core.game_verdict.last", lambda n=10: []):
            self.assertEqual(lp.games(con, now=now, known=set())[0]["held_back"], "ram")
        rows = [{"game": "thegame", "end": now - 5, "verdict": {"kind": "free"}},
                {"game": "thegame", "end": now - 500, "verdict": {"kind": "gpu"}}]
        with mock.patch("core.game_verdict.last", lambda n=10: rows):
            g = lp.games(con, now=now, known=set())[0]
        self.assertEqual((g["held_back"], g["held_from"]), ("none", "play"))


if __name__ == "__main__":
    unittest.main()
