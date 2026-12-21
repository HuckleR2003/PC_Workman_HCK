"""tests.test_overclock_2_0
The Overclock page, the clock map, the recordings and the update window (2026-12-18).

Nothing here goes online, writes a clock or touches the user's files: the map
and the recordings live in a temporary folder, the live values are made up.
"""
import os
import shutil
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

os.environ.setdefault("PCW_DEBUG", "0")
if not os.environ.get("PCW_LOG_DIR"):
    os.environ["PCW_LOG_DIR"] = tempfile.mkdtemp(prefix="pcw_test_logs_")

from core import clock_map, clock_record, gpu_limits, oc_unlock, update_check


class _Files(unittest.TestCase):
    """The map and the recordings in a folder of their own."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for mod, name in ((clock_map, "map.json"), (clock_record, "rec.json")):
            p = mock.patch.object(mod, "_path", lambda n=name: os.path.join(self.tmp, n))
            p.start()
            self.addCleanup(p.stop)
        kept, clock_map._data = clock_map._data, None
        self.addCleanup(lambda: setattr(clock_map, "_data", kept))
        self.addCleanup(shutil.rmtree, self.tmp, True)


class Unlocked(unittest.TestCase):
    NAMES = (
        ("12th Gen Intel(R) Core(TM) i5-12400F", "B760", "locked"),
        ("Intel(R) Core(TM) i5-12600K", "Z690", "open"),
        ("Intel(R) Core(TM) i7-14700KF", "Z790", "open"),
        ("Intel(R) Core(TM) i7-12700H", "", "laptop"),
        ("AMD Ryzen 5 5600X 6-Core Processor", "B550", "open"),
        ("AMD Ryzen 7 5800X3D 8-Core Processor", "B550", "locked"),
        ("AMD Ryzen 7 7800X3D 8-Core Processor", "B650", "locked"),
        ("AMD Ryzen 7 9800X3D 8-Core Processor", "X870", "open"),
        ("Unknown CPU", "", ""),
    )

    def test_names(self):
        for name, chipset, want in self.NAMES:
            self.assertEqual(oc_unlock.check(name, chipset, False)["state"], want, name)

    def test_word_processor_is_not_ryzen_pro(self):
        self.assertNotEqual(oc_unlock.check("AMD Ryzen 5 5600X 6-Core PROCESSOR", "B550", False)["why"], "pro")

    def test_an_unlocked_processor_needs_the_board_too(self):
        self.assertTrue(oc_unlock.full(oc_unlock.check("Intel Core i5-12600K", "Z690", False)))
        self.assertFalse(oc_unlock.full(oc_unlock.check("Intel Core i5-12600K", "B760", False)))

    def test_both_languages_have_something_to_say(self):
        for name, chipset, _ in self.NAMES[:-1]:
            d = oc_unlock.check(name, chipset, False)
            for lang in ("pl", "en"):
                self.assertTrue(oc_unlock.head(d, lang) and oc_unlock.lines(d, lang), name)


class Moves(unittest.TestCase):
    GPU = {"power": 130.0, "power_min": 100.0, "power_max": 130.0}

    def _keys(self, d, gpu=None, ram=None, held=None):
        got = oc_unlock.best_moves(d, gpu or {}, ram or {}, held or {}, "pl")
        self.assertLessEqual(len(got), 3)
        return [m["key"] for m in got]

    def test_easiest_first(self):
        d = oc_unlock.check("Intel Core i5-12400F", "B760", False)
        ram = {"xmp_off": True, "running": 2133, "rated": 3200}
        self.assertEqual(self._keys(d, self.GPU, ram, {"gpu": {"limited": .42, "why": "power"}}), ["xmp", "uv", "record"])

    def test_heat_before_anything_on_a_hot_card(self):
        d = oc_unlock.check("Intel Core i5-12400F", "B760", False)
        self.assertEqual(self._keys(d, self.GPU, {}, {"gpu": {"limited": .2, "why": "thermal"}}), ["heat", "record"])

    def test_no_xmp_advice_on_a_board_that_cannot(self):
        d = oc_unlock.check("Intel Core i5-12400F", "H610", False)
        self.assertNotIn("xmp", self._keys(d, {}, {"xmp_off": True, "running": 2133, "rated": 3200}))

    def test_slider_below_its_end(self):
        self.assertIn("plimit", self._keys({}, dict(self.GPU, power=110.0)))

    def test_nothing_known_still_gives_a_start(self):
        self.assertEqual(self._keys({}), ["record"])

    def test_every_way_out_exists(self):
        from core.guides import load
        steps = {k: str(g) for k, g in load().items()}
        d = oc_unlock.check("AMD Ryzen 5 5600X", "B550", False)
        seen = []
        for held in ({"gpu": {"limited": .5, "why": "power"}}, {"gpu": {"limited": .5, "why": "thermal"}, "cpu": {"limited": .5, "why": "thermal"}}):
            for who in (d, {}):
                seen += oc_unlock.best_moves(who, {}, {"xmp_off": True, "running": 2133, "rated": 3200}, held, "en")
        for m in seen:
            if m["go"][0] == "guide":
                self.assertIn(m["go"][1], steps)
                if m["go"][2]:
                    self.assertIn(m["go"][2], steps[m["go"][1]])


class CardLimits(unittest.TestCase):
    def test_row(self):
        self.assertEqual(gpu_limits.parse_row("130.00, 130.00, 100.00, 130.00, 2130, 7001\n"),
                         {"power": 130.0, "power_default": 130.0, "power_min": 100.0, "power_max": 130.0, "clk_max": 2130.0, "mem_max": 7001.0})
        self.assertEqual(gpu_limits.parse_row("[N/A], [N/A], [N/A], [N/A], 1800, 6000"), {"clk_max": 1800.0, "mem_max": 6000.0})
        self.assertEqual(gpu_limits.parse_row(""), {})

    def test_temperatures(self):
        text = "GPU Shutdown Temp : 97 C\nGPU Slowdown Temp : 94 C\nGPU Target Temperature : 83 C\n"
        self.assertEqual(gpu_limits.parse_temps(text), {"t_target": 83.0, "t_slow": 94.0, "t_off": 97.0})
        self.assertEqual(gpu_limits.parse_temps("GPU Slowdown Temp : N/A"), {})


def _card(w=120.0, mhz=1900.0, load=97, limit=("power",)):
    return {"gpu_ok": True, "gpu_load": load, "gpu_power": w, "gpu_clk_gr": mhz, "gpu_temp": 66.0, "gpu_limit": list(limit),
            "gpu_limit_known": True, "cpu_load": 3.0, "cpu_mhz": 3000.0}


class Map(_Files):
    def test_only_work_is_drawn(self):
        clock_map.add(_card(load=5), 2.0)
        self.assertEqual(clock_map.view("gpu")["busy"], 0)
        clock_map.add(_card(), 2.0)
        self.assertEqual(clock_map.view("gpu")["busy"], 2.0)

    def test_facts(self):
        for _ in range(300):
            clock_map.add(_card(), 2.0)
        for _ in range(100):
            clock_map.add(_card(80.0, 1700.0, limit=()), 2.0)
        v = clock_map.view("gpu")
        f = clock_map.facts(v)
        self.assertAlmostEqual(f["x"], 120, delta=5)
        self.assertAlmostEqual(f["y"], 1900, delta=15)
        self.assertEqual(f["why"], "power")
        self.assertAlmostEqual(f["limited"], .75, delta=.02)
        c = clock_map.curve(v)
        self.assertEqual(c, sorted(c))
        self.assertLess(c[0][1], c[-1][1])

    def test_kept_between_starts(self):
        for _ in range(50):
            clock_map.add(_card(), 2.0)
        clock_map.save()
        clock_map._data = None
        self.assertEqual(clock_map.view("gpu")["busy"], 100.0)

    def test_broken_file_is_an_empty_map(self):
        with open(clock_map._path(), "w", encoding="utf-8") as fh:
            fh.write('{"gpu": {"cells": {"a": 1}, "busy": "x"}, "cpu": 7}')
        self.assertEqual(clock_map.view("gpu")["cells"], {})
        self.assertEqual(clock_map.view("cpu")["cells"], {})

    def test_start_over_touches_one_part(self):
        clock_map.add(dict(_card(), cpu_load=60.0), 2.0)
        clock_map.forget("gpu")
        self.assertEqual(clock_map.view("gpu")["busy"], 0)
        self.assertGreater(clock_map.view("cpu")["busy"], 0)

    def test_history_is_marked_as_coarse(self):
        v = clock_map.from_history([{"cpu_load": 40.0, "cpu_mhz": 4000.0 + i % 90} for i in range(60)])
        self.assertTrue(v["coarse"])
        self.assertTrue(v["cells"])


class Recording(_Files):
    def _run(self, feed):
        it, n = iter(feed), [0.0]

        def live():
            n[0] += 1
            s = next(it, None)
            return {} if s is None else dict(s, ts=n[0])
        r = clock_record.Recorder(live, lambda: (60.0, "Some Game"), sleep=lambda t: None)
        self.assertTrue(r.start(20, "before"))
        r._thread.join(20)
        return r.state()

    def test_waits_for_work_and_saves(self):
        st = self._run([_card(load=2)] * 5 + [_card()] * 10)
        self.assertEqual(st["phase"], "done")
        rec = clock_record.records()[0]
        self.assertEqual((rec["note"], rec["game"], rec["v"]["fps"]), ("before", "Some Game", 60.0))
        self.assertEqual(rec["v"]["gpu_held"], 100)
        self.assertNotIn("cpu_temp", rec["v"])              # nobody measured it
        clock_record.remove(rec["id"])
        self.assertEqual(clock_record.records(), [])

    def test_gives_up_when_nothing_happens(self):
        st = self._run([_card(load=2)] * 5)
        self.assertEqual((st["phase"], st["why"]), ("failed", "nothing"))

    def test_game_closed_half_way(self):
        st = self._run([_card()] * 4)
        self.assertEqual((st["phase"], st["why"]), ("failed", "stopped"))
        self.assertEqual(clock_record.records(), [])

    def test_an_estimated_temperature_is_not_recorded(self):
        self.assertIsNone(clock_record.take(dict(_card(), cpu_temp=60.0, cpu_temp_src="estimate"))["cpu_temp"])
        self.assertEqual(clock_record.take(dict(_card(), cpu_temp=60.0, cpu_temp_src="sensor"))["cpu_temp"], 60.0)

    def test_verdicts(self):
        base = dict(fps=60.0, gpu_clk_gr=1900.0, gpu_temp=70.0, gpu_power=130.0, gpu_load=97.0)

        def tone(**kw):
            return clock_record.compare({"v": base, "game": "a"}, {"v": dict(base, **kw), "game": "a"}, "en")["tone"]
        self.assertEqual(tone(gpu_temp=64.0, gpu_power=112.0), "good")
        self.assertEqual(tone(fps=66.0), "good")
        self.assertEqual(tone(fps=50.0), "bad")
        self.assertEqual(tone(gpu_temp=76.0), "bad")
        self.assertEqual(tone(fps=60.4), "same")
        self.assertTrue(clock_record.compare({"v": base, "game": "a"}, {"v": base, "game": "b"}, "pl")["note"])


class Notes(unittest.TestCase):
    def test_points_of_a_release(self):
        body = "# 2.0.1\n- **Faster start.** Opens at once.\n* [Clock map](https://x.y) for `AMD`\n- Tests: many\ntext\n- " + "word " * 60
        got = update_check.notes(body)
        self.assertEqual(got[:2], ["Faster start. Opens at once.", "Clock map for AMD"])
        self.assertLessEqual(len(got[2]), 152)
        self.assertEqual(update_check.notes(""), [])

    def test_only_our_own_pages_are_opened(self):
        own = f"https://github.com/{update_check.REPO}/releases/tag/v9"
        self.assertEqual(update_check.safe_url(own), own)
        for bad in ("https://example.com/x.exe", "file:///c:/x", None, f"https://github.com.evil.io/{update_check.REPO}/"):
            self.assertEqual(update_check.safe_url(bad), update_check.RELEASES_URL)


def _texts(w):
    out = []
    for c in w.winfo_children():
        if isinstance(c, tk.Label):
            out.append(str(c.cget("text")))
        out += _texts(c)
    return out


class Screens(_Files):
    def setUp(self):
        super().setUp()
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest(str(e))
        self.root.geometry("1250x600")
        self.addCleanup(self.root.destroy)
        for mod, name, value in ((gpu_limits, "read", {"power": 130.0, "power_min": 100.0, "power_max": 130.0, "clk_max": 2130.0}),
                                 (oc_unlock, "current", oc_unlock.check("Intel Core i5-12600K", "Z690", False))):
            p = mock.patch.object(mod, name, lambda v=value: dict(v))
            p.start()
            self.addCleanup(p.stop)

    def _pump(self, until, seconds=15):
        end = time.time() + seconds
        while time.time() < end and not until():
            self.root.update()
            time.sleep(.02)
        self.root.update()

    def test_overclock_page(self):
        from ui.pages import overclock_lab as ol

        class Win:
            current_view = "overclock"
        win = Win()
        win.root, win.content_area = self.root, tk.Frame(self.root)
        win.content_area.pack(fill="both", expand=True)
        with mock.patch.object(ol, "_snap", lambda: _card()), mock.patch.object(ol, "_bucket_stats", lambda: {}):
            ol.build(win)
            pg = win._overclock_page
            self._pump(lambda: pg.oc and hasattr(pg, "_moves_key"))
            self.assertEqual(pg.k_cpu.sign, "K")
            self.assertEqual(pg.k_gpu.head, "100-130 W")
            pg.k_cpu._to(True)
            self.assertIsNotNone(pg.hint.box)
            pg.k_cpu._to(False)
            self.assertIsNone(pg.hint.box)
            a = dict(fps=60.0, gpu_clk_gr=1900.0, gpu_temp=70.0, gpu_power=130.0)
            clock_record._save([{"id": "2", "ts": 2.0, "note": "b", "v": dict(a, gpu_temp=62.0)}, {"id": "1", "ts": 1.0, "note": "a", "v": a}])
            pg.pick = []
            pg._records()
            self.assertIn("62°C", _texts(pg.cmp))
            pg._drop("1")
            self.assertEqual(len(clock_record.records()), 1)
            for _ in range(50):
                clock_map.add(_card(), 2.0)
            pg._reset()
            self.assertGreater(clock_map.view("gpu")["busy"], 0)        # the first click only asks
            pg._reset()
            self.assertEqual(clock_map.view("gpu")["busy"], 0)

    def test_update_window(self):
        from ui.components.update_window import LOOK, UpdateWindow
        with mock.patch.object(update_check, "_path", lambda: os.path.join(self.tmp, "update.json")), \
                mock.patch.object(update_check, "check_now") as ask:
            app = mock.Mock(root=self.root)
            u = UpdateWindow(app, auto_check=True)
            self._pump(lambda: False, .5)
            ask.assert_not_called()                     # no consent yet: nothing on its own
            for st in LOOK:
                u.show(st, {"latest": "9.9.9", "published": "2027-01-01", "body": "- one point here", "checked_at": "2027-01-01 10:00"})
                self._pump(lambda: False, .1)
            ask.return_value = {"status": "newer", "latest": "9.9.9", "body": "- one point here", "url": "https://example.com/x.exe"}
            u.check()
            self._pump(lambda: u.state == "newer")
            self.assertEqual(u.state, "newer")
            self.assertIn("one point here", _texts(u.body))
            with mock.patch("webbrowser.open") as op:
                u.open_release()
            op.assert_called_once_with(update_check.RELEASES_URL)
            u.close()


if __name__ == "__main__":
    unittest.main()
