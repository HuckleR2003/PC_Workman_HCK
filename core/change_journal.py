"""
core/change_journal.py - write it down first, then change it (2026-12-12)
=========================================================================
One list of everything PC Workman has changed for a while and has to put
back: paused or slowed-down processes, services stopped by TURBO, the power
plan TURBO switched away from.

    entry_id = begin("process", pid, before, by="hibernation")
    if entry_id is None: do not make the change
    ...make the change...
    close(entry_id)          when it failed, or after it was put back

The entry is on the disk BEFORE the change happens. Whatever stops the
program in between (a crash, Task Manager, the power going out), the next
start finds the entry and puts things back. An entry whose change never
happened is harmless: waking a process that is awake does nothing.

No record, no change: when the disk refuses the entry (full, read-only),
begin() returns None and the caller leaves the system alone.

Until this date every part kept its own file and wrote it AFTER the change
(settings/turbo_suspended.json, settings/turbo_state.json,
data/cache/hibernation_sleeping.json). Those are still read once after an
update from an older version; see legacy_* in the modules that wrote them.

The file is data/recovery/change_journal.json: outside data/cache and
settings/, so "Delete my data", the export and an import never touch it.

Changes hck_GPT makes for good, with the user's yes, are not here: they have
their own history with UNDO (core/gpt_actions.py).

Kept free of heavy imports on purpose: core/guardian.py loads it in a process
that should be small.
"""
from __future__ import annotations

import os
import threading
import time
import uuid

KINDS = ("process", "service", "power")
_lock = threading.RLock()


def _app_dir() -> str:
    try:
        from utils.paths import APP_DIR
        return APP_DIR
    except Exception:
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


_PATH = os.path.join(_app_dir(), "data", "recovery", "change_journal.json")


# ── the file ──────────────────────────────────────────────────────────────────
def _load() -> list:
    from utils.prefs_io import load_json
    data = load_json(_PATH, {})
    items = data.get("open", []) if isinstance(data, dict) else []
    return [e for e in items if isinstance(e, dict) and e.get("id") and e.get("kind") in KINDS]


def _store(items: list) -> bool:
    from utils.prefs_io import save_json, remove_json
    if not items:
        remove_json(_PATH)
        return not os.path.exists(_PATH)
    return save_json(_PATH, {"open": items})


def _owner() -> dict:
    try:
        import psutil
        return {"pid": os.getpid(), "created": psutil.Process().create_time()}
    except Exception:
        return {"pid": os.getpid(), "created": 0.0}


_OWNER: dict = {}


# ── the four calls everyone uses ──────────────────────────────────────────────
def begin(kind: str, target, before: dict, by: str, label: str = "") -> str | None:
    """Record what is about to change and what it was. None = not recorded,
    so the change must not be made."""
    global _OWNER
    from core import safe_mode
    if kind not in KINDS or safe_mode.active:
        return None
    if not _OWNER or _OWNER.get("pid") != os.getpid():
        _OWNER = _owner()
    entry = {"id": uuid.uuid4().hex[:12], "kind": kind, "target": str(target),
             "label": label or str(target), "by": by, "before": dict(before),
             "ts": time.time(), "owner": dict(_OWNER)}
    with _lock:
        items = _load()
        # One entry per thing: the FIRST record knows the original state, a
        # second one would record our own change as "what it was".
        for e in items:
            if (e["kind"] == kind and e["target"] == entry["target"]
                    and (kind != "process" or _same_before(e["before"], before))):
                return e["id"]
        return entry["id"] if _store(items + [entry]) else None


def _same_before(a: dict, b: dict) -> bool:
    return (abs(float(a.get("created") or 0) - float(b.get("created") or 0)) < 2.0
            and a.get("behavior") == b.get("behavior"))


def close(*ids) -> None:
    """The change was put back, or never happened."""
    ids = {i for i in ids if i}
    if not ids:
        return
    with _lock:
        items = _load()
        left = [e for e in items if e["id"] not in ids]
        if len(left) != len(items):
            _store(left)


def entries(kind: str | None = None, by: str | None = None, target=None) -> list:
    """Open entries, newest first."""
    with _lock:
        items = _load()
    return sorted((e for e in items
                   if (kind is None or e["kind"] == kind)
                   and (by is None or e.get("by") == by)
                   and (target is None or e["target"] == str(target))),
                  key=lambda e: e.get("ts", 0), reverse=True)


# ── putting a process back ────────────────────────────────────────────────────
def same_process(proc, before: dict) -> bool:
    """True when *proc* is still the process we changed, not another one that
    Windows gave the same number to later."""
    try:
        created = float(before.get("created") or 0.0)
        if created and abs(proc.create_time() - created) > 2.0:
            return False
        name = before.get("name") or ""
        return not name or proc.name().lower() == name.lower()
    except Exception:
        return False


def undo_process(proc, before: dict) -> None:
    """Resume a paused process, or give a slowed-down one the priority and
    the power mode it had before (not always 'normal')."""
    if before.get("behavior") == "freeze":
        proc.resume()
        return
    from utils import eco_qos
    eco_qos.restore(proc.pid, before.get("eco"))
    nice = before.get("original_nice")
    try:
        proc.nice(int(nice) if nice is not None else 0x20)     # 0x20 = normal
    except Exception:
        proc.nice(0x20)


def owner_alive(entry: dict) -> bool:
    """The PC Workman that made this entry still runs (and is not us)."""
    owner = entry.get("owner") or {}
    pid = int(owner.get("pid") or 0)
    if not pid or pid == os.getpid():
        return False
    try:
        import psutil
        return abs(psutil.Process(pid).create_time() - float(owner.get("created") or 0)) < 2.0
    except Exception:
        return False


def wake(entry: dict) -> bool:
    """Put one process back. True when it was still there and is awake now.
    Does not touch the file."""
    try:
        import psutil
        proc = psutil.Process(int(entry["target"]))
        if not same_process(proc, entry["before"]):
            return False
        undo_process(proc, entry["before"])
        return True
    except Exception:
        return False


def _still_there(entry: dict) -> bool:
    try:
        import psutil
        return same_process(psutil.Process(int(entry["target"])), entry["before"])
    except Exception:
        return False


def recover_processes(by: str | None = None) -> int:
    """At start: wake everything a previous run left paused or slowed down.
    When Windows refuses (that run was an administrator, this one is not) the
    entry stays, so the next start as administrator can do it."""
    woken, seen = 0, []
    for e in entries("process", by):
        if owner_alive(e):
            continue
        if wake(e):
            woken += 1
            _story(e["id"], "recovery")
        elif _still_there(e):
            continue
        else:
            _story(e["id"], "gone")
        seen.append(e["id"])
    close(*seen)
    return woken


def _story(entry_id, how: str) -> None:
    """The activity log's episode with this id ends (its id is the entry's)."""
    try:
        from core import activity_log
        activity_log.end(entry_id, how)
    except Exception:
        pass
