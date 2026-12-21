"""tests.test_time_travel (2026-12-06, 2.0.0 DeepMonitor time travel)."""
import json
import os
import sqlite3
import tempfile
import time
import unittest


def _db(rows):
    path = os.path.join(tempfile.mkdtemp(), "hck_stats.db")
    c = sqlite3.connect(path)
    c.execute("""CREATE TABLE deepmonitor_snapshots (id INTEGER PRIMARY KEY, ts REAL, date_str TEXT,
                 cpu_load REAL, cpu_temp REAL, gpu_temp REAL, cpu_power REAL,
                 mb_volt_12v REAL, disk_json TEXT)""")
    for r in rows:
        c.execute("INSERT INTO deepmonitor_snapshots (ts, date_str, cpu_load, cpu_temp, gpu_temp, "
                  "cpu_power, mb_volt_12v, disk_json) VALUES (?,?,?,?,?,?,?,?)", r)
    c.commit()
    c.close()
    return path


NOW = time.mktime((2026, 12, 6, 20, 0, 0, 0, 0, -1))
DAY = 86400


class TestPeriods(unittest.TestCase):

    def setUp(self):
        disk = json.dumps({"C:\\": {"pct": 86.0, "free_gb": 42.8}})
        self.path = _db([
            (NOW - 40 * DAY, "", 10, 50, 40, 20, 12.1, disk),   # only in "all"
            (NOW - 5 * DAY, "", 20, 60, 70, 25, 12.0, disk),    # 7d, month, all
            (NOW - 2 * DAY, "", 30, -1, 55, 30, 12.2, disk),    # 3d up; cpu_temp -1 = no reading
            (NOW - 3600, "", 90, 80, 65, 60, 11.9, json.dumps({"C:\\": {"pct": 90.0, "free_gb": 30.0}})),
        ])

    def _s(self, period):
        from core.time_travel import stats
        return stats(period, db_path=self.path, now=NOW)

    def test_each_period_reads_its_own_rows(self):
        self.assertEqual(self._s("today")["samples"], 1)
        self.assertEqual(self._s("3d")["samples"], 2)
        self.assertEqual(self._s("7d")["samples"], 3)
        self.assertEqual(self._s("month")["samples"], 3)
        self.assertEqual(self._s("all")["samples"], 4)

    def test_min_max_avg_and_when(self):
        c = self._s("7d")["cols"]["gpu_temp"]
        self.assertEqual((c["min"], c["max"]), (55, 70))
        self.assertAlmostEqual(c["avg"], (70 + 55 + 65) / 3)
        self.assertEqual(c["max_ts"], NOW - 5 * DAY)

    def test_no_reading_is_not_a_minimum(self):
        c = self._s("3d")["cols"]["cpu_temp"]
        self.assertEqual(c["min"], 80)            # the -1 row is skipped
        self.assertEqual(c["n"], 1)

    def test_disks_by_mount(self):
        d = self._s("all")["disks"]["C:\\"]
        self.assertEqual(d["pct"]["max"], 90.0)
        self.assertEqual(d["free_gb"]["min"], 30.0)

    def test_first_day_is_said(self):
        from core.time_travel import first_day_text
        self.assertTrue(first_day_text(self._s("all"), "pl").startswith("od "))
        self.assertTrue(first_day_text(self._s("all"), "en").startswith("since "))

    def test_missing_db_is_empty_not_an_error(self):
        from core.time_travel import stats
        self.assertEqual(stats("7d", db_path="C:/nope/none.db"), {})

    def test_live_extremes_are_merged(self):
        from core.time_travel import merge_live
        self.assertEqual(merge_live({"min": 40, "max": 70}, 38, 69), (38, 70))
        self.assertEqual(merge_live(None, 38, 69), (38, 69))
        self.assertEqual(merge_live({"min": 40, "max": 70}, None, None), (40, 70))


if __name__ == "__main__":
    unittest.main()
