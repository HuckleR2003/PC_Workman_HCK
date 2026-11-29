"""tests.test_gpu_engine_load - GPU load without nvidia-smi (2026-11-28).

AMD and Intel GPUs read 0 % because the load came only from nvidia-smi.
Windows' "GPU Engine" counters give the figure Task Manager shows.
"""
import sys
import unittest
from unittest import mock

from core import gpu_engine_load as gel

L1 = "luid_0x00000000_0x0000d1b2_phys_0"
L2 = "luid_0x00000000_0x0000e000_phys_0"


class TestBusiest(unittest.TestCase):

    def test_sum_over_processes_busiest_engine_wins(self):
        v = {
            rf"\GPU Engine(pid_10_{L1}_eng_0_engtype_3D)\Utilization Percentage": 30.0,
            rf"\GPU Engine(pid_20_{L1}_eng_0_engtype_3D)\Utilization Percentage": 25.0,
            rf"\GPU Engine(pid_20_{L1}_eng_4_engtype_VideoDecode)\Utilization Percentage": 40.0,
            rf"\GPU Engine(pid_30_{L2}_eng_0_engtype_3D)\Utilization Percentage": 5.0,
        }
        self.assertEqual(gel.busiest(v), 55.0)

    def test_capped_and_empty(self):
        v = {f"pid_{i}_{L1}_eng_0_engtype_3D": 40.0 for i in range(4)}
        self.assertEqual(gel.busiest(v), 100.0)
        self.assertIsNone(gel.busiest({}))
        self.assertIsNone(gel.busiest({"garbage": 50.0}))

    def test_negative_or_missing_values_are_skipped(self):
        self.assertEqual(gel.busiest({f"pid_1_{L1}_eng_0_engtype_3D": -1.0,
                                      f"pid_2_{L1}_eng_0_engtype_3D": 12.5,
                                      f"pid_3_{L1}_eng_0_engtype_3D": None}), 12.5)


class TestMonitorFallsBack(unittest.TestCase):

    def _mon(self):
        from core import monitor as M
        m = M.Monitor.__new__(M.Monitor)
        return M, m

    def test_no_nvidia_reads_windows_counters(self):
        M, m = self._mon()
        with mock.patch.object(M, "_GPUS_AVAILABLE", False), \
             mock.patch.object(gel.gpu_engine_load, "read", lambda: 47.0):
            self.assertEqual(m._get_gpu_percent(), 47.0)

    def test_nvidia_still_first(self):
        M, m = self._mon()
        fake = mock.Mock(getGPUs=lambda: [mock.Mock(load=0.5)])
        with mock.patch.object(M, "_GPUS_AVAILABLE", True), mock.patch.object(M, "GPUtil", fake, create=True), \
             mock.patch.object(gel.gpu_engine_load, "read", lambda: 1.0):
            self.assertEqual(m._get_gpu_percent(), 50.0)

    def test_stops_asking_nvidia_smi_after_three_misses(self):
        M, m = self._mon()
        calls = []
        fake = mock.Mock(getGPUs=lambda: calls.append(1) or [])
        with mock.patch.object(M, "_GPUS_AVAILABLE", True), mock.patch.object(M, "GPUtil", fake, create=True), \
             mock.patch.object(gel.gpu_engine_load, "read", lambda: None):
            for _ in range(6):
                self.assertEqual(m._get_gpu_percent(), 0.0)
        self.assertEqual(len(calls), 3)


@unittest.skipUnless(sys.platform == "win32", "Windows counters")
class TestRealCounters(unittest.TestCase):

    def test_reads_a_number_on_this_pc(self):
        g = gel.GpuEngineLoad()
        g.read()                    # first read primes the rate counter
        import time
        time.sleep(0.3)
        v = g.read()
        if v is None:
            self.skipTest("no GPU Engine counters here (VM / old driver)")
        self.assertTrue(0.0 <= v <= 100.0)


if __name__ == "__main__":
    unittest.main()
