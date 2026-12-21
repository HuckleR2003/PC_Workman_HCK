"""
System changes  -  PC Workman
=============================
Remembers the Windows build and the graphics driver, and writes a
"system_change" event into the history database when either changes
(2026-11-21). Activity Memory shows the event on the chart and in its list
with "before / after": the average load and temperature of the same
component in the days before the change and in the days after it, so
"did the update make the PC slower?" has an answer from this PC's own data.

Read from the registry only (no WMI, no network), once at start-up in a
background thread. Windows updates and driver installs restart the PC or
the app, so start-up is when a change becomes visible.

The first run only records what is there: no event without a "before".
"""
from __future__ import annotations

import os
import time

DISPLAY_CLASS = "{4d36e968-e325-11ce-bfc1-08002be10318}"
COMPARE_DAYS = 14
EVENT_TYPE = "system_change"


def _state_path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "system_versions.json")


def windows_version() -> str:
    """'25H2 (26200.7019)' or '' when the registry cannot be read."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            def _v(n):
                try:
                    return winreg.QueryValueEx(k, n)[0]
                except OSError:
                    return ""
            build, ubr, disp = _v("CurrentBuild"), _v("UBR"), _v("DisplayVersion")
        if not build:
            return ""
        num = f"{build}.{ubr}" if ubr != "" else str(build)
        return f"{disp} ({num})" if disp else num
    except Exception:
        return ""


def gpu_driver() -> str:
    """'NVIDIA GeForce RTX 3050 32.0.15.8180' for the first real display
    adapter (Microsoft Basic Display skipped), '' when none."""
    try:
        from core.component_check import _class_drivers
        for d in _class_drivers(DISPLAY_CLASS):
            name = (d.get("name") or "").strip()
            if not name or "basic display" in name.lower() or "remote" in name.lower():
                continue
            if d.get("version"):
                return f"{name} {d['version']}"
    except Exception:
        pass
    return ""


def memory_integrity() -> str:
    """"on" / "off" (2026-12-05: the November 2026 update turns it on by
    itself on eligible PCs, and it can cost FPS; core/memory_integrity)."""
    try:
        from core.memory_integrity import state
        return state()
    except Exception:
        return ""


def current() -> dict:
    return {"windows": windows_version(), "gpu_driver": gpu_driver(),
            "memory_integrity": memory_integrity()}


def detect(old: dict, new: dict) -> list:
    """[(what, before, after)] for every known value that changed."""
    out = []
    for what in ("windows", "gpu_driver", "memory_integrity"):
        a, b = (old or {}).get(what) or "", new.get(what) or ""
        if a and b and a != b:
            out.append((what, a, b))
    return out


def describe(what: str, before: str, after: str, lang: str = "en") -> str:
    label = {"windows": ("Windows", "Windows"),
             "gpu_driver": ("Sterownik karty", "Graphics driver"),
             "memory_integrity": ("Integralność pamięci", "Memory Integrity")}[what]
    if what == "memory_integrity" and lang != "en":
        word = {"on": "włączona", "off": "wyłączona"}
        before, after = word.get(before, before), word.get(after, after)
    return f"{label[1] if lang == 'en' else label[0]}: {before} → {after}"


def check(now: float | None = None, log_event=None) -> list:
    """Compare with the stored versions, log one event per change, store the
    new ones. Returns the changes. `log_event(what, before, after, ts)` is
    for tests; by default the event goes to the history database."""
    now = time.time() if now is None else now
    try:
        from utils.prefs_io import load_json, save_json
    except Exception:
        return []
    path = _state_path()
    old = load_json(path, {}) or {}
    new = current()
    changes = detect(old.get("versions", {}), new)
    for what, a, b in changes:
        (log_event or _log)(what, a, b, now)
    if any(new.values()) and (changes or new != old.get("versions")):
        hist = list(old.get("changes", []))[-49:]
        hist += [{"ts": now, "what": w, "before": a, "after": b} for w, a, b in changes]
        os.makedirs(os.path.dirname(path), exist_ok=True)
        save_json(path, {"versions": new, "checked": now, "changes": hist})
    if changes and log_event is None:
        # a health snapshot right after the change (2026-11-28), so the
        # Health report can say what the update did to the score
        try:
            from core.health_snapshots import on_system_change
            on_system_change(changes)
        except Exception:
            pass
    return changes


def _log(what: str, before: str, after: str, ts: float) -> None:
    """One row in the events table. Written directly with its timestamp
    (event_detector stamps 'now'); metric 'system' so every component's
    Activity Memory list shows it."""
    try:
        from hck_stats_engine.db_manager import db_manager
        conn = db_manager.get_connection()
        if conn is None:
            return
        conn.execute(
            "INSERT INTO events (timestamp, event_type, severity, metric, value, baseline, "
            "process_name, description) VALUES (?, ?, 'info', 'system', NULL, NULL, ?, ?)",
            (ts, EVENT_TYPE, what, describe(what, before, after, "en")))
        conn.commit()
    except Exception:
        pass


def history() -> list:
    """Changes seen so far, newest first: [{"ts", "what", "before", "after"}]."""
    try:
        from utils.prefs_io import load_json
        return list(reversed((load_json(_state_path(), {}) or {}).get("changes", [])))
    except Exception:
        return []


def before_after(comp: str, ts: float, days: int = COMPARE_DAYS, now: float | None = None,
                 stats=None) -> dict:
    """The component's average load and temperature over `days` before the
    change and the same length after it (or as much as has passed).
    {"has_data", "before": stats, "after": stats, "days_after"}; has_data is
    False until both sides hold at least 2 recorded hours."""
    now = time.time() if now is None else now
    if stats is None:
        from hck_stats_engine.history import stats
    span = days * 86400
    after_end = min(now, ts + span)
    b = stats(comp, ts - span, ts)
    a = stats(comp, ts, after_end)
    ok = (b.get("has_data") and a.get("has_data")
          and (b.get("recorded_hours") or 0) >= 2 and (a.get("recorded_hours") or 0) >= 2)
    return {"has_data": bool(ok), "before": b, "after": a,
            "days_after": round((after_end - ts) / 86400, 1)}


def start_background(delay: float = 20.0) -> None:
    """Run check() once, a little after start-up, off the UI thread."""
    import threading

    def _run():
        time.sleep(delay)
        try:
            check()
        except Exception:
            pass
    threading.Thread(target=_run, daemon=True, name="system_changes").start()
