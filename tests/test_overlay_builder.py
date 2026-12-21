"""tests.test_overlay_builder (2.0.0, 2026-12-07): the in-game overlay builder.

Sections switched on and dragged into order, four ready sets, a live preview
drawn like the overlay, and the new readings (disk MB/s and temperature,
Vcore, network, ping). Nothing here opens the overlay or pings anything:
the ping module is replaced, and the builder saves into a dict."""
import gc
import time
import unittest
from unittest import mock

import ui.components.ingame_overlay as ov
from ui.components import overlay_builder as ob


class TestCatalogueAndRows(unittest.TestCase):

    def test_rows_follow_the_users_order(self):
        rows = ov.group_rows(["gpu_pct", "ping", "cpu_pct", "gpu_temp", "fps"])
        self.assertEqual([r[0] for r in rows], ["GPU", "NET", "CPU"])
        self.assertEqual(rows[0][2], ["gpu_pct", "gpu_temp"])

    def test_old_configs_keep_their_look(self):
        rows = ov.group_rows(["cpu_pct", "cpu_temp", "gpu_pct", "gpu_temp", "ram_pct", "fps"])
        self.assertEqual([r[0] for r in rows], ["CPU", "GPU", "RAM"])

    def test_every_metric_is_formatted_and_grouped(self):
        for mid, m in ov.METRICS.items():
            self.assertIn(m[0], ov.SECTIONS + ["FPS"], mid)
            if mid != "fps":
                self.assertEqual(ov._GROUP[mid], m[0])
        for key in ("minimal", "gamer", "overclock", "full"):
            self.assertTrue(set(ov.PRESETS[key]) <= set(ov.METRICS))

    def test_rates_need_two_readings(self):
        ov._RATE.clear()
        self.assertIsNone(ov._rate("x", 1000, now=100.0))
        self.assertEqual(ov._rate("x", 1000 + 2 * 1048576, now=102.0), 1048576.0)
        self.assertEqual(ov._mbs(1048576.0), "1.0MB/s")
        self.assertIsNone(ov._rate("x", 10, now=104.0))            # counter reset

    def test_new_readings(self):
        snap = {"mb_volt_vcore": 1.248, "mb_volt_12v": -1.0,
                "drives": [{"temp": 31}, {"temp": None}, {"temp": 44}]}
        self.assertEqual(ov._fmt_value("vcore", snap), "Vc 1.248V")
        self.assertEqual(ov._fmt_value("v12", snap), "12V --")       # no sensor: no number
        self.assertEqual(ov._fmt_value("disk_temp", snap), "44°C")   # the hottest drive
        self.assertEqual(ov._fmt_value("disk_temp", {}), "--")
        self.assertTrue(ov._fmt_value("disk_read", {}).startswith("R "))
        self.assertTrue(ov._fmt_value("net_down", {}).startswith("↓"))

    def test_ping_only_asks_while_shown(self):
        from core import net_ping
        calls = []
        with mock.patch.object(net_ping, "want", lambda: calls.append(1)), \
                mock.patch.object(net_ping, "last_ms", lambda: 17.0):
            self.assertEqual(ov._fmt_value("ping", {}), "17ms")
        self.assertEqual(calls, [1])
        with mock.patch.object(net_ping, "want", lambda: None), \
                mock.patch.object(net_ping, "last_ms", lambda: None):
            self.assertEqual(ov._fmt_value("ping", {}), "--")


class TestNetPing(unittest.TestCase):

    def test_stops_by_itself(self):
        from core import net_ping as n
        with mock.patch.object(n, "_echo", lambda addr, timeout_ms=0: 12.0), \
                mock.patch.object(n, "INTERVAL_S", 0.05), mock.patch.object(n, "IDLE_STOP_S", 0.3):
            n.want()
            time.sleep(0.15)
            self.assertEqual(n.last_ms(), 12.0)
            self.assertTrue(n.running())
            time.sleep(0.6)                      # nobody asked again
            self.assertFalse(n.running())
            self.assertIsNone(n.last_ms())


class TestBuilder(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.root = tk.Tk()
            cls.root.geometry("1040x575+-3000+-3000")
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        gc.collect()   # free Tk cycles HERE, not later in another thread (Tcl_AsyncDelete)

    def _builder(self, metrics):
        import tkinter as tk
        holder = tk.Frame(self.root)
        holder.pack(fill="both", expand=True)
        self.addCleanup(gc.collect)
        self.addCleanup(holder.destroy)
        self.state = {"custom": list(metrics), "style": {}}
        self.saved, self.done = [], []
        r = ob.build_overlay_builder(holder, self.state, self.saved.append, lambda: self.done.append(1))
        self.root.update()
        return r.builder

    def _preview_rows(self, b):
        pv = b["preview"].winfo_children()[0]
        left = pv.winfo_children()[0]
        return [w.cget("text") for w in left.winfo_children() if int(w.grid_info()["column"]) == 0]

    def test_presets(self):
        b = self._builder(["cpu_pct"])
        b["preset"]("minimal")
        self.assertEqual(self.state["custom"], ["cpu_pct", "gpu_pct", "fps"])
        self.assertEqual(self.saved[-1], "minimal")
        self.assertEqual(b["chips"]["minimal"].cget("bg"), "#2a1f4a")
        b["preset"]("full")
        self.assertEqual(set(self.state["custom"]), set(ov.METRICS))
        self.assertEqual(self._preview_rows(b), ["CPU", "GPU", "RAM", "VOLT", "DISK", "NET"])

    def test_section_switch_and_readings(self):
        b = self._builder(["cpu_pct", "fps"])
        b["section"]("Disk")
        self.assertIn("disk_read", self.state["custom"])
        b["metric"]("disk_temp")
        self.assertEqual([m for m in self.state["custom"] if ov._GROUP.get(m) == "Disk"],
                         ["disk_read", "disk_temp"])
        b["section"]("Disk")
        self.assertFalse(any(ov._GROUP.get(m) == "Disk" for m in self.state["custom"]))
        b["section"]("FPS")
        self.assertNotIn("fps", self.state["custom"])
        self.assertEqual(self.saved[-1], "custom")

    def test_order_by_arrows_and_drag(self):
        b = self._builder(["cpu_pct", "gpu_pct", "ram_pct", "ping"])
        b["move"]("Net", -3)
        self.assertEqual(self._preview_rows(b), ["NET", "CPU", "GPU", "RAM"])
        self.assertEqual(self.state["custom"][0], "ping")
        cards = b["cards"]
        first = cards[b["state"]["order"][0]]
        b["state"]["drag"] = "RAM"
        b["drag_to"]("RAM", first.winfo_rooty() - 5)          # above the first card
        b["end_drag"]()
        self.assertEqual(b["state"]["order"][0], "RAM")
        self.assertEqual(self._preview_rows(b)[0], "RAM")

    def test_preview_matches_style_and_done(self):
        b = self._builder(["cpu_pct", "fps"])
        pv = b["preview"].winfo_children()[0]
        self.assertEqual(pv.cget("bg"), ov.resolve_style({})[3])
        self.assertEqual(self.done, [])


if __name__ == "__main__":
    unittest.main()
