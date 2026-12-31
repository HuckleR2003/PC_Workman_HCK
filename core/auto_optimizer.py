"""
core/auto_optimizer.py - the always-on engine behind AUTO optimizations.

Root-cause fix (2026-07-05): the Auto RAM Flush watcher lived inside the
Optimization *page* (`ui/pages/optimization_services.py`) and was only started
when the user clicked the AUTO pill. So a user who enabled AUTO, closed the app
and reopened it had the pill lit but the watcher DEAD - it only ran while the
page was open and toggled. Same class of bug as the page-bound sensor pipeline.

Now ONE daemon owns it, started from startup.py, driven by saved prefs, running
whether or not any page is open. The page becomes a configurator + status view.

Currently drives:
  · Auto RAM Flush - waits for sustained pressure, then trims working sets
    (SetSystemFileCacheSize + EmptyWorkingSet), skipping user-excluded AND
    anti-cheat processes (core.protected_processes).
  · TURBO coupling - when TURBO is on and the user ticked "run on TURBO",
    the flush watcher activates for the duration of TURBO.
  · Turbo Power Plan (TPP) - creates/activates the "Turbo PC" power plan and
    reconciles it with the master TURBO flag. Migrated from the Optimization
    page (2026-07-10): the old page-bound monitor spawned a NEW infinite
    thread on every page visit, each polling a destroyed widget's
    winfo_exists() from a background thread every 5 s - N leaked threads
    hammering Tcl deadlocked the interpreter (UI frozen, process alive).

Design mirrors core.live_collector: single producer, prefs-driven, UI is a
consumer that registers a status listener (guarded, never the source of truth).
"""
from __future__ import annotations

import atexit
import json
import os
import re
import subprocess
import threading
import time
from utils.win_tools import win_tool

try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:
    _APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:
    from import_core import register_component, update_status, STATUS_OK, STATUS_STARTING
    _HAS_REGISTRY = True
except Exception:
    _HAS_REGISTRY = False

try:
    from core.protected_processes import is_protected as _is_protected
except Exception:
    def _is_protected(name, exe=""):   # noqa: E704
        return True                    # no guard, no trimming

_PREFS_PATH = os.path.join(_APP_DIR, "settings", "user_prefs.json")

TICK_S       = 10          # RAM sampled every 10 s
TRIGGER_S    = 30          # sustained-pressure window before a flush fires
_DEFAULT_THR = 75          # % RAM

# Pause between AUTO flushes (2026-11-14). There was none: after a flush the
# counter went back to zero and 30 s later, if RAM was still above the
# threshold, the next flush fired. On a machine that simply uses its RAM (8 GB
# with a browser open sits above 75 % all day) that meant trimming every
# process about once a minute, forever. Trimmed pages are read back from disk
# when the program needs them, so a flush loop makes the PC slower, not faster.
COOLDOWN_S       = 5 * 60          # normal pause after an AUTO flush
COOLDOWN_MAX_S   = 30 * 60         # ceiling for the back-off
MIN_USEFUL_MB    = 150             # a flush that freed less did not help

_STATE_PATH = os.path.join(_APP_DIR, "settings", "turbo_state.json")


def next_cooldown(previous_s: float, freed_mb: float) -> float:
    """Pause before the next AUTO flush. A flush that freed real memory gets
    the normal pause; one that freed almost nothing doubles the pause (up to
    30 min), because repeating it would only cost page faults."""
    if freed_mb >= MIN_USEFUL_MB:
        return float(COOLDOWN_S)
    return float(min(max(previous_s, COOLDOWN_S) * 2, COOLDOWN_MAX_S))


def _state_read() -> dict:
    try:
        with open(_STATE_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _state_update(**changes) -> None:
    """Merge keys into settings/turbo_state.json (None removes a key). The
    file is shared with core.turbo_manager, so read-modify-write."""
    try:
        from utils.prefs_io import update_json
        update_json(_STATE_PATH, **changes)
    except Exception:
        pass


def _saved_plan() -> str | None:
    """The plan to go back to, as written down before TURBO changed it.
    Before 2026-12-12 it was kept in settings/turbo_state.json."""
    for e in journal.entries("power"):
        if e["before"].get("guid"):
            return e["before"]["guid"]
    return _state_read().get("tpp_original")


def _forget_plan() -> None:
    journal.close(*(e["id"] for e in journal.entries("power")))
    if _state_read().get("tpp_original"):
        _state_update(tpp_original=None)


# What the power plan becomes while TURBO is on (2026-11-28, Marcin's list):
# "max" is the Turbo PC plan PC Workman creates; "default" and "eco" are the
# two plans every Windows has. Switched back to the user's plan when TURBO
# goes off, like the Turbo PC plan always was.
PLAN_MODES = ("max", "default", "eco")
BALANCED_GUID = "381b4222-f694-41f0-9685-ff5bb260df2e"
POWER_SAVER_GUID = "a1841308-3541-4fab-bc81-f71556f20b4a"

# RAM Flush while TURBO is on: besides "when the RAM stays high", every N
# minutes (2026-11-28). 0 = only when high.
RAM_TURBO_EVERY = (0, 5, 15, 30, 60)


def pick_original_plan(active_guid, turbo_guid, saved_guid) -> str:
    """Which plan to go back to when Turbo PC is switched off.

    The plan that was active before we switched, unless that IS the Turbo PC
    plan. That happens after a crash or a kill: the machine is still on
    Turbo PC, the next activation used to record Turbo PC as "the original",
    and restoring then set Turbo PC again. The machine never left it."""
    balanced = "381b4222-f694-41f0-9685-ff5bb260df2e"
    same = (active_guid and turbo_guid
            and active_guid.lower() == turbo_guid.lower())
    if active_guid and not same:
        return active_guid
    if saved_guid and not (turbo_guid
                           and saved_guid.lower() == turbo_guid.lower()):
        return saved_guid
    return balanced


# ── prefs (shared file with the Optimization page) ───────────────────────────
def _load_prefs_full() -> dict:
    from utils.prefs_io import load_json
    return load_json(_PREFS_PATH, {})


def _load_opt() -> dict:
    return _load_prefs_full().get("optimization", {})


# ── Turbo Power Plan primitives (powercfg) ────────────────────────────────────
_TURBO_PC_NAME = "Turbo PC"
_NO_WINDOW     = getattr(subprocess, "CREATE_NO_WINDOW", 0)


from utils.admin import is_admin as _is_admin  # single source of truth
from core import change_journal as journal

def _pp_active_guid() -> str | None:
    try:
        r = subprocess.run([win_tool("powercfg"), "/getactivescheme"],
                           capture_output=True, timeout=5,
                           creationflags=_NO_WINDOW)
        for p in r.stdout.decode("utf-8", errors="replace").split():
            if len(p) == 36 and p.count("-") == 4:
                return p
    except Exception:
        pass
    return None


def _pp_set(guid: str) -> bool:
    try:
        r = subprocess.run([win_tool("powercfg"), "/setactive", guid],
                           capture_output=True, timeout=5,
                           creationflags=_NO_WINDOW)
        return r.returncode == 0
    except Exception:
        return False


def _pp_list() -> dict:
    """Return {name: guid} of all power plans (language-agnostic; binary mode
    + safe UTF-8 decode avoids Polish OEM codepage issues). Of two plans with
    one name the active one counts."""
    plans, active = {}, set()
    try:
        r = subprocess.run([win_tool("powercfg"), "/list"],
                           capture_output=True, timeout=5,
                           creationflags=_NO_WINDOW)
        for line in r.stdout.decode("utf-8", errors="replace").splitlines():
            # "... GUID: <guid>  (Name) *", the star marks the active plan.
            # Its closing bracket used to stay in the name, "Turbo PC)", so
            # the active Turbo PC plan was never recognised (2026-12-21).
            m = re.search(r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})\s*\((.*)\)\s*(\*?)\s*$", line)
            if not m or not m.group(2).strip():
                continue
            name = m.group(2).strip()
            if name not in active:
                plans[name] = m.group(1)
            if m.group(3):
                active.add(name)
    except Exception:
        pass
    return plans


def _pp_create_turbo() -> str | None:
    """Duplicate High Performance (or Ultimate Performance) and rename it to
    'Turbo PC'. Returns the new GUID or None. Requires admin."""
    CANDIDATE_GUIDS = [
        "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c",   # High Performance
        "e9a42b02-d5df-448d-aa00-03f14749eb61",   # Ultimate Performance
    ]
    try:
        plans = _pp_list()
        if _TURBO_PC_NAME in plans:
            return plans[_TURBO_PC_NAME]
        new_guid = None
        for src_guid in CANDIDATE_GUIDS:
            r = subprocess.run([win_tool("powercfg"), "/duplicatescheme", src_guid],
                               capture_output=True, timeout=8,
                               creationflags=_NO_WINDOW)
            for tok in r.stdout.decode("utf-8", errors="replace").split():
                if (len(tok) == 36 and tok.count("-") == 4
                        and tok.lower() != src_guid.lower()):
                    new_guid = tok
                    break
            if new_guid:
                break
        if not new_guid:
            return None
        subprocess.run([win_tool("powercfg"), "/changename", new_guid, _TURBO_PC_NAME,
                        "PC Workman - custom high-performance profile"],
                       capture_output=True, timeout=5,
                       creationflags=_NO_WINDOW)
        return new_guid
    except Exception:
        return None


# ── the flush primitive (moved out of the UI so the daemon owns it) ──────────
def ram_flush(exclude: set | None = None) -> tuple:
    """Trim working sets system-wide. Returns (ok, msg, before_mb, after_mb).
    Skips PID<=4, user-excluded exe names, and any anti-cheat process."""
    import psutil
    import ctypes
    exclude = exclude or set()
    before = int(psutil.virtual_memory().available / 1048576)
    try:
        cmd = ctypes.c_int(4)
        ctypes.windll.ntdll.NtSetSystemInformation(80, ctypes.byref(cmd),
                                                   ctypes.sizeof(cmd))
    except Exception:
        pass
    try:
        ctypes.windll.kernel32.SetSystemFileCacheSize(
            ctypes.c_size_t(0xFFFFFFFF), ctypes.c_size_t(0xFFFFFFFF), 0)
    except Exception:
        pass
    count = skipped = 0
    our_pid = os.getpid()
    try:
        for proc in psutil.process_iter(["pid", "name"]):
            pid  = proc.pid
            name = (proc.info.get("name") or "").lower()
            # Never trim our own working set: the flush would page out the UI
            # thread that is running the flush and stall the window mid-click.
            if pid <= 4 or pid == our_pid:
                continue
            if name in exclude or _is_protected(name):
                skipped += 1
                continue
            try:
                h = ctypes.windll.kernel32.OpenProcess(0x0100 | 0x0400, False, pid)
                if h:
                    ctypes.windll.psapi.EmptyWorkingSet(h)
                    ctypes.windll.kernel32.CloseHandle(h)
                    count += 1
            except Exception:
                pass
    except Exception:
        pass
    time.sleep(0.8)
    after = int(psutil.virtual_memory().available / 1048576)
    freed = after - before
    skip_note = f"  ·  {skipped} protected" if skipped else ""
    if freed > 0:
        return True, f"Freed {freed} MB  ({count} procs{skip_note})", before, after
    if count > 0:
        return True, f"Flushed {count} procs (limited perms{skip_note})", before, after
    return False, "No effect - admin rights needed", before, after


class AutoOptimizer:
    """Always-on daemon: runs AUTO optimizations from saved prefs, no UI needed."""

    def __init__(self):
        self._stop = threading.Event()
        self._thread = None
        self._lock = threading.Lock()
        # live state (seeded from prefs at start)
        self._ram_auto     = False
        self._ram_on_turbo = False
        self._threshold    = _DEFAULT_THR
        self._exclude: set = set()
        self._turbo_on     = False
        self._high_secs     = 0
        self._cooldown_s    = 0.0           # current pause between AUTO flushes
        self._next_auto_ts  = 0.0           # no AUTO flush before this time
        self._last_flush_ts = 0.0
        self._flush_judged  = True          # last flush already assessed
        self._tpp_recovered = False
        self._last_status   = ""
        self._listeners: list = []          # (callback, kind) pairs
        # Turbo Power Plan state
        self._tpp_auto          = False     # background reconcile enabled
        self._tpp_on_turbo      = False     # couple plan to master TURBO
        self._tpp_active        = False     # Turbo PC plan currently set
        self._tpp_original_guid = None
        self._tpp_turbo_guid    = None
        self._tpp_mode          = "max"     # max / default / eco (PLAN_MODES)
        self._ram_turbo_every   = 0         # minutes; 0 = only when RAM is high
        if _HAS_REGISTRY:
            try:
                register_component("core.auto_optimizer", self, STATUS_STARTING)
            except Exception:
                pass

    # ── lifecycle ─────────────────────────────────────────────────────────────
    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self.reload_prefs()
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True,
                                        name="auto_optimizer")
        self._thread.start()
        if _HAS_REGISTRY:
            try:
                update_status("core.auto_optimizer", STATUS_OK,
                              "ram_auto" if self._ram_auto else "idle")
            except Exception:
                pass

    def stop(self) -> None:
        self._stop.set()

    def reload_prefs(self) -> None:
        full = _load_prefs_full()
        o = full.get("optimization", {})
        with self._lock:
            # The master TURBO flag survives a restart in the prefs file, and
            # the Dashboard shows "Turbo Boost: ON" from it. The daemon used
            # to start with False, so RAM-on-TURBO was dead after every
            # restart until the user switched TURBO off and on again.
            self._turbo_on     = bool(full.get("turbo_active", False))
            self._ram_auto     = bool(o.get("ram_auto", False))
            self._ram_on_turbo = bool(o.get("ram_on_turbo", False))
            self._threshold    = int(o.get("ram_threshold", _DEFAULT_THR))
            self._exclude      = {str(n).lower() for n in o.get("ram_flush_exclude", [])}
            self._tpp_auto     = bool(o.get("tpp_auto", False))
            self._tpp_on_turbo = bool(o.get("tpp_on_turbo", False))
            mode = o.get("tpp_turbo_mode", "max")
            self._tpp_mode = mode if mode in PLAN_MODES else "max"
            try:
                every = int(o.get("ram_turbo_every_min", 0) or 0)
            except Exception:
                every = 0
            self._ram_turbo_every = every if every in RAM_TURBO_EVERY else 0

    # ── live setters (called by the Optimization page; keep UI and daemon in sync)
    def set_ram_auto(self, on: bool) -> None:
        with self._lock:
            self._ram_auto = bool(on)
            if not on:
                self._high_secs = 0
        self._emit("AUTO on" if on else "AUTO off")

    def set_threshold(self, pct: int) -> None:
        with self._lock:
            self._threshold = max(50, min(95, int(pct)))

    def set_exclude(self, names) -> None:
        with self._lock:
            self._exclude = {str(n).lower() for n in names}

    def set_turbo(self, on: bool) -> None:
        """Called when the master TURBO switch flips."""
        with self._lock:
            self._turbo_on = bool(on)
            if not on:
                self._high_secs = 0

    def set_ram_on_turbo(self, on: bool) -> None:
        """Arm/disarm RAM flushing on the master TURBO switch (the page pill
        delegates here, mirroring set_tpp_on_turbo)."""
        with self._lock:
            self._ram_on_turbo = bool(on)

    def set_ram_turbo_every(self, minutes: int) -> None:
        """RAM Flush every N minutes while TURBO is on (0 = only when high)."""
        with self._lock:
            self._ram_turbo_every = minutes if minutes in RAM_TURBO_EVERY else 0

    def set_tpp_mode(self, mode: str) -> None:
        """Which plan TURBO switches to: max (Turbo PC) / default / eco."""
        with self._lock:
            self._tpp_mode = mode if mode in PLAN_MODES else "max"

    def tpp_plan_exists(self) -> bool:
        """Is the Turbo PC plan already created? (powercfg, ~0.1 s)"""
        return _TURBO_PC_NAME in _pp_list()

    def _tpp_target_guid(self) -> str | None:
        """The plan TURBO switches to in the current mode (creates Turbo PC
        on first use in "max")."""
        if self._tpp_mode == "default":
            return BALANCED_GUID
        if self._tpp_mode == "eco":
            return POWER_SAVER_GUID
        if not self._tpp_turbo_guid:
            plans = _pp_list()
            if _TURBO_PC_NAME in plans:
                self._tpp_turbo_guid = plans[_TURBO_PC_NAME]
            else:
                self._tpp_turbo_guid = _pp_create_turbo()
        return self._tpp_turbo_guid

    def _ram_watch_active(self) -> bool:
        return self._ram_auto or (self._ram_on_turbo and self._turbo_on)

    # ── Turbo Power Plan API (page delegates here; daemon reconciles) ─────────
    def set_tpp_auto(self, on: bool) -> None:
        with self._lock:
            self._tpp_auto = bool(on)

    def set_tpp_on_turbo(self, on: bool) -> None:
        with self._lock:
            self._tpp_on_turbo = bool(on)

    def tpp_is_active(self) -> bool:
        return self._tpp_active

    def tpp_activate(self) -> tuple:
        """Activate the Turbo PC plan (creates it on first use). (ok, msg)."""
        if not _is_admin():
            return False, "Needs admin - restart as Administrator"
        target = self._tpp_target_guid()
        if not target:
            return False, "Plan creation failed"
        if not self._tpp_original_guid:
            self._tpp_original_guid = pick_original_plan(
                _pp_active_guid(), target, _saved_plan())
        # On disk first, until restored: a crash or a kill must not leave the
        # machine on Turbo PC with nobody remembering what was there.
        entry = journal.begin("power", "plan", {"guid": self._tpp_original_guid, "to": target},
                              by="turbo", label="Turbo PC")
        if entry is None:
            return False, "Could not write down the current plan - nothing changed"
        if _pp_set(target):
            self._tpp_active = True
            try:
                from core import activity_log
                plan = {"max": "Turbo PC", "default": "Balanced", "eco": "Power saver"}.get(self._tpp_mode, "Turbo PC")
                self._tpp_story = activity_log.start("turbo", plan, "power_plan", why="turbo", eid=entry)
            except Exception:
                pass
            try:
                from import_core import COMPONENTS
                hibm = COMPONENTS.get("core.hibernation_manager")
                if hibm:
                    hibm.apply_turbo_behaviors()
            except Exception:
                pass
            msg = {"max": "Turbo PC  active ✓", "default": "Balanced plan active ✓",
                   "eco": "Power saver plan active ✓"}.get(self._tpp_mode, "Turbo PC  active ✓")
            self._emit(msg, kind="tpp")
            return True, msg
        if not self._tpp_active:
            _forget_plan()
            self._tpp_original_guid = None
        return False, "Activation failed"

    def tpp_restore(self) -> tuple:
        """Restore the original power plan. (ok, msg)."""
        target = (self._tpp_turbo_guid if self._tpp_mode == "max" else
                  {"default": BALANCED_GUID, "eco": POWER_SAVER_GUID}.get(self._tpp_mode))
        guid = pick_original_plan(self._tpp_original_guid, target, _saved_plan())
        if _pp_set(guid):
            self._tpp_active = False
            self._tpp_original_guid = None
            _forget_plan()
            try:
                from import_core import COMPONENTS
                hibm = COMPONENTS.get("core.hibernation_manager")
                if hibm:
                    hibm.restore_turbo_apps()
            except Exception:
                pass
            try:
                from core import activity_log
                activity_log.end(getattr(self, "_tpp_story", None), "turbo_off")
                self._tpp_story = None
            except Exception:
                pass
            # It said "Balanced restored" whatever plan it went back to.
            msg = "Previous power plan restored ✓"
            self._emit(msg, kind="tpp")
            return True, msg
        return False, "Restore failed"

    def _tpp_recover(self) -> None:
        """Once per start: a previous run switched to Turbo PC and never
        switched back (crash, kill, power cut). If TURBO is still meant to be
        on, adopt the state; otherwise put the user's plan back."""
        saved = _saved_plan()
        if not saved:
            return
        plans = _pp_list()
        # the plan TURBO switched to in the chosen mode (2026-11-28)
        turbo = (plans.get(_TURBO_PC_NAME) if self._tpp_mode == "max" else
                 {"default": BALANCED_GUID, "eco": POWER_SAVER_GUID}.get(self._tpp_mode))
        active = _pp_active_guid()
        if not active:
            return                                 # Windows did not answer: keep the note
        # the plan TURBO wrote down that it switched to, whatever its name is now
        wrote = next((e["before"].get("to") for e in journal.entries("power")), None)
        ours = {g.lower() for g in (turbo, wrote) if g}
        if active.lower() not in ours:
            _forget_plan()                         # user already changed it
            return
        self._tpp_turbo_guid = active if self._tpp_mode == "max" else turbo
        self._tpp_original_guid = saved
        if self._turbo_on and self._tpp_on_turbo:
            self._tpp_active = True                # still wanted: keep it
        elif _pp_set(saved):
            self._tpp_original_guid = None
            for e in journal.entries("power"):
                try:
                    from core import activity_log
                    activity_log.end(e["id"], "recovery")
                except Exception:
                    pass
            _forget_plan()
            self._emit("Previous power plan restored ✓", kind="tpp")

    def _tpp_tick(self) -> None:
        """Reconcile the power plan with the master TURBO flag (daemon-side).
        Replaces the page-bound monitor loop that accumulated one thread per
        page visit and polled destroyed widgets from background threads."""
        if not (self._tpp_auto and self._tpp_on_turbo):
            return
        turbo_on = self._turbo_on or bool(
            _load_prefs_full().get("turbo_active", False))
        if turbo_on and not self._tpp_active:
            self.tpp_activate()
        elif not turbo_on and self._tpp_active:
            self.tpp_restore()

    # ── status plumbing for the UI (optional, guarded) ────────────────────────
    def register_status_listener(self, cb, kind: str = "ram") -> None:
        with self._lock:
            # equality, not identity: bound methods compare equal across
            # accesses while each access is a distinct object
            if not any(c == cb for c, _ in self._listeners):
                self._listeners.append((cb, kind))

    def unregister_status_listener(self, cb) -> None:
        with self._lock:
            self._listeners = [(c, k) for c, k in self._listeners if c != cb]

    def get_status(self) -> str:
        return self._last_status

    def _emit(self, text: str, kind: str = "ram") -> None:
        self._last_status = text
        for cb, k in list(self._listeners):
            if k != kind:
                continue
            try:
                cb(text)
            except Exception:
                pass

    # ── manual flush (the "FLUSH RAM" button routes here too) ─────────────────
    def flush_now(self, why: str = "user") -> tuple:
        """why: who asked, for the activity log ("user" | "auto" | "turbo")."""
        # Optimization Receipt: BEFORE is captured here, AFTER ~20 s later -
        # the flush must never fail because of the receipt (fully guarded).
        try:
            from core.opt_receipts import record as _receipt
            _receipt("RAM Flush")
        except Exception:
            pass
        with self._lock:
            exclude = set(self._exclude)
        res = ram_flush(exclude)
        self._emit(res[1])
        try:
            from core import activity_log
            pct = None
            if why == "auto":
                pct = getattr(self, "_threshold", None)
            activity_log.event("ram_flush", "RAM", "flushed" if res[0] else "flush_failed", why=why,
                               freed_mb=int(res[3] - res[2]), skipped=len(exclude), threshold=pct)
        except Exception:
            pass
        return res

    # ── main loop ─────────────────────────────────────────────────────────────
    def _ram_turbo_tick(self) -> None:
        """RAM Flush every N minutes while TURBO is on (when chosen)."""
        with self._lock:
            every, on = self._ram_turbo_every, (self._turbo_on and self._ram_on_turbo)
        if not (on and every):
            return
        if time.time() - self._last_flush_ts >= every * 60:
            self.flush_now("turbo")
            self._last_flush_ts = time.time()
            self._flush_judged = True

    def _loop(self) -> None:
        import psutil
        while not self._stop.is_set():
            try:                                   # cleaning by itself, off unless switched on (2.1.0)
                from core import auto_cleanup
                auto_cleanup.tick()
            except Exception:
                pass
            if not self._tpp_recovered:
                self._tpp_recovered = True
                try:
                    self._tpp_recover()
                except Exception:
                    pass
                try:
                    from core.turbo_manager import turbo_services
                    turbo_services.recover(self._turbo_on)
                except Exception:
                    pass
            try:
                if self._ram_watch_active():
                    pct = psutil.virtual_memory().percent
                    with self._lock:
                        thr = self._threshold
                    wait_left = self._next_auto_ts - time.time()
                    if pct > thr and wait_left > 0:
                        # still high, but the last flush was recent: wait
                        self._high_secs = 0
                        since = time.time() - self._last_flush_ts
                        if not self._flush_judged and 20 <= since <= 90:
                            # Back above the threshold within a minute and a
                            # half: the flush did not hold. Measured on an
                            # 8 GB machine (2026-11-14): +430 MB right after,
                            # all of it gone 20 s later. Wait longer.
                            self._flush_judged = True
                            self._cooldown_s = next_cooldown(self._cooldown_s, 0)
                            self._next_auto_ts = (self._last_flush_ts
                                                  + self._cooldown_s)
                            wait_left = self._next_auto_ts - time.time()
                        self._emit(f"cooldown  {int(wait_left // 60) + 1} min")
                    elif pct > thr:
                        self._high_secs = min(self._high_secs + TICK_S, TRIGGER_S)
                        self._emit(f"high  {self._high_secs}s/{TRIGGER_S}s")
                        if self._high_secs >= TRIGGER_S:
                            self._high_secs = 0
                            ok, msg, before, after = self.flush_now("auto")
                            self._last_flush_ts = time.time()
                            self._flush_judged = False
                            # a flush that held resets the back-off
                            self._cooldown_s = next_cooldown(
                                0 if after - before >= MIN_USEFUL_MB
                                else self._cooldown_s, after - before)
                            self._next_auto_ts = (self._last_flush_ts
                                                  + self._cooldown_s)
                    else:
                        if self._high_secs:
                            self._high_secs = 0
                            self._emit("")
                else:
                    self._high_secs = 0
            except Exception:
                pass
            try:
                self._ram_turbo_tick()
            except Exception:
                pass
            try:
                self._tpp_tick()
            except Exception:
                pass
            self._stop.wait(TICK_S)


# ── Singleton ──────────────────────────────────────────────────────────────────
auto_optimizer = AutoOptimizer()


def _tpp_atexit():
    """Never leave the machine stuck on the Turbo PC plan after exit."""
    try:
        if auto_optimizer._tpp_active:
            auto_optimizer.tpp_restore()
    except Exception:
        pass


atexit.register(_tpp_atexit)
