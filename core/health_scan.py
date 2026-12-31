"""
core/health_scan.py - the Health Center's full scan (2.1.0, 2026-12-23)
=======================================================================
One button checks the whole PC. The rules live here, not only on the page:

  * the scan ONLY READS. No stage deletes, switches off or changes anything;
    changes come later, from core/health_fix.py, after the user ticked them
    and confirmed one summary;
  * three groups: CHECK (reads Windows and what PC Workman learned), CLEAN
    (finds files that can go: it measures, it does not delete), EXTRA (off by
    default: needs administrator rights or the network);
  * a stage that needs the network never runs while core.network says no
    (Settings -> Network Access) - it reports "needs_network" instead;
  * cache and temporary files never lower the health score: CLEAN stages
    report gigabytes, not problems;
  * some things are never touched, not even with the user's yes (NEVER).

    STAGES                    the registry: what each stage checks, from where,
                              ticked by default or not, its risk and its undo
    preset(name) -> [ids]     "recommended", "check_only", "everything_safe"
    run(ids, progress, stop, src) -> result   (slow: a worker thread)

A result:
    {"ts", "ids", "took", "score": {...health_score...}, "stages": {id: {
        "state": ok | warn | bad | info | skipped | off | needs_network | admin,
        "line": short English line (the page translates its parts),
        "data": {...}}}, "cleanup": [Category] (not saved), "freeable": bytes}

`src` is a Sources object; tests pass a fake one and never touch the PC.
"""
from __future__ import annotations

import threading
import time

# ── the registry ──────────────────────────────────────────────────────────────
# risk: 0 only reads, 1 deletes files that rebuild themselves, 2 deletes for
#       good or changes the system (only ever as a fix, never in the scan)
# undo: what the FIX of this stage can promise
#       "n/a" nothing to undo (a check), "rebuilds" Windows or the app makes
#       it again, "recycle" the user's files go to the Recycle Bin,
#       "journal" written to Changes first and undone in one click,
#       "permanent" gone for good (said so before), "windows" Windows' own tool
CHECK, CLEAN, EXTRA = "check", "clean", "extra"
GROUPS = (CHECK, CLEAN, EXTRA)

STAGES = [
    # id, group, default, risk, undo, admin, network, slow, est_s, source, part, test
    {"id": "stability", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 6,
     "source": "core.pc_insight (Windows event log, 30 days)", "part": "stability",
     "test": "test_health_scan"},
    {"id": "drives", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 3,
     "source": "core.pc_insight.disks, core.disk_health", "part": "drives", "test": "test_disk_health"},
    {"id": "temps", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 1,
     "source": "core.pc_insight.gaming_profile (recorded games)", "part": "temps", "test": "test_health_scan"},
    {"id": "memory", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 1,
     "source": "hck_stats_engine history (7 days), core.pc_insight", "part": "memory",
     "test": "test_health_scan"},
    {"id": "security", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 4,
     "source": "core.windows_state, core.windows_care (offline), Secure Boot", "part": None,
     "test": "test_health_scan"},
    {"id": "drivers", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 1,
     "source": "core.pc_insight (graphics driver age; nothing downloaded)", "part": "drivers",
     "test": "test_driver_layers"},
    {"id": "startup", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 2,
     "source": "core.startup_state", "part": "startup", "test": "test_startup_state"},
    {"id": "programs", "group": CHECK, "default": True, "risk": 0, "undo": "n/a", "est_s": 4,
     "source": "core.system_footprint, core.unused_programs", "part": "software",
     "test": "test_unused_programs"},
    {"id": "temp_files", "group": CLEAN, "default": True, "risk": 1, "undo": "rebuilds", "est_s": 8,
     "source": "core.cleanup (Windows group)", "test": "test_cleanup_v2"},
    {"id": "browser_cache", "group": CLEAN, "default": True, "risk": 1, "undo": "rebuilds", "est_s": 4,
     "source": "core.cleanup (browsers: page cache only)", "test": "test_cleanup_v2"},
    {"id": "app_cache", "group": CLEAN, "default": True, "risk": 1, "undo": "rebuilds", "est_s": 4,
     "source": "core.cleanup (games and apps)", "test": "test_cleanup_v2"},
    {"id": "bin_downloads", "group": CLEAN, "default": True, "risk": 0, "undo": "n/a", "est_s": 2,
     "source": "core.cleanup (Recycle Bin, big old downloads): shown only", "show_only": True,
     "test": "test_phase6_cleanup"},
    {"id": "duplicates", "group": CLEAN, "default": False, "risk": 1, "undo": "recycle", "est_s": 60,
     "slow": True, "source": "core.duplicates (your folders)", "test": "test_duplicates"},
    {"id": "wu_leftovers", "group": EXTRA, "default": False, "risk": 2, "undo": "windows", "est_s": 1,
     "admin": True, "source": "core.cleanup.clean_components (DISM, never /ResetBase)",
     "test": "test_cleanup_v2"},
    {"id": "disk_map", "group": EXTRA, "default": False, "risk": 0, "undo": "n/a", "est_s": 60,
     "admin": True, "slow": True, "source": "core.disk_center.scan_all_quick (reads about 1 MB from 1,200 places "
     "of each drive, never writes)", "test": "test_disk_center"},
    {"id": "winget", "group": EXTRA, "default": False, "risk": 0, "undo": "n/a", "est_s": 20,
     "network": True, "source": "winget upgrade (asks winget's sources)", "test": "test_health_scan"},
    {"id": "gpu_online", "group": EXTRA, "default": False, "risk": 0, "undo": "n/a", "est_s": 5,
     "network": True, "source": "core.driver_updates.nvidia_latest (with your online consent)",
     "test": "test_driver_center"},
]
BY_ID = {s["id"]: s for s in STAGES}
for _s in STAGES:
    for _k in ("admin", "network", "slow", "show_only"):
        _s.setdefault(_k, False)

# where each Cleanup category belongs (core.cleanup keys)
CLEAN_KEYS = {
    "temp_files": ("user_temp", "windows_temp", "thumb_cache", "error_reports", "system_reports",
                   "update_cache", "delivery_opt", "driver_installers"),
    "browser_cache": ("br_chrome", "br_edge", "br_brave", "br_opera", "br_operagx", "br_firefox",
                      "br_vivaldi"),
    "app_cache": ("game_epic", "game_battlenet", "app_discord", "app_steam", "app_spotify",
                  "shader_cache", "steam_shaders"),
    "bin_downloads": ("recycle_bin", "big_downloads"),
}
# shader caches are found with the app caches but are a fix of their own, never
# ticked for you: every game builds them again and stutters once (Marcin, 23.12)
SHADER_KEYS = ("shader_cache", "steam_shaders")

# never touched, not even with the user's yes (the "Why" behind the page's line)
NEVER = ("registry", "cookies", "passwords", "browser_history", "shortcuts", "restore_points",
         "driver_store", "winsxs_resetbase", "prefetch", "system_slimming", "tcp_tweaks", "services_auto")

PRESETS = {
    "recommended": [s["id"] for s in STAGES if s["default"]],
    "check_only": [s["id"] for s in STAGES if s["group"] == CHECK],
}


def preset(name: str) -> list:
    return list(PRESETS.get(name) or PRESETS["recommended"])


def estimate_s(ids) -> int:
    return int(sum(BY_ID[i]["est_s"] for i in ids if i in BY_ID))


def validate() -> list:
    """Problems in the registry (the test asserts there are none)."""
    bad = []
    for s in STAGES:
        for k in ("id", "group", "default", "risk", "undo", "source", "test", "est_s"):
            if k not in s:
                bad.append(f"{s.get('id')}: no {k}")
        if s["group"] not in GROUPS:
            bad.append(f"{s['id']}: group {s['group']}")
        if s["default"] and (s["risk"] >= 2 or s["network"] or s["admin"]):
            bad.append(f"{s['id']}: risky, online or admin, yet ticked by default")
        if s["group"] == CHECK and s["risk"] != 0:
            bad.append(f"{s['id']}: a check must only read")
        if s["undo"] not in ("n/a", "rebuilds", "recycle", "journal", "permanent", "windows"):
            bad.append(f"{s['id']}: undo {s['undo']}")
    ids = [s["id"] for s in STAGES]
    if len(ids) != len(set(ids)):
        bad.append("duplicate ids")
    return bad


# ── where the data comes from (tests pass a fake) ─────────────────────────────
class Sources:
    def health(self) -> dict:
        from core.health_score import collect
        return collect()

    def score(self, data: dict) -> dict:
        from core.health_score import score
        return score(data)

    def security(self) -> dict:
        out = {}
        try:
            from core.windows_state import security
            out.update(security())
        except Exception:
            pass
        try:
            from core.windows_care import updates
            out["updates"] = updates()
        except Exception:
            out["updates"] = {"state": "unknown", "waiting": []}
        try:
            from core.system_footprint import secure_boot
            out["secure_boot"] = secure_boot()
        except Exception:
            out["secure_boot"] = None
        out["uac"] = uac_on()
        return out

    def startup(self):
        from core import startup_state
        ents = startup_state.read()
        if ents is None:
            return None
        return {"on": len(startup_state.on(ents)),
                "worth_off": [{"name": startup_state.clean(e.get("name", "")), "raw": e.get("name", ""),
                               "impact": e.get("impact")} for e in startup_state.worth_off(ents)]}

    def unused(self) -> dict:
        from core import unused_programs
        s = unused_programs.summary(unused_programs.quick())
        return {"count": len(s["stale"]), "bytes": s["bytes"], "names": [r["name"] for r in s["stale"][:5]]}

    def cleanup(self, progress=None) -> list:
        from core import cleanup
        return cleanup.scan(progress=progress)

    def duplicates(self, stop=None) -> dict:
        from core import duplicates

        class _Pr(duplicates.Progress):          # the scan reads .stop; ours follows the Stop button
            @property
            def stop(self):
                return bool(stop is not None and stop.is_set())

            @stop.setter
            def stop(self, v):
                pass

        res = duplicates.scan(pr=_Pr())
        groups = res.get("groups") or []
        return {"groups": len(groups), "bytes": sum(g.get("waste", 0) or 0 for g in groups)}

    def is_admin(self) -> bool:
        from core import cleanup
        return cleanup.is_admin()

    def disk_map(self, stop=None) -> dict:
        from core import disk_center
        return disk_center.scan_all_quick(stop)

    def network_allowed(self) -> bool:
        from core.network import network_allowed
        return network_allowed()

    def winget(self) -> dict:
        return winget_upgrades()

    def gpu_online(self) -> dict:
        from core import driver_updates
        if not driver_updates.online_allowed():
            return {"state": "consent"}
        from ui.pages.driver_center import _first_driver, _GPU_GUID
        gpu = _first_driver(_GPU_GUID)
        if not gpu or driver_updates.gpu_vendor(gpu["name"], gpu.get("provider", "")) != "nvidia":
            return {"state": "not_nvidia"}
        return driver_updates.nvidia_latest(gpu["name"], gpu.get("version", ""))


# ── winget: what is newer (network; only through the gate) ────────────────────
def parse_winget_table(text: str) -> list:
    """Names from `winget upgrade` output: the rows under the ---- line, until
    the summary line ("3 upgrades available")."""
    rows, under = [], False
    for ln in (text or "").splitlines():
        s = ln.strip()
        if not s:
            continue
        if set(s) <= {"-", " "} and len(s) > 10:
            under = True
            continue
        if not under:
            continue
        if s[0].isdigit() and ("upgrade" in s.lower() or "aktualiz" in s.lower()):
            break
        parts = s.split()
        if len(parts) >= 4:
            rows.append(" ".join(parts[:-4]) if len(parts) > 4 else parts[0])
    return rows


def winget_upgrades(run=None, allowed=None, timeout: int = 60) -> dict:
    """{"state": "ok"|"needs_network"|"missing"|"error", "names": [...]}.
    Never accepts any agreement on the user's behalf."""
    if allowed is None:
        from core.network import network_allowed as allowed
    if not allowed():
        return {"state": "needs_network", "names": []}
    if run is None:
        import subprocess

        def run(cmd):
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            return p.returncode, p.stdout
    try:
        from utils.win_tools import win_tool
        code, out = run([win_tool("winget"), "upgrade", "--disable-interactivity"])
    except FileNotFoundError:
        return {"state": "missing", "names": []}
    except Exception as e:
        return {"state": "error", "names": [], "error": str(e)}
    return {"state": "ok", "names": parse_winget_table(out)}


# ── the stages ────────────────────────────────────────────────────────────────
def _part(scored: dict, key: str):
    return next((p for p in scored.get("parts") or [] if p["key"] == key), None)


def _from_part(scored, key, data_extra=None) -> dict:
    p = _part(scored, key)
    if p is None:
        return {"state": "info", "line": "no data yet", "data": {"part": key, **(data_extra or {})}}
    s = p["score"]
    state = "ok" if s >= 85 else "warn" if s >= 55 else "bad"
    return {"state": state, "line": p.get("why", ""), "data": {"part": key, "score": s, "why": p.get("why"),
                                                             "value": p.get("value"), **(data_extra or {})}}


def _finding(data: dict, code: str):
    return next((f.get("data") or {} for f in data.get("findings") or []
                 if f.get("code") == code and not f.get("ignored")), None)


def uac_on():
    """User Account Control from the registry (one read, 24.12): True, False,
    or None when it cannot be read. Only read; never changed."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System") as k:
            return bool(int(winreg.QueryValueEx(k, "EnableLUA")[0]))
    except Exception:
        return None


def _stage_security(sec: dict) -> dict:
    av, fw = sec.get("antivirus", "unknown"), sec.get("firewall", "unknown")
    up = (sec.get("updates") or {}).get("state", "unknown")
    sb = sec.get("secure_boot")
    uac = sec.get("uac")
    bad = av in ("off",) or fw in ("off",)
    warn = av in ("snoozed",) or up in ("restart", "waiting", "old") or sb is False or uac is False
    state = "bad" if bad else "warn" if warn else "ok"
    return {"state": state, "line": f"antivirus {av} · firewall {fw} · updates {up}",
            "data": {"antivirus": av, "firewall": fw, "updates": up, "secure_boot": sb, "uac": uac,
                     "waiting": len((sec.get("updates") or {}).get("waiting") or [])}}


def _cats_size(cats, keys, skip_blocked=True) -> tuple:
    chosen = [c for c in cats if c.key in keys]
    size = sum(c.size for c in chosen if not (skip_blocked and c.blocked))
    blocked = [c.key for c in chosen if c.blocked]
    return size, blocked, chosen


def run(ids, progress=None, stop: threading.Event | None = None, src: Sources | None = None) -> dict:
    """Run the chosen stages in registry order. progress(done, total, stage_id).
    Only reads. Stopping keeps what is done; the rest is "skipped"."""
    src = src or Sources()
    ids = [s["id"] for s in STAGES if s["id"] in set(ids)]
    t0 = time.time()
    out = {"ts": t0, "ids": ids, "stages": {}, "score": None, "freeable": 0, "cleanup": [], "findings": []}
    total = len(ids)

    def say(done, sid):
        if progress:
            try:
                progress(done, total, sid)
            except Exception:
                pass

    need_health = any(BY_ID[i]["group"] == CHECK and BY_ID[i].get("part") for i in ids)
    data, scored = {}, {"total": None, "parts": []}
    cats = None
    admin = None
    for n, sid in enumerate(ids):
        if stop is not None and stop.is_set():
            out["stages"][sid] = {"state": "skipped", "line": "stopped", "data": {}}
            continue
        say(n, sid)
        st = BY_ID[sid]
        try:
            if st["network"] and not src.network_allowed():
                res = {"state": "needs_network", "line": "Network Access is off", "data": {}}
            elif st["group"] == CHECK and st.get("part"):
                if not data and need_health:
                    data = src.health() or {}
                    scored = src.score(data)
                    out["score"] = scored
                    out["findings"] = list(data.get("findings") or [])   # the area views explain them
                extra = {}
                if sid == "stability":
                    hw = _finding(data, "hw_errors") or {}
                    extra = {"whea": int(hw.get("whea", 0) or 0), "bsod": int(hw.get("bsod", 0) or 0)}
                if sid == "startup":
                    try:
                        extra = {"startup": src.startup()}
                    except Exception:
                        extra = {"startup": None}
                if sid == "programs":
                    try:
                        extra = {"unused": src.unused()}
                    except Exception:
                        extra = {"unused": None}
                res = _from_part(scored, st["part"], extra)
            elif sid == "security":
                res = _stage_security(src.security())
            elif sid in CLEAN_KEYS:
                if cats is None:
                    cats = src.cleanup() or []
                    out["cleanup"] = cats
                size, blocked, chosen = _cats_size(cats, CLEAN_KEYS[sid])
                shaders = sum(c.size for c in chosen if c.key in SHADER_KEYS and not c.blocked)
                per = {c.key: c.size for c in chosen if not c.blocked and c.size}
                res = {"state": "info" if size else "ok", "line": "", "data": {
                    "bytes": size, "blocked": blocked, "shaders": shaders, "per": per,
                    "notes": {c.key: c.note for c in chosen if c.blocked}}}
                if sid != "bin_downloads":
                    out["freeable"] += size
            elif sid == "duplicates":
                d = src.duplicates(stop)
                res = {"state": "info" if d.get("groups") else "ok", "line": "", "data": d}
            elif sid == "wu_leftovers":
                if admin is None:
                    admin = src.is_admin()
                res = ({"state": "info", "line": "Windows can clean its update leftovers", "data": {}}
                       if admin else {"state": "admin", "line": "needs administrator", "data": {}})
            elif sid == "disk_map":
                m = src.disk_map(stop) or {}
                res = {"state": m.get("state", "skipped"), "line": "", "data": {"drives": m.get("drives", [])}}
            elif sid == "winget":
                w = src.winget()
                res = {"state": "needs_network" if w.get("state") == "needs_network" else
                       ("info" if w.get("names") else "ok"), "line": "", "data": w}
            elif sid == "gpu_online":
                g = src.gpu_online() or {}
                res = {"state": "info" if g.get("newer") else "ok" if g.get("ok") else "off",
                       "line": "", "data": g}
            else:
                res = {"state": "off", "line": "", "data": {}}
        except Exception as e:                       # a stage that fails never stops the scan
            res = {"state": "skipped", "line": "could not read", "data": {"error": str(e)[:200]}}
        out["stages"][sid] = res
    say(total, "")
    out["took"] = round(time.time() - t0, 1)
    out["stopped"] = bool(stop is not None and stop.is_set())   # 24.12: the verdict says so
    try:                                            # the activity log: a scan only reads, one line
        from core import activity_log
        sc = out.get("score")
        activity_log.event("health_center", "Full scan", "scanned", why="user", stages=len(out["stages"]),
                           score=(sc.get("total") if isinstance(sc, dict) else sc), took=out["took"],
                           stopped=out["stopped"])
    except Exception:
        pass
    return out


def counts(result: dict) -> dict:
    """How many stages are fine, worth a look, bad: for the tiles."""
    c = {"ok": 0, "warn": 0, "bad": 0}
    for sid, r in (result.get("stages") or {}).items():
        if BY_ID.get(sid, {}).get("group") == CHECK and r["state"] in c:
            c[r["state"]] += 1
    return c


def summary(result: dict) -> dict:
    """What is kept in the history (no file names, no Category objects)."""
    sc = result.get("score") or {}
    return {"ts": result.get("ts"), "took": result.get("took"), "ids": list(result.get("ids") or []),
            "total": sc.get("total"),
            "parts": {p["key"]: p["score"] for p in sc.get("parts") or []},
            "freeable": result.get("freeable", 0),
            "states": {k: v["state"] for k, v in (result.get("stages") or {}).items()},
            "counts": counts(result)}
