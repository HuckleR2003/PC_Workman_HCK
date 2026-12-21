"""
startup.py
Entry point for PC Workman HCK.

No console window. Everything printed here goes to data/logs/startup.log;
`--console` opens a live console on request; a startup failure shows a window
with the details (ui/startup_error.py). See utils/diag_console.py for why.
"""

# The tiny process that wakes paused apps if PC Workman disappears. First of
# all: it needs no log, no window and no other instance check.
import sys
if "--guardian" in sys.argv:
    from core.guardian import main as _guardian
    sys.exit(_guardian(sys.argv))

# numpy's maths library keeps a buffer for every processor thread: 395 MB
# reserved on 12 threads, 41 MB on one (measured 2026-12-19). The charts need
# one; the benchmark runs on threads of its own.
import os
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
# Every Tk call lets go of Python for a moment. While a worker thread counts
# something, getting it back took 5 ms each time, so a page of 300 drawn pieces
# stood still for 2 seconds (measured 2026-12-19). Half a millisecond now.
sys.setswitchinterval(0.0005)
if "--simulate" in sys.argv:            # the Debug centre: made-up readings, a data folder of its own
    from core.simulation import main as _simulate
    sys.exit(_simulate(sys.argv))
if "--fan-guard" in sys.argv:           # gives a fan back to the board if PC Workman disappears
    from core.fan_control import guard_main as _fan_guard
    sys.exit(_fan_guard(sys.argv))

# The 3D scene of the Benchmark draws in a process of its own (core/gpu_load.py).
if "--gpu-scene" in sys.argv:
    from core.gpu_load import main as _scene
    sys.exit(_scene(sys.argv))

# Already running? Ask that copy to show itself and end here: before the log of
# the running copy is touched and before any question about administrator.
from utils.win_tools import WAIT_FLAG as _WAIT_FLAG
if __name__ == "__main__" and sys.platform == "win32" and _WAIT_FLAG not in sys.argv:
    try:
        from utils.one_copy import ask_to_show as _ask_to_show
        if _ask_to_show() == "shown":
            sys.exit(0)
    except Exception:
        pass

# ONE version source (utils/app_version.py) - bump it there, never here.
from utils.app_version import APP_VERSION, MAIN_WINDOW_TITLE

HELPER_VERSION = "1.6.3"

# ============================================
# OUTPUT STREAMS - must be set up before the first print()
# ============================================
# In the windowed build sys.stdout / sys.stderr are None. diag_console gives
# them a writer that always works and records the whole startup to a file.
from utils import diag_console
diag_console.setup()

print("=" * 70)
print(f"  PC Workman v{APP_VERSION} - startup diagnostics")
print("  Attach this information when reporting errors/issues")
print("=" * 70)
print()
print("=" * 37)
print(f"  DIAGNOSTIC CONSOLE HELPER v{HELPER_VERSION}  ")
print("=" * 37)
print()
print("[~] Initializing Python environment...")

import sys
import io
import os
import ctypes
from typing import Optional, Any

# ── High-DPI awareness - MUST run before any tk.Tk() is created ────────────────
# Without this, Windows bitmap-stretches the whole UI on displays scaled above
# 100% (125% / 150% - standard on laptops), making every label blurry and hard
# to read. Per-Monitor-Aware-V2 gives crisp native rendering; the app then sees
# the REAL screen resolution, so utils.ui_scale picks the correct SCALE tier
# instead of a stretched-down one. This is THE fix for "blurry / unreadable text".
if sys.platform == "win32":
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)   # PER_MONITOR_AWARE_V2
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()    # legacy fallback (Win 7/8)
        except Exception:
            pass

print("[+] Python environment ready")


# ============================================
# OPTIONAL ADMIN ELEVATION (opt-in, Settings -> "Run as administrator")
# ============================================
# Some actions (HKLM startup entries, certain services, power plans) need
# Administrator. Rather than fail silently, the user can tick one Settings box
# and PC Workman re-launches itself elevated at startup (a single UAC prompt).
# Must run BEFORE the single-instance mutex and any tk.Tk(). Declining UAC is
# fine - the app just continues without admin. Never loops: an elevated process
# passes the IsUserAnAdmin() check and returns immediately.
def _maybe_elevate() -> None:
    if sys.platform != "win32":
        return
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            return                                   # already elevated
    except Exception:
        return
    # read the opt-in pref
    try:
        import json
        from utils.paths import APP_DIR
        _sf = os.path.join(APP_DIR, "settings", "app_settings.json")
        with open(_sf, encoding="utf-8") as _f:
            if not json.load(_f).get("run_as_admin", False):
                return
    except Exception:
        return
    exe = sys.executable
    # Microsoft Store / MSIX: the exe is a virtualized WindowsApps path; a
    # "runas" relaunch of it is unreliable and against Store guidance. Skip -
    # the app works fine without elevation there.
    if "windowsapps" in exe.lower():
        return
    try:
        if getattr(sys, "frozen", False):
            target, params = exe, " ".join(f'"{a}"' for a in sys.argv[1:])
        else:
            target = exe
            params = " ".join(f'"{a}"' for a in
                              [os.path.abspath(sys.argv[0])] + sys.argv[1:])
        rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", target,
                                                 params, None, 1)
        if rc > 32:                                  # elevated instance launched
            sys.exit(0)                              # quit the non-elevated one
    except Exception:
        pass                                         # UAC declined -> run as-is


# started by another copy of us (data import, "as administrator")? It ends first
from utils.win_tools import wait_for_previous
wait_for_previous(sys.argv)

_maybe_elevate()

print("[~] Loading core systems...")

# ============================================
# STARTUP LOG + FAILURE WINDOW
# ============================================
def log(msg: str, level: str = "INFO"):
    """Print log message with level prefix. ERROR lines are also remembered:
    if the UI still comes up they are shown once, instead of vanishing."""
    prefix = {
        "INFO": "[*]",
        "OK": "[+]",
        "WARN": "[!]",
        "ERROR": "[-]",
        "LOAD": "[~]"
    }.get(level, "[*]")
    print(f"{prefix} {msg}")
    if level == "ERROR":
        diag_console.note_problem(msg)


# Set while the splash is on screen, so a failure can take it down first
# (the splash is always-on-top and would cover the error window).
_splash_release = None
_splash_done = None


def _dismiss_splash(timeout: float = 3.0) -> None:
    try:
        if _splash_release is not None:
            _splash_release.set()
        if _splash_done is not None:
            _splash_done.wait(timeout)
    except Exception:
        pass


def _fatal(summary: str, exc: Optional[BaseException] = None) -> None:
    """Startup cannot continue: record it and tell the user in a window.
    Replaces the old 'Press Enter to exit' prompts, which need a console."""
    import traceback
    details = ""
    if exc is not None:
        details = "".join(traceback.format_exception(
            type(exc), exc, exc.__traceback__))
    print()
    print("=" * 50)
    print(f"  STARTUP FAILED - {summary}")
    print("=" * 50)
    if details:
        print(details)
    try:
        from utils.crash_log import log_event
        log_event("startup_failed", f"{summary}\n{details}".strip())
    except Exception:
        pass
    _dismiss_splash()
    diag_console.close_startup_window_now()   # the error window has the log
    try:
        from ui.startup_error import show_startup_error
        show_startup_error(summary, details, fatal=True)
    except Exception:
        pass


if sys.platform == 'win32':
    os.environ['PYTHONIOENCODING'] = 'utf-8'     # for child processes
if diag_console.MODE == "console":
    print("[i] Diagnostic console opened by --console. Closing this window "
          "closes PC Workman.")
elif diag_console.MODE == "startup":
    if diag_console.open_startup_window():
        print("[i] Diagnostic console (Settings). It closes by itself "
              "3 seconds after PC Workman is ready.")
    else:
        print("[!] Diagnostic console window could not open - "
              "everything is still in startup.log")

print("[+] Core systems loaded")

try:
    from utils.fonts import load
    _n = load()
    if _n:
        print(f"[+] Inter font loaded ({_n} files)")
    else:
        print("[~] Inter not found - using Segoe UI  (place Inter*.ttf in data/fonts/ to upgrade)")
except Exception:
    pass

# ============================================
# STARTUP SEQUENCE
# ============================================

def _handle_deep_links(mode_mgr) -> None:
    """
    Act on any pcworkman:// argument this process was launched with.

    Kept deliberately small and defensive: an unrecognised link is ignored in
    silence, a recognised one does exactly one thing. Nothing here can be
    reached without the user clicking a link, and nothing here performs an
    optimisation or touches a process.
    """
    try:
        from utils.deep_link import from_argv, guide_url
    except Exception:
        return
    try:
        intents = from_argv(sys.argv[1:])
    except Exception:
        return
    if not intents:
        return
    win = getattr(mode_mgr, "expanded_window", None)
    for it in intents:
        try:
            act = it.get("action")
            if act == "open" and win is not None:
                # the window maps link ids to its pages and marks the
                # sidebar (2026-11-21: "my_pc" opened an empty overlay)
                opener = getattr(win, "open_page_from_link", None) or getattr(win, "_switch_to_page", None)
                if callable(opener):
                    opener(it["page"])
            elif act == "guide":
                try:
                    from utils.i18n import get_lang
                    lang = "pl" if str(get_lang()).lower().startswith("pl") else "en"
                except Exception:
                    lang = "pl"
                url = guide_url(it["slug"], lang)
                if url:
                    import webbrowser
                    webbrowser.open(url)
            elif act == "ask" and win is not None:
                panel = getattr(win, "gpt_panel", None)
                entry = getattr(panel, "entry", None) if panel else None
                if entry is not None:
                    # Placed in the input for the user to send. Never sent for
                    # them: a web link must not be able to query their machine.
                    entry.delete(0, "end")
                    entry.insert(0, it["text"])
                    entry.focus_set()
        except Exception:
            continue


def run_demo():
    print()
    log("Starting PC Workman HCK...", "LOAD")
    print()

    # --- Step 0: Logo first ---
    # With no console, the logo is the only sign that the double-click worked.
    # It goes up before the heavy imports and stays until loading is finished
    # (release event), so there is no blank gap and no fixed extra wait.
    global _splash_release, _splash_done
    import threading
    try:
        from ui.splash_screen import show_splash
        _splash_release = threading.Event()
        _splash_done = threading.Event()

        def _run_splash():
            try:
                show_splash(duration=2.5, on_complete=_splash_done.set,
                            release=_splash_release)
            except Exception as e:
                print(f"[!] Splash screen failed: {e}")
            finally:
                _splash_done.set()

        threading.Thread(target=_run_splash, daemon=True,
                         name="splash").start()
    except Exception as e:
        log(f"Splash screen skipped: {e}", "WARN")

    # --- Step 0b: an import of exported data waiting from the last session ---
    # (Your profile > Load data, 2026-11-28). Before any database is opened.
    try:
        from core.data_import import apply_pending
        _imp = apply_pending()
        if _imp.get("applied"):
            log(f"Imported data applied: {_imp['applied']} files "
                f"(previous data kept in {_imp.get('backup')})", "OK")
        elif _imp.get("error"):
            log(f"Data import not applied: {_imp['error']}", "WARN")
    except Exception as e:
        log(f"Data import check skipped: {e}", "WARN")

    # --- Step 0c: the history files, before anything opens them ---
    try:
        from core import db_guard, safe_mode as _safe
        for _name, _what in db_guard.heal_at_start(full=_safe.active).items():
            log(f"{_name}: damaged, repaired ({_what})", "WARN")
    except Exception as e:
        print(f"[DB] check skipped: {e}")

    # --- Step 1: Load core imports ---
    log("Loading import_core...", "LOAD")
    try:
        from import_core import COMPONENTS, list_components, count_components
        log("import_core loaded", "OK")
    except Exception as e:
        log(f"FAILED to load import_core: {e}", "ERROR")
        _fatal("sum_core", e)
        return

    # --- Step 2: Load core modules (compact output) ---
    log("Loading core modules...", "LOAD")
    core_ok = True
    for module_name in ['core.monitor', 'core.logger', 'core.analyzer', 'core.scheduler']:
        try:
            __import__(module_name)
        except Exception as e:
            log(f"  {module_name} FAILED: {e}", "ERROR")
            core_ok = False
    if core_ok:
        log("Core modules loaded", "OK")

    # Self-test switch for testers and for us (2026-11-15). The two failure
    # windows cannot be reached on a healthy machine, and breaking the exe to
    # see them only shows PyInstaller's own dialog. Setting
    #   PCW_SELFTEST=problem   shows the "started with problems" window
    #   PCW_SELFTEST=fail      shows the "could not start" window
    # Unset (the normal case) does nothing.
    _selftest = os.environ.get("PCW_SELFTEST", "").strip().lower()
    if _selftest == "problem":
        log("core.selftest FAILED: forced by PCW_SELFTEST=problem", "ERROR")

    # Load additional core silently
    try:
        import core.process_classifier
        import core.process_data_manager
    except Exception:
        pass

    try:
        import core.app_activity_tracker
        import core.guardian
        core.guardian.enabled = True      # only the real program starts it
        from core.fan_control import recover_later as _fan_back
        _fan_back()                       # a fan left on our setting goes back to the board
        import core.hibernation_manager
        log("App Activity Tracker + Hibernation Manager loaded", "OK")
        from core.gpt_actions import settle_pending as _settle
        import threading as _sp_thr
        _sp_thr.Thread(target=_settle, daemon=True, name="gpt-actions-settle").start()
    except Exception as e:
        log(f"Hibernation modules skipped: {e}", "WARN")

    # --- Step 3: Load stats engine ---
    try:
        import hck_stats_engine.avg_calculator
        log("Stats engine (legacy) loaded", "OK")
    except Exception as e:
        log(f"Stats engine legacy FAILED: {e}", "ERROR")

    # --- Step 3b: Load Stats Engine v2 (SQLite long-term storage) ---
    stats_engine_v2_ready = False
    try:
        import hck_stats_engine
        from hck_stats_engine import db_manager, aggregator, process_aggregator, query_api, event_detector
        if db_manager.is_ready:
            stats_engine_v2_ready = True
            log("Stats Engine v2 (SQLite) loaded - DB ready", "OK")
        else:
            log("Stats Engine v2 loaded - DB NOT ready (will retry)", "WARN")
    except Exception as e:
        log(f"Stats Engine v2 FAILED: {e}", "ERROR")

    # --- Step 3c: ML Intent Classifier - background train / load ---
    try:
        from hck_gpt.intents.ml_classifier import ml_classifier
        ml_classifier.load_or_train(background=True)
        log("ML intent classifier: background train/load started", "OK")
    except Exception as e:
        log(f"ML classifier skipped: {e}", "WARN")

    # --- Step 3d: DeepMonitor persistent metrics store ---
    try:
        # Single always-on sensor producer - feeds live_sensors app-wide so the
        # overlay, Monitoring, hck_GPT and the snapshots below work without any
        # UI page being open (root-cause fix for "--" / "Collecting data…").
        from core.live_collector import live_collector as _collector
        _collector.start()
        log("Live sensor collector started (2s tick)", "OK")

        from hck_gpt.data.metrics_store import metrics_store as _dm_store
        _dm_store.start()
        log("DeepMonitor metrics store started (snapshot every 5 min)", "OK")

        # One history across PC Workman folders (2.0.0): copy the samples of
        # older folders (read-only) so time travel does not restart at zero
        # after moving to a new version folder. Background, never blocks start.
        def _import_history():
            try:
                from core.history_import import run_at_startup
                res = run_at_startup()
                added = sum(res.values())
                if added:
                    print(f"[DeepMonitor] history: {added} samples from {sum(1 for v in res.values() if v)} older folder(s)")
            except Exception as _e:
                print(f"[DeepMonitor] history import skipped: {_e}")
        import threading as _hi_thr
        _hi_thr.Thread(target=_import_history, daemon=True, name="DeepMonitorHistoryImport").start()

        # Always-on AUTO optimizations (RAM Flush watcher etc.) - driven by saved
        # prefs, runs whether or not the Optimization page is ever opened.
        from core.auto_optimizer import auto_optimizer as _auto_opt
        from core import safe_mode as _safe
        if _safe.active:
            import threading as _sm_thr
            _sm_thr.Thread(target=_safe.settle, daemon=True, name="safe-mode-settle").start()
            log("Safe mode: automatic actions are off", "WARN")
        else:
            _auto_opt.start()
            log("Auto-optimizer started (AUTO features run in background)", "OK")

        # Warm the hardware-identity cache while the splash is on screen:
        # the CIM scan takes seconds, so doing it now means the first
        # My PC -> Components open and hck_GPT hardware answers are instant.
        # (Data warm-up only - never pre-build widgets during the splash.)
        try:
            import threading as _warm_thr
            from import_core import COMPONENTS as _C

            def _warm_all():
                # Hardware identity (CIM scan, seconds).
                _det = _C.get("core.hardware_detector")
                if _det is not None:
                    try:
                        _det.ensure_data()
                    except Exception:
                        pass
                # Services/startup metrics (sc query is slow) so the first
                # Optimization / My PC open is instant, not a stall.
                try:
                    from ui.components.yourpc_page import warm_metrics_cache
                    warm_metrics_cache()
                except Exception:
                    pass

            _warm_thr.Thread(target=_warm_all, daemon=True,
                             name="splash-warmup").start()
            # Windows build / graphics driver changed since last time? ->
            # an event in Activity Memory with before/after (2026-11-21)
            try:
                from core.system_changes import start_background as _sys_chg
                _sys_chg()
                # what each startup program costs, Windows start time (admin)
                from core.boot_cost import start_background as _boot_cost
                _boot_cost()
                # scheduled health snapshots (Health report, 2026-11-28)
                from core.health_snapshots import start_background as _health_snaps
                _health_snaps()
            except Exception:
                pass
            log("Splash warm-up started (hardware + service/startup metrics)", "OK")
        except Exception:
            pass
    except Exception as e:
        log(f"DeepMonitor metrics store skipped: {e}", "WARN")

    # --- Step 4: Load UI modules ---
    log("Loading UI...", "LOAD")
    main_window_module: Optional[Any] = None
    main_window_expanded_module: Optional[Any] = None
    HAS_UI = False
    ui_import_error: Optional[BaseException] = None

    try:
        import ui
        import ui.windows.main_window as main_window_module
        import ui.windows.main_window_expanded as main_window_expanded_module
        HAS_UI = True
        log("UI modules loaded", "OK")
    except Exception as e:
        ui_import_error = e
        log(f"UI modules FAILED: {e}", "ERROR")
        import traceback
        traceback.print_exc()

    print()
    log(f"Components: {count_components()} registered", "INFO")

    # --- Step 5: Get components ---
    scheduler = COMPONENTS.get('core.scheduler')
    logger = COMPONENTS.get('core.logger')
    monitor = COMPONENTS.get('core.monitor')
    data_manager = COMPONENTS.get('core.process_data_manager')

    # Start background data collection (keeps process_iter off GUI thread)
    if monitor and hasattr(monitor, 'start_background_collection'):
        monitor.start_background_collection(interval=1.0)
        log("Monitor background collection started", "OK")

    # Start App Activity Tracker (foreground window polling for hibernation)
    try:
        tracker = COMPONENTS.get("core.app_activity_tracker")
        if tracker:
            tracker.start()
            log("App Activity Tracker started", "OK")
    except Exception as e:
        log(f"App Activity Tracker start failed: {e}", "WARN")

    # --- Step 6: Start scheduler ---   
    if scheduler:
        try:
            scheduler.start_loop()
            log("Scheduler started", "OK")
        except Exception as e:
            log(f"Scheduler FAILED: {e}", "ERROR")
            scheduler = None

    # --- Step 7: Launch UI ---
    if HAS_UI and main_window_module is not None and main_window_expanded_module is not None:
        log("Launching UI...", "LOAD")

        import threading

        # Mode manager
        class ModeManager:
            def __init__(self):
                self.expanded_window: Optional[Any] = None
                self.minimal_window: Optional[Any] = None
                self.current_mode: Optional[str] = None
                self.quit_flag = False

            def switch_to_minimal(self):
                if self.expanded_window:
                    try:
                        self.expanded_window.root.withdraw()
                    except Exception:
                        pass
                if self.minimal_window is None:
                    # Pass the Expanded root as master so Minimal is a Toplevel of
                    # the single app root - never a second tk.Tk() (that crashed
                    # Expanded <-> Minimal switching).
                    self.minimal_window = main_window_module.MainWindow(
                        switch_to_expanded_callback=self.switch_to_expanded,
                        master=(self.expanded_window.root if self.expanded_window else None),
                        expanded_app=self.expanded_window,
                    )
                else:
                    try:
                        self.minimal_window.root.deiconify()
                        self.minimal_window.root.lift()
                        if not self.minimal_window._running:
                            self.minimal_window._running = True
                            self.minimal_window._update_loop()
                            self.minimal_window._tray_thread = threading.Thread(
                                target=self.minimal_window._tray_update_loop, daemon=True
                            )
                            self.minimal_window._tray_thread.start()
                    except Exception as e:
                        log(f"switch_to_minimal re-show failed: {e}", "WARN")
                self.current_mode = "minimal"

            def switch_to_expanded(self):
                if self.minimal_window:
                    try:
                        self.minimal_window.root.withdraw()
                    except Exception as e:
                        log(f"switch_to_expanded: minimal withdraw failed: {e}", "WARN")
                if self.expanded_window:
                    try:
                        # restore_window() re-applies the tracked window state -
                        # plain deiconify() can come back 'zoomed' on Windows
                        # after a maximize round-trip.
                        if hasattr(self.expanded_window, "restore_window"):
                            self.expanded_window.restore_window()
                        else:
                            self.expanded_window.root.deiconify()
                            self.expanded_window.root.lift()
                            self.expanded_window.root.focus_force()
                    except Exception as e:
                        log(f"switch_to_expanded failed: {e}", "ERROR")
                self.current_mode = "expanded"

            def show_current(self):
                """The window the user was in, in front."""
                w = self.minimal_window if self.current_mode == "minimal" else None
                if w is None:
                    self.expanded_window.restore_window()
                    return
                w.root.deiconify()
                w.root.lift()
                w.root.focus_force()

            def show_from_thread(self):
                """Asked by a second start, on its own thread. Returns once the
                window is there; a window that hangs does not answer."""
                from ui import bg as _bg
                shown = threading.Event()

                def _do():
                    self.show_current()
                    shown.set()
                _bg.post(_do)
                if not shown.wait(2.5):
                    raise TimeoutError("the window did not answer")

            def quit_application(self):
                self.quit_flag = True
                if self.expanded_window:
                    try:
                        self.expanded_window._running = False
                        if self.expanded_window.tray_manager:
                            self.expanded_window.tray_manager.stop()
                        self.expanded_window.root.quit()
                    except Exception:
                        pass
                if self.minimal_window:
                    try:
                        self.minimal_window._running = False
                        if hasattr(self.minimal_window, 'tray_manager') and self.minimal_window.tray_manager:
                            self.minimal_window.tray_manager.stop()
                        self.minimal_window.root.quit()
                    except Exception:
                        pass

        # Loading is finished: let the logo fade out, then build the window.
        # (The splash has its own Tk interpreter on its own thread; the main
        # window is created only after that one is gone, as before.)
        _dismiss_splash(timeout=10.0)
        log("Splash screen done", "OK")

        # Create mode manager and start UI
        mode_mgr = ModeManager()

        try:
            if _selftest == "fail":
                raise RuntimeError("forced by PCW_SELFTEST=fail")
            mode_mgr.expanded_window = main_window_expanded_module.ExpandedMainWindow(
                data_manager=data_manager,
                monitor=monitor,
                switch_to_minimal_callback=mode_mgr.switch_to_minimal,
                quit_callback=mode_mgr.quit_application
            )
            mode_mgr.current_mode = "expanded"

            # First launch of a new version: autostart on (2.0.0, D1), told
            # in its own toast. Otherwise the welcome toast, 1.8 s after the UI.
            _auto = "skip"
            try:
                from core.autostart import check_new_version
                _auto = check_new_version()
            except Exception as _e:
                print(f"[Autostart] check failed: {_e}")
            # 2.0.0 (2026-12-11): the first launch of a new install, and the
            # first one after the update to 2.0.0, open the welcome window
            # instead of the toasts. It carries the autostart switch too.
            _welcome = False
            try:
                from ui.components import welcome_window as _ww
                _welcome = _ww.should_show()
            except Exception as _e:
                print(f"[Welcome] check failed: {_e}")
            try:
                _ew = mode_mgr.expanded_window
                if _welcome:
                    _cb = {
                        "on_updates": lambda: _ew._handle_sidebar_navigation("first_setup"),
                        "on_report_bug": lambda: _ew._handle_sidebar_navigation("hck_labs"),
                        "on_ask_gpt": lambda: _ew.gpt_panel.open() if getattr(_ew, "gpt_panel", None) else None,
                    }
                    # The first snapshot waits until the window closes, so its
                    # switch decides before anything is sent (core/telemetry.py).
                    try:
                        from core import telemetry as _tel
                        _tel.hold_for_welcome()
                    except Exception:
                        _tel = None

                    def _open_welcome():
                        try:
                            _ww.open_welcome(_ew.root, **_cb)
                        except Exception as _e:
                            print(f"[Welcome] open failed: {_e}")
                            if _tel is not None:
                                _tel.welcome_closed()
                    _ew.root.after(1200, _open_welcome)
                else:
                    from ui.components import system_toast as _st
                    if _auto in ("enabled", "ask"):
                        _st.show_autostart_toast(_ew.root, _auto, delay_ms=1800)
                    else:
                        _st.show_welcome_toast(_ew.root, delay_ms=1800)
            except Exception:
                pass

            # Gaming launch watcher (subtle 2s notifications per game)
            try:
                from ui.components.gaming_toast import gaming_watcher
                from hck_gpt.memory.proactive_monitor import proactive_monitor
                from utils.i18n import get_lang as _gl
                gaming_watcher.register_game_observer(
                    proactive_monitor.on_game_event)
            except Exception:
                pass
            try:
                # every game into the history, light ones too (2026-11-20)
                from ui.components.gaming_toast import gaming_watcher
                from hck_stats_engine.game_sessions import game_session_recorder
                from utils.i18n import get_lang as _gl
                gaming_watcher.register_game_observer(
                    game_session_recorder.on_game_event)
            except Exception:
                pass
            try:
                # what held the game back: card, processor, memory (2026-12-12)
                from ui.components.gaming_toast import gaming_watcher
                from core.game_verdict import watch as _gv
                gaming_watcher.register_game_observer(_gv.on_game_event)
            except Exception:
                pass
            try:
                # per-game profiles: overlay layout + TURBO (2026-11-21)
                from ui.components.gaming_toast import gaming_watcher
                from core.game_profiles import runner as _gp_runner
                _gp_runner._root_getter = lambda: mode_mgr.expanded_window.root
                from core import safe_mode as _safe
                if not _safe.active:
                    gaming_watcher.register_game_observer(_gp_runner.on_game_event)
            except Exception:
                pass
            try:
                from ui.components.gaming_toast import gaming_watcher
                from utils.i18n import get_lang as _gl
                gaming_watcher.start(mode_mgr.expanded_window.root, lang=_gl())
            except Exception:
                pass

            # Telemetry: a no-op unless Network Access + Telemetry are ON in
            # Settings. 2.0.0: one hardware report shortly after start, at most
            # once a day; the hourly heartbeat and the exit report of 1.8.7-1.9.x
            # are gone (core/telemetry.py). Off-thread, so it never touches startup.
            try:
                from core.telemetry import start_reporting as _t_start
                _t_start(APP_VERSION)
                log("Telemetry: one hardware report a day at most", "OK")
            except Exception as _te:
                log(f"Telemetry skipped: {_te}", "WARN")

            log("UI ready", "OK")
            print()
            print("-" * 40)
            print("  All systems GO - Starting PC Workman")
            print("-" * 40)

            try:
                _root = mode_mgr.expanded_window.root
                _root.update_idletasks()                 # force a first paint
                # pcworkman:// deep links arrive as a command-line argument.
                # Dispatched after the window is painted, never before, and
                # only for intents utils/deep_link.py recognised. A link can
                # open a page or hand a question to the chat; it can never
                # run an action on its own.
                _root.after(900, lambda: _handle_deep_links(mode_mgr))

                # Settings > "Show diagnostic console at startup": the window
                # counts down 3 s once the main window is painted. Scheduled
                # from inside the event loop, so a startup that fails before
                # this point never starts the countdown.
                if diag_console.MODE == "startup":
                    print("[+] PC Workman is ready")
                    _root.after(300, diag_console.release_startup_console)

                # The app is up, but something failed on the way (a core
                # module, the stats engine, the scheduler). The console used
                # to be the only place that said so, and nobody read it. Say
                # it once, in a window, after the UI has painted.
                _startup_problems = diag_console.problems()
                if _startup_problems:
                    def _show_startup_problems():
                        try:
                            from ui.startup_error import show_startup_error
                            show_startup_error(
                                "\n".join(_startup_problems[:8]),
                                parent=_root, fatal=False)
                        except Exception:
                            pass
                    _root.after(1500, _show_startup_problems)
            except Exception:
                pass

            # A start that lives for 30 s was a good one (core/safe_mode.py);
            # the history gets its check and daily copy (core/db_guard.py)
            try:
                from core import db_guard, safe_mode as _safe
                _root = mode_mgr.expanded_window.root
                _root.after(_safe.HEALTHY_S * 1000, _safe.healthy)
                if _safe.active:
                    _safe.banner(_root, mode_mgr.quit_application)
                db_guard.start_background()
                from utils.i18n import get_lang as _gl2
                # "Allow as administrator" (ui/components/admin_button.py)
                from ui.components import admin_button as _adm
                _adm.set_close(mode_mgr.quit_application)
                # another start only brings this window forward (utils/one_copy.py)
                from utils.one_copy import listen as _listen
                _listen(lambda: mode_mgr.show_from_thread())
                _adm.arrive(_root, mode_mgr.expanded_window._handle_sidebar_navigation, sys.argv)
                _note = db_guard.sentence(_gl2())
                if _note:
                    from ui.components.system_toast import show_note_toast
                    show_note_toast(_root, "PC Workman", _note, delay_ms=4000)
                # Windows started after a sudden shutdown: say it once, when
                # the start is over (core/shutdown_story.py)
                if not _safe.active:
                    def _look_back():
                        from core import shutdown_story as _story
                        from ui import bg as _bg
                        from ui.components.system_toast import show_shutdown_toast
                        _bg.run(_root, _story.fresh, lambda s: s and show_shutdown_toast(_root, s))
                    _root.after(45000, _look_back)
            except Exception as _e:
                print(f"[Safe mode] {_e}")

            # Run the UI mainloop
            mode_mgr.expanded_window.run()
            try:
                from core.safe_mode import healthy as _healthy
                _healthy()                       # closed by the user: a good start
            except Exception:
                pass

        except Exception as e:
            log(f"UI FAILED: {e}", "ERROR")
            # The half-built main window must go before the error window can
            # own the screen (two Tk roots at once is what crashed mode
            # switching in the past).
            try:
                if mode_mgr.expanded_window is not None:
                    mode_mgr.expanded_window.root.destroy()
            except Exception:
                pass
            _fatal("sum_window", e)
    else:
        log("UI not available", "WARN")
        _fatal("sum_ui", ui_import_error)

    # Graceful stop
    if scheduler:
        try:
            scheduler.stop()
        except Exception:
            pass

    # Flush Stats Engine v2 on shutdown
    try:
        from hck_stats_engine.aggregator import aggregator as _agg
        _agg.flush_on_shutdown()
    except Exception:
        pass 

    try:
        from hck_stats_engine.events import event_detector as _evt
        _evt.log_custom_event('shutdown', 'info', 'PC Workman shutdown')
    except Exception:
        pass

    try:
        from hck_stats_engine.db_manager import db_manager as _db
        _db.close()
    except Exception:
        pass


if __name__ == "__main__":
    from utils.one_copy import start as _one_copy
    _mutex = _one_copy()
    if _mutex is None:
        print("[!] PC Workman is already running - bringing existing window to front.")
        sys.exit(0)
    # logs that only grow are cut back before anything writes to them
    try:
        from utils.log_trim import trim_folder as _trim
        from utils.paths import log_dir as _logs
        _trim(_logs())
    except Exception:
        pass
    # Three failed starts in a row: this one comes up with less
    try:
        from core.safe_mode import begin as _count_start
        if _count_start():
            print("[!] Safe mode: the last three starts failed")
    except Exception:
        pass
    # "Delete my data" asked on the profile page: done now, with the lock
    # held and before anything opens the database (core/data_wipe.py)
    try:
        from core.data_wipe import run_if_requested as _wipe
        _w = _wipe()
        if _w:
            print(f"[+] Your data was deleted: {_w['removed']} files ({_w['failed']} could not be)")
    except Exception:
        pass
    try:
        run_demo()
    except Exception as _e:
        # Anything run_demo did not expect. Without a console this would be
        # a program that silently disappears.
        _fatal("sum_unexpected", _e)
        sys.exit(1)
