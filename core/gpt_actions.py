"""
hck_GPT actions  -  PC Workman
==============================
What hck_GPT may change on this PC, only after the user says yes, always
with a way back (2026-11-22).

    propose(kind, target) -> proposal | None   what would change, why, who made the program
    apply(proposal)       -> record            does it, remembers the state before
    undo(record_id)       -> bool              puts the state before back
    history()             -> [record]          newest first

Kinds:
    startup   one startup entry off the way Task Manager does it (StartupApproved
              flag, scheduled task disabled, Store app off). Undo turns it on.
    service   a Windows service set to Manual and stopped. Undo restores its
              start type and starts it if it was running. Needs administrator.
    power     another Windows power plan made active. Undo makes the previous
              one active again. No administrator needed.

The history (data/cache/gpt_actions.json) keeps every decision, undone or
not, so the user can always see what was changed and when. A receipt is
written like for every other optimisation.

Everything that touches Windows goes through a Backend; tests pass a fake
one and never change the real startup list or services.
"""
from __future__ import annotations

import os
import re
import time
import uuid
from utils.win_tools import win_tool

KINDS = ("startup", "service", "power")
MAX_HISTORY = 500


def _path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "gpt_actions.json")


# ── the parts that touch Windows ──────────────────────────────────────────────
class Backend:
    # startup
    def startup_entries(self) -> list:
        from ui.pages.startup_manager import _read_startup_entries
        return _read_startup_entries()

    def startup_set(self, entry: dict, enable: bool) -> bool:
        from ui.pages import startup_manager as sm
        if entry.get("_task"):
            return sm._set_task_enabled(entry["reg_path"], enable)
        if entry.get("_uwp"):
            return sm._set_uwp_enabled(entry["reg_path"], enable)
        if enable:
            return sm._put_back_approved(entry.get("hive", ""), sm._approved_name(entry), entry.get("_sa_raw"))
        return sm._set_startup_approved(entry.get("hive", ""), sm._approved_name(entry), False)

    def startup_raw(self, entry: dict):
        """The flag Windows keeps for this entry, before we change it."""
        if entry.get("_task") or entry.get("_uwp"):
            return None
        from ui.pages import startup_manager as sm
        return sm._approved_raw(entry.get("hive", ""), sm._approved_name(entry))

    def startup_note(self, entry: dict, disabled: bool) -> None:
        """Keep Startup Manager's own list in step (its Disabled tab)."""
        try:
            from ui.pages import startup_manager as sm
            prefs = sm._load_prefs()
            if disabled:
                prefs.setdefault(entry["id"], {}).update({
                    "status": "disabled", "method": "startupapproved", "name": entry.get("name", ""),
                    "sa_raw": entry.get("_sa_raw"),
                    "value": entry.get("value", ""), "exe": entry.get("exe", ""),
                    "hive": entry.get("hive", "HKCU"), "impact": entry.get("impact", "low"),
                    "desc": entry.get("desc", ""), "disabled_by": "hck_GPT",
                    "disabled_at": time.strftime("%Y-%m-%d %H:%M")})
            else:
                prefs.pop(entry["id"], None)
            sm._save_prefs(prefs)
        except Exception:
            pass

    # services
    def is_admin(self) -> bool:
        try:
            from utils.admin import is_admin
            return bool(is_admin())
        except Exception:
            return False

    def service_state(self, name: str) -> dict:
        """{"start": "auto|demand|disabled|delayed-auto|?", "running": bool, "display": str}"""
        import subprocess
        try:
            from utils.oem import OEM_ENCODING
        except Exception:
            OEM_ENCODING = "cp852"
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        out = {"start": "?", "running": False, "display": name}
        try:
            qc = subprocess.run([win_tool("sc"), "qc", name], capture_output=True, text=True,
                                encoding=OEM_ENCODING, errors="replace",
                                timeout=8, creationflags=flags).stdout
            m = re.search(r"START_TYPE\s*:\s*\d+\s+(\w+)(?:\s+\(DELAYED\))?", qc)
            if m:
                st = m.group(1).lower()
                out["start"] = {"auto_start": "auto", "demand_start": "demand",
                                "disabled": "disabled"}.get(st, st)
                if "(DELAYED)" in qc:
                    out["start"] = "delayed-auto"
            d = re.search(r"DISPLAY_NAME\s*:\s*(.+)", qc)
            if d:
                out["display"] = d.group(1).strip()
            q = subprocess.run([win_tool("sc"), "query", name], capture_output=True, text=True, errors="replace",
                               timeout=8, creationflags=flags).stdout
            out["running"] = "RUNNING" in q
        except Exception:
            pass
        return out

    def service_set(self, name: str, start: str, run: bool | None) -> bool:
        import subprocess
        from core.protected_services import allowed
        if not allowed(["config", name, "start=", start]) or (run is False and not allowed(["stop", name])):
            return False
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            r = subprocess.run([win_tool("sc"), "config", name, "start=", start], capture_output=True, text=True,
                               errors="replace", timeout=10, creationflags=flags)
            if r.returncode != 0:
                return False
            if run is None:
                return True

            def _sc(verb):
                return subprocess.run([win_tool("sc"), verb, name], capture_output=True, text=True,
                                      errors="replace", timeout=20, creationflags=flags).returncode
            if run:
                from core import service_control
                return service_control.start(name, lambda: _sc("start")) in (0, 1056)     # already running
            return _sc("stop") in (0, 1062)                                               # not started
        except Exception:
            return False


    # power plans
    def power_plans(self) -> list:
        """[(guid, name, active)] from powercfg /list."""
        import subprocess
        try:
            from utils.oem import OEM_ENCODING
        except Exception:
            OEM_ENCODING = "cp852"
        try:
            out = subprocess.run([win_tool("powercfg"), "/list"], capture_output=True, text=True, encoding=OEM_ENCODING,
                                 errors="replace", timeout=6,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        except Exception:
            return []
        plans = []
        for m in re.finditer(r"([0-9a-f]{8}-[0-9a-f-]{27})\s+\(([^)]*)\)\s*(\*)?", out, re.I):
            plans.append((m.group(1).lower(), m.group(2).strip(), bool(m.group(3))))
        return plans

    def power_set(self, guid: str) -> bool:
        import subprocess
        try:
            r = subprocess.run([win_tool("powercfg"), "/setactive", guid], capture_output=True, timeout=8,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return r.returncode == 0
        except Exception:
            return False


_backend = Backend()


def set_backend(b) -> None:
    """Tests only."""
    global _backend
    _backend = b


# ── what the card shows about a program ──────────────────────────────────────
def _exe_path(value: str) -> str:
    m = re.match(r'\s*"([^"]+\.exe)"', value or "", re.I) or re.match(r"\s*(\S+\.exe)", value or "", re.I)
    return os.path.expandvars(m.group(1)) if m else ""


def program_info(exe: str, path: str = "", deep: bool = True) -> dict:
    """{"known", "name", "vendor", "description", "verified", "publisher", "signature", "path"}.
    verified = in PC Workman's library or validly signed."""
    info = {"known": False, "name": "", "vendor": "", "description": "", "verified": False,
            "publisher": "", "signature": "", "path": path}
    try:
        from core.process_guard import process_guard as g
        lib = g._known.get((exe or "").lower())
        if lib:
            info.update(known=True, name=lib.get("name", ""), vendor=lib.get("vendor", ""),
                        description=lib.get("description", ""))
        if deep and path and os.path.exists(path):
            status, pub = g.verify_signature(path)
            info["signature"], info["publisher"] = status, pub
        info["verified"] = info["known"] or info["signature"] == "Valid"
    except Exception:
        pass
    if not info["publisher"] and path:
        info["publisher"] = _file_company(path)
    return info


def _file_company(path: str) -> str:
    """CompanyName from the file's version resource (no signature needed)."""
    try:
        import win32api
        lang, cp = win32api.GetFileVersionInfo(path, r"\VarFileInfo\Translation")[0]
        return str(win32api.GetFileVersionInfo(path, rf"\StringFileInfo\{lang:04x}{cp:04x}\CompanyName") or "")
    except Exception:
        return ""


# ── proposals ─────────────────────────────────────────────────────────────────
def find_startup(target: str, entries=None) -> dict | None:
    """By id ("HKCU:opera gx stable") or by a word of the name or exe."""
    entries = entries if entries is not None else _backend.startup_entries()
    t = (target or "").lower().strip()
    for e in entries:
        if e.get("id", "").lower() == t:
            return e
    from core.startup_state import find
    return find(t, entries)


def propose(kind: str, target: str, deep: bool = True) -> dict | None:
    if kind == "startup":
        e = find_startup(target)
        if e is None:
            return None
        path = _exe_path(e.get("value", ""))
        return {"kind": "startup", "target": e["id"], "label": e.get("name", ""), "exe": e.get("exe", ""),
                "impact": e.get("impact", "low"), "rec": e.get("rec", "keep"), "desc": e.get("desc", ""),
                "enabled": e.get("_enabled", True), "source": e.get("hive", ""),
                "info": program_info(e.get("exe", ""), path, deep), "reversible": True,
                "needs_admin": e.get("hive") in ("HKLM", "HKLM32", "STARTUP_SYS"), "entry": _snapshot(e),
                "store_blocked": _store_blocked(e)}
    if kind == "power":
        plans = _backend.power_plans()
        tgt = next((p for p in plans if p[0] == (target or "").lower()), None)
        act = next((p for p in plans if p[2]), None)
        if tgt is None:
            return None
        return {"kind": "power", "target": tgt[0], "label": tgt[1], "reversible": True, "needs_admin": False,
                "enabled": not tgt[2], "from": {"guid": act[0], "name": act[1]} if act else {}}
    if kind == "service":
        from core.protected_services import is_protected_service
        if is_protected_service(target):
            return None                    # never offered, so never asked about
        st = _backend.service_state(target)
        return {"kind": "service", "target": target, "label": st.get("display") or target,
                "state": st, "reversible": True, "needs_admin": True,
                "enabled": st.get("start") not in ("disabled", "demand") or st.get("running")}
    return None


def _store_blocked(e: dict) -> bool:
    """A registry or Store-app startup entry, on a Store install whose registry
    writes are virtualized (a manifest without unvirtualizedResources: every
    Store package since Microsoft declined it, 2026-11-30): the change would
    not reach Windows. Scheduled
    tasks go through the Task Scheduler service and do work."""
    if e.get("_task"):
        return False
    try:
        from utils.install_kind import registry_virtualized
        return bool(registry_virtualized())
    except Exception:
        return False


def _snapshot(e: dict) -> dict:
    return {k: v for k, v in e.items() if k != "hive_const"}


def _rebuild(snap: dict) -> dict:
    e = dict(snap)
    try:
        import winreg
        e["hive_const"] = {"HKCU": winreg.HKEY_CURRENT_USER, "HKLM": winreg.HKEY_LOCAL_MACHINE}.get(
            e.get("hive"), winreg.HKEY_CURRENT_USER)
    except Exception:
        pass
    return e


# ── history ───────────────────────────────────────────────────────────────────
def _load() -> list:
    try:
        from utils.prefs_io import load_json
        d = load_json(_path(), {}) or {}
        acts = d.get("actions", [])
        # a damaged record (a number, a list, an id-less entry) is left out
        # instead of stopping the whole timeline (26.12)
        return [a for a in acts if isinstance(a, dict) and a.get("id")] if isinstance(acts, list) else []
    except Exception:
        return []


def _ts(a) -> float:
    try:
        return float(a.get("ts") or 0)
    except (TypeError, ValueError):
        return 0.0


def _save(actions: list) -> bool:
    try:
        from utils.prefs_io import save_json
        os.makedirs(os.path.dirname(_path()), exist_ok=True)
        return bool(save_json(_path(), {"actions": actions[-MAX_HISTORY:]}))
    except Exception:
        return False


def _put(rec: dict) -> bool:
    """Write one record: new at the end, known in its place."""
    acts = _load()
    for i, a in enumerate(acts):
        if a.get("id") == rec["id"]:
            acts[i] = rec
            return _save(acts)
    return _save(acts + [rec])


def settle_pending() -> int:
    """At start: a change whose result was never written (the program stopped
    in the middle of it). Look at Windows and say what is true: changed, so
    UNDO works, or not changed."""
    n = 0
    for rec in _load():
        if rec.get("status") != "pending":
            continue
        try:
            if rec["kind"] == "startup":
                e = next((x for x in _backend.startup_entries() if x.get("id") == rec["target"]), None)
                changed = e is not None and not e.get("_enabled", True)
            elif rec["kind"] == "service":
                changed = _backend.service_state(rec["target"]).get("start") == "demand"
            else:
                changed = any(p[0] == rec["target"] and p[2] for p in _backend.power_plans())
        except Exception:
            changed = True                 # do not know: keep the way back
        rec["status"] = "applied" if changed else "failed"
        if not changed:
            rec["error"] = "interrupted"
        _put(rec)
        n += 1
    return n


def history() -> list:
    return sorted(_load(), key=_ts, reverse=True)


def _receipt(text: str, detail: str = "") -> None:
    try:
        from core.opt_receipts import record
        record(text[:48], detail=detail[:64] if detail else None)
    except Exception:
        pass


# ── do and undo ───────────────────────────────────────────────────────────────
def apply(p: dict, by: str = "hck_GPT", group: str = "") -> dict:
    """{"id", "ts", "kind", "target", "label", "status": applied|failed, "before", "error"}
    by: who asked (hck_GPT, health, popup). group: one id for every change
    of one confirmation, so the timeline can undo them together (2.1.0)."""
    rec = {"id": uuid.uuid4().hex[:12], "ts": time.time(), "kind": p["kind"], "target": p["target"],
           "label": p.get("label", p["target"]), "status": "pending", "before": {}, "error": "",
           "by": by or "hck_GPT"}
    if group:
        rec["group"] = str(group)[:40]
    do, note = None, None
    from core import safe_mode
    if safe_mode.active:
        rec["error"] = "safe_mode"
    elif p["kind"] == "startup":
        e = _rebuild(p["entry"])
        raw = getattr(_backend, "startup_raw", lambda _e: None)(e)
        e["_sa_raw"] = raw
        rec["before"] = {"enabled": bool(p.get("enabled", True)), "entry": dict(p["entry"], _sa_raw=raw)}
        if p.get("store_blocked") or _store_blocked(e):
            # the write would land in the package's private registry: it would
            # say "done" and Windows would still start the program (2026-11-30)
            rec["error"] = "store"
        else:
            do = lambda: _backend.startup_set(e, False)  # noqa: E731
            note = (f"hck_GPT: startup off: {rec['label']}", "effect after restart")
    elif p["kind"] == "service":
        from core.protected_services import is_protected_service
        if is_protected_service(p["target"]):
            rec["error"] = "protected"
        elif not _backend.is_admin():
            rec["error"] = "admin"
        else:
            st = p.get("state") or _backend.service_state(p["target"])
            rec["before"] = {"start": st.get("start", "auto"), "running": bool(st.get("running"))}
            do = lambda: _backend.service_set(p["target"], "demand", False)  # noqa: E731
            note = (f"hck_GPT: service manual: {rec['label']}", "")
    elif p["kind"] == "power":
        rec["before"] = dict(p.get("from") or {})
        if rec["before"].get("guid"):
            do = lambda: _backend.power_set(p["target"])  # noqa: E731
            note = (f"hck_GPT: power plan: {rec['label']}", f"from {rec['before'].get('name', '')}")
        else:
            rec["error"] = "write"
    if do is None:
        rec["status"] = "failed"
        _put(rec)
        return rec
    # Written down first (2026-12-12): if the program stops in the middle, the
    # next start finds this record. No record, no change.
    if not _put(rec):
        rec["status"], rec["error"] = "failed", "disk"
        return rec
    if do():
        rec["status"] = "applied"
        if p["kind"] == "startup":
            _backend.startup_note(e, True)
        _receipt(*note)
    else:
        rec["status"] = "failed"
        rec["error"] = "admin" if p["kind"] == "startup" and p.get("needs_admin") else "write"
        if p["kind"] == "service" and not _put_service_back(rec):
            rec["status"], rec["error"] = "applied", ""      # half done: UNDO has to stay
    _put(rec)
    _story_apply(rec)
    return rec


_STORY_ACTION = {"startup": "startup_off", "service": "service_manual", "power": "power_plan"}


def _story_apply(rec: dict) -> None:
    """The activity log: an applied change is an episode until its UNDO."""
    try:
        from core import activity_log
        action = _STORY_ACTION.get(rec["kind"], rec["kind"])
        if rec["status"] == "applied":
            activity_log.start("gpt_actions", rec.get("label") or rec["target"], action, why="agreed",
                               eid=rec["id"])
        else:
            activity_log.event("gpt_actions", rec.get("label") or rec["target"], action + "_failed",
                               why="agreed", error=rec.get("error", ""))
    except Exception:
        pass


def _story_undo(record_id: str) -> None:
    try:
        from core import activity_log
        activity_log.end(record_id, "user")
    except Exception:
        pass


def _put_service_back(rec: dict) -> bool:
    """The start type went to manual, then Windows refused to stop the
    service. "It did not work" may only be said when nothing is changed."""
    b = rec["before"]
    if b.get("start") in (None, "?") or _backend.service_state(rec["target"]).get("start") == b["start"]:
        return True
    _backend.service_set(rec["target"], b["start"], True if b.get("running") else None)
    return _backend.service_state(rec["target"]).get("start") == b["start"]


def _is_back(rec: dict) -> bool:
    """Look at Windows after an UNDO instead of believing the answer."""
    b = rec.get("before") or {}
    try:
        if rec["kind"] == "power":
            plans = _backend.power_plans()
            return not plans or any(g.lower() == b["guid"].lower() and on for g, _n, on in plans)
        if rec["kind"] == "service":
            now = _backend.service_state(rec["target"]).get("start")
            return now == "?" or b.get("start") in (None, "?") or now == b["start"]
    except Exception:
        pass
    return True


def undo(record_id: str) -> bool:
    acts = _load()
    rec = next((a for a in acts if a.get("id") == record_id), None)
    if rec is None or rec.get("status") != "applied":
        return False
    if not isinstance(rec.get("before"), dict) or rec.get("kind") not in ("startup", "service", "power"):
        return False                       # damaged record: nothing known to put back (26.12)
    ok = False
    if rec["kind"] == "startup":
        e = _rebuild(rec["before"].get("entry") or {})
        if rec["before"].get("enabled", True):
            ok = _backend.startup_set(e, True)
            if ok:
                _backend.startup_note(e, False)
        else:
            ok = True                      # it was off already: nothing to put back
    elif rec["kind"] == "service":
        b = rec.get("before") or {}
        start = {"delayed-auto": "delayed-auto"}.get(b.get("start"), b.get("start") or "auto")
        ok = _backend.is_admin() and _backend.service_set(rec["target"], start,
                                                           True if b.get("running") else None)
    if rec["kind"] == "power":
        ok = bool(rec.get("before", {}).get("guid")) and _backend.power_set(rec["before"]["guid"])
    if ok and not _is_back(rec):
        ok = False                         # Windows said yes and did something else
    if ok:
        rec["status"] = "undone"
        rec["undone_ts"] = time.time()
        _save(acts)
        _story_undo(record_id)
        _receipt(f"hck_GPT: undo: {rec.get('label', '')}")
    return ok


def last_applied() -> dict | None:
    return next((a for a in history() if a.get("status") == "applied"), None)


# ── every startup entry that is off, however it was switched off ─────────────
def disabled_startup() -> list:
    """[{"id", "name", "exe", "source": hck_GPT|PC Workman|Windows, "when", "impact"}]
    StartupApproved says off (Task Manager, Settings, PC Workman, hck_GPT);
    Startup Manager's notes and this history say who and when."""
    try:
        entries = _backend.startup_entries()
    except Exception:
        entries = []
    try:
        from ui.pages import startup_manager as sm
        prefs = sm._load_prefs()
    except Exception:
        prefs = {}
    gpt = {a["target"]: a for a in history() if a.get("kind") == "startup" and a.get("status") == "applied"}
    out = []
    for e in entries:
        if e.get("_enabled", True):
            continue
        pr = prefs.get(e.get("id"), {})
        if e.get("id") in gpt:
            src, when = "hck_GPT", time.strftime("%Y-%m-%d %H:%M", time.localtime(gpt[e["id"]]["ts"]))
        elif pr.get("disabled_by"):
            src = "hck_GPT" if pr["disabled_by"] == "hck_GPT" else "PC Workman"
            when = pr.get("disabled_at", "")
        else:
            src, when = "Windows", ""
        out.append({"id": e.get("id"), "name": e.get("name", ""), "exe": e.get("exe", ""),
                    "source": src, "when": when, "impact": e.get("impact", "low"), "entry": _snapshot(e)})
    out.sort(key=lambda x: x["when"] or "", reverse=True)   # newest first, unknown dates last
    return out


def enable_startup(entry_snap: dict) -> bool:
    """Turn one entry back on (from the list of disabled ones)."""
    e = _rebuild(entry_snap)
    if "_sa_raw" not in e:                 # the flag as it was before we switched it off
        try:
            from ui.pages import startup_manager as sm
            e["_sa_raw"] = (sm._load_prefs().get(e.get("id")) or {}).get("sa_raw")
        except Exception:
            pass
    ok = _backend.startup_set(e, True)
    if ok:
        _backend.startup_note(e, False)
        acts = _load()
        changed = False
        for a in acts:
            if a.get("kind") == "startup" and a.get("target") == e.get("id") and a.get("status") == "applied":
                a["status"], a["undone_ts"] = "undone", time.time()
                changed = True
                _story_undo(a.get("id"))
        if changed:
            _save(acts)
    return ok
