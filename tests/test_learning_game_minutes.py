"""tests.test_learning_game_minutes - a minute of a detected game is learned as gaming (2026-11-28).

The learning check: "gaming" was GPU >= 60 % only, so 14 game sessions
held back by RAM gave 190 "gaming" minutes and the rest went to
light/medium. Now the start and end of a detected game mark a span, and
minutes inside it are gaming whatever the GPU load. Minutes learned before
stay where they were.
"""
import json
import os
import shutil
import sqlite3
import tempfile
import unittest
from unittest import mock

import core.thermal_baseline as tbm


def _seed(path, rows):
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE deepmonitor_snapshots "
                "(ts REAL, cpu_temp REAL, gpu_temp REAL, cpu_load REAL, gpu_load REAL)")
    for ts, gpu_l in rows:
        # a game held back by RAM: CPU 30 %, GPU low
        con.execute("INSERT INTO deepmonitor_snapshots VALUES (?,?,?,?,?)",
                    (ts, -1.0, 55.0, 30.0, gpu_l))
    con.commit()
    con.close()


class TestGameMinutes(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        for name, val in (("_DB_PATH", os.path.join(self.d, "db.sqlite")),
                          ("_PREFS_PATH", os.path.join(self.d, "tb.json"))):
            p = mock.patch.object(tbm, name, val)
            p.start()
            self.addCleanup(p.stop)

    def _gaming_n(self, tb):
        return tb.get_range("gaming", "gpu_temp").n

    def test_minutes_inside_a_game_are_gaming(self):
        _seed(tbm._DB_PATH, [(1000.0 + i * 60, 20.0) for i in range(30)])
        tb = tbm.ThermalBaseline()
        tb.note_game("start", now=1000.0 + 10 * 60)
        tb.note_game("end", now=1000.0 + 19 * 60)
        tb.rebuild(force=True)
        self.assertEqual(self._gaming_n(tb), 10)
        self.assertEqual(tb.get_range("light", "gpu_temp").n, 20)
        # learned spans are let go
        self.assertEqual(tb.game_spans(), [])

    def test_without_a_game_low_gpu_is_not_gaming(self):
        _seed(tbm._DB_PATH, [(1000.0 + i * 60, 20.0) for i in range(30)])
        tb = tbm.ThermalBaseline()
        tb.rebuild(force=True)
        self.assertEqual(self._gaming_n(tb), 0)

    def test_a_game_still_running_counts_until_now(self):
        _seed(tbm._DB_PATH, [(1000.0 + i * 60, 20.0) for i in range(30)])
        tb = tbm.ThermalBaseline()
        tb.note_game("start", now=1000.0 + 25 * 60)
        tb.rebuild(force=True)
        self.assertEqual(self._gaming_n(tb), 5)
        self.assertEqual(len(tb.game_spans()), 1, "still open, kept")

    def test_second_start_does_not_open_a_second_span(self):
        tb = tbm.ThermalBaseline()
        tb.note_game("start", now=100.0)
        tb.note_game("start", now=200.0)
        self.assertEqual(tb.game_spans(), [(100.0, None)])

    def test_open_span_from_a_crash_is_dropped_on_start(self):
        tb = tbm.ThermalBaseline()
        tb.note_game("start", now=100.0)
        tb.note_game("end", now=200.0)
        tb.note_game("start", now=300.0)
        again = tbm.ThermalBaseline()
        self.assertEqual(again.game_spans(), [(100.0, 200.0)])

    def test_minutes_learned_before_stay(self):
        _seed(tbm._DB_PATH, [(1000.0 + i * 60, 20.0) for i in range(10)])
        tb = tbm.ThermalBaseline()
        tb.rebuild(force=True)
        self.assertEqual(tb.get_range("light", "gpu_temp").n, 10)
        # a span over minutes already learned changes nothing
        tb.note_game("start", now=900.0)
        tb.note_game("end", now=5000.0)
        tb.rebuild(force=True)
        self.assertEqual((tb.get_range("light", "gpu_temp").n, self._gaming_n(tb)), (10, 0))

    def test_spans_are_saved(self):
        tb = tbm.ThermalBaseline()
        tb.note_game("start", now=100.0)
        tb.note_game("end", now=160.0)
        with open(tbm._PREFS_PATH, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["game_spans"], [[100.0, 160.0]])


class TestMonitorTellsTheLearning(unittest.TestCase):

    def test_start_and_end_reach_note_game(self):
        from hck_gpt.memory import proactive_monitor as pm
        mon = pm.ProactiveMonitor.__new__(pm.ProactiveMonitor)
        import threading
        mon._game_lock = threading.Lock()
        from hck_gpt.memory.game_session import GameSessionTracker
        mon._game_sessions = GameSessionTracker()
        mon._game_metrics = lambda: {}
        mon._maybe_game_recap = lambda s: None
        calls = []
        with mock.patch.object(tbm.thermal_baseline, "note_game", lambda e, now=None: calls.append(e)), \
             mock.patch("core.turbo_auto.on_game", lambda *a, **k: None), \
             mock.patch("core.frame_stats.frame_sampler", mock.Mock(stop=lambda: {})), \
             mock.patch("hck_gpt.memory.session_memory.session_memory.record_event", lambda *a, **k: None):
            mon.on_game_event("start", "hitman3.exe")
            mon.on_game_event("end", "hitman3.exe")
        self.assertEqual(calls, ["start", "end"])


if __name__ == "__main__":
    unittest.main()
