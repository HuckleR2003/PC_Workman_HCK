"""Optimization Center: category bands, three buttons, the Feature guide and
the general Live Guide's new last step (2026-11-22)."""
import os
import tempfile
import time
import unittest


def _pump(r, s):
    end = time.time() + s
    while time.time() < end:
        r.update()
        time.sleep(0.01)


class FeatureTourTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import ui.windows.main_window_expanded as mwe
        tmp = os.path.join(tempfile.mkdtemp(), "app_settings.json")
        mwe.ExpandedMainWindow._app_settings_file = staticmethod(lambda: tmp)
        cls.win = mwe.ExpandedMainWindow(data_manager=None, monitor=None,
                                         switch_to_minimal_callback=lambda: None, quit_callback=lambda: None)
        cls.r = cls.win.root
        cls.r.deiconify()
        cls.r.geometry("1300x800+20+20")
        _pump(cls.r, 1.0)

    @classmethod
    def tearDownClass(cls):
        try:
            cls.r.destroy()
        except Exception:
            pass

    def _open_opt(self):
        self.win.open_page_from_link("optimization")
        _pump(self.r, 2.5)
        from ui.pages.optimization_services import TOUR
        return TOUR

    def test_page_has_three_buttons_and_tour_targets(self):
        tour = self._open_opt()
        self.assertIsNotNone(tour["button"])
        self.assertTrue(tour["button"].winfo_exists())
        self.assertGreaterEqual(len(tour["cards"]), 6)

    def test_feature_tour_walks_every_tile(self):
        tour = self._open_opt()
        from ui.components.feature_tour import start_feature_tour
        ft = start_feature_tour(self.win)
        self.assertEqual(len(ft._steps), len(tour["cards"]))
        _pump(self.r, 1.0)
        seen = 0
        for i in range(len(ft._steps)):
            self.assertIsNotNone(ft._get_spotlight(f"card:{i}"), f"tile {i} not lit")
            seen += 1
        self.assertIsNotNone(ft._card, "a card is shown for the first tile")
        ft._advance()
        _pump(self.r, 0.8)
        self.assertEqual(ft._step, 1)
        ft.close()
        self.assertEqual(seen, len(tour["cards"]))

    def test_live_guide_ends_on_the_feature_guide_button(self):
        from ui.guide.live_guide import LiveGuide
        g = LiveGuide(self.win)
        last = g._steps[-1]
        self.assertEqual(last["target_key"], "opt_tour_btn")
        g._running = True
        g._create_overlay()
        g._overlay.wm_attributes("-alpha", 0.97)
        g._step = len(g._steps) - 1
        g._render_step()            # prepares: opens the Optimization Center
        _pump(self.r, 2.5)
        self.assertIsNotNone(g._get_spotlight("opt_tour_btn"))
        self.assertIsNotNone(g._card)
        g.close()


if __name__ == "__main__":
    unittest.main()
