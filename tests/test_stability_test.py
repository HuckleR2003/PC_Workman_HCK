"""Stability Tests engine (core/stability_test.py), 2026-11-21.
Small sizes and short runs only: the real run loads the whole PC."""
import os
import tempfile
import threading
import time
import unittest

from core import stability_test as st


class _Norm:
    def __init__(self, mean, p95):
        self.mean, self.p95, self.n = mean, p95, 500


def _cpu_samples(temps, mhz, src="sensor", limit=0.0):
    return [{"t": i, "phase": "cpu", "load": 100.0, "temp": t, "temp_src": src,
             "mhz": m, "limit": limit, "power": -1.0} for i, (t, m) in enumerate(zip(temps, mhz))]


class LoadsTest(unittest.TestCase):
    def test_cpu_runs_all_threads_and_stops(self):
        stop = threading.Event()
        t0 = time.time()
        r = st.run_cpu(stop, 0.6, threads=2)
        self.assertEqual(r["threads"], 2)
        self.assertGreater(r["rounds"], 0)
        self.assertLess(time.time() - t0, 5)

    def test_memory_patterns_find_no_errors(self):
        r = st.run_memory(threading.Event(), mb=16)
        self.assertEqual(r["errors"], 0)
        self.assertEqual(r["passes"], 5)
        self.assertEqual(r["mb"], 16)

    def test_memory_size_capped(self):
        self.assertEqual(st.memory_size_mb(64 * 1024 ** 3), st.MEM_MAX_MB)
        self.assertEqual(st.memory_size_mb(1024 ** 3), 512)
        self.assertEqual(st.memory_size_mb(0), 16)

    def test_disk_file_written_checked_and_removed(self):
        d = tempfile.mkdtemp()
        r = st.run_disk(threading.Event(), d, mb=8)
        self.assertFalse(r["skipped"])
        self.assertEqual(r["errors"], 0)
        self.assertEqual(r["mb"], 8)
        self.assertGreater(r["write_mbs"], 0)
        self.assertFalse(os.path.exists(os.path.join(d, st.TEST_FILE)))

    def test_disk_file_removed_when_stopped(self):
        d = tempfile.mkdtemp()
        stop = threading.Event()
        stop.set()
        st.run_disk(stop, d, mb=8)
        self.assertFalse(os.path.exists(os.path.join(d, st.TEST_FILE)))


class VerdictTest(unittest.TestCase):
    def _v(self, samples, norm=None, **extra):
        res = {"cpu_sum": st.cpu_summary(samples)}
        res.update(extra)
        return st.verdict(res, norm, "en")

    def test_stable_inside_norm(self):
        v = self._v(_cpu_samples([70, 75, 78, 78, 77, 78], [4400] * 6), _Norm(72, 80))
        self.assertEqual(v["level"], "ok")
        self.assertIn("78", v["headline"])
        self.assertTrue(any("inside this PC's normal" in x for x in v["lines"]))

    def test_hotter_than_norm(self):
        v = self._v(_cpu_samples([80, 85, 88, 88, 88, 88], [4400] * 6), _Norm(70, 78))
        self.assertEqual(v["level"], "warn")
        self.assertIn("above this PC's normal", v["headline"])

    def test_thermal_throttle(self):
        v = self._v(_cpu_samples([85, 90, 95, 96, 96, 96], [4400, 4400, 4400, 3600, 3500, 3500]))
        self.assertEqual(v["level"], "bad")
        self.assertIn("slowed down to protect itself", v["headline"])

    def test_power_limit_is_not_the_cooling(self):
        v = self._v(_cpu_samples([60, 62, 63, 63, 63, 63], [4400, 4400, 4400, 3600, 3600, 3600]))
        self.assertEqual(v["level"], "warn")
        self.assertTrue(any("power limit" in x for x in v["lines"]))

    def test_no_sensor_says_so_and_claims_no_temperature(self):
        v = self._v(_cpu_samples([85] * 6, [4400] * 6, src="est"))
        self.assertTrue(any("no real temperature sensor" in x for x in v["lines"]))
        self.assertNotIn("°C", v["headline"])

    def test_memory_errors_are_not_stable(self):
        v = st.verdict({"memory": {"mb": 16, "passes": 5, "errors": 3}}, None, "en")
        self.assertEqual(v["level"], "bad")
        self.assertIn("not stable", v["headline"])

    def test_disk_mismatch(self):
        v = st.verdict({"disk": {"mb": 8, "errors": 1, "skipped": False}}, None, "en")
        self.assertEqual(v["level"], "bad")

    def test_temperature_abort(self):
        v = st.verdict({"aborted_temp": 95.4, "stopped": True}, None, "en")
        self.assertEqual(v["level"], "bad")
        self.assertIn("95", v["headline"])

    def test_missing_files_warned(self):
        v = st.verdict({"precheck_missing": ["core/monitor.py"]}, None, "en")
        self.assertEqual(v["level"], "warn")
        self.assertIn("Reinstall", v["lines"][0])

    def test_polish(self):
        v = st.verdict({"memory": {"mb": 16, "passes": 5, "errors": 0}}, None, "pl")
        self.assertEqual(v["headline"], "Stabilny.")
        self.assertIn("0 błędów", v["lines"][0])


class RunTest(unittest.TestCase):
    def test_short_run_ends_with_verdict_and_saves_it(self):
        d = tempfile.mkdtemp()
        r = st.StabilityRun(cpu_seconds=1, precheck=lambda: [], disk_folder=d,
                            mem_mb=16, disk_mb=8, lang="en")
        r.start()
        r._thread.join(timeout=60)
        self.assertTrue(r.state["done"])
        res = r.state["result"]
        self.assertEqual(res["memory"]["errors"], 0)
        self.assertEqual(res["disk"]["errors"], 0)
        self.assertIn(r.state["verdict"]["level"], ("ok", "warn", "bad"))
        last = st.last_result()
        self.assertIsNotNone(last)
        self.assertEqual(last["verdict"]["headline"], r.state["verdict"]["headline"])

    def test_stop_ends_quickly(self):
        r = st.StabilityRun(tests=("cpu",), cpu_seconds=60, lang="en")
        r.start()
        time.sleep(0.5)
        r.stop()
        r._thread.join(timeout=10)
        self.assertTrue(r.state["done"])
        self.assertTrue(r.state["result"]["stopped"])


if __name__ == "__main__":
    unittest.main()
