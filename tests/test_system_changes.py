"""Windows / graphics driver changes as Activity Memory events, 2026-11-21."""
import os
import unittest
from unittest import mock

from core import system_changes as sc


class DetectTest(unittest.TestCase):
    def test_detect(self):
        old = {"windows": "25H2 (26200.6584)", "gpu_driver": "RTX 3050 32.0.15.8180"}
        new = {"windows": "25H2 (26200.7019)", "gpu_driver": "RTX 3050 32.0.15.8180"}
        self.assertEqual(sc.detect(old, new), [("windows", "25H2 (26200.6584)", "25H2 (26200.7019)")])

    def test_unknown_side_is_not_a_change(self):
        self.assertEqual(sc.detect({}, {"windows": "x", "gpu_driver": "y"}), [])
        self.assertEqual(sc.detect({"windows": "x"}, {"windows": ""}), [])

    def test_describe_both_languages(self):
        self.assertEqual(sc.describe("gpu_driver", "a", "b", "en"), "Graphics driver: a → b")
        self.assertEqual(sc.describe("windows", "a", "b", "pl"), "Windows: a → b")

    def test_real_registry_reads(self):
        cur = sc.current()
        self.assertTrue(cur["windows"], "Windows build from the registry")


class CheckTest(unittest.TestCase):
    def setUp(self):
        import tempfile
        self.path = os.path.join(tempfile.mkdtemp(), "system_versions.json")
        self.p = mock.patch.object(sc, "_state_path", lambda: self.path)
        self.p.start()
        self.logged = []

    def tearDown(self):
        self.p.stop()

    def _run(self, cur, now):
        with mock.patch.object(sc, "current", lambda: cur):
            return sc.check(now=now, log_event=lambda *a: self.logged.append(a))

    def test_first_run_records_without_event(self):
        self.assertEqual(self._run({"windows": "A", "gpu_driver": "D1"}, 1000), [])
        self.assertEqual(self.logged, [])
        self.assertTrue(os.path.exists(self.path))

    def test_change_logged_once_and_kept(self):
        self._run({"windows": "A", "gpu_driver": "D1"}, 1000)
        ch = self._run({"windows": "A", "gpu_driver": "D2"}, 2000)
        self.assertEqual(ch, [("gpu_driver", "D1", "D2")])
        self.assertEqual(self.logged, [("gpu_driver", "D1", "D2", 2000)])
        self.assertEqual(self._run({"windows": "A", "gpu_driver": "D2"}, 3000), [])
        self.assertEqual(len(self.logged), 1)
        h = sc.history()
        self.assertEqual(h[0]["after"], "D2")


class BeforeAfterTest(unittest.TestCase):
    def test_both_sides_needed(self):
        def stats(comp, a, b):
            if b <= 1_000_000:
                return {"has_data": True, "avg": 20.0, "temp_avg": 60.0, "recorded_hours": 50}
            return {"has_data": True, "avg": 27.0, "temp_avg": 64.0, "recorded_hours": 30}
        r = sc.before_after("cpu", 1_000_000, now=1_000_000 + 5 * 86400, stats=stats)
        self.assertTrue(r["has_data"])
        self.assertEqual(r["before"]["avg"], 20.0)
        self.assertEqual(r["after"]["avg"], 27.0)
        self.assertEqual(r["days_after"], 5.0)

    def test_too_little_after(self):
        def stats(comp, a, b):
            return {"has_data": True, "avg": 1.0, "recorded_hours": 0.5 if b > 1_000_000 else 40}
        self.assertFalse(sc.before_after("cpu", 1_000_000, now=1_000_100, stats=stats)["has_data"])


class ActivityTextTest(unittest.TestCase):
    def test_row_texts(self):
        from ui.pages.activity_memory import _sys_change_text, _sys_cmp_text
        ev = {"process_name": "gpu_driver", "description": "Graphics driver: A → B",
              "cmp": {"has_data": True, "days_after": 5,
                      "before": {"avg": 20.0, "temp_avg": 60.0},
                      "after": {"avg": 27.0, "temp_avg": 64.0}}}
        self.assertIn("A → B", _sys_change_text(ev))
        txt = _sys_cmp_text(ev, "cpu")
        self.assertIn("20", txt)
        self.assertIn("27", txt)
        self.assertIn("64", txt)
        self.assertTrue(_sys_cmp_text({"cmp": {"has_data": False}}, "cpu"))


if __name__ == "__main__":
    unittest.main()
