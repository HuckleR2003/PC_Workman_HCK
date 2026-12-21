"""
MY PC - Hardware & Health
"""

from utils.cpu_sampler import percent as _cpu_pct  # own CPU window (utils/cpu_sampler.py)
from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
import os
import json
import time
from utils.win_tools import win_tool

# i18n - graceful fallback if utils not on path
try:
    from utils.i18n import t as _t
except ImportError:
    def _t(key: str, **kwargs) -> str:
        # bare fallback: return last segment of key
        base = key.split(".")[-1].replace("_", " ").upper()
        return base.format(**kwargs) if kwargs else base

# ── Typography ────────────────────────────────────────────────────────────────
# Inter (loaded at startup via utils.fonts.load) -> falls back to Segoe UI.
# Segoe UI Semibold used for all headings.
try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except Exception:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR   # section / card headings
_BODY = _UIF                  # body text  (Inter or Segoe UI)
_MONO = _MONOF                # numbers / values (Consolas)

try:
    import psutil
except ImportError:
    psutil = None

try:
    from ui.components.pro_info_table import ProInfoTable
except ImportError:
    ProInfoTable = None

try:
    from hck_gpt.data import live_sensors as _live_sensors
except ImportError:
    _live_sensors = None


class InfoTooltip:
    def __init__(self, widget, lines):
        self.widget = widget
        self.lines = lines
        self.tip = None
        widget.bind("<Enter>", self.show)
        widget.bind("<Leave>", self.hide)

    def show(self, e=None):
        if self.tip:
            return
        x = self.widget.winfo_rootx() + self.widget.winfo_width() + 3
        y = self.widget.winfo_rooty()
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        self.tip.attributes("-topmost", True)
        frame = tk.Frame(self.tip, bg="#1a1a2e", bd=1, relief="solid")
        frame.pack()
        for line in self.lines:
            tk.Label(frame, text=line, font=(_BODY, 7), bg="#1a1a2e",
                    fg="#e0e0e0", padx=6, pady=1).pack(anchor="w")

    def hide(self, e=None):
        if self.tip:
            self.tip.destroy()
            self.tip = None


def _hover_tip(widget, lines, delay_ms: int = 700):
    """The explanation that sat behind an "i" button, shown when the cursor
    rests on the control itself. Bound with add="+", so the control keeps
    its own hover colours."""
    if isinstance(lines, str):
        lines = [lines]
    state = {"tip": None, "after": None}

    def _show():
        state["after"] = None
        if state["tip"] is not None:
            return
        try:
            x = widget.winfo_rootx() + 12
            y = widget.winfo_rooty() + widget.winfo_height() + 4
            tip = tk.Toplevel(widget)
            tip.wm_overrideredirect(True)
            tip.attributes("-topmost", True)
            tip.wm_geometry(f"+{x}+{y}")
            f = tk.Frame(tip, bg="#1a1a2e", bd=1, relief="solid")
            f.pack()
            for line in lines:
                tk.Label(f, text=line, font=(_BODY, 8), bg="#1a1a2e", fg="#e0e0e0",
                         padx=8, pady=1, justify="left", wraplength=340).pack(anchor="w")
            state["tip"] = tip
        except Exception:
            pass

    def _enter(e=None):
        if state["after"] is None and state["tip"] is None:
            state["after"] = widget.after(delay_ms, _show)

    def _leave(e=None):
        if state["after"] is not None:
            try:
                widget.after_cancel(state["after"])
            except Exception:
                pass
            state["after"] = None
        if state["tip"] is not None:
            try:
                state["tip"].destroy()
            except Exception:
                pass
            state["tip"] = None
    widget.bind("<Enter>", _enter, add="+")
    widget.bind("<Leave>", _leave, add="+")
    widget.bind("<Button-1>", _leave, add="+")


def build_yourpc_page(self, parent):
    _APP_REF["app"] = self
    main = tk.Frame(parent, bg="#0a0e14")
    main.pack(fill="both", expand=True)

    self.yourpc_tabs = {}
    self.yourpc_active_tab = None
    self.yourpc_content_frame = None
    self.yourpc_tab_frames = {}

    nav_bar = tk.Frame(main, bg="#0f1117", height=30)
    nav_bar.pack(fill="x")
    nav_bar.pack_propagate(False)

    # Page title - left edge, bold modern
    # the title is a way home: from Stability Tests or the overlay
    # configurator it opens the central tab (2026-11-20)
    _title = tk.Label(nav_bar, text=_t("my_pc.page_title"), font=(_BODY, 8, "bold"),
                      bg="#0f1117", fg="#3b82f6", padx=10, cursor="hand2")
    _title.pack(side="left", fill="y")
    _title.bind("<Button-1>", lambda e=None, m=main: _show_tab(self, "central", m))
    _title.bind("<Enter>", lambda e=None: _title.config(fg="#93c5fd"))
    _title.bind("<Leave>", lambda e=None: _title.config(fg="#3b82f6"))
    tk.Frame(nav_bar, bg="#1f2937", width=1).pack(side="left", fill="y", pady=5)

    tabs_frame = tk.Frame(nav_bar, bg="#0f1117")
    tabs_frame.pack(side="left", fill="y")

    for text, tab_id in [
        (_t("my_pc.central_title"),    "central"),
        (_t("my_pc.efficiency_title"), "efficiency"),
        (_t("my_pc.health_title"),     "health"),
        (_t("my_pc.components_title"), "components"),
        (_t("my_pc.startup_title"),    "startup"),
        (_t("my_pc.map_title"),        "map"),
    ]:
        _create_tab(self, tabs_frame, text, tab_id, main)

    self.yourpc_content_frame = tk.Frame(main, bg="#0a0e14")
    self.yourpc_content_frame.pack(fill="both", expand=True)

    # Every build owns its tabs and content frame. "Live graphs" builds a
    # second My PC page next to the kept-alive one; when it closed, the
    # shared self.yourpc_* names pointed at destroyed widgets and every tab
    # click in the kept page died in a TclError (fifth long test, 38 times).
    main._ypc_state = {"tabs": self.yourpc_tabs, "frames": self.yourpc_tab_frames,
                       "content": self.yourpc_content_frame, "active": None}
    mains = [m for m in getattr(self, "_ypc_mains", []) if _alive(m)]
    mains.append(main)
    self._ypc_mains = mains
    self._ypc_main = main

    # Sidebar deep-link (e.g. My PC -> Components) - set by
    # _handle_sidebar_navigation, consumed once, defaults to central.
    _initial = getattr(self, "_yourpc_initial_tab", None) or "central"
    if _initial not in self.yourpc_tabs:
        _initial = "central"
    try:
        self._yourpc_initial_tab = None
    except Exception:
        pass
    _show_tab(self, _initial)


def _alive(w):
    try:
        return w is not None and bool(w.winfo_exists())
    except Exception:
        return False


def _ypc_use(self, main=None):
    """Point self.yourpc_* at one My PC build: the one given, else the
    current one while it lives, else the newest one still alive. Returns
    False when no My PC page exists at all."""
    cur = getattr(self, "_ypc_main", None)
    if main is None or not _alive(main):
        main = cur if _alive(cur) else None
    if main is None:
        alive = [m for m in getattr(self, "_ypc_mains", []) if _alive(m)]
        self._ypc_mains = alive
        main = alive[-1] if alive else None
    if main is None or not hasattr(main, "_ypc_state"):
        return False
    if cur is not main:
        if cur is not None and hasattr(cur, "_ypc_state"):
            cur._ypc_state["active"] = getattr(self, "yourpc_active_tab", None)
        st = main._ypc_state
        self.yourpc_tabs = st["tabs"]
        self.yourpc_tab_frames = st["frames"]
        self.yourpc_content_frame = st["content"]
        self.yourpc_active_tab = st["active"]
        self._ypc_main = main
    return _alive(self.yourpc_content_frame)


def use_page_in(self, container):
    """Make the My PC build inside `container` (an overlay frame) current."""
    stack = [container]
    while stack:
        w = stack.pop()
        if hasattr(w, "_ypc_state"):
            return _ypc_use(self, w)
        try:
            stack.extend(w.winfo_children())
        except Exception:
            pass
    return False


def _ypc_owner(widget):
    while widget is not None:
        if hasattr(widget, "_ypc_state"):
            return widget
        widget = getattr(widget, "master", None)
    return None


def _create_tab(self, parent, text, tab_id, main=None):
    tab = tk.Label(parent, text=text.upper(), font=(_BODY, 7, "bold"),
                   bg="#0f1117", fg="#8d97a8", padx=10, pady=4, cursor="hand2")
    tab.pack(side="left")
    self.yourpc_tabs[tab_id] = tab

    tab.bind("<Button-1>", lambda e=None: _show_tab(self, tab_id, main))
    tab.bind("<Enter>", lambda e=None: tab.config(fg="#e5e7eb", bg="#1a1f2e") if self.yourpc_active_tab != tab_id else None)
    tab.bind("<Leave>", lambda e=None: tab.config(fg="#8d97a8", bg="#0f1117") if self.yourpc_active_tab != tab_id else None)


# Tabs kept alive after the first build (Phase 2, 2026-07-18): the heavy
# ones - central (~160 ms of widgets), map (~415 ms), components. Cheap or
# staleness-prone tabs (health, efficiency, startup) rebuild as before, so
# e.g. the startup list is always fresh after edits in Startup Manager.
_KEEPALIVE_TABS = frozenset({"central", "components", "map"})


def _rebind_tab_wheel(host):
    """Re-attach the global mouse-wheel to a kept tab's scroll canvas.
    bind_all is a single global slot - any page visited in between overwrote
    it, so a cached tab would stop scrolling without this."""
    for c in host.winfo_children():
        if isinstance(c, tk.Canvas):
            def _mw(e, cv=c):
                try:
                    if cv.winfo_exists():
                        cv.yview_scroll(int(-1 * (e.delta / 120)), "units")
                except Exception:
                    pass
            c.bind_all("<MouseWheel>", _mw)
            return


def _show_tab(self, tab_id, main=None):
    if not _ypc_use(self, main):
        return
    for tid, lbl in self.yourpc_tabs.items():
        try:
            if tid == tab_id:
                lbl.config(fg="#ffffff", bg="#3b82f6")
            else:
                lbl.config(fg="#8d97a8", bg="#0f1117")
        except Exception:
            pass
    self.yourpc_active_tab = tab_id

    # Hide kept tabs, destroy the rest (Phase 2 keep-alive)
    kept = set(self.yourpc_tab_frames.values())
    for w in self.yourpc_content_frame.winfo_children():
        try:
            if w in kept:
                w.pack_forget()
            else:
                w.destroy()
        except Exception:
            pass

    cached = self.yourpc_tab_frames.get(tab_id)
    if cached is not None:
        try:
            if cached.winfo_exists():
                cached.pack(fill="both", expand=True)
                _rebind_tab_wheel(cached)
                return
        except Exception:
            pass
        self.yourpc_tab_frames.pop(tab_id, None)

    host = tk.Frame(self.yourpc_content_frame, bg="#0a0e14")
    host.pack(fill="both", expand=True)

    if tab_id == "central":
        _build_central(self, host)
    elif tab_id == "health":
        _build_health(self, host)
    elif tab_id == "components":
        _build_components(self, host)
    elif tab_id == "efficiency":
        _build_efficiency(self, host)
    elif tab_id == "startup":
        _build_startup(self, host)
    elif tab_id == "map":
        _build_map(self, host)
    else:
        tk.Label(host,
                text=_t("my_pc.coming_soon_tab", tab=tab_id.upper()),
                font=(_BODY, 12), bg="#0a0e14", fg="#8d97a8").pack(pady=50)

    if tab_id in _KEEPALIVE_TABS:
        self.yourpc_tab_frames[tab_id] = host


def _build_central(self, parent):
    container = tk.Frame(parent, bg="#0a0e14")
    container.pack(fill="both", expand=True)

    left = tk.Frame(container, bg="#0a0e14")
    left.pack(side="left", fill="both", expand=True, padx=(8, 5), pady=(7, 38))     # the chat bar stands over the last 34

    def _nav_to(page_id, subpage_id=None):
        if hasattr(self, '_handle_sidebar_navigation'):
            self._handle_sidebar_navigation(page_id, subpage_id)
            if hasattr(self, 'sidebar') and self.sidebar:
                self.sidebar.set_active_page(page_id, subpage_id)

    def _go(key):
        """Where each tile of the Centre leads (ui/components/mypc_home.py)."""
        if key == "gaming":
            _open_gaming_home(self)
        elif key == "performance":
            _show_tab(self, "efficiency")
        elif key == "alerts":
            _nav_to("monitoring_alerts", "alerts")
        elif key == "benchmark":
            _open_stability_tests(self)
        elif key == "process_center" and hasattr(self, "open_process_center"):
            self.open_process_center()
        elif key in ("optimization", "startup_manager", "services_manager", "first_setup"):
            _nav_to(key)
        else:
            _open_extra(self, key)

    from ui.components.mypc_home import Home
    Home(self, left, _go)

    right = tk.Frame(container, bg="#0a0e27", width=456)  # 408 until 2026-11-16: fonts grew 10 %, tables were cut
    right.pack(side="right", fill="y", padx=5, pady=5)
    right.pack_propagate(False)

    _build_hey_user_table(self, right)


import time as _mtime

# ── Services/Startup metric cache ─────────────────────────────────────────────
# `sc query` (services) is slow (~1-2 s), so the FIRST Optimization / My PC
# open used to stall. These are cached with a short TTL and warmed during the
# splash by warm_metrics_cache(), so the first open is instant. Values change
# slowly, so a 60 s staleness window is imperceptible.
_METRICS_CACHE: dict = {}
_METRICS_TTL = 60.0


def _cached_metric(key, compute):
    now = _mtime.time()
    hit = _METRICS_CACHE.get(key)
    if hit and (now - hit[0]) < _METRICS_TTL:
        return hit[1]
    val = compute()
    _METRICS_CACHE[key] = (now, val)
    return val


def _get_startup_metrics():
    return _cached_metric("startup", _scan_startup_metrics)


def _get_services_metrics():
    return _cached_metric("services", _scan_services_metrics)


def warm_metrics_cache():
    """Warm the services/startup metric caches (called from startup.py during
    the splash) so the first Optimization / My PC open never waits on a scan.
    Pure subprocess/registry work - safe on a background thread."""
    for fn in (_get_services_metrics, _get_startup_metrics):
        try:
            fn()
        except Exception:
            pass


def _scan_startup_metrics():
    """How many programs start with Windows; switched off ones do not count
    (2026-12-18, core/startup_state.py)."""
    from core.startup_state import on
    return len(on())


def _scan_services_metrics():
    """Return count of potentially unnecessary running services."""
    _UNNECESSARY = {
        "diagtrack", "wmpnetworksvc", "fax", "xblauthmanager",
        "xblgamesave", "xboxnetapisvc", "tabletinputservice",
        "retaildemo", "wersvc", "remoteregistry", "dmwappushservice",
        "walletservice", "printnotify", "wisvc",
    }
    count = 0
    try:
        import subprocess
        result = subprocess.run(
            [win_tool("sc"), "query", "state=", "running"],
            capture_output=True, text=True, errors="replace", timeout=5,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        output = result.stdout.lower()
        for svc in _UNNECESSARY:
            if svc in output:
                count += 1
    except Exception:
        pass
    return count


def _open_extra(self, page_id):
    """Cleanup, Health report and Profile are pages of their own."""
    try:
        self.current_view = None
        self._switch_to_page(page_id)
    except Exception:
        pass



# ═══════════════════════════════════════════════════════════════════════════════
# GAMING / In-Game Overlay  -  tile + configurator   (Phase 1 skeleton)
# ═══════════════════════════════════════════════════════════════════════════════

try:
    from utils.paths import APP_DIR as _CFG_BASE
except Exception:                                   # pragma: no cover
    _CFG_BASE = os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))
# APP_DIR, not __file__ (2026-11-15): in the exe __file__ points into
# _internal, so the overlay setup was saved inside the program files - lost
# on every update, and refused outright in a read-only (Store) install.
_GAMING_CFG_PATH = os.path.join(_CFG_BASE, "settings", "gaming_overlay.json")

# The metric catalogue and the ready sets live in ui/components/ingame_overlay
# (METRICS, PRESETS) since the 2.0.0 overlay builder (2026-12-07): one copy for
# the overlay, the builder, the previews and the per-game profiles.
from ui.components.ingame_overlay import METRICS as _OV_METRICS, PRESETS as _OV_PRESETS

_GAMING_METRICS = [(mid, mid, m[0]) for mid, m in _OV_METRICS.items()]    # (id, label, group)
_GAMING_LABELS = {m[0]: m[1] for m in _GAMING_METRICS}
_GAMING_SAMPLE = {mid: (m[0], m[1], "#9ca3af") for mid, m in _OV_METRICS.items()}
_GAMING_PRESETS = {"default": ("Gamer", _OV_PRESETS["gamer"])}
_GAMING_PRESETS.update({k: (k.title(), v) for k, v in _OV_PRESETS.items() if k != "gamer"})

# Gaming tile gradient: bordeaux -> yellow -> purple
_GM_BORDEAUX = (138, 21, 56)
_GM_YELLOW   = (202, 162, 26)
_GM_PURPLE   = (124, 58, 237)


def _gaming_load_cfg() -> dict:
    from utils.prefs_io import load_json
    d = load_json(_GAMING_CFG_PATH, {})
    return d if isinstance(d, dict) else {}


def _gaming_save_cfg(cfg: dict) -> None:
    from utils.prefs_io import save_json
    save_json(_GAMING_CFG_PATH, cfg)


def _bind_click(widget, fn):
    """Bind a left-click on a widget and all its current descendants."""
    widget.bind("<Button-1>", lambda e=None: fn())
    for ch in widget.winfo_children():
        _bind_click(ch, fn)


def _clear_content(self):
    """Empty the content frame for a sub-page; kept tabs are only hidden."""
    kept = set(getattr(self, "yourpc_tab_frames", {}).values())
    for w in self.yourpc_content_frame.winfo_children():
        try:
            if w in kept:
                w.pack_forget()
            else:
                w.destroy()
        except Exception:
            pass


def _open_gaming_home(self, main=None):
    """The GAMING page (2026-11-20): what it is and what was learned, with
    "Start configuration" leading to the configurator below."""
    if not _ypc_use(self, main):
        return
    _clear_content(self)
    try:
        from ui.pages.gaming_home import build_gaming_home
        build_gaming_home(self, self.yourpc_content_frame,
                          on_configure=lambda: _open_gaming_configurator(self))
    except Exception as exc:
        print(f"[MyPC] gaming page: {exc}")
        _build_gaming_configurator(self, self.yourpc_content_frame)


def _open_gaming_configurator(self, main=None):
    if not _ypc_use(self, main):
        return
    _clear_content(self)
    _build_gaming_configurator(self, self.yourpc_content_frame)


def _mini_overlay_section(self, par):
    """Small control for the existing always-on MiniOverlay (on/off)."""
    sec = tk.Frame(par, bg="#0d1118", highlightthickness=1, highlightbackground="#1a2436")
    sec.pack(fill="x", pady=(16, 0))
    txt = tk.Frame(sec, bg="#0d1118")
    txt.pack(side="left", fill="x", expand=True, padx=12, pady=10)
    tk.Label(txt, text=_t("gaming.mini_title", default="MiniOverlay  (always-on)"),
             font=(_BODY, 9, "bold"), bg="#0d1118", fg="#cbd5e1", anchor="w").pack(fill="x")
    tk.Label(txt, text=_t("gaming.mini_desc",
             default="The small floating monitor that runs the whole time PC Workman is open."),
             font=(_BODY, 7), bg="#0d1118", fg="#8d97a8", anchor="w").pack(fill="x")

    sw = tk.Label(sec, text="", font=(_BODY, 8, "bold"), padx=12, pady=4, cursor="hand2")
    sw.pack(side="right", padx=12)

    def _inst():
        try:
            import ui.overlay_mini_monitor as _omm
            return getattr(_omm, "_overlay_instance", None)
        except Exception:
            return None

    def _on():
        i = _inst()
        return bool(i and getattr(i, "running", False))

    def _paint():
        try:
            if not sw.winfo_exists():
                return
        except Exception:
            return
        cur = _on()
        sw.config(text="ON" if cur else "OFF",
                  bg="#166534" if cur else "#3a1010",
                  fg="#86efac" if cur else "#fca5a5")

    def _flip(_=None):
        try:
            import ui.overlay_mini_monitor as _omm
            if _on():
                _omm._overlay_instance.stop()
            else:
                top = self.yourpc_content_frame.winfo_toplevel()
                _omm.launch_overlay_in_main_tk(top, monitor=getattr(self, "monitor", None))
        except Exception as exc:
            print(f"[gaming] mini overlay toggle: {exc}")
        sw.after(60, _paint)

    sw.bind("<Button-1>", _flip)
    _paint()


def _build_gaming_configurator(self, parent):
    BG = "#0a0e14"
    cfg = _gaming_load_cfg()
    state = {"custom": list(cfg.get("custom_metrics", _GAMING_PRESETS["default"][1])),
             "style":  dict(cfg.get("style") or {})}

    owner = _ypc_owner(parent)
    root = tk.Frame(parent, bg=BG)
    root.pack(fill="both", expand=True, padx=10, pady=8)

    top = tk.Frame(root, bg=BG)
    top.pack(fill="x")
    body = tk.Frame(root, bg=BG)

    def _nav(active_presets=False):
        """Breadcrumb tabs in the persistent top bar: '← My PC' + 'Presets'
        (highlighted like the My-PC tabs when we're in presets/custom)."""
        for w in top.winfo_children():
            w.destroy()
        mypc = tk.Label(top, text="←  " + _t("gaming.back", default="My PC"),
                        font=(_BODY, 8, "bold"), bg=BG, fg="#9ca3af",
                        cursor="hand2", padx=2, pady=2)
        mypc.pack(side="left")
        mypc.bind("<Button-1>", lambda e=None: _show_tab(self, "central", owner))
        mypc.bind("<Enter>", lambda e=None: mypc.config(fg="#e5e7eb"))
        mypc.bind("<Leave>", lambda e=None: mypc.config(fg="#9ca3af"))
        pres = tk.Label(top, text=_t("gaming.presets_tab", default="Presets"),
                        font=(_BODY, 8, "bold"), cursor="hand2", padx=10, pady=2,
                        bg="#3b82f6" if active_presets else "#11131c",
                        fg="#ffffff" if active_presets else "#9ca3af")
        pres.pack(side="left", padx=(8, 0))
        pres.bind("<Button-1>", lambda e=None: _render_presets())

    body.pack(fill="both", expand=True, pady=(10, 0))

    def _clear():
        for w in body.winfo_children():
            w.destroy()

    def _header(title, desc, action_text=None, action_cmd=None, accent="#7c3aed"):
        h = tk.Frame(body, bg="#11131c", highlightthickness=1, highlightbackground="#241a3a")
        h.pack(fill="x")
        tk.Frame(h, bg=accent, width=3).pack(side="left", fill="y")
        if action_text:
            btn = tk.Label(h, text=action_text, font=(_BODY, 9, "bold"),
                           bg=accent, fg="#ffffff", padx=16, pady=8, cursor="hand2")
            btn.pack(side="right", padx=14)
            btn.bind("<Button-1>", lambda e=None: action_cmd())
        txt = tk.Frame(h, bg="#11131c")
        txt.pack(side="left", fill="x", expand=True, padx=14, pady=12)
        tk.Label(txt, text=title, font=(_HDR, 13), bg="#11131c", fg="#f3e8ff",
                 anchor="w").pack(fill="x")
        tk.Label(txt, text=desc, font=(_BODY, 8), bg="#11131c", fg="#a78bbf",
                 anchor="w", wraplength=600, justify="left").pack(fill="x", pady=(3, 0))

    def _preview(par, metrics, style=None):
        """Mini render of the overlay 1:1 with the live one (overlay_builder)."""
        from ui.components.overlay_builder import render_preview
        return render_preview(par, metrics, style)

    def _hint():
        tk.Label(body, text="\U0001f4a1 " + _t("gaming.quick_move",
                 default="Quick move: left/right-click the overlay in-game to jump it to the next corner."),
                 font=(_BODY, 7), bg=BG, fg="#8d97a8", anchor="w",
                 wraplength=640, justify="left").pack(fill="x", pady=(14, 0))

    # ── STATE: presets ──────────────────────────────────────────────────────
    def _render_presets():
        # the ready sets are the builder's top row since 2.0.0 (2026-12-07)
        _render_custom()

    # ── STATE: the builder (2.0.0) ──────────────────────────────────────────
    def _render_custom():
        _clear()
        _nav(True)
        from ui.components.overlay_builder import build_overlay_builder

        def _save(preset):
            c = _gaming_load_cfg()
            c["custom_metrics"] = list(state["custom"])
            c["style"] = dict(state.get("style") or {})
            c["preset"] = preset
            _gaming_save_cfg(c)
        build_overlay_builder(body, state, _save, _render_configured)

    # ── STATE: configured ───────────────────────────────────────────────────
    def _render_configured():
        _clear()
        _nav(False)
        metrics = _gaming_load_cfg().get("custom_metrics", _GAMING_PRESETS["default"][1])

        # One compact panel:  left texts  ·  centre preview  ·  right CHANGE + toggle.
        panel = tk.Frame(body, bg="#11131c", highlightthickness=1,
                         highlightbackground="#1a3a26")
        panel.pack(fill="x")
        tk.Frame(panel, bg="#22c55e", width=3).pack(side="left", fill="y")
        inner = tk.Frame(panel, bg="#11131c")
        inner.pack(side="left", fill="x", expand=True, padx=14, pady=12)
        inner.columnconfigure(0, weight=0)
        inner.columnconfigure(1, weight=1)
        inner.columnconfigure(2, weight=0)

        # LEFT - title / done / All-Time label
        lc = tk.Frame(inner, bg="#11131c")
        lc.grid(row=0, column=0, sticky="nw")
        tk.Label(lc, text=_t("gaming.cfg_title", default="OVERLAY In-Game"),
                 font=(_HDR, 13), bg="#11131c", fg="#f3e8ff", anchor="w").pack(anchor="w")
        tk.Label(lc, text=_t("gaming.cfg_done", default="Fully configured!"),
                 font=(_BODY, 8), bg="#11131c", fg="#86efac",
                 anchor="w").pack(anchor="w", pady=(2, 10))
        tk.Label(lc, text=_t("gaming.all_time", default="All-Time Overlay"),
                 font=(_BODY, 8, "bold"), bg="#11131c", fg="#cbd5e1",
                 anchor="w").pack(anchor="w")
        tk.Label(lc, text=_t("gaming.all_time_desc",
                 default="Keep the overlay on even outside games."),
                 font=(_BODY, 7), bg="#11131c", fg="#8d97a8", anchor="w",
                 wraplength=170, justify="left").pack(anchor="w")

        # CENTRE - current overlay preview
        cc = tk.Frame(inner, bg="#11131c")
        cc.grid(row=0, column=1)
        tk.Label(cc, text=_t("gaming.current", default="Current overlay:"),
                 font=(_BODY, 7), bg="#11131c", fg="#8d97a8").pack()
        _preview(cc, metrics, _gaming_load_cfg().get("style")).pack(pady=(3, 0))

        # RIGHT - CHANGE + All-Time ON/OFF
        rc = tk.Frame(inner, bg="#11131c")
        rc.grid(row=0, column=2, sticky="ne")
        chg = tk.Label(rc, text=_t("gaming.change", default="CHANGE"),
                       font=(_BODY, 9, "bold"), bg="#22c55e", fg="#06210f",
                       padx=16, pady=6, cursor="hand2")
        chg.pack(anchor="e")
        chg.bind("<Button-1>", lambda e=None: _render_presets())
        at_sw = tk.Label(rc, text="", font=(_BODY, 8, "bold"), padx=14, pady=4,
                         cursor="hand2")
        at_sw.pack(anchor="e", pady=(10, 0))

        def _paint_at():
            try:
                if not at_sw.winfo_exists():
                    return
            except Exception:
                return
            cur = bool(_gaming_load_cfg().get("all_time", False))
            at_sw.config(text="ON" if cur else "OFF",
                         bg="#166534" if cur else "#3a1010",
                         fg="#86efac" if cur else "#fca5a5")

        def _flip_at(_=None):
            c = _gaming_load_cfg()
            c["all_time"] = not bool(c.get("all_time", False))
            _gaming_save_cfg(c)
            _paint_at()

        at_sw.bind("<Button-1>", _flip_at)
        _paint_at()

        # Below the panel - show/hide the live overlay + MiniOverlay control.
        ctl = tk.Frame(body, bg=BG)
        ctl.pack(fill="x", pady=(12, 0))
        ov_btn = tk.Label(ctl, text="", font=(_BODY, 9, "bold"), padx=16, pady=8,
                          cursor="hand2")
        ov_btn.pack(side="left")
        tk.Label(ctl, text=_t("gaming.overlay_hint",
                 default="Borderless / windowed games. Left/right-click the HUD to move corner."),
                 font=(_BODY, 7), bg=BG, fg="#8d97a8").pack(side="left", padx=(12, 0))

        def _paint_ov():
            try:
                if not ov_btn.winfo_exists():
                    return
            except Exception:
                return
            try:
                import ui.components.ingame_overlay as _igo
                on = _igo.is_running()
            except Exception:
                on = False
            ov_btn.config(
                text=_t("gaming.hide_overlay", default="■  Hide overlay") if on
                     else _t("gaming.show_overlay", default="▶  Show overlay"),
                bg="#3a1010" if on else "#7c3aed",
                fg="#fca5a5" if on else "#ffffff")

        def _toggle_ov(_=None):
            try:
                import ui.components.ingame_overlay as _igo
                if _igo.is_running():
                    _igo.stop_ingame_overlay()
                else:
                    top = self.yourpc_content_frame.winfo_toplevel()
                    _cfg = _gaming_load_cfg()
                    mets = _cfg.get("custom_metrics", _GAMING_PRESETS["default"][1])
                    _igo.launch_ingame_overlay(top, mets, _cfg.get("style"))
            except Exception as exc:
                print(f"[gaming] overlay toggle: {exc}")
            ov_btn.after(80, _paint_ov)

        ov_btn.bind("<Button-1>", _toggle_ov)
        _paint_ov()

        _mini_overlay_section(self, body)
        # per-game profiles: overlay layout + TURBO when a game starts
        try:
            from ui.components.game_profiles_section import build_game_profiles_section

            def _layout():
                c = _gaming_load_cfg()
                return (c.get("custom_metrics", _GAMING_PRESETS["default"][1]), c.get("style"))
            build_game_profiles_section(body, _layout)
        except Exception as exc:
            print(f"[gaming] game profiles: {exc}")

    # ── STATE: intro (entry) ────────────────────────────────────────────────
    def _render_intro():
        _clear()
        _nav(False)
        _header(_t("gaming.intro_title", default="IN-GAME OVERLAY"),
                _t("gaming.intro_desc",
                   default="Configure an intuitive in-game overlay. Highly configurable, "
                           "and it won't get in your way."),
                action_text=_t("gaming.start_setup", default="Start Instant Setup"),
                action_cmd=_render_presets, accent="#7c3aed")
        _mini_overlay_section(self, body)

    if cfg.get("custom_metrics") or cfg.get("preset"):
        _render_configured()
    else:
        _render_intro()


# ═══════════════════════════════════════════════════════════════════════════════
# Hey USER - Live Sensor Panel  (knowledge base + refresh engine)
# Color key:  light-blue = cold/low · white = normal · amber = warm · red = crit
# ═══════════════════════════════════════════════════════════════════════════════

# ── CPU profiles ──────────────────────────────────────────────────────────────
#   tdp   = base TDP (W)   pl2 = sustained / boost power limit (W)
#   tj    = Tj Max (°C)    base/boost = clock speed (MHz)
_CPU_KB = {
    # Intel Alder Lake 12th gen
    "i5-12400F": {"tdp": 65,  "pl2": 117, "tj": 100, "base": 2500, "boost": 4400, "cores": 6},
    "i5-12400":  {"tdp": 65,  "pl2": 117, "tj": 100, "base": 2500, "boost": 4400, "cores": 6},
    "i5-12600K": {"tdp": 125, "pl2": 150, "tj": 100, "base": 3700, "boost": 4900, "cores": 10},
    "i7-12700K": {"tdp": 125, "pl2": 190, "tj": 100, "base": 3600, "boost": 5000, "cores": 12},
    "i9-12900K": {"tdp": 125, "pl2": 241, "tj": 100, "base": 3200, "boost": 5200, "cores": 16},
    # Intel Raptor Lake 13th gen
    "i5-13600K": {"tdp": 125, "pl2": 181, "tj": 100, "base": 3500, "boost": 5100, "cores": 14},
    "i7-13700K": {"tdp": 125, "pl2": 253, "tj": 100, "base": 3400, "boost": 5400, "cores": 16},
    "i9-13900K": {"tdp": 125, "pl2": 253, "tj": 100, "base": 3000, "boost": 5800, "cores": 24},
    "i9-13900KS":{"tdp": 150, "pl2": 253, "tj": 100, "base": 3200, "boost": 6000, "cores": 24},
    # Intel Raptor Lake Refresh 14th gen
    "i5-14600K": {"tdp": 125, "pl2": 181, "tj": 100, "base": 3500, "boost": 5300, "cores": 14},
    "i7-14700K": {"tdp": 125, "pl2": 253, "tj": 100, "base": 3400, "boost": 5600, "cores": 20},
    "i9-14900K": {"tdp": 125, "pl2": 253, "tj": 100, "base": 3200, "boost": 6000, "cores": 24},
    "i9-14900KS":{"tdp": 150, "pl2": 253, "tj": 100, "base": 3200, "boost": 6200, "cores": 24},
    # AMD Ryzen 5000 (Zen 3)
    "5600X":     {"tdp": 65,  "pl2": 88,  "tj": 90,  "base": 3700, "boost": 4600, "cores": 6},
    "5600G":     {"tdp": 65,  "pl2": 88,  "tj": 90,  "base": 3900, "boost": 4400, "cores": 6},
    "5700X":     {"tdp": 65,  "pl2": 88,  "tj": 90,  "base": 3400, "boost": 4600, "cores": 8},
    "5800X":     {"tdp": 105, "pl2": 142, "tj": 90,  "base": 3800, "boost": 4700, "cores": 8},
    "5800X3D":   {"tdp": 105, "pl2": 142, "tj": 89,  "base": 3400, "boost": 4500, "cores": 8},
    "5900X":     {"tdp": 105, "pl2": 142, "tj": 90,  "base": 3700, "boost": 4800, "cores": 12},
    "5950X":     {"tdp": 105, "pl2": 142, "tj": 90,  "base": 3400, "boost": 4900, "cores": 16},
    # AMD Ryzen 7000 (Zen 4)
    "7600X":     {"tdp": 105, "pl2": 142, "tj": 95,  "base": 4700, "boost": 5300, "cores": 6},
    "7700X":     {"tdp": 105, "pl2": 142, "tj": 95,  "base": 4500, "boost": 5400, "cores": 8},
    "7900X":     {"tdp": 170, "pl2": 230, "tj": 95,  "base": 4700, "boost": 5600, "cores": 12},
    "7950X":     {"tdp": 170, "pl2": 230, "tj": 95,  "base": 4500, "boost": 5700, "cores": 16},
    "7950X3D":   {"tdp": 120, "pl2": 162, "tj": 89,  "base": 4200, "boost": 5700, "cores": 16},
    # Fallbacks
    "_intel":    {"tdp": 65,  "pl2": 117, "tj": 100, "base": 2500, "boost": 5000, "cores": 6},
    "_amd":      {"tdp": 65,  "pl2": 88,  "tj": 90,  "base": 3500, "boost": 4600, "cores": 6},
    "_default":  {"tdp": 65,  "pl2": 125, "tj": 100, "base": 2000, "boost": 4500, "cores": 4},
}

# ── GPU profiles ──────────────────────────────────────────────────────────────
#   tj  = core Tj Max (°C)   hotspot = junction limit (°C)
#   tdp = board power limit   idle_t / ok_t = reference temps
_GPU_KB = {
    # NVIDIA RTX 40-series
    "RTX 4090":    {"tj": 83, "hotspot": 110, "tdp": 450, "idle_t": 32, "ok_t": 78},
    "RTX 4080 S":  {"tj": 83, "hotspot": 110, "tdp": 320, "idle_t": 33, "ok_t": 78},
    "RTX 4080":    {"tj": 83, "hotspot": 110, "tdp": 320, "idle_t": 33, "ok_t": 78},
    "RTX 4070 Ti": {"tj": 83, "hotspot": 110, "tdp": 285, "idle_t": 35, "ok_t": 78},
    "RTX 4070 S":  {"tj": 83, "hotspot": 110, "tdp": 220, "idle_t": 35, "ok_t": 78},
    "RTX 4070":    {"tj": 83, "hotspot": 110, "tdp": 200, "idle_t": 38, "ok_t": 80},
    "RTX 4060 Ti": {"tj": 83, "hotspot": 110, "tdp": 165, "idle_t": 38, "ok_t": 80},
    "RTX 4060":    {"tj": 83, "hotspot": 110, "tdp": 115, "idle_t": 40, "ok_t": 80},
    # NVIDIA RTX 30-series
    "RTX 3090 Ti": {"tj": 83, "hotspot": 110, "tdp": 450, "idle_t": 33, "ok_t": 78},
    "RTX 3090":    {"tj": 83, "hotspot": 110, "tdp": 350, "idle_t": 33, "ok_t": 78},
    "RTX 3080 Ti": {"tj": 83, "hotspot": 110, "tdp": 350, "idle_t": 35, "ok_t": 80},
    "RTX 3080":    {"tj": 83, "hotspot": 110, "tdp": 320, "idle_t": 35, "ok_t": 80},
    "RTX 3070 Ti": {"tj": 83, "hotspot": 110, "tdp": 290, "idle_t": 38, "ok_t": 80},
    "RTX 3070":    {"tj": 83, "hotspot": 110, "tdp": 220, "idle_t": 38, "ok_t": 80},
    "RTX 3060 Ti": {"tj": 83, "hotspot": 110, "tdp": 200, "idle_t": 40, "ok_t": 82},
    "RTX 3060":    {"tj": 83, "hotspot": 110, "tdp": 170, "idle_t": 40, "ok_t": 82},
    "RTX 3050":    {"tj": 83, "hotspot": 110, "tdp": 130, "idle_t": 42, "ok_t": 83},
    # AMD RX 7000-series
    "RX 7900 XTX": {"tj": 110, "hotspot": 110, "tdp": 355, "idle_t": 38, "ok_t": 85},
    "RX 7900 XT":  {"tj": 110, "hotspot": 110, "tdp": 315, "idle_t": 38, "ok_t": 85},
    "RX 7800 XT":  {"tj": 110, "hotspot": 110, "tdp": 263, "idle_t": 40, "ok_t": 85},
    "RX 7700 XT":  {"tj": 110, "hotspot": 110, "tdp": 245, "idle_t": 40, "ok_t": 85},
    "RX 7600":     {"tj": 110, "hotspot": 110, "tdp": 165, "idle_t": 40, "ok_t": 82},
    # AMD RX 6000-series
    "RX 6950 XT":  {"tj": 110, "hotspot": 110, "tdp": 335, "idle_t": 40, "ok_t": 85},
    "RX 6900 XT":  {"tj": 110, "hotspot": 110, "tdp": 300, "idle_t": 40, "ok_t": 85},
    "RX 6800 XT":  {"tj": 110, "hotspot": 110, "tdp": 300, "idle_t": 40, "ok_t": 85},
    "RX 6800":     {"tj": 110, "hotspot": 110, "tdp": 250, "idle_t": 40, "ok_t": 82},
    "RX 6700 XT":  {"tj": 110, "hotspot": 110, "tdp": 230, "idle_t": 40, "ok_t": 82},
    "RX 6650 XT":  {"tj": 110, "hotspot": 110, "tdp": 180, "idle_t": 40, "ok_t": 82},
    "RX 6600 XT":  {"tj": 110, "hotspot": 110, "tdp": 160, "idle_t": 40, "ok_t": 82},
    # Fallback
    "_default":    {"tj": 90,  "hotspot": 110, "tdp": 200, "idle_t": 40, "ok_t": 83},
}

# ── ATX voltage spec tolerances (±5% hard, ±3% warning) ──────────────────────
_VOLT_SPEC = {
    "+12V":  {"nom": 12.0, "lo": 11.40, "hi": 12.60, "lo_w": 11.60, "hi_w": 12.40},
    "+5V":   {"nom": 5.0,  "lo": 4.750, "hi": 5.250, "lo_w": 4.850, "hi_w": 5.150},
    "+3.3V": {"nom": 3.3,  "lo": 3.135, "hi": 3.465, "lo_w": 3.200, "hi_w": 3.400},
    "DDR4":  {"nom": 1.2,  "lo": 1.100, "hi": 1.500, "lo_w": 1.150, "hi_w": 1.350},
    "DDR5":  {"nom": 1.1,  "lo": 1.000, "hi": 1.400, "lo_w": 1.050, "hi_w": 1.250},
}

# ── Session min/max tracker (persists for app lifetime) ───────────────────────
_SESSION_HIST: dict = {}  # "key" -> [min_float, max_float]

def _track_sensor(key: str, val: float):
    """Update session history. Returns (min, max)."""
    if key not in _SESSION_HIST:
        _SESSION_HIST[key] = [val, val]
    else:
        if val < _SESSION_HIST[key][0]:
            _SESSION_HIST[key][0] = val
        if val > _SESSION_HIST[key][1]:
            _SESSION_HIST[key][1] = val
    return _SESSION_HIST[key][0], _SESSION_HIST[key][1]

# ── Profile matchers ──────────────────────────────────────────────────────────
def _match_cpu(name: str) -> dict:
    n = name.upper()
    for k, v in _CPU_KB.items():
        if k.startswith("_"):
            continue
        if k.upper() in n:
            return v
    if "AMD" in n or "RYZEN" in n:
        return _CPU_KB["_amd"]
    if "INTEL" in n or "CORE" in n:
        return _CPU_KB["_intel"]
    return _CPU_KB["_default"]

def _match_gpu(name: str) -> dict:
    n = name.upper()
    for k, v in _GPU_KB.items():
        if k.startswith("_"):
            continue
        if k.upper() in n:
            return v
    return _GPU_KB["_default"]

# ── Colour constants ──────────────────────────────────────────────────────────
_CN  = "#e2e8f0"   # normal / white
_CLB = "#7dd3fc"   # light-blue - cold or below nominal
_CWN = "#fbbf24"   # amber      - warning
_CCR = "#ef4444"   # red        - critical
_CNA = "#475569"   # slate-gray - no data
_COK = "#10b981"   # green      - OK badge
_CYL = "#f59e0b"   # yellow     - WARN badge
_CBL = "#38bdf8"   # sky-blue   - COLD/LOW badge

# ── Colour logic ──────────────────────────────────────────────────────────────
def _ct(temp: float, tj: int) -> str:
    """Color for temperature vs Tj_Max."""
    if temp <= 0:          return _CNA
    if temp < 30:          return _CLB
    if temp < tj * 0.70:   return _CN
    if temp < tj * 0.85:   return _CWN
    return _CCR

def _cp(pct: float) -> str:
    """Color for percentage (load, disk %)."""
    if pct < 0:    return _CNA
    if pct < 60:   return _CN
    if pct < 85:   return _CWN
    return _CCR

def _cw(w: float, tdp: float) -> str:
    """Color for wattage vs TDP."""
    if w <= 0:              return _CNA
    if w < tdp * 0.85:     return _CN
    if w < tdp:            return _CWN
    return _CCR

def _badge_t(temp: float, tj: int) -> tuple:
    if temp <= 0:              return "N/A",     _CNA
    if temp >= tj * 0.85:      return "CRIT",    _CCR
    if temp >= tj * 0.70:      return "WARM",    _CYL
    if temp < 30:              return "COLD?",   _CBL
    return "OK", _COK

def _badge_p(pct: float) -> tuple:
    if pct < 0:    return "N/A",    _CNA
    if pct >= 85:  return "CRIT",   _CCR
    if pct >= 60:  return "HIGH",   _CYL
    return "OK", _COK

def _badge_w(w: float, tdp: float) -> tuple:
    if w <= 0:             return "N/A",  _CNA
    if w >= tdp:           return "MAX",  _CCR
    if w >= tdp * 0.85:    return "HIGH", _CYL
    return "OK", _COK

# ── GPU / MB sensor fetchers - moved to core.live_collector (single data
#    machine, 2026-07-04). Imported here so this page stays a thin consumer.
from core.live_collector import (          # noqa: E402
    fetch_gpu_smi as _fetch_gpu_smi,
    fetch_mb_sensors as _fetch_mb_sensors,
)


def _build_hey_user_table(self, parent):
    """
    Live Hey-USER sensor panel.
    Sections: MB Voltage/Temp · CPU (live) · GPU (live) · Disk (live)
    Auto-refreshes every 2 s.  Session min/max tracked per key.
    Writes collected data to hck_gpt.data.live_sensors on every cycle.
    """

    BG  = "#0a0e14"
    BG2 = "#0f1420"
    DIV = "#1e2538"

    # Live sensor bridge (optional - graceful if import fails)
    try:
        from hck_gpt.data import live_sensors as _ls
        _HAS_LS = True
    except Exception:
        _ls = None
        _HAS_LS = False

    # ── CPU name from the ALREADY-WARMED identity, never a fresh wmic ─────────
    # `wmic cpu get name` on the UI thread with a 3 s timeout was the main
    # cause of My PC "loading forever" (2026-07-18): wmic is slow and
    # deprecated on Win11 24H2. The name is already cached by the live
    # collector and hardware_detector (warmed at startup), so read that.
    _cpu_name = ""
    try:
        from hck_gpt.data import live_sensors as _ls_cpu
        _cpu_name = (_ls_cpu.snapshot().get("cpu_name") or "").strip()
    except Exception:
        pass
    if not _cpu_name:
        try:
            from core.hardware_detector import get_hardware_detector
            _det = get_hardware_detector()
            if getattr(_det, "is_ready", False):
                _cpu_name = ((_det.get_data().get("cpu") or {})
                             .get("name") or "").strip()
        except Exception:
            pass
    if not _cpu_name:
        # the name as sold, from the registry (microseconds). platform.
        # processor() returns the CPUID string ("Intel64 Family 6 Model 151
        # Stepping 2"), which is what this panel showed until 2026-11-16.
        try:
            import winreg
            with winreg.OpenKey(
                    winreg.HKEY_LOCAL_MACHINE,
                    r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as _k:
                _cpu_name = " ".join(
                    str(winreg.QueryValueEx(_k, "ProcessorNameString")[0]).split())
        except Exception:
            pass
    if not _cpu_name:
        _cpu_name = "Unknown CPU"

    _cpu_prof = _match_cpu(_cpu_name)

    # ── Detect GPU name + profile ─────────────────────────────────────────────
    _gpu_smi  = _fetch_gpu_smi()
    _gpu_name = _gpu_smi.get("name", "")
    _gpu_prof = _match_gpu(_gpu_name) if _gpu_name else _GPU_KB["_default"]

    # ── Scrollable container ──────────────────────────────────────────────────
    canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
    from ui.components.slim_scroll import SlimScroll
    sb = SlimScroll(parent, canvas.yview, bg=canvas.cget("bg"))
    body = tk.Frame(canvas, bg=BG)

    body.bind("<Configure>",
              lambda e=None: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=body, anchor="nw")
    canvas.configure(yscrollcommand=sb.set)

    def _wheel(e):
        try:
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
        except Exception:
            pass
    # No add="+": overwrite the previous page's global wheel handler instead
    # of stacking a dead one per page visit.
    canvas.bind_all("<MouseWheel>", _wheel)

    # "Show Full Table" button
    btn_f = tk.Frame(parent, bg=BG)
    btn_f.pack(side="bottom", fill="x", padx=5, pady=(5, 34))     # above the hck_GPT bar
    more = tk.Label(btn_f, text=_t("my_pc.show_full_table"),
                    font=(_BODY, 8, "bold"),
                    bg="#374151", fg="#ffffff", pady=6, cursor="hand2")
    more.pack(fill="x")
    more.bind("<Enter>",    lambda e=None: more.config(bg="#4b5563"))
    more.bind("<Leave>",    lambda e=None: more.config(bg="#374151"))
    more.bind("<Button-1>", lambda e=None: _show_full_table_popup(self, parent))

    canvas.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")

    # ─────────────────────────────────────────────────────────────────────────
    # Inner helper: build one live mini-table
    # row_specs: list of (key, label_text)
    # Returns:   (badge_lbl, [(key, cur_lbl, min_lbl, max_lbl), ...])
    # ─────────────────────────────────────────────────────────────────────────
    def _live_table(parent_frame, title, row_specs):
        # Dark steel title bar instead of amber
        title_bar = tk.Frame(parent_frame, bg="#141c2b", height=17)
        title_bar.pack(fill="x")
        title_bar.pack_propagate(False)
        tk.Label(title_bar, text=title,
                 font=(_HDR, 7),
                 bg="#141c2b", fg="#c3cede").pack(side="left", padx=5)
        bdg = tk.Label(title_bar, text="OK",
                       font=(_BODY, 7, "bold"),
                       bg=_COK, fg="#ffffff", padx=10, pady=1)
        bdg.pack(side="right", padx=2)

        hdr = tk.Frame(parent_frame, bg="#0b101a")
        hdr.pack(fill="x")
        tk.Label(hdr, text="", width=10, bg="#0b101a",
                 font=(_BODY, 7)).pack(side="left")
        for col in [_t("my_pc.col_current"), _t("my_pc.col_min"), _t("my_pc.col_max")]:
            tk.Label(hdr, text=col, width=7, bg="#0b101a",
                     fg="#8593a8", font=(_BODY, 7, "bold")).pack(side="left", padx=1)

        container = tk.Frame(parent_frame, bg="#101624")
        container.pack(fill="x")

        cells = []
        for key, lbl_txt in row_specs:
            row = tk.Frame(container, bg="#101624")
            row.pack(fill="x")
            tk.Label(row, text=lbl_txt,
                     font=(_BODY, 7), bg="#101624", fg="#8a99b0",
                     anchor="w", width=10).pack(side="left", padx=1)
            cur_l = tk.Label(row, text="--", font=(_BODY, 7, "bold"),
                             bg="#0b101a", fg=_CNA, width=7)
            cur_l.pack(side="left", padx=1)
            min_l = tk.Label(row, text="--", font=(_BODY, 7, "bold"),
                             bg="#0b101a", fg=_CNA, width=7)
            min_l.pack(side="left", padx=1)
            max_l = tk.Label(row, text="--", font=(_BODY, 7, "bold"),
                             bg="#0b101a", fg=_CNA, width=7)
            max_l.pack(side="left", padx=1)
            cells.append((key, cur_l, min_l, max_l))
        return bdg, cells

    # Helper: update one cell triplet with session tracking
    def _upd(key, cur_l, min_l, max_l, val_f, fmt_fn, col_fn):
        lo, hi = _track_sensor(key, val_f)
        c_col  = col_fn(val_f)
        cur_l.config(text=fmt_fn(val_f), fg=c_col)
        min_l.config(text=fmt_fn(lo),
                     fg=_CLB if lo < val_f * 0.97 else _CNA)
        max_l.config(text=fmt_fn(hi),
                     fg=(_CCR if col_fn(hi) == _CCR else
                         (_CWN if col_fn(hi) == _CWN else _CNA)))

    # what PC Workman has learned about this PC, first (2026-12-19)
    from ui.components.pc_summary import build_summary_card

    def _to_learning():
        self._handle_sidebar_navigation("monitoring_alerts", None)
        if getattr(self, "sidebar", None):
            self.sidebar.set_active_page("monitoring_alerts", None)
    build_summary_card(body, on_click=_to_learning if hasattr(self, "_handle_sidebar_navigation") else None)

    # ═════════════════════════════════════════════════════════════════════════
    # MOTHERBOARD - built here, stands last: without LibreHardwareMonitor it
    # has one sentence to say
    # ═════════════════════════════════════════════════════════════════════════
    mb_box = tk.Frame(body, bg=BG)
    _build_section_header(mb_box, _t("my_pc.section_motherboard"), "#3b82f6")

    mb_outer = tk.Frame(mb_box, bg="#101624",
                        highlightbackground="#1d2738", highlightthickness=1)
    mb_outer.pack(fill="x", pady=(0, 2))
    # no board sensor: one sentence instead of a table of N/A (2026-12-19)
    mb_none = tk.Label(mb_box, text=_txt("Napięcia i temperaturę płyty podaje LibreHardwareMonitor, gdy działa w tle.",
                                           "LibreHardwareMonitor gives the board's voltages and temperature when it runs."),
                       font=(_BODY, 8), bg="#101624", fg="#8fa0b8", anchor="w", justify="left", wraplength=410, padx=8, pady=5)

    mb_l = tk.Frame(mb_outer, bg="#101624")
    mb_l.pack(side="left", fill="both", expand=True, padx=1, pady=1)
    mb_r = tk.Frame(mb_outer, bg="#101624")
    mb_r.pack(side="left", fill="both", expand=True, padx=1, pady=1)

    # Voltage sub-table
    volt_bdg, volt_cells = _live_table(mb_l, _t("my_pc.section_voltage"), [
        ("+12V",  "+12V"), ("+5V", "+5V"), ("+3.3V", "+3.3V"), ("DDR", "DDR4/5"),
    ])
    _volt_ref = {"+12V": (11.40, 12.60), "+5V": (4.75, 5.25),
                 "+3.3V": (3.135, 3.465), "DDR": (1.10, 1.50)}
    # Pre-fill with spec reference bounds (columns MIN/MAX show safe range)
    volt_bdg.config(text="N/A", bg=_CNA)
    for key, cur_l, min_l, max_l in volt_cells:
        lo_r, hi_r = _volt_ref.get(key, (0, 0))
        cur_l.config(text="N/A", fg=_CNA)
        min_l.config(text=f"{lo_r:.2f}V" if lo_r else "--", fg="#74839a")
        max_l.config(text=f"{hi_r:.2f}V" if hi_r else "--", fg="#74839a")

    # Temperature sub-table - probed via LHM/OHM if running
    mb_t_bdg, mb_t_cells = _live_table(mb_r, _t("my_pc.section_temperature"), [
        ("mb_sys",  "SYS"),
        ("mb_vrm",  "VRM"),
    ])
    mb_t_bdg.config(text="N/A", bg=_CNA)

    # Disk-space + fans strip (kept from original)
    _build_disk_fans_strip(mb_box)

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 2 - CPU
    # ═════════════════════════════════════════════════════════════════════════
    # "12th Gen Intel(R) Core(TM) i5-12400F" -> "Intel Core i5-12400F": the
    # cut at 28 characters used to end the header at "Core(TM) i"
    import re as _re
    _cpu_short = _re.sub(r"\(R\)|\(TM\)|\(tm\)|\b\d+(st|nd|rd|th) Gen\b|\bCPU\b|@.*$",
                         "", _cpu_name, flags=_re.I)
    _cpu_short = " ".join(_cpu_short.split())
    _cpu_short = _cpu_short if len(_cpu_short) <= 32 else _cpu_short[:31] + "…"
    _build_section_header(body, f"CPU  {_cpu_short}", "#3b82f6")

    cpu_outer = tk.Frame(body, bg="#101624",
                         highlightbackground="#1d2738", highlightthickness=1)
    cpu_outer.pack(fill="x", pady=(0, 2))

    cpu_top = tk.Frame(cpu_outer, bg="#101624")
    cpu_top.pack(fill="x", padx=1, pady=1)

    cpu_tl = tk.Frame(cpu_top, bg="#101624")
    cpu_tl.pack(side="left", fill="both", expand=True)
    tk.Frame(cpu_top, bg=DIV, width=3).pack(side="left", fill="y", padx=2)
    cpu_tr = tk.Frame(cpu_top, bg="#101624")
    cpu_tr.pack(side="left", fill="both", expand=True)

    cpu_t_bdg, cpu_t_cells = _live_table(cpu_tl, _t("my_pc.section_temp_est"), [
        ("cpu_pkg", "Package"),
        ("cpu_c0",  "Core #0"),
        ("cpu_c1",  "Core #1"),
        ("cpu_c2",  "Core #2"),
    ])
    cpu_clk_bdg, cpu_clk_cells = _live_table(cpu_tr, _t("my_pc.section_clocks") + " (MHz)", [
        ("cpu_cur",   _txt("Zegar", "Current")),
        ("cpu_boost", "Boost"),
        ("cpu_load",  "Load %"),
    ])

    cpu_bot = tk.Frame(cpu_outer, bg="#101624")
    cpu_bot.pack(fill="x", padx=1, pady=(0, 1))
    cpu_bl = tk.Frame(cpu_bot, bg="#101624")
    cpu_bl.pack(side="left", fill="both", expand=True, padx=(0, 2))
    cpu_br = tk.Frame(cpu_bot, bg="#101624")
    cpu_br.pack(side="left", fill="both", expand=True)

    cpu_pwr_bdg, cpu_pwr_cells = _live_table(cpu_bl, _t("my_pc.section_power_est"), [
        ("cpu_pwr", "Package W"),
        ("cpu_pl2", "PL2 limit"),
    ])
    cpu_use_bdg, cpu_use_cells = _live_table(cpu_br, _t("my_pc.section_usage_cores"), [
        ("cpu_pct",  "Total %"),
        ("cpu_cphy", _txt("Rdzenie", "Cores")),
    ])

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 3 - GPU
    # ═════════════════════════════════════════════════════════════════════════
    _gpu_label = (_gpu_name[:28] if _gpu_name else "Not detected")
    _build_section_header(body, f"GPU  {_gpu_label}", "#7c3aed")

    gpu_outer = tk.Frame(body, bg="#101624",
                         highlightbackground="#1d2738", highlightthickness=1)
    gpu_outer.pack(fill="x", pady=(0, 2))

    gpu_top = tk.Frame(gpu_outer, bg="#101624")
    gpu_top.pack(fill="x", padx=1, pady=1)
    gpu_tl = tk.Frame(gpu_top, bg="#101624")
    gpu_tl.pack(side="left", fill="both", expand=True)
    tk.Frame(gpu_top, bg=DIV, width=3).pack(side="left", fill="y", padx=2)
    gpu_tr = tk.Frame(gpu_top, bg="#101624")
    gpu_tr.pack(side="left", fill="both", expand=True)

    gpu_t_bdg, gpu_t_cells = _live_table(gpu_tl, _t("my_pc.section_temperature"), [
        ("gpu_temp", "Core"),
    ])
    gpu_u_bdg, gpu_u_cells = _live_table(gpu_tr, _t("my_pc.section_usage"), [
        ("gpu_load",  "GPU %"),
        ("gpu_mem_p", "VRAM %"),
    ])

    gpu_bot = tk.Frame(gpu_outer, bg="#101624")
    gpu_bot.pack(fill="x", padx=1, pady=(0, 1))
    gpu_bl = tk.Frame(gpu_bot, bg="#101624")
    gpu_bl.pack(side="left", fill="both", expand=True, padx=(0, 2))
    gpu_br = tk.Frame(gpu_bot, bg="#101624")
    gpu_br.pack(side="left", fill="both", expand=True)

    gpu_pwr_bdg, gpu_pwr_cells = _live_table(gpu_bl, _t("my_pc.section_power"), [
        ("gpu_w",   "Draw W"),
        ("gpu_tdp", "TDP W"),
    ])
    gpu_clk_bdg, gpu_clk_cells = _live_table(gpu_br, _t("my_pc.section_clocks"), [
        ("gpu_gr",  "Core MHz"),
        ("gpu_mem", "Mem  MHz"),
    ])

    # ═════════════════════════════════════════════════════════════════════════
    # SECTION 4 - DISK  (full-width grid layout, single Overload threshold)
    # ═════════════════════════════════════════════════════════════════════════
    _build_section_header(body, _t("my_pc.section_disk"), "#0d9488")

    disk_outer = tk.Frame(body, bg="#101624",
                          highlightbackground="#1d2738", highlightthickness=1)
    disk_outer.pack(fill="x", pady=(0, 4))

    # Full-width column header using grid
    disk_hdr = tk.Frame(disk_outer, bg="#0b101a")
    disk_hdr.pack(fill="x")
    disk_hdr.columnconfigure(0, weight=2)   # Drive letter
    disk_hdr.columnconfigure(1, weight=4)   # Used GB
    disk_hdr.columnconfigure(2, weight=4)   # Free GB
    disk_hdr.columnconfigure(3, weight=3)   # Total
    disk_hdr.columnconfigure(4, weight=2)   # %
    disk_hdr.columnconfigure(5, weight=3)   # Status
    for col_i, txt in enumerate([
        _t("my_pc.disk_drive"), _t("my_pc.disk_used"), _t("my_pc.disk_free"),
        _t("my_pc.disk_total"), _t("my_pc.disk_pct"), _t("my_pc.disk_status"),
    ]):
        tk.Label(disk_hdr, text=txt, bg="#0b101a",
                 fg="#8593a8", font=(_HDR, 7),
                 anchor="center").grid(row=0, column=col_i, sticky="ew", padx=1, pady=1)

    # Disk models from the warmed hardware identity - the second blocking
    # `wmic` in this build path (2026-07-18), same 3 s timeout on the UI
    # thread. hardware_detector already enumerated the drives at startup.
    _disk_models: dict = {}
    try:
        from core.hardware_detector import get_hardware_detector as _ghd
        _det2 = _ghd()
        if getattr(_det2, "is_ready", False):
            _drv = (_det2.get_data().get("storage") or {}).get("drives", [])
            for _i, _d in enumerate(_drv):
                _m = (_d.get("model") or "").strip()
                if _m:
                    _disk_models[_i] = _m[:16]
    except Exception:
        pass

    # Build one row per partition - full-width grid, live label refs
    disk_rows: list = []
    if psutil:
        for _pidx, _part in enumerate(psutil.disk_partitions()):
            try:
                _u = psutil.disk_usage(_part.mountpoint)
            except (PermissionError, OSError):
                continue
            _letter = _part.device.rstrip("\\")
            _pct    = _u.percent
            # Single threshold: 88% -> Overload (orange)
            _pc  = "#f59e0b" if _pct >= 88 else "#10b981"
            _bt  = "Overload" if _pct >= 88 else "OK"
            _bb  = "#f59e0b" if _pct >= 88 else "#10b981"

            _row = tk.Frame(disk_outer, bg="#101624")
            _row.pack(fill="x")
            _row.columnconfigure(0, weight=2)
            _row.columnconfigure(1, weight=4)
            _row.columnconfigure(2, weight=4)
            _row.columnconfigure(3, weight=3)
            _row.columnconfigure(4, weight=2)
            _row.columnconfigure(5, weight=3)

            tk.Label(_row, text=_letter, bg="#101624", fg="#8896a8",
                     font=(_BODY, 7), anchor="center").grid(
                row=0, column=0, sticky="ew", padx=1, pady=1)
            _used_l = tk.Label(_row, text=f"{_u.used/1e9:.1f}",
                               bg="#0b101a", fg=_CN,
                               font=(_BODY, 7, "bold"), anchor="center")
            _used_l.grid(row=0, column=1, sticky="ew", padx=1)
            _free_l = tk.Label(_row, text=f"{_u.free/1e9:.1f}",
                               bg="#0b101a", fg=_CN,
                               font=(_BODY, 7, "bold"), anchor="center")
            _free_l.grid(row=0, column=2, sticky="ew", padx=1)
            _tot_l  = tk.Label(_row, text=f"{_u.total/1e9:.1f}",
                               bg="#0b101a", fg=_CNA,
                               font=(_BODY, 7), anchor="center")
            _tot_l.grid(row=0, column=3, sticky="ew", padx=1)
            _pct_l  = tk.Label(_row, text=f"{_pct:.0f}%",
                               bg="#0b101a", fg=_pc,
                               font=(_BODY, 7, "bold"), anchor="center")
            _pct_l.grid(row=0, column=4, sticky="ew", padx=1)
            _bdg_l  = tk.Label(_row, text=_bt,
                               font=(_BODY, 7, "bold"),
                               bg=_bb, fg="#ffffff", anchor="center")
            _bdg_l.grid(row=0, column=5, sticky="ew", padx=2, pady=1)
            disk_rows.append((_letter, _used_l, _free_l, _tot_l, _pct_l, _bdg_l))

    mb_box.pack(fill="x")

    # ═════════════════════════════════════════════════════════════════════════
    # LIVE REFRESH  (every 2 s, main thread via after())
    # ═════════════════════════════════════════════════════════════════════════
    def _refresh():
        try:
            if not body.winfo_exists():
                return
            # Keep-alive (Phase 2): the frame EXISTS while hidden - skip the
            # sensor work and idle at 3 s until it is viewable again. Data
            # catches up on the first visible tick.
            if not body.winfo_viewable():
                parent.after(3000, _refresh)
                return

            # ── CPU data ──────────────────────────────────────────────────
            cpu_load  = _cpu_pct("yourpc")
            # the real clock from the live collector (psutil gives the base
            # clock on Windows: "2500 MHz" and a false LOW badge, 2026-11-20)
            try:
                from hck_gpt.data.live_sensors import get as _ls_get
                _live_mhz = float(_ls_get("cpu_mhz", -1) or -1)
                _live_t = float(_ls_get("cpu_temp", -1) or -1)
                _live_src = _ls_get("cpu_temp_src", "")
            except Exception:
                _live_mhz, _live_t, _live_src = -1.0, -1.0, ""
            freq      = psutil.cpu_freq()
            cur_mhz   = _live_mhz if _live_mhz > 0 else (freq.current if freq else _cpu_prof["base"])
            boost_mhz = _cpu_prof["boost"]
            tj        = _cpu_prof["tj"]
            pl2       = _cpu_prof["pl2"]
            tdp       = _cpu_prof["tdp"]

            # Temperature estimate (no sensor driver on most Windows systems)
            # Calibrated: idle 38°C, scales linearly to ~85% Tj at 100% load
            cpu_t = 38.0 + (cpu_load / 100.0) * (tj * 0.85 - 38.0)
            # measured by LibreHardwareMonitor when it runs (phase 0): then
            # the table shows the sensor and drops "(est.)" from its title
            _measured = _live_src == "sensor" and _live_t > 0
            if _measured:
                cpu_t = _live_t
            try:
                _title = cpu_t_bdg.master.winfo_children()[0]
                _title.config(text=_t("my_pc.section_temperature") if _measured
                              else _t("my_pc.section_temp_est"))
            except Exception:
                pass

            # Power estimate: idle ~8 W, scales with load up to PL2
            cpu_w = 8.0 + (cpu_load / 100.0) * (pl2 - 8.0) * 0.92

            def fmt_c(v):   return f"{v:.0f}C"
            def fmt_mhz(v): return f"{int(v)}"
            def fmt_w(v):   return f"{v:.0f}W"
            def fmt_p(v):   return f"{v:.0f}%"

            col_t  = lambda v: _ct(v, tj)
            col_w  = lambda v: _cw(v, pl2)

            # Temperature rows - package + 3 cores (same estimate; no per-core sensor)
            for key, cur_l, min_l, max_l in cpu_t_cells:
                _upd(key, cur_l, min_l, max_l, cpu_t, fmt_c, col_t)
            bt, bb = _badge_t(cpu_t, tj)
            cpu_t_bdg.config(text=bt, bg=bb)

            # Clock rows
            for key, cur_l, min_l, max_l in cpu_clk_cells:
                if key == "cpu_cur":
                    _upd(key, cur_l, min_l, max_l, cur_mhz, fmt_mhz,
                         lambda v: _CN if v >= boost_mhz * 0.70 else _CWN)
                elif key == "cpu_boost":
                    cur_l.config(text=fmt_mhz(boost_mhz), fg=_CNA)
                    min_l.config(text=fmt_mhz(_cpu_prof["base"]), fg=_CNA)
                    max_l.config(text=fmt_mhz(boost_mhz), fg=_CNA)
                elif key == "cpu_load":
                    _upd(key, cur_l, min_l, max_l, cpu_load, fmt_p, _cp)
            # Clock badge: throttle warning
            ratio = cur_mhz / max(boost_mhz, 1)
            if ratio < 0.45:
                cpu_clk_bdg.config(text="THROTTLE", bg=_CCR)
            elif ratio < 0.65:
                cpu_clk_bdg.config(text="LOW", bg=_CYL)
            else:
                cpu_clk_bdg.config(text="OK", bg=_COK)

            # Power rows
            for key, cur_l, min_l, max_l in cpu_pwr_cells:
                if key == "cpu_pwr":
                    _upd(key, cur_l, min_l, max_l, cpu_w, fmt_w, col_w)
                elif key == "cpu_pl2":
                    cur_l.config(text=f"{pl2}W",  fg=_CNA)
                    min_l.config(text=f"{tdp}W",  fg=_CNA)
                    max_l.config(text=f"{pl2}W",  fg=_CNA)
            bt, bb = _badge_w(cpu_w, pl2)
            cpu_pwr_bdg.config(text=bt, bg=bb)

            # Usage rows
            for key, cur_l, min_l, max_l in cpu_use_cells:
                if key == "cpu_pct":
                    _upd(key, cur_l, min_l, max_l, cpu_load, fmt_p, _cp)
                elif key == "cpu_cphy":
                    n_p = psutil.cpu_count(logical=False) or _cpu_prof["cores"]
                    n_l = psutil.cpu_count(logical=True)  or n_p * 2
                    cur_l.config(text=str(n_p), fg=_CNA)
                    min_l.config(text=str(n_l), fg=_CNA)
                    max_l.config(text="threads", fg="#74839a")
            bp, bb = _badge_p(cpu_load)
            cpu_use_bdg.config(text=bp, bg=bb)

            # ── GPU data ──────────────────────────────────────────────────
            smi = _fetch_gpu_smi()
            if smi.get("ok"):
                gt   = smi["temp"]
                gl   = smi["usage"]
                gmu  = smi["mem_used"]
                gmt  = smi["mem_total"]
                gmp  = (gmu / max(gmt, 1)) * 100.0
                gpw  = smi["power"]
                gcgr = smi["clk_gr"]
                gcmm = smi["clk_mem"]
                gtj  = _gpu_prof["tj"]
                gtdp = _gpu_prof["tdp"]

                for key, cur_l, min_l, max_l in gpu_t_cells:
                    _upd(key, cur_l, min_l, max_l, gt, fmt_c, lambda v: _ct(v, gtj))
                bt, bb = _badge_t(gt, gtj)
                gpu_t_bdg.config(text=bt, bg=bb)

                for key, cur_l, min_l, max_l in gpu_u_cells:
                    if key == "gpu_load":
                        _upd(key, cur_l, min_l, max_l, gl, fmt_p, _cp)
                    elif key == "gpu_mem_p":
                        lo_m, hi_m = _track_sensor("gpu_mem_p", gmp)
                        cur_l.config(text=f"{gmp:.0f}%", fg=_cp(gmp))
                        min_l.config(text=f"{lo_m:.0f}%",          fg=_CNA)
                        max_l.config(text=f"{hi_m:.0f}%",          fg=_CNA if _cp(hi_m) == _CN else _CWN)
                bp, bb = _badge_p(max(gl, gmp))
                gpu_u_bdg.config(text=bp, bg=bb)

                for key, cur_l, min_l, max_l in gpu_pwr_cells:
                    if key == "gpu_w":
                        _upd(key, cur_l, min_l, max_l, gpw, fmt_w,
                             lambda v: _cw(v, gtdp))
                    elif key == "gpu_tdp":
                        cur_l.config(text=f"{gtdp}W", fg=_CNA)
                        min_l.config(text="TDP",       fg="#74839a")
                        max_l.config(text=f"{gtdp}W", fg=_CNA)
                bw, bb = _badge_w(gpw, gtdp)
                gpu_pwr_bdg.config(text=bw, bg=bb)

                for key, cur_l, min_l, max_l in gpu_clk_cells:
                    if key == "gpu_gr":
                        _upd(key, cur_l, min_l, max_l, float(gcgr),
                             lambda v: f"{int(v)}MHz", lambda v: _CN)
                    elif key == "gpu_mem":
                        _upd(key, cur_l, min_l, max_l, float(gcmm),
                             lambda v: f"{int(v)}MHz", lambda v: _CN)
                gpu_clk_bdg.config(text="OK", bg=_COK)
            else:
                for _cells in [gpu_t_cells, gpu_u_cells, gpu_pwr_cells, gpu_clk_cells]:
                    for _, c, mn, mx in _cells:
                        c.config(text="N/A", fg=_CNA)
                        mn.config(text="--",  fg=_CNA)
                        mx.config(text="--",  fg=_CNA)
                for _b in [gpu_t_bdg, gpu_u_bdg, gpu_pwr_bdg, gpu_clk_bdg]:
                    _b.config(text="N/A", bg=_CNA)

            # ── Motherboard sensors (LHM/OHM probe) ──────────────────────
            mb_data = _fetch_mb_sensors()
            mb_live = mb_data.get("source", "") != ""
            _mb_src  = mb_data.get("source", "")
            if mb_live != bool(mb_outer.winfo_manager()):
                a, b = (mb_outer, mb_none) if mb_live else (mb_none, mb_outer)
                a.pack(fill="x", pady=(0, 2), after=b if b.winfo_manager() else None)
                b.pack_forget()

            # Voltage cells
            _v_map = {"+12V": "volt_12v", "+5V": "volt_5v", "+3.3V": "volt_33v"}
            any_volt_live = False
            for key, cur_l, min_l, max_l in volt_cells:
                mb_key = _v_map.get(key)
                if mb_key and mb_live:
                    v = mb_data.get(mb_key, -1.0)
                    if v > 0:
                        spec = _VOLT_SPEC.get(key, {})
                        lo_w = spec.get("lo_w", 0)
                        hi_w = spec.get("hi_w", 99)
                        lo_h = spec.get("lo", 0)
                        hi_h = spec.get("hi", 99)
                        if v < lo_h or v > hi_h:
                            vc = _CCR
                        elif v < lo_w or v > hi_w:
                            vc = _CWN
                        else:
                            vc = _CN
                        lo_s, hi_s = _track_sensor(key, v)
                        cur_l.config(text=f"{v:.2f}V", fg=vc)
                        min_l.config(text=f"{lo_s:.2f}V", fg=_CLB if lo_s < v * 0.99 else _CNA)
                        max_l.config(text=f"{hi_s:.2f}V", fg=_CWN if hi_s > v * 1.01 else _CNA)
                        any_volt_live = True

            if any_volt_live:
                # Determine overall voltage badge
                all_ok = all(
                    (mb_data.get(mk, -1) > _VOLT_SPEC.get(vk, {}).get("lo_w", 0)
                     and mb_data.get(mk, -1) < _VOLT_SPEC.get(vk, {}).get("hi_w", 99))
                    for vk, mk in _v_map.items() if mb_data.get(mk, -1) > 0
                )
                volt_bdg.config(text="OK" if all_ok else "WARN",
                                bg=_COK if all_ok else _CYL)
            # else: keep N/A shown at build time

            # Temperature cells
            _t_map = {"mb_sys": "temp_sys", "mb_vrm": "temp_vrm"}
            for key, cur_l, min_l, max_l in mb_t_cells:
                mb_key = _t_map.get(key)
                if mb_key and mb_live:
                    tv = mb_data.get(mb_key, -1.0)
                    if tv > 0:
                        tc = _ct(tv, 105)  # MB Tj ~105°C typical
                        lo_t, hi_t = _track_sensor(key, tv)
                        cur_l.config(text=f"{tv:.0f}C", fg=tc)
                        min_l.config(text=f"{lo_t:.0f}C", fg=_CLB if lo_t < tv * 0.97 else _CNA)
                        max_l.config(text=f"{hi_t:.0f}C",
                                     fg=_CCR if _ct(hi_t, 105) == _CCR else
                                        (_CWN if _ct(hi_t, 105) == _CWN else _CNA))
            if mb_live:
                tv_sys = mb_data.get("temp_sys", -1.0)
                tv_vrm = mb_data.get("temp_vrm", -1.0)
                worst_t = max(tv_sys, tv_vrm)
                bt_mb, bb_mb = _badge_t(worst_t, 105)
                mb_t_bdg.config(text=bt_mb, bg=bb_mb)

            # ── Disk data ─────────────────────────────────────────────────
            disk_snap: dict = {}
            for (letter, used_l, free_l, tot_l, pct_l, bdg_l) in disk_rows:
                try:
                    _mp = letter if letter.endswith("\\") else letter + "\\"
                    u   = psutil.disk_usage(_mp)
                    pc  = u.percent
                    # Single threshold: 88%+ = Overload (orange), else OK (green)
                    _pc  = "#f59e0b" if pc >= 88 else "#10b981"
                    used_l.config(text=f"{u.used/1e9:.1f}", fg=_CN)
                    free_l.config(text=f"{u.free/1e9:.1f}",
                                  fg="#f59e0b" if pc >= 88 else _CN)
                    tot_l.config( text=f"{u.total/1e9:.1f}", fg=_CNA)
                    pct_l.config( text=f"{pc:.0f}%",          fg=_pc)
                    bdg_t  = "Overload" if pc >= 88 else "OK"
                    bdg_bg = "#f59e0b"  if pc >= 88 else "#10b981"
                    bdg_l.config(text=bdg_t, bg=bdg_bg)
                    disk_snap[_mp] = {
                        "used_gb": round(u.used / 1e9, 1),
                        "free_gb": round(u.free / 1e9, 1),
                        "total_gb": round(u.total / 1e9, 1),
                        "pct":     round(pc, 1),
                    }
                except Exception:
                    pass

            # ── Push to live_sensors bridge ───────────────────────────────
            if _HAS_LS:
                # CONSUMER-ONLY RULE: core.live_collector is the single
                # producer of live sensor keys (cpu_load/temp+src, gpu_*,
                # mb_*, disks). This page used to push its ESTIMATED cpu_t
                # onto the bus WITHOUT the cpu_temp_src honesty flag, racing
                # the collector every 2 s - estimated temps could leak past
                # the honesty guard into history/learning while My PC was
                # open. The page now contributes ONLY the spec enrichment
                # that comes from its CPU/GPU knowledge base (no live
                # metric ever), plus the documented session_hist merge.
                _ls.update({
                    "cpu_tdp":     float(tdp),
                    "cpu_pl2":     float(pl2),
                    "cpu_name":    _cpu_name,
                    "gpu_tdp":     float(_gpu_prof["tdp"]),
                    "session_hist": {**(_ls.get("session_hist") or {}),
                                     **{k: list(v) for k, v in _SESSION_HIST.items()}},
                })

        except Exception:
            pass

        # Schedule next tick
        try:
            if parent.winfo_exists():
                parent.after(2000, _refresh)
        except Exception:
            pass

    # First paint after layout is ready
    body.after(150, _refresh)


def _txt(pl: str, en: str) -> str:
    from utils.i18n import get_lang
    return en if get_lang() == "en" else pl


def _build_section_header(parent, text, color):
    """A name with its colour beside it."""
    row = tk.Frame(parent, bg="#0a0e14")
    row.pack(fill="x", pady=(5, 3))
    tk.Frame(row, bg=color, width=3, height=14).pack(side="left", padx=(1, 7))
    tk.Label(row, text=text, font=(_HDR, 9, "bold"), bg="#0a0e14", fg="#f1f5f9", anchor="w").pack(side="left")


def _build_disk_fans_strip(parent):
    """SPACE and BODY FANS info strips (ProInfoTable style)"""
    strip_frame = tk.Frame(parent, bg="#101624", highlightbackground="#1d2738",
                           highlightthickness=1)
    strip_frame.pack(fill="x", pady=(0, 3))

    # DISK SPACE
    space = tk.Frame(strip_frame, bg="#101624", height=16)
    space.pack(fill="x", pady=(1, 0))
    space.pack_propagate(False)
    tk.Label(space, text=_t("my_pc.section_space"), font=(_BODY, 7, "bold"),
             bg="#101624", fg="#fbbf24").pack(side="left", padx=8)
    tk.Label(space, text="|", font=(_BODY, 7), bg="#101624", fg="#8a97ab").pack(side="left", padx=2)

    if psutil:
        try:
            for part in psutil.disk_partitions()[:4]:
                try:
                    usage = psutil.disk_usage(part.mountpoint)
                    pct = int(usage.percent)
                    color = "#ef4444" if pct > 90 else "#f59e0b" if pct > 75 else "#10b981"
                    tk.Label(space, text=f"{part.device[0]}:/ {pct}%", font=(_BODY, 7, "bold"),
                             bg="#101624", fg=color).pack(side="left", padx=5)
                except Exception:
                    pass
        except Exception:
            pass

    # BODY FANS
    fans = tk.Frame(strip_frame, bg="#101624", height=16)
    fans.pack(fill="x", pady=(1, 1))
    fans.pack_propagate(False)
    tk.Label(fans, text=_t("my_pc.section_fans"), font=(_BODY, 7, "bold"),
             bg="#101624", fg="#fbbf24").pack(side="left", padx=8)
    tk.Label(fans, text="|", font=(_BODY, 7), bg="#101624", fg="#8a97ab").pack(side="left", padx=2)
    # Measured fans only (2026-11-14). This strip used to print two literals,
    # "CPU 560 RPM" and "BODYFAN 990 RPM", on every machine.
    try:
        from core import fan_sensors as _fan_sensors
        _fans_now = _fan_sensors.measured()
    except Exception:
        _fans_now = []
    if _fans_now:
        for _f in _fans_now[:4]:
            tk.Label(fans, text=f"{_f['name'][:14]} {_f['rpm']} RPM",
                     font=(_BODY, 7), bg="#101624",
                     fg="#ffffff").pack(side="left", padx=6)
    else:
        tk.Label(fans, text=_t("fan_control.strip_no_sensor", "no fan sensor"),
                 font=(_BODY, 7), bg="#101624",
                 fg="#8d97a8").pack(side="left", padx=6)


def _export_health_report():
    import json, datetime, subprocess as _sp
    try:
        report = {"generated_at": datetime.datetime.now().isoformat()}
        try:
            from core.hardware_detector import get_hardware_detector
            det = get_hardware_detector()
            if det.is_ready:
                report["hardware"] = det.get_data()
        except Exception:
            pass
        try:
            import psutil as _psu
            report["cpu_pct"] = _psu.cpu_percent(interval=0.1)
            mem = _psu.virtual_memory()
            report["ram_used_gb"] = round(mem.used / 1024 ** 3, 2)
            report["ram_total_gb"] = round(mem.total / 1024 ** 3, 2)
            report["ram_pct"] = mem.percent
            report["uptime_sec"] = int(__import__("time").time() - _psu.boot_time())
        except Exception:
            pass

        try:
            from utils.paths import APP_DIR as _APP_DIR
        except Exception:
            _APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__))))
        cache_dir = os.path.join(_APP_DIR, "data", "cache")
        os.makedirs(cache_dir, exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = os.path.join(cache_dir, f"health_report_{ts}.json")
        from utils.prefs_io import save_json
        # default=str turns dates and other objects into text first
        save_json(path, json.loads(json.dumps(report, default=str)))

        # Open folder in explorer so user can see the file
        _sp.Popen([win_tool("explorer"), "/select,", path])
    except Exception as ex:
        print(f"[Export] Failed: {ex}")


def _open_stability_tests(self):
    """The Stability Tests became the Benchmark page (2.0.0)."""
    self._switch_to_page("benchmark")


def _show_full_table_popup(self, parent):
    popup = tk.Toplevel(parent)
    popup.title("Full Hardware Info")
    popup.geometry("760x700")
    popup.configure(bg="#0a0e27")
    popup.attributes("-topmost", True)

    popup.update_idletasks()
    x = parent.winfo_rootx() + 50
    y = parent.winfo_rooty() + 20
    popup.geometry(f"+{x}+{y}")

    header = tk.Frame(popup, bg="#1e3a5f")
    header.pack(fill="x")
    tk.Label(header, text=_t("my_pc.full_hw_table"), font=(_HDR, 11),
             bg="#1e3a5f", fg="#ffffff", pady=8).pack(side="left", padx=10)

    close_btn = tk.Label(header, text="X", font=(_BODY, 12, "bold"),
                         bg="#1e3a5f", fg="#ffffff", padx=10, cursor="hand2")
    close_btn.pack(side="right", pady=5)
    close_btn.bind("<Button-1>", lambda e=None: popup.destroy())
    close_btn.bind("<Enter>", lambda e=None: close_btn.config(fg="#ef4444"))
    close_btn.bind("<Leave>", lambda e=None: close_btn.config(fg="#ffffff"))

    content = tk.Frame(popup, bg="#0a0e27")
    content.pack(fill="both", expand=True, padx=5, pady=5)

    if ProInfoTable:
        try:
            table = ProInfoTable(content, app=self)
            table.pack(fill="both", expand=True)
        except Exception as e:
            tk.Label(content, text=f"Error: {e}", font=(_BODY, 10),
                    bg="#0a0e27", fg="#ef4444").pack(pady=50)
    else:
        tk.Label(content, text=_t("my_pc.hw_table_unavailable"),
                font=(_BODY, 10), bg="#0a0e27", fg="#8d97a8").pack(pady=50)


# ─────────────────────────────────────────────────────────────────────────────
# SHARED HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _make_scroll_frame(parent):
    """Returns (scrollable_frame, canvas) with mouse-wheel and full-width support."""
    BG = "#0a0e14"
    canvas = tk.Canvas(parent, bg=BG, highlightthickness=0)
    from ui.components.slim_scroll import SlimScroll
    sb = SlimScroll(parent, canvas.yview, bg=canvas.cget("bg"))
    sf = tk.Frame(canvas, bg=BG)
    sf.bind("<Configure>", lambda e=None: canvas.configure(scrollregion=canvas.bbox("all")))
    win_id = canvas.create_window((0, 0), window=sf, anchor="nw")
    canvas.configure(yscrollcommand=sb.set)

    # Keep inner frame as wide as the canvas
    canvas.bind("<Configure>", lambda e=None: canvas.itemconfig(win_id, width=e.width - 2))

    def _mw(event):
        try:
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass
    # No add="+": overwrite the previous page's global wheel handler instead
    # of stacking a dead one per page visit.
    canvas.bind_all("<MouseWheel>", _mw)

    sb.pack(side="right", fill="y")
    canvas.pack(side="left", fill="both", expand=True)
    return sf, canvas


def _empty_state(parent, icon, title, subtitle=""):
    """Professional centered empty/degraded-state card. Used when a tab has
    no data to show (clean system, failed probe) so it never renders blank."""
    BG = "#0a0e14"
    wrap = tk.Frame(parent, bg=BG)
    wrap.pack(fill="both", expand=True, pady=44)
    inner = tk.Frame(wrap, bg="#0f1522",
                     highlightbackground="#1e2535", highlightthickness=1)
    inner.pack(pady=6, ipadx=26, ipady=20)
    tk.Label(inner, text=icon, font=(_BODY, 26), bg="#0f1522",
             fg="#717f97").pack()
    tk.Label(inner, text=title, font=(_HDR, 11, "bold"), bg="#0f1522",
             fg="#cbd5e1").pack(pady=(8, 2))
    if subtitle:
        tk.Label(inner, text=subtitle, font=(_BODY, 8), bg="#0f1522",
                 fg="#8d97a8", wraplength=320, justify="center").pack()
    return wrap


def _sec_hdr(parent, text):
    """Section divider with bold Inter heading."""
    row = tk.Frame(parent, bg="#0a0e14")
    row.pack(fill="x", padx=8, pady=(7, 2))
    tk.Label(row, text=text, font=(_BODY, 7, "bold"),
             bg="#0a0e14", fg="#8a97ab").pack(side="left")
    tk.Frame(row, bg="#1e2535", height=1).pack(side="left", fill="x", expand=True, padx=8)


def _spec_row(parent, label, value, value_color="#e2e8f0", bg="#1a1d24"):
    """Single key-value row inside a card."""
    row = tk.Frame(parent, bg=bg)
    row.pack(fill="x", padx=6, pady=0)
    tk.Label(row, text=label, font=(_BODY, 7), bg=bg,
             fg="#8d97a8", anchor="w", width=16).pack(side="left")
    tk.Label(row, text=value, font=(_BODY, 7, "bold"), bg=bg,
             fg=value_color, anchor="w").pack(side="left")


def _card(parent, title, icon, accent="#3b82f6", width=None):
    """Titled card frame. Returns inner frame."""
    outer = tk.Frame(parent, bg="#1a1d24",
                     highlightbackground="#2a2d34", highlightthickness=1)
    if width:
        outer.config(width=width)
        outer.pack_propagate(False)

    hdr = tk.Frame(outer, bg=accent, height=18)
    hdr.pack(fill="x")
    hdr.pack_propagate(False)
    tk.Label(hdr, text=f"{icon} {title}", font=(_BODY, 7, "bold"),
             bg=accent, fg="#ffffff", padx=6).pack(side="left", fill="y")

    inner = tk.Frame(outer, bg="#1a1d24")
    inner.pack(fill="both", expand=True, pady=2)
    return outer, inner


# ─────────────────────────────────────────────────────────────────────────────
# HEALTH TAB
# ─────────────────────────────────────────────────────────────────────────────

def _build_health(self, parent):
    """Health tab - live component health overview, uptime, recent events."""
    BG = "#0a0e14"
    sf, _ = _make_scroll_frame(parent)
    refs = {}

    # ── Row 1: 4 metric cards ─────────────────────────────
    _sec_hdr(sf, _t("my_pc.section_component_status"))
    cards_row = tk.Frame(sf, bg=BG)
    cards_row.pack(fill="x", padx=8, pady=2)

    _card_defs = [
        ("cpu_temp", "CPU TEMP", "🔥"),
        ("gpu_temp", "GPU TEMP", "🖥"),
        ("ram_pct",  "RAM",      "💾"),
        ("disk_pct", "DISK",     "🗄"),
    ]
    for key, label, icon in _card_defs:
        col = tk.Frame(cards_row, bg="#1a1d24",
                       highlightbackground="#2a2d34", highlightthickness=1)
        col.pack(side="left", fill="both", expand=True, padx=2)
        tk.Label(col, text=icon, font=(_BODY, 13), bg="#1a1d24",
                 fg="#94a3b8").pack(pady=(5, 0))
        tk.Label(col, text=label, font=(_BODY, 7, "bold"),
                 bg="#1a1d24", fg="#8593a8").pack()
        val_lbl = tk.Label(col, text="-", font=(_BODY, 13, "bold"),
                           bg="#1a1d24", fg="#10b981")
        val_lbl.pack(pady=(1, 0))
        status_lbl = tk.Label(col, text=" ", font=(_BODY, 7),
                               bg="#1a1d24", fg="#8d97a8", pady=3)
        status_lbl.pack()
        refs[key] = (val_lbl, status_lbl)

    # ── The health centre (2026-11-20): a score from the event log, drives,
    # temperatures in games, memory, the graphics driver and startup ─────
    try:
        from ui.components.health_center import build_health_center
        build_health_center(sf, self)
    except Exception as _e:
        print(f"[MyPC] health centre: {_e}")

    # ── Row 2: uptime panel ────────────────────────────────
    _sec_hdr(sf, _t("my_pc.section_health_uptime"))
    mid_row = tk.Frame(sf, bg=BG)
    mid_row.pack(fill="x", padx=8, pady=2)

    # (the "HEALTH SCORE" gauge here was a formula on the live load; the
    # health centre above scores what is known, 2026-11-20)

    # Uptime + alerts (right)
    right_col = tk.Frame(mid_row, bg=BG)
    right_col.pack(side="left", fill="both", expand=True)

    up_card = tk.Frame(right_col, bg="#1a1d24",
                       highlightbackground="#2a2d34", highlightthickness=1)
    up_card.pack(fill="x", pady=(0, 3))
    tk.Label(up_card, text=_t("my_pc.uptime"), font=(_BODY, 7, "bold"),
             bg="#1a1d24", fg="#8593a8", pady=2).pack(anchor="w", padx=8)
    for key, label in [
        ("session_up",  _t("my_pc.uptime_session")),
        ("lifetime_up", _t("my_pc.uptime_lifetime")),
    ]:
        row = tk.Frame(up_card, bg="#1a1d24")
        row.pack(fill="x", padx=8, pady=1)
        tk.Label(row, text=label, font=(_BODY, 7), bg="#1a1d24",
                 fg="#8d97a8", width=18, anchor="w").pack(side="left")
        lbl = tk.Label(row, text="-", font=(_BODY, 7, "bold"),
                       bg="#1a1d24", fg="#94a3b8")
        lbl.pack(side="left")
        refs[key] = lbl
    tk.Frame(up_card, bg="#1a1d24", height=3).pack()

    # Alerts summary
    alerts_card = tk.Frame(right_col, bg="#1a1d24",
                           highlightbackground="#2a2d34", highlightthickness=1)
    alerts_card.pack(fill="x")
    tk.Label(alerts_card, text=_t("my_pc.alerts_24h"), font=(_BODY, 7, "bold"),
             bg="#1a1d24", fg="#8593a8", pady=2).pack(anchor="w", padx=8)
    alerts_row = tk.Frame(alerts_card, bg="#1a1d24")
    alerts_row.pack(fill="x", padx=8, pady=(0, 4))
    for key, label, color in [
        ("alerts_critical", _t("my_pc.alert_critical"), "#ef4444"),
        ("alerts_warning",  _t("my_pc.alert_warning"),  "#f59e0b"),
        ("alerts_info",     _t("my_pc.alert_info"),     "#6b7280"),
    ]:
        col_f = tk.Frame(alerts_row, bg="#1a1d24")
        col_f.pack(side="left", padx=8)
        cnt_lbl = tk.Label(col_f, text="-", font=(_BODY, 13, "bold"),
                           bg="#1a1d24", fg=color)
        cnt_lbl.pack()
        tk.Label(col_f, text=label, font=(_BODY, 7), bg="#1a1d24",
                 fg="#8d97a8").pack()
        refs[key] = cnt_lbl

    # ── Row 3: Recent events table ─────────────────────────
    _sec_hdr(sf, _t("my_pc.section_recent_events"))
    events_outer = tk.Frame(sf, bg="#0f1117",
                            highlightbackground="#2a2d34", highlightthickness=1)
    events_outer.pack(fill="x", padx=8, pady=2)

    hdr_bar = tk.Frame(events_outer, bg="#111827")
    hdr_bar.pack(fill="x")
    for col_txt, col_w in [
        (_t("my_pc.events_col_time"), 10), (_t("my_pc.events_col_sev"), 8),
        (_t("my_pc.events_col_metric"), 10), (_t("my_pc.events_col_desc"), 36),
    ]:
        tk.Label(hdr_bar, text=col_txt, font=(_BODY, 7, "bold"),
                 bg="#111827", fg="#8593a8", width=col_w, anchor="w").pack(side="left", padx=2)

    refs["events_outer"] = events_outer
    refs["events_populated"] = False

    # ── Live refresh loop ──────────────────────────────────
    def _refresh():
        if not parent.winfo_exists():
            return
        try:
            # Keep-alive (Phase 2): idle while the frame is hidden
            if not parent.winfo_viewable():
                parent.after(3000, _refresh)
                return
        except Exception:
            return
        try:
            _health_refresh(refs)
        except Exception:
            pass
        parent.after(2000, _refresh)

    parent.after(300, _refresh)


def _health_refresh(refs):
    """Update all health tab widgets. Called on the main thread via after()."""
    try:
        import psutil as _psu
        cpu_pct = _psu.cpu_percent(interval=None)
        mem = _psu.virtual_memory()
        ram_pct = mem.percent
    except Exception:
        cpu_pct, ram_pct = 0.0, 0.0

    try:
        from core.hardware_sensors import get_cpu_temp, get_gpu_temp
        cpu_temp = get_cpu_temp() or (35 + cpu_pct * 0.4)
        gpu_temp = get_gpu_temp()
    except Exception:
        cpu_temp = 35 + cpu_pct * 0.4
        gpu_temp = 0.0

    disk_pct = 0.0
    try:
        import psutil as _psu2
        for p in _psu2.disk_partitions():
            try:
                u = _psu2.disk_usage(p.mountpoint)
                if u.percent > disk_pct:
                    disk_pct = u.percent
            except Exception:
                pass
    except Exception:
        pass

    def _temp_col(t):
        if t >= 90: return "#ef4444"
        if t >= 85: return "#f97316"
        if t >= 70: return "#fbbf24"
        return "#10b981"

    def _pct_col(p):
        if p >= 95: return "#ef4444"
        if p >= 85: return "#f97316"
        if p >= 75: return "#fbbf24"
        return "#10b981"

    def _temp_status(t):
        if t >= 90: return _lw("CRITICAL")
        if t >= 85: return _lw("HOT")
        if t >= 70: return _lw("WARM")
        return _lw("COOL")

    def _pct_status(p):
        if p >= 95: return _lw("CRITICAL")
        if p >= 85: return _lw("HIGH")
        if p >= 75: return _lw("MODERATE")
        return _lw("NORMAL")

    card_vals = {
        "cpu_temp": (f"{cpu_temp:.0f}°C", _temp_col(cpu_temp), _temp_status(cpu_temp)),
        "gpu_temp": (f"{gpu_temp:.0f}°C" if gpu_temp else "N/A",
                     _temp_col(gpu_temp) if gpu_temp else "#6b7280",
                     _temp_status(gpu_temp) if gpu_temp else _lw("N/A")),
        "ram_pct":  (f"{ram_pct:.0f}%", _pct_col(ram_pct), _pct_status(ram_pct)),
        "disk_pct": (f"{disk_pct:.0f}%", _pct_col(disk_pct), _pct_status(disk_pct)),
    }
    for key, (val, color, status) in card_vals.items():
        if key in refs:
            try:
                v_lbl, s_lbl = refs[key]
                if v_lbl.winfo_exists():
                    v_lbl.config(text=val, fg=color)
                    s_lbl.config(text=status)
            except Exception:
                pass

    # Uptime
    try:
        import psutil as _pu3, time as _t
        boot_ts = _pu3.boot_time()
        sec = int(_t.time() - boot_ts)
        h, m = sec // 3600, (sec % 3600) // 60
        session_str = f"{h}h {m}m"
    except Exception:
        session_str = "N/A"

    # "Total (ever)" showed the session again: the query it asked for does
    # not exist. The recorded hours of PC Workman on this PC (2026-11-20).
    lifetime_str = "--"
    try:
        from core.thermal_baseline import thermal_baseline as _tbl
        lt = _tbl.total_observed_hours() * 3600
        if lt:
            lh, lm = int(lt // 3600), int((lt % 3600) // 60)
            lifetime_str = f"{lh}h {lm}m"
    except Exception:
        pass

    for key, val in [("session_up", session_str), ("lifetime_up", lifetime_str)]:
        try:
            lbl = refs.get(key)
            if lbl and lbl.winfo_exists():
                lbl.config(text=val)
        except Exception:
            pass

    # Alerts
    try:
        from hck_stats_engine.events import event_detector
        counts = event_detector.get_active_alerts_count()
        for key, sev in [("alerts_critical", "critical"),
                         ("alerts_warning", "warning"),
                         ("alerts_info", "info")]:
            lbl = refs.get(key)
            if lbl and lbl.winfo_exists():
                lbl.config(text=str(counts.get(sev, 0)))
    except Exception:
        pass

    # Events table (populate once)
    if not refs.get("events_populated"):
        try:
            _populate_events_table(refs["events_outer"])
            refs["events_populated"] = True
        except Exception:
            pass


def _populate_events_table(parent):
    """Query recent events from SQLite and render rows."""
    events = []
    try:
        from hck_stats_engine.db_manager import db_manager
        if db_manager.is_ready:
            conn = db_manager.get_connection()
            if conn:
                # without program shutdowns, and naming the game of a busy
                # stretch (the same as Monitoring's Recent Events, 2026-11-20)
                rows = conn.execute(
                    "SELECT timestamp, severity, metric, description, event_type, "
                    "process_name, value, baseline "
                    "FROM events WHERE event_type != 'shutdown' "
                    "ORDER BY timestamp DESC LIMIT 10"
                ).fetchall()
                import datetime
                try:
                    from ui.pages.monitoring_alerts import _event_message as _evm
                except Exception:
                    _evm = None
                for r in rows:
                    ts = r["timestamp"]
                    dt = datetime.datetime.fromtimestamp(ts).strftime("%H:%M:%S")
                    desc = _evm(dict(r)) if _evm else (r["description"] or "")
                    events.append({
                        "time": dt,
                        "severity": r["severity"] or "",
                        "metric": r["metric"] or "",
                        "description": (desc or "")[:50],
                    })
    except Exception:
        pass

    if not events:
        tk.Label(parent, text=_t("my_pc.no_events"), font=(_BODY, 7),
                 bg="#0f1117", fg="#8593a8", pady=6).pack()
        return

    sev_colors = {"critical": "#ef4444", "warning": "#f59e0b", "info": "#6b7280"}
    for ev in events:
        row = tk.Frame(parent, bg="#0f1117")
        row.pack(fill="x")
        sc = sev_colors.get(ev["severity"], "#6b7280")
        for text, w, fg in [
            (ev["time"], 10, "#6b7280"),
            (ev["severity"][:4].upper(), 8, sc),
            (ev["metric"][:10], 10, "#94a3b8"),
            (ev["description"][:46], 36, "#64748b"),
        ]:
            tk.Label(row, text=text, font=(_BODY, 7), bg="#0f1117",
                     fg=fg, width=w, anchor="w").pack(side="left", padx=2)


# ─────────────────────────────────────────────────────────────────────────────
# COMPONENTS TAB
# ─────────────────────────────────────────────────────────────────────────────

def _build_components(self, parent):
    """Components tab - detailed hardware specs via hardware_detector."""
    BG = "#0a0e14"
    sf, _ = _make_scroll_frame(parent)

    # Loading state
    loading_lbl = tk.Label(sf, text=_t("my_pc.scanning_hardware"), font=(_BODY, 9),
                           bg=BG, fg="#8593a8")
    loading_lbl.pack(pady=20)

    def _on_scan_done(data):
        # UI thread (ui/bg.py): the scan ran on a worker with no Tk in reach
        _render_components(sf, loading_lbl, data, win=self)

    try:
        from core.hardware_detector import get_hardware_detector
        det = get_hardware_detector()
        if det.is_ready:
            _on_scan_done(det.get_data())
        else:
            from ui import bg as _bg_ui
            _bg_ui.run(parent, det.ensure_data, _on_scan_done,
                       fail=lambda ex: loading_lbl.config(
                           text=f"Hardware scan failed: {ex}", fg="#ef4444"),
                       name="mypc-components")
    except Exception as ex:
        loading_lbl.config(text=f"Hardware scan failed: {ex}", fg="#ef4444")


def _upgrade_btn(card_inner, win, focus, bg="#1a1d24"):
    """Small 'UPGRADE READINESS' link at the bottom-right of a component
    card. Navigates to the compatibility page with the quick-pick chips
    pre-sorted for that part (spec: the button lives AT the component)."""
    if win is None or not hasattr(win, "open_upgrade_readiness"):
        return
    row = tk.Frame(card_inner, bg=bg)
    row.pack(fill="x", padx=6)
    b = tk.Label(row, text="UPGRADE READINESS ->", font=(_MONO, 7, "bold"),
                 bg=bg, fg="#10b981", cursor="hand2")
    b.pack(side="right")
    b.bind("<Enter>", lambda e=None: b.config(fg="#34d399"))
    b.bind("<Leave>", lambda e=None: b.config(fg="#10b981"))
    b.bind("<Button-1>", lambda e=None, f=focus: win.open_upgrade_readiness(f))


def _render_components(sf, loading_lbl, data, win=None):
    """Render component cards after scan completes."""
    try:
        if loading_lbl.winfo_exists():
            loading_lbl.destroy()
    except Exception:
        pass

    BG = "#0a0e14"
    cpu = data.get("cpu", {})
    gpu = data.get("gpu", {})
    ram = data.get("ram", {})
    storage = data.get("storage", {})
    mb = data.get("motherboard", {})

    # Degraded-state guard: if the scan returned nothing usable, show a clean
    # empty state instead of a wall of "N/A" cards.
    if not any((cpu.get("name"), gpu.get("name"), ram.get("total_gb"))):
        _empty_state(sf, "🧩",
                     _t("my_pc.components_empty_title",
                        default="Hardware details unavailable"),
                     _t("my_pc.components_empty_sub",
                        default="The hardware scan came back empty. On Windows 11 24H2+ "
                                "this can need a moment - reopen this tab, or run the app "
                                "as administrator for full detail."))
        return

    # ── Motherboard (top banner) ───────────────────────────
    # The card's own red "Motherboard" title is the heading - no extra
    # section header. Model + Version sit side by side.
    mb_row0 = tk.Frame(sf, bg=BG)
    mb_row0.pack(fill="x", padx=8, pady=(2, 4))
    mb_outer, mb_inner = _card(mb_row0, "Motherboard", "⚡", "#ef4444")
    mb_outer.pack(fill="x")
    mb_name = " ".join(filter(None, [mb.get("manufacturer", ""),
                                     mb.get("product", "")])) or "N/A"
    mb_cols = tk.Frame(mb_inner, bg="#1a1d24")
    mb_cols.pack(fill="x")
    mb_left = tk.Frame(mb_cols, bg="#1a1d24")
    mb_left.pack(side="left", fill="x", expand=True, padx=(0, 10))
    mb_right = tk.Frame(mb_cols, bg="#1a1d24")
    mb_right.pack(side="left", fill="x", expand=True)
    _spec_row(mb_left,  "Model",   mb_name)
    _spec_row(mb_right, "Version", mb.get("version", "N/A") or "N/A")
    _upgrade_btn(mb_inner, win, "cpu")
    tk.Frame(mb_inner, bg="#1a1d24", height=4).pack()

    # ── CPU + GPU row ──────────────────────────────────────
    _sec_hdr(sf, "PROCESSOR  ·  GRAPHICS")
    row1 = tk.Frame(sf, bg=BG)
    row1.pack(fill="x", padx=8, pady=2)

    cpu_outer, cpu_inner = _card(row1, "CPU", "🔥", "#3b82f6")
    cpu_outer.pack(side="left", fill="both", expand=True, padx=(0, 3))
    _spec_row(cpu_inner, "Name", cpu.get("name", "N/A"))
    cores_p = cpu.get("cores_physical", 0)
    cores_l = cpu.get("cores_logical", 0)
    _spec_row(cpu_inner, "Cores / Threads", f"{cores_p}C / {cores_l}T" if cores_p else "N/A")
    # Base and boost, not "cur / max": Windows gives the base clock for both
    # (2500 / 2500 MHz on an i5-12400F that boosts to 4400). 2026-12-06, K7.
    freq_base = cpu.get("freq_base_mhz") or cpu.get("freq_max_mhz", 0)
    freq_boost = cpu.get("freq_boost_mhz", 0)
    if freq_base and freq_boost:
        _spec_row(cpu_inner, "Clock (base / boost)", f"{freq_base} / {freq_boost} MHz")
    else:
        _spec_row(cpu_inner, "Clock (base)", f"{freq_base} MHz" if freq_base else "N/A")
    _spec_row(cpu_inner, "Arch", cpu.get("architecture", "N/A"))
    _upgrade_btn(cpu_inner, win, "cpu")
    tk.Frame(cpu_inner, bg="#1a1d24", height=3).pack()

    gpu_outer, gpu_inner = _card(row1, "GPU", "🖥", "#8b5cf6")
    gpu_outer.pack(side="left", fill="both", expand=True)
    _spec_row(gpu_inner, "Name", gpu.get("name", "N/A"))
    vram = gpu.get("vram_mb", 0)
    _spec_row(gpu_inner, "VRAM", f"{vram / 1024:.1f} GB" if vram else "N/A")
    _spec_row(gpu_inner, "Driver ver", gpu.get("driver_version", "N/A") or "N/A")
    _spec_row(gpu_inner, "Driver date", gpu.get("driver_date", "N/A") or "N/A")
    _upgrade_btn(gpu_inner, win, "gpu")
    tk.Frame(gpu_inner, bg="#1a1d24", height=3).pack()

    # ── RAM + Storage row ──────────────────────────────────
    _sec_hdr(sf, "MEMORY  ·  STORAGE")
    row2 = tk.Frame(sf, bg=BG)
    row2.pack(fill="x", padx=8, pady=2)

    ram_outer, ram_inner = _card(row2, "RAM", "💾", "#10b981")
    ram_outer.pack(side="left", fill="both", expand=True, padx=(0, 3))
    _spec_row(ram_inner, "Total", f"{ram.get('total_gb', 0):.1f} GB")
    _spec_row(ram_inner, "Used", f"{ram.get('used_gb', 0):.1f} GB ({ram.get('percent', 0):.0f}%)",
              value_color=_pct_color_str(ram.get("percent", 0)))
    speed = ram.get("speed_mhz", 0)
    _spec_row(ram_inner, "Speed", f"{speed} MHz" if speed else "N/A")
    _spec_row(ram_inner, "Form factor", ram.get("form_factor", "N/A") or "N/A")
    slots = ram.get("slots_used", 0)
    _spec_row(ram_inner, "Modules", f"{slots} slot(s) used" if slots else "N/A")
    _upgrade_btn(ram_inner, win, "ram")
    tk.Frame(ram_inner, bg="#1a1d24", height=3).pack()

    st_outer, st_inner = _card(row2, "Storage", "🗄", "#f59e0b")
    st_outer.pack(side="left", fill="both", expand=True)
    drives = storage.get("drives", [])
    parts = storage.get("partitions", [])
    if drives:
        for d in drives:
            model = d.get("model", "Unknown")[:22]
            size = d.get("size_gb", 0)
            _spec_row(st_inner, model, f"{size:.0f} GB" if size else "N/A")
    else:
        _spec_row(st_inner, "Drives", "N/A")
    if parts:
        tk.Frame(st_inner, bg="#2a2d34", height=1).pack(fill="x", padx=4, pady=2)
        for p in parts[:4]:
            dev = p.get("device", "?")[0] + ":"
            pct = p.get("percent", 0)
            free = p.get("free_gb", 0)
            _spec_row(st_inner, dev, f"{pct:.0f}%  {free:.1f} GB free",
                      value_color=_pct_color_str(pct))
    tk.Frame(st_inner, bg="#1a1d24", height=3).pack()


def _pct_color_str(pct: float) -> str:
    if pct >= 95: return "#ef4444"
    if pct >= 85: return "#f97316"
    if pct >= 75: return "#fbbf24"
    return "#10b981"


# ─────────────────────────────────────────────────────────────────────────────
# EFFICIENCY TAB
# ─────────────────────────────────────────────────────────────────────────────

# Session state - persists for the app lifetime
_CORE_SESSION: dict = {}   # core_idx -> {"min": f, "max": f, "sum": f, "cnt": i}
_PROC_SESSION: dict = {}   # proc_name -> {cpu_sum, cpu_cnt, ram_sum, ram_cnt,
                           #               t1, t3, t5, t1r, t3r, t5r}


# words of the live part of My PC (English is the key)
_LIVE_WORDS = {"pl": {
    "CPU FREQUENCY": "ZEGAR PROCESORA", "CURRENT CLOCK": "TERAZ", "CORES USAGE": "RDZENIE",
    "TOP CPU CONSUMERS": "NAJWIĘCEJ PROCESORA", "TOP RAM CONSUMERS": "NAJWIĘCEJ PAMIĘCI", "POWER PLAN": "PLAN ZASILANIA",
    "CRITICAL": "KRYTYCZNIE", "HOT": "GORĄCO", "WARM": "CIEPŁO", "COOL": "CHŁODNO", "HIGH": "WYSOKO",
    "MODERATE": "PODWYŻSZONE", "NORMAL": "W NORMIE", "N/A": "brak", "Detecting…": "Sprawdzam…"}}


def _lw(en: str) -> str:
    from utils.i18n import get_lang
    return en if get_lang() == "en" else _LIVE_WORDS["pl"].get(en, en)


def _eff_sec_hdr(parent, text, accent="#3b82f6"):
    """Styled section header for the Efficiency tab."""
    text = _lw(text)
    row = tk.Frame(parent, bg="#090c12")
    row.pack(fill="x", pady=(10, 3))
    tk.Label(row, text=text, font=(_BODY, 8, "bold"),
             bg="#090c12", fg=accent, padx=2).pack(side="left")
    tk.Frame(row, bg=accent, height=1).pack(
        side="left", fill="x", expand=True, padx=(6, 0))


def _fmt_rank_dur(label, seconds):
    """Format a 'top-rank for X time' string."""
    if seconds < 60:
        return f"{label} {int(seconds)}s"
    if seconds < 3600:
        return f"{label} {int(seconds // 60)}m"
    h, m = int(seconds // 3600), int((seconds % 3600) // 60)
    return f"{label} {h}h{m:02d}m"


def _build_efficiency(self, parent):
    """Efficiency tab - cores usage grid, side-by-side top consumers, power plan."""
    sf, _ = _make_scroll_frame(parent)
    refs = {}

    # ── What slows this PC down (2026-11-20): the conclusions first, the
    # live clocks and cores below them ──────────────────────────────────────
    try:
        from ui.components.slowdown_panel import build_slowdown_panel
        build_slowdown_panel(sf, self)
    except Exception as _e:
        print(f"[MyPC] slowdown panel: {_e}")

    # ── CPU Frequency bar ──────────────────────────────────────────────────
    _eff_sec_hdr(sf, "CPU FREQUENCY", "#3b82f6")
    freq_frame = tk.Frame(sf, bg="#0d1219",
                          highlightbackground="#1e2a40", highlightthickness=1)
    freq_frame.pack(fill="x", padx=8, pady=(0, 4))

    freq_top = tk.Frame(freq_frame, bg="#0d1219")
    freq_top.pack(fill="x", padx=8, pady=(6, 2))
    tk.Label(freq_top, text=_lw("CURRENT CLOCK"), font=(_BODY, 7, "bold"),
             bg="#0d1219", fg="#74839a").pack(side="left")
    freq_lbl = tk.Label(freq_top, text="- MHz", font=(_BODY, 8, "bold"),
                        bg="#0d1219", fg="#93c5fd")
    freq_lbl.pack(side="right")
    freq_bar_canvas = tk.Canvas(freq_frame, height=10, bg="#0d1219",
                                highlightthickness=0)
    freq_bar_canvas.pack(fill="x", padx=8, pady=(0, 6))
    refs["freq_bar"] = freq_bar_canvas
    refs["freq_lbl"] = freq_lbl

    # ── Cores Usage grid ───────────────────────────────────────────────────
    _eff_sec_hdr(sf, "CORES USAGE", "#818cf8")
    cores_outer = tk.Frame(sf, bg="#0d1219",
                           highlightbackground="#2a2050", highlightthickness=1)
    cores_outer.pack(fill="x", padx=8, pady=(0, 4))

    import psutil as _psu_init
    # logical=False -> physical cores only (e.g. 6, not 12 with HT)
    core_count = _psu_init.cpu_count(logical=False) or _psu_init.cpu_count(logical=True) or 1
    cols = 4 if core_count >= 8 else (3 if core_count >= 5 else 2)

    grid_f = tk.Frame(cores_outer, bg="#0d1219")
    grid_f.pack(fill="x", padx=6, pady=6)

    core_widgets = []
    for i in range(core_count):
        r_idx, c_idx = i // cols, i % cols
        grid_f.columnconfigure(c_idx, weight=1)

        card = tk.Frame(grid_f, bg="#111827",
                        highlightbackground="#1e2d42", highlightthickness=1)
        card.grid(row=r_idx, column=c_idx, padx=2, pady=2, sticky="nsew")

        # Header: core label + current %
        ch = tk.Frame(card, bg="#0d1520")
        ch.pack(fill="x")
        tk.Label(ch, text=f"C{i}", font=(_BODY, 7, "bold"),
                 bg="#0d1520", fg="#818cf8", padx=5, pady=2).pack(side="left")
        vl = tk.Label(ch, text="-%", font=(_BODY, 8, "bold"),
                      bg="#0d1520", fg="#e2e8f0", padx=4, pady=2)
        vl.pack(side="right")

        # Usage bar
        bc = tk.Canvas(card, height=4, bg="#111827", highlightthickness=0)
        bc.pack(fill="x", padx=3, pady=(2, 2))

        # Stats row: ↓min  ↑max  ~avg
        sr = tk.Frame(card, bg="#111827")
        sr.pack(fill="x", padx=4, pady=(0, 4))
        mn = tk.Label(sr, text="↓ -", font=(_MONO, 7),
                      bg="#111827", fg="#74839a")
        mn.pack(side="left")
        mx = tk.Label(sr, text="↑ -", font=(_MONO, 7),
                      bg="#111827", fg="#74839a")
        mx.pack(side="left", padx=(4, 0))
        av = tk.Label(sr, text="~ -", font=(_MONO, 7, "bold"),
                      bg="#111827", fg="#a5b4fc")
        av.pack(side="right")

        core_widgets.append({"bar": bc, "val": vl, "min": mn, "max": mx, "avg": av})

    refs["core_widgets"] = core_widgets
    refs["core_count"] = core_count

    # ── Top consumers - side by side ───────────────────────────────────────
    consumers_row = tk.Frame(sf, bg="#090c12")
    consumers_row.pack(fill="x", padx=8, pady=(4, 4))

    # CPU column
    cpu_col = tk.Frame(consumers_row, bg="#090c12")
    cpu_col.pack(side="left", fill="both", expand=True)
    _eff_sec_hdr(cpu_col, "TOP CPU CONSUMERS", "#3b82f6")
    cpu_frame = tk.Frame(cpu_col, bg="#0f1117",
                         highlightbackground="#1e2d42", highlightthickness=1)
    cpu_frame.pack(fill="both", expand=True)
    refs["cpu_procs_frame"] = cpu_frame

    # Divider
    tk.Frame(consumers_row, bg="#1e2937", width=1).pack(
        side="left", fill="y", padx=5)

    # RAM column
    ram_col = tk.Frame(consumers_row, bg="#090c12")
    ram_col.pack(side="left", fill="both", expand=True)
    _eff_sec_hdr(ram_col, "TOP RAM CONSUMERS", "#10b981")
    ram_frame = tk.Frame(ram_col, bg="#0f1117",
                         highlightbackground="#0f2e24", highlightthickness=1)
    ram_frame.pack(fill="both", expand=True)
    refs["ram_procs_frame"] = ram_frame

    # ── Power plan ─────────────────────────────────────────────────────────
    _eff_sec_hdr(sf, "POWER PLAN", "#f59e0b")
    pwr_frame = tk.Frame(sf, bg="#0d1219",
                         highlightbackground="#2a1f0a", highlightthickness=1)
    pwr_frame.pack(fill="x", padx=8, pady=(0, 10))
    pwr_lbl = tk.Label(pwr_frame, text=_lw("Detecting…"),
                       font=(_BODY, 9, "bold"),
                       bg="#0d1219", fg="#fbbf24", pady=8, padx=10)
    pwr_lbl.pack(anchor="w")
    refs["pwr_lbl"] = pwr_lbl

    def _power_plan_name():
        try:
            import subprocess
            from utils.oem import OEM_ENCODING
            r = subprocess.run([win_tool("powercfg"), "/getactivescheme"],
                               capture_output=True, text=True, encoding=OEM_ENCODING, errors="replace", timeout=3)
            line = r.stdout.strip()
            if "(" in line and ")" in line:
                name = line[line.rfind("(") + 1:line.rfind(")")]
            else:
                name = line[-30:] if line else "N/A"
        except Exception:
            name = "N/A"
        return name

    # powercfg on a worker, the label on the UI thread (ui/bg.py)
    from ui import bg as _bg_ui
    _bg_ui.run(pwr_lbl, _power_plan_name, lambda name: pwr_lbl.config(text=name),
               name="mypc-power-plan")

    # ── Live refresh ───────────────────────────────────────────────────────
    def _refresh():
        if not parent.winfo_exists():
            return
        try:
            # Keep-alive (Phase 2): idle while the frame is hidden
            if not parent.winfo_viewable():
                parent.after(3000, _refresh)
                return
        except Exception:
            return
        try:
            _efficiency_refresh(refs)
        except Exception:
            pass
        parent.after(2000, _refresh)

    parent.after(400, _refresh)


def _efficiency_refresh(refs):
    """Update all efficiency tab widgets."""
    import psutil as _psu

    now = time.time()

    # ── CPU frequency bar ──────────────────────────────────────────────────
    try:
        # the live collector's real clock and the model's boost (2026-11-20:
        # psutil gave the base clock, "2500 / 2500 MHz max" in red)
        from hck_gpt.data.live_sensors import get as _ls_get
        _cur = float(_ls_get("cpu_mhz", -1) or -1)
        _max = float(_ls_get("cpu_boost", -1) or -1)
        freq = None
        if _cur > 0:
            class _F:
                current, max = _cur, (_max if _max > 0 else _cur)
            freq = _F
        else:
            freq = _psu.cpu_freq()
        if freq:
            cur, max_f = freq.current, freq.max or freq.current
            pct = min(1.0, cur / max_f) if max_f else 0.5
            fc = refs.get("freq_bar")
            if fc and fc.winfo_exists():
                w = fc.winfo_width() or 200
                fc.delete("all")
                fc.create_rectangle(0, 0, w, 10, fill="#1f2937", outline="")
                bar_col = ("#3b82f6" if pct < 0.80
                           else "#f59e0b" if pct < 0.95 else "#ef4444")
                fc.create_rectangle(0, 0, int(w * pct), 10,
                                    fill=bar_col, outline="")
            fl = refs.get("freq_lbl")
            if fl and fl.winfo_exists():
                fl.config(text=f"{cur:.0f} MHz  /  {max_f:.0f} MHz max")
    except Exception:
        pass

    # ── Per-core usage ─────────────────────────────────────────────────────
    try:
        per_core = _psu.cpu_percent(percpu=True)
        widgets = refs.get("core_widgets", [])
        for i, (usage, w) in enumerate(zip(per_core, widgets)):
            s = _CORE_SESSION.setdefault(i, {
                "min": 999.0, "max": 0.0, "sum": 0.0, "cnt": 0
            })
            s["min"] = min(s["min"], usage)
            s["max"] = max(s["max"], usage)
            s["sum"] += usage
            s["cnt"] += 1
            avg = s["sum"] / s["cnt"]
            try:
                if w["val"].winfo_exists():
                    col = ("#e2e8f0" if usage < 60
                           else "#fbbf24" if usage < 85 else "#f87171")
                    w["val"].config(text=f"{usage:.0f}%", fg=col)
                bc = w["bar"]
                if bc.winfo_exists():
                    bw = bc.winfo_width() or 60
                    bc.delete("all")
                    bc.create_rectangle(0, 0, bw, 4, fill="#1f2937", outline="")
                    bar_col = ("#818cf8" if usage < 60
                               else "#f59e0b" if usage < 85 else "#ef4444")
                    bc.create_rectangle(0, 0, int(bw * usage / 100), 4,
                                        fill=bar_col, outline="")
                if s["cnt"] > 1:
                    if w["min"].winfo_exists():
                        w["min"].config(text=f"↓ {s['min']:.0f}%")
                    if w["max"].winfo_exists():
                        w["max"].config(text=f"↑ {s['max']:.0f}%")
                    if w["avg"].winfo_exists():
                        w["avg"].config(text=f"~ {avg:.0f}%")
            except Exception:
                pass
    except Exception:
        pass

    # ── Top CPU processes ──────────────────────────────────────────────────
    try:
        cpu_procs = sorted(
            _psu.process_iter(["name", "cpu_percent"]),
            key=lambda p: p.info.get("cpu_percent", 0) or 0,
            reverse=True
        )[:6]

        for rank, proc in enumerate(cpu_procs):
            pname = proc.info.get("name", "?") or "?"
            val = proc.info.get("cpu_percent", 0) or 0
            ps = _PROC_SESSION.setdefault(pname, {
                "cpu_sum": 0.0, "cpu_cnt": 0,
                "ram_sum": 0.0, "ram_cnt": 0,
                "t1": None, "t3": None, "t5": None,
                "t1r": None, "t3r": None, "t5r": None,
            })
            ps["cpu_sum"] += val
            ps["cpu_cnt"] += 1
            if rank == 0 and ps["t1"] is None:
                ps["t1"] = now
            if rank < 3 and ps["t3"] is None:
                ps["t3"] = now
            if rank < 5 and ps["t5"] is None:
                ps["t5"] = now

        cpu_f = refs.get("cpu_procs_frame")
        if cpu_f and cpu_f.winfo_exists():
            for w in cpu_f.winfo_children():
                w.destroy()
            _render_proc_rows(cpu_f, cpu_procs, "cpu_percent",
                              "#3b82f6", "cpu", now)
    except Exception:
        pass

    # ── Top RAM processes ──────────────────────────────────────────────────
    try:
        ram_procs = sorted(
            _psu.process_iter(["name", "memory_percent"]),
            key=lambda p: p.info.get("memory_percent", 0) or 0,
            reverse=True
        )[:6]

        for rank, proc in enumerate(ram_procs):
            pname = proc.info.get("name", "?") or "?"
            val = proc.info.get("memory_percent", 0) or 0
            ps = _PROC_SESSION.setdefault(pname, {
                "cpu_sum": 0.0, "cpu_cnt": 0,
                "ram_sum": 0.0, "ram_cnt": 0,
                "t1": None, "t3": None, "t5": None,
                "t1r": None, "t3r": None, "t5r": None,
            })
            ps["ram_sum"] += val
            ps["ram_cnt"] += 1
            if rank == 0 and ps["t1r"] is None:
                ps["t1r"] = now
            if rank < 3 and ps["t3r"] is None:
                ps["t3r"] = now
            if rank < 5 and ps["t5r"] is None:
                ps["t5r"] = now

        ram_f = refs.get("ram_procs_frame")
        if ram_f and ram_f.winfo_exists():
            for w in ram_f.winfo_children():
                w.destroy()
            _render_proc_rows(ram_f, ram_procs, "memory_percent",
                              "#10b981", "ram", now)
    except Exception:
        pass


# the main window, for process_ref's click (set by build_yourpc_page)
_APP_REF: dict = {"app": None}


def _render_proc_rows(parent, procs, metric_key, bar_color, kind, now):
    """Render process rows: rank badge · name · bar · current% · avg% · top-rank duration."""
    BG  = "#0f1117"
    HDR = "#0d1117"

    # Column header
    hdr = tk.Frame(parent, bg=HDR)
    hdr.pack(fill="x")
    tk.Label(hdr, text="  PROCESS", font=(_BODY, 7, "bold"),
             bg=HDR, fg="#74839a", anchor="w").pack(side="left", padx=2, pady=2)
    tk.Label(hdr, text="NOW   AVG", font=(_MONO, 7, "bold"),
             bg=HDR, fg="#74839a", anchor="e").pack(side="right", padx=6, pady=2)

    rank_colors = ["#f59e0b", "#94a3b8", "#78716c", "#4b5563", "#374151", "#2d3748"]

    for rank, proc in enumerate(procs):
        try:
            name = (proc.info.get("name", "?") or "?")
            name_s = name[:16] if len(name) > 16 else name
            val = proc.info.get(metric_key, 0) or 0
        except Exception:
            continue

        ps = _PROC_SESSION.get(name, {})

        # Session average for this metric
        if kind == "cpu":
            cnt = ps.get("cpu_cnt", 0)
            avg = (ps.get("cpu_sum", 0) / cnt) if cnt > 0 else val
            t1k, t3k, t5k = "t1", "t3", "t5"
        else:
            cnt = ps.get("ram_cnt", 0)
            avg = (ps.get("ram_sum", 0) / cnt) if cnt > 0 else val
            t1k, t3k, t5k = "t1r", "t3r", "t5r"

        # Top-rank duration badge
        rank_badge = ""
        if rank == 0 and ps.get(t1k):
            rank_badge = _fmt_rank_dur("#1", now - ps[t1k])
        elif rank < 3 and ps.get(t3k):
            rank_badge = _fmt_rank_dur("top3", now - ps[t3k])
        elif rank < 5 and ps.get(t5k):
            rank_badge = _fmt_rank_dur("top5", now - ps[t5k])

        # Process row
        row = tk.Frame(parent, bg=BG)
        row.pack(fill="x")

        # Rank number
        rc = rank_colors[min(rank, len(rank_colors) - 1)]
        tk.Label(row, text=f"{rank + 1}", font=(_MONO, 7, "bold"),
                 bg=BG, fg=rc, width=2, anchor="center",
                 pady=2).pack(side="left", padx=(3, 0))

        # Process name (hover shows its definition from the process library)
        _name_lbl = tk.Label(row, text=name_s, font=(_BODY, 7),
                             bg=BG, fg="#94a3b8", anchor="w")
        _name_lbl.pack(side="left", padx=(2, 2), fill="x", expand=True)
        # the program-wide process card; click -> Process Center
        from ui.components import process_ref as _pref
        _pref.bind([row] + list(row.winfo_children()), name,
                   getattr(_name_lbl.winfo_toplevel(), "_pcw_app", None) or _APP_REF.get("app"))

        # Stats on right
        right = tk.Frame(row, bg=BG)
        right.pack(side="right", padx=3)

        tk.Label(right, text=f"{val:.1f}%", font=(_MONO, 7, "bold"),
                 bg=BG, fg="#e2e8f0", width=5, anchor="e").pack(side="left")
        tk.Label(right, text=f"{avg:.1f}%", font=(_MONO, 7),
                 bg=BG, fg="#8593a8", width=5, anchor="e").pack(side="left", padx=(1, 0))

        # Rank duration (if available)
        if rank_badge:
            tk.Label(right, text=rank_badge, font=(_BODY, 7),
                     bg=BG, fg="#74839a").pack(side="left", padx=(3, 0))

        # Thin usage bar below the row
        bar_wrap = tk.Frame(parent, bg=BG, height=3)
        bar_wrap.pack(fill="x", padx=2)
        bar_wrap.update_idletasks()
        bw = max(1, int((val / 100) * (bar_wrap.winfo_width() or 160)))
        tk.Frame(bar_wrap, bg=bar_color, width=bw, height=3).place(
            x=0, y=0, relheight=1.0)


# ─────────────────────────────────────────────────────────────────────────────
# STARTUP TAB
# ─────────────────────────────────────────────────────────────────────────────

_SU_TX = {
    "title": {"pl": "Do rozważenia: {n} z {t} wpisów autostartu", "en": "Worth a look: {n} of {t} startup entries"},
    "none": {"pl": "Autostart jest czysty: nic nie spowalnia startu.", "en": "Startup is clean: nothing slows the boot."},
    "open": {"pl": "Otwórz Menedżer autostartu  ›", "en": "Open Startup Manager  ›"},
    "disable": {"pl": "wyłącz", "en": "disable"},
    "delay": {"pl": "opóźnij", "en": "delay"},
}


class _SuBox:
    def __init__(self):
        self.data = None


def _su_work(box):
    try:
        from hck_gpt.responses.flows import _startup_flagged
        box.data = _startup_flagged()
    except Exception:
        box.data = ([], -1)


def _startup_summary(self, parent):
    """What in the startup is worth switching off, with the way there
    (2026-11-20). The list below stays read-only."""
    lang = "en" if _t("common.coming_soon") == "Coming soon" else "pl"
    card = tk.Frame(parent, bg="#0f141c", highlightthickness=1, highlightbackground="#1f2937")
    card.pack(fill="x", padx=8, pady=(6, 4))
    box = _SuBox()
    import threading as _thr
    _thr.Thread(target=_su_work, args=(box,), daemon=True, name="startup-summary").start()

    def _poll():
        try:
            if not card.winfo_exists():
                return
        except Exception:
            return
        if box.data is None:
            card.after(150, _poll)
            return
        flagged, total = box.data
        if total < 0:
            card.destroy()
            return
        if not flagged:
            tk.Label(card, text=_SU_TX["none"][lang], font=(_BODY, 9, "bold"), bg="#0f141c",
                     fg="#34d399", anchor="w").pack(fill="x", padx=12, pady=8)
            return
        tk.Label(card, text=_SU_TX["title"][lang].format(n=len(flagged), t=total),
                 font=(_BODY, 9, "bold"), bg="#0f141c", fg="#fbbf24", anchor="w").pack(fill="x", padx=12, pady=(8, 2))
        for e in flagged[:5]:
            row = tk.Frame(card, bg="#0f141c")
            row.pack(fill="x", padx=12)
            tk.Label(row, text=e.get("name") or e.get("exe") or "?", font=(_BODY, 8), bg="#0f141c",
                     fg="#e5e7eb", anchor="w").pack(side="left")
            tk.Label(row, text=_SU_TX.get(e.get("rec"), {}).get(lang, ""), font=(_BODY, 8, "bold"),
                     bg="#0f141c", fg="#fbbf24").pack(side="right")
        go = tk.Label(card, text=_SU_TX["open"][lang], font=(_BODY, 8, "bold"), bg="#0f141c",
                      fg="#a78bfa", cursor="hand2", anchor="w")
        go.pack(fill="x", padx=12, pady=(4, 8))

        def _open(e=None):
            try:
                self.current_view = None
                self._switch_to_page("startup_manager")
            except Exception:
                pass
        go.bind("<Button-1>", _open)
    _poll()


def _build_startup(self, parent):
    """Startup tab - read-only registry startup program list."""
    BG = "#0a0e14"
    sf, _ = _make_scroll_frame(parent)
    _startup_summary(self, sf)

    loading_lbl = tk.Label(sf, text=_t("my_pc.reading_startup"), font=(_BODY, 8),
                           bg=BG, fg="#8593a8", pady=10)
    loading_lbl.pack()

    # The worker only reads; the main thread picks the result up. It used
    # to call parent.after() from the worker thread, which Tk does not
    # allow: the list could stay at "Loading..." (2026-11-20).
    box = _SuBox()

    def _load(b=box):
        try:
            b.data = _read_startup_registry()
        except Exception:
            b.data = []

    import threading as _thr
    _thr.Thread(target=_load, daemon=True).start()

    def _poll():
        try:
            if not parent.winfo_exists():
                return
        except Exception:
            return
        if box.data is None:
            parent.after(150, _poll)
            return
        _render_startup(sf, loading_lbl, box.data, self)
    _poll()


def _read_startup_registry() -> list:
    """What starts with Windows: [{'name', 'command', 'source'}]. Entries that
    are switched off are not in the list (2026-12-18)."""
    from core.startup_state import clean, on
    from ui.pages.startup_manager import _src_label
    return [{"name": clean(e.get("name")), "command": (e.get("exe") or e.get("value") or "")[:60],
             "source": _src_label(e.get("hive", ""))} for e in on()]


def _render_startup(sf, loading_lbl, entries, self_ref):
    """Render startup list after registry read."""
    try:
        if loading_lbl.winfo_exists():
            loading_lbl.destroy()
    except Exception:
        pass

    BG = "#0a0e14"
    count = len(entries)
    if count == 0:
        _empty_state(sf, "🚀",
                     _t("my_pc.startup_empty_title", default="No startup programs"),
                     _t("my_pc.startup_empty_sub",
                        default="Nothing extra launches with Windows - a clean boot. "
                                "Rare, and exactly what you want."))
        return
    color = "#ef4444" if count > 12 else "#f59e0b" if count > 8 else "#10b981"

    # Count badge row
    badge_row = tk.Frame(sf, bg=BG)
    badge_row.pack(fill="x", padx=8, pady=(4, 2))
    tk.Label(badge_row, text=_t("my_pc.startup_on_n", n=count),
             font=(_BODY, 9, "bold"), bg=BG, fg=color).pack(side="left")

    if count > 8:
        hint = "   " + _t("my_pc.startup_many")
        tk.Label(badge_row, text=hint, font=(_BODY, 7), bg=BG,
                 fg="#8d97a8").pack(side="left")

    # Table header
    hdr = tk.Frame(sf, bg="#111827")
    hdr.pack(fill="x", padx=8)
    for col_txt, col_w in [(_t("my_pc.col_name"), 26), (_t("my_pc.col_source"), 18),
                           (_t("my_pc.col_program"), 34)]:
        tk.Label(hdr, text=col_txt, font=(_BODY, 7, "bold"),
                 bg="#111827", fg="#8593a8", width=col_w, anchor="w").pack(side="left", padx=3)

    # Rows
    table = tk.Frame(sf, bg="#0f1117", highlightbackground="#2a2d34",
                     highlightthickness=1)
    table.pack(fill="x", padx=8, pady=(0, 4))

    if not entries:
        tk.Label(table, text=_t("my_pc.no_startup_items"),
                 font=(_BODY, 7), bg="#0f1117", fg="#8593a8", pady=8).pack()
    else:
        for i, e in enumerate(entries):
            row_bg = "#0f1117" if i % 2 == 0 else "#111827"
            row = tk.Frame(table, bg=row_bg)
            row.pack(fill="x")
            src_col = "#7aa7f7"
            for text, w, fg in [
                (e["name"][:26], 26, "#e2e8f0"),
                (e["source"][:20], 18, src_col),
                (e["command"][:34], 34, "#8593a8"),
            ]:
                tk.Label(row, text=text, font=(_BODY, 7), bg=row_bg,
                         fg=fg, width=w, anchor="w").pack(side="left", padx=3, pady=1)

    # "Manage in Startup Manager" button
    tk.Frame(sf, bg=BG, height=4).pack()
    manage_btn = tk.Label(sf, text=_t("my_pc.manage_startup_hint"),
                          font=(_BODY, 8, "bold"), bg="#1e3a5f",
                          fg="#93c5fd", cursor="hand2", pady=6)
    manage_btn.pack(fill="x", padx=8, pady=2)

    def _goto_setup():
        try:
            if hasattr(self_ref, "_handle_sidebar_navigation"):
                self_ref._handle_sidebar_navigation("optimization", "startup_mgr")
                if hasattr(self_ref, "sidebar") and self_ref.sidebar:
                    self_ref.sidebar.set_active_page("optimization", "startup_mgr")
        except Exception:
            pass

    manage_btn.bind("<Button-1>", lambda e=None: _goto_setup())
    manage_btn.bind("<Enter>", lambda e=None: manage_btn.config(bg="#1d4ed8"))
    manage_btn.bind("<Leave>", lambda e=None: manage_btn.config(bg="#1e3a5f"))


# ── MAP OF COMPONENTS tab ─────────────────────────────────────────────────────
def _build_map(self, parent):
    """MAP tab - 2.5D isometric hardware visualization."""
    try:
        from ui.components.pc_map import create_pc_map_page
        create_pc_map_page(parent, app=self)
    except Exception as ex:
        tk.Label(parent,
                 text=f"MAP OF COMPONENTS\n\nCould not load: {ex}",
                 font=(_BODY, 10), bg="#0a0e14", fg="#ef4444",
                 justify="center").pack(expand=True, pady=60)
