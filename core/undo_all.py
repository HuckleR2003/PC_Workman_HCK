"""
core/undo_all.py - everything changed for a while, and one way back (2026-12-12)

    open_changes()  what is changed right now, processes of one app together
    run()           put all of it back; returns how many entries are left

Reads core/change_journal.py; the parts that made the changes undo them, so
their own lists stay true. Changes hck_GPT made for good are not here, they
have UNDO of their own (core/gpt_actions.py).
"""
from __future__ import annotations

from core import change_journal as journal


def _is_admin() -> bool:
    try:
        from utils.admin import is_admin
        return bool(is_admin())
    except Exception:
        return False


def open_changes() -> list:
    """[{"what": paused|slowed|service|power, "label", "ts", "count", "needs_admin"}], newest first."""
    admin, out, apps = _is_admin(), [], {}
    for e in journal.entries():
        if e["kind"] == "process":
            what = "paused" if e["before"].get("behavior") == "freeze" else "slowed"
            known = apps.get((what, e["label"].lower()))
            if known:
                known["count"] += 1
                continue
        else:
            what = e["kind"]
        item = {"what": what, "label": e["label"], "ts": e.get("ts", 0), "count": 1,
                "needs_admin": e["kind"] == "service" and not admin}
        if e["kind"] == "process":
            apps[(what, e["label"].lower())] = item
        out.append(item)
    return out


def run() -> int:
    steps = []
    # TURBO off first, or its daemon would switch the plan again in 10 s
    try:
        from core.auto_optimizer import auto_optimizer, _PREFS_PATH
        from utils.prefs_io import load_json, update_json
        if load_json(_PREFS_PATH, {}).get("turbo_active"):
            update_json(_PREFS_PATH, turbo_active=False)
        auto_optimizer.set_turbo(False)
    except Exception:
        pass
    try:
        from core.hibernation_manager import hibernation_manager
        steps.append(hibernation_manager.wake_all)
    except Exception:
        pass
    try:
        from core.turbo_manager import turbo_processes, turbo_services
        steps += [turbo_processes.resume_all, turbo_services.restore_all]
    except Exception:
        pass
    if journal.entries("power"):
        try:
            from core.auto_optimizer import auto_optimizer
            steps.append(auto_optimizer.tpp_restore)
        except Exception:
            pass
    for step in steps:
        try:
            step()
        except Exception:
            continue
    # whatever no part claims any more (an entry from a run before this one)
    journal.recover_processes()
    return len(journal.entries())
