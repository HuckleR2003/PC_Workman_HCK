"""
core/db_guard.py - a history that repairs itself (2026-12-12)
=============================================================
PC Workman's value is months of history in one file, and SQLite's authors
list how a disk or a power cut can still damage one. So:

    heal_at_start()     before anything opens the databases: a file that
                        cannot be read, or that the last check marked, is
                        repaired or replaced
    start_background()  a minute after start: a full check, then one copy a
                        day, the last KEEP kept
    last_result         what heal_at_start() did, for one sentence to the user

Repair order: a complete read of the damaged file; if a page in it is broken,
every row around the broken page (2026-12-20: one bad page used to cost the
whole history when there was no copy yet), filled up from the newest good copy;
with neither, start a new history. The damaged file is never deleted, it moves to data/recovery/damaged
(the last one per database).

Copies live in data/recovery/db. "Delete my data" removes them too
(core/data_wipe.py).
"""
from __future__ import annotations

import glob
import math
import os
import shutil
import sqlite3
import threading
import time

KEEP = 3
CHECK_AFTER_S = 60
MIN_FREE = 500 * 1024 ** 2             # never fill a disk with copies
FULL_AT_START = 32 * 1024 ** 2         # a file this small is read whole in a blink (7 MB: 0.2 s)

last_result: dict = {}                 # {"hck_stats": "saved"|"copy:2026-12-11"|"new"}


def _app_dir() -> str:
    try:
        from utils.paths import APP_DIR
        return APP_DIR
    except Exception:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def databases() -> dict:
    """{short name: path}. Computed without importing the modules that open
    them."""
    from core.data_import import knowledge_db_path
    return {"hck_stats": os.path.join(_app_dir(), "data", "logs", "hck_stats.db"),
            "user_knowledge": knowledge_db_path()}


def _dir(*parts) -> str:
    return os.path.join(_app_dir(), "data", "recovery", *parts)


def _mark(name: str) -> str:
    return _dir(f"{name}.check_failed")


# ── is it healthy? ────────────────────────────────────────────────────────────
def check(path: str, full: bool = True) -> bool:
    """False only for real damage. Busy, locked or missing is not damage."""
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        return True
    con = None
    try:
        con = sqlite3.connect(path, timeout=5)
        con.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()
        if full:
            return [r[0] for r in con.execute("PRAGMA quick_check(1)")] == ["ok"]
        return True
    except sqlite3.OperationalError:
        return True                    # locked, no rights, no disk: not the file's fault
    except sqlite3.DatabaseError:
        return False                   # malformed, not a database
    finally:
        if con is not None:
            con.close()


def _q(name) -> str:
    """A table or column name from a file, quoted so it stays a name (2026-12-22)."""
    return '"' + str(name).replace('"', '""') + '"'


def _weight(path: str) -> int:
    """How much history a file holds: rows in all its tables."""
    try:
        con = sqlite3.connect(path, timeout=5)
        try:
            names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
            return sum(con.execute(f'SELECT COUNT(*) FROM {_q(n)}').fetchone()[0] for n in names)
        finally:
            con.close()
    except Exception:
        return 0


# ── copies ────────────────────────────────────────────────────────────────────
def copies(name: str) -> list:
    """Newest first."""
    return sorted(glob.glob(os.path.join(_dir("db"), f"{name}_????-??-??.db")), reverse=True)


def copy_today(name: str, path: str) -> bool:
    """One copy a day, made by SQLite itself while the program writes, and
    checked before it counts."""
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        return False
    folder = _dir("db")
    dst = os.path.join(folder, f"{name}_{time.strftime('%Y-%m-%d')}.db")
    if os.path.exists(dst):
        return False
    os.makedirs(folder, exist_ok=True)
    if shutil.disk_usage(folder).free < 2 * os.path.getsize(path) + MIN_FREE:
        return False
    tmp = dst + ".tmp"
    try:
        a, b = sqlite3.connect(path, timeout=10), sqlite3.connect(tmp)
        try:
            a.backup(b, pages=512, sleep=0.02)        # in small steps: writers wait little
        finally:
            b.close()
            a.close()
        if not check(tmp):
            os.remove(tmp)
            return False
        os.replace(tmp, dst)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False
    for old in copies(name)[KEEP:]:
        try:
            os.remove(old)
        except OSError:
            pass
    # what reading a copy leaves next to it, also of copies long gone
    for ext in ("-shm", "-wal"):
        for left in glob.glob(os.path.join(folder, f"{name}_????-??-??.db{ext}")):
            if not os.path.exists(left[:-len(ext)]):
                try:
                    os.remove(left)
                except OSError:
                    pass
    return True


# ── repair ────────────────────────────────────────────────────────────────────
def _sane(row, kinds) -> bool:
    """A row from a page next to the damage can be noise that still reads."""
    for v, kind in zip(row, kinds):
        if isinstance(v, str) and "\ufffd" in v:
            return False
        if v is not None and kind in ("REAL", "INTEGER") and (
                not isinstance(v, (int, float)) or not math.isfinite(v) or abs(v) > 1e15):
            return False
        if kind == "TIME" and not (isinstance(v, (int, float)) and 1e9 < v < time.time() + 2 * 86400):
            return False
    return True


def _rows_around(src, table: str, n: int):
    """Rows of one table in the order of their ids, without those on pages
    SQLite cannot read: a range that fails is split until only the bad ids are left out."""
    def read(lo, hi):
        return src.execute(f'SELECT rowid, * FROM {_q(table)} WHERE rowid BETWEEN ? AND ?', (lo, hi)).fetchall()
    step = max(500, n // 2000)
    todo = [(lo, min(n, lo + step - 1)) for lo in range(1, n + 1, step)][::-1]
    left = 60000                                    # tries: a file broken everywhere must not hold the start
    while todo and left:
        left -= 1
        lo, hi = todo.pop()
        try:
            yield from (r for r in read(lo, hi) if lo <= r[0] <= hi)
        except sqlite3.Error:
            if lo < hi:
                mid = (lo + hi) // 2
                todo += [(mid + 1, hi), (lo, mid)]


def _last_id(src, table: str) -> int:
    for sql, args in ((f'SELECT MAX(rowid) FROM {_q(table)}', ()), ("SELECT seq FROM sqlite_sequence WHERE name = ?", (table,))):
        try:
            got = src.execute(sql, args).fetchone()
            if got and got[0] and got[0] > 0:
                return int(got[0])
        except sqlite3.Error:
            pass
    return 2_000_000                                # unknown: look through the plausible ones


def _padded(path: str, tmp: str) -> str:
    """SQLite refuses a file shorter than its first page says: read a copy
    filled up with empty pages instead. Any other file is read as it is."""
    with open(path, "rb") as f:
        head = f.read(32)
    page = int.from_bytes(head[16:18], "big")
    want = int.from_bytes(head[28:32], "big") * (65536 if page == 1 else page)
    size = os.path.getsize(path)
    if not head.startswith(b"SQLite format 3") or not size < want < 50 * size:
        return path
    shutil.copy2(path, tmp)
    if os.path.exists(path + "-wal"):
        shutil.copy2(path + "-wal", tmp + "-wal")
    with open(tmp, "r+b") as f:
        f.truncate(want)
    return tmp


def _rescue(path: str, dst: str) -> int:
    """A new file with every row that can still be read. Returns how many."""
    n = 0
    src = out = None
    tmp = dst + ".read"
    try:
        path = _padded(path, tmp)
        src, out = sqlite3.connect(path, timeout=5), sqlite3.connect(dst)
        src.text_factory = lambda b: b.decode("utf-8", "replace")
        out.execute("PRAGMA synchronous=OFF")
        parts = src.execute("SELECT type, name, sql FROM sqlite_master WHERE sql IS NOT NULL AND name NOT LIKE 'sqlite_%'").fetchall()
        for kind, name, sql in parts:
            if kind != "table":
                continue
            out.execute(sql)
            cols = [(c[1], (c[2] or "").upper()) for c in out.execute(f'PRAGMA table_info({_q(name)})')]
            kinds = ["INTEGER"] + ["TIME" if c in ("timestamp", "ts") and t == "REAL" else t for c, t in cols]
            put = f'INSERT OR IGNORE INTO {_q(name)} (rowid, {", ".join(_q(c) for c, _ in cols)}) VALUES ({",".join("?" * (len(cols) + 1))})'
            for row in _rows_around(src, name, _last_id(src, name)):
                if _sane(row, kinds):
                    try:
                        n += out.execute(put, row).rowcount
                    except sqlite3.Error:
                        pass
        for kind, _name, sql in parts:
            if kind != "table":
                try:
                    out.execute(sql)
                except sqlite3.Error:
                    pass
        out.execute(f"PRAGMA user_version={int(src.execute('PRAGMA user_version').fetchone()[0])}")
        out.commit()
    except Exception:
        pass
    finally:
        for con in (src, out):
            if con is not None:
                con.close()
        for ext in ("", "-wal", "-shm"):
            if os.path.exists(tmp + ext):
                os.remove(tmp + ext)
    return n


def _fill(path: str, copy: str) -> None:
    """Rows the rescued file lost and an older copy still has (same ids, the
    copy was made from the same file)."""
    con = sqlite3.connect(path, timeout=5)
    try:
        con.execute("ATTACH DATABASE ? AS old", (copy,))
        have = {r[0] for r in con.execute("SELECT name FROM main.sqlite_master WHERE type='table'")}
        for (name,) in con.execute("SELECT name FROM old.sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'").fetchall():
            if name not in have:
                continue
            a = [c[1] for c in con.execute(f'PRAGMA main.table_info("{name}")')]
            if a != [c[1] for c in con.execute(f'PRAGMA old.table_info("{name}")')]:
                continue
            cols = ", ".join(f'"{c}"' for c in a)
            con.execute(f'INSERT OR IGNORE INTO main."{name}" (rowid, {cols}) SELECT rowid, {cols} FROM old."{name}"')
        con.commit()
    finally:
        con.close()


def _salvage(path: str, dst: str) -> str:
    """Write what can still be read into a new file: "whole", "part" or ""."""
    if _whole(path, dst):
        return "whole"
    try:
        if os.path.exists(dst):
            os.remove(dst)
        return "part" if _rescue(path, dst) and check(dst) and _weight(dst) > 0 else ""
    except OSError:
        return ""


def _whole(path: str, dst: str) -> bool:
    try:
        con = sqlite3.connect(path, timeout=5)
        try:
            con.execute("VACUUM INTO ?", (dst,))
        finally:
            con.close()
        return check(dst) and _weight(dst) > 0
    except Exception:
        return False


def heal(name: str, path: str) -> str:
    """Put a good file in place of a damaged one. Returns what was done."""
    damaged = _dir("damaged", f"{name}.db")
    saved = damaged + ".saved"
    os.makedirs(os.path.dirname(damaged), exist_ok=True)
    if os.path.exists(saved):
        os.remove(saved)
    best, what = None, "new"
    read = _salvage(path, saved)
    if read:
        best, what = saved, "saved"
    good = next((c for c in copies(name) if check(c)), None)
    if good and read == "part" and name == "hck_stats":    # what hck_GPT was told to forget stays forgotten
        try:
            _fill(saved, good)
        except sqlite3.Error:
            pass
    if good and (best is None or _weight(good) > _weight(best)):
        best, what = good, "copy:" + os.path.basename(good)[-13:-3]
    for ext in ("-wal", "-shm", ""):
        if os.path.exists(path + ext):
            _move(path + ext, damaged + ext)
        elif os.path.exists(damaged + ext):
            os.remove(damaged + ext)               # the leftovers of an older one
    if best:
        tmp = path + ".new"
        shutil.copy2(best, tmp)
        os.replace(tmp, path)
    if os.path.exists(saved):
        os.remove(saved)
    return what


def _move(src: str, dst: str) -> None:
    try:
        os.replace(src, dst)
    except OSError:                                # another drive
        shutil.copy2(src, dst)
        os.remove(src)


def heal_at_start(full: bool = False) -> dict:
    """Before the databases open. A small file is checked whole right here
    (2026-12-21: damage in the middle was found a minute later, and until the
    next start the program kept writing next to it). For a big one the full
    check runs in the background and leaves a mark for the next start."""
    last_result.clear()
    for name, path in databases().items():
        try:
            marked = os.path.exists(_mark(name))
            small = os.path.isfile(path) and os.path.getsize(path) <= FULL_AT_START
            if check(path, full=full or marked or small):
                if marked:
                    os.remove(_mark(name))
                continue
            last_result[name] = heal(name, path)
            if marked:
                os.remove(_mark(name))
        except Exception as e:
            print(f"[DB] {name}: {e}")
    return dict(last_result)


def daily() -> None:
    for name, path in databases().items():
        try:
            if check(path):
                copy_today(name, path)
            else:
                os.makedirs(_dir(), exist_ok=True)
                with open(_mark(name), "w", encoding="utf-8") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M"))
        except Exception as e:
            print(f"[DB] {name}: {e}")


def start_background() -> None:
    def _loop():
        time.sleep(CHECK_AFTER_S)
        while True:
            daily()
            time.sleep(6 * 3600)                   # a PC that never sleeps gets its copy too
    threading.Thread(target=_loop, daemon=True, name="db-guard").start()


def sentence(lang: str = "en") -> str:
    """One sentence for the user, or nothing."""
    if not last_result:
        return ""
    r = last_result.get("hck_stats") or next(iter(last_result.values()))
    pl = lang != "en"
    if r == "saved":
        return ("Plik historii był uszkodzony. Uratowałem z niego wszystko, co dało się odczytać." if pl else
                "The history file was damaged. Everything that could be read was saved.")
    if r.startswith("copy:"):
        d = r[5:]
        return (f"Plik historii był uszkodzony. Wróciła kopia z {d[8:10]}.{d[5:7]}.{d[:4]}." if pl else
                f"The history file was damaged. The copy from {d} took its place.")
    return ("Plik historii był uszkodzony i nie było jeszcze kopii. Historia zaczyna się od nowa, stary plik został." if pl else
            "The history file was damaged and there was no copy yet. History starts again; the old file is kept.")
