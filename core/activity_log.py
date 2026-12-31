"""
core/activity_log.py - what each feature did on its own (2.1.0, 2026-12-23)
===========================================================================
Marcin's idea: one place where the user (and we, from an export) can read
exactly what the freezer froze and woke, what a cleanup deleted, which
service or power plan TURBO changed. After a week of the freezer he wants to
see whether something was frozen by mistake, and which kinds of programs
should never be touched.

This is NOT core/change_journal.py. The journal is the way back (what is
changed right now and must be put back); this log is the story (what
happened, kept for 90 days, never acted on).

    eid = start("guard", "Spotify.exe", "frozen", why="idle 5 min", eid=entry)
    ...
    end(eid, "window")               # one line: frozen 14:02, woken 14:21
    event("health_center", "Temporary files", "cleaned", bytes=123456)

One line per EPISODE: a freeze and its wake are one entry, not two. The file
holds a start record and an end record with the same id; reading joins them.

Rules:
  * the caller never waits: records go to a queue, a background thread
    writes them (start(), end() and event() return at once, never raise);
  * the file is <log_dir>/activity/activity.jsonl (one JSON per line), the
    full one moves to activity.1.jsonl at MAX_BYTES and anything older than
    KEEP_DAYS is left out when it moves; "Delete my data" removes the folder;
  * program names only: a path is cut to its file name before it is written,
    no user name, no PC name;
  * it stays on this PC: nothing here goes to telemetry (PRIVACY.md).
"""
from __future__ import annotations

import atexit
import json
import os
import queue
import re
import threading
import time
import uuid

KEEP_DAYS = 90
MAX_BYTES = 4 * 1024 * 1024
QUICK_WAKE_S = 120                 # woken this soon after a freeze: probably a wrong freeze

FEATURES = ("guard", "hibernation", "turbo", "auto_optimizer", "services", "ram_flush", "auto_cleanup",
            "gpt_actions", "health_center", "startup", "fans", "explorer_menu", "sure_delete", "disk_center")

# how an episode ended (the UI words are in ui/components/activity_log_view.py)
HOW = ("window", "auto", "turbo_off", "user", "app_exit", "recovery", "gone", "in_use", "failed",
       "game_over")

_Q: "queue.Queue" = queue.Queue(maxsize=20000)
_lock = threading.Lock()
_state = {"thread": None, "dropped": 0, "written": 0, "errors": 0}

# hardware helpers whose freeze breaks sound keys, the GPU panel or the touchpad
_DRIVER_WORDS = ("nvcontainer", "nvdisplay", "nvidia", "rtkaud", "realtek", "amdrs", "radeon", "igfx",
                 "intel", "audio", "driver", "synaptics", "elan", "logi", "razer", "corsair", "asus",
                 "armoury", "msi", "dolby", "nahimic", "waves")


# ── where ─────────────────────────────────────────────────────────────────────
def folder() -> str:
    try:
        from utils.paths import log_dir
        base = log_dir()
    except Exception:
        base = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "logs")
    return os.path.join(base, "activity")


def _path(n: int = 0) -> str:
    return os.path.join(folder(), "activity.jsonl" if n == 0 else f"activity.{n}.jsonl")


# ── what is written ───────────────────────────────────────────────────────────
def _name(target) -> str:
    """A program or thing, never a path: C:\\Users\\Ann\\x.exe -> x.exe."""
    s = str(target or "").strip()
    if "\\" in s or "/" in s:
        s = s.replace("/", "\\").rstrip("\\").rsplit("\\", 1)[-1]
    return s[:120]


def sensitive(name: str, exe: str = "") -> str:
    """"protected" | "windows" | "driver" | "" - what makes a program one that
    a feature should never have touched. Judged when the record is written,
    because the path itself is never stored."""
    try:
        from core.protected_processes import is_protected
        if is_protected(name, exe):
            return "protected"
    except Exception:
        pass
    el = (exe or "").lower().replace("/", "\\")
    windir = (os.environ.get("SystemRoot") or r"C:\Windows").lower().rstrip("\\") + "\\"
    if el.startswith(windir):
        return "windows"
    nl = (name or "").lower()
    if any(w in nl for w in _DRIVER_WORDS):
        return "driver"
    return ""


_PATH = re.compile(r"(?:[A-Za-z]:|\\\\[^\\/\s]+)[\\/][^\s\"'<>|]*")


def _scrub(text) -> str:
    """Free text without a path, the user's name or the computer's name:
    "C:\\Users\\Ann\\a.tmp" -> "a.tmp", "Ann" -> "*" (2.1.0 review)."""
    s = str(text or "")
    if not s:
        return s
    if "\\" in s or "/" in s:
        s = _PATH.sub(lambda m: _name(m.group(0)) or "*", s)
    who = _who()
    return who.sub("*", s) if who else s


_WHO: list = []


def _who():
    """The user's, computer's and domain's names as whole words (built once)."""
    if not _WHO:
        names = {(os.environ.get(v) or "").strip() for v in ("USERNAME", "COMPUTERNAME", "USERDOMAIN")}
        names = sorted((n for n in names if len(n) >= 3), key=len, reverse=True)
        _WHO.append(re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, names)) + r")(?!\w)", re.IGNORECASE)
                    if names else None)
    return _WHO[0]


def _clean(data: dict) -> dict:
    out = {}
    for k, v in (data or {}).items():
        if k in ("exe", "path", "user", "computer"):
            continue                            # never stored
        if isinstance(v, (int, float, bool)) or v is None:
            out[k] = v
        else:
            out[k] = _name(v) if k in ("name", "target", "program") else _scrub(v)[:200]
    return out


def _put(rec: dict) -> None:
    try:
        _Q.put_nowait(rec)
    except queue.Full:
        _state["dropped"] += 1
        return
    _ensure_thread()


def start(feature: str, target, action: str, why: str = "", eid: str | None = None, exe: str = "",
          **data) -> str:
    """An episode begins (a freeze, a slowed program, a stopped service).
    Returns its id for end(). Never blocks, never raises."""
    try:
        eid = str(eid or uuid.uuid4().hex[:12])
        name = _name(target)
        rec = {"k": "s", "id": eid, "t": round(time.time(), 1), "f": feature, "tg": name, "a": action,
               "why": _scrub(why)[:160], "d": _clean(data)}
        crit = sensitive(name, exe)
        if crit:
            rec["crit"] = crit
        _put(rec)
        return eid
    except Exception:
        return str(eid or "")


def end(eid, how: str, **data) -> None:
    """The episode with this id is over: how = one of HOW."""
    try:
        if not eid:
            return
        _put({"k": "e", "id": str(eid), "t": round(time.time(), 1), "how": _scrub(how)[:80], "d": _clean(data)})
    except Exception:
        pass


def event(feature: str, target, action: str, why: str = "", exe: str = "", **data) -> None:
    """Something done at once (a cleanup, a service set to manual, a curve
    applied): an episode that starts and ends together."""
    try:
        name = _name(target)
        rec = {"k": "x", "id": uuid.uuid4().hex[:12], "t": round(time.time(), 1), "f": feature, "tg": name,
               "a": action, "why": _scrub(why)[:160], "d": _clean(data)}
        crit = sensitive(name, exe)
        if crit:
            rec["crit"] = crit
        _put(rec)
    except Exception:
        pass


# ── the writer (a background thread) ──────────────────────────────────────────
def _ensure_thread() -> None:
    t = _state["thread"]
    if t is not None and t.is_alive():
        return
    with _lock:
        t = _state["thread"]
        if t is not None and t.is_alive():
            return
        t = threading.Thread(target=_writer, daemon=True, name="activity-log")
        _state["thread"] = t
        t.start()


def _writer() -> None:
    while True:
        rec = _Q.get()
        batch = [rec]
        try:
            while len(batch) < 500:
                batch.append(_Q.get_nowait())
        except queue.Empty:
            pass
        try:
            _append(batch)
            _state["written"] += len(batch)
        except Exception:
            _state["errors"] += 1
        finally:
            for _ in batch:
                _Q.task_done()


def _append(batch: list) -> None:
    os.makedirs(folder(), exist_ok=True)
    p = _path()
    lines = "".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n" for r in batch)
    with open(p, "a", encoding="utf-8", newline="\n") as f:
        f.write(lines)
    try:
        if os.path.getsize(p) > MAX_BYTES:
            _rotate()
    except OSError:
        pass


def _rotate() -> None:
    """The full file becomes activity.1.jsonl (the older one goes), keeping
    only what is younger than KEEP_DAYS."""
    p, old = _path(), _path(1)
    cut = time.time() - KEEP_DAYS * 86400
    keep = [r for r in _read_file(p) if r.get("t", 0) >= cut]
    tmp = old + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        for r in keep:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    os.replace(tmp, old)
    open(p, "w").close()


def flush(timeout: float = 2.0) -> bool:
    """Wait until everything queued is on the disk (tests, closing)."""
    end_t = time.time() + timeout
    while time.time() < end_t:
        if _Q.unfinished_tasks == 0:
            return True
        time.sleep(0.01)
    return False


atexit.register(lambda: flush(1.0))


def stats() -> dict:
    return {"queued": _Q.qsize(), "written": _state["written"], "dropped": _state["dropped"],
            "errors": _state["errors"]}


# ── reading ───────────────────────────────────────────────────────────────────
_parsed = {}                         # path -> ((size, mtime_ns), records): read once per change


def _read_file(p: str) -> list:
    """The records of one file. Parsed again only when the file changed (24.12:
    at 90 days and 8 MB every read took a quarter of a second, the export 3 s).
    Callers only read the records, never change them."""
    try:
        st = os.stat(p)
        key = (st.st_size, st.st_mtime_ns)
    except OSError:
        _parsed.pop(p, None)
        return []
    hit = _parsed.get(p)
    if hit is not None and hit[0] == key:
        return hit[1]
    out = _parse(p)
    _parsed[p] = (key, out)
    return out


def _parse(p: str) -> list:
    out = []
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            for i, line in enumerate(f):
                if i % 2000 == 1999:
                    time.sleep(0)           # let the UI thread run while a big file is read
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except ValueError:
                    continue                # a line cut by a power loss
    except OSError:
        pass
    return out


def episodes(feature: str | None = None, since: float | None = None, only_sensitive: bool = False) -> list:
    """Episodes newest first: {id, f, tg, a, why, start, end (None while
    open), how, dur, crit, d}."""
    cut = time.time() - KEEP_DAYS * 86400
    since = max(since or 0, cut)
    by_id, ends = {}, {}
    for r in _read_file(_path(1)) + _read_file(_path()):
        k = r.get("k")
        if k in ("s", "x"):
            by_id[r.get("id")] = r
        elif k == "e":
            ends[r.get("id")] = r
    out = []
    for eid, r in by_id.items():
        t0 = r.get("t", 0)
        e = ends.get(eid)
        t1 = t0 if r.get("k") == "x" else (e.get("t") if e else None)
        if (t1 or time.time()) < since and t0 < since:
            continue
        if feature and r.get("f") != feature:
            continue
        if only_sensitive and not r.get("crit"):
            continue
        d = dict(r.get("d") or {})
        if e:
            d.update(e.get("d") or {})
        out.append({"id": eid, "f": r.get("f"), "tg": r.get("tg", ""), "a": r.get("a", ""),
                    "why": r.get("why", ""), "start": t0, "end": t1,
                    "how": "now" if r.get("k") == "x" else (e.get("how") if e else None),
                    "dur": (t1 - t0) if t1 is not None else None, "crit": r.get("crit", ""),
                    "instant": r.get("k") == "x", "d": d})
    out.sort(key=lambda x: x["start"], reverse=True)
    return out


def grouped(eps: list, window_s: float = 15) -> list:
    """One line for one program's family: msedge.exe frozen as 4 processes
    within seconds and woken together reads "msedge.exe ×4"."""
    out = []
    for ep in eps:
        last = out[-1] if out else None
        if (last and not ep["instant"] and not last["instant"] and last["f"] == ep["f"]
                and last["tg"].lower() == ep["tg"].lower() and last["a"] == ep["a"]
                and abs(last["start"] - ep["start"]) <= window_s and last["how"] == ep["how"]
                and ((last["end"] is None) == (ep["end"] is None))
                and (ep["end"] is None or abs((last["end"] or 0) - ep["end"]) <= window_s)):
            last["n"] = last.get("n", 1) + 1
            last["start"] = min(last["start"], ep["start"])
            continue
        out.append(dict(ep, n=1))
    return out


def counts(since: float | None = None) -> dict:
    """{feature: grouped episodes} for the list on the left."""
    eps = episodes(since=since)
    res = {f: 0 for f in FEATURES}
    for g in grouped(eps):
        res[g["f"]] = res.get(g["f"], 0) + 1
    return res


def times_for(eps: list) -> dict:
    """{program (lowercase): how many grouped episodes} - "12x this week"."""
    res = {}
    for g in grouped(eps):
        k = g["tg"].lower()
        res[k] = res.get(k, 0) + 1
    return res


def summary(feature: str | None = None, since: float | None = None, eps: list | None = None) -> dict:
    """The week in numbers for one feature (or all). eps: episodes already read."""
    eps = grouped(episodes(feature, since) if eps is None else eps)
    timed = [e for e in eps if not e["instant"]]
    programs = {}
    for e in timed:
        p = programs.setdefault(e["tg"].lower(), {"name": e["tg"], "n": 0, "max": 0.0})
        p["n"] += 1
        p["max"] = max(p["max"], e["dur"] or (time.time() - e["start"]))
    top = sorted(programs.values(), key=lambda p: (-p["n"], p["name"].lower()))
    quick = [e for e in timed if e["dur"] is not None and e["dur"] < QUICK_WAKE_S
             and e["how"] in ("window", "user", "in_use")]
    now = time.time()
    return {"episodes": len(eps), "programs": len(programs),
            "total_s": sum((e["dur"] if e["dur"] is not None else max(0.0, now - e["start"])) * e.get("n", 1)
                           for e in timed),
            "longest_s": max([p["max"] for p in programs.values()] or [0]),
            "top": top[:8], "quick": quick[:20], "critical": [e for e in eps if e["crit"]][:20]}


def export_text(since: float | None = None, lang: str = "en") -> str:
    """A plain text for us: program names only, no user, no PC name, no
    folders (they are never stored in the first place)."""
    since = since or time.time() - 7 * 86400
    lines = ["PC Workman activity log export",
             f"from {time.strftime('%Y-%m-%d', time.localtime(since))} "
             f"to {time.strftime('%Y-%m-%d', time.localtime())}", ""]
    try:
        from utils.app_version import APP_VERSION
        lines.insert(1, f"version {APP_VERSION}")
    except Exception:
        pass
    every = episodes(since=since)              # read once, not once per feature
    for f in FEATURES:
        s = summary(f, since, [e for e in every if e["f"] == f])
        if not s["episodes"]:
            continue
        lines.append(f"[{f}] episodes {s['episodes']}, programs {s['programs']}, "
                     f"total {int(s['total_s'] // 60)} min")
        for p in s["top"]:
            lines.append(f"  {p['name']}: {p['n']}x, longest {int(p['max'] // 60)} min")
        for e in s["quick"]:
            lines.append(f"  QUICK {e['tg']}: woken after {int(e['dur'])} s ({e['how']})")
        for e in s["critical"]:
            lines.append(f"  SENSITIVE ({e['crit']}) {e['tg']}: {e['a']}, {e['how'] or 'open'}")
        lines.append("")
    lines.append("All episodes:")
    for e in grouped(every):
        t0 = time.strftime("%m-%d %H:%M", time.localtime(e["start"]))
        dur = "" if e["instant"] else (f" {int(e['dur'])}s" if e["dur"] is not None else " open")
        n = f" x{e['n']}" if e.get("n", 1) > 1 else ""
        extra = ", ".join(f"{k}={v}" for k, v in sorted(e["d"].items()) if k not in ("pid",))
        lines.append(f"{t0} {e['f']} {e['tg']}{n} {e['a']}{dur} why={e['why'] or '-'} how={e['how'] or '-'}"
                     + (f" {extra}" if extra else "") + (f" SENSITIVE={e['crit']}" if e["crit"] else ""))
    return "\n".join(lines) + "\n"
