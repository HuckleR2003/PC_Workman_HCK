"""Size and last use of installed programs (core/unused_programs.py)."""
import datetime as dt
import os
import struct
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from core import unused_programs as up  # noqa: E402

TODAY = dt.date(2026, 12, 12)
OLD = dt.date(2026, 3, 1)


def _prog(name, folder="", **kw):
    return dict({"name": name, "publisher": "X", "key": name, "kb": 0, "date": "20250101", "folder": folder, "icon": "", "uninstall": ""}, **kw)


class Base(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name

    def make(self, name, *files, size=1000):
        folder = os.path.join(self.dir, name)
        for f in files or (name.lower() + ".exe",):
            p = os.path.join(folder, f)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as fh:
                fh.write(b"x" * size)
        return folder

    def scan(self, installed, win=None, own=None, steam=None, first=OLD):
        return up.programs(installed, steam or {}, (win or {}, first), (own or {}, None), TODAY)


class TestLastUse(Base):
    def test_long_unused_comes_first_and_used_is_left_alone(self):
        a, b = self.make("Alpha"), self.make("Beta")
        d = self.scan([_prog("Beta", b, kb=900000), _prog("Alpha", a, kb=10)],
                      win={os.path.join(a, "alpha.exe").lower(): dt.date(2026, 5, 1)}, own={"beta.exe": TODAY})
        self.assertEqual([(r["name"], r["stale"], r["seen_by"]) for r in d["rows"]], [("Alpha", True, "windows"), ("Beta", False, "pcw")])

    def test_the_newest_record_wins(self):
        a = self.make("Alpha")
        d = self.scan([_prog("Alpha", a)], win={os.path.join(a, "alpha.exe").lower(): dt.date(2026, 4, 1)}, own={"alpha.exe": dt.date(2026, 12, 1)})
        self.assertEqual(d["rows"][0]["last"], dt.date(2026, 12, 1))
        self.assertFalse(d["rows"][0]["stale"])

    def test_running_the_uninstaller_is_not_use(self):
        a = self.make("Alpha", "alpha.exe", "unins000.exe")
        d = self.scan([_prog("Alpha", a)], win={os.path.join(a, "unins000.exe").lower(): TODAY}, own={"unins000.exe": TODAY})
        self.assertIsNone(d["rows"][0]["last"])

    def test_a_start_menu_shortcut_counts(self):
        d = self.scan([_prog("GIMP 2.10.34-2", self.make("G", "x.exe"))], win={"gimp 2.10.34": dt.date(2026, 11, 23)})
        self.assertEqual(d["rows"][0]["last"], dt.date(2026, 11, 23))

    def test_young_records_and_fresh_installs_advise_nothing(self):
        a = self.make("Alpha")
        self.assertFalse(self.scan([_prog("Alpha", a)], first=dt.date(2026, 11, 20))["rows"][0]["stale"])
        self.assertFalse(self.scan([_prog("Alpha", a, date="20261201")])["rows"][0]["stale"])
        self.assertFalse(self.scan([_prog("Alpha", a)], first=None)["rows"][0]["stale"])

    def test_installed_last_month_is_not_unused_for_three(self):
        r = {"by_others": False, "last": None, "installed": TODAY - dt.timedelta(days=45)}
        self.assertFalse(up.is_stale(r, OLD, TODAY))
        self.assertTrue(up.is_stale(dict(r, installed=TODAY - dt.timedelta(days=120)), OLD, TODAY))

    def test_another_part_of_a_known_game_is_a_game(self):
        from core.game_library import same_series
        self.assertTrue(same_series("Need for Speed™ Most Wanted"))
        for name in ("Microsoft 365 - pl-pl", "OBS Studio", "Notion 7.10.0", "The Best Editor"):
            self.assertFalse(same_series(name), name)

    def test_not_seen_is_never_called_never_used(self):
        d = self.scan([_prog("Alpha", self.make("Alpha"))])
        self.assertEqual(up.last_text(d["rows"][0], d["since"], "pl", TODAY), "nie widziany od 01.03.2026")
        self.assertEqual(up.last_text(d["rows"][0], d["since"], "en", TODAY), "not seen since 01.03.2026")

    def test_steam_gives_the_day_and_the_size(self):
        steam = {"42": {"bytes": 5 * 1024 ** 3, "last": dt.date(2026, 2, 1), "folder": self.make("Game")}}
        r = self.scan([_prog("Big Game", key="Steam App 42")], steam=steam)["rows"][0]
        self.assertEqual((r["bytes"], r["exact"], r["stale"], r["seen_by"]), (5 * 1024 ** 3, True, True, "steam"))


class TestWhatIsListed(Base):
    def test_drivers_runtimes_and_windows_parts_are_left_out(self):
        for n in ("Microsoft Visual C++ 2013 Redistributable (x64)", "NVIDIA Sterownik graficzny 610.88", "Microsoft .NET SDK 10.0.400 (x64)",
                  "NVIDIA PhysX", "Microsoft Edge", "Microsoft Windows Desktop Runtime - 8.0", "Realtek Audio", "PawnIO", "Malwarebytes Security"):
            self.assertEqual(self.scan([_prog(n, self.make("F"), kb=5000)])["rows"], [], n)
        self.assertEqual(len(self.scan([_prog("Driver Booster 14", self.make("DB"))])["rows"]), 1)

    def test_tools_other_programs_call_get_no_verdict(self):
        r = self.scan([_prog("Git", self.make("Git"))])["rows"][0]
        self.assertFalse(r["stale"])
        self.assertEqual(up.last_text(r, OLD, "en"), "used by other programs")

    def test_an_entry_without_its_files_is_counted_apart(self):
        d = self.scan([_prog("Gone", os.path.join(self.dir, "nope"), kb=99999), _prog("Gone Steam", key="Steam App 7"),
                       _prog("Msi only", kb=2048, uninstall="MsiExec.exe /I{X}")])
        self.assertEqual(d["gone"], ["Gone", "Gone Steam"])
        self.assertEqual([r["name"] for r in d["rows"]], ["Msi only"])

    def test_add_ons_in_one_folder_are_one_program(self):
        f = self.make("RimWorld")
        d = self.scan([_prog("RimWorld - Royalty", f), _prog("RimWorld", f), _prog("RimWorld - Ideology", f)])
        self.assertEqual([(r["name"], r["addons"]) for r in d["rows"]], [("RimWorld", 2)])

    def test_a_shared_folder_is_never_a_programs_own(self):
        env = os.environ
        for p in ("C:\\", env["SystemRoot"], env["ProgramFiles"], env["USERPROFILE"], env["LOCALAPPDATA"], env["LOCALAPPDATA"] + r"\Programs",
                  env["SystemRoot"] + r"\System32", env["ProgramData"] + r"\Package Cache\{X}"):
            self.assertFalse(up._own(os.path.normpath(p)), p)
        self.assertTrue(up._own(r"C:\Frostpunk"))


class TestSizes(Base):
    def test_the_folder_is_measured_without_other_programs_in_it(self):
        a = self.make("Launcher", "launcher.exe", r"games\big\big.exe", r"steamapps\common\x\x.exe", size=1000)
        inner = os.path.join(a, "games", "big")
        rows = self.scan([_prog("Launcher", a, kb=1), _prog("Big", inner)])["rows"]
        up.measure(rows)
        self.assertEqual({r["name"]: r["bytes"] for r in rows}, {"Launcher": 1000, "Big": 1000})

    def test_a_link_is_not_followed(self):
        a, b = self.make("A"), self.make("B", size=50000)
        import _winapi
        _winapi.CreateJunction(b, os.path.join(a, "link"))
        self.assertEqual(up.folder_bytes(a)[0], 1000)

    def test_words(self):
        self.assertEqual((up.size_text(3 * 1024 ** 3 // 2), up.size_text(3 * 1024 ** 3 // 2, "en"), up.size_text(None)), ("1,5 GB", "1.5 GB", "?"))
        for days, word in ((0, "dziś"), (1, "wczoraj"), (5, "5 dni temu"), (95, "3 miesiące temu"), (170, "6 miesięcy temu"), (800, "2 lata temu")):
            self.assertEqual(up.ago(TODAY - dt.timedelta(days=days), "pl", TODAY), word)


class TestRecords(unittest.TestCase):
    def test_windows_time_is_read_and_nonsense_is_refused(self):
        n = int((dt.datetime(2026, 5, 4, 12) - dt.datetime(1601, 1, 1)).total_seconds() * 10 ** 7)
        self.assertEqual(up._filetime_day(struct.pack("<Q", n)), dt.date(2026, 5, 4))
        for bad in (0, 12622780800000000, 2 ** 64 - 1):
            self.assertIsNone(up._filetime_day(struct.pack("<Q", bad)))

    def test_kept_on_purpose_is_left_alone_and_can_come_back(self):
        import tempfile
        from core import kept_programs as kp
        rows = [{"name": n, "bytes": 5, "last": None, "stale": True} for n in ("Old  Game", "Tool")]
        data = {"rows": rows, "since": OLD, "gone": []}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(kp, "_path", lambda: os.path.join(d, "kept.json")):
            self.assertEqual(len(up.summary(data)["stale"]), 2)
            kp.keep("old game")
            s = up.summary(data)
            self.assertEqual(([r["name"] for r in s["stale"]], [r["name"] for r in s["kept"]], s["bytes"]), (["Tool"], ["Old  Game"], 5))
            kp.keep("Old Game", False)
            self.assertEqual(len(up.summary(data)["stale"]), 2)
            with open(kp._path(), "w", encoding="utf-8") as f:
                f.write('{"names": 7}')
            self.assertEqual(kp.names(), set())

    def test_visual_studio_is_a_tool_for_others(self):
        for name in ("Visual Studio Community 2026", "Microsoft Visual Studio Professional 2022", "Visual Studio Build Tools 2022"):
            self.assertTrue(up._BY_OTHERS.search(name), name)
        self.assertFalse(up._BY_OTHERS.search("Visual Studio Code"))

    def test_the_module_only_reads(self):
        with open(up.__file__, encoding="utf-8") as f:
            src = f.read()
        for word in ("SetValue", "DeleteKey", "CreateKey", "os.remove", "rmtree", "subprocess", "unlink", "startfile"):
            self.assertNotIn(word, src)


class TestChatAndWindow(unittest.TestCase):
    def _lines(self, rows, since=OLD, lang="pl"):
        from hck_gpt.responses.builder import ResponseBuilder
        with mock.patch.object(up, "quick", return_value={"rows": rows, "since": since, "gone": []}):
            return ResponseBuilder()._resp_stale_apps(mock.Mock(raw_text=""), lang)

    def test_the_answer_has_size_day_and_the_list(self):
        r = {"name": "Alpha", "bytes": 2 * 1024 ** 3, "last": None, "stale": True, "by_others": False, "installed": None}
        text = "\n".join(self._lines([r]))
        for part in ("2,0 GB", "Alpha", "nie widziany od 01.03.2026", "{{act:programs|last|"):
            self.assertIn(part, text)
        self.assertIn("take the most space", "\n".join(self._lines([dict(r, stale=False, last=TODAY)], lang="en")))

    def test_the_card_and_the_cleanup_page_open_the_window(self):
        for rel in (("hck_gpt", "panel.py"), ("ui", "pages", "cleanup_page.py")):
            with open(os.path.join(ROOT, *rel), encoding="utf-8") as f:
                self.assertIn("open_programs(", f.read())


if __name__ == "__main__":
    unittest.main()
