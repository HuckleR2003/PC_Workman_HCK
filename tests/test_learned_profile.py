"""tests.test_learned_profile - "What I know about this PC" (2026-11-28).

core/learned_profile.py answers five questions from what is recorded; the
Monitoring page draws them (ui/pages/monitoring_known.py). The numbers here
are made up, in a database built for the test.
"""
import sqlite3
import tkinter as tk
import unittest
from datetime import datetime, timedelta

import hck_gpt.process_library  # noqa: F401  loaded before any thread, as in the app
from core import learned_profile as lp

H = 3600.0


def _db():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE minute_stats (timestamp REAL, cpu_avg REAL, ram_avg REAL, ram_max REAL, gpu_avg REAL, "
                "cpu_temp REAL, gpu_temp REAL)")
    con.execute("CREATE TABLE events (timestamp REAL, event_type TEXT, process_name TEXT, description TEXT, "
                "resolved_at REAL)")
    con.execute("CREATE TABLE process_daily_stats (date_str TEXT, timestamp REAL, process_name TEXT, display_name TEXT, "
                "cpu_avg REAL, ram_avg_mb REAL, total_active_seconds REAL)")
    return con


def _minute(con, ts, cpu=10, ram=60, gpu=5, gt=45):
    con.execute("INSERT INTO minute_stats VALUES (?,?,?,?,?,?,?)", (ts, cpu, ram, ram, gpu, None, gt))


class TestRhythm(unittest.TestCase):

    def test_grid_hours_and_sleep(self):
        con = _db()
        monday = datetime(2026, 11, 23, 0, 0)            # a Monday
        for d in range(3):
            for m in range(120):                          # 20:00-22:00 every day
                _minute(con, (monday + timedelta(days=d, hours=20, minutes=m)).timestamp())
        now = (monday + timedelta(days=3)).timestamp()
        power = [{"kind": "sleep", "start": (monday + timedelta(days=d, hours=23, minutes=30)).timestamp(),
                  "end": (monday + timedelta(days=d + 1, hours=7)).timestamp()} for d in range(2)]
        r = lp.day_rhythm(con, now=now, power=power)
        self.assertEqual(r["days_seen"], 3)
        self.assertEqual(r["hours_per_day"], 2.0)
        self.assertEqual(r["grid"][0][20], 60)            # Monday 20:00
        self.assertEqual(r["grid"][1][21], 60)            # Tuesday 21:00
        self.assertEqual(sorted(r["busiest"]), [20, 21])
        self.assertAlmostEqual(r["sleep_from"], 23.5, places=1)
        self.assertAlmostEqual(r["sleep_to"], 7.0, places=1)

    def test_empty(self):
        r = lp.day_rhythm(_db(), now=1e9)
        self.assertEqual((r["minutes"], r["quietest"], r["sleep_from"]), (0, None, None))


class TestNorms(unittest.TestCase):

    def test_workloads_and_game_minutes(self):
        con = _db()
        for i in range(30):
            _minute(con, 1000 + i * 60, cpu=5, ram=50, gpu=2, gt=40)          # idle
        for i in range(10):
            _minute(con, 5000 + i * 60, cpu=30, ram=90, gpu=20, gt=60)       # a RAM-bound game
        cls = lambda c, g: "gaming" if g >= 60 else ("idle" if c < 15 else "light")
        n = lp.workload_norms(con, now=1e5, classify=cls, game_spans=[(5000, 5600)])
        self.assertEqual(n["idle"]["minutes"], 30)
        self.assertEqual(n["gaming"]["minutes"], 10, "game minutes count as gaming whatever the GPU")
        self.assertEqual((n["gaming"]["ram"], n["gaming"]["gpu_temp"]), (90.0, 60.0))
        self.assertEqual(n["heavy"]["minutes"], 0)


class TestGames(unittest.TestCase):

    def test_sessions_limits_and_junk(self):
        con = _db()
        con.execute("INSERT INTO events VALUES (?,?,?,?,?)", (1000, "game_session", "7 Days to Die", "", 1000 + 30 * 60))
        con.execute("INSERT INTO events VALUES (?,?,?,?,?)", (9000, "game_session", "Stardew Valley", "", 9000 + 20 * 60))
        con.execute("INSERT INTO events VALUES (?,?,?,?,?)", (12000, "game_session", "dotnetfx40_full_x86", "", 12060))
        for i in range(31):
            _minute(con, 1000 + i * 60, cpu=40, ram=88, gpu=55, gt=60)
        for i in range(21):
            _minute(con, 9000 + i * 60, cpu=10, ram=70, gpu=30, gt=50)
        g = lp.games(con, now=1e5, known={"7 days to die", "stardew valley"})
        self.assertEqual([x["name"] for x in g], ["7 Days to Die", "Stardew Valley"])
        self.assertEqual(g[0]["held_back"], "ram")
        self.assertEqual(g[1]["held_back"], "none")
        self.assertEqual((g[0]["sessions"], g[0]["minutes"]), (1, 30))

    def test_held_back_order(self):
        self.assertEqual(lp.held_back_by(90, 95, 95), "ram")
        self.assertEqual(lp.held_back_by(60, 95, 95), "gpu")
        self.assertEqual(lp.held_back_by(60, 50, 90), "cpu")
        self.assertEqual(lp.held_back_by(None, None, None), "none")


class TestPrograms(unittest.TestCase):

    def test_daily_new_and_filters(self):
        con = _db()
        now = datetime(2026, 11, 28).timestamp()
        def add(day, name, ram=100, cpu=1.0):
            ts = now - day * 86400
            con.execute("INSERT INTO process_daily_stats VALUES (?,?,?,?,?,?,?)",
                        (datetime.fromtimestamp(ts).strftime("%Y-%m-%d"), ts, name, name, cpu, ram, 3600))
        for day in range(1, 6):
            add(day, "discord.exe", 300)
            add(day, "svchost.exe", 50)                  # Windows itself: left out
            add(day, "7daystodie.exe", 2000)             # a game: has its own card
            add(day, "opera_autoupdate.exe", 20)         # an updater: left out
        add(10, "discord.exe", 300)                      # older history exists
        add(2, "newtool.exe", 40)                        # first seen this week
        p = lp.daily_programs(con, now=now)
        names = [r["name"] for r in p["daily"]]
        self.assertIn("Discord", names)
        for gone in ("svchost", "Service Host", "7daystodie", "opera_autoupdate"):
            self.assertFalse(any(gone.lower() in n.lower() for n in names), gone)
        self.assertEqual([n["name"] for n in p["new"]], ["newtool"])


class TestStability(unittest.TestCase):

    def test_counts(self):
        con = _db()
        con.execute("INSERT INTO events VALUES (?,?,?,?,?)", (90 * 86400, "system_change", None, "Graphics driver 581.80", None))
        power = [{"kind": "sleep", "start": 99 * 86400, "end": 99 * 86400 + 8 * H},
                 {"kind": "crash", "start": None, "end": 98 * 86400},
                 {"kind": "off", "start": 97 * 86400, "end": 97 * 86400 + H},
                 {"kind": "sleep", "start": 10 * 86400, "end": 10 * 86400 + H}]       # too old
        s = lp.stability(con, now=100 * 86400, power=power)
        self.assertEqual((s["sleeps"], s["sleep_hours"], s["offs"], len(s["crashes"])), (1, 8.0, 1, 1))
        self.assertEqual(s["changes"][0]["text"], "Graphics driver 581.80")


class TestPage(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
            cls.root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_render_all_cards_and_empty(self):
        from ui.pages import monitoring_known as mk
        f = tk.Frame(self.root)
        grid = [[0] * 24 for _ in range(7)]
        grid[0][20] = 60
        data = {"rhythm": {"grid": grid, "days_seen": 3, "hours_per_day": 2.0, "busiest": [20], "quietest": 4,
                           "sleep_from": 23.5, "sleep_to": 7.0, "minutes": 180},
                "norms": {w: {"minutes": 0} for w in lp.WORKLOADS} | {"idle": {"minutes": 30, "cpu": 5, "ram": 50, "gpu": 2,
                                                                         "gpu_temp": 40, "gpu_temp_max": 44}},
                "games": [{"name": "7 Days to Die", "sessions": 2, "minutes": 95, "ram": 88, "ram_peak": 99, "gpu": 55,
                           "cpu": 40, "gpu_temp": 58, "gpu_temp_max": 67, "held_back": "ram"}],
                "programs": {"daily": [{"name": "Discord", "days": 5, "cpu": 1.0, "ram_mb": 300}], "new": [], "days": 5},
                "stability": {"days": 14, "sleeps": 3, "sleep_hours": 20.0, "offs": 0, "crashes": [1.8e9] * 3,
                              "changes": []}}
        mk.render(f, data)
        self.root.update_idletasks()
        texts = []
        stack = [f]
        while stack:
            w = stack.pop()
            stack.extend(w.winfo_children())
            if isinstance(w, tk.Label):
                texts.append(w.cget("text"))
        joined = " ".join(texts)
        self.assertIn("7 Days to Die", joined)
        self.assertIn("Discord", joined)
        g = tk.Frame(self.root)
        mk.render(g, {})
        self.assertTrue(g.winfo_children())

    def test_event_and_weekday_labels(self):
        from ui.pages import monitoring_alerts as ma
        self.assertNotEqual(ma._event_message({"event_type": "sleep", "description": "42 min"}), "42 min")
        self.assertIn("42 min", ma._event_message({"event_type": "sleep", "description": "42 min"}))
        self.assertEqual(len({ma._weekday_short(i) for i in range(7)}), 7)


class _FakeRange:
    def __init__(self, n):
        self.n, self.mean, self.sigma, self.p5, self.p95 = n, 45.0, 3.0, 40.0, 50.0
        self.training_level = "calibrated" if n > 500 else "basic"


class _FakeTb:
    def get_range(self, b, m):
        return _FakeRange(600 if (b == "idle" and m == "gpu_temp") else 0)

    def overall_training_pct(self):
        return 73

    def total_observed_hours(self):
        return 12.0

    def learning_since_str(self, lang="en"):
        return "2 days"

    def last_update_str(self):
        return "1h ago"

    def primary_metric(self):
        return "gpu_temp"

    def game_spans(self):
        return []


class TestEverything(unittest.TestCase):
    """The "Everything" view (2026-11-28): every learned and stored figure, for checking."""

    def test_tiles(self):
        con = _db()
        for t in ("hourly_stats", "daily_stats", "deepmonitor_snapshots"):
            con.execute(f"CREATE TABLE {t} (x REAL)")
        now = 1.8e9
        _minute(con, now - 100)
        con.execute("INSERT INTO events VALUES (?,?,?,?,?)", (now - 900, "sleep", None, "42 min", now - 800))
        tiles = {t["key"]: t for t in lp.everything(con, tb=_FakeTb(), power=[{"kind": "crash", "start": None, "end": 5}],
                                                     now=now)}
        self.assertEqual(tiles["norms"]["head"], "73%")
        self.assertTrue(tiles["norms"]["rows"][0][0].startswith("gpu_temp:idle"))
        self.assertIn("calibrated", tiles["norms"]["rows"][0][1])
        self.assertEqual(tiles["stored"]["head"], "1")
        self.assertEqual(dict(tiles["events"]["rows"])["event:sleep"], "1")
        self.assertEqual(dict(tiles["power"]["rows"])["power:crash"], "1")
        self.assertEqual(len(tiles["coverage"]["rows"]), 7)
        # the 7 days, not today: a minute recorded 3 days ago still counts
        con.execute("DELETE FROM minute_stats")
        for i in range(120):
            _minute(con, now - 3 * 86400 + i * 60)
        tiles = {t["key"]: t for t in lp.everything(con, tb=_FakeTb(), now=now)}
        self.assertEqual(tiles["coverage"]["head"], "2.0 h")


class TestLearnPanel(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        try:
            cls.root = tk.Tk()
            # shown off screen: clicks reach only widgets that are on a mapped window
            cls.root.geometry("1100x700+-3000+-3000")
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def test_every_view_draws(self):
        from unittest import mock
        from ui.pages import monitoring_learn as ml
        grid = [[0] * 24 for _ in range(7)]
        prof = {"rhythm": {"grid": grid, "days_seen": 1, "hours_per_day": 1.0, "busiest": [], "quietest": 0,
                           "sleep_from": None, "sleep_to": None, "minutes": 60},
                "norms": {w: {"minutes": 0} for w in lp.WORKLOADS},
                "games": [], "programs": {"daily": [], "new": [], "days": 0},
                "stability": {"days": 14, "sleeps": 0, "sleep_hours": 0.0, "offs": 0, "crashes": [], "changes": []},
                "everything": [{"key": "norms", "head": "73%", "rows": [("gpu_temp:idle", "n=600 · 45.0 °C ±3.0 · 40-50 °C · calibrated")]}]}
        with mock.patch("core.learned_profile.collect", lambda: prof):
            f = tk.Frame(self.root)
            f.pack(fill="both", expand=True)
            ml.build_learn_panel(f, app=None)
            for _ in range(30):
                self.root.update()
            for key, _d in ml.VIEWS:
                chip = [w for w in _all(f) if isinstance(w, tk.Label) and w.cget("text") ==
                        ml._t(f"monitoring.learn2.view.{key}", default=_d)]
                self.assertTrue(chip, key)
                chip[0].event_generate("<Button-1>")
                self.root.update()
                self.assertEqual(ml._STATE["view"], key)
            ml._STATE["view"] = "learn"

    def test_helpers(self):
        from ui.pages import monitoring_learn as ml
        self.assertTrue(ml.learned_bar(self.root, 50, "basic", "40-50°C"))
        self.assertNotIn("calibrated", ml.row_value("n=1 · 40-50 °C · calibrated").split(" · ")[-1].lower().replace("skalibrowany", "")
                         if ml._t("monitoring.learn.level.calibrated", default="calibrated") != "calibrated" else "")
        self.assertIn("·", ml.row_label("gpu_temp:idle"))
        self.assertEqual(ml.rebuilt_ago(0), "")
        self.assertTrue(ml.rebuilt_ago(100.0, now=100.0 + 7200))

    def test_status_line_segments(self):
        from ui.pages import monitoring_alerts as ma
        s = ma._StatusLine(object(), tk.Frame(self.root), in_overlay=False)
        s.update(score=77, anomalies=0)
        texts = [t for t, _c in s.segments()]
        self.assertTrue(any("77" in t for t in texts))
        self.assertTrue(texts[0].startswith("●"))

    def test_spikes_are_never_red(self):
        # 2026-11-28: ordinary CPU spikes above the day's mean were "Anomalies 11" in red
        from ui.pages import monitoring_alerts as ma
        s = ma._StatusLine(object(), tk.Frame(self.root), in_overlay=False)
        s.update(anomalies=40)
        self.assertNotIn(ma.CRIT_C, [c for _t, c in s.segments()])

    def test_tiles_light_up_and_lead_on(self):
        from ui.pages.monitoring_deck import TILE, Tiles
        opened = []
        f = tk.Frame(self.root)
        f.pack(fill="both", expand=True)
        tiles = Tiles(f, 4, {0: lambda: opened.append("cpu")})
        self.root.update()
        plate = tiles.cells[0][0].master
        plate.event_generate("<Enter>")
        self.assertNotEqual(str(plate.cget("bg")), TILE)
        plate.event_generate("<Leave>")
        self.assertEqual(str(plate.cget("bg")), TILE)
        plate.event_generate("<Button-1>")
        tiles.cells[3][0].master.event_generate("<Button-1>")
        self.assertEqual(opened, ["cpu"])
        f.destroy()

    def test_ranking_most_played_first(self):
        from ui.pages import monitoring_learn as ml
        f = tk.Frame(self.root)
        f.pack(fill="both", expand=True)
        ml.ranking(f, [{"name": "B", "minutes": 30}, {"name": "A", "minutes": 300}])
        self.root.update()
        names = [w.cget("text") for w in _all(f) if isinstance(w, tk.Label) and w.cget("text") in ("A", "B")]
        self.assertEqual(names, ["A", "B"])
        f.destroy()


class TestRecentSeries(unittest.TestCase):

    def test_slots_and_gaps(self):
        con = _db()
        now = 1.8e9
        for i in range(60):
            _minute(con, now - H + i * 60, cpu=20, ram=70, gpu=10)
        r = lp.recent_series(con, hours=24, points=24, now=now)
        self.assertEqual(len(r["cpu"]), 24)
        self.assertAlmostEqual(r["cpu"][-1], 20.0)
        self.assertIsNone(r["cpu"][0], "no record, no value")


def _all(w):
    out = [w]
    for c in w.winfo_children():
        out += _all(c)
    return out


if __name__ == "__main__":
    unittest.main()
