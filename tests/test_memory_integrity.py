"""tests.test_memory_integrity (2026-12-05)

The November 2026 Windows 11 update turns Memory Integrity (HVCI) on by
itself on eligible PCs; reviews measure up to ~5-10% FPS and worse 1% lows.
PC Workman records the change with the other system changes and compares
the FPS of this PC's own games before and after it.
"""
import json
import os
import tempfile
import time
import unittest


class TestFpsRecordAndCompare(unittest.TestCase):

    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(prefix="pcw_hvci_"), "game_fps.jsonl")

    def test_short_or_unmeasured_sessions_are_not_kept(self):
        from core.memory_integrity import record_session, sessions
        self.assertFalse(record_session("RimWorld", time.time(), 120, 60, path=self.path))
        self.assertFalse(record_session("RimWorld", time.time(), 3600, None, path=self.path))
        self.assertTrue(record_session("RimWorld", time.time(), 3600, 60, 45, 30, path=self.path))
        rows = sessions(self.path)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["low1"], 45.0)
        self.assertIn(rows[0]["hvci"], ("on", "off"))

    def test_before_and_after_per_game(self):
        from core.memory_integrity import before_after, describe_games
        t = 1_800_000_000.0
        rows = [
            {"ts": t - 5 * 86400, "game": "RimWorld", "s": 3600, "fps": 60, "low1": 45},
            {"ts": t - 2 * 86400, "game": "RimWorld", "s": 3600, "fps": 62, "low1": 47},
            {"ts": t + 1 * 86400, "game": "RimWorld", "s": 7200, "fps": 56, "low1": 40},
            {"ts": t + 2 * 86400, "game": "Stardew Valley", "s": 1800, "fps": 144, "low1": 120},
            {"ts": t - 90 * 86400, "game": "BeamNG.drive", "s": 1800, "fps": 50, "low1": 30},
        ]
        games = before_after(t, rows)
        self.assertEqual([g["game"] for g in games], ["RimWorld"], "only games seen on both sides, within 30 days")
        g = games[0]
        self.assertEqual(g["fps"], (61.0, 56.0))
        self.assertEqual(g["sessions"], (2, 1))
        self.assertAlmostEqual(g["fps_pct"], -8.2)
        self.assertAlmostEqual(g["low1_pct"], -13.0)
        line = describe_games(games, "pl")[0]
        self.assertIn("RimWorld: 61 → 56 FPS (-8%)", line)
        self.assertIn("1% low 46 → 40 (-13%)", line)


class TestSystemChange(unittest.TestCase):

    def test_detected_with_the_other_changes(self):
        from core.system_changes import detect, describe
        old = {"windows": "25H2 (26200.7019)", "gpu_driver": "X 1", "memory_integrity": "off"}
        new = dict(old, memory_integrity="on")
        self.assertEqual(detect(old, new), [("memory_integrity", "off", "on")])
        self.assertEqual(describe("memory_integrity", "off", "on", "en"), "Memory Integrity: off → on")
        self.assertEqual(describe("memory_integrity", "off", "on", "pl"),
                         "Integralność pamięci: wyłączona → włączona")

    def test_no_event_from_an_older_state_file(self):
        from core.system_changes import detect
        self.assertEqual(detect({"windows": "a", "gpu_driver": "b"},
                                {"windows": "a", "gpu_driver": "b", "memory_integrity": "on"}), [])

    def test_state_is_on_or_off(self):
        from core.memory_integrity import state
        self.assertIn(state(), ("on", "off"))

    def test_activity_memory_label_in_polish(self):
        from ui.pages import activity_memory as am
        from utils import i18n
        old = i18n.get_lang()
        try:
            i18n.set_lang("pl")
            txt = am._sys_change_text({"process_name": "memory_integrity",
                                       "description": "Memory Integrity: off → on"})
        finally:
            i18n.set_lang(old)
        self.assertEqual(txt, "Integralność pamięci: wyłączona → włączona")


class TestHckGpt(unittest.TestCase):

    def test_questions_reach_the_answer(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        for q in ("czy wyłączyć integralność pamięci", "co to jest izolacja rdzenia",
                  "memory integrity fps", "is hvci killing my fps", "czy vbs obniża fps w grach",
                  "core isolation off"):
            with self.subTest(q=q):
                self.assertEqual(p.parse(q).intent, "memory_integrity")
        self.assertNotEqual(p.parse("fps spadły po aktualizacji sterownika").intent, "memory_integrity")

    def test_answer_in_both_languages_and_it_changes_nothing(self):
        from hck_gpt.responses.builder import ResponseBuilder
        from hck_gpt.intents.parser import ParseResult
        b = ResponseBuilder()
        for lang in ("pl", "en"):
            out = b._resp_memory_integrity(ParseResult("memory_integrity", 1.0, raw_text="hvci"), lang)
            text = "\n".join(out)
            self.assertTrue(out[0].startswith(b.PREFIX))
            self.assertNotIn("—", text)
            self.assertIn("Nie zmieniam" if lang == "pl" else "I do not change", text)


class TestProactiveNote(unittest.TestCase):

    def setUp(self):
        self._old = os.environ.get("PCW_LOG_DIR")
        self.dir = tempfile.mkdtemp(prefix="pcw_hvci_note_")
        os.environ["PCW_LOG_DIR"] = self.dir
        from hck_gpt.memory.proactive_monitor import ProactiveMonitor
        self.m = ProactiveMonitor()
        self.sent = []
        self.m._push_fn = self.sent.append
        self.m._app_settings = lambda: {}
        self.m._is_user_active = lambda: False
        self.m.proactive_mode = lambda: "balanced"
        self.m._trend_path = lambda: os.path.join(self.dir, "trend.json")
        self.m._lang = "pl"

    def tearDown(self):
        if self._old is None:
            os.environ.pop("PCW_LOG_DIR", None)
        else:
            os.environ["PCW_LOG_DIR"] = self._old

    def test_once_on_the_change_then_once_with_the_games(self):
        import core.memory_integrity as mi
        ch = {"ts": 1_800_000_000.0, "what": "memory_integrity", "before": "off", "after": "on"}
        games = [{"game": "RimWorld", "sessions": (2, 1), "fps": (61.0, 56.0), "fps_pct": -8.2,
                  "low1": (46.0, 40.0), "low1_pct": -13.0, "minutes": 240}]
        old_lc, old_rep = mi.last_change, mi.report
        mi.last_change = lambda: ch
        mi.report = lambda now=None: {"state": "on", "change": ch, "games": []}
        try:
            self.m._maybe_memory_integrity_note()
            self.m._maybe_memory_integrity_note()
            self.assertEqual(len(self.sent), 1)
            self.assertIn("Integralność pamięci", self.sent[0])
            self.m._last_signature.clear()
            mi.report = lambda now=None: {"state": "on", "change": ch, "games": games}
            self.m._maybe_memory_integrity_note()
            self.m._maybe_memory_integrity_note()
        finally:
            mi.last_change, mi.report = old_lc, old_rep
        self.assertEqual(len(self.sent), 2)
        self.assertIn("RimWorld: 61 → 56 FPS (-8%)", self.sent[1])


if __name__ == "__main__":
    unittest.main()
