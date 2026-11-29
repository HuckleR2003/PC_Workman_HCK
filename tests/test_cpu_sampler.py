"""utils.cpu_sampler: each caller measures its own window (2026-11-21).

The bug: DeepMonitor showed 0.0 % CPU on every core because another module had
called psutil.cpu_percent(interval=None) a moment earlier and reset the one
shared window. These tests drive psutil.cpu_times with made-up numbers.
"""
import ast
import os
import unittest
from collections import namedtuple
from unittest import mock

from utils import cpu_sampler

T = namedtuple("scputimes", "user system idle interrupt dpc")


def times(busy, idle):
    return T(busy, 0.0, idle, 0.0, 0.0)


class TestCpuSampler(unittest.TestCase):

    def setUp(self):
        cpu_sampler.reset()
        self.clock = [100.0]
        p = mock.patch.object(cpu_sampler.time, "monotonic", lambda: self.clock[0])
        p.start(); self.addCleanup(p.stop)
        s = mock.patch.object(cpu_sampler.time, "sleep", lambda s: self.clock.__setitem__(0, self.clock[0] + s))
        s.start(); self.addCleanup(s.stop)

    def run_seq(self, seq):
        it = iter(seq)
        return mock.patch("psutil.cpu_times", lambda percpu=False: next(it))

    def test_two_callers_do_not_reset_each_other(self):
        # A measures 0..1 s at 50 %; B asks right after A and must not get 0 %
        seq = [times(0, 0), times(5, 5),          # A first call (with its short window)
               times(5, 5), times(10, 10),        # B first call
               times(30, 30), times(30.01, 30.01)]  # A then B again, 0.01 s apart
        with self.run_seq(seq):
            self.assertEqual(cpu_sampler.percent("A"), 50.0)
            self.assertEqual(cpu_sampler.percent("B"), 50.0)
            self.clock[0] += 1.0
            a = cpu_sampler.percent("A")
            b = cpu_sampler.percent("B")
        self.assertEqual(a, 50.0)
        self.assertEqual(b, 50.0)            # the old shared counter gave noise here

    def test_too_soon_returns_the_last_value(self):
        seq = [times(0, 0), times(8, 2)]      # 80 %
        with self.run_seq(seq):
            first = cpu_sampler.percent("X")
            self.clock[0] += 0.1              # under min_interval: no new read
            second = cpu_sampler.percent("X")
        self.assertEqual((first, second), (80.0, 80.0))

    def test_per_core(self):
        seq = [[times(0, 0), times(0, 0)], [times(1, 0), times(0, 1)]]
        with self.run_seq(seq):
            self.assertEqual(cpu_sampler.percent("C", percpu=True), [100.0, 0.0])


class TestNobodySharesPsutilsWindow(unittest.TestCase):
    """Only core/monitor.py may call psutil.cpu_percent(interval=None) for the
    whole machine; everyone else goes through utils.cpu_sampler."""

    ALLOWED = {"core/monitor.py"}

    def test_single_user_of_the_shared_window(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        offenders = []
        for d in ("core", "ui", "hck_gpt", "utils", "hck_stats_engine"):
            for base, _dirs, files in os.walk(os.path.join(root, d)):
                for f in files:
                    if not f.endswith(".py"):
                        continue
                    p = os.path.join(base, f)
                    rel = os.path.relpath(p, root).replace("\\", "/")
                    tree = ast.parse(open(p, encoding="utf-8").read())
                    for node in ast.walk(tree):
                        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                                and node.func.attr == "cpu_percent"
                                and isinstance(node.func.value, ast.Name)
                                and node.func.value.id in ("psutil", "_ps")
                                and any(k.arg == "interval" and isinstance(k.value, ast.Constant)
                                        and k.value.value is None for k in node.keywords)):
                            if rel not in self.ALLOWED:
                                offenders.append(f"{rel}:{node.lineno}")
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
