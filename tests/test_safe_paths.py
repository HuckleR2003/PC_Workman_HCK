"""Cleanup and Duplicates never reach a file that lives somewhere else
(2026-12-12): junctions, symbolic links, hard links, files changed after the
scan, an old scan, places too wide to clean.

Only folders made here are used. Nothing goes to the real Recycle Bin.
"""
import os
import shutil
import subprocess
import tempfile
import time
import unittest
from unittest import mock

from core import cleanup, duplicates
from utils import safe_paths

DAY = 86400


def _file(folder, name, data=b"x" * 1000, age_s=3 * DAY):
    os.makedirs(folder, exist_ok=True)
    p = os.path.join(folder, name)
    with open(p, "wb") as f:
        f.write(data)
    t = time.time() - age_s
    os.utime(p, (t, t))
    return p


def _junction(link, target):
    subprocess.run(["cmd", "/c", "mklink", "/J", link, target], capture_output=True, check=True)


@unittest.skipUnless(os.name == "nt", "Windows junctions")
class _Box(unittest.TestCase):

    def setUp(self):
        self.dir = os.path.realpath(tempfile.mkdtemp())
        self.links = []
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(lambda: [os.rmdir(x) for x in self.links if os.path.lexists(x)])
        self.temp = os.path.join(self.dir, "Temp")
        self.docs = os.path.join(self.dir, "Documents")
        self.thesis = _file(self.docs, "thesis.docx")
        self.junk = _file(self.temp, "old.tmp")
        for name, value in (("_recycle_bin", mock.Mock(side_effect=RuntimeError)),
                            ("_remember_scan", lambda c: None), ("_log", lambda r: None),
                            ("_receipt", lambda o, b: None), ("is_admin", lambda: False),
                            ("_running", lambda names: set())):
            p = mock.patch.object(cleanup, name, value)
            p.start()
            self.addCleanup(p.stop)

    def link(self, link, target):
        _junction(link, target)
        self.links.insert(0, link)
        return link

    def scan(self, folder=None, **opts):
        c, = cleanup.scan(spec=[("user_temp", [folder or self.temp], {"group": "windows", **opts})])
        return c


class TestCleanup(_Box):

    def test_a_junction_in_temp_is_not_entered(self):
        self.link(os.path.join(self.temp, "link"), self.docs)
        c = self.scan()
        self.assertEqual([p for p, _s in c.files], [self.junk])
        r = cleanup.clean([c])
        self.assertEqual(r["files"], 1)
        self.assertTrue(os.path.exists(self.thesis))

    def test_a_folder_that_is_itself_a_junction_is_dropped(self):
        c = self.scan(self.link(os.path.join(self.dir, "Temp2"), self.docs))
        self.assertEqual((c.folders, c.files), ([], []))

    def test_a_profile_that_is_a_junction_is_dropped(self):
        base = os.path.join(self.dir, "User Data")
        good = _file(os.path.join(base, "Default", "Cache"), "f_1")
        _file(os.path.join(self.docs, "Cache"), "mine.txt")
        self.link(os.path.join(base, "Profile 1"), self.docs)
        c = self.scan(os.path.join(base, "*", "Cache"))
        self.assertEqual([p for p, _s in c.files], [good])

    def test_moved_downloads_still_work(self):
        big = _file(self.docs, "big.iso", age_s=200 * DAY)
        moved = self.link(os.path.join(self.dir, "Downloads"), self.docs)
        with mock.patch.object(cleanup, "BIG_FILE", 500):
            c = self.scan(moved, recycle=True, manual=True, top_only=True, big_only=True)
        self.assertEqual([os.path.basename(p) for p, _s in c.files], [os.path.basename(big)])
        self.assertEqual(cleanup._still_safe(c, [c.files[0][0]]), [c.files[0][0]])

    def test_a_folder_swapped_for_a_junction_after_the_scan(self):
        sub = os.path.join(self.temp, "sub")
        _file(sub, "thesis.docx")
        c = self.scan()
        self.assertEqual(len(c.files), 2)
        shutil.rmtree(sub)
        self.link(sub, self.docs)
        # even the same size and date do not help: the place is another one
        c.seen.clear()
        cleanup.clean([c])
        self.assertTrue(os.path.exists(self.thesis))
        self.assertFalse(os.path.exists(self.junk))

    def test_a_file_changed_after_the_scan_stays(self):
        c = self.scan()
        with open(self.junk, "wb") as f:
            f.write(b"somebody saved their work here")
        r = cleanup.clean([c])
        self.assertTrue(os.path.exists(self.junk))
        self.assertEqual((r["files"], r["skipped"]), (0, 1))

    def test_an_old_scan_deletes_nothing(self):
        c = self.scan()
        c.scanned -= cleanup.SCAN_MAX_AGE_S + 1
        r = cleanup.clean([c])
        self.assertTrue(r["stale"])
        self.assertTrue(os.path.exists(self.junk))

    def test_wide_places_are_refused(self):
        self.assertTrue(safe_paths.holds_user_or_system("C:\\"))
        self.assertTrue(safe_paths.holds_user_or_system(os.path.expanduser("~")))
        self.assertTrue(safe_paths.holds_user_or_system(os.environ["WINDIR"]))
        self.assertTrue(safe_paths.holds_user_or_system(os.path.join(self.dir, "nope")))
        self.assertFalse(safe_paths.holds_user_or_system(self.temp))
        self.assertEqual(cleanup._expand([os.path.expanduser("~")]), [])

    def test_the_real_places_are_still_found(self):
        # this PC's own temporary folder is not lost by the new checks
        with mock.patch.dict(os.environ, {"TEMP": self.temp}):
            spec = {k: f for k, f, _o in cleanup.categories_spec()}
        self.assertEqual(cleanup._expand(spec["user_temp"]), [self.temp])


class TestDuplicates(_Box):

    def test_one_file_seen_through_a_junction_is_not_a_copy(self):
        self.link(os.path.join(self.temp, "link"), self.docs)
        r = duplicates.scan([self.docs, self.temp], min_size=1)
        paths = [f["path"] for g in r["groups"] for f in g["files"]]
        self.assertFalse(any("link" in p for p in paths), paths)

    def test_a_folder_given_as_a_junction_is_not_a_copy_either(self):
        other = self.link(os.path.join(self.dir, "Docs2"), self.docs)
        self.assertEqual(duplicates.scan([self.docs, other], min_size=1)["groups"], [])

    def test_hard_links_are_one_file(self):
        os.remove(self.junk)
        os.link(self.thesis, os.path.join(self.docs, "same.docx"))
        self.assertEqual(duplicates.scan([self.docs], min_size=1)["groups"], [])

    def _group(self):
        copy = _file(self.docs, "thesis copy.docx", age_s=DAY)
        os.remove(self.junk)
        g, = duplicates.scan([self.docs], min_size=1)["groups"]
        return g, copy

    def test_a_real_copy_may_go(self):
        g, copy = self._group()
        self.assertEqual(duplicates.still_safe(g, [copy]), [copy])

    def test_nothing_goes_when_the_original_changed_or_vanished(self):
        g, copy = self._group()
        with open(self.thesis, "ab") as f:
            f.write(b"!")
        self.assertEqual(duplicates.still_safe(g, [copy]), [])
        os.remove(self.thesis)
        self.assertEqual(duplicates.still_safe(g, [copy]), [])

    def test_a_copy_edited_after_the_scan_stays(self):
        g, copy = self._group()
        with open(copy, "ab") as f:
            f.write(b"new chapter")
        self.assertEqual(duplicates.still_safe(g, [copy]), [])


if __name__ == "__main__":
    unittest.main()
