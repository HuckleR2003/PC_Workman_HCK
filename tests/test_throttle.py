"""tests.test_throttle (2026-12-07): WHY a clock is held back.

core/throttle.py reads the reason (nvidia-smi's bitmask for the GPU, the
Windows "% Performance Limit" counter for the CPU), live_sensors counts the
seconds, the history keeps them, DeepMonitor and hck_GPT show them.
Temporary databases and a restored live_sensors: nothing real changes."""
import gc
import json
import os
import sqlite3
import tempfile
import time
import unittest

NOW = time.time()


class TestReasons(unittest.TestCase):

    def test_gpu_bitmask(self):
        from core.throttle import gpu_reasons
        self.assertEqual(gpu_reasons(0x1, 90), [])              # idle: saving power
        self.assertEqual(gpu_reasons(0x4, 95), ["power"])
        self.assertEqual(gpu_reasons(0x44, 95), ["power", "thermal"])
        self.assertEqual(gpu_reasons(0x20 | 0x40, 95), ["thermal"])
        self.assertEqual(gpu_reasons(0x80, 95), ["brake"])
        self.assertEqual(gpu_reasons(0x4, 10), [])               # light load
        self.assertEqual(gpu_reasons(None, 95), [])

    def test_cpu_counter(self):
        from core.throttle import cpu_reasons
        self.assertEqual(cpu_reasons(100.0, 90, 60, "sensor"), [])   # 100 = nothing holds it
        self.assertEqual(cpu_reasons(70.0, 90, 95, "sensor"), ["thermal"])
        self.assertEqual(cpu_reasons(70.0, 90, 95, "est"), ["power"])  # an estimate is not a reason
        self.assertEqual(cpu_reasons(70.0, 90, 60, "sensor", on_battery=True), ["power", "battery"])
        self.assertEqual(cpu_reasons(70.0, 5, 95, "sensor"), [])      # idle
        self.assertEqual(cpu_reasons(-1, 90), [])

    def test_texts(self):
        from core.throttle import now_text, advice, duration_text
        self.assertEqual(now_text([], "pl"), "brak")
        self.assertEqual(now_text(["power", "thermal"], "en"), "power limit, temperature")
        self.assertIn("kurz", advice("cpu", ["thermal"], "pl"))
        self.assertIn("harmless", advice("gpu", ["power"], "en"))
        self.assertEqual(advice("cpu", [], "pl"), "")
        self.assertEqual(duration_text(7800, "pl"), "2 h 10 min")

    def test_smi_mask(self):
        from core.live_collector import _smi_mask
        self.assertEqual(_smi_mask("0x0000000000000004"), 4)
        self.assertIsNone(_smi_mask("[N/A]"))


class _Live(unittest.TestCase):

    def setUp(self):
        from hck_gpt.data import live_sensors as ls
        self.ls = ls
        self._live = dict(ls.LIVE)
        ls.take_peaks()

    def tearDown(self):
        self.ls.LIVE.clear()
        self.ls.LIVE.update(self._live)
        self.ls.take_peaks()


class TestCounting(_Live):

    def test_seconds_per_reason(self):
        for _ in range(3):
            self.ls.update({"cpu_limit": [], "gpu_limit": ["power"]})
            time.sleep(0.1)
        lim = self.ls.take_peaks()["limits"]
        self.assertIn("gpu_power", lim)
        self.assertNotIn("cpu_power", lim)
        self.assertGreater(lim["gpu_power"][0], 0)
        self.assertNotIn("limits", self.ls.take_peaks())


def _db(rows):
    path = os.path.join(tempfile.mkdtemp(), "hck_stats.db")
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE deepmonitor_snapshots (id INTEGER PRIMARY KEY, ts REAL, date_str TEXT, "
              "gpu_temp REAL, peaks_json TEXT)")
    for r in rows:
        c.execute("INSERT INTO deepmonitor_snapshots (ts, date_str, gpu_temp, peaks_json) VALUES (?,?,?,?)", r)
    c.commit()
    c.close()
    return path


LAST = NOW - 3600


class _Hist(_Live):

    def setUp(self):
        super().setUp()
        import core.time_travel as tt
        self.path = _db([
            (NOW - 7200, "", 70, json.dumps({"limits": {"gpu_power": [240, NOW - 7000]}})),
            (NOW - 3700, "", 84, json.dumps({"gpu_temp": [70, 88, 0, 0],
                                             "limits": {"gpu_power": [120, NOW - 3650],
                                                        "gpu_thermal": [30, LAST],
                                                        "cpu_power": [9999, 0]}})),  # impossible: skipped
            (NOW - 600, "", 60, json.dumps({"gpu_temp": [55, 61, 0, 0]})),
        ])
        self._orig = tt._db_path
        tt._db_path = lambda: self.path

    def tearDown(self):
        import core.time_travel as tt
        tt._db_path = self._orig
        super().tearDown()


class TestHistory(_Hist):

    def test_period_totals(self):
        from core.time_travel import stats
        lim = stats("all")["limits"]
        self.assertEqual(lim["gpu_power"]["secs"], 360)
        self.assertEqual(lim["gpu_thermal"]["last_ts"], LAST)
        self.assertNotIn("cpu_power", lim)


class TestAnswer(_Hist):

    def _ask(self, lang="pl"):
        from hck_gpt.intents.parser import ParseResult
        from hck_gpt.responses.builder import ResponseBuilder
        return "\n".join(ResponseBuilder()._resp_throttle_check(
            ParseResult(intent="throttle_check", confidence=1.0, raw_text="czy karta się dławi"), lang))

    def test_reasons_now_and_week(self):
        self.ls.update({"cpu_limit_pct": 100.0, "cpu_limit": [],
                        "gpu_limit_known": True, "gpu_limit": ["thermal"]})
        out = self._ask()
        self.assertIn("coś teraz ogranicza", out)
        self.assertIn("GPU: temperatura", out)
        self.assertIn("limit mocy 6 min", out)
        self.assertIn("CPU: brak", out)
        self.assertIn("kurz", out)
        self.assertIn("[-> Overclock]", out)

    def test_nothing_known_keeps_the_old_answer(self):
        self.ls.update({"cpu_limit_pct": -1.0, "gpu_limit_known": False})
        out = self._ask("en")
        self.assertNotIn("Clock limited by", out)


class TestWindow(_Hist):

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

    def test_rows_and_message(self):
        import ui.components.pro_info_table as pit
        orig = pit.PREFS_PATH
        pit.PREFS_PATH = os.path.join(tempfile.mkdtemp(), "user_prefs.json")
        self.addCleanup(setattr, pit, "PREFS_PATH", orig)
        t = pit.DeepMonitorTable(self.root)
        t._paused = True
        self.addCleanup(gc.collect)       # runs last: after destroy, on the main thread
        self.addCleanup(t.destroy)
        t._set_period("all")
        for _ in range(100):
            self.root.update()
            if t._hist:
                break
            time.sleep(0.02)
        self.ls.update({"cpu_limit_pct": 100.0, "cpu_limit": [], "gpu_clk_gr": 1905.0,
                        "gpu_limit_known": True, "gpu_limit": ["power"]})
        t._upd_throttle()
        from core.throttle import now_text, label, duration_text
        lang = pit._lang()
        self.assertEqual(t._tree.item("gpu_thr", "values")[0], now_text(["power"], lang))
        self.assertIn("warm", t._tree.item("gpu_thr", "tags"))
        self.assertIn("6 min", t._tree.item("gpu_thr", "text"))      # 240 s + 120 s in the period
        self.assertEqual(t._tree.item("cpu_thr", "values")[0], now_text([], lang))
        self.assertIn("1.905 GHz", t._tree.item("gpu_clk", "values")[0])
        t._open_graph("gpu_thr")
        msg = t._graph._msg
        self.assertIn(label("power", lang) + " 6 min", msg)
        self.assertIn(label("thermal", lang) + " 30 s", msg)


class TestStabilityCounter(unittest.TestCase):
    """Windows reads 100 when nothing limits the CPU: the stability test took
    that for a power limit on every run (fixed 2026-12-07)."""

    def _v(self, limit, mhz):
        from core import stability_test as st
        samples = [{"t": i, "phase": "cpu", "load": 100.0, "temp": 70.0, "temp_src": "sensor",
                    "mhz": m, "limit": limit, "power": -1.0} for i, m in enumerate(mhz)]
        return st.verdict({"cpu_sum": st.cpu_summary(samples)}, None, "en")

    def test_full_counter_is_not_a_limit(self):
        v = self._v(100.0, [4400] * 6)
        self.assertFalse(any("power limit" in x for x in v["lines"]))
        self.assertTrue(any("held its clock" in x for x in v["lines"]))

    def test_low_counter_is(self):
        v = self._v(70.0, [4400] * 6)
        self.assertTrue(any("power limit" in x for x in v["lines"]))


if __name__ == "__main__":
    unittest.main()
