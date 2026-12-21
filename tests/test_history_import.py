"""tests.test_history_import (2026-12-07, 2.0.0): one DeepMonitor history
across PC Workman folders. Temporary folders only: no real database is read."""
import hashlib
import os
import sqlite3
import tempfile
import time
import unittest

NOW = time.time()
DAY = 86400


def _make(folder, rows, extra_col=False):
    d = os.path.join(folder, "data", "logs")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "hck_stats.db")
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE deepmonitor_snapshots (id INTEGER PRIMARY KEY, ts REAL NOT NULL, "
              "date_str TEXT NOT NULL, cpu_load REAL, gpu_temp REAL"
              + (", only_here REAL" if extra_col else "") + ")")
    for ts, load in rows:
        c.execute("INSERT INTO deepmonitor_snapshots (ts, date_str, cpu_load, gpu_temp) VALUES (?,?,?,?)",
                  (ts, "x", load, 50.0))
    c.commit()
    c.close()
    return p


def _count(p):
    c = sqlite3.connect(p)
    try:
        return c.execute("SELECT COUNT(*) FROM deepmonitor_snapshots").fetchone()[0]
    finally:
        c.close()


def _digest(p):
    with open(p, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


class TestHistoryImport(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.cur = os.path.join(self.root, "PC_Workman_HCK_2.0.0")
        self.dst = _make(self.cur, [(NOW - 60, 10)])
        self.old = _make(os.path.join(self.root, "PC_Workman_HCK_1.9.8"),
                         [(NOW - 3 * DAY, 20), (NOW - 2 * DAY, 30), (NOW - 30, 99)], extra_col=True)
        self.la = os.path.join(self.root, "LocalAppData")
        self.store = _make(os.path.join(self.la, "PC_Workman_HCK"),
                           [(NOW - 300 * DAY, 1), (NOW - 100 * DAY, 40)])
        _make(os.path.join(self.root, "SomethingElse"), [(NOW - DAY, 5)])

    def test_finds_older_folders_and_the_store_install_only(self):
        from core.history_import import candidates
        found = candidates(self.cur, self.la)
        self.assertIn(self.old, found)
        self.assertIn(os.path.join(self.la, "PC_Workman_HCK", "data", "logs", "hck_stats.db"), found)
        self.assertNotIn(self.dst, found)
        self.assertFalse(any("SomethingElse" in p for p in found))

    def test_copies_missing_samples_once(self):
        from core.history_import import import_all
        before = _digest(self.old)
        res = import_all(self.dst, self.cur, local_appdata=self.la)
        # 1.9.8: two old samples; the one 30 s from ours counts as the same sample
        self.assertEqual(res[self.old], 2)
        # store install: the 300-day-old sample is past the retention
        self.assertEqual(sum(res.values()), 3)
        self.assertEqual(_count(self.dst), 4)
        # every start: nothing new, nothing doubled
        self.assertEqual(sum(import_all(self.dst, self.cur, local_appdata=self.la).values()), 0)
        self.assertEqual(_count(self.dst), 4)
        # the source is only read
        self.assertEqual(_digest(self.old), before)

    def test_time_travel_sees_the_joined_history(self):
        import core.time_travel as tt
        from core.history_import import import_all
        import_all(self.dst, self.cur, local_appdata=self.la)
        st = tt.stats("all", db_path=self.dst)
        self.assertEqual(st["samples"], 4)
        self.assertEqual(st["cols"]["cpu_load"]["max"], 40)

    def test_build_in_dist_looks_beside_the_project(self):
        from core.history_import import candidates
        build = os.path.join(self.cur, "dist", "PC_Workman_2.0.0")
        _make(build, [(NOW, 1)])
        sibling = _make(os.path.join(self.cur, "dist", "PC_Workman_1.9.9"), [(NOW - DAY, 2)])
        found = candidates(build, self.la)
        self.assertIn(sibling, found)
        self.assertIn(self.old, found)
        self.assertIn(self.dst, found)       # the project's own data is another folder here

    def test_missing_or_broken_source_adds_nothing(self):
        from core.history_import import import_one
        bad = os.path.join(self.root, "broken.db")
        with open(bad, "wb") as fh:
            fh.write(b"not a database")
        self.assertEqual(import_one(self.dst, bad), 0)
        self.assertEqual(import_one(self.dst, os.path.join(self.root, "nope.db")), 0)
        self.assertFalse(os.path.exists(os.path.join(self.root, "nope.db")))
        self.assertEqual(_count(self.dst), 1)


if __name__ == "__main__":
    unittest.main()
