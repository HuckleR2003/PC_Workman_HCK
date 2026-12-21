"""The Monitoring & Learning page of 2.0.0: what it counts and what it says (2026-12-18)."""
import os
import re
import sys
import tkinter as tk
import unittest
from datetime import datetime
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


class _Window(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.geometry("1000x600")

    def tearDown(self):
        self.root.destroy()


class Workload(unittest.TestCase):
    """A temperature is judged against the workload of its own minute."""

    def setUp(self):
        from core.thermal_baseline import thermal_baseline
        self.tb = thermal_baseline

    def test_a_light_game_is_still_gaming(self):
        from core.monitor_facts import workload
        games = [(1000, 2000)]
        self.assertEqual(workload(1500, 20, 25, games, self.tb), "gaming")
        self.assertEqual(workload(2200, 5, 2, games, self.tb), "gaming", "the card is still warm right after")
        self.assertEqual(workload(2400, 5, 2, games, self.tb), "idle")
        self.assertEqual(workload(500, 20, 25, games, self.tb), self.tb.classify(20, 25))


class Firewall(unittest.TestCase):
    def state(self, private, public, domain=1, center="", now="private"):
        from core import windows_care as wc
        keys = dict(wc.PROFILES)
        on = {keys["private"]: private, keys["public"]: public, keys["domain"]: domain}

        def read(path, name):
            if path.startswith(wc._FW_POLICY) or name != "EnableFirewall":
                return None
            return on[path.rsplit("\\", 1)[1]]
        return wc.firewall(read=read, net=lambda: now, center=center)

    def test_states(self):
        self.assertEqual(self.state(1, 1)["state"], "on")
        self.assertEqual(self.state(0, 0, center="off")["state"], "off")
        self.assertEqual(self.state(0, 1, center="off")["state"], "part")
        self.assertEqual(self.state(None, None, None)["state"], "unknown")

    def test_another_makers_firewall_is_no_alarm(self):
        self.assertEqual(self.state(0, 0, center="on")["state"], "other")

    def test_nothing_is_written(self):
        src = open(os.path.join(ROOT, "core", "windows_care.py"), encoding="utf-8").read()
        for word in ("SetValue", "CreateKey", "netsh", "Set-NetFirewall", "KEY_WRITE", ".Install(", ".Download("):
            self.assertNotIn(word, src)


class Updates(_Window):
    def test_what_is_known_comes_first_and_the_full_answer_stays(self):
        from ui.pages import monitoring_stability as ms
        known = {"state": "asking", "checked": None, "last": None, "last_ts": None, "waiting": []}
        with mock.patch.object(ms._bg, "run"):
            v = ms.StabilityView(self.root, {}, None)
        v._set_updates(known)
        self.assertEqual(len(v.upd_parts), 1, "no badge yet")
        v._set_updates(dict(known, state="ok"))
        v._set_updates(known)                # a late quick answer changes nothing
        v._set_updates(None)
        self.assertTrue(v.upd_done)
        self.assertEqual(len(v.upd_parts), 2)


class Volts(unittest.TestCase):
    def test_each_failure_has_its_own_words(self):
        from ui.pages import monitoring_volts as mv
        from utils.i18n import t
        for st in ("absent", "no_server", "no_volts"):
            for key in ("volt_err_", "volt_fix_"):
                said = t("monitoring.deck." + key + st)
                self.assertNotIn("monitoring.deck", said)
        self.assertTrue(callable(mv.verdict))


class Words(unittest.TestCase):
    """Every text the new parts ask for is in both languages."""
    PARTS = {"ui/pages/monitoring_deck.py": ("k", "deck"), "ui/pages/monitoring_cards.py": ("k", "deck"),
             "ui/pages/monitoring_volts.py": ("k", "deck"), "ui/pages/monitoring_stability.py": ("c", "care"),
             "ui/components/daily_window.py": ("w", "progs")}

    def test_all_there(self):
        import json
        for lang in ("pl", "en"):
            d = json.load(open(os.path.join(ROOT, "locales", lang + ".json"), encoding="utf-8"))["monitoring"]
            for path, (fn, part) in self.PARTS.items():
                src = open(os.path.join(ROOT, path), encoding="utf-8").read()
                keys = {x for x in re.findall(r'(?<![\w.])' + fn + r'\(\s*"([a-z0-9_]+)"', src) if not x.endswith("_")}
                self.assertTrue(keys, path)
                self.assertEqual(sorted(x for x in keys if x not in d[part]), [], f"{lang} {path}")

    def test_lists_have_every_month_and_day(self):
        import json
        for lang in ("pl", "en"):
            d = json.load(open(os.path.join(ROOT, "locales", lang + ".json"), encoding="utf-8"))["monitoring"]["deck"]
            self.assertEqual([len(d[x].split(",")) for x in ("months", "months_gen", "weekdays")], [12, 12, 7])


class Calendar(_Window):
    def test_a_click_gives_the_day(self):
        from ui.pages.monitoring_cards import CalendarCard
        got = []
        cal = CalendarCard(self.root, got.append)
        self.root.update()
        today = datetime.now()
        cal.select(today.day)
        self.assertEqual(len(got), 1)
        self.assertIn(str(today.year), str(got[0]))


class DailyPrograms(_Window):
    def test_sorted_by_the_column_that_was_clicked(self):
        from ui.components import daily_window as dw
        rows = [{"name": "Beta", "exe": "b.exe", "days": 3, "ram_mb": 900, "cpu": 0.1},
                {"name": "Alpha", "exe": "a.exe", "days": 7, "ram_mb": 100, "cpu": 2.0}]
        with mock.patch.object(dw._bg, "run"):
            win = dw.open_daily(self.root, {"days": 7, "all": rows, "new": []})
            self.assertIs(dw.open_daily(self.root, {"days": 7, "all": rows}), win, "one window, not two")

            def first():
                todo = [win.list.winfo_children()[0]]
                while todo:
                    x = todo.pop()
                    if isinstance(x, tk.Label) and x.cget("text") in ("Alpha", "Beta"):
                        return x.cget("text")
                    todo += x.winfo_children()
            self.assertEqual(first(), "Beta")
            win.by("days")
            self.assertEqual(first(), "Alpha")
            win.by("name")
            self.assertEqual(first(), "Alpha")
            win.close()
            self.assertIsNone(dw._OPEN["w"])


class NoLoopAtAnyWidth(_Window):
    """Wrapped texts must not widen what they sit in: at some widths the two
    went on changing each other for ever and the window froze (2026-12-18)."""

    def test_tiles_settle(self):
        import faulthandler
        from ui.pages import monitoring_learn as ml
        from ui.pages.monitoring_deck import Tiles
        faulthandler.dump_traceback_later(60, exit=True)      # a loop ends here and not after ten minutes
        try:
            long = "cooler than before at the same load and a good deal longer than the tile"
            deck = Tiles(self.root, 4)
            for _cap, _val, sub in deck.cells:
                sub.config(text=long)
            box = tk.Frame(self.root)
            box.pack(fill="x")
            for i in range(6):
                ml._tile(box, i // 2, i % 2, "A TITLE", "a short while", long)
            ml._arrange(box)
            for w in range(300, 1400, 23):
                self.root.geometry(f"{w}x600")
                self.root.update()
                widths = {c[0].master.winfo_width() for c in deck.cells}
                self.assertLessEqual(max(widths) - min(widths), 8)
        finally:
            faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    unittest.main()
