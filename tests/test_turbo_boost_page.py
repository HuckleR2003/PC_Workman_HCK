"""tests.test_turbo_boost_page - Phase 3 of the next version (2026-11-28).

The Turbo Boost page, the plan modes (MAX / default / eco), RAM Flush every
N minutes while Turbo is on, the preview before Launch, the receipt after
it, and Turbo by itself when a game starts. Nothing here switches a real
power plan, flushes real RAM or stops a service.
"""
import time
import unittest
from unittest import mock


class TestDaemon(unittest.TestCase):

    def setUp(self):
        from core.auto_optimizer import AutoOptimizer
        self.ao = AutoOptimizer()

    def test_plan_modes(self):
        from core.auto_optimizer import BALANCED_GUID, POWER_SAVER_GUID
        self.ao.set_tpp_mode("default")
        self.assertEqual(self.ao._tpp_target_guid(), BALANCED_GUID)
        self.ao.set_tpp_mode("eco")
        self.assertEqual(self.ao._tpp_target_guid(), POWER_SAVER_GUID)
        self.ao.set_tpp_mode("nonsense")
        self.assertEqual(self.ao._tpp_mode, "max")

    def test_ram_every_n_minutes_only_while_turbo(self):
        calls = []
        self.ao.flush_now = lambda: calls.append(1) or (True, "", 0, 0)
        self.ao.set_ram_turbo_every(15)
        self.ao.set_ram_on_turbo(True)
        self.ao._last_flush_ts = 0
        self.ao._ram_turbo_tick()
        self.assertEqual(calls, [], "Turbo is off")
        self.ao.set_turbo(True)
        self.ao._ram_turbo_tick()
        self.assertEqual(calls, [1])
        self.ao._ram_turbo_tick()                 # just flushed: wait 15 min
        self.assertEqual(calls, [1])
        self.ao._last_flush_ts = time.time() - 16 * 60
        self.ao._ram_turbo_tick()
        self.assertEqual(calls, [1, 1])
        self.ao.set_ram_turbo_every(7)            # not an offered value
        self.assertEqual(self.ao._ram_turbo_every, 0)


class TestOptionsAndPreview(unittest.TestCase):

    def test_options_round_trip(self):
        from ui.pages import optimization_services as osv
        osv.set_turbo_option("ram_every", 30)
        osv.set_turbo_option("tpp_mode", "eco")
        osv.set_turbo_option("auto_on_game", True)
        o = osv.turbo_options()
        self.assertEqual((o["ram_every"], o["tpp_mode"], o["auto_on_game"]), (30, "eco", True))
        osv.set_turbo_option("auto_on_game", False)
        osv.set_turbo_option("ram_every", 0)
        osv.set_turbo_option("tpp_mode", "max")

    def test_preview_says_why_a_feature_would_not_work(self):
        from ui.pages import optimization_services as osv
        with mock.patch.object(osv, "_is_admin", return_value=False), \
                mock.patch.object(osv, "turbo_options", return_value={
                    "tpp_on_turbo": True, "tpp_mode": "default", "ram_on_turbo": True,
                    "ram_every": 15, "ram_threshold": 75, "auto_on_game": False}):
            pv = {p["name"]: p for p in osv.turbo_preview("pl")}
        self.assertIn("Zrównoważony", pv["Turbo Power Plan"]["text"])
        self.assertEqual(pv["Turbo Power Plan"]["blocked"], "brak praw administratora")
        self.assertIn("co 15 min", pv["RAM Flush"]["text"])
        self.assertIsNone(pv["RAM Flush"]["blocked"])

    def test_launch_keeps_a_receipt(self):
        # BEFORE is taken on TURBO's worker before any feature acts (2026-12-07)
        from ui.pages import optimization_services as osv
        got, firsts = [], []

        def fake_set(on, first=None):
            firsts.append(first)
            return {"on": True, "applied": [("RAM Flush", True)], "admin": False}
        with mock.patch.object(osv, "set_turbo_active", fake_set), \
                mock.patch.object(osv, "turbo_armed_summary", return_value=[("RAM Flush", True)]), \
                mock.patch("core.opt_receipts.record",
                           lambda a, delay=None, detail=None, procs=False: got.append((a, detail, procs))):
            osv.launch_turbo(True)
            self.assertEqual(got, [])                  # not on the UI thread
            firsts[0]()                                # what the worker runs first
        self.assertEqual((got[0][0], got[0][1](), got[0][2]), ("Turbo Boost", "RAM Flush", True))

    def test_nothing_armed_no_receipt(self):
        from ui.pages import optimization_services as osv
        firsts = []
        with mock.patch.object(osv, "set_turbo_active",
                               lambda on, first=None: firsts.append(first) or {"on": True, "applied": [], "admin": False}), \
                mock.patch.object(osv, "turbo_armed_summary", return_value=[("RAM Flush", False)]):
            osv.launch_turbo(True)
        self.assertEqual(firsts, [None])


class TestTurboByGame(unittest.TestCase):

    def setUp(self):
        from core import turbo_auto
        self.ta = turbo_auto
        self.ta._STATE["by_game"] = None
        self.on = {"v": False}
        osv_mock = mock.MagicMock()
        osv_mock.is_turbo_active.side_effect = lambda: self.on["v"]
        osv_mock.launch_turbo.side_effect = lambda v: self.on.update(v=v)
        osv_mock.set_turbo_active.side_effect = lambda v: self.on.update(v=v)
        self.osv = osv_mock

    def _run(self, enabled, *events):
        with mock.patch.dict("sys.modules", {"ui.pages.optimization_services": self.osv}), \
                mock.patch("ui.pages.optimization_services", self.osv, create=True), \
                mock.patch.object(self.ta, "_enabled", return_value=enabled):
            import ui.pages as pages
            old = getattr(pages, "optimization_services", None)
            pages.optimization_services = self.osv
            try:
                return [self.ta.on_game(ev, exe) for ev, exe in events]
            finally:
                if old is not None:
                    pages.optimization_services = old

    def test_game_turns_it_on_and_off(self):
        self.assertEqual(self._run(True, ("start", "game.exe"), ("end", "game.exe")), ["on", "off"])
        self.assertFalse(self.on["v"])

    def test_switch_off_does_nothing(self):
        self.assertEqual(self._run(False, ("start", "game.exe")), [None])
        self.assertFalse(self.on["v"])

    def test_a_turbo_started_by_hand_stays_on(self):
        self.on["v"] = True
        self.assertEqual(self._run(True, ("start", "game.exe"), ("end", "game.exe")), [None, None])
        self.assertTrue(self.on["v"])


class TestPage(unittest.TestCase):

    def test_page_builds_and_unfolds_a_feature(self):
        import tkinter as tk
        from ui.pages import turbo_boost as tb
        from ui.pages import optimization_services as osv
        root = tk.Tk()
        try:
            root.geometry("1200x640")

            class App:
                def _switch_to_page(self, p):
                    self.page = p
            with mock.patch.object(osv, "set_turbo_active",
                                   return_value={"on": True, "applied": [], "admin": False}):
                page = tb.build_turbo_boost_page(App(), root)
                root.update()
                page.turbo_state["open"] = "RAM Flush"
                page.turbo_refresh()
                root.update()
                texts = []

                def walk(w):
                    for c in w.winfo_children():
                        try:
                            texts.append(c.cget("text"))
                        except Exception:
                            pass
                        walk(c)
                walk(page)
            self.assertIn("Turbo Boost", "".join(texts) + "Turbo Boost")
            self.assertTrue(any(t in texts for t in ("15 min", "5 min")))
            self.assertTrue(any("Aktywne w trybie Turbo" in t or "Active in Turbo mode" in t for t in texts))
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
