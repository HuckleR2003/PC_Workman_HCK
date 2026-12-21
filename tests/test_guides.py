# tests/test_guides.py
"""The step-by-step guides (2026-12-18): core/guides.py, core/guide_checks.py,
ui/pages/guides_page.py and the chat answer. What must never break:

  * a step the program cannot see is never green, and a check that fails is
    "I do not know", not "fine";
  * a step may only open something from the closed list;
  * the user's ticks survive, keep their date and are never lost to a check;
  * every text exists in both languages;
  * the checks run off the UI thread.
"""
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import guide_checks as gc
from core import guides as G


class _Clean(unittest.TestCase):
    """A progress file of its own, nothing remembered from the real PC."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        p = mock.patch.object(G, "_path", lambda: os.path.join(self.dir.name, "guide_progress.json"))
        p.start()
        self.addCleanup(p.stop)
        G.forget()
        self.addCleanup(G.forget)

    def checks(self, **by_step):
        """Replace the checks: ram_restart=result puts it under "ram.restart"."""
        new = {k.replace("_", ".", 1): (lambda v=v: v) for k, v in by_step.items()}
        p = mock.patch.object(gc, "CHECKS", new)
        p.start()
        self.addCleanup(p.stop)


class Texts(unittest.TestCase):

    def test_five_guides_with_both_languages(self):
        self.assertEqual(tuple(G.load()), G.ORDER)
        for g, d in G.load().items():
            for part in [d["title"], d["intro"], d["skip"]] + [x[k] for x in d["stages"] for k in ("title", "time")]:
                self.assertTrue(part["pl"] and part["en"], g)
            for s in d["steps"]:
                for k in ("title", "text"):
                    self.assertTrue(s[k]["pl"] and s[k]["en"], s["id"])
                    self.assertNotRegex(s[k]["pl"] + s[k]["en"], r"[–—<>]", s["id"])
                if s["measured"]:
                    self.assertTrue(s["measured"]["pl"] and s["measured"]["en"] and s["measured"]["url"].startswith("https://"))

    def test_ids_belong_to_their_guide_and_never_repeat(self):
        ids = [s["id"] for g in G.ORDER for s in G.load()[g]["steps"]]
        self.assertEqual(len(ids), len(set(ids)))
        for g in G.ORDER:
            for s in G.load()[g]["steps"]:
                self.assertEqual(G.guide_of(s["id"]), g)

    def test_these_ids_are_in_peoples_progress_files(self):
        """A renamed step would lose the tick of everyone who did it."""
        ids = {s["id"] for g in G.ORDER for s in G.load()[g]["steps"]}
        for i in ("ram.restart", "ram.browser", "ram.speed", "cpu.dust", "gpu.cap", "disk.backup", "xmp.save"):
            self.assertIn(i, ids)

    def test_every_stage_has_steps_and_every_step_a_stage(self):
        for g, d in G.load().items():
            self.assertEqual({s["stage"] for s in d["steps"]}, set(range(len(d["stages"]))) if d["stages"] else {None}, g)

    def test_checks_and_buttons_point_at_real_steps(self):
        ids = {s["id"] for g in G.ORDER for s in G.load()[g]["steps"]}
        self.assertLessEqual(set(gc.CHECKS), ids)
        self.assertLessEqual(set(G.GO), ids)

    def test_the_slow_ones_exist(self):
        names = {f.__name__ for f in gc.CHECKS.values()}
        self.assertLessEqual(set(G.SLOW) | set(G.WAIT), names)

    def test_guides_on_the_website_exist(self):
        from hck_gpt.guide_links import IN_APP, SITE, url_for
        docs = os.path.join(G._ROOT, "docs", "guides")
        if not os.path.isdir(docs):
            self.skipTest("no docs folder")
        slugs = {d["guide"] for d in G.load().values()} | set(IN_APP)
        slugs |= {s["more"]["slug"] for d in G.load().values() for s in d["steps"] if s["more"]}
        for slug in slugs:
            for lang in ("pl", "en"):
                page = url_for(slug, lang)[len(SITE):]
                page = os.path.join(docs, *(page + "index.html" if page.endswith("/") else page).split("/"))
                self.assertTrue(os.path.isfile(page), page)


class Opening(unittest.TestCase):

    def test_only_the_closed_list(self):
        opened = []
        for bad in ("cmd.exe", "powershell.exe", r"C:\Windows\System32\cmd.exe", "ms-settings:", "https://x.y", "", None,
                    "taskmgr.exe /x"):
            self.assertFalse(G.open_target(bad, opened.append))
        self.assertEqual(opened, [])

    def test_every_step_opens_something_from_it(self):
        for g in G.ORDER:
            for s in G.load()[g]["steps"]:
                if s["open"]:
                    self.assertIn(s["open"], G.OPENS, s["id"])

    def test_programs_start_from_system32(self):
        opened = []
        self.assertTrue(G.open_target("taskmgr.exe", opened.append))
        self.assertTrue(opened[0].lower().endswith(r"\system32\taskmgr.exe"))


class States(_Clean):

    def test_nothing_read_means_nothing_green(self):
        v = G.view("ram", {})
        self.assertEqual((v["done"], v["checked"], v["todo"]), (0, 0, 0))
        self.assertTrue(all(r["state"] == "open" for r in v["rows"]))

    def test_a_check_that_fails_is_unknown(self):
        def boom():
            raise OSError("no")
        with mock.patch.object(gc, "CHECKS", {"ram.restart": boom}):
            self.assertIsNone(G.check("ram.restart"))

    def test_a_number_to_look_at_is_not_green(self):
        self.assertEqual(G.state_of("ram.who", gc.R("info", "a", "b"), {}), "open")

    def test_not_for_this_pc_is_left_out_of_the_count(self):
        v = G.view("gpu", {"gpu.right": gc.R("na", "a", "b"), "gpu.hz": gc.R("ok", "a", "b")})
        self.assertEqual((v["total"], v["na"], v["done"]), (19, 1, 1))

    def test_a_problem_wins_over_a_tick(self):
        G.tick("ram.speed")
        self.assertEqual(G.state_of("ram.speed", gc.R("todo", "a", "b"), G.progress()), "todo")

    def test_tick_and_untick(self):
        G.tick("ram.browser", now=1000.0)
        self.assertEqual(G.progress()["ticks"], {"ram.browser": 1000.0})
        self.assertEqual(G.view("ram", {})["yours"], 1)
        G.tick("ram.browser", False)
        self.assertEqual(G.view("ram", {})["yours"], 0)

    def test_a_problem_that_went_away_keeps_its_date(self):
        now = {"r": gc.R("todo", "a", "b")}
        with mock.patch.object(gc, "CHECKS", {"ram.speed": lambda: now["r"]}):
            G.check("ram.speed", force=True, now=100.0)
            self.assertNotIn("ram.speed", G.progress().get("fixed") or {})
            now["r"] = gc.R("ok", "a", "b")
            G.check("ram.speed", force=True, now=200.0)
            self.assertEqual(G.progress()["fixed"]["ram.speed"], 200.0)
            G.check("ram.speed", force=True, now=300.0)          # the date does not move
            self.assertEqual(G.progress()["fixed"]["ram.speed"], 200.0)
            now["r"] = gc.R("todo", "a", "b")                    # it came back
            G.check("ram.speed", force=True, now=400.0)
            self.assertNotIn("ram.speed", G.progress()["fixed"])

    def test_always_fine_is_not_called_fixed(self):
        self.checks(ram_speed=gc.R("ok", "a", "b"))
        G.check("ram.speed")
        self.assertIsNone(G.view("ram", {"ram.speed": gc.R("ok", "a", "b")})["rows"][0]["fixed"])
        self.assertFalse(G.progress().get("fixed"))

    def test_what_the_program_saw_goes_first(self):
        v = G.view("ram", {"ram.speed": gc.R("todo", "a", "b")})
        self.assertEqual(v["first"][0]["step"]["id"], "ram.speed")

    def test_disk_keeps_its_order_copy_first(self):
        v = G.view("disk", {"disk.clean": gc.R("todo", "a", "b")})
        self.assertEqual(v["first"][0]["step"]["id"], "disk.backup")

    def test_run_reads_the_slow_ones_last_and_reports_each(self):
        got = []
        self.checks()
        out = G.run("ram", lambda i, r: got.append(i))
        self.assertEqual(sorted(got), sorted(s["id"] for s in G.load()["ram"]["steps"]))
        self.assertEqual(set(out), set(got))
        self.assertEqual(G.counts("ram"), {"done": 0, "total": 20, "todo": 0})

    def test_a_stopped_run_keeps_the_old_counts(self):
        self.checks()
        G.run("ram", stop=lambda: True)
        self.assertIsNone(G.counts("ram"))

    def test_quick_does_not_ask_the_slow_ones(self):
        def updates():
            raise AssertionError("asked")
        with mock.patch.object(gc, "CHECKS", {"ram.updates": updates}):
            with mock.patch.object(G, "_log") as log:
                self.assertIsNone(G.quick("ram")["ram.updates"])
                log.warning.assert_not_called()


class ComingBack(_Clean):
    """A visit reads this PC again; only the heavy reading may wait."""

    def test_a_visit_forgets_everything_but_the_heavy_one(self):
        asked = []

        def startup():
            asked.append("startup")
            return gc.R("todo", "a", "b")

        def disk_clean():
            asked.append("clean")
            return gc.R("ok", "a", "b")
        with mock.patch.object(gc, "CHECKS", {"ram.startup": startup, "disk.clean": disk_clean}):
            for _ in range(2):
                G.check("ram.startup"), G.check("disk.clean")
            self.assertEqual(asked, ["startup", "clean"])
            G.forget(visit=True)
            G.check("ram.startup"), G.check("disk.clean")
            self.assertEqual(asked, ["startup", "clean", "startup"])
            G.drop("disk.clean")
            G.check("disk.clean")
            self.assertEqual(asked[-1], "clean")
            G.forget()
            G.check("disk.clean")
            self.assertEqual(asked.count("clean"), 3)

    def test_a_light_run_counts_with_the_last_heavy_answer(self):
        calls = []

        def disk_clean():
            calls.append(1)
            return gc.R("ok", "a", "b")
        with mock.patch.object(gc, "CHECKS", {"disk.clean": disk_clean}):
            G.run("disk", light=True)
            self.assertEqual((calls, G.counts("disk")["done"]), ([], 0))
            G.run("disk")
            self.assertEqual((len(calls), G.counts("disk")["done"]), (1, 1))
            G.forget()
            G.run("disk", light=True)
            self.assertEqual((len(calls), G.counts("disk")["done"]), (1, 1))


class BeforeAfter(_Clean):

    def _with(self, numbers):
        p = mock.patch.object(G, "number", lambda g, since, until=None: numbers.get("v"))
        p.start()
        self.addCleanup(p.stop)

    def test_the_number_from_before_is_kept_once(self):
        n = {"v": 80.0}
        self._with(n)
        G._start("ram", now=1000.0)
        n["v"] = 60.0
        G._start("ram", now=2000.0)
        self.assertEqual(G.progress()["before"]["ram"], {"ts": 1000.0, "value": 80.0})
        self.assertIsNone(G.before_after("ram")["after"])        # nothing was changed yet

    def test_after_a_tick_it_compares(self):
        n = {"v": 80.0}
        self._with(n)
        G._start("ram", now=1000.0)
        G.tick("ram.browser", now=2000.0)
        n["v"] = 70.0
        d = G.before_after("ram", now=90000.0)
        self.assertEqual((d["before"], d["after"], d["better"]), (80.0, 70.0, True))
        n["v"] = 79.0
        self.assertIsNone(G.before_after("ram")["better"])       # one percent is noise
        n["v"] = None
        self.assertIsNone(G.before_after("ram")["after"])        # too few minutes yet

    def test_more_free_space_is_better(self):
        n = {"v": 50.0}
        self._with(n)
        G._start("disk", now=1000.0)
        G.tick("disk.clean", now=2000.0)
        n["v"] = 65.0
        self.assertTrue(G.before_after("disk")["better"])

    def test_measure_from_today(self):
        n = {"v": 80.0}
        self._with(n)
        G._start("ram", now=1000.0)
        G.tick("ram.browser", now=2000.0)
        n["v"] = 70.0
        G.restart_measuring("ram")
        d = G.before_after("ram")
        self.assertEqual((d["before"], d["changed"]), (70.0, None))

    def test_unknown_column_is_refused(self):
        self.assertEqual(gc.minutes("1; DROP TABLE minute_stats", 0), [])


class Checks(unittest.TestCase):
    """The rules behind the states, without this PC."""

    def test_polish_forms(self):
        f = lambda n: gc.pl_n(n, "program", "programy", "programów")
        self.assertEqual([f(n) for n in (1, 2, 5, 12, 22, 25, 101, 112)],
                         ["program", "programy", "programów", "programów", "programy", "programów", "programów", "programów"])

    def test_cable(self):
        card = [{"primary": True, "adapter": "NVIDIA GeForce RTX 3050"}]
        built = [{"primary": True, "adapter": "Intel(R) UHD Graphics 770"}]
        self.assertEqual(gc.gpu_cable(card, "RTX 3050", False)["state"], "ok")
        self.assertEqual(gc.gpu_cable(built, "NVIDIA GeForce RTX 3050", False)["state"], "todo")
        self.assertEqual(gc.gpu_cable(built, "Intel(R) UHD Graphics 770", False)["state"], "info")
        self.assertEqual(gc.gpu_cable([{"primary": True, "adapter": "AMD Radeon(TM) Graphics"}], "AMD Radeon RX 6600", False)["state"], "todo")
        self.assertEqual(gc.gpu_cable([{"primary": True, "adapter": "AMD Radeon RX 6600"}], "", False)["state"], "ok")
        self.assertEqual(gc.gpu_cable(built, "NVIDIA GeForce RTX 3050", True)["state"], "na")

    def test_refresh_rate(self):
        def s(hz, best, primary=True):
            return {"primary": primary, "w": 1920, "h": 1080, "hz": hz, "best": best}
        self.assertEqual(gc.gpu_hz([s(60, 144)])["state"], "todo")
        self.assertEqual(gc.gpu_hz([s(144, 144)])["state"], "ok")
        self.assertEqual(gc.gpu_hz([s(59, 60)])["state"], "ok")
        # an old second screen at 60 of 75 Hz is not a problem, a fast one is
        self.assertEqual(gc.gpu_hz([s(60, 60), s(60, 75, False)])["state"], "ok")
        self.assertEqual(gc.gpu_hz([s(60, 60), s(60, 165, False)])["state"], "todo")

    def test_worn_intel(self):
        old, new = {"date": "06/10/2024"}, {"date": "11/05/2024"}
        for cpu in ("13th Gen Intel(R) Core(TM) i9-13900K", "Intel(R) Core(TM) i7-14700KF", "13th Gen Intel(R) Core(TM) i5-13600K"):
            self.assertEqual(gc.cpu_bios(cpu, old)["state"], "todo", cpu)
            self.assertEqual(gc.cpu_bios(cpu, new)["state"], "ok", cpu)
        for cpu in ("12th Gen Intel(R) Core(TM) i5-12400F", "13th Gen Intel(R) Core(TM) i5-13400F",
                    "13th Gen Intel(R) Core(TM) i7-13700H", "AMD Ryzen 5 5600X"):
            self.assertEqual(gc.cpu_bios(cpu, old)["state"], "info", cpu)
        self.assertIsNone(gc.cpu_bios("x", {"date": ""}))

    def test_eco_mode_is_for_ryzen(self):
        with mock.patch.object(gc, "_laptop", lambda: False):
            self.assertEqual(gc.cpu_eco("Intel Core i5")["state"], "na")
            self.assertIsNone(gc.cpu_eco("AMD Ryzen 7 7700X"))

    def test_heat_that_slowed_the_processor(self):
        self.assertEqual(gc.cpu_throttle({"cpu:thermal": {"secs": 400}})["state"], "todo")
        self.assertEqual(gc.cpu_throttle({"cpu:power": {"secs": 400}})["state"], "info")
        self.assertIsNone(gc.cpu_throttle({"gpu:thermal": {"secs": 400}}))

    def test_memory_speed(self):
        def say(**f):
            with mock.patch.object(gc, "ram_facts", lambda: f):
                return gc.memory_speed()
        self.assertEqual(say(running=2133, rated=3200, xmp_off=True, used=1, free=1)["state"], "todo")
        self.assertEqual(say(running=3200, rated=3200, xmp_off=False, used=2, free=0)["state"], "ok")
        self.assertEqual(say(running=3200, rated=None, used=2, free=0)["state"], "info")
        self.assertIsNone(say())

    def test_memory_test_result(self):
        day = datetime(2026, 12, 1)
        self.assertIsNone(gc.ram_test(lambda: ()))
        self.assertEqual(gc.ram_test(lambda: (day, "ok"))["state"], "ok")
        self.assertEqual(gc.ram_test(lambda: (day, "errors"))["state"], "todo")

    def test_bitlocker(self):
        self.assertIsNone(gc.xmp_key(lambda: None))
        self.assertEqual(gc.xmp_key(lambda: 2)["state"], "ok")
        self.assertEqual(gc.xmp_key(lambda: 1)["state"], "info")       # the user must find the key

    def test_pool_of_drivers(self):
        gb = 1024 ** 3
        self.assertEqual([gc.ram_pool(lambda b=b: b * gb)["state"] for b in (0.5, 1.5, 3)], ["ok", "info", "todo"])
        self.assertIsNone(gc.ram_pool(lambda: None))

    def test_resizable_bar(self):
        out = ("    FB Memory Usage\n        Total                  : 8192 MiB\n        Used                   : 900 MiB\n"
               "    BAR1 Memory Usage\n        Total                  : {} MiB\n"
               "    Conf Compute Protected Memory Usage\n        Total                  : 0 MiB\n")
        self.assertEqual(gc.gpu_rebar(lambda: gc.parse_bar1(out.format(8192)))["state"], "ok")
        self.assertEqual(gc.gpu_rebar(lambda: gc.parse_bar1(out.format(256)))["state"], "info")
        self.assertIsNone(gc.gpu_rebar(lambda: gc.parse_bar1("")))

    def test_drive_care(self):
        with mock.patch.object(gc, "_reg", lambda *a: 0):
            self.assertEqual(gc.disk_trim(lambda: (True, "11.12.2026"))["state"], "ok")
            self.assertEqual(gc.disk_trim(lambda: (False, ""))["state"], "todo")
            self.assertIsNone(gc.disk_trim(lambda: None))
        with mock.patch.object(gc, "_reg", lambda *a: 1):
            self.assertEqual(gc.disk_trim(lambda: (True, ""))["state"], "todo")

    def test_every_answer_has_both_languages_and_a_known_state(self):
        src = open(gc.__file__, encoding="utf-8").read()
        for state in re.findall(r'\bR\("(\w+)"', src):
            self.assertIn(state, ("ok", "todo", "info", "na"))


class Chat(_Clean):

    def _say(self, text, lang="pl"):
        from hck_gpt.responses.r_step_guide import StepGuideResponses

        class B(StepGuideResponses):
            PREFIX = "hck_GPT:"
        return B()._resp_step_guide(mock.Mock(raw_text=text), lang)

    def test_routing(self):
        from hck_gpt.intents.semantic_rules import route_semantic
        for q in ("poradnik ram", "xmp krok po kroku", "pełny poradnik karty graficznej", "ram guide",
                  "co mi jeszcze zostało do zrobienia z pamięcią", "gpu step by step"):
            self.assertEqual(route_semantic(q), "step_guide", q)
        for q in ("Jak poprawić: pamięć ram? Prowadź mnie krok po kroku.", "czy xmp jest włączony", "poradnik",
                  "jak wyczyścić kartę graficzną krok po kroku", "optymalizacja krok po kroku", "ile mam ramu"):
            self.assertNotEqual(route_semantic(q), "step_guide", q)

    def test_three_problems_mean_the_full_process(self):
        bad = gc.R("todo", "źle", "bad")
        self.checks(ram_startup=bad, ram_speed=bad, ram_pagefile=bad)
        out = "\n".join(self._say("poradnik ram"))
        self.assertIn("Polecam pełny proces", out)
        self.assertIn("[-> RAM guide]", out)

    def test_one_problem_means_the_short_one(self):
        self.checks(ram_startup=gc.R("todo", "źle", "bad"))
        self.assertIn("Wystarczy proces podstawowy", "\n".join(self._say("poradnik ram")))

    def test_nothing_wrong_means_leave_it(self):
        self.checks()
        self.assertIn("zostaw go w spokoju", "\n".join(self._say("poradnik ram")))

    def test_the_full_one_names_every_stage(self):
        self.checks()
        out = "\n".join(self._say("show me all the steps for ram", "en"))
        for s in G.load()["ram"]["stages"]:
            self.assertIn(s["title"]["en"], out)

    def test_links_are_registered(self):
        src = open(os.path.join(G._ROOT, "ui", "windows", "main_window_expanded.py"), encoding="utf-8").read()
        from hck_gpt.responses.r_step_guide import LINK
        from hck_gpt.responses.r_health_fix import GUIDE
        from hck_gpt.guide_links import IN_APP
        for name in set(LINK.values()) | set(GUIDE.values()) | set(IN_APP.values()):
            self.assertIn(f'"{name}"', src)


class Page(_Clean):

    def setUp(self):
        super().setUp()
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError as ex:
            self.skipTest(str(ex))
        self.root.geometry("1000x640+0+0")
        self.addCleanup(self._close)
        self.threads = set()

        def who():
            self.threads.add(threading.current_thread() is threading.main_thread())
            return gc.R("todo", "Twoja pamięć jest wolna.", "Your memory is slow.")
        p = mock.patch.object(gc, "CHECKS", {"ram.speed": who, "ram.restart": lambda: gc.R("ok", "Dzisiaj.", "Today.")})
        p.start()
        self.addCleanup(p.stop)
        from ui.pages.guides_page import GuidesPage
        self.app = mock.Mock(root=self.root, gpt_panel=None)
        self.page = GuidesPage(self.app, self.root, "ram")
        self._until(lambda: not self.page.reading)

    def _until(self, ok, limit=15):
        end = time.time() + limit
        while time.time() < end and not ok():
            self.root.update()
            time.sleep(0.01)
        self.root.update()

    def _close(self):
        try:
            self.root.destroy()
        except Exception:
            pass

    def test_rows_light_up_and_the_checks_stay_off_the_ui_thread(self):
        self.assertFalse(self.page.reading)
        self.assertEqual(self.threads, {False})
        self.assertEqual(self.page.rows["ram.restart"].mark.state, "ok")
        self.assertEqual(self.page.rows["ram.speed"].mark.state, "todo")
        self.assertEqual(self.page.rows["ram.browser"].mark.state, "open")

    def test_the_other_tabs_get_their_numbers_without_a_click(self):
        self._until(lambda: not self.page._behind)
        for g in G.ORDER:
            self.assertIsNotNone(G.counts(g), g)
            self.assertIn(str(G.counts(g)["total"]), self.page.tab[g][2].cget("text"))

    def test_coming_back_from_windows_reads_again(self):
        self._until(lambda: not self.page._behind)
        no, main = self.page.run_no, mock.Mock()
        main.winfo_toplevel.return_value = self.page.root.winfo_toplevel()
        with mock.patch.object(G, "open_target", return_value=True), \
                mock.patch.object(self.page.root, "focus_displayof", side_effect=[None] + [main] * 40):
            self.page.open_windows("ms-settings:startupapps")
            self._until(lambda: self.page.run_no > no, 5)
        self.assertEqual(self.page.run_no, no + 1)
        self.assertIsNone(self.page._away)

    def test_keep_takes_one_program_off_the_step(self):
        from core import kept_programs as kp
        left = ["Alpha", "Beta"]

        def unused():
            rows = [{"name": n, "bytes": 5 << 30, "pl": "x", "en": "x"} for n in left]
            return {**gc.R("todo" if rows else "ok", "a", "b"), "items": rows, "kept": 2 - len(rows)}
        with mock.patch.object(gc, "CHECKS", {"ram.uninstall": unused}), \
                mock.patch.object(kp, "keep", side_effect=lambda n, on=True: left.remove(n)):
            self.page.again()
            self._until(lambda: not self.page.reading)
            row = self.page.rows["ram.uninstall"]
            self.page.jump("ram.uninstall")
            self.assertEqual(row._items, (["Alpha", "Beta"], 0))
            for n in ("Alpha", "Beta"):
                self.page.keep_program(n)
                self._until(lambda: n not in row._items[0])
            self.assertEqual((row._items, row.mark.state), (([], 2), "ok"))

    def test_a_click_ticks_only_what_the_program_cannot_see(self):
        rows = self.page.rows
        rows["ram.browser"].toggle_tick()
        rows["ram.restart"].toggle_tick()
        rows["ram.speed"].toggle_tick()
        self.assertEqual(set(G.progress()["ticks"]), {"ram.browser"})
        self.assertEqual(rows["ram.browser"].mark.state, "done")
        rows["ram.browser"].toggle_tick()
        self.assertEqual(G.progress()["ticks"], {})

    def test_jump_opens_the_stage_and_the_step(self):
        row = self.page.rows["ram.speed"]
        self.assertFalse(self.page.heads[row.stage]["open"])
        self.page.jump("ram.speed")
        self.assertTrue(self.page.heads[row.stage]["open"] and row.open)

    def test_every_guide_opens_and_every_step_unfolds(self):
        for g in G.ORDER:
            self.page.show(g)
            for r in self.page.rows.values():
                r.toggle(True)
            self._until(lambda: not self.page.reading)
            self.assertEqual(len(self.page.rows), len(G.load()[g]["steps"]))

    def test_the_buttons_lead_somewhere(self):
        for where in set(G.GO.values()):
            with mock.patch("ui.components.programs_window.open_programs"):
                self.page.go(where)

    def test_no_text_is_cut(self):
        """Every wrapped label is laid out at least as high as it asks for."""
        import tkinter as tk
        self.page.show("gpu")
        for h in self.page.heads:
            self.page.fold(h, True)
        for r in self.page.rows.values():
            r.toggle(True)
        self._until(lambda: not self.page.reading)
        for _ in range(5):
            self.root.update()

        def walk(w):
            yield w
            for c in w.winfo_children():
                yield from walk(c)
        for w in walk(self.page.body):
            if isinstance(w, tk.Label) and w.winfo_ismapped() and int(str(w.cget("wraplength")) or 0):
                self.assertLessEqual(int(str(w.cget("wraplength"))), w.winfo_width() + 2, w.cget("text"))


if __name__ == "__main__":
    unittest.main()
