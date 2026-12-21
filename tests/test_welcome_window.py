"""Welcome window (2.0.0, 2026-12-11): shown once, every choice saved where
Settings reads it, telemetry off from the click, the field list = the payload."""
import json
import os
import tempfile
import tkinter as tk
import unittest
from unittest import mock

from ui.components import welcome_window as ww


class _TmpSettings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = os.path.join(self.tmp.name, "settings", "app_settings.json")
        self.net = os.path.join(self.tmp.name, "settings", "network.json")
        os.makedirs(os.path.dirname(self.app), exist_ok=True)
        self.p1 = mock.patch.object(ww, "_settings_file", lambda: self.app)
        self.p1.start()
        from core import network
        self.p2 = mock.patch.object(network, "_path", lambda: self.net)
        self.p2.start()

    def tearDown(self):
        self.p1.stop()
        self.p2.stop()
        self.tmp.cleanup()

    def _app(self):
        with open(self.app, encoding="utf-8") as f:
            return json.load(f)


class TestOnce(_TmpSettings):
    def test_shows_until_seen(self):
        self.assertTrue(ww.should_show())
        ww.mark_seen()
        self.assertFalse(ww.should_show())
        self.assertEqual(self._app()["welcome_seen"], ww.WELCOME_VERSION)

    def test_older_seen_version_shows_again(self):
        with open(self.app, "w", encoding="utf-8") as f:
            json.dump({"welcome_seen": "1.9.8"}, f)
        self.assertTrue(ww.should_show())


class TestFields(unittest.TestCase):
    def test_list_matches_the_payload(self):
        from core import telemetry
        with mock.patch("core.hardware_detector.get_hardware_detector",
                        side_effect=RuntimeError):
            keys = set(telemetry.build_payload("2.0.0"))
        self.assertEqual({k for k, _, _ in ww.TELEMETRY_FIELDS}, keys)


class TestClickDuringScan(_TmpSettings):
    def test_switch_flipped_during_the_scan_wins(self):
        from core import network, telemetry
        network.set_network(True, telemetry=True)
        det = mock.Mock()
        det.ensure_data.side_effect = lambda *a, **k: network.set_network(True, telemetry=False)
        det.get_data.return_value = {}
        with mock.patch("core.hardware_detector.get_hardware_detector", return_value=det), \
                mock.patch.object(network, "post_json") as post:
            self.assertFalse(telemetry.send("2.0.0"))
            post.assert_not_called()


class TestWindow(_TmpSettings):
    def setUp(self):
        super().setUp()
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()

    def tearDown(self):
        self.root.destroy()
        super().tearDown()

    def _find(self, cls):
        out = []

        def walk(w):
            if isinstance(w, cls):
                out.append(w)
            for c in w.winfo_children():
                walk(c)
        walk(self.win.w)
        return out

    def test_opening_marks_seen_and_telemetry_off_from_the_click(self):
        from core import network
        network.set_network(True, telemetry=True)
        self.win = ww.WelcomeWindow(self.root)
        self.assertFalse(ww.should_show())
        switches = self._find(ww._Switch)
        tel = switches[-1]                      # the data switch is last
        self.assertTrue(tel.value)
        tel._toggle()
        self.assertFalse(network.telemetry_enabled())
        self.assertTrue(network.telemetry_touched())
        with mock.patch.object(network, "post_json") as post:
            from core import telemetry
            telemetry.send("2.0.0")
            post.assert_not_called()
        self.win.close()

    def test_mode_choice_saves_the_settings_key(self):
        self.win = ww.WelcomeWindow(self.root)
        chips = [c for c in self._find(ww._Chips) if "companion" in c._btns][0]
        self.assertEqual(chips.value, "balanced")
        chips.select("companion")
        self.assertEqual(self._app()["gpt_proactive_mode"], "companion")
        self.win.close()

    def test_source_run_never_writes_the_run_key(self):
        from core import autostart
        self.win = ww.WelcomeWindow(self.root)
        with mock.patch.object(autostart, "set_enabled") as se:
            self._find(ww._Switch)[0]._toggle()
            se.assert_not_called()
        self.win.close()

    def test_folds_open(self):
        self.win = ww.WelcomeWindow(self.root)
        self.win._toggle_fields()
        self.win._toggle_why()
        texts = [w.cget("text") for w in self._find(tk.Label)]
        self.assertTrue(any("RAM" in t for t in texts))
        self.win.close()


if __name__ == "__main__":
    unittest.main()
