"""hck_gpt/process_usage.py - "how much does X use" (2.0.0 week 2, 2026-12-07).

"how much ram is spotify using" and "ile pamięci bierze discord" got the
hardware card (RAM: 7.9 GB...). The audit calls it "a spec card instead of
usage" (pattern 2). This module finds the program a question names and
reads what it uses now (every instance together) and what it usually uses
(the per-process hourly history the stats engine keeps).

    name_in_text(text)  -> "spotify.exe" or ""   (fast: library + aliases, no psutil)
    asks_usage(text)    -> True when the question is about consumption
    measure(exe)        -> {"count", "cpu", "ram_mb"} or None when not running
    usual(exe, days=7)  -> {"cpu_avg", "cpu_max", "ram_avg", "ram_max", "hours"} or None
"""
from __future__ import annotations

import re
import time
import unicodedata

# words that are program names in the library but also everyday English
_AMBIGUOUS = {"agent", "code", "fork", "tail", "hunt", "raft", "wow", "zen", "rust",
              "bash", "curl", "mrt", "lsm", "upc", "gh", "py", "sfc",
              # plain words, not a program in a question ("obciążenie systemu", "using everything")
              "system", "systemu", "everything", "registry", "idle", "memory", "secure",
              # plain English words that are also a file name in the library
              # ("services using most resources" is not services.exe, 2.0.0 bank)
              "services", "consent", "element", "medal", "cargo", "cities", "launcher",
              "photos", "widgets", "defrag", "insomnia", "torrent", "resolve"}

_USAGE_RE = re.compile(
    r"\b(ram\w*|pamiec\w*|memory|cpu|procesor\w*|proca|proc|zuzyw\w*|zuzyc\w*|zjada\w*|zzera\w*|zre|"
    r"bierze|obciaz\w*|eat\w*|using|uses|use|hog\w*|consum\w*|so much|a lot of|tyle|duzo|mb|gb)\b")

_ALIASES = (
    ("vs code", "code.exe"), ("visual studio code", "code.exe"),
    ("edge webview", "msedgewebview2.exe"), ("webview2", "msedgewebview2.exe"),
    ("microsoft edge", "msedge.exe"), ("google chrome", "chrome.exe"),
    ("windows explorer", "explorer.exe"), ("eksplorator", "explorer.exe"),
    ("antimalware service", "msmpeng.exe"), ("windows defender", "msmpeng.exe"),
    ("service host", "svchost.exe"), ("runtime broker", "runtimebroker.exe"),
    ("desktop window manager", "dwm.exe"), ("teams", "ms-teams.exe"),
    ("davinci", "resolve.exe"),
)


def _fold(text: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", (text or "").lower())
                if unicodedata.category(c) != "Mn").replace("ł", "l")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s.!-]", " ", t)).strip()


def asks_usage(text: str) -> bool:
    return bool(_USAGE_RE.search(_fold(text)))


def _library() -> dict:
    try:
        from hck_gpt.process_library import process_library
        return process_library.processes
    except Exception:
        return {}


def name_in_text(text: str) -> str:
    """The program a question names, as its exe, or "". Polish endings are
    allowed ("discorda", "opery"). Library and aliases only: no process list."""
    folded = _fold(text)
    m = re.search(r"\b([\w.-]+\.exe)\b", folded)
    if m:
        return m.group(1)
    lib = _library()
    for alias, exe in _ALIASES:
        if alias in folded and (exe in lib or exe == "ms-teams.exe"):
            return exe
    words = [w for w in re.findall(r"[a-z0-9!]+", folded) if len(w) >= 3]
    bases = {}
    for exe in lib:
        base = exe.rsplit(".exe", 1)[0]
        if len(base) >= 3 and base not in _AMBIGUOUS:
            bases.setdefault(base, exe)
    for w in words:
        if w in bases:
            return bases[w]
    for w in words:
        if len(w) < 5:
            continue
        stem = w[:-1]
        if stem + "a" in bases:              # "opery", "operze" -> opera
            return bases[stem + "a"]
        for base, exe in bases.items():
            if len(base) >= 4 and base == stem:
                return exe
            if len(base) >= 5 and w.startswith(base) and len(w) - len(base) <= 2:
                return exe
    return ""


def measure(exe: str, sample_s: float = 0.4):
    """Every running instance of *exe* together: CPU % of the whole machine
    and resident RAM in MB. None when it is not running."""
    try:
        import psutil
    except Exception:
        return None
    want = exe.lower()
    procs = []
    for p in psutil.process_iter(["name", "memory_info"]):
        try:
            if (p.info.get("name") or "").lower() == want:
                procs.append(p)
        except Exception:
            continue
    if not procs:
        return None
    for p in procs:
        try:
            p.cpu_percent(None)
        except Exception:
            pass
    time.sleep(sample_s)
    cpu = ram = 0.0
    for p in procs:
        try:
            cpu += p.cpu_percent(None)
            mem = p.info.get("memory_info")
            ram += (mem.rss / 1_048_576) if mem else 0.0
        except Exception:
            continue
    return {"count": len(procs), "cpu": cpu / (psutil.cpu_count() or 1), "ram_mb": ram}


def usual(exe: str, days: int = 7):
    """What it usually uses, from the per-process hourly history (the stats
    engine records every program above 0.1% CPU or 1 MB). None without rows."""
    try:
        from hck_stats_engine.db_manager import db_manager
        if not db_manager.is_ready:
            return None
        conn = db_manager.get_connection()
        if not conn:
            return None
        names = {exe.lower(), exe.lower().rsplit(".exe", 1)[0]}
        since = time.time() - days * 86400
        q = ",".join("?" * len(names))
        rows = conn.execute(
            f"SELECT cpu_avg, cpu_max, ram_avg_mb, ram_max_mb, active_seconds "
            f"FROM process_hourly_stats WHERE process_name IN ({q}) AND timestamp >= ?",
            (*names, since)).fetchall()
    except Exception:
        return None
    rows = [tuple(r) for r in rows]
    if not rows:
        return None
    weight = sum(max(1, r[4] or 0) for r in rows)
    return {
        "cpu_avg": sum(r[0] * max(1, r[4] or 0) for r in rows) / weight,
        "cpu_max": max(r[1] for r in rows),
        "ram_avg": sum(r[2] * max(1, r[4] or 0) for r in rows) / weight,
        "ram_max": max(r[3] for r in rows),
        "hours": len(rows),
    }


def typical_ram_max(info: dict):
    """Upper end of the library's typical RAM ("100-300MB" -> 300), or None."""
    m = re.search(r"(\d+)\s*-\s*(\d+)\s*(mb|gb)", str((info or {}).get("typical_ram", "")).lower())
    if not m:
        return None
    v = float(m.group(2))
    return v * 1024 if m.group(3) == "gb" else v


def top_in_window(since: float, until: float, n: int = 3) -> list:
    """Programs that worked hardest between *since* and *until*, from the
    hourly per-process stats (hours that overlap the span): [{"name",
    "cpu_avg", "cpu_max", "ram_max", "minutes"}], busiest first."""
    try:
        from hck_stats_engine.db_manager import db_manager
        if not db_manager.is_ready:
            return []
        conn = db_manager.get_connection()
        if not conn:
            return []
        rows = conn.execute(
            "SELECT process_name, cpu_avg, cpu_max, ram_max_mb, active_seconds "
            "FROM process_hourly_stats WHERE timestamp >= ? AND timestamp < ?",
            (int(since // 3600) * 3600, until)).fetchall()
    except Exception:
        return []
    acc: dict = {}
    for name, cpu_avg, cpu_max, ram_max, secs in (tuple(r) for r in rows):
        if (name or "").lower() in ("pc workman hck.exe", "python.exe", "pythonw.exe"):
            continue
        a = acc.setdefault(name, {"name": name, "w": 0.0, "secs": 0, "cpu_max": 0.0, "ram_max": 0.0})
        s = max(1, secs or 0)
        a["w"] += (cpu_avg or 0) * s
        a["secs"] += s
        a["cpu_max"] = max(a["cpu_max"], cpu_max or 0)
        a["ram_max"] = max(a["ram_max"], ram_max or 0)
    out = [{"name": a["name"], "cpu_avg": a["w"] / a["secs"], "cpu_max": a["cpu_max"],
            "ram_max": a["ram_max"], "minutes": a["secs"] / 60} for a in acc.values()]
    out.sort(key=lambda a: a["cpu_avg"] * a["minutes"], reverse=True)
    return out[:n]
