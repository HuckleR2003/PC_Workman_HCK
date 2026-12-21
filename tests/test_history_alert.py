"""tests.test_history_alert (2026-12-07): "warmer than usual" from the
DeepMonitor history (core/history_alert.py).

Every test builds its own small deepmonitor_snapshots table in a temporary
folder: the real history is never read. The proactive note writes its
"already said today" mark to a temporary file and sends nothing (the
dispatcher is replaced)."""
import gc
import json
import os
import sqlite3
import tempfile
import unittest
from unittest import mock

from core import history_alert as ha

NOW = 1_800_000_000.0


def _db(rows):
    path = os.path.join(tempfile.mkdtemp(), "hck_stats.db")
    conn = sqlite3.connect(path)
    conn.execute("CREATE TABLE deepmonitor_snapshots (ts REAL, cpu_temp REAL, cpu_load REAL, "
                 "gpu_temp REAL, gpu_load REAL, mb_temp_vrm REAL, mb_temp_sys REAL, disk_json TEXT)")
    conn.executemany("INSERT INTO deepmonitor_snapshots VALUES (?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    conn.close()
    return path


def _history(gpu_usual=65.0, gpu_recent=77.0, gpu_load=85.0, recent_load=None,
             disk_usual=35.0, disk_recent=36.0):
    """14 days of 'usual' every 30 min and the last day every 5 min."""
    rows = []
    recent_load = gpu_load if recent_load is None else recent_load
    t = NOW - ha.RECENT_S - 13 * 86400
    while t < NOW - ha.RECENT_S:
        rows.append((t, 50.0, 10.0, gpu_usual, gpu_load, None, None,
                     json.dumps({"C:\\": {"pct": 50, "temp": disk_usual}})))
        t += 1800
    t = NOW - ha.RECENT_S + 60
    while t < NOW:
        rows.append((t, 50.0, 10.0, gpu_recent, recent_load, None, None,
                     json.dumps({"C:\\": {"pct": 50, "temp": disk_recent}})))
        t += 300
    return rows


class TestDrift(unittest.TestCase):

    def test_warmer_at_the_same_load_is_found(self):
        res = ha.drift(_db(_history()), now=NOW)
        self.assertEqual(len(res["findings"]), 1)
        f = res["findings"][0]
        self.assertEqual((f["key"], f["band"], f["iid"]), ("gpu_temp", "heavy", "gpu_t_core"))
        self.assertAlmostEqual(f["delta"], 12.0)

    def test_a_different_load_is_not_compared(self):
        # usual is gaming, the last day was a quiet desktop: nothing to compare
        res = ha.drift(_db(_history(gpu_recent=40.0, recent_load=5.0)), now=NOW)
        self.assertEqual(res["findings"], [])
        self.assertFalse(any(c["key"] == "gpu_temp" for c in res["compared"]))

    def test_small_difference_is_quiet_but_compared(self):
        res = ha.drift(_db(_history(gpu_recent=68.0)), now=NOW)
        self.assertEqual(res["findings"], [])
        gpu = [c for c in res["compared"] if c["key"] == "gpu_temp"]
        self.assertEqual(gpu[0]["delta"], 3.0)

    def test_drive_temperature(self):
        res = ha.drift(_db(_history(gpu_recent=65.0, disk_recent=47.0)), now=NOW)
        self.assertEqual([f["key"] for f in res["findings"]], ["disk:C:"])
        self.assertEqual(res["findings"][0]["drive"], "C:")
        self.assertIn("Dysk C:", ha.message(res["findings"][0], "pl"))

    def test_too_little_history(self):
        rows = [r for r in _history() if r[0] >= NOW - ha.RECENT_S - 3600]
        self.assertEqual(ha.drift(_db(rows), now=NOW)["findings"], [])

    def test_missing_db_and_bad_readings(self):
        self.assertEqual(ha.drift(os.path.join(tempfile.mkdtemp(), "none.db"), now=NOW),
                         {"findings": [], "compared": []})
        res = ha.drift(_db(_history(gpu_usual=0.0, gpu_recent=0.0)), now=NOW)
        self.assertFalse(any(c["key"] == "gpu_temp" for c in res["compared"]))

    def test_message_grammar(self):
        f = {"key": "gpu_temp", "band": "heavy", "delta": 12.0, "recent": 77.0, "usual": 65.0}
        self.assertIn("cieplejsza", ha.message(f, "pl"))
        self.assertIn("pod dużym obciążeniem 77 °C zamiast 65 °C", ha.message(f, "pl"))
        self.assertIn("warmer than usual", ha.message(f, "en"))
        f["key"] = "cpu_temp"
        self.assertIn("Procesor od doby jest o 12 °C cieplejszy", ha.message(f, "pl"))
        self.assertEqual(ha.short(f, "en"), "CPU: +12 °C above usual under heavy load")


class TestProactiveNote(unittest.TestCase):

    def setUp(self):
        from hck_gpt.memory.proactive_monitor import ProactiveMonitor
        self.pm = ProactiveMonitor()
        self.pm._lang = "pl"
        self.notes = os.path.join(tempfile.mkdtemp(), "history_trend_notes.json")
        self.sent = []
        db = _db(_history())
        for target, kw in ((self.pm, dict(_trend_path=lambda: self.notes,
                                          _is_user_active=lambda: False,
                                          _dispatch_candidate=lambda e, m, d: self.sent.append((e, m)) or True)),):
            for k, v in kw.items():
                p = mock.patch.object(target, k, v)
                p.start()
                self.addCleanup(p.stop)
        orig = ha.drift
        p = mock.patch.object(ha, "drift", lambda db_path=None, now=None: orig(db, now=NOW))
        p.start()
        self.addCleanup(p.stop)

    def test_once_a_day_per_part(self):
        self.assertTrue(self.pm._maybe_temp_drift())
        self.assertEqual(self.sent[0][0], "temp_drift")
        self.assertIn("Karta graficzna od doby jest o 12 °C cieplejsza", self.sent[0][1])
        self.assertIn("[-> DeepMonitor]", self.sent[0][1])
        self.assertFalse(self.pm._maybe_temp_drift())
        self.assertEqual(len(self.sent), 1)

    def test_not_while_chatting(self):
        with mock.patch.object(self.pm, "_is_user_active", lambda: True):
            self.assertFalse(self.pm._maybe_temp_drift())
        self.assertEqual(self.sent, [])


class TestChatAnswer(unittest.TestCase):

    def setUp(self):
        from hck_gpt.intents.parser import IntentParser
        from hck_gpt.responses.builder import ResponseBuilder
        self.p, self.b = IntentParser(), ResponseBuilder()

    def _answer(self, res, lang="pl"):
        with mock.patch.object(ha, "drift", lambda db_path=None, now=None: res):
            return "\n".join(self.b._resp_temp_drift(self.p.parse("x"), lang))

    def test_routing(self):
        for q in ("czy komputer grzeje się bardziej niż zwykle", "karta jest cieplejsza niż kiedyś?",
                  "is my pc running hotter than usual"):
            self.assertEqual(self.p.parse(q).intent, "temp_drift", q)
        self.assertEqual(self.p.parse("temperatura dysku").intent, "part_temp")

    def test_answers(self):
        res = ha.drift(_db(_history()), now=NOW)
        self.assertIn("12 °C cieplejsza", self._answer(res))
        quiet = ha.drift(_db(_history(gpu_recent=68.0)), now=NOW)
        txt = self._answer(quiet, "en")
        self.assertIn("No: nothing runs warmer", txt)
        self.assertIn("GPU under heavy load: 68 °C, usually 65 °C", txt)
        self.assertIn("I cannot compare yet", self._answer({"findings": [], "compared": []}, "en"))


class TestDeepMonitorStrip(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.root = tk.Tk()
            cls.root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        gc.collect()   # free Tk cycles HERE, not later in another thread (Tcl_AsyncDelete)

    def test_shown_and_hidden(self):
        import ui.components.pro_info_table as pit
        prefs = os.path.join(tempfile.mkdtemp(), "user_prefs.json")
        with mock.patch.object(pit, "PREFS_PATH", prefs):
            t = pit.DeepMonitorTable(self.root)
            t._paused = True
            self.addCleanup(gc.collect)
            self.addCleanup(t.destroy)
            f = ha.drift(_db(_history()), now=NOW)["findings"]
            t._show_drift(f)
            t.update_idletasks()
            self.assertTrue(t._drift_strip.winfo_manager())
            self.assertIn("+12 °C", t._drift_strip.cget("text"))
            with mock.patch.object(t, "_open_graph") as og, mock.patch.object(t, "_set_period"):
                t._open_drift()
            self.assertIn("Najczęściej" if pit._lang() == "pl" else "Most often",
                          t._drift_strip.cget("text"))
            og.assert_called_once_with("gpu_t_core")
            full = t._drift_strip.cget("text")
            t._show_drift(f)                      # the 7-day reload after the click
            self.assertEqual(t._drift_strip.cget("text"), full)
            t._show_drift([])
            t.update_idletasks()
            self.assertEqual(t._drift_strip.winfo_manager(), "")


if __name__ == "__main__":
    unittest.main()
