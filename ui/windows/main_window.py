# ui/windows/main_window.py
"""The Minimal window: a small PC Workman in the corner of the screen.

Redesigned 2026-11-28 as one screen in the look of the full window
(ui/windows/minimal_dashboard.py). Gone with the old design: a sidebar of
pages that were empty or out of date (Day Stats and All Stats filled only
while this window was open, About said v1.0.7, AI said "coming in next
releases"), an Optimization page whose buttons did nothing, a "Your PC" page
with temperatures made up from the load, and a second tray icon next to the
full window's. Settings and every page now open in the full window.
"""

import threading
import time
import tkinter as tk

from utils.cpu_sampler import percent as _cpu_pct  # own CPU window (utils/cpu_sampler.py)
from utils.fonts import UI as _BODY

try:
    import psutil
except ImportError:
    psutil = None

try:
    from hck_gpt.panel import HCKGPTPanel
except ImportError:
    HCKGPTPanel = None

from ui.theme import THEME
from ui.windows.minimal_dashboard import MinimalDashboard, BG, group_processes

try:
    from ui.system_tray import SystemTrayManager, ToastNotification
except ImportError:
    SystemTrayManager = None
    ToastNotification = None

from import_core import COMPONENTS

try:
    from utils.i18n import t as _t
except Exception:                                    # pragma: no cover
    def _t(key, default=None, **kw):
        return default or key


def clamp(v, a=0, b=100):
    return max(a, min(b, v))


class MainWindow:
    def __init__(self, switch_to_expanded_callback=None, master=None, expanded_app=None):
        self.switch_to_expanded_callback = switch_to_expanded_callback
        # the full window, to open its pages from here (None when started alone)
        self.expanded_app = expanded_app

        # SINGLE-ROOT RULE: the Minimal window is a Toplevel of the one app root
        # (the Expanded window's tk.Tk()). A second tk.Tk() spins up a second Tcl
        # interpreter - that is exactly what crashed Expanded <-> Minimal switching.
        self.root = tk.Toplevel(master) if master is not None else tk.Tk()
        if master is None:
            try:
                from utils.app_icon import apply as _apply_icon
                _apply_icon(self.root)
            except Exception:
                pass
        if master is None:
            # standalone: pump the calls queued from worker threads (ui/bg.py)
            from ui import bg as _bg_ui
            _bg_ui.install(self.root)
        try:
            from utils.app_version import APP_VERSION as _av
        except ImportError:
            _av = "?"
        self.root.title(f"PC Workman – HCK_Labs v{_av}")
        self.root.configure(bg=BG)

        self.window_width = THEME['win_width']
        self.window_height = THEME['win_height']
        self.root.resizable(False, False)

        self.logger = COMPONENTS.get('core.logger')
        self.monitor = COMPONENTS.get('core.monitor')
        self.classifier = COMPONENTS.get('core.process_classifier')

        self.is_minimized_to_tray = False
        self._ram_total_gb = None
        self._last_procs = 0.0

        # One tray icon for the program: the full window's. Started alone,
        # this window keeps its own.
        self.tray_manager = None
        if getattr(expanded_app, "tray_manager", None) is None:
            self._init_system_tray()

        self._position_window()
        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self._minimize_to_tray)

        self._running = True
        self._update_loop()
        self._tray_thread = threading.Thread(target=self._tray_update_loop, daemon=True)
        self._tray_thread.start()

    # ── window ────────────────────────────────────────────────────────────
    def _init_system_tray(self):
        if SystemTrayManager is None:
            return
        try:
            # pystray calls these on its own thread: they only queue the work
            from ui import bg as _bg_ui
            self.tray_manager = SystemTrayManager(
                main_window_callback=lambda: _bg_ui.post(self._restore_from_tray),
                stats_callback=lambda: _bg_ui.post(self._restore_from_tray),
                quit_callback=lambda: _bg_ui.post(self._quit_application)
            )
            self.tray_manager.start()
        except Exception as e:
            print(f"[SystemTray] Failed to initialize: {e}")
            self.tray_manager = None

    def _tray(self):
        return self.tray_manager or getattr(self.expanded_app, "tray_manager", None)

    def _position_window(self):
        """Bottom-right corner, above the taskbar."""
        self.root.update_idletasks()
        x = self.root.winfo_screenwidth() - self.window_width - 20
        y = self.root.winfo_screenheight() - self.window_height - 80
        self.root.geometry(f"{self.window_width}x{self.window_height}+{x}+{y}")

    def _minimize_to_tray(self):
        tray = self._tray()
        if tray and tray.is_running():
            self.root.withdraw()
            self.is_minimized_to_tray = True
            if ToastNotification is not None:
                ToastNotification.show("PC Workman - HCK Labs",
                                       _t("minimal.toast_bg", default="Still working in the background."))
        else:
            self._quit_application()

    def _restore_from_tray(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()
        self.is_minimized_to_tray = False

    def _quit_application(self):
        self._running = False
        if self.tray_manager:
            try:
                self.tray_manager.stop()
            except Exception:
                pass
        try:
            self.root.quit()
            self.root.destroy()
        except Exception:
            pass

    # ── layout ────────────────────────────────────────────────────────────
    def _build_ui(self):
        self.content = tk.Frame(self.root, bg=BG)
        self.content.place(x=0, y=0, width=self.window_width, height=self.window_height)
        self.page = tk.Frame(self.content, bg=BG)
        self.page.place(x=0, y=0, relwidth=1, relheight=1)
        self.dashboard = MinimalDashboard(self.page, go=self.open_in_full,
                                          on_process_click=self._show_process_info_click)

        self.gpt = None
        if HCKGPTPanel:
            try:
                self.gpt = HCKGPTPanel(parent=self.content, width=self.window_width - 4)
            except Exception as e:
                print(f"[WARNING] Failed to initialize GPT Panel: {e}")
        self._build_corner_controls()

    def _build_corner_controls(self):
        """Settings and "Expand", top right, above everything."""
        acc = THEME.get("accent", "#00D9FF")
        bar = tk.Frame(self.root, bg=BG)
        bar.place(relx=1.0, y=8, x=-10, anchor="ne")
        self._corner_button(bar, "⚙", "#8d97a8", lambda: self.open_in_full("settings"), pad=7).pack(side="left",
                                                                                                    padx=(0, 6))
        self._corner_button(bar, "⤢  " + _t("minimal.expand", default="Full window"), acc,
                            self._switch_to_expanded, pad=11).pack(side="left")
        self.expand_control = bar
        bar.lift()

    @staticmethod
    def _corner_button(parent, text, color, cmd, pad=11):
        base, hover = "#10151e", "#1c2636"
        box = tk.Frame(parent, bg=base, cursor="hand2", highlightthickness=1, highlightbackground=color)
        lbl = tk.Label(box, text=text, font=(_BODY, 8, "bold"), bg=base, fg=color, padx=pad, pady=4)
        lbl.pack()

        def _hover(on):
            box.config(bg=hover if on else base)
            lbl.config(bg=hover if on else base, fg="#ffffff" if on else color)

        for w in (box, lbl):
            w.bind("<Enter>", lambda e=None: _hover(True))
            w.bind("<Leave>", lambda e=None: _hover(False))
            w.bind("<Button-1>", lambda e=None: cmd())
        return box

    # ── the full window ───────────────────────────────────────────────────
    def open_in_full(self, target: str) -> None:
        """Show the full window on a page: 'activity_cpu' (a component's
        history), 'settings', or any page a pcworkman:// link can name."""
        self._switch_to_expanded()
        app = self.expanded_app
        if app is None:
            return

        def _open():
            try:
                if target.startswith("activity_") and target != "activity_hardware":
                    app.open_activity_memory(target.split("_", 1)[1])
                elif target == "settings":
                    app._show_overlay("settings")
                else:
                    app.open_page_from_link(target)
            except Exception as e:
                print(f"[MinimalMode] open {target}: {e}")
        try:
            app.root.after(80, _open)
        except Exception:
            _open()

    def _switch_to_expanded(self):
        if self.switch_to_expanded_callback:
            self.switch_to_expanded_callback()

    # ── data ──────────────────────────────────────────────────────────────
    def _get_live_sample(self):
        try:
            if self.logger and hasattr(self.logger, "get_last_n_samples"):
                last = self.logger.get_last_n_samples(1)
                if last:
                    return last[-1]
            if self.monitor and hasattr(self.monitor, "read_snapshot"):
                return self.monitor.read_snapshot()
        except Exception:
            pass
        if psutil is not None:
            try:
                return {"timestamp": time.time(), "cpu_percent": _cpu_pct("main_window"),
                        "ram_percent": psutil.virtual_memory().percent, "gpu_percent": 0.0}
            except Exception:
                pass
        return None

    def _sensors(self) -> dict:
        try:
            from hck_gpt.data.live_sensors import snapshot
            return snapshot() or {}
        except Exception:
            return {}

    def _processes(self) -> list:
        try:
            if self.monitor and hasattr(self.monitor, "top_processes"):
                return self.monitor.top_processes(60, by="cpu+ram") or []
        except Exception:
            pass
        procs = []
        if psutil is not None:
            for p in psutil.process_iter(['name', 'cpu_percent', 'memory_info']):
                try:
                    mem = p.info.get("memory_info")
                    procs.append({"pid": p.pid, "name": p.info.get("name") or "unknown",
                                  "cpu_percent": p.info.get("cpu_percent") or 0.0,
                                  "ram_MB": (mem.rss / 1048576) if mem else 0.0})
                except Exception:
                    continue
            procs.sort(key=lambda r: r["cpu_percent"] + r["ram_MB"] / 1000.0, reverse=True)
        return procs

    def split_processes(self, procs: list) -> tuple:
        """(programs, system) with display names, in the order given."""
        apps, system = [], []
        for proc in procs:
            name = proc.get("name", "unknown")
            p = dict(proc)
            kind = "program"
            if self.classifier:
                try:
                    cls = self.classifier.classify_process(name)
                    p["display_name"] = cls.get("display_name", name)
                    kind = cls.get("type", "unknown")
                except Exception:
                    pass
            elif any(k in name.lower() for k in ("system", "svchost", "explorer", "dwm")):
                kind = "system"
            if name.lower().removesuffix(".exe") in ("memcompression", "registry", "msmpeng", "wmiprvse"):
                kind = "system"               # Windows' own, whatever the classifier says
            if name.lower() in ("system idle process", "idle"):
                continue                      # "100%" of nothing: not something that takes
            (system if kind == "system" else apps).append(p)
        return group_processes(apps), group_processes(system)

    def _show_process_info_click(self, event, process_name):
        from ui.components.process_ref import _Card
        x, y = (event.x_root, event.y_root) if event is not None else self.root.winfo_pointerxy()
        _Card.show(self.root, process_name, x, y)

    def _update_loop(self):
        """Once a second: the cards; every 3 seconds: the processes."""
        def tick():
            if not self._running:
                return
            try:
                if self.root.winfo_viewable():
                    sample = self._get_live_sample()
                    if sample:
                        if self._ram_total_gb is None and psutil is not None:
                            self._ram_total_gb = psutil.virtual_memory().total / 1073741824
                        self.dashboard.update(sample, self._sensors(), self._ram_total_gb)
                    now = time.time()
                    if now - self._last_procs >= 3.0:
                        self._last_procs = now
                        apps, system = self.split_processes(self._processes())
                        self.dashboard.set_processes(apps, system)
            except Exception as e:
                print(f"[MinimalMode] update: {e}")
            if self._running:
                self.root.after(1000, tick)
        self.root.after(100, tick)

    def _tray_update_loop(self):
        """Only this window's own tray icon (started alone); the full
        window updates its icon itself."""
        while self._running and self.tray_manager:
            try:
                if self.tray_manager.is_running():
                    sample = self._get_live_sample()
                    if sample:
                        self.tray_manager.update_stats(sample.get('cpu_percent', 0), sample.get('ram_percent', 0))
            except Exception as e:
                print(f"[TrayUpdate] Error: {e}")
            time.sleep(2.0)

    def run(self):
        try:
            self.root.mainloop()
        finally:
            self._running = False
            self._quit_application()
