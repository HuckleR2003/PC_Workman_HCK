# core/hibernation_manager.py
"""
HibernationManager - sleep / wake user applications to reclaim resources.

Two behaviors, per-app configurable:
  "low"    - EcoQoS + SetPriorityClass(IDLE_PRIORITY_CLASS)
             Process still runs, on less power and CPU scraps.
  "freeze" - psutil.Process.suspend() (NtSuspendProcess internally)
             Process stops executing entirely. User opts in per-app.
  "none"   - no action (default, fully active)

An app that plays sound, has the microphone or camera open, or (when TURBO
asks) moves files is left alone: core/in_use.py. Every sleep is written to
core/change_journal.py before it happens.

Settings persisted in:
  data/cache/hibernation_prefs.json
    {
      "ignored":         ["discord.exe", ...],          # never suggest
      "turbo_behaviors": {"spotify.exe": "low", ...}   # Turbo Mode per-app
    }

Turbo integration:
  Call apply_turbo_behaviors() when Turbo activates.
  Call restore_turbo_apps()   when Turbo deactivates.
"""
from __future__ import annotations

import ctypes
import json
import os
import threading
import time
from typing import Dict

import psutil

from import_core import register_component, update_status, STATUS_IDLE, STATUS_OK, STATUS_WARN

# ── Constants ─────────────────────────────────────────────────────────────────

IDLE_PRIORITY_CLASS   = 0x00000040   # ctypes constant (kernel32)
NORMAL_PRIORITY_CLASS = 0x00000020
PROCESS_SET_INFORMATION = 0x0200
PROCESS_SUSPEND_RESUME  = 0x0800

# ── Paths ─────────────────────────────────────────────────────────────────────

try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:
    import sys as _sys
    _APP_DIR = (
        os.path.dirname(_sys.executable)
        if getattr(_sys, "frozen", False)
        else os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
    )

_PREFS_PATH = os.path.join(_APP_DIR, "data", "cache", "hibernation_prefs.json")
# Up to 1.9.8: processes we put to sleep. Since 2.0.0 they are entries of
# core/change_journal.py; this file is only read once, after an update.
_SLEEPING_PATH = os.path.join(_APP_DIR, "data", "cache",
                              "hibernation_sleeping.json")

from core import change_journal as journal
from core import activity_log


# ── HibernationManager ────────────────────────────────────────────────────────

class HibernationManager:
    """
    Manages sleep / wake for idle user applications.
    Persists ignore list and per-app Turbo behaviors.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()

        # {pid: {"name", "exe", "behavior", "slept_at", "original_nice", "entry"}}
        self._sleeping: Dict[int, dict] = {}

        # Loaded from / saved to disk
        self._ignored:         set  = set()       # exe names (lowercase)
        self._turbo_behaviors: dict = {}           # exe_lower -> "low"|"freeze"|"none"

        self.last_refusal = ""                     # in_use reason of the last False

        self._load_prefs()
        register_component("core.hibernation_manager", self, STATUS_IDLE)
        try:
            self.recover_orphans()
        except Exception:
            pass
        try:
            import atexit
            atexit.register(self._on_exit)
        except Exception:
            pass

    # ── Never leave an app asleep behind us ───────────────────────────────────

    def recover_orphans(self, path: str = None) -> int:
        """Wake what a previous run put to sleep and never woke. Returns how
        many processes were restored."""
        woken = journal.recover_processes("hibernation")
        path = path or _SLEEPING_PATH
        try:
            with open(path, encoding="utf-8") as f:
                left = json.load(f)
        except Exception:
            return woken
        for pid_s, info in (left or {}).items():
            woken += journal.wake({"target": pid_s, "before": info})
        try:
            os.remove(path)
        except Exception:
            pass
        return woken

    def _on_exit(self) -> None:
        try:
            self.wake_all("app_exit")
        except Exception:
            pass

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def ignored(self) -> set:
        with self._lock:
            return set(self._ignored)

    @property
    def turbo_behaviors(self) -> dict:
        with self._lock:
            return dict(self._turbo_behaviors)

    def sleep_app(self, pid: int, name: str, exe: str,
                  behavior: str = "low", busy: dict | None = None, why: str = "user") -> bool:
        """
        Put a process to sleep.
        behavior: "low" (EcoQoS + priority) | "freeze" (suspend)
        busy: in_use.reasons() already asked for many apps at once
        why: for the activity log, a code the log's window words ("user",
             "turbo", "user_idle:15")
        Returns True on success; last_refusal says why an app in use was
        left alone.
        """
        self.last_refusal = ""
        behavior = behavior.lower()
        if behavior not in ("low", "freeze"):
            behavior = "low"

        # HARD SAFETY: never sleep ourselves, an OS-critical process, or an
        # anti-cheat. Freezing dwm.exe/explorer.exe white-screens the desktop;
        # freezing our own process hangs the whole app. (This was the cause of
        # the "total freeze after 5-15 min" report.)
        try:
            from core.protected_processes import is_protected, may_touch
            if is_protected(name, exe) or not may_touch(pid, name, exe):
                return False
        except Exception:
            return False            # no guard, no sleeping

        # An app someone is using (sound, microphone, camera) keeps running.
        try:
            if busy is None:
                from core.in_use import reasons
                busy = reasons([name])
            self.last_refusal = busy.get((name or "").lower(), "")
        except Exception:
            self.last_refusal = "unknown"
        if self.last_refusal:
            return False

        from utils import eco_qos
        try:
            proc = psutil.Process(pid)
            original_nice = int(proc.nice())
            created = proc.create_time()
        except Exception:
            return False

        # Written down first. No record, no change.
        entry = journal.begin("process", pid, {
            "name": name, "created": created, "behavior": behavior,
            "original_nice": original_nice,
            "eco": eco_qos.state(pid) if behavior == "low" else None,
        }, by="hibernation", label=name)
        if entry is None:
            return False

        try:
            if behavior == "freeze":
                from core import guardian
                guardian.ensure()          # wakes it if PC Workman disappears
                proc.suspend()
                # 2026-12-22: a process that was still starting can come out
                # "running" (a thread born after the pause). Then it is not
                # asleep, and the row must not say it is.
                if not _really_stopped(proc):
                    try:
                        proc.resume()
                    except Exception:
                        pass
                    self.last_refusal = "not_stopped"
                    journal.close(entry)
                    return False
            else:
                # Low priority via kernel32. Report failure honestly: the
                # row used to turn "sleeping" even when Windows refused.
                if not _set_priority(pid, IDLE_PRIORITY_CLASS):
                    journal.close(entry)
                    return False
                eco_qos.slow_down(pid)     # older Windows: priority alone

            with self._lock:
                self._sleeping[pid] = {
                    "pid":              pid,
                    "name":             name,
                    "exe":              exe,
                    "behavior":         behavior,
                    "slept_at":         time.time(),
                    "original_nice":    original_nice,
                    "created":          created,
                    "entry":            entry,
                }
            activity_log.start("hibernation", name, "frozen" if behavior == "freeze" else "slowed", why=why,
                               eid=entry, exe=exe)
            update_status("core.hibernation_manager", STATUS_OK,
                          f"{len(self._sleeping)} sleeping")
            return True

        except Exception:
            journal.close(entry)
            return False

    def wake_app(self, pid: int, how: str = "user") -> bool:
        """Restore a sleeping process to normal operation. how: why, for the
        activity log (core/activity_log.HOW)."""
        with self._lock:
            info = self._sleeping.pop(pid, None)
        if info is None:
            return False
        try:
            proc = psutil.Process(pid)
            # Same PID, different program: ours exited and Windows reused the
            # number. Nothing to wake, and the newcomer must not be touched.
            if journal.same_process(proc, info):
                kept = next((e["before"] for e in journal.entries("process", target=pid)
                             if e["id"] == info.get("entry")), info)
                journal.undo_process(proc, kept)
            else:
                how = "gone"
            journal.close(info.get("entry"))
            activity_log.end(info.get("entry"), how)
            return True
        except psutil.NoSuchProcess:
            # Process already exited - consider it successfully "woken"
            journal.close(info.get("entry"))
            activity_log.end(info.get("entry"), "gone")
            return True
        except Exception:
            with self._lock:               # still asleep: keep it on the list
                self._sleeping.setdefault(pid, info)
            return False
        finally:
            from core import guardian
            guardian.release()
            remaining = len(self._sleeping)
            update_status("core.hibernation_manager",
                          STATUS_OK if remaining == 0 else STATUS_WARN,
                          f"{remaining} sleeping")

    def wake_all(self, how: str = "user") -> int:
        with self._lock:
            pids = list(self._sleeping.keys())
        return sum(1 for pid in pids if self.wake_app(pid, how))

    @property
    def sleeping_count(self) -> int:
        with self._lock:
            return len(self._sleeping)

    def get_sleeping(self) -> list:
        now = time.time()
        with self._lock:
            return [
                {**info, "sleep_min": int((now - info["slept_at"]) / 60)}
                for info in self._sleeping.values()
            ]

    def is_sleeping(self, pid: int) -> bool:
        with self._lock:
            return pid in self._sleeping

    def cleanup_dead_pids(self) -> int:
        """
        Remove entries for processes that have already exited naturally.
        Call periodically (e.g. every 60s) to prevent stale PID accumulation.
        Returns the number of entries removed.
        """
        with self._lock:
            dead = [pid for pid in self._sleeping
                    if not psutil.pid_exists(pid)]
            gone = [self._sleeping.pop(pid, {}).get("entry") for pid in dead]
        journal.close(*gone)
        for e in gone:
            activity_log.end(e, "gone")
        if dead:
            remaining = len(self._sleeping)
            update_status("core.hibernation_manager",
                          STATUS_OK if remaining == 0 else STATUS_WARN,
                          f"{remaining} sleeping")
        return len(dead)

    def get_savings_estimate(self) -> dict:
        """
        Estimate resource impact of currently hibernated processes.

        Returns
        -------
        dict with:
          processes       : total sleeping process count
          total_sleep_min : combined CPU-minutes offline across all sleeping apps
          frozen_count    : processes fully suspended (NtSuspendProcess)
          low_count       : processes on idle priority (SetPriorityClass)
        """
        now = time.time()
        with self._lock:
            sleeping = list(self._sleeping.values())
        return {
            "processes":       len(sleeping),
            "total_sleep_min": int(sum(
                (now - s["slept_at"]) / 60 for s in sleeping)),
            "frozen_count":    sum(1 for s in sleeping
                                   if s["behavior"] == "freeze"),
            "low_count":       sum(1 for s in sleeping
                                   if s["behavior"] == "low"),
        }

    # ── Ignored list ──────────────────────────────────────────────────────────

    def add_ignored(self, exe: str) -> None:
        key = os.path.basename(exe).lower()
        with self._lock:
            self._ignored.add(key)
        self._save_prefs()

    def remove_ignored(self, exe: str) -> None:
        key = os.path.basename(exe).lower()
        with self._lock:
            self._ignored.discard(key)
        self._save_prefs()

    def is_ignored(self, exe: str) -> bool:
        key = os.path.basename(exe).lower()
        with self._lock:
            return key in self._ignored

    # ── Turbo behaviors ───────────────────────────────────────────────────────

    def set_turbo_behavior(self, exe: str, behavior: str) -> None:
        """behavior: 'none' | 'low' | 'freeze'"""
        key = os.path.basename(exe).lower()
        with self._lock:
            if behavior == "none":
                self._turbo_behaviors.pop(key, None)
            else:
                self._turbo_behaviors[key] = behavior
        self._save_prefs()

    def get_turbo_behavior(self, exe: str) -> str:
        key = os.path.basename(exe).lower()
        with self._lock:
            return self._turbo_behaviors.get(key, "none")

    def apply_turbo_behaviors(self) -> int:
        """
        Called when Turbo mode activates.
        Applies configured behaviors to all matching running processes.
        Returns count of processes affected.
        """
        with self._lock:
            behaviors = dict(self._turbo_behaviors)

        count = 0
        try:
            from core.in_use import reasons
            busy = reasons([k for k, b in behaviors.items() if b != "none"], files=True)
        except Exception:
            return 0                       # cannot tell who is in use: nobody sleeps
        try:
            for proc in psutil.process_iter(["pid", "name", "exe"]):
                try:
                    name     = proc.info.get("name") or ""
                    exe      = proc.info.get("exe")  or ""
                    exe_key  = os.path.basename(exe).lower() if exe else name.lower()
                    behavior = behaviors.get(exe_key, "none")
                    if behavior == "none":
                        continue
                    if self.is_sleeping(proc.pid) or self.is_ignored(exe or name):
                        continue           # never-touch list (activity log, 2.1.0)
                    if self.sleep_app(proc.pid, name, exe, behavior, busy=busy, why="turbo"):
                        count += 1
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
        except Exception:
            pass
        return count

    def restore_turbo_apps(self) -> int:
        """Called when Turbo mode deactivates. Wakes all Turbo-slept apps."""
        with self._lock:
            turbo_pids = [
                pid for pid, info in self._sleeping.items()
                if info.get("behavior") in ("low", "freeze")
            ]
        return sum(1 for pid in turbo_pids if self.wake_app(pid, "turbo_off"))

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load_prefs(self) -> None:
        from utils.prefs_io import load_json
        data = load_json(_PREFS_PATH, {})
        with self._lock:
            self._ignored         = set(data.get("ignored", []))
            self._turbo_behaviors = dict(data.get("turbo_behaviors", {}))

    def _save_prefs(self) -> None:
        from utils.prefs_io import save_json
        with self._lock:
            data = {
                "ignored":         sorted(self._ignored),
                "turbo_behaviors": dict(self._turbo_behaviors),
            }
        save_json(_PREFS_PATH, data)


# ── Low-level priority helper ─────────────────────────────────────────────────

def _really_stopped(proc, tries: int = 10, wait: float = 0.03) -> bool:
    """Did the pause take? Asked a few times: Windows reports it per thread."""
    for _ in range(tries):
        try:
            if proc.status() == psutil.STATUS_STOPPED:
                return True
        except Exception:
            return False
        time.sleep(wait)
    return False


def _set_priority(pid: int, priority_class: int) -> bool:
    try:
        h = ctypes.windll.kernel32.OpenProcess(
            PROCESS_SET_INFORMATION, False, pid
        )
        if not h:
            return False
        try:
            return bool(ctypes.windll.kernel32.SetPriorityClass(h, priority_class))
        finally:
            ctypes.windll.kernel32.CloseHandle(h)
    except Exception:
        return False


# ── Singleton ─────────────────────────────────────────────────────────────────

hibernation_manager = HibernationManager()
