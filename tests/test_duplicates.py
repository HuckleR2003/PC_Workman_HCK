"""Duplicates (core/duplicates.py), 2026-11-21. Temp folders only."""
import os
import tempfile
import time
import unittest

from core import duplicates as dup


def _write(path, data, mtime=None):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    if mtime:
        os.utime(path, (mtime, mtime))


class ScanTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        big = os.urandom(300 * 1024)
        same_size_other = bytearray(big)
        same_size_other[150 * 1024] ^= 0xFF            # same size, same ends, other middle
        now = time.time()
        _write(os.path.join(self.d, "Pictures", "trip.jpg"), big, now - 5000)
        _write(os.path.join(self.d, "Downloads", "trip (1).jpg"), big, now - 100)
        _write(os.path.join(self.d, "Desktop", "trip copy.jpg"), big, now)
        _write(os.path.join(self.d, "Desktop", "almost.jpg"), bytes(same_size_other), now)
        _write(os.path.join(self.d, "Desktop", "small.txt"), b"x" * 10)
        _write(os.path.join(self.d, "Desktop", "small2.txt"), b"x" * 10)
        _write(os.path.join(self.d, "Desktop", ".git", "pack.bin"), big)
        _write(os.path.join(self.d, "Desktop", "node_modules", "a.bin"), big)

    def test_finds_exact_copies_only(self):
        r = dup.scan([self.d], min_size=100 * 1024)
        self.assertEqual(len(r["groups"]), 1)
        g = r["groups"][0]
        names = [os.path.basename(f["path"]) for f in g["files"]]
        self.assertEqual(names[0], "trip.jpg", "the oldest copy comes first and stays")
        self.assertEqual(sorted(names[1:]), ["trip (1).jpg", "trip copy.jpg"])
        self.assertEqual(g["waste"], 2 * 300 * 1024)

    def test_small_files_ignored(self):
        r = dup.scan([self.d], min_size=100 * 1024)
        self.assertFalse(any("small" in f["path"] for g in r["groups"] for f in g["files"]))

    def test_oldest_never_removable_nothing_ticked_by_itself(self):
        g = dup.scan([self.d], min_size=100 * 1024)["groups"][0]
        paths = [f["path"] for f in g["files"]]
        self.assertEqual(dup.removable(g, set()), [])
        self.assertEqual(dup.removable(g, set(paths)), paths[1:])

    def test_stop(self):
        pr = dup.Progress()
        pr.stop = True
        r = dup.scan([self.d], pr=pr, min_size=100 * 1024)
        self.assertTrue(r["stopped"])

    def test_user_folders_exist(self):
        for _k, p in dup.user_folders():
            self.assertTrue(os.path.isdir(p))


class WindowTest(unittest.TestCase):
    def test_window_draws_a_result(self):
        import tkinter as tk
        from ui.pages.duplicates_window import DuplicatesWindow, _WIN
        root = tk.Tk()
        root.withdraw()
        try:
            d = tempfile.mkdtemp()
            a_, b_ = os.path.join(d, "a", "x.jpg"), os.path.join(d, "b", "x.jpg")
            _write(a_, b"1" * 10)
            _write(b_, b"1" * 10)
            w = DuplicatesWindow(root)
            w.result = {"groups": [{"size": 10, "waste": 10, "files": [
                {"path": a_, "mtime": 1}, {"path": b_, "mtime": 2}]}],
                "files": 2, "seconds": 1.0}
            w._draw()
            w._tick(b_, True)
            self.assertEqual(w._chosen(), [(b_, 10)])
            os.remove(a_)
            self.assertEqual(w._chosen(), [], "the copy that should stay is gone: keep the other")
            w._close()
            self.assertIsNone(_WIN["w"])
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
