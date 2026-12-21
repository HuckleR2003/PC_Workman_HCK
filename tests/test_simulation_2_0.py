"""tests.test_simulation_2_0
The Debug centre (2026-12-19): made-up trouble goes through the real rules, in a
second process, and nothing of it reaches the real data."""
import os
import shutil
import sqlite3
import tempfile
import unittest
from types import SimpleNamespace
from unittest import mock

from core import simulation as sim


class _Home(unittest.TestCase):
    """A data folder for the side of PC Workman."""

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.home, True)
        p = mock.patch("utils.paths.APP_DIR", self.home)
        p.start()
        self.addCleanup(p.stop)

    def files(self):
        return sorted(os.path.relpath(os.path.join(d, f), self.home).replace("\\", "/") for d, _, fs in os.walk(self.home) for f in fs)


class TestRuns(_Home):
    def test_four_runs_one_file(self):
        """Together, so that the test waits once: heat, a quiet peak, the 12 V
        line and the process under a foreign name."""
        plan = {"cpu_hot": 96, "gpu_hot": 70, "volt": 13.0, "impostor": None}
        rs = {s: sim.start(s, 15, p, "en", 0.0 if s != "impostor" else 8.0) for s, p in plan.items()}
        for r in rs.values():
            r.proc.wait(timeout=60)
            r.tidy()
        got = {s: sim.run(r.id) for s, r in rs.items()}
        for s, d in got.items():
            self.assertEqual((s, d["status"], d["note"], d["label"]), (s, "done", "", sim.LABEL))
        self.assertEqual(got["cpu_hot"]["seen"], "said")
        self.assertIn("cpu_temp_crit", [e["type"] for e in got["cpu_hot"]["events"]])
        self.assertLess(got["cpu_hot"]["after"] - sim.crossed("cpu_hot", got["cpu_hot"]["samples"]), 240)
        self.assertEqual(got["gpu_hot"]["seen"], "no")           # 70 degrees is no trouble
        self.assertEqual(got["volt"]["what"], "voltage_spike")
        self.assertEqual(got["impostor"]["what"], "impostor")
        self.assertIn("Process Center", got["impostor"]["events"][0]["text"])
        self.assertEqual([f for f in self.files() if not f.startswith("data/simulation/simulation.db")], [])
        self.assertEqual(sim._children_left(sim.folder()), [])
        self.assertEqual(len(sim.runs()), 4)
        sim.clear()
        self.assertEqual(sim.runs(), [])

    def test_refuses_a_folder_that_is_not_its_own(self):
        import json
        spec = os.path.join(self.home, "spec.json")
        with open(spec, "w") as f:
            json.dump({"home": os.path.join(self.home, "elsewhere"), "db": os.path.join(self.home, "x.db")}, f)
        self.assertEqual(sim.main([sim.FLAG, spec]), 3)
        self.assertFalse(os.path.exists(os.path.join(self.home, "x.db")))


class TestScript(unittest.TestCase):
    def test_every_scenario_starts_and_ends_calm(self):
        for s, sc in sim.SCENARIOS.items():
            self.assertEqual(len(sc["pl"]), 2)
            if not sc["peak"]:
                continue
            col, peak = sc["col"], sc["peak"][1]
            vals = [sim.reading(s, t, 900, peak)[col] for t in range(0, 901, 5)]
            self.assertLess(abs(vals[0] - sim.CALM[col]), 3, s)
            self.assertTrue(any(abs(v - peak) < 8 for v in vals), s)
            self.assertEqual(vals, [sim.reading(s, t, 900, peak)[col] for t in range(0, 901, 5)])   # the same every time

    def test_verdict(self):
        ev = lambda o, t=5.0: {"type": "cpu_temp_crit", "outcome": o, "t": t}
        self.assertEqual(sim.verdict("cpu_hot", [])["seen"], "no")
        self.assertEqual(sim.verdict("cpu_hot", [ev("held:budget")])["seen"], "held")
        self.assertEqual(sim.verdict("cpu_hot", [ev("held:budget"), ev("sent", 9.0)]), {"seen": "said", "after": 9.0, "what": "cpu_temp_crit"})
        self.assertEqual(sim.verdict("ram", [ev("sent")])["seen"], "no")
        for o in ("held:budget", "held:day", "held:duplicate", "held:setting_off", "held:policy:below_threshold"):
            self.assertNotIn("held", sim.held_text(o, "en"))


class TestImpostors(unittest.TestCase):
    def test_strict(self):
        from core.process_guard import process_guard as g
        win = os.environ.get("SystemRoot", r"C:\Windows")
        rows = [(1, "svchost.exe", win + r"\System32\svchost.exe"), (2, "explorer.exe", win + r"\explorer.exe"), (3, "lsass.exe", ""),
                (4, "discord.exe", r"C:\Users\x\AppData\Local\Discord\discord.exe"), (5, "svchost.exe", r"C:\Users\x\Downloads\svchost.exe"),
                (6, "svch0st.exe", r"D:\tools\svch0st.exe"), (7, "lsass.exe", win + r"\Temp\lsass.exe")]
        with mock.patch.object(g, "is_whitelisted", return_value=False):
            got = {f.pid: f.expected_vendor for f in g.impostors(rows)}
        self.assertEqual(got, {5: "svchost.exe", 6: "svchost.exe", 7: "lsass.exe"})

    def test_said_once_and_not_about_our_own_test(self):
        from hck_gpt.memory import proactive_monitor as pm
        from import_core import COMPONENTS
        before = COMPONENTS.get("hck_gpt.proactive_monitor")
        m = pm.ProactiveMonitor()
        if before is not None:
            COMPONENTS["hck_gpt.proactive_monitor"] = before
        said = []
        m._dispatch_candidate = lambda kind, msg, *a, **k: said.append((kind, msg))
        f = SimpleNamespace(name="svchost.exe", expected_vendor="svchost.exe", exe=r"C:\x\svchost.exe", pid=7)
        ours = SimpleNamespace(name="svchost.exe", expected_vendor="svchost.exe", exe=os.path.join(sim.folder(), "run_1", "svchost.exe"), pid=8)
        with mock.patch("core.process_guard.process_guard.impostors", return_value=[f, ours]):
            m._check_impostors()
            m._check_impostors()
        self.assertEqual([k for k, _ in said], ["impostor"])
        for lang in ("pl", "en"):
            m.set_language(lang)
            self.assertIn("PID 7", m.impostor_message(f))

    def test_a_critical_reading_is_checked_again_at_once(self):
        from hck_gpt.memory import proactive_monitor as pm
        m = SimpleNamespace(_dm_cpu_temp_crit_cnt=0, _dm_gpu_temp_crit_cnt=0)
        due = pm.ProactiveMonitor._sensors_due
        self.assertEqual([due(m, t) for t in (1, 2, 3)], [False, False, True])
        m._dm_cpu_temp_crit_cnt = 1
        self.assertTrue(due(m, 4))


class TestChat(unittest.TestCase):
    def test_the_chat_knows_the_news(self):
        from hck_gpt.intents.everyday5_rules import route
        for q, want in (("czy mozesz sterowac wentylatorami", "fan_can_set"), ("ustaw wentylator na 60", "fan_can_set"),
                        ("can you control my fans", "fan_can_set"), ("co to jest centrum debugowania", "debug_center"),
                        ("is any process pretending to be a windows process", "impostor_check")):
            self.assertEqual(route(q), want, q)
        for q in ("ustaw profil ai wentylatorow", "dlaczego wentylatory sa glosne", "why are my fans so loud", "jaka jest temperatura"):
            self.assertNotIn(route(q), ("fan_can_set", "debug_center", "impostor_check"), q)


class TestPin(unittest.TestCase):
    def test_a_wrong_pin(self):
        from ui.pages import debug_center as dc
        for wrong in ("", "0000", "1234"):
            self.assertFalse(dc.pin_ok(wrong))


if __name__ == "__main__":
    unittest.main()
