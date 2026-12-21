"""
Boot cost  -  PC Workman
========================
What each startup program costs and how long Windows takes to start
(2026-11-21, Startup Manager).

Per program, measured by PC Workman itself on every boot it sees early:
    cpu_s     CPU seconds the program used in the first MEASURE_AT seconds
              after Windows started (user + system time of its processes)
    after_s   when it started, counted from the start of Windows
Taken once per boot, MEASURE_AT seconds after boot, when PC Workman runs
within LATE_LIMIT of the boot (it starts with Windows for most users).
Matched to startup entries by the exe name. The median of the last boots
is shown, so one slow boot does not brand a program.

Windows start time is Windows' own number (Diagnostics-Performance event
100, "BootTime"). Windows lets only administrators read that log, so
without admin rights the page says so instead of guessing.

"Before / after": the median start time of the boots before the latest
startup change PC Workman made (its receipt) against the boots after it.
"""
from __future__ import annotations

import os
import statistics
import time
from utils.win_tools import win_tool

MEASURE_AT = 180.0
LATE_LIMIT = 900.0
KEEP_BOOTS = 12
STARTUP_WINDOW = 300.0      # a process started this long after boot counts as "at startup"
_SKIP = {"system", "registry", "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe",
         "services.exe", "lsass.exe", "svchost.exe", "fontdrvhost.exe", "dwm.exe",
         "memory compression", "memcompression", "wmiprvse.exe", "system idle process", "secure system", "lsaiso.exe",
         "conhost.exe", "sihost.exe", "ctfmon.exe", "explorer.exe", "taskhostw.exe",
         "runtimebroker.exe", "searchhost.exe", "startmenuexperiencehost.exe",
         "textinputhost.exe", "shellexperiencehost.exe", "dllhost.exe", "wudfhost.exe",
         "spoolsv.exe", "audiodg.exe", "msmpeng.exe", "nissrv.exe", "securityhealthservice.exe",
         "userinit.exe", "logonui.exe", "python.exe", "pythonw.exe", "pcworkman.exe"}


def _path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "boot_cost.json")


def _load() -> dict:
    try:
        from utils.prefs_io import load_json
        d = load_json(_path(), {}) or {}
    except Exception:
        d = {}
    d.setdefault("boots", [])
    d.setdefault("windows", [])
    return d


def _save(d: dict) -> None:
    try:
        from utils.prefs_io import save_json
        os.makedirs(os.path.dirname(_path()), exist_ok=True)
        save_json(_path(), d)
    except Exception:
        pass


# ── per program ───────────────────────────────────────────────────────────────
def snapshot(boot_ts: float, procs=None) -> dict:
    """{exe_lower: {"cpu_s", "after_s"}} of processes started in the startup
    window. `procs` is for tests: [(name, create_time, cpu_seconds)]."""
    out: dict = {}
    if procs is None:
        procs = []
        try:
            import psutil
            for p in psutil.process_iter(["name", "create_time", "cpu_times"]):
                i = p.info
                ct = i.get("cpu_times")
                if not i.get("name") or not i.get("create_time") or ct is None:
                    continue
                procs.append((i["name"], i["create_time"], ct.user + ct.system))
        except Exception:
            return out
    for name, created, cpu in procs:
        n = name.lower()
        after = created - boot_ts
        if n in _SKIP or after < 0 or after > STARTUP_WINDOW:
            continue
        e = out.setdefault(n, {"cpu_s": 0.0, "after_s": after})
        e["cpu_s"] = round(e["cpu_s"] + cpu, 2)          # several processes of one program add up
        e["after_s"] = round(min(e["after_s"], after), 1)
    return out


def record(boot_ts: float, now: float | None = None, procs=None) -> bool:
    """Store this boot's snapshot once. False when already stored or too late."""
    now = time.time() if now is None else now
    if now - boot_ts > LATE_LIMIT:
        return False
    d = _load()
    if any(abs(b.get("boot", 0) - boot_ts) < 5 for b in d["boots"]):
        return False
    d["boots"].append({"boot": boot_ts, "at": round(now - boot_ts), "apps": snapshot(boot_ts, procs)})
    d["boots"] = d["boots"][-KEEP_BOOTS:]
    _save(d)
    return True


def entry_cost(exe: str, data: dict | None = None) -> dict | None:
    """{"cpu_s", "after_s", "boots"} medians for one exe name, or None."""
    exe = os.path.basename(exe or "").lower()
    if not exe:
        return None
    d = data if data is not None else _load()
    vals = [b["apps"][exe] for b in d["boots"] if exe in b.get("apps", {})]
    if not vals:
        return None
    return {"cpu_s": round(statistics.median(v["cpu_s"] for v in vals), 1),
            "after_s": round(statistics.median(v["after_s"] for v in vals)),
            "boots": len(vals)}


# ── Windows start time ────────────────────────────────────────────────────────
def read_boot_events(limit: int = 15) -> list | None:
    """[{"ts", "boot_s", "main_s", "post_s"}] from event 100, newest first.
    None when the log cannot be read (not an administrator)."""
    import re
    import subprocess
    try:
        r = subprocess.run(
            [win_tool("wevtutil"), "qe", "Microsoft-Windows-Diagnostics-Performance/Operational",
             "/q:*[System[(EventID=100)]]", f"/c:{limit}", "/rd:true", "/f:xml"],
            capture_output=True, text=True, errors="replace", timeout=15,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:
        return None
    if r.returncode != 0:
        return None
    out = []
    for ev in re.findall(r"<Event .*?</Event>", r.stdout, re.S):
        def _num(name):
            m = re.search(rf"<Data Name='{name}'>(\d+)</Data>", ev)
            return int(m.group(1)) / 1000.0 if m else None
        m = re.search(r"SystemTime='([^']+)'", ev)
        if not m or _num("BootTime") is None:
            continue
        try:
            from datetime import datetime, timezone
            ts = datetime.strptime(m.group(1)[:19], "%Y-%m-%dT%H:%M:%S").replace(
                tzinfo=timezone.utc).timestamp()
        except Exception:
            continue
        out.append({"ts": ts, "boot_s": round(_num("BootTime"), 1),
                    "main_s": _num("MainPathBootTime"), "post_s": _num("BootPostBootTime")})
    return out


def update_windows_times() -> bool | None:
    """Fold new event-100 rows into the store. None = no access."""
    ev = read_boot_events()
    if ev is None:
        return None
    d = _load()
    known = {round(w["ts"]) for w in d["windows"]}
    for e in ev:
        if round(e["ts"]) not in known:
            d["windows"].append(e)
    d["windows"] = sorted(d["windows"], key=lambda w: w["ts"])[-40:]
    d["windows_access"] = True
    _save(d)
    return True


def last_startup_change() -> float | None:
    """When PC Workman last switched startup entries off (its receipt)."""
    try:
        from core.opt_receipts import get_receipts
        ts = [r.get("ts") for r in get_receipts() if str(r.get("action", "")).startswith("Startup:")]
    except Exception:
        ts = []
    # only the newest 20 receipts are kept, and an automatic RAM flush every
    # ten minutes pushes the startup one out within hours (2026-12-18)
    kept = _load().get("startup_change")
    return max([t for t in ts if t] + ([kept] if kept else []), default=None)


def note_startup_change(ts: float | None = None) -> None:
    """Called with the receipt, so "before / after" outlives the receipt list."""
    d = _load()
    d["startup_change"] = time.time() if ts is None else ts
    _save(d)


def boot_summary(data: dict | None = None, change_ts: float | None = None) -> dict:
    """{"access", "last_s", "median_s", "n", "before_s", "after_s", "change_ts"}."""
    d = data if data is not None else _load()
    w = d.get("windows") or []
    out = {"access": bool(d.get("windows_access")) or bool(w), "n": len(w),
           "last_s": w[-1]["boot_s"] if w else None,
           "median_s": round(statistics.median(x["boot_s"] for x in w[-5:]), 1) if w else None,
           "before_s": None, "after_s": None, "change_ts": change_ts}
    if change_ts and w:
        before = [x["boot_s"] for x in w if x["ts"] < change_ts][-5:]
        after = [x["boot_s"] for x in w if x["ts"] > change_ts][:5]
        if before and after:
            out["before_s"] = round(statistics.median(before), 1)
            out["after_s"] = round(statistics.median(after), 1)
    return out


def start_background() -> None:
    """At app start: read Windows' boot times (admin only), and take this
    boot's per-program snapshot at MEASURE_AT if the boot is recent."""
    import threading

    def _run():
        try:
            update_windows_times()
        except Exception:
            pass
        try:
            import psutil
            boot = psutil.boot_time()
        except Exception:
            return
        age = time.time() - boot
        if age > LATE_LIMIT:
            return
        if age < MEASURE_AT:
            time.sleep(MEASURE_AT - age)
        try:
            record(boot)
        except Exception:
            pass
    threading.Thread(target=_run, daemon=True, name="boot_cost").start()
