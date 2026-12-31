"""
core/turbo_manager.py
─────────────────────
TURBO Mode Backend - two subsystems:

  TurboServiceManager   - stop non-essential Windows services by profile
  TurboProcessSuspender - slow down (or, when chosen, freeze) idle background
                          processes, resume on demand

The power plan belongs to core/auto_optimizer.py. Every change is written to
core/change_journal.py before it happens.

Singletons exposed at module level:
  turbo_services  = TurboServiceManager()
  turbo_processes = TurboProcessSuspender()
"""

from __future__ import annotations

import json
import os
import subprocess
import threading
import time
from typing import Optional

import psutil
from import_core import register_component, STATUS_IDLE
from utils.win_tools import win_tool

# ─── Paths ────────────────────────────────────────────────────────────────────
try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:
    import sys as _sys
    _APP_DIR = (
        os.path.dirname(_sys.executable)
        if getattr(_sys, "frozen", False)
        else os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
    )

_LOG_PATH      = os.path.join(_APP_DIR, "data", "logs", "turbo_engine.log")
_STATE_PATH    = os.path.join(_APP_DIR, "settings", "turbo_state.json")
_PROFILES_PATH = os.path.join(_APP_DIR, "settings", "turbo_services.json")  # user mode edits

os.makedirs(os.path.dirname(_LOG_PATH),   exist_ok=True)
os.makedirs(os.path.dirname(_STATE_PATH), exist_ok=True)


def _log(tag: str, msg: str) -> None:
    import datetime
    try:
        with open(_LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] [{tag}]  {msg}\n")
    except Exception:
        pass


from utils.admin import is_admin as _is_admin  # single source of truth
from core import change_journal as journal
from core import activity_log

# ══════════════════════════════════════════════════════════════════════════════
#  SERVICE PROFILES
# ══════════════════════════════════════════════════════════════════════════════

# The services no profile may stop live in one place for the whole program.
from core.protected_services import allowed as _svc_allowed, is_protected_service

# Friendly names shown in the UI
_SVC_LABELS: dict[str, str] = {
    "DiagTrack":          "Connected User Telemetry",
    "dmwappushservice":   "WAP Push Message Routing",
    "SysMain":            "SuperFetch (Superfetch)",
    "WSearch":            "Windows Search Indexing",
    "XblAuthManager":     "Xbox Live Auth Manager",
    "XblGameSave":        "Xbox Live Game Save",
    "XboxGipSvc":         "Xbox Accessory Management",
    "XboxNetApiSvc":      "Xbox Live Networking",
    "MapsBroker":         "Downloaded Maps Manager",
    "TabletInputService": "Touch Keyboard & Handwriting",
    "Fax":                "Fax Service",
    "RemoteRegistry":     "Remote Registry",
    "TermService":        "Remote Desktop (RDP)",
    "spooler":            "Print Spooler",
    "BTAGService":        "Bluetooth Audio Gateway",
    "bthserv":            "Bluetooth Support Service",
    "WerSvc":             "Windows Error Reporting",
    "wuauserv":           "Windows Update (session)",
    "RetailDemo":         "Retail Demo Service",
    "SEMgrSvc":           "Payments & NFC/SE Manager",
    "WbioSrvc":           "Windows Biometric Service",
}

PROFILES: dict[str, dict] = {
    "gaming": {
        "label":    "Gaming",
        "color":    "#c62828",   # bordeaux
        "bg":       "#170808",
        "services": [
            "DiagTrack", "dmwappushservice",
            "SysMain", "WSearch",
            "XblAuthManager", "XblGameSave", "XboxGipSvc", "XboxNetApiSvc",
            "MapsBroker", "TabletInputService",
            "Fax", "RemoteRegistry", "TermService",
            "spooler",
            "RetailDemo", "SEMgrSvc",
        ],
        # Bluetooth left out (2026-12-06, audit 2.0 K9): stopping bthserv in a
        # gaming profile drops BT pads and headsets mid-game. The Services
        # Manager still offers it to someone who answers "I do not use BT".
        "desc": "Max CPU headroom - stops search, telemetry, Xbox, printing.",
    },
    "economy": {
        "label":    "Economy",
        "color":    "#10b981",   # emerald
        "bg":       "#061210",
        "services": [
            "DiagTrack", "dmwappushservice",
            "SysMain", "WSearch",
            "XblAuthManager", "XblGameSave", "XboxGipSvc", "XboxNetApiSvc",
            "MapsBroker", "TabletInputService",
            "Fax", "RemoteRegistry", "TermService",
            "spooler",
            "WerSvc",
            "RetailDemo", "SEMgrSvc", "WbioSrvc",
        ],
        # Windows Update and Bluetooth left out (2026-12-06, audit 2.0 K8/K9):
        # tools that stop Update break patches and Known Issue Rollback
        # (TweakHound, BleepingComputer); BT drops pads and headsets.
        "desc": "Deep savings - stops non-essential services; Update and Bluetooth stay on.",
    },
    # User-composed custom profile, built in the Services Manager. White-themed,
    # starts empty - the user picks exactly which services it stops.
    "manager": {
        "label":    "Manager",
        "color":    "#e5e7eb",   # near-white
        "bg":       "#101014",
        "services": [],
        "desc":     "Your custom set - pick exactly which services stop. Edit in Services Manager.",
    },
}

# Recommended-to-disable services, each paired with a plain-language question so
# the Services Manager can guide the user ("Do you use Bluetooth?"). Answering
# "no" is a strong hint the service is safe to add to a mode's stop-list.
RECOMMENDED: list[dict] = [
    {"label": "Bluetooth",      "services": ["bthserv", "BTAGService"],
     "q_pl": "Czy używasz Bluetooth?",            "q_en": "Do you use Bluetooth?"},
    {"label": "Drukowanie",     "services": ["spooler"],
     "q_pl": "Czy drukujesz na tym komputerze?",  "q_en": "Do you print on this PC?"},
    {"label": "Xbox",           "services": ["XblAuthManager", "XblGameSave",
                                             "XboxGipSvc", "XboxNetApiSvc"],
     "q_pl": "Grasz w gry Xbox / Game Pass?",      "q_en": "Do you play Xbox / Game Pass games?"},
    {"label": "Telemetria",     "services": ["DiagTrack", "dmwappushservice"],
     "q_pl": "Wyłączyć telemetrię Microsoftu?",    "q_en": "Disable Microsoft telemetry?"},
    {"label": "Fax",            "services": ["Fax"],
     "q_pl": "Czy używasz faksu?",                 "q_en": "Do you use fax?"},
    {"label": "Pulpit zdalny",  "services": ["RemoteRegistry", "TermService"],
     "q_pl": "Używasz pulpitu/rejestru zdalnego?", "q_en": "Do you use remote desktop/registry?"},
]


# ══════════════════════════════════════════════════════════════════════════════
#  TurboServiceManager
# ══════════════════════════════════════════════════════════════════════════════

def _remote_session() -> bool:
    """This screen is a Remote Desktop session (Hyper-V's too)."""
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetSystemMetrics(0x1000))
    except Exception:
        return False


def _never_touch(name: str, exe: str = "") -> bool:
    """The user's never-touch list: the Sleeping apps' ignored list, filled
    from the activity log's right-click too (2.1.0). The freezer honours it."""
    try:
        from import_core import COMPONENTS
        hib = COMPONENTS.get("core.hibernation_manager")
        return bool(hib is not None and hib.is_ignored(exe or name))
    except Exception:
        return False


# who stopped a service -> whose line it is in the activity log
_SVC_FEATURE = {"turbo": "turbo", "game": "auto_optimizer", "manual": "services"}


class TurboServiceManager:
    """Stop / restore Windows services by TURBO profile."""

    def __init__(self) -> None:
        self._stopped:  dict[str, str] = {}   # {svc: change_journal entry id}
        self._lock      = threading.Lock()
        self._confirmed = False               # user confirmed first-use warning
        self._hurry     = False               # the program is closing
        self._overrides = self._load_overrides()   # {mode: [services]} user edits
        register_component('core.turbo_services', self, STATUS_IDLE)

    def restore_on_exit(self) -> None:
        """Settings > TURBO > "Restore services after closing" (on unless
        switched off). The switch was there; until 2026-12-12 nobody read it."""
        try:
            from utils.prefs_io import load_json
            s = load_json(os.path.join(_APP_DIR, "settings", "app_settings.json"), {})
            if self._stopped and s.get("turbo_restore_on_exit", True) and _is_admin():
                self._hurry = True          # closing, maybe with Windows: what does not start now
                self.restore_all(how="app_exit")   # stays written down and starts with the next run
        except Exception:
            pass

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def is_admin(self) -> bool:
        return _is_admin()

    @property
    def active(self) -> bool:
        return bool(self._stopped)

    @property
    def stopped_count(self) -> int:
        return len(self._stopped)

    def get_service_statuses(self, services: list[str]) -> dict[str, str]:
        """Return {svc: 'running'|'stopped'|'unknown'} for given services."""
        result = {}
        try:
            r = subprocess.run(
                [win_tool("sc"), "queryex", "type=", "all", "state=", "all"],
                capture_output=True, timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            current = None
            state   = "unknown"
            for line in r.stdout.decode("utf-8", errors="replace").splitlines():
                ls = line.strip()
                if ls.startswith("SERVICE_NAME:"):
                    if current and current in services:
                        result[current] = state
                    current = ls.split(":", 1)[1].strip()
                    state   = "unknown"
                elif ls.startswith("STATE") and ":" in ls:
                    sl = ls.lower()
                    if "running" in sl:
                        state = "running"
                    elif "stopped" in sl:
                        state = "stopped"
                    elif "paused" in sl:
                        state = "paused"
            if current and current in services:
                result[current] = state
        except Exception:
            pass
        # Fill missing
        for svc in services:
            result.setdefault(svc, "unknown")
        return result

    def stop_profile(
        self,
        profile_key: str,
        progress_cb=None,       # called(svc, ok, msg) per service
        by: str = "turbo",      # turbo | game | manual: who puts them back
    ) -> list[tuple[str, bool, str]]:
        """Stop all services in profile. Returns [(svc, ok, msg)]."""
        services = [
            s for s in self.get_profile_services(profile_key)
            if not is_protected_service(s)
        ]
        if "TermService" in services and _remote_session():
            services.remove("TermService")      # it carries the screen in use
        statuses = self.get_service_statuses(services)
        results  = []

        for svc in services:
            orig = statuses.get(svc, "unknown")
            if orig == "running":
                entry = journal.begin("service", svc, {"state": "running"},
                                      by=by, label=self.friendly(svc))
                if entry is None:
                    ok, msg = False, "not recorded"      # no record, no change
                else:
                    ok, msg = self._sc("stop", svc)
                    if ok:
                        with self._lock:
                            self._stopped[svc] = entry
                        activity_log.start(_SVC_FEATURE.get(by, "turbo"), svc, "service_stopped",
                                           why=by, eid=entry, label=self.friendly(svc), profile=profile_key)
                    else:
                        journal.close(entry)
            else:
                ok, msg = True, "already stopped"
            results.append((svc, ok, msg))
            if progress_cb:
                progress_cb(svc, ok, msg)

        _log("SVC", f"profile={profile_key}  stopped={self.stopped_count}")
        return results

    def restore_all(self, progress_cb=None, how: str = "turbo_off") -> list[tuple[str, bool, str]]:
        """Start all services we previously stopped. how: for the activity log."""
        with self._lock:
            to_restore = list(self._stopped.items())

        results = []
        for svc, entry in to_restore:
            ok, msg = self._sc("start", svc)
            if ok:
                with self._lock:
                    self._stopped.pop(svc, None)
                journal.close(entry)
                activity_log.end(entry, how)
            results.append((svc, ok, msg))
            if progress_cb:
                progress_cb(svc, ok, msg)

        _log("SVC", f"restore_all  restored={sum(1 for r in results if r[1])}/{len(results)}")
        return results

    def load_state(self) -> None:
        """What a previous run stopped and has not started again."""
        # up to 1.9.8 the list lived in settings/turbo_state.json
        try:
            from utils.prefs_io import load_json, update_json
            old = load_json(_STATE_PATH, {}).get("svc_stopped") or {}
            if old and all(journal.begin("service", svc, {"state": "running"}, by="turbo",
                                         label=self.friendly(svc)) for svc in old):
                update_json(_STATE_PATH, svc_stopped=None)
        except Exception:
            pass
        with self._lock:
            self._stopped = {e["target"]: e["id"] for e in journal.entries("service")}

    def recover(self, turbo_on: bool) -> int:
        """Once per start: start the services a previous run stopped for TURBO
        or a game and never started again. Stopped by hand (the STOP button)
        or with TURBO still meant to be on: they stay as they are. Without
        administrator rights Windows refuses; the entries stay and the list
        of changes shows them."""
        back = {e["target"] for e in journal.entries("service")
                if e.get("by") == "game" or (e.get("by") == "turbo" and not turbo_on)}
        if not back or not _is_admin():
            return 0
        n = 0
        for svc in back:
            ok, _msg = self._sc("start", svc)
            if ok:
                with self._lock:
                    entry = self._stopped.pop(svc, None)
                journal.close(entry)
                activity_log.end(entry, "recovery")
                n += 1
        return n

    # ── Editable profiles (single source of truth, synced with Features) ───────

    def _load_overrides(self) -> dict:
        from utils.prefs_io import load_json
        data = load_json(_PROFILES_PATH, {})
        return data if isinstance(data, dict) else {}

    def _save_overrides(self) -> None:
        from utils.prefs_io import save_json
        save_json(_PROFILES_PATH, self._overrides)

    def get_profile_services(self, key: str) -> list[str]:
        """Effective stop-list for a mode: user override if set, else the preset."""
        if key in self._overrides:
            return list(self._overrides[key])
        return list(PROFILES.get(key, {}).get("services", []))

    def set_profile_services(self, key: str, services: list[str]) -> None:
        self._overrides[key] = sorted(set(services))
        self._save_overrides()

    def set_membership(self, key: str, svc: str, on: bool) -> None:
        """Add/remove a single service from a mode's stop-list (persisted)."""
        cur = set(self.get_profile_services(key))
        cur.add(svc) if on else cur.discard(svc)
        self.set_profile_services(key, sorted(cur))

    def reset_profile(self, key: str) -> None:
        """Drop the user override so the mode falls back to its built-in preset."""
        self._overrides.pop(key, None)
        self._save_overrides()

    def get_active_profile(self) -> str:
        """Currently selected mode, shared by the Services Manager and Features."""
        key = self._overrides.get("__active__", "gaming")
        return key if key in PROFILES else "gaming"

    def set_active_profile(self, key: str) -> None:
        if key in PROFILES:
            self._overrides["__active__"] = key
            self._save_overrides()

    @staticmethod
    def friendly(svc: str) -> str:
        return _SVC_LABELS.get(svc, svc)

    def list_all_services(self) -> list[dict]:
        """Every Windows service: [{name, display, state}], sorted by display name.
        Whitelisted core services are flagged 'locked' so the UI can protect them."""
        out = []
        try:
            r = subprocess.run(
                [win_tool("sc"), "query", "type=", "service", "state=", "all"],
                capture_output=True, timeout=12,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            name = disp = None
            state = "unknown"
            for line in r.stdout.decode("utf-8", errors="replace").splitlines():
                ls = line.strip()
                if ls.startswith("SERVICE_NAME:"):
                    if name:
                        out.append({"name": name, "display": disp or name,
                                    "state": state, "locked": is_protected_service(name)})
                    name = ls.split(":", 1)[1].strip()
                    disp, state = None, "unknown"
                elif ls.startswith("DISPLAY_NAME:"):
                    disp = ls.split(":", 1)[1].strip()
                elif ls.startswith("STATE") and ":" in ls:
                    sl = ls.lower()
                    state = ("running" if "running" in sl else
                             "stopped" if "stopped" in sl else "unknown")
            if name:
                out.append({"name": name, "display": disp or name,
                            "state": state, "locked": is_protected_service(name)})
        except Exception:
            pass
        out.sort(key=lambda s: s["display"].lower())
        return out

    # ── Internal ──────────────────────────────────────────────────────────────

    def _sc(self, action: str, svc: str) -> tuple[bool, str]:
        if not _svc_allowed([action, svc]):
            _log("SVC", f"{action.upper()} {svc}  ->  refused, protected")
            return False, "protected"
        last = {}

        def _run():
            last["r"] = subprocess.run(
                [win_tool("sc"), action, svc],
                capture_output=True, timeout=12,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            return last["r"].returncode
        try:
            if action == "start":
                from core import service_control
                if service_control.start(svc, _run, hurry=self._hurry) == service_control.STILL_STOPPING and "r" not in last:
                    return False, "still stopping"
            else:
                _run()
            r = last["r"]
            # 1056: already running, 1062: not started. Both are what we asked for.
            ok  = r.returncode == 0 or r.returncode == {"start": 1056, "stop": 1062}.get(action)
            err = r.stderr.decode("utf-8", errors="replace").strip()
            out = r.stdout.decode("utf-8", errors="replace").strip()
            msg = "OK" if ok else (err or out)[:60]
            _log("SVC", f"{action.upper()} {svc}  ->  {'OK' if ok else msg}")
            return ok, msg
        except Exception as ex:
            return False, str(ex)[:50]


# ══════════════════════════════════════════════════════════════════════════════
#  PROCESS SUSPENSION - blacklists
# ══════════════════════════════════════════════════════════════════════════════

_PROC_WHITELIST_NAMES: set[str] = {
    # System core
    "System", "Registry", "smss.exe", "csrss.exe", "wininit.exe",
    "winlogon.exe", "services.exe", "lsass.exe", "svchost.exe",
    "dwm.exe", "fontdrvhost.exe", "spoolsv.exe", "explorer.exe",
    "conhost.exe", "taskhostw.exe", "sihost.exe", "ctfmon.exe",
    "SearchIndexer.exe", "SearchHost.exe",
    # Security
    "MsMpEng.exe", "MpCmdRun.exe", "SecurityHealthSystray.exe",
    "SecurityHealthHost.exe", "avp.exe", "avgnt.exe", "mbam.exe",
    "ccSvcHst.exe", "NortonSecurity.exe",
    # Display / GPU
    "nvcontainer.exe", "nvdisplay.container.exe", "NVDisplay.Container.exe",
    "RtkAudioService64.exe",
    # PC Workman itself
    "startup.py", "python.exe", "pythonw.exe",
}

_PROC_WHITELIST_KEYWORDS = (
    "antivirus", "antimalware", "firewall", "defender",
    "nvidia", "amd", "intel", "display", "audio",
    "windows\\system32", "windows\\syswow64",
)

# Known safe paths (partial) - process running elsewhere = suspicious
_KNOWN_EXE_PATHS: dict[str, str] = {
    "chrome.exe":   r"program files\google\chrome",
    "msedge.exe":   r"program files (x86)\microsoft\edge",
    "firefox.exe":  r"program files\mozilla firefox",
    "discord.exe":  r"appdata",
    "spotify.exe":  r"appdata",
    "onedrive.exe": r"appdata\local\microsoft\onedrive",
    "slack.exe":    r"appdata",
    "teams.exe":    r"appdata",
    "steam.exe":    r"program files (x86)\steam",
}

# Candidates we actively look for - well-known idle-able apps
SUSPEND_CANDIDATES = (
    "chrome.exe", "msedge.exe", "firefox.exe",
    "discord.exe", "slack.exe", "teams.exe",
    "spotify.exe", "onedrive.exe", "dropbox.exe",
    "googledrivefs.exe", "OneDrive.exe",
    "EpicGamesLauncher.exe", "steam.exe",
)

# The ONLY names the suspender may freeze (lower-case). Until 2026-11-14 the
# scan ignored this list and froze every idle process that was not on the
# short whitelist above. turbo_engine.log from 2026-07-06 shows the result:
# MSI_Central_Service, GameInputRedistService, gamingservicesnet, OpenConsole
# and a dozen more frozen within one second. A frozen service makes everything
# that talks to it hang, which is what "PC Workman froze my system" was.
# An allow-list cannot do that: a process we have never heard of is left alone.
_CANDIDATE_NAMES = frozenset(n.lower() for n in SUSPEND_CANDIDATES)

IDLE_SECONDS_DEFAULT = 5 * 60    # 5 minutes
AUTO_RESUME_SECONDS  = 30 * 60   # 30 minutes

# Up to 1.9.8: PIDs we froze. Since 2.0.0 they are entries of
# core/change_journal.py; this file is only read once, after an update.
_SUSPENDED_PATH = os.path.join(_APP_DIR, "settings", "turbo_suspended.json")

# What "idle" costs an app (2026-12-12). "slow": Windows' EcoQoS and idle
# priority, the app keeps working. "pause": it stops until it is needed; only
# when the user picks it on the card.
GUARD_MODES = ("slow", "pause")


# ══════════════════════════════════════════════════════════════════════════════
#  TurboProcessSuspender
# ══════════════════════════════════════════════════════════════════════════════

class TurboProcessSuspender:
    """
    Detect idle background processes and slow them down (mode "slow") or
    freeze them (mode "pause"). An app in use is never touched (in_use).
    Checks for process name spoofing before suspending.
    Auto-resumes after AUTO_RESUME_SECONDS or when TURBO off.
    """

    def __init__(self) -> None:
        self._suspended: dict[int, dict] = {}   # pid -> info dict
        self._cpu_samples: dict[int, list] = {} # pid -> [float, ...]
        self._lock        = threading.Lock()
        self._running     = False
        self.idle_threshold = IDLE_SECONDS_DEFAULT
        self._sample_interval = 30              # scan every 30 s
        self.mode = "slow"                      # GUARD_MODES
        register_component('core.turbo_processes', self, STATUS_IDLE)
        try:
            self._recover_orphans()
        except Exception:
            pass
        try:
            import atexit
            atexit.register(self._on_exit)
        except Exception:
            pass

    # ── Never leave a process frozen behind us ────────────────────────────────

    def _recover_orphans(self, path: Optional[str] = None) -> int:
        """Resume what a previous run froze and never woke (crash, kill,
        power loss of the app). Returns how many were resumed."""
        woken = journal.recover_processes("guard")
        path = path or _SUSPENDED_PATH
        try:
            with open(path, encoding="utf-8") as f:
                left = json.load(f)
        except Exception:
            return woken
        if not isinstance(left, dict):              # damaged into a list or a number (26.12)
            return woken
        for pid_s, info in left.items():
            if not isinstance(info, dict):
                continue
            woken += journal.wake({"target": pid_s, "before": dict(info, behavior="freeze")})
        try:
            os.remove(path)
        except Exception:
            pass
        if woken:
            _log("PROC", f"recovered {woken} processes of a previous run")
        return woken

    def _on_exit(self) -> None:
        self._running = False
        try:
            self.resume_all("app_exit")
        except Exception:
            pass

    # ── Control ───────────────────────────────────────────────────────────────

    def start(self, idle_seconds: int = IDLE_SECONDS_DEFAULT) -> None:
        self.idle_threshold = idle_seconds
        if self._running:
            return
        self._running = True
        threading.Thread(target=self._loop, daemon=True, name="turbo-proc").start()
        _log("PROC", f"monitor started  idle_threshold={idle_seconds}s")

    def stop(self) -> None:
        self._running = False
        self.resume_all("turbo_off")
        _log("PROC", "monitor stopped - all resumed")

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def active(self) -> bool:
        return self._running

    @property
    def suspended_count(self) -> int:
        return len(self._suspended)

    @property
    def suspended_list(self) -> list[dict]:
        now = time.time()
        with self._lock:
            return [
                {
                    "pid":          info["pid"],
                    "name":         info["name"],
                    "idle_seconds": int(now - info["suspended_at"]),
                    "suspicious":   info.get("suspicious", False),
                    "mode":         info.get("mode", "pause"),
                }
                for info in self._suspended.values()
            ]

    def resume(self, pid: int, how: str = "user") -> bool:
        """how: why it is woken, for the activity log (core/activity_log.HOW)."""
        with self._lock:
            info = self._suspended.pop(pid, None)
        if info is None:
            return False
        try:
            proc = psutil.Process(pid)
            if journal.same_process(proc, info):
                journal.undo_process(proc, info["before"])
            else:
                how = "gone"                       # the number belongs to another program now
            journal.close(info.get("entry"))
            activity_log.end(info.get("entry"), how)
            _log("PROC", f"resumed  pid={pid}  name={info['name']}")
            return True
        except psutil.NoSuchProcess:
            journal.close(info.get("entry"))       # it closed on its own
            activity_log.end(info.get("entry"), "gone")
            return False
        except Exception:
            with self._lock:                       # still paused: keep it listed
                self._suspended.setdefault(pid, info)
            return False
        finally:
            from core import guardian
            guardian.release()

    def resume_all(self, how: str = "user") -> int:
        with self._lock:
            pids = list(self._suspended.keys())
        count = sum(1 for p in pids if self.resume(p, how))
        if count:
            _log("PROC", f"resume_all  count={count}")
        return count

    # ── Internal loop ─────────────────────────────────────────────────────────

    def _loop(self) -> None:
        while self._running:
            try:
                self._scan()
                self._expire_old()
            except Exception:
                pass
            # While something is slowed or paused, look every second whether
            # the user came back to it (2026-12-12: it took up to 30 s).
            for _ in range(self._sample_interval):
                if not self._running:
                    return
                time.sleep(1)
                if self._suspended:
                    self._wake_foreground(self._foreground_pid())

    def _wake_foreground(self, fg_pid: int) -> str:
        """Wake the whole family of the app in front. Returns its name."""
        try:
            fg_name = psutil.Process(fg_pid).name().lower() if fg_pid else ""
        except Exception:
            fg_name = ""
        if fg_name:
            with self._lock:
                wake = [p for p, info in self._suspended.items()
                        if info["name"].lower() == fg_name]
            for p in wake:
                self.resume(p, "window")
        return fg_name

    def _scan(self) -> None:
        fg_pid  = self._foreground_pid()
        our_pid = os.getpid()
        needed_samples = max(2, self.idle_threshold // self._sample_interval)

        # The app the user is looking at right now. Browsers and chat apps run
        # as many processes under one name: the window is one PID, the tabs
        # are others. So the whole family of the foreground app is off limits,
        # and anything of that family we froze earlier is woken now. Without
        # this, switching back to a frozen Chrome showed dead tabs for up to
        # 30 minutes (until auto-resume).
        fg_name = self._wake_foreground(fg_pid)
        ready = []

        for proc in psutil.process_iter(["pid", "name", "exe", "status"]):
            try:
                pid  = proc.pid
                name = proc.info.get("name") or ""
                exe  = proc.info.get("exe")  or ""

                # Allow-list: only apps we know are safe to freeze.
                if not self._may_suspend(name, fg_name):
                    continue

                # Hard skips
                if (pid <= 8
                        or pid == our_pid
                        or pid == fg_pid
                        or pid in self._suspended
                        or proc.info.get("status") == psutil.STATUS_ZOMBIE):
                    continue

                if self._is_whitelisted(name, exe):
                    continue

                # CPU sample
                cpu = proc.cpu_percent(interval=None)
                samples = self._cpu_samples.setdefault(pid, [])
                samples.append(cpu)
                if len(samples) > needed_samples + 2:
                    samples.pop(0)

                # Suspend when idle for threshold
                if (len(samples) >= needed_samples
                        and all(s < 0.8 for s in samples[-needed_samples:])):
                    ready.append((proc, name, self._is_suspicious(name, exe)))
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                self._cpu_samples.pop(proc.pid, None)
            except Exception:
                pass

        # A browser at 0.5% of the processor may still be playing music or
        # downloading. One question for all of them, right before acting.
        if ready:
            from core.in_use import reasons
            busy = reasons({n for _p, n, _s in ready}, files=True)
            for proc, name, suspicious in ready:
                why = busy.get(name.lower())
                if why:
                    _log("PROC", f"left alone  name={name}  ({why})")
                else:
                    self._suspend(proc, suspicious)

    def _suspend(self, proc: psutil.Process, suspicious: bool = False) -> None:
        pid, entry = proc.pid, None
        try:
            name = proc.name()
            from core.protected_processes import may_touch
            if not may_touch(pid, name):
                return
            created = proc.create_time()
            mode = self.mode if self.mode in GUARD_MODES else "slow"
            from utils import eco_qos
            before = {"name": name, "created": created,
                      "behavior": "freeze" if mode == "pause" else "low",
                      "original_nice": int(proc.nice()),
                      "eco": eco_qos.state(pid) if mode == "slow" else None}
            entry = journal.begin("process", pid, before, by="guard", label=name)
            if entry is None:
                return                             # no record, no change
            if mode == "pause":
                from core import guardian
                guardian.ensure()
                proc.suspend()
            else:
                proc.nice(psutil.IDLE_PRIORITY_CLASS)
                eco_qos.slow_down(pid)
            with self._lock:
                self._suspended[pid] = {
                    "pid":          pid,
                    "name":         name,
                    "created":      created,
                    "suspended_at": time.time(),
                    "suspicious":   suspicious,
                    "mode":         mode,
                    "before":       before,
                    "entry":        entry,
                }
            self._cpu_samples.pop(pid, None)
            try:
                exe = proc.exe()
            except Exception:
                exe = ""
            activity_log.start("guard", name, "frozen" if mode == "pause" else "slowed",
                               why=f"idle:{max(1, self.idle_threshold // 60)}", eid=entry, exe=exe,
                               suspicious=bool(suspicious), idle_min=max(1, self.idle_threshold // 60))
            flag = "  ⚠ suspicious path" if suspicious else ""
            _log("PROC", f"{'paused' if mode == 'pause' else 'slowed'}  pid={pid}  name={name}{flag}")
        except Exception:
            journal.close(entry)

    def _expire_old(self) -> None:
        now = time.time()
        with self._lock:
            expired = [
                pid for pid, info in self._suspended.items()
                if now - info["suspended_at"] > AUTO_RESUME_SECONDS
            ]
        for pid in expired:
            self.resume(pid, "auto")

    @staticmethod
    def _may_suspend(name: str, fg_name: str = "") -> bool:
        """True only for a known idle-able app that is not the app in front.
        This is the allow-list gate; _is_whitelisted stays as a second guard."""
        nl = (name or "").lower()
        if nl not in _CANDIDATE_NAMES:
            return False
        if fg_name and nl == fg_name.lower():
            return False
        return True

    def _is_whitelisted(self, name: str, exe: str) -> bool:
        # Anti-cheat first - the one category we must never suspend.
        try:
            from core.protected_processes import is_protected
            if is_protected(name, exe):
                return True
        except Exception:
            return True             # no guard, no suspending
        if name in _PROC_WHITELIST_NAMES or _never_touch(name, exe):
            return True
        nl = name.lower()
        el = exe.lower()
        return any(kw in nl or kw in el for kw in _PROC_WHITELIST_KEYWORDS)

    def _is_suspicious(self, name: str, exe: str) -> bool:
        """Name doesn't match exe, or known app running from unexpected path."""
        if not exe:
            return False
        exe_basename = os.path.basename(exe).lower()
        if exe_basename != name.lower():
            return True
        expected = _KNOWN_EXE_PATHS.get(name.lower())
        if expected and expected not in exe.lower():
            return True
        return False

    @staticmethod
    def _foreground_pid() -> int:
        from utils.win_active import foreground_pid
        return foreground_pid()


# ── Module-level singletons ───────────────────────────────────────────────────

turbo_services  = TurboServiceManager()
turbo_processes = TurboProcessSuspender()

# Load persisted state on import (crash recovery for service restore)
turbo_services.load_state()

import atexit as _atexit
_atexit.register(turbo_services.restore_on_exit)
