"""tests.test_minimal_mode - the Minimal window, redesigned 2026-11-28.

What the old one got wrong and must not come back: temperatures made up from
the load, buttons that did nothing, a second tray icon. And what the new one
promises: every card and link opens the right page of the full window.
"""
import tkinter as tk
import unittest

from ui.windows import minimal_dashboard as md


class TestReading(unittest.TestCase):

    def test_no_sensor_no_temperature(self):
        # the old "Your PC" page showed 35 + load x 0.5 °C as the CPU temperature
        for key in ("cpu", "gpu"):
            text, _c = md.reading(key, {f"{key}_percent": 90}, {})
            self.assertNotIn("°C", text, key)

    def test_measured_temperatures(self):
        self.assertEqual(md.reading("cpu", {}, {"cpu_temp": 61, "cpu_temp_src": "sensor"})[0], "61 °C")
        self.assertEqual(md.reading("cpu", {}, {"cpu_temp": 61, "cpu_temp_src": "estimate"})[0], "~61 °C")
        self.assertNotIn("°C", md.reading("gpu", {}, {"gpu_temp": 70, "gpu_ok": False})[0])
        self.assertEqual(md.reading("gpu", {}, {"gpu_temp": 88, "gpu_ok": True}), ("88 °C", md.HOT_C))

    def test_ram_has_no_temperature(self):
        text, _c = md.reading("ram", {"ram_percent": 50}, {"cpu_temp": 60}, ram_total_gb=16)
        self.assertIn("8.0", text)
        self.assertNotIn("°C", text)


class TestGrouping(unittest.TestCase):

    def test_copies_are_summed(self):
        g = md.group_processes([{"name": "svchost.exe", "cpu_percent": 1, "ram_MB": 20},
                                {"name": "game.exe", "cpu_percent": 30, "ram_MB": 900},
                                {"name": "svchost.exe", "cpu_percent": 2, "ram_MB": 30}])
        self.assertEqual([p["name"] for p in g], ["game.exe", "svchost.exe"])
        self.assertEqual((g[1]["count"], g[1]["cpu_percent"], g[1]["ram_MB"]), (2, 3.0, 50.0))


class _Full:
    """Stands in for the full window."""
    tray_manager = object()          # it has a tray icon: Minimal must not add one

    def __init__(self, root):
        self.root = root
        self.opened = []

    def open_activity_memory(self, c):
        self.opened.append("activity:" + c)

    def open_page_from_link(self, p):
        self.opened.append("page:" + p)

    def _show_overlay(self, p):
        self.opened.append("overlay:" + p)


class TestWindow(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
            # shown off screen: clicks reach only widgets on a mapped window
            cls.root.geometry("800x520+-3000+-3000")
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def _pump(self, n=20):
        for _ in range(n):
            self.root.update()

    def test_dashboard_draws_and_switches(self):
        f = tk.Frame(self.root)
        f.pack()
        went = []
        d = md.MinimalDashboard(f, go=went.append)
        d.update({"cpu_percent": 40, "ram_percent": 60, "gpu_percent": 5}, {}, 16)
        d.set_processes([{"name": "a.exe", "cpu_percent": 5, "ram_MB": 100}],
                        [{"name": "dwm.exe", "cpu_percent": 1, "ram_MB": 50, "count": 3}])
        self._pump()
        self.assertEqual(d.cards["cpu"]["pct"].cget("text"), "40%")
        d.set_tab("system")
        texts = [w.cget("text") for w in _all(d.rows) if isinstance(w, tk.Label)]
        self.assertIn("dwm.exe ×3", texts)
        d.cards["ram"]["box"].event_generate("<Button-1>")
        self.assertEqual(went, ["activity_ram"])
        f.destroy()

    def test_window_opens_the_full_window_and_adds_no_tray(self):
        from ui.windows import main_window as mw
        full = _Full(self.root)
        shown = []
        w = mw.MainWindow(switch_to_expanded_callback=lambda: shown.append(1), master=self.root, expanded_app=full)
        try:
            self.assertIsNone(w.tray_manager, "one tray icon for the program")
            w.root.geometry("+-3000+-3000")
            for target in ("activity_cpu", "activity_hardware", "optimization", "settings"):
                w.open_in_full(target)
            for _ in range(30):
                self.root.update()
                self.root.after(10)
            self.assertEqual(full.opened, ["activity:cpu", "page:activity_hardware", "page:optimization",
                                           "overlay:settings"])
            self.assertEqual(len(shown), 4)
            apps, system = w.split_processes([{"name": "System Idle Process", "cpu_percent": 800, "ram_MB": 0},
                                              {"name": "x.exe", "cpu_percent": 1, "ram_MB": 1}])
            self.assertNotIn("System Idle Process", [p["name"] for p in apps + system])
        finally:
            w._running = False
            w.root.destroy()


def _all(w):
    out = [w]
    for c in w.winfo_children():
        out += _all(c)
    return out


if __name__ == "__main__":
    unittest.main()
