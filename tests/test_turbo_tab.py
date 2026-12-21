"""tests.test_turbo_tab (2.0.0, 2026-12-07): the modern TURBO tab.

One big PLAY in the middle (the same button turns TURBO off), the folded
"what TURBO will do", "More in Features", and the measurement before and
30 s after with an honest "no measurable change". Nothing here switches a
real power plan, flushes RAM, suspends a process or stops a service:
launch_turbo is replaced and the receipts file is a temporary one."""
import gc
import os
import tempfile
import time
import unittest
from unittest import mock

from core import opt_receipts as orc


def _rec(before, after):
    return {"id": "x", "ts": time.time(), "action": "Turbo Boost", "before": before,
            "after": after, "detail": "RAM Flush"}


class TestCompare(unittest.TestCase):

    def test_noise_is_no_change(self):
        c = orc.compare(_rec({"ram_pct": 70, "cpu_load": 20, "procs": 240},
                             {"ram_pct": 69, "cpu_load": 18, "procs": 240}))
        self.assertTrue(c["done"])
        self.assertFalse(c["changed"])
        self.assertEqual([r[0] for r in c["rows"]], ["ram_pct", "cpu_load", "procs"])

    def test_real_drop_is_a_change(self):
        c = orc.compare(_rec({"ram_pct": 80, "cpu_load": 20, "procs": 240},
                             {"ram_pct": 71, "cpu_load": 21, "procs": 236}))
        self.assertTrue(c["changed"])
        self.assertEqual([r[3] for r in c["rows"]], [True, False, True])

    def test_measuring_and_old_receipts(self):
        c = orc.compare(_rec({"ram_pct": 80, "cpu_load": 20, "procs": 240}, None))
        self.assertFalse(c["done"])
        self.assertFalse(c["changed"])
        old = orc.compare(_rec({"ram_pct": 80, "cpu_load": -1}, {"ram_pct": 79, "cpu_load": 5}))
        self.assertEqual([r[0] for r in old["rows"]], ["ram_pct"])     # no procs, no unknown CPU

    def test_active_processes_counts_something(self):
        self.assertGreater(orc.active_processes(), 0)

    def test_metrics_with_procs(self):
        with mock.patch.object(orc, "active_processes", return_value=123):
            self.assertEqual(orc._metrics(procs=True)["procs"], 123)
            self.assertNotIn("procs", orc._metrics())


class TestTab(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.root = tk.Tk()
            cls.root.geometry("1100x600")
            cls.root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        gc.collect()   # free Tk cycles HERE, not later in another thread (Tcl_AsyncDelete)

    def setUp(self):
        from ui.pages import turbo_boost as tb
        from ui.pages import optimization_services as osv
        self.tb, self.osv = tb, osv
        self.on = {"v": False}
        self.receipt = {"r": None}
        for target, name, val in (
                (osv, "is_turbo_active", lambda: self.on["v"]),
                (osv, "launch_turbo", self._fake_launch),
                (osv, "turbo_armed_summary", lambda: [("RAM Flush", True), ("Service Stop", False)]),
                (osv, "turbo_preview", lambda lang="pl": [
                    {"name": "RAM Flush", "armed": True, "text": "co 15 min", "blocked": None},
                    {"name": "Service Stop", "armed": False, "text": "", "blocked": None}]),
                (osv, "turbo_options", lambda: {"tpp_on_turbo": False, "tpp_mode": "max", "ram_on_turbo": True,
                                                "ram_every": 15, "ram_threshold": 75, "auto_on_game": False}),
                (tb, "last_turbo_receipt", lambda: self.receipt["r"])):
            p = mock.patch.object(target, name, val)
            p.start()
            self.addCleanup(p.stop)

    def _fake_launch(self, on):
        self.on["v"] = on
        return {"on": on, "applied": [("RAM Flush", True)] if on else [], "admin": False}

    def _page(self):
        import tkinter as tk
        holder = tk.Frame(self.root)
        holder.pack(fill="both", expand=True)

        class App:
            def _switch_to_page(self, p):
                self.page = p
        self.app = App()
        page = self.tb.build_turbo_boost_page(self.app, holder)
        self.addCleanup(gc.collect)
        self.addCleanup(holder.destroy)
        self.root.update()
        return page

    def _texts(self, w):
        out = []
        for c in w.winfo_children():
            try:
                out.append(c.cget("text"))
            except Exception:
                pass
            out += self._texts(c)
        return out

    def test_play_turns_on_and_the_same_button_off(self):
        page = self._page()
        play = page.turbo_refs["play"]
        self.assertTrue(play.find_withtag("all"))
        self.assertEqual(play.type(play.find_all()[-1]), "polygon")      # PLAY triangle
        page.turbo_launch()                        # what a click on the PLAY runs
        self.root.update()
        self.assertTrue(self.on["v"])
        self.assertEqual(play.type(play.find_all()[-1]), "rectangle")    # STOP square
        self.assertIn("RAM Flush", page.turbo_refs["msg"].cget("text"))
        page.turbo_launch()
        self.assertFalse(self.on["v"])

    def test_will_list_is_folded_and_unfolds(self):
        page = self._page()
        refs = page.turbo_refs
        self.assertIn("(1)", refs["will_head"].cget("text"))
        self.assertEqual(refs["will_wrap"].winfo_manager(), "")
        refs["toggle_will"]()
        self.root.update()
        self.assertEqual(refs["will_wrap"].winfo_manager(), "pack")
        self.assertTrue(any("co 15 min" in t for t in self._texts(refs["will_box"])))

    def test_more_in_features(self):
        page = self._page()
        self.assertIn("Features", page.turbo_refs["more"].cget("text"))
        self.assertIn("<Button-1>", page.turbo_refs["more"].bind())
        page.turbo_refs["go_features"]()
        self.assertEqual(self.app.page, "optimization")

    def test_no_measurable_change_is_said(self):
        self.receipt["r"] = _rec({"ram_pct": 70, "cpu_load": 20, "procs": 240},
                                 {"ram_pct": 70, "cpu_load": 19, "procs": 240})
        page = self._page()
        txt = " ".join(self._texts(page.turbo_refs["rec_box"]))
        self.assertTrue("Brak mierzalnej zmiany" in txt or "No measurable change" in txt, txt)
        self.assertIn("240 → 240", txt)

    def test_a_real_change_and_measuring(self):
        self.receipt["r"] = _rec({"ram_pct": 82, "cpu_load": 20, "procs": 240}, None)
        page = self._page()
        txt = " ".join(self._texts(page.turbo_refs["rec_box"]))
        self.assertTrue("Mierzę" in txt or "Measuring" in txt, txt)
        self.receipt["r"] = _rec({"ram_pct": 82, "cpu_load": 20, "procs": 240},
                                 {"ram_pct": 71, "cpu_load": 20, "procs": 233})
        page.turbo_refresh()
        txt = " ".join(self._texts(page.turbo_refs["rec_box"]))
        self.assertTrue("Zmierzona zmiana" in txt or "measured change" in txt, txt)
        self.assertIn("82% → 71%", txt)

    def test_feature_settings_stay_reachable(self):
        page = self._page()
        page.turbo_state["open"] = "RAM Flush"
        page.turbo_refresh()
        self.root.update()
        txt = self._texts(page)
        self.assertTrue(any("15 min" == t for t in txt))
        self.assertTrue(any("Aktywne w trybie Turbo" in t or "Active in Turbo mode" in t for t in txt))


if __name__ == "__main__":
    unittest.main()


class TestDashboardTile(unittest.TestCase):
    """The Dashboard tile: the button switches TURBO, the rest of the tile
    opens the TURBO tab (the whole tile used to switch it)."""

    def test_button_switches_background_opens_the_tab(self):
        import tkinter as tk
        from ui.windows.main_window_expanded import ExpandedMainWindow
        from ui.pages import optimization_services as osv
        try:
            root = tk.Tk()
            root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display")
        self.addCleanup(gc.collect)
        self.addCleanup(root.destroy)
        opened, on = [], {"v": False}

        class Stub:
            pass
        stub = Stub()
        stub.root = root
        stub._open_page_fresh = opened.append
        with mock.patch.object(osv, "is_turbo_active", lambda: on["v"]), \
                mock.patch.object(osv, "launch_turbo",
                                  lambda v: on.update(v=v) or {"on": v, "applied": [], "admin": True}):
            parent = tk.Frame(root)
            parent.pack()
            ExpandedMainWindow._build_feature_buttons(stub, parent)
            lbl = stub._turbo_launch_lbl
            from utils.i18n import t as _t
            self.assertIn(_t("dashboard.turbo_run"), lbl.cget("text"))
            self.assertEqual(stub._turbo_toggle(), "break")     # what the button runs
            self.assertTrue(on["v"])
            self.assertIn(_t("dashboard.turbo_stop"), lbl.cget("text"))
            self.assertEqual(opened, [])
            tile = stub._turbo_tile                             # the card around it
            root.deiconify()
            root.geometry("+-3000+-3000")                       # real clicks need a mapped window
            root.update()
            tile.event_generate("<Button-1>", x=1, y=1)
            root.update()
            self.assertEqual(opened, ["turbo_boost"])
            self.assertTrue(on["v"])                            # opening the tab switched nothing
            # a real click on the round PLAY (the pill hides on a narrow card)
            stub._turbo_play.event_generate("<Button-1>", x=20, y=20)
            root.update()
            self.assertFalse(on["v"])
            self.assertEqual(opened, ["turbo_boost"])           # and it opened nothing
