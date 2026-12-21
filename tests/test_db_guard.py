"""core/db_guard.py on real SQLite files, really damaged (2026-12-12)."""
import os
import sqlite3
import tempfile
import time
import unittest
from unittest import mock

from core import data_wipe, db_guard as g


def _make(path, days):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    c = sqlite3.connect(path)
    c.execute("CREATE TABLE IF NOT EXISTS daily_stats (day INTEGER, note TEXT)")
    c.executemany("INSERT INTO daily_stats VALUES (?, ?)", [(i, "x" * 400) for i in range(days)])
    c.commit()
    c.close()


def _rows(path):
    c = sqlite3.connect(path)
    try:
        return c.execute("SELECT COUNT(*) FROM daily_stats").fetchone()[0]
    finally:
        c.close()


class DbCase(unittest.TestCase):

    def setUp(self):
        self.app = tempfile.mkdtemp(prefix="pcw_db_")
        self.db = os.path.join(self.app, "data", "logs", "hck_stats.db")
        for p in (mock.patch.object(g, "_app_dir", return_value=self.app),
                  mock.patch.object(g, "databases", return_value={"hck_stats": self.db})):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(g.last_result.clear)

    def _break(self, start=4096, size=60000):
        with open(self.db, "r+b") as f:
            f.seek(start)
            f.write(b"\xa5" * size)

    def _break_header(self):
        with open(self.db, "r+b") as f:
            f.write(b"not a database at all")


class TestHeal(DbCase):

    def test_healthy_or_missing_is_left_alone(self):
        self.assertEqual(g.heal_at_start(), {})
        _make(self.db, 10)
        self.assertEqual(g.heal_at_start(full=True), {})
        self.assertEqual(_rows(self.db), 10)

    def test_copy_takes_the_place_of_a_damaged_file(self):
        _make(self.db, 500)
        self.assertTrue(g.copy_today("hck_stats", self.db))
        self._break_header()
        res = g.heal_at_start()
        self.assertEqual(res, {"hck_stats": "copy:" + time.strftime("%Y-%m-%d")})
        self.assertEqual(_rows(self.db), 500)
        self.assertTrue(os.path.exists(os.path.join(self.app, "data", "recovery", "damaged", "hck_stats.db")))
        self.assertIn("Wróciła kopia z " + time.strftime("%d.%m.%Y"), g.sentence("pl"))

    def test_damage_inside_is_found_in_the_background_and_healed_next_time(self):
        _make(self.db, 2000)
        g.copy_today("hck_stats", self.db)
        self._break()
        g.daily()
        self.assertTrue(os.path.exists(g._mark("hck_stats")))
        self.assertEqual(list(g.heal_at_start()), ["hck_stats"])
        self.assertEqual(_rows(self.db), 2000)
        self.assertFalse(os.path.exists(g._mark("hck_stats")))
        self.assertEqual(g.heal_at_start(), {}, "healed every time")

    def test_damaged_copy_is_never_used(self):
        _make(self.db, 300)
        g.copy_today("hck_stats", self.db)
        new = g.copies("hck_stats")[0]
        old = os.path.join(os.path.dirname(new), "hck_stats_2026-01-01.db")
        _make(old, 200)
        with open(new, "r+b") as f:
            f.write(b"broken broken broken")
        self._break_header()
        self.assertEqual(g.heal_at_start(), {"hck_stats": "copy:2026-01-01"})
        self.assertEqual(_rows(self.db), 200)

    def _history(self, n, first=0):
        os.makedirs(os.path.dirname(self.db), exist_ok=True)
        c = sqlite3.connect(self.db)
        c.execute("CREATE TABLE IF NOT EXISTS minute_stats (id INTEGER PRIMARY KEY AUTOINCREMENT, timestamp REAL NOT NULL, cpu_avg REAL, note TEXT)")
        c.execute("CREATE INDEX IF NOT EXISTS i ON minute_stats(timestamp)")
        c.executemany("INSERT INTO minute_stats (timestamp, cpu_avg, note) VALUES (?, ?, ?)",
                      [(time.time() - 9e5 + i * 60, i % 100, "żółw " * 8) for i in range(first, first + n)])
        c.commit()
        c.close()

    def _minutes(self):
        c = sqlite3.connect(self.db)
        try:
            self.assertEqual(c.execute("PRAGMA integrity_check(1)").fetchone()[0], "ok")
            return c.execute("SELECT COUNT(*) FROM minute_stats").fetchone()[0]
        finally:
            c.close()

    def test_one_bad_page_does_not_cost_the_history(self):
        """2026-12-20: without a copy yet, 5,275 minutes became 0."""
        self._history(5000)
        self._break(start=200000, size=8192)
        self.assertEqual(g.heal_at_start(full=True), {"hck_stats": "saved"})
        self.assertGreater(self._minutes(), 4600)
        self._history(3)                                  # and it can be written again

    def test_a_file_cut_short_keeps_what_is_left(self):
        self._history(5000)
        os.truncate(self.db, int(os.path.getsize(self.db) * 0.6))
        self.assertEqual(g.heal_at_start(full=True), {"hck_stats": "saved"})
        self.assertGreater(self._minutes(), 1500)
        self.assertEqual([f for f in os.listdir(os.path.join(self.app, "data", "recovery", "damaged")) if f != "hck_stats.db"], [])

    def test_the_copy_fills_the_hole_and_today_stays(self):
        self._history(4000)
        g.copy_today("hck_stats", self.db)
        self._history(1000, first=4000)                   # written after the copy
        self._break(start=150000, size=8192)
        self.assertEqual(g.heal_at_start(full=True), {"hck_stats": "saved"})
        self.assertEqual(self._minutes(), 5000)

    def test_without_any_copy_the_old_file_is_kept(self):
        _make(self.db, 50)
        self._break_header()
        self.assertEqual(g.heal_at_start(), {"hck_stats": "new"})
        self.assertFalse(os.path.exists(self.db))
        self.assertTrue(os.path.exists(os.path.join(self.app, "data", "recovery", "damaged", "hck_stats.db")))

    def test_a_locked_file_is_not_a_damaged_one(self):
        _make(self.db, 5)
        c = sqlite3.connect(self.db)
        c.execute("BEGIN EXCLUSIVE")
        try:
            with mock.patch.object(g.sqlite3, "connect", lambda p, timeout=0: sqlite3.Connection(p, timeout=0.1)):
                self.assertTrue(g.check(self.db))
        finally:
            c.rollback()
            c.close()


class TestCopies(DbCase):

    def test_one_a_day_and_three_kept(self):
        _make(self.db, 5)
        for d in ("2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04"):
            _make(os.path.join(self.app, "data", "recovery", "db", f"hck_stats_{d}.db"), 1)
        self.assertTrue(g.copy_today("hck_stats", self.db))
        self.assertFalse(g.copy_today("hck_stats", self.db), "a second copy the same day")
        names = [os.path.basename(c) for c in g.copies("hck_stats")]
        self.assertEqual(names, [f"hck_stats_{time.strftime('%Y-%m-%d')}.db", "hck_stats_2026-01-04.db",
                                 "hck_stats_2026-01-03.db"])

    def test_never_on_a_full_disk(self):
        _make(self.db, 5)
        with mock.patch.object(g.shutil, "disk_usage", return_value=mock.Mock(free=1000)):
            self.assertFalse(g.copy_today("hck_stats", self.db))
        self.assertEqual(g.copies("hck_stats"), [])

    def test_copied_while_the_program_writes(self):
        _make(self.db, 5)
        c = sqlite3.connect(self.db)
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("INSERT INTO daily_stats VALUES (99, 'in the wal')")
        c.commit()
        try:
            self.assertTrue(g.copy_today("hck_stats", self.db))
        finally:
            c.close()
        self.assertEqual(_rows(g.copies("hck_stats")[0]), 6)

    def test_delete_my_data_takes_the_copies_too(self):
        _make(self.db, 5)
        g.copy_today("hck_stats", self.db)
        old = os.path.join(self.app, "data", "backup_before_import_2026", "settings", "a.json")
        os.makedirs(os.path.dirname(old))
        open(old, "w").close()
        way_back = os.path.join(self.app, "data", "recovery", "change_journal.json")
        open(way_back, "w").close()
        with mock.patch.object(data_wipe, "_app_dir", return_value=self.app):
            t = data_wipe.targets()
        self.assertIn(g.copies("hck_stats")[0], t)
        self.assertIn(old, t)
        self.assertNotIn(way_back, t)


if __name__ == "__main__":
    unittest.main()
