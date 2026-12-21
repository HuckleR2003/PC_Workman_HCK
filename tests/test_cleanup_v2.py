"""Cleanup 2.0 (2026-11-21): free space over time, what takes the space,
new places (Steam shaders per game, launchers, driver installers, developer
caches), the receipt before/after and Windows component cleanup.

Everything runs on folders and files these tests create. The real drives,
DISM and the real data folder are never touched: the history and the
analysis are pointed at temporary files, subprocess and the drive reading
are replaced.
"""
import os
import shutil
import tempfile
import time
import unittest
from unittest import mock

from core import cleanup, disk_history, disk_usage

DAY = 86400
GB = 1024 ** 3


def _file(folder, name, size=1000, age_s=3 * DAY):
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, name)
    with open(p, "wb") as f:
        f.write(b"x" * size)
    t = time.time() - age_s
    os.utime(p, (t, t))
    return p


class _Tmp(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        for mod, name, value in (
                (disk_history, "_path", lambda: os.path.join(self.dir, "hist.json")),
                (disk_usage, "_path", lambda: os.path.join(self.dir, "du.json"))):
            p = mock.patch.object(mod, name, value)
            p.start()
            self.addCleanup(p.stop)


class TestDiskHistory(_Tmp):

    def _days(self, frees, start=None, drive="C:"):
        start = start or time.time() - len(frees) * DAY
        for i, f in enumerate(frees):
            disk_history.record(now=start + i * DAY, sample={drive: (int(f), 500 * GB)})
        return start

    def test_one_point_a_day_last_wins(self):
        now = time.time()
        disk_history.record(now=now, sample={"C:": (10 * GB, 500 * GB)})
        disk_history.record(now=now + 60, sample={"C:": (9 * GB, 500 * GB)})
        s = disk_history.series("C:")
        self.assertEqual(len(s), 1)
        self.assertEqual(s[0][1], 9 * GB)

    def test_shrinking_drive_gives_pace_and_days_left(self):
        self._days([100 * GB - i * 2 * GB for i in range(10)])
        t = disk_history.trend("C:")
        self.assertAlmostEqual(t["per_day"] / GB, -2.0, places=1)
        self.assertEqual(disk_history.verdict(t), "shrinks")
        self.assertAlmostEqual(t["full_in"], 41, delta=1)       # 82 GB left at 2 GB a day

    def test_too_few_days_is_unknown_not_a_guess(self):
        self._days([50 * GB, 40 * GB, 30 * GB])
        self.assertEqual(disk_history.verdict(disk_history.trend("C:")), "unknown")

    def test_a_cleanup_is_not_counted_as_the_disk_growing(self):
        start = self._days([50 * GB - i * GB for i in range(8)])          # shrinks 1 GB/day
        day = start + 8 * DAY
        disk_history.mark("C:", 42 * GB, 60 * GB, 18 * GB, now=day)
        for i in range(1, 7):
            disk_history.record(now=day + i * DAY, sample={"C:": (60 * GB - i * GB, 500 * GB)})
        t = disk_history.trend("C:")
        self.assertLess(t["per_day"], 0)                      # still shrinking, not +18 GB
        self.assertEqual(len(disk_history.cleanups("C:")), 1)

    def test_steady_and_only_numbers_stored(self):
        self._days([80 * GB + (i % 2) * 50 * 1024 ** 2 for i in range(10)])
        self.assertEqual(disk_history.verdict(disk_history.trend("C:")), "steady")
        with open(os.path.join(self.dir, "hist.json"), encoding="utf-8") as f:
            txt = f.read()
        self.assertNotIn("\\\\", txt)                         # no paths at all

    def test_history_text_in_both_languages(self):
        from ui.pages.cleanup_page import history_text
        self._days([100 * GB - i * 2 * GB for i in range(10)])
        t = disk_history.trend("C:")
        self.assertIn("ubywa średnio 2,0 GB dziennie", history_text(t, "pl"))
        self.assertIn("2.0 GB a day", history_text(t, "en"))
        self.assertIn("Zbieram dane", history_text({"per_day": None}, "pl"))


class TestDiskUsage(_Tmp):

    def _tree(self):
        root = os.path.join(self.dir, "drive")
        _file(os.path.join(root, "Windows", "WinSxS"), "a.dll", 5000)
        _file(os.path.join(root, "Users", "me", "Downloads"), "big.iso", 9000)
        _file(os.path.join(root, "Users", "me", "proj", "node_modules", "x"), "i.js", 300)
        _file(root, "hiberfil.sys", 7000)
        return root

    def test_sizes_children_and_big_files(self):
        root = self._tree()
        before = {p: os.stat(p).st_mtime for p in [os.path.join(root, "hiberfil.sys")]}
        r = disk_usage.analyze(root)
        self.assertTrue(r["complete"])
        self.assertEqual(r["files"], 4)
        self.assertEqual(r["bytes"], 5000 + 9000 + 300 + 7000)
        kids = disk_usage.children(r)
        names = [os.path.basename(p) for p, _s, _d in kids]
        self.assertEqual(names, ["Users", "hiberfil.sys", "Windows"])      # 9300, 7000, 5000
        users = [p for p, _s, _d in kids if p.endswith("Users")][0]
        self.assertEqual(dict((os.path.basename(p), s) for p, s, _d in disk_usage.children(r, users)),
                         {"me": 9300})
        self.assertEqual(os.path.basename(r["big_files"][0][0]), "big.iso")
        # read only: nothing changed on the disk
        self.assertEqual(before, {p: os.stat(p).st_mtime for p in before})

    def test_stop_flag_ends_early_and_is_not_saved_as_complete(self):
        pr = disk_usage.Progress()
        pr.stop = True
        r = disk_usage.analyze(self._tree(), pr)
        self.assertFalse(r["complete"])

    def test_explanations(self):
        self.assertEqual(disk_usage.explain(r"C:\hiberfil.sys")["kind"], "tool")
        self.assertIn("powercfg /h off", disk_usage.explain(r"C:\hiberfil.sys")["act"]["pl"])
        e = disk_usage.explain(r"C:\Windows\WinSxS")
        self.assertEqual((e["kind"], e["action"]), ("tool", "components"))
        self.assertIn("Nigdy", e["act"]["pl"])
        self.assertEqual(disk_usage.explain(r"C:\Windows\Installer")["kind"], "system")
        self.assertEqual(disk_usage.explain(r"C:\Users\me\AppData\Local\Temp")["kind"], "cleanup")
        self.assertEqual(disk_usage.explain(r"D:\code\app\node_modules")["kind"], "app")
        self.assertIsNone(disk_usage.explain(r"C:\SomethingUnknown"))
        lib = os.path.join(self.dir, "MySteam")
        os.makedirs(os.path.join(lib, "steamapps"))
        self.assertEqual(disk_usage.explain(lib)["kind"], "app")
        for _rx, _k, what, act, _a in disk_usage.RULES:
            for d in (what, act):
                self.assertTrue(d["pl"] and d["en"])
                self.assertNotIn("—", d["pl"] + d["en"])

    def test_save_last_and_summary_for_gpt(self):
        r = disk_usage.analyze(self._tree())
        disk_usage.save(r)
        back = disk_usage.last()
        self.assertEqual(back["files"], 4)
        top = disk_usage.top_summary(back, 2)
        self.assertEqual([n for n, _s, _k in top], ["Users", "hiberfil.sys"])


class TestNewPlaces(unittest.TestCase):

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)

    def test_new_items_are_grouped_and_dev_caches_never_ticked(self):
        spec = {k: o for k, _f, o in cleanup.categories_spec()}
        for k in ("steam_shaders", "game_epic", "game_battlenet"):
            self.assertEqual(spec[k]["group"], "games")
        for k in ("dev_npm", "dev_pip", "dev_nuget", "dev_gradle"):
            self.assertEqual(spec[k]["group"], "dev")
            self.assertTrue(spec[k].get("manual"), k)
        self.assertTrue(spec["driver_installers"].get("admin"))
        self.assertEqual(cleanup.GROUPS, ("windows", "browsers", "games", "apps", "dev", "files"))

    def test_steam_game_names_from_the_manifest(self):
        steamapps = os.path.join(self.dir, "lib", "steamapps")
        _file(steamapps, "appmanifest_730.acf", 0)
        with open(os.path.join(steamapps, "appmanifest_730.acf"), "w", encoding="utf-8") as f:
            f.write('"AppState"\n{\n\t"appid"\t\t"730"\n\t"name"\t\t"Counter-Strike 2"\n}\n')
        sc = os.path.join(steamapps, "shadercache")
        self.assertEqual(cleanup.steam_game_name(os.path.join(sc, "730")), "Counter-Strike 2")
        self.assertEqual(cleanup.steam_game_name(os.path.join(sc, "440")), "Steam app 440")
        self.assertEqual(cleanup.steam_game_name(os.path.join(sc, "2558285942")), cleanup.NON_STEAM)

    def test_per_folder_detail_is_biggest_first(self):
        a = os.path.join(self.dir, "shadercache", "1")
        b = os.path.join(self.dir, "shadercache", "2")
        _file(a, "f.bin", 100)
        _file(b, "f.bin", 900)
        spec = [("steam_shaders", [os.path.join(self.dir, "shadercache", "*")],
                 {"group": "games", "per_folder": True})]
        with mock.patch.object(cleanup, "_recycle_bin", side_effect=RuntimeError), \
                mock.patch.object(cleanup, "_remember_scan", lambda c: None), \
                mock.patch.object(cleanup, "is_admin", lambda: False):
            cats = cleanup.scan(spec=spec)
        self.assertEqual([s for _n, s in cats[0].detail], [900, 100])

    def test_receipt_records_free_space_before_and_after(self):
        f = _file(os.path.join(self.dir, "t"), "old.tmp", 4000)
        c = cleanup.Category("user_temp", [os.path.dirname(f)], {"group": "windows"})
        c.files, c.size = [(f, 4000)], 4000
        marks = []
        frees = iter([{"C:": (10 * GB, 500 * GB)}, {"C:": (12 * GB, 500 * GB)}])
        with mock.patch.object(disk_history, "fixed_drives", lambda: next(frees)), \
                mock.patch.object(disk_history, "mark", lambda *a, **k: marks.append(a)), \
                mock.patch.object(cleanup, "_log", lambda r: None), \
                mock.patch.object(cleanup, "to_recycle_bin",
                                  lambda paths, undo=True: len([os.remove(p) for p in paths])):
            r = cleanup.clean([c])
        self.assertEqual(r["drives"], {"C:": [10 * GB, 12 * GB]})
        self.assertEqual(marks[0][0], "C:")
        from ui.pages.cleanup_page import CleanupPage
        self.assertIn("C:", CleanupPage._receipt(r))


class TestComponents(unittest.TestCase):

    def test_not_admin_runs_nothing(self):
        with mock.patch.object(cleanup, "is_admin", lambda: False), \
                mock.patch("subprocess.run", side_effect=AssertionError("ran")):
            self.assertEqual(cleanup.clean_components()["code"], "admin")

    def test_admin_runs_only_the_safe_dism_command(self):
        with mock.patch.object(cleanup, "is_admin", lambda: True), \
                mock.patch.object(cleanup, "_log", lambda r: None), \
                mock.patch.object(disk_history, "mark", lambda *a, **k: None), \
                mock.patch("subprocess.run") as run:
            run.return_value = mock.Mock(returncode=0)
            r = cleanup.clean_components()
        cmd = run.call_args.args[0]
        self.assertEqual([os.path.basename(cmd[0]).lower()] + cmd[1:], ["dism.exe", "/Online", "/Cleanup-Image", "/StartComponentCleanup"])
        self.assertNotIn("/ResetBase", " ".join(cmd))
        self.assertTrue(r["ok"])


class TestTipsAndGpt(_Tmp):

    def test_fast_shrinking_drive_gets_a_tip(self):
        from ui.pages.cleanup_page import speed_tips
        tips = speed_tips([], "pl", "C:", 40, {"per_day": -3 * GB, "days": 14})
        self.assertTrue(any("ubywa średnio 3,0 GB dziennie od 14 dni" in t for t, _a in tips))
        quiet = speed_tips([], "pl", "C:", 40, {"per_day": -0.1 * GB, "days": 14})
        self.assertEqual(len(quiet), 4)          # the general ones, with the disk guide

    def test_gpt_tells_the_trend_and_the_biggest_folders(self):
        from hck_gpt.responses.r_everyday import EverydayResponses
        for i in range(10):
            disk_history.record(now=time.time() - (10 - i) * DAY,
                                sample={"C:": (100 * GB - i * 2 * GB, 500 * GB)})
        disk_usage.save({"root": "C:\\", "tree": {"C:\\Users": 120 * GB, "C:\\Windows": 30 * GB},
                         "big_files": [], "files": 1})
        with mock.patch.dict(os.environ, {"SystemDrive": "C:"}):
            out = " ".join(EverydayResponses()._disk_story("pl"))
        self.assertIn("ubywa średnio", out)
        self.assertIn("Users 120,0 GB", out)


if __name__ == "__main__":
    unittest.main()
