"""tests.test_deepmonitor_key_readings (2026-12-07): the "Najwazniejsze" /
"Key readings" section at the top of DeepMonitor.

Pinned rows are mirrored at the top (CPU and GPU temperature, load and
power, RAM, the fullest drive by default); the user pins and unpins with the
right-click menu and the list is kept in settings/user_prefs.json. Every
test points PREFS_PATH at a temporary file: the real prefs are never read
or written."""
import gc
import json
import os
import tempfile
import unittest


class TestKeyReadings(unittest.TestCase):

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
        gc.collect()   # free Tk cycles HERE, not later in another thread (Tcl_AsyncDelete)

    def setUp(self):
        import ui.components.pro_info_table as pit
        self.pit = pit
        self.prefs = os.path.join(tempfile.mkdtemp(), "user_prefs.json")
        orig = pit.PREFS_PATH
        pit.PREFS_PATH = self.prefs
        self.addCleanup(setattr, pit, "PREFS_PATH", orig)

    def _table(self, app=None):
        t = self.pit.DeepMonitorTable(self.root, app=app)
        t._paused = True
        self.addCleanup(gc.collect)       # runs last: after destroy, on the main thread
        self.addCleanup(t.destroy)
        return t

    def _mirrors(self, t):
        return [c for c in t._tree.get_children(self.pit.TOP) if c.startswith(self.pit.MIRROR)]

    def test_first_section_with_the_defaults(self):
        t = self._table()
        self.assertEqual(t._tree.get_children("")[0], self.pit.TOP)
        rows = [m[len(self.pit.MIRROR):] for m in self._mirrors(t)]
        for iid in ("cpu_t_pkg", "cpu_util", "cpu_pw", "gpu_t_core", "gpu_util", "gpu_pw", "ram_pct"):
            self.assertIn(iid, rows)
        self.assertTrue(any(r.startswith("disk_") and r.endswith("_pct") for r in rows))
        self.assertFalse(os.path.exists(self.prefs))   # defaults are not written until changed

    def test_mirror_follows_the_reading(self):
        t = self._table()
        t._set("gpu_t_core", 71.0, "temp")
        m = self.pit.MIRROR + "gpu_t_core"
        self.assertEqual(t._tree.item(m, "values"), t._tree.item("gpu_t_core", "values"))
        self.assertEqual(t._tree.item(m, "values")[0], "71.0 C")
        self.assertIn("GPU", t._tree.item(m, "text"))

    def test_false_sensor_shows_on_the_mirror_too(self):
        t = self._table()
        t._val("cpu_t_pkg", 250.0, "temp", reason="impossible")
        m = self.pit.MIRROR + "cpu_t_pkg"
        self.assertEqual(t._tree.item(m, "tags"), t._tree.item("cpu_t_pkg", "tags"))
        self.assertIn("✗", t._tree.item(m, "values")[0])

    def test_pin_unpin_saved_and_restored(self):
        t = self._table()
        t.pin("cpu_clk_cur")
        self.assertTrue(t._tree.exists(self.pit.MIRROR + "cpu_clk_cur"))
        t.unpin(self.pit.MIRROR + "gpu_pw")              # unpinning from the mirror works
        self.assertFalse(t._tree.exists(self.pit.MIRROR + "gpu_pw"))
        with open(self.prefs, encoding="utf-8") as fh:
            saved = json.load(fh)[self.pit.PIN_KEY]
        self.assertIn("cpu_clk_cur", saved)
        self.assertNotIn("gpu_pw", saved)
        t2 = self._table()                               # the next window remembers
        self.assertEqual([m[len(self.pit.MIRROR):] for m in self._mirrors(t2)], saved)

    def test_other_settings_kept(self):
        with open(self.prefs, "w", encoding="utf-8") as fh:
            json.dump({"language": "pl"}, fh)
        t = self._table()
        t.pin("swap_pct")
        with open(self.prefs, encoding="utf-8") as fh:
            data = json.load(fh)
        self.assertEqual(data["language"], "pl")
        self.assertIn("swap_pct", data[self.pit.PIN_KEY])

    def test_empty_section_explains_itself(self):
        self.pit.save_pins([])
        t = self._table()
        self.assertEqual(self._mirrors(t), [])
        self.assertTrue(t._tree.exists("top_empty"))
        t.pin("ram_pct")
        self.assertFalse(t._tree.exists("top_empty"))

    def test_menu_pin_and_graph_on_a_mirror(self):
        t = self._table()
        items = t._menu_items(self.pit.MIRROR + "gpu_t_core")
        labels = [lbl for lbl, _fn in items]
        self.assertTrue(labels[0].startswith(("Pokaż wykres", "Show graph")))
        self.assertTrue(labels[-1].startswith(("Odepnij", "Unpin")))
        items[-1][1]()
        self.assertFalse(t.is_pinned("gpu_t_core"))
        lbl, fn = t._menu_items("gpu_t_core")[-1]
        self.assertTrue(lbl.startswith(("Przypnij", "Pin")))
        fn()
        self.assertTrue(t.is_pinned("gpu_t_core"))
        self.assertEqual(t._component_of(self.pit.MIRROR + "gpu_t_core"), "cat_gpu")

    def test_pinned_board_sensor_that_appears_later(self):
        self.pit.save_pins(["mb_t_vrm_x"])
        t = self._table()
        self.assertEqual(self._mirrors(t), [])
        t._ensure(t._mb_t, "mb_t_vrm_x", "VRM", "temp")
        self.assertTrue(t._tree.exists(self.pit.MIRROR + "mb_t_vrm_x"))
        self.assertIn("VRM", t._tree.item(self.pit.MIRROR + "mb_t_vrm_x", "text"))

    def test_star_icon(self):
        from ui.components.part_icons import icon
        self.assertIsNotNone(icon("star", 16, master=self.root))


if __name__ == "__main__":
    unittest.main()
