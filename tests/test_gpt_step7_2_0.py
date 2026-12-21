"""Step 7 of 2.0.0 (2026-12-18): fun facts, "what changed since yesterday",
the bigger program and game library, 390 question forms."""
import contextlib
import io
import json
import os
import sqlite3
import tempfile
import time
import unittest
from unittest import mock

from core import boot_cost, connected_devices, curiosities as cu, day_compare as dc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOW = time.mktime((2026, 12, 18, 20, 0, 0, 0, 0, -1))
DAY = 86400.0


class StartupFact(unittest.TestCase):
    def test_few_entries_say_nothing_is_left(self):
        for n in (0, 1, 4):
            f = cu.startup_fact(n, {})
            self.assertIn("nie ma prawie nic do oszczędzenia ;)", f["text"][0])
            self.assertIn("almost nothing left to save", f["text"][1])
        self.assertIn("4 wpisy", cu.startup_fact(4, {})["text"][0])

    def test_time_only_when_windows_measured_it(self):
        f = cu.startup_fact(3, {"before_s": 42.0, "after_s": 30.0, "boots_after": 20})
        self.assertIn("12,0 s szybciej", f["text"][0])
        self.assertIn("4 min", f["text"][0])            # 12 s x 20
        self.assertIsNone(cu.startup_fact(12, {}))
        self.assertIsNone(cu.startup_fact(12, {"before_s": 30.0, "after_s": 29.6}))
        self.assertIsNone(cu.startup_fact(None, {}))

    def test_the_change_outlives_the_receipts(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(boot_cost, "_load", lambda: json.load(open(d + "/b.json")) if os.path.exists(d + "/b.json") else {}), \
                mock.patch.object(boot_cost, "_save", lambda v: json.dump(v, open(d + "/b.json", "w"))), \
                mock.patch("core.opt_receipts.recent", lambda *a, **k: [], create=True):
            boot_cost.note_startup_change(123.0)
            self.assertGreaterEqual(boot_cost.last_startup_change(), 123.0)


class Facts(unittest.TestCase):
    def test_no_data_no_fact(self):
        self.assertIsNone(cu.known_fact(3, NOW - DAY, NOW))
        self.assertIsNone(cu.chat_fact(5))
        self.assertIsNone(cu.disk_fact([("2026-12-01", 5, 10)] * 3))
        self.assertIsNone(cu.sleep_fact([]))
        self.assertIsNone(cu.rhythm_fact({"days_seen": 2}))
        self.assertIsNone(cu.coolness_fact({"temp_max": 88, "temp_max_ts": NOW, "recorded_hours": 99}))   # not a fun fact

    def test_both_languages_and_no_dashes(self):
        gb = 1024 ** 3
        items = [cu.startup_fact(2, {}), cu.known_fact(90, NOW - 11 * DAY, NOW), cu.chat_fact(200),
                 cu.disk_fact([(f"2026-12-{d:02d}", d * gb * 2, 300 * gb) for d in range(1, 8)]),
                 cu.sleep_fact([{"kind": "sleep", "start": NOW - 9000 * i, "end": NOW - 9000 * i + 8000} for i in range(1, 9)]),
                 cu.rhythm_fact({"days_seen": 9, "busiest": [1, 2], "quietest": 10, "hours_per_day": 9.1}),
                 cu.coolness_fact({"temp_max": 70, "temp_max_ts": NOW, "recorded_hours": 50})]
        for f in items:
            self.assertIsNotNone(f)
            for i, lang in enumerate(("pl", "en")):
                s = cu.line(f, lang)
                self.assertGreater(len(s), 20)
                self.assertNotRegex(s, "[—–]")
            self.assertNotEqual(*f["text"])

    def test_rotation(self):
        items = [{"id": x, "big": ("1", "1"), "text": (x, x)} for x in "abc"]
        with tempfile.TemporaryDirectory() as d, mock.patch.object(cu, "_path", lambda: os.path.join(d, "c.json")):
            got = [cu.next_fact(NOW + i, items)["id"] for i in range(4)]
            self.assertEqual(got, ["a", "b", "c", "a"])
            self.assertFalse(cu.shown_today(NOW))                # asked for, not shown by itself
            self.assertIsNone(cu.next_fact(NOW + 9, items, quiet_days=21, unasked=True))
            self.assertIsNotNone(cu.next_fact(NOW + 30 * DAY, items, quiet_days=21, unasked=True))
            self.assertTrue(cu.shown_today(NOW + 30 * DAY))


def _db():
    con = sqlite3.connect(":memory:")
    con.execute("CREATE TABLE process_daily_stats (date_str TEXT, timestamp REAL, process_name TEXT, display_name TEXT, total_active_seconds REAL)")
    con.execute("CREATE TABLE events (timestamp REAL, resolved_at REAL, event_type TEXT, process_name TEXT)")
    for back in range(1, 11):
        ts = NOW - (back + 1) * DAY
        d = time.strftime("%Y-%m-%d", time.localtime(ts))
        for p in ("opera.exe", "discord.exe"):
            con.execute("INSERT INTO process_daily_stats VALUES (?,?,?,?,?)", (d, ts, p, p, 9000))
    for p, s in (("opera.exe", 9000), ("obs64.exe", 1200), ("patch_game_1.2.exe", 9000), ("ls.exe", 5)):
        con.execute("INSERT INTO process_daily_stats VALUES (?,?,?,?,?)", (time.strftime("%Y-%m-%d", time.localtime(NOW)), NOW - 3600, p, p, s))
    return con


class DayCompare(unittest.TestCase):
    def run_it(self, **kw):
        base = dict(con=_db(), now=NOW, power=[], versions=[], found=[], disk_days={})
        return dc.compare(**{**base, **kw})

    def test_programs(self):
        kinds = {i["kind"]: i for i in self.run_it()["items"]}
        self.assertEqual(len(kinds["new"]["names"]), 1, kinds)       # OBS, not the patch nor ls
        self.assertIn("Discord", " ".join(kinds["gone"]["names"]))

    def test_the_rest(self):
        gb = 1024 ** 3
        d = self.run_it(
            power=[{"kind": "crash", "start": NOW - 3000, "end": NOW - 2000}, {"kind": "crash", "start": 1, "end": 2}],
            versions=[{"ts": NOW - 100, "what": "gpu_driver", "before": "1", "after": "2"}],
            found=[{"ts": NOW - 50, "kind": "startup", "name": "Foo"}, {"ts": 5, "kind": "startup", "name": "Old"}],
            disk_days={"2026-12-15": {"C:": [100 * gb, 300 * gb]}, "2026-12-18": {"C:": [80 * gb, 300 * gb]}})
        kinds = [i["kind"] for i in d["items"]]
        self.assertEqual(kinds[0], "crash")
        self.assertEqual(kinds.count("crash"), 1)
        by = {i["kind"]: i for i in d["items"]}
        self.assertEqual(by["startup"]["names"], ["Foo"])
        self.assertEqual(by["disk"]["gb"], -20)

    def test_same_work_only(self):
        a = {"gaming": {"minutes": 60, "gpu_temp": 72, "cpu": 20, "ram": 60}, "idle": {"minutes": 5, "ram": 99}}
        b = {"gaming": {"minutes": 900, "gpu_temp": 64, "cpu": 60, "ram": 58}, "idle": {"minutes": 900, "ram": 40}}
        got = dc.loads(a, b)
        self.assertEqual([x["kind"] for x in got], ["warmer"])          # five idle minutes are not a comparison
        self.assertEqual(dc.loads(b, a), [])                            # a lighter game is not news

    def test_the_answer_is_calm_or_honest(self):
        from hck_gpt.responses.builder import ResponseBuilder as R
        for lang, calm, early in (("pl", "nic ważnego się nie zmieniło", "nie mam z czym porównać"), ("en", "Nothing important changed", "Nothing to compare")):
            self.assertIn(calm, R._changes_lines({"ready": True, "items": [], "hours": 5, "usual_hours": 6}, lang)[0])
            self.assertIn(early, R._changes_lines({"ready": False, "items": [], "hours": 0}, lang)[0])


class Library(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "data", "process_library.json"), encoding="utf-8") as f:
            cls.lib = json.load(f)
        with open(os.path.join(ROOT, "data", "games.json"), encoding="utf-8") as f:
            cls.games = json.load(f)["games"]

    def test_sizes(self):
        self.assertGreaterEqual(len(self.lib), 1834)
        self.assertGreaterEqual(len(self.games), 1300)

    def test_every_new_program_has_a_source_and_both_languages(self):
        new = {k: v for k, v in self.lib.items() if "source" in v}
        self.assertGreaterEqual(len({v["name"] for v in new.values()}), 400)
        for k, v in new.items():
            with self.subTest(k=k):
                self.assertRegex(v["source"], r"^https?://")
                self.assertTrue(v["package"])
                self.assertGreater(len(v["description"]), 5)
                self.assertGreater(len(v["description_pl"]), 5)
                self.assertNotRegex(v["description"] + v["description_pl"], "[—–]")
                self.assertEqual((v["typical_cpu"], v["typical_ram"]), ("", ""))      # no invented numbers

    def test_games(self):
        names = [g["name"].lower() for g in self.games]
        self.assertEqual(len(names), len(set(names)))
        self.assertGreaterEqual(sum(1 for g in self.games if g.get("appid")), 1000)
        exes = [e.lower() for g in self.games for e in g["exe"]]
        self.assertEqual(len(exes), len(set(exes)))

    def test_a_game_is_known_by_its_file_and_title(self):
        from core import game_library as gl, what_is
        self.assertEqual(gl.known("atomicheart.exe")["name"], "Atomic Heart")
        generic = next(e for g in self.games for e in g.get("generic", []))
        self.assertIsNone(gl.known(generic))
        self.assertEqual(gl.by_title("co to za gra rimworld?")["name"], "RimWorld")
        self.assertTrue(what_is.look("atomicheart.exe", "", "pl")["known"])


class Forms(unittest.TestCase):
    """tests/hck_gpt_question_forms_2_0.txt, our own bank."""
    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "tests", "hck_gpt_question_forms_2_0.txt")), "the bank is not in this checkout")
    def test_bank(self):
        with contextlib.redirect_stdout(io.StringIO()):
            from hck_gpt import knowledge as K
            from hck_gpt.intents.parser import intent_parser
            from hck_gpt.intents.semantic_rules import _fold
            from hck_gpt.responses.builder import ResponseBuilder
        rows, bad = 0, []
        with open(os.path.join(ROOT, "tests", "hck_gpt_question_forms_2_0.txt"), encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line[0] == "#":
                    continue
                want, q = line.split("|", 1)
                got = ResponseBuilder._redirect(intent_parser.parse(q).intent, q)
                if got == "knowledge":
                    got = "k:" + str((K.find(_fold(q)) or {}).get("id"))
                else:
                    self.assertTrue(hasattr(ResponseBuilder, "_resp_" + got) or got == "unknown", got)
                rows += 1
                if got not in want.split(","):
                    bad.append(f"{q} -> {got}")
        self.assertGreaterEqual(rows, 390)
        self.assertLessEqual(len(bad), 2, bad)

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "tests", "hck_gpt_blind_bank_2_0.json")), "the bank is not in this checkout")
    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "tests", "hck_gpt_question_forms_2_0.txt")), "the bank is not in this checkout")
    def test_not_copied_from_the_blind_bank(self):
        from hck_gpt.intents.semantic_rules import _fold
        with open(os.path.join(ROOT, "tests", "hck_gpt_blind_bank_2_0.json"), encoding="utf-8") as f:
            bank = json.load(f)
        rows = bank if isinstance(bank, list) else bank.get("questions", [])
        blind = {_fold(str(r.get("q") or r.get("question") or "")) for r in rows} - {""}
        with open(os.path.join(ROOT, "tests", "hck_gpt_question_forms_2_0.txt"), encoding="utf-8") as f:
            mine = {_fold(x.strip().split("|", 1)[1]) for x in f if "|" in x and x[0] != "#"}
        self.assertGreater(len(blind), 300)
        self.assertEqual(sorted(mine & blind), [])

    def test_neighbours_keep_their_answers(self):
        from hck_gpt.intents.parser import intent_parser
        for q, want in (("wyłącz discorda z autostartu", "startup_disable_ask"), ("czemu komputer się wyłączył", "restart_check"),
                        ("ile mam ramu", "hw_ram"), ("co to jest xmp", None), ("jak zmienić tapetę", "knowledge"),
                        ("co spowalnia komputer", None), ("ile bierze prądu", None)):
            got = intent_parser.parse(q).intent
            with self.subTest(q=q):
                self.assertNotIn(got, ("unknown", "enough", "curiosity", "process_usage", "bored"))
                if want:
                    self.assertEqual(got, want)

    def test_days_ago(self):
        from hck_gpt import time_window as tw
        w = tw.parse("co robił komputer dwa dni temu", NOW)
        self.assertEqual(time.strftime("%d", time.localtime(w["since"])), "16")
        w = tw.parse("co się działo w poniedziałek", NOW)
        self.assertEqual(time.strftime("%d", time.localtime(w["since"])), "14")
        self.assertIsNone(tw.parse("kupuję ram w piątek", NOW))
        self.assertEqual(time.strftime("%d %H", time.localtime(tw.parse("co robił wczoraj o 21", NOW)["since"])), "17 21")

    def test_temperature_verdict(self):
        from hck_gpt.responses.r_everyday5 import verdict
        self.assertEqual([verdict(v, "gpu") for v in (60, 78, 85)], [0, 1, 2])
        self.assertEqual([verdict(v, "cpu") for v in (60, 85, 96)], [0, 1, 2])


class Devices(unittest.TestCase):
    def test_group(self):
        got = dict((k[1], v) for k, v in connected_devices.group([
            {"Class": "Monitor", "FriendlyName": "Generic Monitor (DM2350D)"}, {"Class": "USB", "FriendlyName": "USB Root Hub"},
            {"Class": "Mouse", "FriendlyName": "HID-compliant mouse"}, {"Class": "Mouse", "FriendlyName": "Logitech G305"},
            {"Class": "Bluetooth", "FriendlyName": "Microsoft Bluetooth Enumerator"}]))
        self.assertEqual(got, {"Monitors": ["DM2350D"], "Mice": ["Logitech G305"]})


class Strips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        cls.tk = tk
        cls.root = tk.Tk()
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()

    def texts(self, w):
        out = [w.cget("text")] if isinstance(w, self.tk.Label) else []
        for c in w.winfo_children():
            out += self.texts(c)
        return out

    def test_learning_page_shows_the_fact_and_the_next_one(self):
        from ui.pages import monitoring_learn as ml
        items = [{"id": x, "big": (x, x), "text": ("zdanie " + x, "sentence " + x)} for x in "ab"]
        for view in ({"view": "learn", "fact": 0}, dict(ml._STATE)):
            with mock.patch.dict(ml._STATE, view, clear=True):
                f = self.tk.Frame(self.root)
                self.assertTrue(ml.fact_strip(f, items))
                self.assertIn("a", self.texts(f))
                self.assertTrue(any(t.endswith(" a") for t in self.texts(f)))
                f.winfo_children()[0].event_generate("<Button-1>")
                f.destroy()
        self.assertFalse(ml.fact_strip(self.tk.Frame(self.root), []))


class OnceADay(unittest.TestCase):
    def monitor(self, on=True, today=False):
        from hck_gpt.memory.proactive_monitor import proactive_monitor as pm
        sent = []
        m = mock.Mock(spec=type(pm))
        m._app_settings.return_value = {"gpt_curiosity": on}
        m._curiosity_day, m._lang, m.CURIOSITY_REPEAT_DAYS = "", "pl", 21
        m._dispatch_candidate.side_effect = lambda k, msg, meta: sent.append((k, msg)) or True
        with mock.patch.object(cu, "shown_today", lambda: today), \
                mock.patch.object(cu, "next_fact", lambda **k: {"id": "x", "big": ("5", "5"), "text": ("Fakt.", "Fact.")}):
            type(pm)._maybe_curiosity(m)
            type(pm)._maybe_curiosity(m)
        return sent

    def test_once(self):
        self.assertEqual(self.monitor(), [("curiosity", "hck_GPT: ✦ 5. Fakt.")])
        self.assertEqual(self.monitor(on=False), [])
        self.assertEqual(self.monitor(today=True), [])


if __name__ == "__main__":
    unittest.main()
