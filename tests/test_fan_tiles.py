"""tests.test_fan_tiles (2.0.0, 2026-12-07): FAN Dashboard stage A.

The fans sit one under another across the whole panel, each with a big
number, a % bar, the temperature it follows, a mini chart and one line
saying where the number comes from. A measurement says "measured", the
curve's target says "plan". Nothing is controlled; fan readings here are
fed by hand (core.fan_sensors.record) and the live sensors are replaced."""
import gc
import unittest
from unittest import mock


class TestFanTiles(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.root = tk.Tk()
            cls.root.geometry("1040x575")
            cls.root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        gc.collect()   # free Tk cycles HERE, not later in another thread (Tcl_AsyncDelete)

    def setUp(self):
        import tkinter as tk
        import tempfile
        from core import fan_sensors
        self.fs = fan_sensors
        fan_sensors._reset_for_tests()
        self.addCleanup(fan_sensors._reset_for_tests)
        self.snap = {"cpu_temp": 60.0, "gpu_temp": 50.0, "gpu_fan_pct": 0.0}
        p = mock.patch("hck_gpt.data.live_sensors.snapshot", lambda: dict(self.snap))
        p.start()
        self.addCleanup(p.stop)
        import ui.components.fan_dashboard as fd
        import os
        p2 = mock.patch.object(fd.FanDashboardUltimate, "_STATE_PATH",       # never the real applied curve
                               os.path.join(tempfile.mkdtemp(), "fan_dashboard.json"))
        p2.start()
        self.addCleanup(p2.stop)
        from import_core import COMPONENTS, deregister_component
        before = COMPONENTS.get("ui.fan_dashboard")

        def _unregister():
            deregister_component("ui.fan_dashboard")      # other tests ask "is a dashboard open?"
            if before is not None:
                COMPONENTS["ui.fan_dashboard"] = before
        self.addCleanup(_unregister)
        holder = tk.Frame(self.root)
        holder.pack(fill="both", expand=True)
        self.addCleanup(gc.collect)
        self.addCleanup(holder.destroy)
        self.d = fd.FanDashboardUltimate(holder)
        self.root.update()

    def _tile(self, name):
        r = self.d._fan_cards[name]
        return (r["big"].cget("text"), r["unit"].cget("text"), r["src"].cget("text"),
                r["status"].cget("text"))

    def test_stacked_full_width(self):
        cards = [self.d._fan_cards[n]["card"] for n in ("CPU FAN", "GPU FAN", "FAN 1", "FAN 2")]
        self.assertEqual({c.winfo_manager() for c in cards}, {"pack"})
        self.assertEqual(len({str(c.master) for c in cards}), 1)      # one column, not a grid

    def test_cpu_without_sensor_is_the_plan(self):
        self.d._update_live()
        big, unit, src, status = self._tile("CPU FAN")
        self.assertEqual(big, f"{self.d._pct_at(60.0):.0f}%")
        self.assertIn(unit, ("plan",))
        self.assertTrue("nie pomiar" in src or "not a reading" in src)
        self.assertIn("60°C", status)

    def test_gpu_shows_the_cards_own_reading(self):
        self.d._update_live()
        big, unit, src, _ = self._tile("GPU FAN")
        self.assertEqual(big, "0%")                     # not the curve's 40-something
        self.assertIn(unit, ("pomiar", "measured"))
        self.assertTrue("0 dB" in src, src)
        self.snap["gpu_fan_pct"] = 47.0
        self.d._update_live()
        self.assertEqual(self._tile("GPU FAN")[0], "47%")
        self.snap["gpu_fan_pct"] = -1.0                 # no fan reading on this card
        self.d._update_live()
        self.assertIn(self._tile("GPU FAN")[1], ("plan",))

    def test_measured_rpm_and_case_fans(self):
        self.fs.record([{"name": "CPU Fan", "rpm": 1180}, {"name": "Fan #2", "rpm": 860}], "lhm")
        self.d._update_live()
        self.d._update_live()
        self.assertEqual(self._tile("CPU FAN")[:2], ("1180", "rpm"))
        big, unit, src, _ = self._tile("FAN 1")
        self.assertEqual((big, unit), ("860", "rpm"))
        self.assertIn("2400 rpm", src)            # the sensor's name stands once, beside the fan's (2026-12-19)
        self.assertEqual(self.d._fan_cards["FAN 1"]["model"].cget("text"), "Fan #2")
        self.assertEqual(self._tile("FAN 2")[0], "--")
        self.assertEqual(len(self.d._fan_cards["CPU FAN"]["hist"]), 2)   # the mini chart fills

    def test_config_mode_colours(self):
        self.d._enter_config_mode()
        self.assertEqual(self.d._fan_cards["CPU FAN"]["accent"].cget("bg"), "#f59e0b")
        self.d._exit_config_mode()
        self.assertEqual(self.d._fan_cards["CPU FAN"]["accent"].cget("bg"), "#ef4444")


if __name__ == "__main__":
    unittest.main()
