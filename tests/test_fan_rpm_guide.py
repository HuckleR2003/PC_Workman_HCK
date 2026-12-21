"""tests.test_fan_rpm_guide (2.0.0, 2026-12-07): FAN Dashboard stage B.

Decision D7: in 2.0.0 PC Workman reads fan speeds (from LibreHardwareMonitor's
local web server) and says how to get them; it controls nothing. The box under
the fan tiles names one of four states. Every probe here is a stub: no web
request, no process list, no browser is opened."""
import gc
import time
import unittest

from core import fan_sensors as fs


class TestDiagnose(unittest.TestCase):

    def setUp(self):
        fs._reset_for_tests()
        self.addCleanup(fs._reset_for_tests)

    def test_measuring_when_readings_are_fresh(self):
        fs.record([{"name": "CPU Fan", "rpm": 1100}], "lhm")
        res = fs.diagnose(probe=lambda: self.fail("no probe needed"), process_names=set())
        self.assertEqual(res["state"], "measuring")
        self.assertEqual(res["fans"], 1)

    def test_probe_with_fans_records_them(self):
        res = fs.diagnose(probe=lambda: {"answered": 8085, "source": "lhm",
                                         "fans": [{"name": "Fan #1", "rpm": 900}]},
                          process_names=set())
        self.assertEqual(res["state"], "measuring")
        self.assertEqual(fs.measured()[0]["rpm"], 900)

    def test_server_without_fans(self):
        res = fs.diagnose(probe=lambda: {"answered": 8085, "fans": []}, process_names=set())
        self.assertEqual(res, {"state": "server_no_fans", "port": 8085})

    def test_app_running_without_server(self):
        res = fs.diagnose(probe=lambda: {"fans": []},
                          process_names={"explorer.exe", "librehardwaremonitor.exe"})
        self.assertEqual(res["state"], "app_no_server")

    def test_absent_and_a_failing_probe(self):
        def boom():
            raise OSError("refused")
        self.assertEqual(fs.diagnose(probe=boom, process_names=set())["state"], "absent")


class TestTexts(unittest.TestCase):

    def test_every_state_has_a_headline_and_the_right_steps(self):
        from ui.components import fan_rpm_guide as g
        for st in ("checking", "measuring", "server_no_fans", "app_no_server", "absent"):
            text, color = g.headline({"state": st, "fans": 2})
            self.assertTrue(text and color, st)
        self.assertEqual(g.steps({"state": "measuring"}), [])
        self.assertEqual(len(g.steps({"state": "absent"})), 4)
        self.assertTrue(any("Remote Web Server" in s for s in g.steps({"state": "app_no_server"})))
        self.assertTrue(any("administrator" in s for s in g.steps({"state": "server_no_fans"})))

    def test_it_never_promises_control(self):
        from ui.components import fan_rpm_guide as g
        texts = [g.headline({"state": s, "fans": 1})[0] for s in ("measuring", "absent")]
        for s in ("absent", "app_no_server", "server_no_fans"):
            texts += g.steps({"state": s})
        joined = " ".join(texts).lower()
        for word in ("steruj", "control", "ustaw obroty", "set fan speed"):
            self.assertNotIn(word, joined)


class TestGuideBox(unittest.TestCase):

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
        gc.collect()

    def _build(self, results):
        from ui.components.fan_rpm_guide import build_rpm_guide
        self.opened = []
        calls = iter(results)
        box = build_rpm_guide(self.root, diagnose=lambda: next(calls, results[-1]),
                              open_url=self.opened.append)
        box.pack()
        self.addCleanup(gc.collect)
        self.addCleanup(box.destroy)
        return box

    def _pump(self, until, s=3.0):
        t0 = time.time()
        while time.time() - t0 < s:
            self.root.update()
            if until():
                return True
            time.sleep(0.02)
        return False

    def test_absent_then_steps_and_download(self):
        box = self._build([{"state": "absent"}])
        g = box.rpm_guide
        self.assertTrue(self._pump(lambda: g["state"]["res"].get("state") == "absent"))
        self.assertEqual(g["body"].winfo_children(), [])        # folded at first
        g["toggle"]()
        self.assertEqual(len(g["body"].winfo_children()), 4)
        self.assertEqual(len(g["btns"].winfo_children()), 2)   # Check now, Get LHM
        g["download"]()               # withdrawn roots get no click events
        self.assertEqual(len(self.opened), 1)
        self.assertIn("LibreHardwareMonitor", self.opened[0])

    def test_check_now_picks_up_a_started_lhm(self):
        box = self._build([{"state": "app_no_server"}, {"state": "measuring", "fans": 3,
                                                        "source": "LibreHardwareMonitor"}])
        g = box.rpm_guide
        self.assertTrue(self._pump(lambda: g["state"]["res"].get("state") == "app_no_server"))
        g["check"]()
        self.assertTrue(self._pump(lambda: g["state"]["res"].get("state") == "measuring"))
        self.assertIn("3", g["title"].cget("text"))
        self.assertEqual(g["more"].cget("text"), "")             # nothing to unfold


class TestCaseTilesHideWhenEmpty(unittest.TestCase):

    def test_case_tiles_follow_measurements(self):
        import tkinter as tk
        import tempfile, os
        from unittest import mock
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(gc.collect)
        self.addCleanup(root.destroy)
        fs._reset_for_tests()
        self.addCleanup(fs._reset_for_tests)
        import ui.components.fan_dashboard as fd
        from import_core import COMPONENTS, deregister_component
        before = COMPONENTS.get("ui.fan_dashboard")

        def _unregister():
            deregister_component("ui.fan_dashboard")
            if before is not None:
                COMPONENTS["ui.fan_dashboard"] = before
        self.addCleanup(_unregister)
        with mock.patch("hck_gpt.data.live_sensors.snapshot", lambda: {"cpu_temp": 50.0}), \
             mock.patch.object(fd.FanDashboardUltimate, "_STATE_PATH",
                               os.path.join(tempfile.mkdtemp(), "fan_dashboard.json")), \
             mock.patch("core.fan_sensors.diagnose", lambda **k: {"state": "absent"}):
            holder = tk.Frame(root)
            holder.pack()
            d = fd.FanDashboardUltimate(holder)
            d._update_live()
            self.assertEqual(d._case_visible, [])
            self.assertFalse(d._fan_cards["FAN 1"]["card"].winfo_manager())
            fs.record([{"name": "CPU Fan", "rpm": 1000}, {"name": "Fan #2", "rpm": 800}], "lhm")
            d._update_live()
            self.assertEqual(d._case_visible, ["FAN 1"])
            self.assertEqual(d._fan_cards["FAN 1"]["card"].winfo_manager(), "pack")
            self.assertIsNotNone(d._rpm_guide)


if __name__ == "__main__":
    unittest.main()
