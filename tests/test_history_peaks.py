"""tests.test_history_peaks (2026-12-07): spikes between two history samples.

DeepMonitor's history keeps a sample every 5 minutes. Every 2-second update
of live_sensors now folds a running min/max, the writer stores it with the
sample (peaks_json), and Min / Max, the graph band, the CSV and hck_GPT use
it. The average stays the average of the samples.
Temporary databases only: nothing real is read or written."""
import csv
import json
import os
import sqlite3
import tempfile
import time
import unittest

NOW = time.time()
DAY = 86400


class TestLiveFold(unittest.TestCase):

    def setUp(self):
        from hck_gpt.data import live_sensors as ls
        self.ls = ls
        self._live = dict(ls.LIVE)
        ls.take_peaks()

    def tearDown(self):
        self.ls.LIVE.clear()
        self.ls.LIVE.update(self._live)
        self.ls.take_peaks()

    def test_min_max_since_last_take(self):
        for v in (60.0, 91.5, 58.0, 70.0):
            self.ls.update({"gpu_temp": v, "cpu_load": 0.0})
        p = self.ls.take_peaks()
        self.assertEqual(p["gpu_temp"][:2], [58.0, 91.5])
        self.assertEqual(p["cpu_load"][:2], [0.0, 0.0])       # 0 % is a real load
        self.assertLessEqual(p["gpu_temp"][3], time.time())  # when the max happened
        self.assertEqual(self.ls.take_peaks(), {})           # starts again

    def test_missing_and_estimated_values_stay_out(self):
        self.ls.update({"gpu_temp": -1.0, "mb_volt_12v": 0.0, "gpu_power": None})
        self.ls.update({"cpu_temp": 80.0, "cpu_temp_src": "est"})
        self.ls.update({"cpu_temp": 95.0, "cpu_temp_src": "flagged"})
        self.assertEqual(self.ls.take_peaks(), {})
        self.ls.update({"cpu_temp": 66.0, "cpu_temp_src": "sensor"})
        self.assertEqual(self.ls.take_peaks()["cpu_temp"][:2], [66.0, 66.0])


class TestWriter(unittest.TestCase):

    def test_old_table_migrated_and_peaks_saved(self):
        import hck_gpt.data.metrics_store as ms
        from hck_gpt.data import live_sensors as ls
        d = tempfile.mkdtemp()
        path = os.path.join(d, "hck_stats.db")
        old = ms._SCHEMA_SQL                    # the table as it was before 07.12
        old = old.replace("mb_source     TEXT DEFAULT '',", "mb_source     TEXT DEFAULT ''")
        old = chr(10).join(ln for ln in old.splitlines() if "peaks_json" not in ln)
        c = sqlite3.connect(path)
        c.executescript(old)
        self.assertNotIn("peaks_json", [r[1] for r in c.execute("PRAGMA table_info(deepmonitor_snapshots)")])
        c.close()
        orig_dir = ms._DATA_DIR
        ms._DATA_DIR = d
        live = dict(ls.LIVE)
        try:
            st = ms.MetricsStore()
            st._db_path = path
            self.assertTrue(st._ensure_table())
            ls.take_peaks()
            ls.update({"gpu_temp": 88.0})
            ls.update({"gpu_temp": 61.0})
            st._save_snapshot()
            st._save_snapshot()            # nothing new since: no peaks on this row
        finally:
            ms._DATA_DIR = orig_dir
            ls.LIVE.clear()
            ls.LIVE.update(live)
            ls.take_peaks()
        c = sqlite3.connect(path)
        rows = c.execute("SELECT peaks_json FROM deepmonitor_snapshots ORDER BY id").fetchall()
        c.close()
        self.assertEqual(json.loads(rows[0][0])["gpu_temp"][:2], [61.0, 88.0])
        self.assertIsNone(rows[1][0])


def _db(rows):
    path = os.path.join(tempfile.mkdtemp(), "hck_stats.db")
    c = sqlite3.connect(path)
    c.execute("""CREATE TABLE deepmonitor_snapshots (id INTEGER PRIMARY KEY, ts REAL, date_str TEXT,
                 gpu_temp REAL, mb_volt_12v REAL, peaks_json TEXT, disk_json TEXT)""")
    for r in rows:
        c.execute("INSERT INTO deepmonitor_snapshots (ts, date_str, gpu_temp, mb_volt_12v, "
                  "peaks_json, disk_json) VALUES (?,?,?,?,?,?)", r)
    c.commit()
    c.close()
    return path


SPIKE_TS = NOW - 2 * DAY - 120
DISK = json.dumps({"C:\\": {"pct": 50.0, "free_gb": 100.0}})


class _Hist(unittest.TestCase):

    def setUp(self):
        import core.time_travel as tt
        self.path = _db([
            (NOW - 5 * DAY, "", 50, 12.0, None, DISK),                            # older row, no peaks
            (NOW - 2 * DAY, "", 60, 12.1,
             json.dumps({"gpu_temp": [44, 93, SPIKE_TS - 30, SPIKE_TS],
                         "mb_volt_12v": [3.0, 12.2, 0, 0]}), DISK),               # 3.0 V = glitch
            (NOW - 1 * DAY, "", 55, 12.0, json.dumps({"gpu_temp": [52, 58, 0, 0]}), DISK),
        ])
        self._orig = tt._db_path
        tt._db_path = lambda: self.path

    def tearDown(self):
        import core.time_travel as tt
        tt._db_path = self._orig


class TestStats(_Hist):

    def test_spike_counts_in_min_max_not_in_average(self):
        from core.time_travel import stats
        st = stats("all")
        g = st["cols"]["gpu_temp"]
        self.assertEqual((g["min"], g["max"]), (44, 93))
        self.assertEqual(g["max_ts"], SPIKE_TS)
        self.assertAlmostEqual(g["avg"], (50 + 60 + 55) / 3)
        self.assertEqual(st["peak_rows"], 2)
        self.assertEqual(st["samples"], 3)
        self.assertEqual(st["disks"]["C:\\"]["pct"]["max"], 50.0)   # disk column still read

    def test_glitch_in_peaks_ignored(self):
        from core.time_travel import stats
        v = stats("all")["cols"]["mb_volt_12v"]
        self.assertEqual(v["min"], 12.0)

    def test_series_band_holds_the_spike(self):
        from core.time_travel import series
        pts = [p for p in series("gpu_temp", "all")["points"] if p]
        self.assertEqual(max(p[3] for p in pts), 93)
        self.assertEqual(min(p[2] for p in pts), 44)

    def test_csv_has_the_2s_columns(self):
        from core.time_travel import export_csv
        out = os.path.join(tempfile.mkdtemp(), "h.csv")
        self.assertEqual(export_csv("all", out), 3)
        with open(out, encoding="utf-8") as fh:
            rows = list(csv.reader(fh))
        self.assertIn("gpu_temp max 2s (C)", rows[0])
        i = rows[0].index("gpu_temp max 2s (C)")
        self.assertEqual([r[i] for r in rows[1:]], ["", "93.0", "58.0"])


class TestAnswerSays(_Hist):

    def _ask(self, q, lang="pl"):
        from hck_gpt.intents.parser import ParseResult
        from hck_gpt.responses.builder import ResponseBuilder
        return "\n".join(ResponseBuilder()._resp_sensor_history(
            ParseResult(intent="sensor_history", confidence=1.0, raw_text=q), lang))

    def test_mixed_history_is_explained(self):
        out = self._ask("Jak zmieniała się temperatura karty graficznej od początku historii?")
        self.assertIn("93,0 °C", out)
        self.assertIn("ostatnich 2 próbek", out)
        self.assertIn("co 2 s", out)

    def test_only_new_rows(self):
        out = self._ask("How did the GPU temperature change over the last 3 days?", "en")
        self.assertIn("include short spikes too", out)
        self.assertNotIn("may be missing", out)


if __name__ == "__main__":
    unittest.main()
