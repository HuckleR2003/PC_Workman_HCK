"""tests.test_deepmonitor_time_travel (2026-12-06, 2.0.0).

DeepMonitor window: period switch, history folded into Min / Max / Average,
"Ask hck_GPT" menu; hck_GPT: the sensor_history answer.
History is a temporary database: nothing real is read or written."""
import gc
import json
import os
import sqlite3
import tempfile
import time
import unittest


def _db(rows):
    path = os.path.join(tempfile.mkdtemp(), "hck_stats.db")
    c = sqlite3.connect(path)
    c.execute("""CREATE TABLE deepmonitor_snapshots (id INTEGER PRIMARY KEY, ts REAL, date_str TEXT,
                 cpu_load REAL, gpu_temp REAL, gpu_power REAL, mb_volt_12v REAL, disk_json TEXT)""")
    for r in rows:
        c.execute("INSERT INTO deepmonitor_snapshots (ts, date_str, cpu_load, gpu_temp, gpu_power, "
                  "mb_volt_12v, disk_json) VALUES (?,?,?,?,?,?,?)", r)
    c.commit()
    c.close()
    return path


NOW = time.time()
DAY = 86400
DISK = json.dumps({"C:\\": {"pct": 91.0, "free_gb": 20.0}})


class _Base(unittest.TestCase):

    def setUp(self):
        import core.time_travel as tt
        self.path = _db([
            (NOW - 20 * DAY, "", 10, 40, 20, 12.1, DISK),
            (NOW - 5 * DAY, "", 20, 86, 150, 12.0, DISK),
            (NOW - 2 * DAY, "", 30, 55, 60, 12.2, DISK),
        ])
        self._orig = tt._db_path
        tt._db_path = lambda: self.path

    def tearDown(self):
        import core.time_travel as tt
        tt._db_path = self._orig


class TestRouting(unittest.TestCase):

    def test_every_menu_question_reaches_the_history_answer(self):
        from hck_gpt.intents.semantic_rules import route_semantic
        from ui.components.pro_info_table import ask_texts, _CATS
        from core.time_travel import PERIODS, NAMES
        for per in PERIODS:
            qs = []
            for c in _CATS:
                qs += ask_texts(per, component=c)
            for col in NAMES:
                qs += ask_texts(per, column=col)
            qs += ask_texts(per, disk="C:")
            for q in qs:
                self.assertEqual(route_semantic(q), "sensor_history", q)

    def test_free_questions(self):
        from hck_gpt.intents.semantic_rules import route_semantic
        for q in ("max temp gpu w tym tygodniu", "średnie obciążenie procesora dzisiaj",
                  "what was the highest gpu temperature over all history",
                  "jaki był średni pobór mocy karty graficznej od początku historii"):
            self.assertEqual(route_semantic(q), "sensor_history", q)

    def test_other_subjects_keep_their_answers(self):
        from hck_gpt.intents.semantic_rules import route_semantic
        for q in ("ile prądu zużywa mój komputer", "co się działo wczoraj",
                  "jaka jest temperatura procesora", "podsumuj ten tydzień", "ile mam ramu"):
            self.assertNotEqual(route_semantic(q), "sensor_history", q)


class TestParsing(unittest.TestCase):

    def test_period(self):
        from hck_gpt.responses.r_sensor_history import parse_period
        self.assertEqual(parse_period("przez ostatnie 3 dni"), "3d")
        self.assertEqual(parse_period("w tym tygodniu"), "7d")
        self.assertEqual(parse_period("przez ostatni miesiac"), "month")
        self.assertEqual(parse_period("od poczatku historii"), "all")
        self.assertEqual(parse_period("dzisiaj"), "today")

    def test_subject(self):
        from hck_gpt.responses.r_sensor_history import parse_subject
        self.assertEqual(parse_subject("temperatura karty graficznej"), ("cols", ["gpu_temp"]))
        self.assertEqual(parse_subject("napiecie 12v"), ("cols", ["mb_volt_12v"]))
        self.assertEqual(parse_subject("jaki jest stan procesor"), ("part", "cpu"))
        self.assertEqual(parse_subject("zajetosc dysku c"), ("disk", "C:"))
        self.assertEqual(parse_subject("max temp w tym tygodniu"), ("cols", ["cpu_temp", "gpu_temp"]))


class TestAnswer(_Base):

    def _ask(self, q, lang="pl"):
        from hck_gpt.intents.parser import ParseResult
        from hck_gpt.responses.builder import ResponseBuilder
        return "\n".join(ResponseBuilder()._resp_sensor_history(
            ParseResult(intent="sensor_history", confidence=1.0, raw_text=q), lang))

    def test_column_numbers_peak_day_and_verdict(self):
        out = self._ask("Jak zmieniała się temperatura karty graficznej przez ostatnie 7 dni?")
        self.assertIn("od 55,0 °C do 86,0 °C", out)
        self.assertIn("Najwyżej:", out)
        self.assertIn("Szczyt wysoko", out)           # 86 C
        self.assertIn("2 próbek", out)
        self.assertIn("[-> DeepMonitor]", out)

    def test_component_lists_what_was_stored(self):
        out = self._ask("How is my graphics card doing? Min, max and average over all history.", "en")
        self.assertIn("temperature: 40.0 °C - 86.0 °C", out)
        self.assertIn("power draw: 20.0 W - 150.0 W", out)

    def test_rail_inside_atx_limit(self):
        out = self._ask("Jak zmieniała się napięcie 12V od początku historii?")
        self.assertIn("W normie ATX", out)

    def test_disk_over_90_points_to_cleanup(self):
        out = self._ask("Jak zmieniała się zajętość dysku C: przez ostatni miesiąc?")
        self.assertIn("C: zajęte 91,0%", out)
        self.assertIn("[-> Cleanup]", out)

    def test_sensor_never_read_is_said_plainly(self):
        out = self._ask("jak zmieniała się temperatura procesora przez ostatnie 7 dni")
        self.assertIn("brak zapisów", out)
        self.assertIn("LibreHardwareMonitor", out)

    def test_empty_period_points_to_the_real_start(self):
        out = self._ask("średnie obciążenie procesora dzisiaj")
        self.assertIn("nie mam zapisów", out)
        self.assertIn("Historia zaczyna się", out)


class TestExport(_Base):

    def test_csv_has_every_sample_of_the_period(self):
        import csv
        from core.time_travel import export_csv
        out = os.path.join(tempfile.mkdtemp(), "h.csv")
        self.assertEqual(export_csv("7d", out), 2)
        rows = list(csv.reader(open(out, encoding="utf-8")))
        self.assertEqual(len(rows), 3)
        self.assertIn("gpu_temp (C)", rows[0])
        self.assertIn("C:\\ used %", rows[0])

    def test_nothing_no_file(self):
        from core.time_travel import export_csv
        out = os.path.join(tempfile.mkdtemp(), "h.csv")
        self.assertEqual(export_csv("today", out), 0)
        self.assertFalse(os.path.exists(out))


class TestSeries(_Base):

    def test_peaks_survive_and_gaps_break_the_line(self):
        from core.time_travel import series
        d = series("gpu_temp", "all", db_path=self.path)
        self.assertEqual(d["n"], 3)
        real = [p for p in d["points"] if p]
        self.assertEqual(max(p[3] for p in real), 86)
        self.assertIn(None, d["points"])            # days without PC Workman

    def test_disk_and_nothing(self):
        from core.time_travel import series
        d = series(("disk", "C:\\", "pct"), "7d", db_path=self.path)
        self.assertEqual(d["n"], 2)
        self.assertEqual(series("cpu_temp", "all", db_path=self.path), {})


class TestWindow(_Base):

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

    def _table(self):
        from ui.components.pro_info_table import DeepMonitorTable

        class Panel:
            asked = []

            def ask(self, q):
                Panel.asked.append(q)

        class App:
            gpt_panel = Panel()

        import ui.components.pro_info_table as pit
        orig = pit.PREFS_PATH
        pit.PREFS_PATH = os.path.join(tempfile.mkdtemp(), "user_prefs.json")  # never the real prefs
        self.addCleanup(setattr, pit, "PREFS_PATH", orig)
        t = DeepMonitorTable(self.root, app=App())
        t._paused = True
        self.addCleanup(gc.collect)       # runs last: after destroy, on the main thread
        self.addCleanup(t.destroy)
        return t, Panel

    def _wait_history(self, t):
        for _ in range(100):
            self.root.update()
            if t._hist:
                return
            time.sleep(0.02)

    def test_history_folds_into_min_max_avg(self):
        t, _ = self._table()
        t._set_period("all")
        self._wait_history(t)
        self.assertEqual(t._hist.get("samples"), 3)
        # the window's first fetch reads the REAL GPU (37 C on an idle evening is
        # below this history's 40): start the window's own min/max clean
        t._store["gpu_t_core"].update(min=None, max=None)
        t._set("gpu_t_core", 90.0, "temp")       # a live spike above the record
        now, lo, hi, avg, _tag = t._row_values("gpu_t_core")
        self.assertEqual((now, lo, hi), ("90.0 C", "40.0 C", "90.0 C"))
        self.assertEqual(avg, f"{(40 + 86 + 55) / 3:.1f} C")

    def test_period_pills_and_headings(self):
        from core.time_travel import PERIODS
        t, _ = self._table()
        self.assertEqual(set(t._pills), set(PERIODS))
        self.assertEqual(t._period, "today")        # "Od dzisiaj" by default
        t._set_period("7d")
        self.assertIn("7", t._tree.heading("max", "text"))

    def test_menu_asks_hck_gpt(self):
        t, panel = self._table()
        items = t._menu_items("gpu_t_core")
        self.assertEqual(len(items), 4)             # graph, the parameter, the component, unpin
        for _lbl, fn in items[1:3]:
            fn()
        self.assertEqual(len(panel.asked), 2)

    def _wait_graph(self, t):
        for _ in range(150):
            self.root.update()
            if t._graph is not None and (t._graph._data or (t._graph._msg not in (None, "wczytuję…", "loading…"))):
                return
            time.sleep(0.02)

    def test_click_on_a_reading_draws_its_period(self):
        t, _ = self._table()
        t._set_period("all")
        self._wait_history(t)
        t._open_graph("gpu_t_core")
        self._wait_graph(t)
        self.assertEqual(t._graph._data["n"], 3)
        self.assertTrue(t._graph.canvas.find_all())  # something was drawn
        t._close_graph()
        self.assertIsNone(t._graph)

    def test_reading_without_history_says_so(self):
        t, _ = self._table()
        t._open_graph("ram_total")
        self.assertIsNone(t._graph._data)
        self.assertIn("5", t._graph._msg)            # "every 5 minutes ..." / "co 5 minut ..."

    def test_sections_fold(self):
        t, _ = self._table()
        t._toggle_fold_all()
        self.assertFalse(any(t._tree.item(i, "open") for i in t._tree.get_children("")))
        self.assertFalse(t._tree.item("cpu_cores", "open"))   # cores start folded

    def test_snapshot_file(self):
        t, _ = self._table()
        t._set("ram_pct", 50.0, "util")
        out = os.path.join(tempfile.mkdtemp(), "s.csv")
        t.write_snapshot(out)
        self.assertIn("50.0 %", open(out, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
