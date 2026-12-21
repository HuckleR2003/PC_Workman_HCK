"""utils.log_trim - logs that only grow are cut back at start (2026-12-13).

The databases have their own limits. The text files next to them did not: the
minute averages, the chat journal, the freeze and error logs grew for as long
as the program was used. A file over LIMIT keeps its newest half of that, from
the start of a line, and a CSV keeps its header. Written aside and swapped in,
so a power cut leaves the old file or the new one.
"""
from __future__ import annotations

import os

LIMIT = 4 * 1024 * 1024
KINDS = (".log", ".jsonl", ".txt", ".csv")
# trimmed by age by the stats engine while the program runs
SKIP = {"raw_usage.csv"}


def trim(path: str, limit: int = LIMIT) -> bool:
    size = os.path.getsize(path)
    if size <= limit:
        return False
    tmp = path + ".trim"
    try:
        with open(path, "rb") as f:
            head = f.readline() if path.lower().endswith(".csv") else b""
            f.seek(size - limit // 2)
            f.readline()                           # the rest of a cut line
            tail = f.read()
        with open(tmp, "wb") as f:
            f.write(head + tail)
        os.replace(tmp, path)
        return True
    except OSError:
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


def trim_folder(folder: str, limit: int = LIMIT) -> list:
    done = []
    try:
        names = os.listdir(folder)
    except OSError:
        return done
    for n in names:
        if n.lower().endswith(KINDS) and n not in SKIP:
            try:
                if trim(os.path.join(folder, n), limit):
                    done.append(n)
            except OSError:
                pass
    return done
