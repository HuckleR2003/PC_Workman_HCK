"""tests.test_phase5_import_keys - Phase 5 of the next version (2026-11-28).

Loading exported data (checked, staged, applied at the next start with a
backup), the Cleanup scan's real progress and its filling square, and the
Up / Down / W / S page keys that never fire while typing.
"""
import io
import json
import os
import shutil
import tempfile
import unittest
import zipfile


def _zip(path, files):
    with zipfile.ZipFile(path, "w") as z:
        for name, data in files.items():
            z.writestr(name, data)


SQLITE = b"SQLite format 3\x00" + b"\x00" * 100


class TestInspect(unittest.TestCase):

    def setUp(self):
        self.d = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def _p(self, name="x.zip"):
        return os.path.join(self.d, name)

    def test_our_export_passes(self):
        from core import data_export, data_import
        res = data_export.export_zip(self.d)
        info = data_import.inspect(res["path"])
        self.assertTrue(info["ok"], info)

    def test_rejections(self):
        from core.data_import import inspect
        with open(self._p("a.zip"), "wb") as f:
            f.write(b"not a zip")
        self.assertEqual(inspect(self._p("a.zip"))["error"], "not_zip")
        _zip(self._p("b.zip"), {"settings/a.json": "{}"})
        self.assertEqual(inspect(self._p("b.zip"))["error"], "not_ours")
        _zip(self._p("c.zip"), {"README_IMPORT.txt": "x", "../../evil.json": "{}"})
        self.assertEqual(inspect(self._p("c.zip"))["error"], "unsafe")
        _zip(self._p("d.zip"), {"README_IMPORT.txt": "x", "settings/run.exe": "MZ"})
        self.assertEqual(inspect(self._p("d.zip"))["error"], "not_ours")
        _zip(self._p("e.zip"), {"README_IMPORT.txt": "x", "settings/a.json": "{broken"})
        self.assertEqual(inspect(self._p("e.zip"))["error"], "bad_file")
        _zip(self._p("f.zip"), {"README_IMPORT.txt": "x", "data/logs/hck_stats.db": b"nope"})
        self.assertEqual(inspect(self._p("f.zip"))["error"], "bad_file")


class TestStageAndApply(unittest.TestCase):

    def test_a_file_in_use_rolls_everything_back(self):
        """All or nothing: the first run of this test found a half import
        when the knowledge base was held open by another process."""
        from unittest import mock
        from core import data_import as di
        app = di._app_dir()
        cur = os.path.join(app, "settings", "phase5_roll.json")
        os.makedirs(os.path.dirname(cur), exist_ok=True)
        with open(cur, "w", encoding="utf-8") as f:
            json.dump({"who": "old"}, f)
        z = os.path.join(tempfile.mkdtemp(), "export.zip")
        _zip(z, {"README_IMPORT.txt": "x", "settings/phase5_roll.json": json.dumps({"who": "new"}),
                 "user_knowledge.db": SQLITE})
        real_copy = shutil.copy2

        def _copy(src, dst, *a, **k):
            if dst.endswith("phase5_locked.db"):
                raise PermissionError("in use")
            return real_copy(src, dst, *a, **k)
        locked = os.path.join(tempfile.mkdtemp(), "phase5_locked.db")
        try:
            di.stage(z)
            with mock.patch.object(di, "knowledge_db_path", return_value=locked), \
                    mock.patch.object(di.shutil, "copy2", _copy):
                out = di.apply_pending()
            self.assertEqual(out["applied"], 0)
            self.assertEqual(json.load(open(cur, encoding="utf-8"))["who"], "old")
            self.assertTrue(di.has_pending(), "kept for the next start")
        finally:
            os.remove(cur)
            di.cancel_pending()

    def test_staged_then_applied_with_a_backup(self):
        from unittest import mock
        from core import data_import as di
        app = di._app_dir()
        kdb = os.path.join(tempfile.mkdtemp(), "user_knowledge.db")
        patcher = mock.patch.object(di, "knowledge_db_path", return_value=kdb)
        patcher.start()
        self.addCleanup(patcher.stop)
        cur_settings = os.path.join(app, "settings", "phase5_probe.json")
        os.makedirs(os.path.dirname(cur_settings), exist_ok=True)
        with open(cur_settings, "w", encoding="utf-8") as f:
            json.dump({"who": "old"}, f)
        z = os.path.join(tempfile.mkdtemp(), "export.zip")
        _zip(z, {"README_IMPORT.txt": "x", "settings/phase5_probe.json": json.dumps({"who": "new"}),
                 "user_knowledge.db": SQLITE})
        try:
            res = di.stage(z)
            self.assertTrue(res["ok"])
            self.assertTrue(di.has_pending())
            self.assertEqual(json.load(open(cur_settings, encoding="utf-8"))["who"], "old",
                             "nothing changes before the next start")
            out = di.apply_pending()
            self.assertEqual(out["applied"], 2)
            self.assertEqual(json.load(open(cur_settings, encoding="utf-8"))["who"], "new")
            backup = os.path.join(out["backup"], "settings", "phase5_probe.json")
            self.assertEqual(json.load(open(backup, encoding="utf-8"))["who"], "old")
            self.assertFalse(di.has_pending())
            self.assertTrue(os.path.exists(kdb))
            self.assertEqual(di.apply_pending(), {})
        finally:
            for p in (cur_settings, di.knowledge_db_path()):
                if os.path.exists(p):
                    os.remove(p)
            di.cancel_pending()

    def test_relaunch_waits_for_this_copy_to_close(self):
        from utils.win_tools import restart_command
        cmd = restart_command()
        self.assertEqual(cmd[-2:], ["--after", str(os.getpid())])
        self.assertNotIn("cmd", [c.lower() for c in cmd])          # no shell in between


class TestCleanupProgress(unittest.TestCase):

    def test_progress_reports_each_place(self):
        from core import cleanup
        d = tempfile.mkdtemp()
        try:
            spec = [("temp_user", [d], {}), ("temp_win", [d], {})]
            seen = []
            cleanup.scan(spec=spec, progress=lambda a, b, k: seen.append((a, b)))
            self.assertEqual(seen[0], (0, 3))
            self.assertEqual(seen[-1], (3, 3))
            self.assertEqual([a for a, _ in seen], sorted(a for a, _ in seen))
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_square_fills_with_the_share_loaded(self):
        from ui.components.fill_square import rings, colour_at
        self.assertEqual(rings(0, 28), [])
        self.assertEqual(len(rings(14, 28)), 6)
        self.assertEqual(len(rings(28, 28)), 12)
        self.assertEqual(rings(5, 0), [])
        self.assertNotEqual(colour_at(0), colour_at(1))


class TestPageKeys(unittest.TestCase):

    def test_next_page_wraps_and_reads_subpages(self):
        from ui.components.sidebar_nav import SidebarNav
        order = ["my_pc", "dashboard", "process_center"]
        self.assertEqual(SidebarNav.next_page(order, "dashboard", 1), "process_center")
        self.assertEqual(SidebarNav.next_page(order, "process_center", 1), "my_pc")
        self.assertEqual(SidebarNav.next_page(order, "my_pc", -1), "process_center")
        self.assertEqual(SidebarNav.next_page(order, "my_pc.sensors", 1), "dashboard")
        self.assertEqual(SidebarNav.next_page(order, None, 1), "my_pc")

    def test_typing_is_never_taken(self):
        import tkinter as tk
        from ui.windows.main_window_expanded import ExpandedMainWindow as W
        root = tk.Tk()
        try:
            self.assertTrue(W.keys_belong_to_widget(tk.Entry(root)))
            self.assertTrue(W.keys_belong_to_widget(tk.Text(root)))
            self.assertFalse(W.keys_belong_to_widget(tk.Frame(root)))
            self.assertFalse(W.keys_belong_to_widget(None))
        finally:
            root.destroy()



class TestSquareArea(unittest.TestCase):

    def test_coloured_area_follows_the_progress(self):
        """At 38% the first version coloured about a sixth of the square."""
        from ui.components.fill_square import rings
        for done, total in ((11, 29), (6, 12), (1, 4)):
            side = rings(done, total)[-1][0]
            self.assertAlmostEqual(side ** 2, done / total, delta=0.05)

if __name__ == "__main__":
    unittest.main()
