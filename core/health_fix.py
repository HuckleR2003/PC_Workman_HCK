"""
core/health_fix.py - what to do after a full scan, and doing only that (2.1.0, 2026-12-23)
=========================================================================================
The scan (core/health_scan.py) only reads. This module turns its result into
steps, and does the ticked ones after ONE confirmation:

    plan(result)                      -> {"token", "ts", "steps": [...], "keep_dumps"}
    default_ticked(plan)              -> {step ids ticked for the user}
    execute(plan, ticked, token, ops) -> {"freed", "files", "changes", "done", "errors"}

The rules (each one has a test in tests/test_health_fix.py):
  * nothing happens without the plan's own token: the page gets it only from
    the confirmation sheet's "Do these N things";
  * a plan older than core.cleanup.SCAN_MAX_AGE_S is refused ("stale"), the
    files may have changed: scan again;
  * only CLEAN steps that rebuild themselves are ticked for the user. System
    changes (startup programs, Windows' update cleanup) are never ticked for
    the user, nor are shader caches (games stutter once) or the Recycle Bin
    (gone for good);
  * every step says what it promises: "rebuilds" (Windows or the app makes it
    again, cannot be undone and holds nothing of yours), "undo" (written down
    first, one click to put back: core/gpt_actions history), "permanent",
    "windows" (Windows' own tool), "info" (only a look, nothing changes);
  * a blue screen in the last 30 days keeps the newest memory dumps: they are
    what explains it (Minidump is never cleaned then);
  * big files in Downloads are never deleted from here: only shown, with a link
    to Cleanup where the user picks them one by one.
"""
from __future__ import annotations

import os
import time
import uuid

from core import health_scan as hs

# what each step promises (the label on the page)
EFFECTS = ("rebuilds", "undo", "permanent", "recycle", "windows", "info")

# page or Health Center view a "look" step opens
LOOK_VIEW = {"stability": "stability", "drives": "drives", "temps": "health", "memory": "health",
             "security": "security", "drivers": "drivers", "startup": "programs", "programs": "programs"}


def _cats_by_key(result) -> dict:
    return {c.key: c for c in result.get("cleanup") or []}


def plan(result: dict, now: float | None = None) -> dict:
    now = time.time() if now is None else now
    st = result.get("stages") or {}
    cats = _cats_by_key(result)
    steps = []

    def size(keys, only_selected=False):
        return sum(c.size for k, c in cats.items() if k in keys and not c.blocked and c.size
                   and (c.selected or not only_selected))

    safe_keys = [k for sid in ("temp_files", "browser_cache", "app_cache") if sid in st
                 for k in hs.CLEAN_KEYS[sid] if k not in hs.SHADER_KEYS]
    safe_keys = [k for k in safe_keys if k in cats and cats[k].selected and not cats[k].blocked and cats[k].size]
    if safe_keys:
        steps.append({"id": "clean_safe", "kind": "clean", "effect": "rebuilds", "default": True,
                      "bytes": size(safe_keys), "keys": safe_keys})
    shader_keys = [k for k in hs.SHADER_KEYS if "app_cache" in st and k in cats
                   and not cats[k].blocked and cats[k].size]
    if shader_keys:
        steps.append({"id": "shaders", "kind": "clean", "effect": "rebuilds", "default": False,
                      "bytes": size(shader_keys), "keys": shader_keys})
    if "bin_downloads" in st:
        rb = cats.get("recycle_bin")
        if rb is not None and rb.size and not rb.blocked:
            steps.append({"id": "recycle_bin", "kind": "clean", "effect": "permanent", "default": False,
                          "bytes": rb.size, "keys": ["recycle_bin"]})
        bd = cats.get("big_downloads")
        if bd is not None and bd.size:
            steps.append({"id": "big_downloads", "kind": "look", "effect": "info", "default": False,
                          "bytes": bd.size, "page": "cleanup"})
    su = ((st.get("startup") or {}).get("data") or {}).get("startup") or {}
    if su.get("worth_off"):
        steps.append({"id": "startup_off", "kind": "change", "effect": "undo", "default": False,
                      "items": [e["raw"] or e["name"] for e in su["worth_off"]][:6],
                      "names": [e["name"] for e in su["worth_off"]][:6]})
    if (st.get("wu_leftovers") or {}).get("state") == "info":
        steps.append({"id": "wu_leftovers", "kind": "change", "effect": "windows", "default": False})
    # only a look: what the checks found
    for sid in ("stability", "drives", "temps", "memory", "security", "drivers", "startup", "programs"):
        r = st.get(sid)
        if r and r["state"] in ("warn", "bad") and not (sid == "startup" and su.get("worth_off")):
            steps.append({"id": "look_" + sid, "kind": "look", "effect": "info", "default": False,
                          "stage": sid, "state": r["state"], "data": r.get("data") or {},
                          "view": LOOK_VIEW.get(sid)})
    d = (st.get("duplicates") or {}).get("data") or {}
    if d.get("groups"):
        steps.append({"id": "duplicates", "kind": "look", "effect": "info", "default": False,
                      "bytes": d.get("bytes", 0), "page": "duplicates"})
    w = (st.get("winget") or {}).get("data") or {}
    if w.get("names"):
        steps.append({"id": "winget", "kind": "look", "effect": "info", "default": False,
                      "names": w["names"][:20]})
    g = (st.get("gpu_online") or {}).get("data") or {}
    if g.get("newer"):
        steps.append({"id": "gpu_newer", "kind": "look", "effect": "info", "default": False,
                      "version": g.get("version"), "installed": g.get("installed"), "page": "driver_center"})
    bsod = int(((st.get("stability") or {}).get("data") or {}).get("bsod", 0) or 0)
    return {"token": uuid.uuid4().hex, "ts": result.get("ts", now), "steps": steps,
            "keep_dumps": bsod > 0, "scan_ts": result.get("ts")}


def default_ticked(p: dict) -> set:
    return {s["id"] for s in p["steps"] if s["default"] and s["kind"] == "clean" and s["effect"] == "rebuilds"}


def actionable(p: dict, ticked) -> list:
    """The ticked steps that change something (looks never do)."""
    return [s for s in p["steps"] if s["id"] in set(ticked) and s["kind"] in ("clean", "change")]


def freed_estimate(p: dict, ticked) -> int:
    return sum(s.get("bytes", 0) or 0 for s in actionable(p, ticked) if s["kind"] == "clean")


# ── doing it ─────────────────────────────────────────────────────────────────
class Ops:
    """Everything that touches the PC. Tests pass a fake one."""

    def clean(self, cats) -> dict:
        from core import cleanup
        return cleanup.clean(cats)

    def startup_off(self, name: str, group: str = "") -> bool:
        from core import gpt_actions
        p = gpt_actions.propose("startup", name, deep=False)
        if not p:
            return False
        rec = gpt_actions.apply(p, by="health", group=group)
        return bool(rec) and rec.get("status") == "applied"

    def wu_leftovers(self) -> dict:
        from core import cleanup
        return cleanup.clean_components()

    def max_age(self) -> float:
        from core import cleanup
        return float(cleanup.SCAN_MAX_AGE_S)


def _keep_minidumps(cat) -> None:
    """Drop Windows\\Minidump files from a category (a recent blue screen)."""
    keep = [(p, s) for p, s in cat.files if "\\minidump\\" not in p.lower().replace("/", "\\")]
    cat.files = keep
    cat.size = sum(s for _p, s in keep)


def _story(target, action, **data) -> None:
    """The activity log (2.1.0): what the Health Center did, after the yes."""
    try:
        from core import activity_log
        activity_log.event("health_center", target, action, why="confirmed", **data)
    except Exception:
        pass


def execute(p: dict, ticked, token: str, result: dict, ops: Ops | None = None,
            now: float | None = None) -> dict:
    ops = ops or Ops()
    now = time.time() if now is None else now
    out = {"freed": 0, "files": 0, "changes": 0, "done": [], "errors": []}
    if not token or token != p.get("token"):
        out["refused"] = "token"
        return out
    if now - float(p.get("ts") or 0) > ops.max_age():
        out["stale"] = True
        return out
    todo = actionable(p, ticked)
    cats = _cats_by_key(result)
    clean_keys = [k for s in todo if s["kind"] == "clean" for k in s.get("keys", [])]
    if clean_keys:
        chosen = []
        for k, c in cats.items():
            c.selected = k in clean_keys and not c.blocked
            if c.selected:
                if p.get("keep_dumps") and k == "system_reports":
                    _keep_minidumps(c)
                chosen.append(c)
        try:
            r = ops.clean(chosen)
            if r.get("stale"):
                out["stale"] = True
                return out
            out["freed"] += int(r.get("freed", 0) or 0)
            out["files"] += int(r.get("files", 0) or 0)
            out["done"] += [s["id"] for s in todo if s["kind"] == "clean"]
            out["drives"] = r.get("drives", {})
            _story("Cleanup", "cleaned", freed=out["freed"], files=out["files"],
                   what=",".join(c.key for c in chosen))
        except Exception as e:
            out["errors"].append(("clean", str(e)[:200]))
    for s in todo:
        if s["id"] == "startup_off":
            n = 0
            import inspect
            try:
                grouped = "group" in inspect.signature(ops.startup_off).parameters
            except (TypeError, ValueError):
                grouped = False
            for name in s.get("items", []):
                try:
                    if grouped:                   # one confirmation = one group (B21)
                        ok = bool(ops.startup_off(name, group="hc-" + str(token)[:12]))
                    else:                             # a test's fake Ops without groups
                        ok = bool(ops.startup_off(name))
                    n += 1 if ok else 0
                    _story(name, "startup_off" if ok else "startup_off_failed")
                except Exception as e:
                    out["errors"].append(("startup_off", str(e)[:200]))
            out["changes"] += n
            if n:
                out["done"].append("startup_off")
        elif s["id"] == "wu_leftovers":
            try:
                r = ops.wu_leftovers() or {}
                out["done"].append("wu_leftovers")
                _story("Windows Update leftovers", "cleaned",
                       freed=int((r.get("freed", 0) if isinstance(r, dict) else 0) or 0))
                out["wu"] = r
            except Exception as e:
                out["errors"].append(("wu_leftovers", str(e)[:200]))
    try:
        from core import scan_history
        if p.get("scan_ts"):
            scan_history.mark_fixed(p["scan_ts"], out["freed"], out["changes"])
    except Exception:
        pass
    return out
