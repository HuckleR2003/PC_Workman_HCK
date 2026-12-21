"""Benchmark (2.0.0, step 8): the plan, the points, this PC against itself,
the list, the stop at the limit, and that its minutes teach nothing."""
import gc
import os
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import bench_state, benchmark as bm, gpu_load  # noqa: E402

SHORT = {"cpu1": 1.0, "cpu": 1.5, "ram": 1.0, "long_cpu": 1.0, "check_ram": 0}


def row(ts, f=1.0, mode="all", **kw):
    """A result f times as fast as the reference PC."""
    parts = {"cpu": {"cpu1": 130.0 * f, "cpu": 1030.0 * f}, "ram": {"copy": 7.3 * f, "random": 86.0 * f}, "gpu": {"fps": 71.5 * f}}
    parts = {k: dict(v, score=bm.points(k, v)) for k, v in parts.items() if mode in ("all", k)}
    r = {"id": str(ts), "ts": float(ts), "engine": bm.engine_key(), "mode": mode, "minutes": 3, "seconds": 180.0, "parts": parts,
         "hold": {}, "why": "", "why_at": None, "bg": {"load": 2.0, "who": ""}, "ctx": {}, "peak": {}, "cpu_sum": {}, "gpu_why": "",
         "memory": None, "trace": []}
    r["score"] = bm.overall(parts) if mode == "all" else parts[mode]["score"]
    r.update(kw)
    return r


class Folder(unittest.TestCase):
    """Every test keeps its results in a folder of its own."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        for target, name in ((bm, "_path"), (bench_state, "_path")):
            p = mock.patch.object(target, name, lambda n=target.__name__: os.path.join(self.dir.name, n + ".json"))
            p.start()
            self.addCleanup(p.stop)


class ThePlan(unittest.TestCase):
    def test_the_time_is_kept_and_the_measuring_is_always_the_same(self):
        for mode in ("all", "cpu", "ram", "gpu"):
            first = {}
            for m in bm.MINUTES:
                steps = dict(bm.plan(mode, m))
                whole = sum(steps.values()) + bm.CALM_S
                self.assertLess(abs(whole - 60 * m), 10, f"{mode} {m} min takes {whole}")
                points = {k: v for k, v in steps.items() if k in ("cpu1", "cpu", "ram", "gpu")}
                self.assertEqual(points, first or points, "the points come from the same windows whatever the time")
                first = points

    def test_the_recommended_time_is_on_the_list(self):
        self.assertIn(bm.BEST_MINUTES, bm.MINUTES)
        self.assertEqual(bm.MODES[0], "all")


class ThePoints(unittest.TestCase):
    def test_twice_as_fast_is_twice_the_points(self):
        a, b = row(1), row(2, 2.0)
        for part in ("cpu", "ram", "gpu"):
            self.assertAlmostEqual(b["parts"][part]["score"] / a["parts"][part]["score"], 2.0, delta=0.02)
        self.assertAlmostEqual(b["score"] / a["score"], 2.0, delta=0.02)

    def test_a_missing_part_gives_no_overall_number(self):
        r = row(1)
        r["parts"].pop("gpu")
        self.assertIsNone(bm.overall(r["parts"]))


class AgainstItself(Folder):
    def test_first_usual_best_and_lower(self):
        said = lambda f, rows: bm.judge(row(100, f), rows, "en")
        self.assertIn("first result", said(1, [])["headline"])
        old = [row(3, 1.0), row(2, 1.01), row(1, 0.99)]
        self.assertIn("As usual", said(1.02, old)["headline"])
        self.assertIn("best result", said(1.10, old)["headline"])
        low = said(0.85, old)
        self.assertIn("below the usual", low["headline"])
        self.assertEqual(low["level"], "warn")

    def test_another_measuring_is_never_compared(self):
        other = row(1, engine="0/old")
        self.assertEqual(bm.earlier(row(5), [other]), [])
        self.assertIn("first result", bm.judge(row(5), [other], "en")["headline"])

    def test_noise_is_not_a_change(self):
        d = bm.compare(row(2, 1.01), row(1), "en")
        self.assertTrue(d["rows"])
        self.assertTrue(all(way == 0 for *_x, way in d["rows"]))
        self.assertTrue(all(way == 1 for *_x, way in bm.compare(row(2, 1.2), row(1), "en")["rows"]))

    def test_stopped_for_heat_says_so_first(self):
        v = bm.judge(row(5, why="cpu_heat", why_at=95.0), [], "en")
        self.assertEqual(v["level"], "bad")
        self.assertIn("95", v["headline"])

    def test_a_game_in_the_background_is_not_a_result(self):
        game = row(4, 0.6, bg={"load": 39.4, "who": "TransportFever2.exe", "gpu": 60.0}, hold={"cpu": 85.0})
        v = bm.judge(game, [row(1)], "en")
        self.assertIn("TransportFever2.exe", v["headline"])
        self.assertFalse([x for x in v["lines"] if "power limit" in x], "nothing is read from a disturbed run")
        clean = row(5)
        self.assertEqual([r["id"] for r in bm.earlier(clean, [game, row(1)])], ["1"])
        self.assertIn("As usual", bm.judge(clean, [game, row(1)], "en")["headline"])

    def test_both_languages_speak(self):
        for lang in ("pl", "en"):
            v = bm.judge(row(5, hold={"cpu": 80, "gpu": 99}), [row(1)], lang)
            self.assertTrue(v["headline"] and v["lines"])


class TheList(Folder):
    def test_remove_and_put_back(self):
        bm._save([row(3), row(2), row(1)])
        gone = bm.remove("2")
        self.assertEqual([r["id"] for r in bm.results()], ["3", "1"])
        bm.put_back(gone)
        self.assertEqual([r["id"] for r in bm.results()], ["3", "2", "1"])
        self.assertIsNone(bm.remove("77"))

    def test_the_list_has_an_end(self):
        bm._save([row(i) for i in range(200, 0, -1)])
        self.assertLessEqual(len(bm.results()), bm.KEEP)

    def test_my_pc_gets_one_line(self):
        self.assertEqual(bm.last_line("en"), "")
        bm._save([row(1)])
        self.assertIn("pts", bm.last_line("en"))


class TheRun(Folder):
    def run_it(self, mode="cpu", minutes=1, **kw):
        r = bm.Runner()
        self.assertTrue(r.start(mode, minutes, windows=kw.pop("windows", SHORT), folder=self.dir.name))
        self.addCleanup(r.stop)
        return r

    def test_processor_and_memory_give_points_and_are_saved(self):
        r = self.run_it("cpu")
        self.assertFalse(r.start("cpu", 1), "one run at a time")
        r.wait()
        got = r.state()["result"]
        self.assertGreater(got["parts"]["cpu"]["score"], 0)
        self.assertEqual(got["score"], got["parts"]["cpu"]["score"])
        self.assertEqual(bm.results()[0]["id"], got["id"])
        self.assertFalse(r.busy())

    def test_stop_ends_it_soon(self):
        r = self.run_it("cpu", windows={"cpu1": 30, "cpu": 30})
        time.sleep(1.0)
        t = time.time()
        r.stop()
        r.wait()
        self.assertLess(time.time() - t, 8)
        self.assertEqual(r.state()["why"], "user")

    def test_the_temperature_limit_stops_it(self):
        from core import stability_test as st
        real = st.take_sample

        def hot(*a, **k):
            s = real(*a, **k)
            s.update({"temp": 97.0, "temp_src": "sensor", "cpu_temp": 97.0, "cpu_temp_src": "sensor", "sensor": True})
            return s
        with mock.patch.object(st, "take_sample", hot):
            r = self.run_it("cpu", windows={"cpu1": 30, "cpu": 30})
            t = time.time()
            r.wait()
        self.assertEqual(r.state()["why"], "cpu_heat", r.state())
        self.assertLess(time.time() - t, 25)


class TheCard(unittest.TestCase):
    def test_without_a_driver_it_says_so_and_ends(self):
        with tempfile.TemporaryDirectory() as d:
            s = gpu_load.Scene(5, folder=d)
            with open(os.path.join(d, "scene.json"), "w", encoding="utf-8") as f:
                f.write('{"error": "driver"}')
            self.assertEqual(s.state().get("error"), "driver")
            self.assertIsNone(s.picture())

    def test_frames_per_second_come_from_the_asked_window(self):
        marks = [(i, 60 * i if i < 5 else 300 + 30 * (i - 5)) for i in range(11)]
        self.assertAlmostEqual(gpu_load.rate(marks, 5, 10), 30, delta=1)

    def test_the_program_has_its_own_door_for_the_scene(self):
        with open(os.path.join(ROOT, "startup.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("--gpu-scene", src)


class TeachesNothing(Folder):
    def test_active_now_and_a_moment_after(self):
        self.assertFalse(bench_state.active())
        bench_state.begin()
        self.assertTrue(bench_state.active())
        bench_state.end()
        self.assertTrue(bench_state.active(), "the PC is still warm")
        self.assertFalse(bench_state.active(time.time() + bench_state.COOL_S + 5))
        self.assertEqual(len(bench_state.spans()), 1)

    def test_everybody_who_learns_asks(self):
        for path in ("core/scheduler.py", "core/thermal_baseline.py", "core/live_collector.py", "hck_gpt/memory/proactive_monitor.py"):
            with open(os.path.join(ROOT, path), encoding="utf-8") as f:
                self.assertIn("bench_state", f.read(), path)


class ThePage(Folder):
    def test_it_builds_counts_and_lists(self):
        import tkinter as tk
        from ui.pages import benchmark_page as bp
        bm._save([row(time.time() - i * 86400, 1 - i / 100) for i in range(4)] + [row(1, mode="gpu")])
        root = tk.Tk()
        self.addCleanup(gc.collect)         # Tk objects die in this thread, not in a later worker
        self.addCleanup(root.destroy)
        root.geometry("1250x600")
        win = type("W", (), {})()
        win.content_area = root
        pg = bp.build(win)
        root.update()
        n = len(pg.rows)
        pg._drop(pg.rows[0]["id"])
        root.update()
        self.assertEqual(len(pg.rows), n - 1)
        pg._back()
        pg._open(pg.rows[-1])
        pg.flip_inside()
        root.update()
        self.assertEqual(pg.row["mode"], "gpu")
        for m in bm.MODES:
            pg._set_mode(m)
        pg._set_mode("all")

    def test_start_shows_the_run_and_stop_the_choice(self):
        import tkinter as tk
        from ui.pages import benchmark_page as bp
        root = tk.Tk()
        self.addCleanup(gc.collect)         # Tk objects die in this thread, not in a later worker
        self.addCleanup(root.destroy)
        win = type("W", (), {})()
        win.content_area = root
        fake = mock.Mock()
        fake.busy.return_value = False
        rest = {"phase": "idle", "mode": "cpu", "step": "", "steps": [], "done": [], "elapsed": 0, "total": 60, "parts": {}, "last": {}, "live": {},
                "result": None, "why": "", "progress": None}
        fake.state.return_value = rest
        with mock.patch.object(bm, "runner", fake):
            pg = bp.build(win)
            root.update()
            self.assertTrue(pg.setup.winfo_manager())
            pg._start()
            fake.start.assert_called_once()
            fake.busy.return_value = True
            for step in ("calm", "cpu1", "cpu", "ram", "gpu", "long_cpu", "check_ram"):
                fake.scene = None
                fake.state.return_value = dict(rest, phase="run", step=step, steps=["cpu1", "cpu", "ram", "gpu", "long_cpu", "check_ram"], done=["calm"])
                pg._tick_now()
                root.update()
            self.assertTrue(pg.live.winfo_manager())
            self.assertFalse(pg.setup.winfo_manager())
            pg._halt()
            fake.stop.assert_called_once()
            fake.busy.return_value = False
            fake.state.return_value = dict(rest, phase="done", why="user")
            pg._tick_now()
            self.assertTrue(pg.setup.winfo_manager())


class TheChat(Folder):
    def ask(self, text, lang="en"):
        from hck_gpt.intents.parser import intent_parser
        from hck_gpt.responses.builder import ResponseBuilder
        r = intent_parser.parse(text)
        self.assertEqual(r.intent, "bench_result", text)
        return "\n".join(ResponseBuilder()._resp_bench_result(r, lang))

    def test_the_last_result_and_the_change(self):
        self.assertIn("no result yet", self.ask("show the last benchmark"))
        bm._save([row(200, 1.2), row(100)])
        said = self.ask("show the last benchmark")
        self.assertIn(str(bm.results()[0]["score"]), said)
        self.assertIn("+20%", said)
        self.assertIn("[-> Benchmark]", said)

    def test_it_never_starts_the_load_itself(self):
        with mock.patch.object(bm.runner, "start") as start:
            self.assertIn("press START", self.ask("run a benchmark"))
        start.assert_not_called()

    def test_a_3d_test_is_recommended(self):
        self.assertIn("3DMark", self.ask("jaki benchmark 3d polecasz", "pl"))


if __name__ == "__main__":
    unittest.main()
