"""tests.test_health_one_score - Phase 1 of the next version (2026-11-28).

One health score with factors (core/health_score), RAM judged by how long
it was under pressure, snapshots kept inside PC Workman with a schedule and
after system changes (core/health_snapshots), the report built from them.
"""
import os
import time
import unittest


class TestMemoryPressure(unittest.TestCase):

    def _mem(self, data):
        from core.health_score import score
        return {p["key"]: p for p in score(data)["parts"]}["memory"]

    def test_marcins_pc_is_not_fine(self):
        """8 GB, 43% of the week above 75%, 2.3% above 90% (the copy of his
        data, 27.11): the pressure itself now shows."""
        m = self._mem({"findings": [{"sev": 1, "code": "ram_small", "data": {"gb": 8, "avg": 75}}],
                       "ram_pressure": {"minutes": 3285, "share": {75.0: 0.433, 90.0: 0.023}}})
        self.assertEqual(m["score"], 100 - 17 - 1 - 15)
        self.assertEqual(m["why"], "ram_pressure")
        keys = {f["key"]: f for f in m["factors"]}
        self.assertEqual(keys["ram_75"]["state"], "warn")
        self.assertEqual(keys["ram_size"]["value"], 8)

    def test_a_calm_pc_with_history(self):
        m = self._mem({"findings": [{"sev": 0, "code": "ram_ok", "data": {"gb": 32, "avg": 30}}],
                       "ram_pressure": {"minutes": 3000, "share": {75.0: 0.01, 90.0: 0.0}}})
        self.assertEqual(m["score"], 100)
        self.assertEqual(m["why"], "ram_ok")

    def test_too_little_history_keeps_the_old_rule(self):
        m = self._mem({"findings": [{"sev": 1, "code": "ram_small", "data": {"gb": 8, "avg": 80}}],
                       "ram_pressure": {"minutes": 30, "share": {75.0: 1.0, 90.0: 1.0}}})
        self.assertEqual(m["score"], 60)

    def test_every_part_has_factors_and_worst_come_first(self):
        from core.health_score import score, worst_factors
        s = score({"findings": [
            {"sev": 1, "code": "restarts", "data": {"restart": 3}},
            {"sev": 0, "code": "gpu_driver", "data": {"months": 30}},
            {"sev": 1, "code": "ram_small", "data": {"gb": 8, "avg": 75}}],
            "gaming": {"gpu_temp_max": 70}, "disks": [{"name": "C", "health": "Healthy"}],
            "ram_pressure": {"minutes": 500, "share": {75.0: 0.6, 90.0: 0.2}}})
        for p in s["parts"]:
            self.assertTrue(p["factors"], p["key"])
        w = worst_factors(s, 3)
        self.assertEqual(len(w), 3)
        self.assertLessEqual(w[0]["fill"], w[1]["fill"])
        self.assertNotEqual(w[0]["state"], "ok")


class TestShareAbove(unittest.TestCase):

    def test_counts_minutes(self):
        from hck_stats_engine.db_manager import db_manager
        from hck_stats_engine import history
        conn = db_manager.get_connection()
        t0 = 1_000_000_000.0           # 2001, far from any real data
        try:
            for i, ram in enumerate([50, 80, 80, 95]):
                conn.execute("INSERT INTO minute_stats (timestamp, cpu_avg, cpu_min, cpu_max, "
                             "ram_avg, ram_min, ram_max, gpu_avg, gpu_min, gpu_max, sample_count) "
                             "VALUES (?,1,1,1,?,?,?,0,0,0,60)", (t0 + i * 60, ram, ram, ram))
            conn.commit()
            r = history.share_above("ram", t0, t0 + 600, (75.0, 90.0))
            self.assertEqual(r["minutes"], 4)
            self.assertEqual(r["share"][75.0], 0.75)
            self.assertEqual(r["share"][90.0], 0.25)
        finally:
            conn.execute("DELETE FROM minute_stats WHERE timestamp < ?", (t0 + 3600,))
            conn.commit()


class TestSnapshots(unittest.TestCase):

    def setUp(self):
        from core import health_snapshots as hs
        self.hs = hs
        for p in (hs.history_path(), hs.schedule_path()):
            if os.path.exists(p):
                os.remove(p)

    def test_save_latest_and_trend(self):
        base = 1_800_000_000
        for i, t in enumerate((80, 76, 71)):
            self.hs.save({"total": t, "parts": [{"key": "memory", "score": t}]}, "auto",
                         now=base + i * 86400)
        self.assertEqual(self.hs.latest()["total"], 71)
        self.assertEqual(self.hs.latest()["reason"], "auto")
        tr = self.hs.trend(30, now=base + 3 * 86400)
        self.assertEqual((tr["first"], tr["last"], tr["delta"]), (80, 71, -9))

    def test_no_data_is_not_kept(self):
        self.hs.save({"total": None, "parts": []})
        self.assertIsNone(self.hs.latest())

    def test_schedule_round_trip_and_bounds(self):
        self.assertEqual(self.hs.get_schedule()["mode"], "off")
        self.hs.set_schedule("days", 14)
        self.assertEqual(self.hs.get_schedule(), {"mode": "days", "days": 14})
        self.hs.set_schedule("days", 9999)
        self.assertEqual(self.hs.get_schedule()["days"], 365)
        self.hs.set_schedule("nonsense")
        self.assertEqual(self.hs.get_schedule()["mode"], "off")

    def test_is_due(self):
        now = time.mktime((2026, 12, 1, 12, 0, 0, 0, 0, -1))
        d = self.hs.DAY
        self.assertFalse(self.hs.is_due({"mode": "off"}, None, now))
        self.assertTrue(self.hs.is_due({"mode": "days", "days": 7}, None, now))
        self.assertFalse(self.hs.is_due({"mode": "days", "days": 7}, now - 3 * d, now))
        self.assertTrue(self.hs.is_due({"mode": "days", "days": 7}, now - 7 * d, now))
        self.assertTrue(self.hs.is_due({"mode": "monthly"}, now - 2 * d, now))    # 29.11 -> 1.12
        self.assertFalse(self.hs.is_due({"mode": "monthly"}, now - 3600, now))

    def test_system_change_keeps_a_snapshot(self):
        from unittest import mock
        started = []

        class _T:
            def __init__(self, target=None, **k):
                started.append(target)

            def start(self):
                pass
        with mock.patch.object(self.hs.threading, "Thread", _T):
            self.hs.on_system_change([("gpu_driver", "32.0.1", "32.0.2")])
            self.hs.on_system_change([])
        self.assertEqual(len(started), 1)


class TestReport(unittest.TestCase):

    def test_report_has_factors_and_names_the_snapshot_kind(self):
        from ui.pages.health_report import build_report
        from core.health_score import score
        scored = score({"findings": [{"sev": 1, "code": "ram_small", "data": {"gb": 8, "avg": 75}}],
                        "ram_pressure": {"minutes": 3285, "share": {75.0: 0.433, 90.0: 0.023}}})
        prev = {"ts": 1_800_000_000, "total": 90, "parts": {"memory": 90}, "reason": "auto"}
        r = build_report(scored, [], prev, "pl")
        self.assertTrue(r["factors"])
        self.assertIn("Czas z RAM powyżej 75%", [f["label"] for f in r["factors"]])
        self.assertIn("migawka automatyczna", r["changes"][0])

    def test_quick_save_keeps_a_snapshot_without_a_file(self):
        from core import health_snapshots as hs
        from ui.pages.health_report import build_report, remember
        if os.path.exists(hs.history_path()):
            os.remove(hs.history_path())
        r = build_report({"total": 77, "parts": [{"key": "temps", "score": 77, "why": ""}]},
                         [], None, "en")
        remember(r, "manual")
        self.assertEqual(hs.latest()["total"], 77)
        self.assertEqual(hs.latest()["reason"], "manual")


if __name__ == "__main__":
    unittest.main()
