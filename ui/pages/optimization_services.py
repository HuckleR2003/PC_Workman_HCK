from utils.cpu_sampler import percent as _cpu_pct  # own CPU window (utils/cpu_sampler.py)
from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
import subprocess
import threading
from ui import bg as _bg_ui   # worker threads never call Tk (2026-11-21)
import os
import json
import time
from utils.win_tools import win_tool

try:
    from core.turbo_manager import (
        turbo_services, turbo_processes,
        PROFILES, _SVC_LABELS, IDLE_SECONDS_DEFAULT,
    )
    _TURBO_MGR_OK = True
except Exception:
    _TURBO_MGR_OK = False
    turbo_services = turbo_processes = None
    PROFILES = {}
    _SVC_LABELS = {}
    IDLE_SECONDS_DEFAULT = 300

try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except Exception:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_F    = _UIF    # body / UI text
_M    = _MONOF  # monospace / numbers
_BODY = _UIF
_MONO = _MONOF

try:
    from utils.i18n import t
except Exception:
    def t(key, default=None, **kw):
        return default if default is not None else key

from ui.components.fit import wrap_to_width as _wrap_to_width

# Page-level navigation callback (set in build_optimization_page) so nested card
# builders can jump to another page - e.g. the MANAGER 'i' -> Services Manager.
_NAV = {"cb": None}
_ARMED_UI: dict = {"refresh": None}   # Quick Actions TURBO panel refresher


def _refresh_armed_ui() -> None:
    """Ping the TURBO armed panel and the tiles after an ON TURBO pill changes."""
    for fn in [_ARMED_UI.get("refresh")] + list(_ARMED_UI.get("tiles") or []):
        if fn:
            try:
                fn()
            except Exception:
                pass

# ── Palette ───────────────────────────────────────────────────────────────────
BG      = "#080b10"
CARD    = "#0e1118"
CARD2   = "#0a0d15"
SURFACE = "#111520"
BORDER  = "#161d2c"
BORDER2 = "#1e2840"
LINE    = "#141826"
TEXT    = "#c4cfdf"
MUTED   = "#93a1b5"   # readable muted (was #3d4a60 - barely visible on dark)
DIM     = "#74839a"   # readable dim   (was #1e2838 - nearly invisible)
AMBER   = "#f59e0b"
EMERALD = "#10b981"
VIOLET  = "#8b5cf6"
BLUE    = "#3b82f6"
RED     = "#ef4444"
BORD    = "#991b1b"   # bordeaux for "ON TURBO" slider
BORD_L  = "#c62828"   # bordeaux light

_TOTAL  = 16   # +1 App Hibernation, +1 Upgrade Advisor, +1 Optimization Receipts

try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:
    import sys as _sys
    _APP_DIR = os.path.dirname(_sys.executable) if getattr(_sys, "frozen", False) \
               else os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))

_PREFS_PATH = os.path.join(_APP_DIR, "settings", "user_prefs.json")

# ── Prefs helpers ─────────────────────────────────────────────────────────────
def _load_prefs():
    from utils.prefs_io import load_json
    return load_json(_PREFS_PATH, {})

_APP_SETTINGS_PATH = os.path.join(_APP_DIR, "settings", "app_settings.json")


def _app_setting(key, default=None):
    """One value from settings/app_settings.json (shared with Settings)."""
    from utils.prefs_io import load_json
    d = load_json(_APP_SETTINGS_PATH, {})
    return d.get(key, default) if isinstance(d, dict) else default


def _set_app_setting(**kw):
    from utils.prefs_io import update_json
    update_json(_APP_SETTINGS_PATH, **kw)


def _save_opt(**kw):
    """Merge keys into user_prefs.json["optimization"] under the file lock
    (the master TURBO switch writes the same file from another thread)."""
    from utils.prefs_io import edit_json

    def _apply(p):
        o = p.get("optimization")
        o = o if isinstance(o, dict) else {}
        o.update(kw)
        p["optimization"] = o
    edit_json(_PREFS_PATH, _apply)

# ── RAM state ─────────────────────────────────────────────────────────────────
_RAM = {
    "active": False, "stop_flag": False,
    "threshold": 75, "consecutive_high": 0,
    "result_lbl": None, "prog_lbl": None,
}

# Anti-cheat guard - never memory-trim an anti-cheat, even outside the exclude list
try:
    from core.protected_processes import is_protected as _is_protected
except Exception:
    def _is_protected(name, exe=""):   # noqa: E704
        return True                    # no guard, no trimming

# ── RAM Flush exclusion list - exe names (lowercase) that are never flushed ──
_RAM_EXCLUDE: set = set()

def _init():
    o = _load_prefs().get("optimization", {})
    _RAM["active"]    = bool(o.get("ram_auto", False))
    _RAM["threshold"] = int(o.get("ram_threshold", 75))
    saved = o.get("ram_flush_exclude", [])
    _RAM_EXCLUDE.update(n.lower() for n in saved if isinstance(n, str))

_init()


def _save_exclude():
    _save_opt(ram_flush_exclude=sorted(_RAM_EXCLUDE))
    # push the change to the always-on daemon so AUTO flushes honor it live
    try:
        from core.auto_optimizer import auto_optimizer
        auto_optimizer.set_exclude(_RAM_EXCLUDE)
    except Exception:
        pass
_ACTION_BTNS: dict = {}


# ═════════════════════════════════════════════════════════════════════════════
# TURBO POWER PLAN LOGIC
# ═════════════════════════════════════════════════════════════════════════════

from utils.admin import is_admin as _is_admin  # single source of truth

def _tpp_run() -> tuple:
    """Activate the Turbo PC plan - delegates to the always-on daemon
    (core.auto_optimizer owns the powercfg primitives and the state)."""
    from core.auto_optimizer import auto_optimizer
    return auto_optimizer.tpp_activate()

def _tpp_restore() -> tuple:
    """Restore the original power plan - delegates to the daemon."""
    from core.auto_optimizer import auto_optimizer
    return auto_optimizer.tpp_restore()

def _tpp_is_active() -> bool:
    from core.auto_optimizer import auto_optimizer
    return auto_optimizer.tpp_is_active()




# ═════════════════════════════════════════════════════════════════════════════
# MASTER TURBO SWITCH  - driven by the Main Dashboard "Turbo Boost" button
# ═════════════════════════════════════════════════════════════════════════════

def _set_turbo_flag(on: bool) -> None:
    """Persist the master TURBO flag at top level (read by feature monitors)."""
    try:
        from utils.prefs_io import update_json
        update_json(_PREFS_PATH, turbo_active=bool(on))
    except Exception:
        pass
    # Inform the always-on daemon immediately, so RAM-on-TURBO and the TPP
    # reconcile react on the spot instead of on the next 10 s tick. (The
    # daemon's set_turbo existed but nothing ever called it - the RAM-on-TURBO
    # coupling was silently dead until now.)
    try:
        from core.auto_optimizer import auto_optimizer
        auto_optimizer.set_turbo(bool(on))
    except Exception:
        pass


def is_turbo_active() -> bool:
    """Current master TURBO state (persisted)."""
    return bool(_load_prefs().get("turbo_active", False))


def set_turbo_active(on: bool, first=None) -> dict:
    """Master TURBO switch. Persists the flag and directly activates / restores
    every feature the user set to fire on TURBO - works whether or not the
    Optimization page is open (idempotent; safe to call repeatedly).

    Returns {'on': bool, 'applied': [(feature, ok), ...], 'admin': bool}.
    first: called on the worker thread before anything changes (the TURBO
    receipt's BEFORE, which takes ~0.4 s to count processes; 2026-12-07).
    """
    on = bool(on)
    from core import safe_mode
    if safe_mode.active and on:
        return {"on": False, "applied": [], "admin": _is_admin()}
    _set_turbo_flag(on)
    applied: list[tuple[str, bool]] = []
    o = _load_prefs().get("optimization", {})
    admin = _is_admin()

    # What this click will actually do, decided up front and reported
    # honestly (2026-11-14). The Dashboard prints "N fired" from this list.
    # It used to end with one fixed, always-successful entry for hibernation
    # and services, so the button answered "ON · 1 fired" with nothing armed,
    # and with services that need Administrator rights and never stopped.
    tpp_armed = bool(o.get("tpp_on_turbo", False))
    hib_armed = svc_armed = False
    try:
        from import_core import COMPONENTS
        _hibm = COMPONENTS.get("core.hibernation_manager")
        hib_armed = bool(_hibm is not None and _hibm.turbo_behaviors)
    except Exception:
        _hibm = None
    try:
        from core.turbo_manager import turbo_services as _tsvc
        _prof = _tsvc.get_active_profile()
        svc_armed = bool(_prof and _tsvc.get_profile_services(_prof))
    except Exception:
        _tsvc, _prof = None, None
    # The list comes from turbo_armed_summary(), the same source as the
    # Quick Actions X/N counter (2026-11-28): this function kept its own list
    # without RAM Flush, so with RAM Flush armed the Dashboard said "configure"
    # or a lower "N fired" while the counter elsewhere counted it. RAM Flush
    # runs in the always-on daemon (auto_optimizer.set_turbo above), so it
    # needs no admin; the power plan and service stops do.
    _needs_admin = {"Turbo Power Plan", "Service Stop"}
    for _name, _armed in turbo_armed_summary():
        if _armed:
            applied.append((_name, admin if _name in _needs_admin else True))

    # ALL of it runs on one worker, the power plan included: powercfg can
    # take seconds, and it used to run right here on the UI thread. (Lesson
    # of 2026-07-18: apply_turbo_behaviors suspends every matching process;
    # on the UI thread that stalls the whole app. The switch stays instant.)
    def _turbo_workers(_on=on):
        if first is not None:
            try:
                first()
            except Exception:
                pass
        if tpp_armed:
            try:
                if _on and not _tpp_is_active():
                    _tpp_run()
                elif not _on and _tpp_is_active():
                    _tpp_restore()
            except Exception:
                pass
        if hib_armed:
            try:
                if _on:
                    _hibm.apply_turbo_behaviors()
                else:
                    _hibm.restore_turbo_apps()
            except Exception:
                pass
        # Restoring is attempted even when nothing is armed any more: a
        # profile emptied while TURBO was on must still get its services back.
        try:
            if _tsvc is not None:
                if _on and svc_armed:
                    _tsvc.stop_profile(_prof)
                elif not _on:
                    _tsvc.restore_all()
        except Exception:
            pass
        if not _on and _hibm is not None and not hib_armed:
            try:
                _hibm.restore_turbo_apps()
            except Exception:
                pass
    threading.Thread(target=_turbo_workers, daemon=True,
                     name="turbo-apply").start()

    return {"on": on, "applied": applied, "admin": admin}


def turbo_armed_summary() -> list[tuple[str, bool]]:
    """Which features fire on the master TURBO switch and whether each is
    armed right now. ONE source for the Quick Actions X/N display - the
    denominator is len() of this list, so new turbo-capable features extend
    the counter automatically."""
    o = _load_prefs().get("optimization", {})
    out = [
        ("Turbo Power Plan", bool(o.get("tpp_on_turbo", False))),
        ("RAM Flush",        bool(o.get("ram_on_turbo", False))),
    ]
    svc = False
    try:
        from core.turbo_manager import turbo_services
        prof = turbo_services.get_active_profile()
        svc = bool(prof and turbo_services.get_profile_services(prof))
    except Exception:
        pass
    out.append(("Service Stop", svc))
    hib = False
    try:
        from import_core import COMPONENTS
        hibm = COMPONENTS.get("core.hibernation_manager")
        hib = bool(hibm is not None and hibm.turbo_behaviors)
    except Exception:
        pass
    out.append(("App Hibernation", hib))
    return out


# ── Turbo Boost page helpers (2026-11-28) ─────────────────────────────────────
# The Turbo Boost page (ui/pages/turbo_boost.py) configures the same prefs the
# feature cards here use, so both always agree: no second copy of a setting.

def turbo_options() -> dict:
    """Everything the Turbo Boost page shows, from the one prefs file."""
    o = _load_prefs().get("optimization", {})
    return {
        "tpp_on_turbo": bool(o.get("tpp_on_turbo", False)),
        "tpp_mode": o.get("tpp_turbo_mode", "max") if o.get("tpp_turbo_mode") in ("max", "default", "eco") else "max",
        "ram_on_turbo": bool(o.get("ram_on_turbo", False)),
        "ram_every": int(o.get("ram_turbo_every_min", 0) or 0),
        "ram_threshold": int(o.get("ram_threshold", 75)),
        "auto_on_game": bool(o.get("turbo_on_game", False)),
    }


def set_turbo_option(key: str, value) -> None:
    """Save one Turbo Boost option and tell the daemon at once."""
    try:
        from core.auto_optimizer import auto_optimizer as _ao
    except Exception:
        _ao = None
    if key == "tpp_on_turbo":
        _save_opt(tpp_on_turbo=bool(value))
        if _ao:
            _ao.set_tpp_on_turbo(bool(value))
    elif key == "tpp_mode":
        _save_opt(tpp_turbo_mode=value)
        if _ao:
            _ao.set_tpp_mode(value)
    elif key == "ram_on_turbo":
        _save_opt(ram_on_turbo=bool(value))
        if _ao:
            _ao.set_ram_on_turbo(bool(value))
    elif key == "ram_every":
        _save_opt(ram_turbo_every_min=int(value))
        if _ao:
            _ao.set_ram_turbo_every(int(value))
    elif key == "auto_on_game":
        _save_opt(turbo_on_game=bool(value))
    _refresh_armed_ui()


def turbo_preview(lang: str = "pl") -> list:
    """What a Launch would do right now, honestly, before it is clicked:
    [{"name", "armed", "text", "blocked"}]. "blocked" names why an armed
    feature would not work (no admin rights)."""
    pl = lang == "pl"
    o = turbo_options()
    admin = _is_admin()
    out = []
    mode_txt = {"max": ("plan Turbo PC (maksymalna wydajność)", "the Turbo PC plan (maximum performance)"),
                "default": ("plan Zrównoważony", "the Balanced plan"),
                "eco": ("plan Oszczędzanie energii", "the Power saver plan")}[o["tpp_mode"]]
    out.append({"name": "Turbo Power Plan", "armed": o["tpp_on_turbo"],
                "text": ("przełączy na " + mode_txt[0]) if pl else ("switches to " + mode_txt[1]),
                "blocked": None if admin else ("brak praw administratora" if pl else "no administrator rights")})
    if o["ram_every"]:
        ram_txt = (f"czyści RAM co {o['ram_every']} min" if pl else f"flushes the RAM every {o['ram_every']} min")
    else:
        ram_txt = (f"czyści RAM, gdy przez 30 s jest powyżej {o['ram_threshold']}%" if pl
                   else f"flushes the RAM when it stays above {o['ram_threshold']}% for 30 s")
    out.append({"name": "RAM Flush", "armed": o["ram_on_turbo"], "text": ram_txt, "blocked": None})
    apps = []
    try:
        from import_core import COMPONENTS
        hibm = COMPONENTS.get("core.hibernation_manager")
        apps = sorted((hibm.turbo_behaviors or {}).keys()) if hibm is not None else []
    except Exception:
        pass
    out.append({"name": "App Hibernation", "armed": bool(apps),
                "text": ((f"usypia w tle: {', '.join(apps[:4])}" + ("…" if len(apps) > 4 else ""))
                         if apps else ("brak wybranych aplikacji" if pl else "no apps chosen")) if pl else
                        ((f"puts to sleep in the background: {', '.join(apps[:4])}" + ("…" if len(apps) > 4 else ""))
                         if apps else "no apps chosen"),
                "blocked": None})
    svcs, prof = [], None
    try:
        from core.turbo_manager import turbo_services
        prof = turbo_services.get_active_profile()
        svcs = turbo_services.get_profile_services(prof) if prof else []
    except Exception:
        pass
    out.append({"name": "Service Stop", "armed": bool(svcs),
                "text": (f"zatrzymuje {len(svcs)} usług (profil {prof})" if pl else
                         f"stops {len(svcs)} services (profile {prof})") if svcs else
                        ("brak profilu usług" if pl else "no service profile"),
                "blocked": None if (admin or not svcs) else
                ("brak praw administratora" if pl else "no administrator rights")})
    return out


def launch_turbo(on: bool) -> dict:
    """The Turbo Boost page's Launch: the master switch plus a before/after
    receipt of what it did (core/opt_receipts), so "faster" has numbers.
    BEFORE is taken on TURBO's worker before any feature acts (it used to be
    taken after the switch, racing the workers), with the number of active
    processes; AFTER 30 s later (2026-12-07)."""
    first = None
    names = {"v": None}
    if on and any(a for _, a in turbo_armed_summary()):
        def first():
            from core.opt_receipts import record as _receipt
            _receipt("Turbo Boost", delay=30.0, detail=lambda: names["v"], procs=True)
    res = set_turbo_active(on, first=first)
    names["v"] = ", ".join(n for n, ok in res.get("applied", []) if ok) or None
    return res


# ═════════════════════════════════════════════════════════════════════════════
# DRAWING HELPERS
# ═════════════════════════════════════════════════════════════════════════════

def _blend_hex(c1: str, c2: str, t: float) -> str:
    """Blend hex colour c1 towards c2 by factor t  (0=c1, 1=c2)."""
    r1,g1,b1 = int(c1[1:3],16), int(c1[3:5],16), int(c1[5:7],16)
    r2,g2,b2 = int(c2[1:3],16), int(c2[3:5],16), int(c2[5:7],16)
    return (f"#{int(r1+(r2-r1)*t):02x}"
            f"{int(g1+(g2-g1)*t):02x}"
            f"{int(b1+(b2-b1)*t):02x}")

def _hex(r, g, b):
    return f"#{max(0,min(255,r)):02x}{max(0,min(255,g)):02x}{max(0,min(255,b)):02x}"

def _sep(parent, color=LINE):
    tk.Frame(parent, bg=color, height=1).pack(fill="x")

def _pill_cv(cv, active: bool, W: int, H: int, on_color=EMERALD):
    """A switch: a round track with a knob (anti-aliased, 2026-12-18)."""
    from ui.components.app_icons import photo

    def _make():
        from PIL import Image, ImageDraw
        k = 4
        im = Image.new("RGBA", (W * k, H * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, W * k - 1, H * k - 1], radius=H * k // 2,
                            fill=_blend_hex(on_color, "#0d1520", 0.45) if active else "#263042")
        x = (W - H if active else 0) * k
        d.ellipse([x + 2 * k, 2 * k, x + (H - 2) * k, (H - 2) * k], fill="#ffffff" if active else "#94a3b8")
        return im.resize((W, H), Image.LANCZOS)
    cv.delete("all")
    img = photo(cv, ("switch", active, W, H, on_color), _make)
    if img is not None:
        cv.create_image(0, 0, image=img, anchor="nw")

def _section_label(parent, text):
    row = tk.Frame(parent, bg=BG)
    row.pack(fill="x", pady=(0, 6))
    tk.Label(row, text=text, font=(_HDR, 7),
             bg=BG, fg=MUTED).pack(side="left")
    tk.Frame(row, bg=LINE, height=1).pack(
        side="left", fill="x", expand=True, padx=8)


# ═════════════════════════════════════════════════════════════════════════════
# HERO HEADER
# ═════════════════════════════════════════════════════════════════════════════

def _build_hero_header(parent, back_fn=None):
    hero = tk.Canvas(parent, bg=BG, height=64, highlightthickness=0)
    hero.pack(fill="x")

    def _draw_hero(e=None):
        hero.delete("all")
        W = hero.winfo_width()
        if W < 10:
            return
        H = 64
        # Gradient bands  (loop var must NOT shadow the i18n `t` used below)
        for y in range(H):
            tt = y / H
            r = int(8   + (18 - 8)   * tt)
            g = int(11  + (22 - 11)  * tt)
            b = int(16  + (38 - 16)  * tt)
            hero.create_line(0, y, W, y, fill=_hex(r, g, b))
        # Accent line
        hero.create_line(0, H-1, W, H-1, fill=BORDER2)
        # Side accent bar
        hero.create_rectangle(0, 0, 3, H, fill=VIOLET, outline="")
        # Title + subtitle
        hero.create_text(18, 18, text="OPTIMIZATION", anchor="w",
                         font=(_HDR, 13), fill=TEXT)
        hero.create_text(18, 38, text=t("optimization.header_sub", default="Features, automation & power management"),
                         anchor="w", font=(_F, 8), fill=MUTED)
        # Feature count badge
        hero.create_rectangle(W - 90, 22, W - 8, 42,
                               fill="#0a0f1a", outline=BORDER2)
        hero.create_text(W - 49, 32,
                          text=f"2 / {_TOTAL}  active",
                          font=(_M, 7), fill=DIM)
        # Back link - quiet, bottom-right (only when back_fn provided)
        if back_fn:
            hero.create_text(W - 10, 57, text="‹ " + t("nav.back_dashboard"),
                             anchor="e", font=(_F, 7), fill="#6b7a90",
                             tags="back_nav")

    hero.bind("<Configure>", _draw_hero)

    if back_fn:
        hero.tag_bind("back_nav", "<Button-1>", lambda e=None: back_fn())
        hero.tag_bind("back_nav", "<Enter>",
                      lambda e=None: hero.itemconfig("back_nav", fill="#8b5cf6"))
        hero.tag_bind("back_nav", "<Leave>",
                      lambda e=None: hero.itemconfig("back_nav", fill="#6b7a90"))


# ═════════════════════════════════════════════════════════════════════════════
# SNAPSHOT STRIP  (kept from original)
# ═════════════════════════════════════════════════════════════════════════════

def _build_snapshot_strip(parent):
    """CPU / RAM / Disk live tile strip - redraws every 1 second."""
    strip = tk.Frame(parent, bg=SURFACE,
                     highlightbackground=BORDER, highlightthickness=1)
    strip.pack(fill="x", padx=12, pady=(0, 8))

    # Pre-compute blended fill colours (9 % of accent over SURFACE #111520)
    _sr, _sg, _sb = 0x11, 0x15, 0x20
    def _fill(col, t=0.09):
        cr, cg, cb = int(col[1:3], 16), int(col[3:5], 16), int(col[5:7], 16)
        return (f"#{int(_sr+(cr-_sr)*t):02x}"
                f"{int(_sg+(cg-_sg)*t):02x}"
                f"{int(_sb+(cb-_sb)*t):02x}")

    metric_defs = [
        ("CPU",  AMBER,   "cpu"),
        ("RAM",  BLUE,    "ram"),
        ("C:\\", EMERALD, "disk"),
    ]
    _canvases: list = []  # (canvas, col, fill_col, key)

    for i, (lbl, col, _key) in enumerate(metric_defs):
        if i:
            tk.Frame(strip, bg=BORDER, width=1).pack(side="left", fill="y", pady=6)

        cv = tk.Canvas(strip, bg=SURFACE, highlightthickness=0, height=44)
        cv.pack(side="left", expand=True, fill="x")
        _canvases.append((cv, col, _fill(col), lbl, _key))

    def _redraw_cv(_cv, _col, _fc, _lbl, pct):
        _cv.delete("all")
        W, H = _cv.winfo_width(), _cv.winfo_height()
        if W < 4 or H < 4:
            return
        fw = int(W * pct / 100)
        if fw > 0:
            _cv.create_rectangle(0, 0, fw, H, fill=_fc, outline="")
        mid = H // 2
        _cv.create_text(12, mid - 7, text=_lbl, anchor="w",
                        fill=MUTED, font=(_F, 7))
        _cv.create_text(12, mid + 8, text=f"{pct:.0f}%", anchor="w",
                        fill=_col, font=(_F, 9, "bold"))

    # Bind Configure for initial draw (correct width after layout)
    for cv, col, fc, lbl, _key in _canvases:
        cv.bind("<Configure>",
                lambda e=None, _c=cv, _co=col, _f=fc, _l=lbl: _redraw_cv(_c, _co, _f, _l, 0))

    def _refresh():
        try:
            import psutil
            cpu_v  = _cpu_pct("optimization")
            ram_v  = psutil.virtual_memory().percent
            disk_v = psutil.disk_usage("C:\\").percent
        except Exception:
            cpu_v = ram_v = disk_v = 0.0
        vals = {"cpu": cpu_v, "ram": ram_v, "disk": disk_v}

        for cv, col, fc, lbl, key in _canvases:
            try:
                if cv.winfo_exists():
                    _redraw_cv(cv, col, fc, lbl, vals.get(key, 0))
            except Exception:
                pass

        # Reschedule while strip is alive
        try:
            if strip.winfo_exists():
                strip.after(1000, _refresh)
        except Exception:
            pass

    strip.after(600, _refresh)  # first tick after UI settles


# ═════════════════════════════════════════════════════════════════════════════
# QUICK ACTIONS  (left panel)
# ═════════════════════════════════════════════════════════════════════════════

def _build_quick_actions(parent, nav_callback=None):
    """
    4 Quick Actions:
      1. Startup Apps Manager  -> navigate to startup_manager
      2. Services Manager      -> navigate to services_manager
      3. Disk Defragmenter     -> open dfrgui
      4. Weekly Perf Report    -> open report Toplevel
    """
    _section_label(parent, t("optimization.section_quick_actions", default="QUICK ACTIONS"))

    # ── TURBO armed panel (2026-07-18): what the master TURBO switch will
    #    actually fire, as X/N + per-feature dots. ONE source of truth:
    #    turbo_armed_summary(). Refreshes when the ON TURBO pills change.
    tw = tk.Frame(parent, bg="#120a10",
                  highlightbackground=BORD_L, highlightthickness=1)
    tw.pack(fill="x", pady=(0, 5))
    thead = tk.Frame(tw, bg="#120a10")
    thead.pack(fill="x", padx=10, pady=(4, 0))
    tk.Label(thead, text="TURBO", font=(_HDR, 9, "bold"),
             bg="#120a10", fg=BORD_L).pack(side="left")
    armed_lbl = tk.Label(thead, text="", font=(_F, 8, "bold"),
                         bg="#120a10", fg=MUTED)
    armed_lbl.pack(side="right")
    trows = tk.Frame(tw, bg="#120a10")
    trows.pack(fill="x", padx=10, pady=(0, 4))

    def _refresh_armed():
        try:
            if not trows.winfo_exists():
                return
        except Exception:
            return
        for w in trows.winfo_children():
            w.destroy()
        feats = turbo_armed_summary()
        n_on = sum(1 for _, a in feats if a)
        armed_lbl.config(
            text=f"{n_on}/{len(feats)} " + t("optimization.turbo_armed",
                                             default="armed"),
            fg=(MUTED if n_on == 0 else AMBER if n_on < len(feats) else "#f43f5e"))
        for name, armed in feats:
            r = tk.Frame(trows, bg="#120a10")
            r.pack(fill="x")
            tk.Label(r, text="●" if armed else "○", font=(_M, 7),
                     bg="#120a10", fg=EMERALD if armed else DIM
                     ).pack(side="left")
            tk.Label(r, text=" " + name, font=(_F, 7),
                     bg="#120a10", fg=TEXT if armed else MUTED
                     ).pack(side="left")
    _ARMED_UI["refresh"] = _refresh_armed
    _refresh_armed()

    wrap = tk.Frame(parent, bg=CARD,
                    highlightbackground=BORDER, highlightthickness=1)
    wrap.pack(fill="x", pady=(4, 0))

    # Status bar (shared)
    status_lbl = tk.Label(wrap, text="",
                          font=(_M, 7), bg="#0a0d14", fg=MUTED,
                          pady=2, padx=8, anchor="w")

    def _say(text, color=MUTED):
        """The line is there only when it has something to say (it used to be
        an empty strip above the actions)."""
        try:
            status_lbl.config(text=text, fg=color)
            status_lbl.pack(fill="x", side="bottom")
        except Exception:
            pass

    # ── Action definitions ────────────────────────────────────────────────────
    #   kind: "nav" | "run" | "report"
    _QA = [
        {"key": "startup", "label": "Startup Apps",  "sub": "Manager",
         "color": EMERALD, "icon": "up",
         "kind": "nav",  "page": "startup_manager", "btn": "OPEN"},

        {"key": "services", "label": "Services",     "sub": "Manager",
         "color": VIOLET,  "icon": "stack",
         "kind": "nav",  "page": "services_manager", "btn": "OPEN"},

        {"key": "defrag",   "label": "Disk",         "sub": "Defragmenter",
         "color": "#6b7a8d", "icon": "disk",
         "kind": "run",  "fn": _run_defrag, "btn": "RUN"},

        {"key": "report",   "label": "Weekly Performance", "sub": "Report",
         "color": EMERALD,  "icon": "receipt",
         "kind": "report", "btn": "VIEW",
         "row_bg": "#081410"},   # dark green background
    ]

    for i, qa in enumerate(_QA):
        if i > 0:
            _sep(wrap, LINE)

        row_bg = qa.get("row_bg", CARD)
        row = tk.Frame(wrap, bg=row_bg)
        row.pack(fill="x")

        col   = qa["color"]
        label = t(f"optimization.quick_actions.{qa['key']}.label", default=qa["label"])
        sub   = t(f"optimization.quick_actions.{qa['key']}.sub",  default=qa["sub"])
        btn_t = t(f"optimization.btn_{qa['btn'].lower()}",         default=qa["btn"])

        from ui.components import app_icons as _ic
        tk.Label(row, image=_ic.icon(qa["icon"], 18, _blend_hex(col, "#ffffff", 0.25), master=row), bg=row_bg).pack(
            side="left", padx=(9, 7), pady=7)

        # RUN / OPEN / VIEW button, packed BEFORE the text so the text is
        # what gives way (the button was cut to "VI" once fonts grew)
        btn = tk.Label(row, text=btn_t, font=(_HDR, 7),
                       bg=row_bg, fg=col, cursor="hand2",
                       padx=10, pady=4,
                       highlightbackground=col, highlightthickness=1)
        btn.pack(side="right", padx=8, pady=6)
        _ACTION_BTNS[qa["key"]] = (btn, col)

        # Text block: label + subtitle
        txt = tk.Frame(row, bg=row_bg)
        txt.pack(side="left", fill="both", expand=True)
        _lab = tk.Label(txt, text=label, font=(_HDR, 9),
                        bg=row_bg, fg="#a0b4cc" if row_bg == CARD else "#4aaa70",
                        anchor="w", justify="left")
        _lab.pack(anchor="w", fill="x", pady=(1, 0))
        _wrap_to_width(_lab, txt)
        if sub:
            _sl = tk.Label(txt, text=sub, font=(_F, 8), bg=row_bg,
                           fg="#9fb0c6", anchor="w", justify="left")
            _sl.pack(anchor="w", fill="x", pady=(0, 1))
            _wrap_to_width(_sl, txt)

        # ── Bind action ───────────────────────────────────────────────────────
        kind = qa["kind"]

        if kind == "nav":
            page_id = qa["page"]
            def _mk_nav(pid, b, c, bg):
                def _h(e=None):
                    if nav_callback:
                        nav_callback(pid)
                    else:
                        # Fallback: show page id in status
                        _say(f"Navigate -> {pid}")
                return _h
            btn.bind("<Button-1>", _mk_nav(page_id, btn, col, row_bg))

        elif kind == "run":
            fn  = qa["fn"]
            def _mk_run(f, b, c, orig_lbl):
                def _h(e=None):
                    b.config(text="...", fg=MUTED, bg="#0a0d14",
                             highlightbackground=BORDER)

                    def _done(res):
                        ok, msg = res
                        t2, c2 = ("DONE", EMERALD) if ok else ("FAIL", RED)
                        b.config(text=t2, fg=c2, highlightbackground=c2,
                                 bg="#0a1a10" if ok else "#1a0a0a")
                        _say(msg, c2)
                        _bg_ui.later(b, 3, lambda: b.config(
                            text=orig_lbl, fg=c, bg=CARD, highlightbackground=c))
                    # f runs on a thread and touches no Tk (ui/bg.py)
                    _bg_ui.run(b, f, _done, name="opt-quick-action")
                return _h
            btn.bind("<Button-1>", _mk_run(fn, btn, col, btn_t))

        elif kind == "report":
            def _mk_report(b):
                def _h(e=None):
                    root_w = b.winfo_toplevel()
                    _show_weekly_report(root_w)
                return _h
            btn.bind("<Button-1>", _mk_report(btn))

        btn.bind("<Enter>", lambda e=None, b=btn: b.config(fg="#ffffff"))
        btn.bind("<Leave>", lambda e=None, b=btn, c=col: b.config(fg=c))


# ─────────────────────────────────────────────────────────────────────────────
# LIVE NOW  - compact auto-refresh mini-bars for the left sidebar
# ─────────────────────────────────────────────────────────────────────────────

def _build_live_mini(parent):
    """CPU / RAM / GPU live bars - updates every 2 s via after()."""
    _section_label(parent, t("optimization.section_live_now", default="LIVE NOW"))

    wrap = tk.Frame(parent, bg=CARD,
                    highlightbackground=BORDER, highlightthickness=1)
    wrap.pack(fill="x", pady=(4, 0))

    _metrics = [("CPU", AMBER), ("RAM", BLUE), ("GPU", VIOLET)]
    _val_lbls: dict = {}
    _bar_cvs:  dict = {}

    for idx, (name, col) in enumerate(_metrics):
        if idx:
            _sep(wrap, LINE)
        row = tk.Frame(wrap, bg=CARD)
        row.pack(fill="x", padx=8, pady=(2, 0))

        # Label row: name  •••  value
        hdr = tk.Frame(row, bg=CARD)
        hdr.pack(fill="x")
        tk.Label(hdr, text=name, font=(_F, 7, "bold"),
                 bg=CARD, fg="#9fb0c6").pack(side="left")
        vl = tk.Label(hdr, text="-", font=(_F, 8, "bold"),
                      bg=CARD, fg=col)
        vl.pack(side="right")
        _val_lbls[name] = vl

        # Thin progress bar
        bar_bg = tk.Frame(row, bg=BORDER, height=2)
        bar_bg.pack(fill="x", pady=(1, 3))
        barcv = tk.Canvas(bar_bg, bg=BORDER, height=2, highlightthickness=0)
        barcv.pack(fill="x")
        _bar_cvs[name] = (barcv, col)

    def _refresh():
        try:
            import psutil
            cpu_p = psutil.cpu_percent(0)
            ram_p = psutil.virtual_memory().percent
            gpu_p = 0.0
            try:
                from hck_gpt.data.live_sensors import get as _ls_get
                gpu_p = float(_ls_get("gpu_load") or 0)
                if gpu_p < 0:                   # the sensor table was not opened yet: the monitor's own reading
                    gpu_p = float(_NAV["win"].monitor.read_snapshot().get("gpu_percent") or 0)
            except Exception:
                pass
            vals = {"CPU": cpu_p, "RAM": ram_p, "GPU": gpu_p}
            for nm, (barcv, col) in _bar_cvs.items():
                pct = vals.get(nm, 0)
                if _val_lbls[nm].winfo_exists():
                    # -1 means "no reading" (no NVIDIA card): it showed "-1%"
                    _val_lbls[nm].config(text=f"{pct:.0f}%" if pct >= 0 else "--")
                if barcv.winfo_exists():
                    barcv.delete("all")
                    W = barcv.winfo_width()
                    if W > 2 and pct > 0:
                        fw = max(1, int(W * pct / 100))
                        barcv.create_rectangle(0, 0, fw, 2,
                                               fill=col, outline="")
        except Exception:
            pass
        # Reschedule only if widget still alive
        try:
            if _val_lbls["CPU"].winfo_exists():
                _val_lbls["CPU"].after(2000, _refresh)
        except Exception:
            pass

    wrap.after(800, _refresh)   # first tick after UI settles


# ═════════════════════════════════════════════════════════════════════════════
# CUSTOM EXPAND BUILDERS  - rich content for TURBO Service Stop & Process Guard
# ═════════════════════════════════════════════════════════════════════════════

def _build_svc_expand(parent: tk.Frame, card: tk.Frame) -> None:
    """TURBO Service Stop expanded panel: profile chips -> service list -> stop/restore."""
    _BG  = "#090c14"
    _BD  = "#19243a"
    _MUT = "#8f9db2"
    _DARK = "#060910"

    # ── Profile selector ──────────────────────────────────────────────────────
    top = tk.Frame(parent, bg=_BG)
    top.pack(fill="x", padx=10, pady=(8, 4))
    tk.Label(top, text=_w("PROFILE"), font=(_HDR, 8),
             bg=_BG, fg=_MUT).pack(side="left", padx=(0, 8))

    _sel   = {"key": "gaming"}
    _chips: dict = {}

    svc_rows:  dict = {}   # svc -> status Label
    count_lbl = tk.Label(parent, text="", font=(_HDR, 8),
                         bg=_BG, fg=_MUT, anchor="w")
    count_lbl.pack(anchor="w", padx=10, pady=(0, 2))

    list_frame = tk.Frame(parent, bg=_DARK,
                          highlightbackground=_BD, highlightthickness=1)
    list_frame.pack(fill="x", padx=10, pady=(0, 6))

    def _redraw_list(pkey):
        for w in list_frame.winfo_children():
            w.destroy()
        svc_rows.clear()
        # Read the EFFECTIVE list (user overrides > preset) so MANAGER and any
        # edits made in the Services Manager configurator show up here too.
        svcs = (turbo_services.get_profile_services(pkey)
                if (_TURBO_MGR_OK and turbo_services) else [])
        pcolor = PROFILES.get(pkey, {}).get("color", BORD_L) if _TURBO_MGR_OK else BORD_L
        count_lbl.config(text=_w("{n} services will stop", n=len(svcs)),
                         fg=pcolor)
        for svc in svcs[:9]:
            row = tk.Frame(list_frame, bg=_DARK)
            row.pack(fill="x", padx=6, pady=1)
            tk.Label(row, text="─", font=(_BODY, 7),
                     bg=_DARK, fg=_BD).pack(side="left")
            friendly = _SVC_LABELS.get(svc, svc)
            tk.Label(row, text=friendly, font=(_F, 8),
                     bg=_DARK, fg="#7f93ad", anchor="w",
                     ).pack(side="left", padx=(4, 0), fill="x", expand=True)
            sl = tk.Label(row, text="", font=(_F, 8), bg=_DARK, fg=_MUT)
            sl.pack(side="right", padx=4)
            svc_rows[svc] = sl
        if len(svcs) > 9:
            tk.Label(list_frame, text=_w("  + {n} more services…", n=len(svcs) - 9),
                     font=(_F, 8), bg=_DARK, fg=_MUT, anchor="w",
                     pady=2).pack(anchor="w", padx=6)
        elif not svcs:
            tk.Label(list_frame, text=_w("  (turbo_manager not available)"),
                     font=(_F, 8), bg=_DARK, fg=_MUT, pady=4).pack(anchor="w", padx=6)
        card.update_idletasks()

    def _sel_profile(pkey):
        _sel["key"] = pkey
        if _TURBO_MGR_OK and turbo_services:
            turbo_services.set_active_profile(pkey)   # sync with Services Manager
        pdata = PROFILES.get(pkey, {}) if _TURBO_MGR_OK else {}
        pcol  = pdata.get("color", BORD_L)
        pbg   = pdata.get("bg",    "#0a0812")
        for k2, (ch2, c2, _) in _chips.items():
            is_me = (k2 == pkey)
            if k2 == "manager":
                # MANAGER stays on a white background; selection shown as violet border
                ch2.config(bg="#f5f5f5", fg="#0a0a0a",
                           highlightbackground="#8b5cf6" if is_me else "#cfd2d6")
            else:
                ch2.config(
                    bg    = pdata.get("bg", pbg) if is_me else _BG,
                    fg    = pcol if is_me else _MUT,
                    highlightbackground = pcol if is_me else _BD,
                )
        _redraw_list(pkey)

    for pkey, pdata in (PROFILES.items() if _TURBO_MGR_OK else []):
        pcol = pdata["color"]
        is_mgr = (pkey == "manager")
        ch = tk.Label(top, text=pdata["label"].upper(),
                      font=(_HDR, 8), cursor="hand2", padx=9, pady=3,
                      bg="#f5f5f5" if is_mgr else _BG,
                      fg="#0a0a0a" if is_mgr else _MUT,
                      highlightbackground="#cfd2d6" if is_mgr else _BD,
                      highlightthickness=1)
        ch.pack(side="left", padx=(2, 0) if is_mgr else 2)
        _chips[pkey] = (ch, pcol, pdata.get("bg", _BG))
        ch.bind("<Button-1>", lambda e=None, k=pkey: _sel_profile(k))
        if is_mgr:
            # Clickable info badge - jumps to the Services Manager configurator
            info = tk.Label(top, text="ⓘ", font=(_HDR, 8, "bold"), bg=_BG,
                            fg="#8b5cf6", cursor="hand2")
            info.pack(side="left", padx=(0, 2))
            info.bind("<Button-1>",
                      lambda e=None: _NAV["cb"]("services_manager") if _NAV["cb"] else None)
            info.bind("<Enter>", lambda e=None, w=info: w.config(fg="#c4b5fd"))
            info.bind("<Leave>", lambda e=None, w=info: w.config(fg="#8b5cf6"))

    _sel_profile(turbo_services.get_active_profile()
                 if (_TURBO_MGR_OK and turbo_services) else "gaming")  # active profile (synced)

    # ── Action row ────────────────────────────────────────────────────────────
    btn_row = tk.Frame(parent, bg=_BG)
    btn_row.pack(fill="x", padx=10, pady=(0, 4))

    act_lbl = tk.Label(btn_row, text="",
                       font=(_F, 8), bg=_BG, fg=_MUT, anchor="w")
    act_lbl.pack(side="left", fill="x", expand=True)

    restore_btn = tk.Label(btn_row, text=_w("RESTORE  ALL"),
                           font=(_HDR, 8),
                           bg=_BG, fg=_MUT, cursor="hand2",
                           padx=8, pady=3,
                           highlightbackground=_BD, highlightthickness=1)
    restore_btn.pack(side="right", padx=(4, 0))

    stop_btn = tk.Label(btn_row, text=_w("STOP  PROFILE"),
                        font=(_HDR, 8),
                        bg="#130508", fg=BORD_L, cursor="hand2",
                        padx=8, pady=3,
                        highlightbackground=BORD, highlightthickness=1)
    stop_btn.pack(side="right")

    if not (_TURBO_MGR_OK and turbo_services and turbo_services.is_admin):
        tk.Label(parent,
                 text=_w("⚠  Requires Administrator"),
                 font=(_F, 8), bg=_BG, fg=AMBER, anchor="w",
                 ).pack(anchor="w", padx=10, pady=(0, 6))
        from ui.components import admin_button
        _ab = admin_button.add(parent, "optimization")
        if _ab is not None:
            _ab.pack(anchor="w", padx=10, pady=(0, 6))
    else:
        tk.Frame(parent, bg=_BD, height=1).pack(fill="x", padx=10, pady=(0, 6))

    # Wire buttons
    def _do_stop(e=None):
        if not (_TURBO_MGR_OK and turbo_services):
            act_lbl.config(text=_w("turbo_manager unavailable"), fg=RED)
            return
        if not turbo_services.is_admin:
            act_lbl.config(text=_w("Needs Administrator rights"), fg=AMBER)
            return
        stop_btn.config(text=_w("stopping…"), fg=MUTED)
        key = _sel["key"]

        def _work(key=key):
            # Receipt opens BEFORE the services go down, so the comparison is
            # honest: every optimiser claims it helped, this one prints the
            # numbers from either side of the action.
            try:
                from core.opt_receipts import record as _receipt
                _receipt(f"TURBO services: {key}")
            except Exception:
                pass
            return turbo_services.stop_profile(key, by="manual")

        def _done(results):
            ok_n = sum(1 for _, ok, _ in results if ok)
            for svc, sl in svc_rows.items():
                hit = next((ok for s, ok, _ in results if s == svc), None)
                if sl.winfo_exists():
                    sl.config(text=_w("✓ stopped") if hit else "", fg=BORD_L if hit else _MUT)
            stop_btn.config(text=_w("STOP  PROFILE"), fg=BORD_L)
            if act_lbl.winfo_exists():
                act_lbl.config(text=_w("{n} services stopped", n=ok_n), fg=BORD_L if ok_n > 0 else MUTED)
        _bg_ui.run(stop_btn, _work, _done, name="turbo-stop")

    def _do_restore(e=None):
        if not (_TURBO_MGR_OK and turbo_services):
            return
        restore_btn.config(text=_w("restoring…"), fg=MUTED)

        def _done(results):
            ok_n = sum(1 for _, ok, _ in results if ok)
            for sl in svc_rows.values():
                if sl.winfo_exists():
                    sl.config(text="")
            restore_btn.config(text=_w("RESTORE  ALL"), fg=_MUT)
            if act_lbl.winfo_exists():
                act_lbl.config(text=(_w("{n} services restored", n=ok_n) if ok_n
                                     else _w("Nothing to restore - already running")),
                               fg=EMERALD if ok_n else _MUT)
        _bg_ui.run(restore_btn, turbo_services.restore_all, _done, name="turbo-restore")

    stop_btn.bind("<Button-1>", _do_stop)
    restore_btn.bind("<Button-1>", _do_restore)
    stop_btn.bind("<Enter>", lambda e=None: stop_btn.config(fg="#ffffff"))
    stop_btn.bind("<Leave>", lambda e=None: stop_btn.config(fg=BORD_L))
    restore_btn.bind("<Enter>", lambda e=None: restore_btn.config(fg=EMERALD))
    restore_btn.bind("<Leave>", lambda e=None: restore_btn.config(fg=_MUT))


def _build_guard_expand(parent: tk.Frame, card: tk.Frame) -> None:
    """Process Guard expanded panel: idle threshold -> auto-suspend -> live process list."""
    _BG   = "#090c14"
    _BD   = "#19243a"
    _MUT  = "#8f9db2"
    _DARK = "#060910"

    # ── Idle threshold chips ──────────────────────────────────────────────────
    thr_row = tk.Frame(parent, bg=_BG)
    thr_row.pack(fill="x", padx=10, pady=(8, 4))
    tk.Label(thr_row, text=_w("IDLE THRESHOLD"), font=(_HDR, 8),
             bg=_BG, fg=_MUT).pack(side="left", padx=(0, 8))

    _thr_chips: dict = {}
    _thresh = {"secs": IDLE_SECONDS_DEFAULT}

    def _sel_thr(secs, save=True):
        _thresh["secs"] = secs
        if _TURBO_MGR_OK and turbo_processes:
            turbo_processes.idle_threshold = secs
        if save:
            # the SAME value as Settings > TURBO > idle threshold (2026-11-15:
            # this card always reopened on 5 MIN and ignored that setting)
            _set_app_setting(turbo_idle_seconds=int(secs))
        for s, (ch, _) in _thr_chips.items():
            is_me = (s == secs)
            ch.config(
                bg    = "#0d1128" if is_me else _BG,
                fg    = VIOLET    if is_me else _MUT,
                highlightbackground = VIOLET if is_me else _BD,
            )

    for lbl, secs in [("3 MIN", 180), ("5 MIN", 300), ("10 MIN", 600)]:
        ch = tk.Label(thr_row, text=lbl, font=(_HDR, 8),
                      bg=_BG, fg=_MUT, cursor="hand2",
                      padx=8, pady=3,
                      highlightbackground=_BD, highlightthickness=1)
        ch.pack(side="left", padx=2)
        _thr_chips[secs] = (ch, VIOLET)
        ch.bind("<Button-1>", lambda e=None, s=secs: _sel_thr(s))
    try:
        _saved_secs = int(_app_setting("turbo_idle_seconds", 300))
    except (TypeError, ValueError):
        _saved_secs = 300
    _sel_thr(_saved_secs if _saved_secs in _thr_chips else 300, save=False)

    # ── What an idle app gets (2026-12-12) ────────────────────────────────────
    mode_row = tk.Frame(parent, bg=_BG)
    mode_row.pack(fill="x", padx=10, pady=(0, 4))
    tk.Label(mode_row, text=_w("WHEN IDLE"), font=(_HDR, 8),
             bg=_BG, fg=_MUT).pack(side="left", padx=(0, 8))
    _mode_chips: dict = {}
    mode_hint = tk.Label(mode_row, text="", font=(_F, 8), bg=_BG, fg=_MUT)

    def _sel_mode(mode, save=True):
        if _TURBO_MGR_OK and turbo_processes:
            turbo_processes.mode = mode
        if save:
            _set_app_setting(turbo_guard_mode=mode)
        for m, ch in _mode_chips.items():
            on = (m == mode)
            ch.config(bg="#0d1128" if on else _BG, fg=VIOLET if on else _MUT,
                      highlightbackground=VIOLET if on else _BD)
        mode_hint.config(text=t("optimization.guard_hint_" + mode, {
            "slow": "keeps working on less power",
            "pause": "stops until you open it, 30 min at most"}[mode]))

    for _m, _lbl in (("slow", "SLOW DOWN"), ("pause", "FULL PAUSE")):
        ch = tk.Label(mode_row, text=_w(_lbl), font=(_HDR, 8), bg=_BG, fg=_MUT,
                      cursor="hand2", padx=8, pady=3,
                      highlightbackground=_BD, highlightthickness=1)
        ch.pack(side="left", padx=2)
        ch.bind("<Button-1>", lambda e=None, m=_m: _sel_mode(m))
        _mode_chips[_m] = ch
    mode_hint.pack(side="left", padx=(8, 0))
    _sel_mode("pause" if _app_setting("turbo_guard_mode", "slow") == "pause" else "slow", save=False)

    # ── AUTO toggle row ───────────────────────────────────────────────────────
    auto_row = tk.Frame(parent, bg=_BG)
    auto_row.pack(fill="x", padx=10, pady=(0, 6))
    tk.Label(auto_row, text=_w("AUTO"), font=(_HDR, 8),
             bg=_BG, fg=_MUT).pack(side="left", padx=(0, 8))

    auto_pill = tk.Canvas(auto_row, width=32, height=15,
                          bg=_BG, highlightthickness=0, cursor="hand2")
    auto_pill.pack(side="left")
    _pill_cv(auto_pill, False, 32, 15, VIOLET)

    mon_lbl = tk.Label(auto_row, text=_w("inactive"),
                       font=(_F, 8), bg=_BG, fg=_MUT)
    mon_lbl.pack(side="left", padx=(8, 0))

    tk.Frame(auto_row, bg=_BD, width=1).pack(side="left", fill="y", padx=10)

    # Security notice
    sec_lbl = tk.Label(auto_row, text=_w("✓ anti-spoof check"),
                       font=(_F, 8), bg=_BG, fg="#5fae7e")
    sec_lbl.pack(side="left")

    # ── Process list ──────────────────────────────────────────────────────────
    tk.Frame(parent, bg=_BD, height=1).pack(fill="x", padx=10)

    list_hdr = tk.Frame(parent, bg=_BG)
    list_hdr.pack(fill="x", padx=10, pady=(4, 0))
    count_lbl = tk.Label(list_hdr, text=_w("{n} slowed or paused", n=0),
                         font=(_HDR, 8), bg=_BG, fg=_MUT)
    count_lbl.pack(side="left")

    resume_all_btn = tk.Label(list_hdr, text=_w("RESUME ALL"),
                              font=(_HDR, 8),
                              bg=_BG, fg=_MUT, cursor="hand2",
                              padx=6, pady=2,
                              highlightbackground=_BD, highlightthickness=1)
    resume_all_btn.pack(side="right")

    proc_frame = tk.Frame(parent, bg=_DARK,
                          highlightbackground=_BD, highlightthickness=1)
    proc_frame.pack(fill="x", padx=10, pady=(2, 8))

    tk.Label(proc_frame,
             text=_w("  Nothing slowed or paused   -   switch AUTO on to begin"),
             font=(_F, 8), bg=_DARK, fg=_MUT, anchor="w", pady=5
             ).pack(fill="x")

    def _refresh():
        for w in proc_frame.winfo_children():
            w.destroy()
        procs = turbo_processes.suspended_list if (_TURBO_MGR_OK and turbo_processes) else []
        n = len(procs)
        count_lbl.config(
            text=_w("{n} slowed or paused", n=n),
            fg=VIOLET if n else _MUT)
        if not procs:
            tk.Label(proc_frame,
                     text=_w("  Nothing slowed or paused   -   switch AUTO on to begin"),
                     font=(_F, 8), bg=_DARK, fg=_MUT, anchor="w", pady=5
                     ).pack(fill="x")
            return
        for info in procs[:8]:
            pid  = info["pid"]
            name = info["name"]
            idle = info["idle_seconds"]
            susp = info.get("suspicious", False)
            row = tk.Frame(proc_frame, bg=_DARK)
            row.pack(fill="x", padx=6, pady=1)
            dot_c = AMBER if susp else VIOLET
            tk.Label(row, text="●", font=(_BODY, 7),
                     bg=_DARK, fg=dot_c).pack(side="left")
            nm_lbl = tk.Label(row, text=name, font=(_F, 8),
                              bg=_DARK, fg="#7f93ad", anchor="w")
            nm_lbl.pack(side="left", padx=(3, 0), fill="x", expand=True)
            if susp:
                tk.Label(row, text="⚠", font=(_BODY, 7),
                         bg=_DARK, fg=AMBER).pack(side="left", padx=2)
            idle_m = max(0, idle) // 60
            tk.Label(row, text=_w("paused" if info.get("mode") == "pause" else "slowed") + f" {idle_m}m",
                     font=(_F, 8), bg=_DARK, fg=_MUT).pack(side="left", padx=4)
            rb = tk.Label(row, text=_w("▶ RESUME"),
                          font=(_HDR, 8),
                          bg=_DARK, fg=VIOLET, cursor="hand2",
                          padx=5, pady=1,
                          highlightbackground=VIOLET, highlightthickness=1)
            rb.pack(side="right", padx=(0, 2))
            rb.bind("<Button-1>",
                    lambda e=None, p=pid: (turbo_processes.resume(p), _refresh()))
            rb.bind("<Enter>", lambda e=None, b=rb: b.config(fg="#ffffff"))
            rb.bind("<Leave>", lambda e=None, b=rb: b.config(fg=VIOLET))
        if len(procs) > 8:
            tk.Label(proc_frame, text=_w("  + {n} more…", n=len(procs) - 8),
                     font=(_F, 8), bg=_DARK, fg=_MUT, anchor="w"
                     ).pack(anchor="w", padx=6)
        card.update_idletasks()

    # Auto-suspend toggle
    _auto = {"on": False}

    def _toggle_auto(e=None):
        if not (_TURBO_MGR_OK and turbo_processes):
            mon_lbl.config(text=_w("unavailable"), fg=RED)
            return
        _auto["on"] = not _auto["on"]
        _pill_cv(auto_pill, _auto["on"], 32, 15, VIOLET)
        if _auto["on"]:
            turbo_processes.start(_thresh["secs"])
            # Process suspension does nothing until something has been idle
            # past the threshold, so the receipt waits for the threshold plus
            # a settle window before measuring. The count is read at AFTER
            # time, so it reports what actually got suspended.
            try:
                from core.opt_receipts import record as _receipt
                _secs = int(_thresh["secs"])
                _receipt(
                    "TURBO process suspension",
                    delay=_secs + 30,
                    detail=lambda: "%d processes slowed or paused"
                                   # suspended_list is a property: calling
                                   # it raised TypeError, so this receipt
                                   # never recorded its result
                                   % len(turbo_processes.suspended_list),
                )
            except Exception:
                pass
            mon_lbl.config(text=_w("monitoring…"), fg=VIOLET)
            sec_lbl.config(fg=EMERALD)
            _tick()
        else:
            turbo_processes.stop()
            mon_lbl.config(text=_w("inactive"), fg=_MUT)
            sec_lbl.config(fg="#5fae7e")
            _refresh()

    def _tick():
        if not _auto["on"]:
            return
        try:
            if proc_frame.winfo_exists():
                _refresh()
                proc_frame.after(4000, _tick)
        except Exception:
            pass

    def _resume_all(e=None):
        if _TURBO_MGR_OK and turbo_processes:
            n = turbo_processes.resume_all()
            _refresh()
            count_lbl.config(text=_w("{n} resumed ✓", n=n), fg=EMERALD)

    auto_pill.bind("<Button-1>", _toggle_auto)
    resume_all_btn.bind("<Button-1>", _resume_all)
    resume_all_btn.bind("<Enter>", lambda e=None: resume_all_btn.config(fg=EMERALD))
    resume_all_btn.bind("<Leave>", lambda e=None: resume_all_btn.config(fg=_MUT))


# ═════════════════════════════════════════════════════════════════════════════
# BACKGROUND APP HIBERNATION - expanded panel
# ═════════════════════════════════════════════════════════════════════════════

def _build_hibernation_expand(parent: tk.Frame, card: tk.Frame) -> None:
    """
    Background App Hibernation expanded panel.
    Tab 1 - Unused Apps: Sleep/Ignore per process; TURBO Configure mode shows
            per-process Behaviour on TURBO selector (None / Low Priority / Freeze).
    Tab 2 - Ignored Apps: list with Remove button.
    Turbo behaviors are automatically applied when Turbo PP activates.
    """
    _BG    = "#090c14"
    _BD    = "#1a2540"   # slightly lighter border for contrast
    _MUT   = "#4d6888"   # readable muted (was #334560 - nearly invisible)
    _SOFT  = "#6b85a0"   # secondary text (readable on dark)
    _DARK  = "#060910"
    _TEAL  = "#14b8a6"
    _TEALM = "#0f766e"

    # ── Load backends lazily ──────────────────────────────────────────────────
    try:
        from import_core import COMPONENTS
        _tracker = COMPONENTS.get("core.app_activity_tracker")
        _hibm    = COMPONENTS.get("core.hibernation_manager")
    except Exception:
        _tracker = _hibm = None

    # ── State ─────────────────────────────────────────────────────────────────
    _thresh      = {"min": 15}
    _turbo_mode  = {"on": False}   # True → show Turbo Configure selectors per row
    _thr_chips:  dict = {}

    def _sel_thr(minutes, save=True):
        _thresh["min"] = minutes
        if save:
            _save_opt(hib_idle_min=int(minutes))   # was forgotten on reopen
        for m, ch in _thr_chips.items():
            is_me = (m == minutes)
            ch.config(
                bg=("#0d1128" if is_me else _BG),
                fg=(_TEAL    if is_me else _MUT),
                highlightbackground=(_TEAL if is_me else _BD),
            )

    # ── Threshold chips ───────────────────────────────────────────────────────
    thr_row = tk.Frame(parent, bg=_BG)
    thr_row.pack(fill="x", padx=10, pady=(8, 4))
    tk.Label(thr_row, text=_w("INACTIVE SINCE"), font=(_HDR, 8),
             bg=_BG, fg=_MUT).pack(side="left", padx=(0, 8))

    for lbl, mins in [("10 MIN", 10), ("15 MIN", 15), ("30 MIN", 30)]:
        ch = tk.Label(thr_row, text=lbl, font=(_HDR, 8),
                      bg=_BG, fg=_MUT, cursor="hand2",
                      padx=8, pady=3,
                      highlightbackground=_BD, highlightthickness=1)
        ch.pack(side="left", padx=2)
        _thr_chips[mins] = ch
        ch.bind("<Button-1>", lambda e=None, m=mins: (_sel_thr(m), _refresh_unused()))
    try:
        _saved_min = int(_load_prefs().get("optimization", {}).get("hib_idle_min", 15))
    except (TypeError, ValueError, AttributeError):
        _saved_min = 15
    _sel_thr(_saved_min if _saved_min in _thr_chips else 15, save=False)

    # ── TURBO Configure button ─────────────────────────────────────────────────
    turbo_cfg_btn = tk.Label(
        thr_row,
        text=_w("TURBO Configure"),
        font=(_HDR, 8),
        bg=_BG,
        fg=BORD_L,
        cursor="hand2",
        padx=8, pady=3,
        highlightbackground=BORD, highlightthickness=1,
    )
    turbo_cfg_btn.pack(side="right")

    def _toggle_turbo_cfg(e=None):
        _turbo_mode["on"] = not _turbo_mode["on"]
        on = _turbo_mode["on"]
        turbo_cfg_btn.config(
            bg="#1a0508" if on else _BG,
            fg=BORD_L if on else BORD,
            highlightbackground=BORD_L if on else BORD,
        )
        _refresh_unused()

    turbo_cfg_btn.bind("<Button-1>", _toggle_turbo_cfg)
    turbo_cfg_btn.bind("<Enter>",
                       lambda e=None: turbo_cfg_btn.config(fg=BORD_L) if not _turbo_mode["on"] else None)
    turbo_cfg_btn.bind("<Leave>",
                       lambda e=None: turbo_cfg_btn.config(fg=BORD) if not _turbo_mode["on"] else None)

    # ── Tab bar ───────────────────────────────────────────────────────────────
    tk.Frame(parent, bg=_BD, height=1).pack(fill="x", padx=10, pady=(4, 0))

    tab_row = tk.Frame(parent, bg=_BG)
    tab_row.pack(fill="x", padx=10)

    _tab = {"active": "unused"}
    _tab_btns: dict = {}

    tab_pages: dict = {}

    def _switch_tab(name):
        _tab["active"] = name
        for n, btn in _tab_btns.items():
            btn.config(
                fg=_TEAL if n == name else _MUT,
                font=(_HDR, 8) if n == name else (_F, 8),
            )
        for n, pg in tab_pages.items():
            if n == name:
                pg.pack(fill="both", expand=True)
            else:
                pg.pack_forget()
        if name == "unused":
            _refresh_unused()
        else:
            _refresh_ignored()

    for tab_id, tab_lbl in [("unused", "Unused Apps"), ("ignored", "Ignored")]:
        btn = tk.Label(tab_row, text=_w(tab_lbl), font=(_F, 8),
                       bg=_BG, fg=_MUT, cursor="hand2",
                       padx=10, pady=5)
        btn.pack(side="left")
        _tab_btns[tab_id] = btn
        btn.bind("<Button-1>", lambda e=None, n=tab_id: _switch_tab(n))

    # Refresh button (right side of tab bar)
    ref_btn = tk.Label(tab_row, text=_w("↻ REFRESH"), font=(_HDR, 8),
                       bg=_BG, fg=_MUT, cursor="hand2",
                       padx=6, pady=3,
                       highlightbackground=_BD, highlightthickness=1)
    ref_btn.pack(side="right", pady=3)
    ref_btn.bind("<Button-1>", lambda e=None: (
        _refresh_unused() if _tab["active"] == "unused" else _refresh_ignored()))
    ref_btn.bind("<Enter>", lambda e=None: ref_btn.config(fg=_TEAL))
    ref_btn.bind("<Leave>", lambda e=None: ref_btn.config(fg=_MUT))

    tk.Frame(parent, bg=_BD, height=1).pack(fill="x", padx=10)

    # ── PAGE: Unused Apps ─────────────────────────────────────────────────────
    page_unused = tk.Frame(parent, bg=_BG)

    summary_lbl = tk.Label(page_unused,
                           text=t("optimization.hib_unused_hint",
                                  "Apps idle for a long time - put them to sleep "
                                  "or set their Turbo behaviour."),
                           font=(_F, 8), bg=_BG, fg=_SOFT,
                           anchor="w", justify="left")
    summary_lbl.pack(fill="x", padx=10, pady=(4, 2))

    # Column headers
    col_hdr = tk.Frame(page_unused, bg=_BG)
    col_hdr.pack(fill="x", padx=10, pady=(0, 2))
    for col_txt in [t("optimization.hib_col_app", "APP"),
                    t("optimization.hib_col_idle", "IDLE"), "RAM", "CPU"]:
        tk.Label(col_hdr, text=col_txt, font=(_HDR, 8),
                 bg=_BG, fg="#7f93ad",
                 anchor="w").pack(side="left", padx=(0, 8))

    list_frame = tk.Frame(page_unused, bg=_DARK,
                          highlightbackground=_BD, highlightthickness=1)
    list_frame.pack(fill="x", padx=10, pady=(0, 6))

    def _refresh_unused():
        for w in list_frame.winfo_children():
            w.destroy()

        if not _tracker or not _hibm:
            tk.Label(list_frame,
                     text=_w("  Hibernation system unavailable"),
                     font=(_F, 8), bg=_DARK, fg=RED, anchor="w", pady=5
                     ).pack(fill="x")
            return

        apps = _tracker.get_idle_apps(idle_threshold_min=_thresh["min"])
        apps = [a for a in apps if not _hibm.is_ignored(a["exe"])]

        if not apps:
            tk.Label(list_frame,
                     text="  " + t("optimization.hib_none_idle",
                                   "No apps idle for {min}+ minutes",
                                   min=_thresh['min']),
                     font=(_F, 8), bg=_DARK, fg=_SOFT, anchor="w", pady=6
                     ).pack(fill="x")
            try:
                card.update_idletasks()
            except Exception:
                pass
            return

        in_turbo_cfg = _turbo_mode["on"]

        for app in apps[:10]:
            pid      = app["pid"]
            name     = app["name"]
            exe      = app["exe"]
            idle_min = app["idle_min"]
            ram_mb   = app["ram_mb"]
            cpu_avg  = app["cpu_avg"]
            is_sleeping = _hibm.is_sleeping(pid)

            row = tk.Frame(list_frame, bg=_DARK)
            row.pack(fill="x", padx=4, pady=2)

            # ── Status dot ──────────────────────────────────────────────────
            dot_color = BORD_L if is_sleeping else _TEAL
            tk.Label(row, text="●", font=(_BODY, 7),
                     bg=_DARK, fg=dot_color).pack(side="left", padx=(2, 0))

            # ── Process name ────────────────────────────────────────────────
            tk.Label(row, text=name, font=(_F, 8),
                     bg=_DARK, fg="#8a9cb5", anchor="w", width=16
                     ).pack(side="left", padx=(3, 0))

            # ── Metrics ─────────────────────────────────────────────────────
            tk.Label(row, text=f"{idle_min}m", font=(_M, 8),
                     bg=_DARK, fg=_SOFT, width=4, anchor="center"
                     ).pack(side="left", padx=1)
            tk.Label(row, text=f"{ram_mb}MB", font=(_M, 8),
                     bg=_DARK, fg=AMBER if ram_mb > 300 else _SOFT, width=5, anchor="center"
                     ).pack(side="left", padx=1)
            tk.Label(row, text=f"{cpu_avg:.1f}%", font=(_M, 8),
                     bg=_DARK, fg=_SOFT, width=4, anchor="center"
                     ).pack(side="left", padx=1)

            # ── Right-side actions ───────────────────────────────────────────
            btn_f = tk.Frame(row, bg=_DARK)
            btn_f.pack(side="right", padx=(0, 2))

            if in_turbo_cfg:
                # ── TURBO Configure mode: show behaviour selector ────────────
                tk.Label(btn_f, text=_w("Behaviour on TURBO:"),
                         font=(_F, 8), bg=_DARK, fg=BORD_L,
                         ).pack(side="left", padx=(0, 4))

                current_beh = _hibm.get_turbo_behavior(exe)
                _beh = {"val": current_beh}

                def _make_beh_btn(parent, label, value, exe=exe, _b=_beh):
                    is_active = (_b["val"] == value)
                    _fg = {
                        "none":   _MUT if not is_active else _SOFT,
                        "low":    _TEAL if is_active else _MUT,
                        "freeze": BORD_L if is_active else _MUT,
                    }[value]
                    _bd = {
                        "none":   _BD,
                        "low":    _TEALM if is_active else _BD,
                        "freeze": BORD if is_active else _BD,
                    }[value]
                    _bg = {
                        "none":   _DARK,
                        "low":    "#041412" if is_active else _DARK,
                        "freeze": "#1a0508" if is_active else _DARK,
                    }[value]
                    btn = tk.Label(parent, text=_w(label), font=(_HDR, 8),
                                   bg=_bg, fg=_fg, cursor="hand2",
                                   padx=5, pady=1,
                                   highlightbackground=_bd, highlightthickness=1)
                    btn.pack(side="left", padx=1)

                    def _on_click(e, v=value, ex=exe, _bstate=_beh):
                        _bstate["val"] = v
                        if _hibm:
                            _hibm.set_turbo_behavior(ex, v)
                        _refresh_unused()

                    btn.bind("<Button-1>", _on_click)
                    btn.bind("<Enter>", lambda e=None, b=btn: b.config(fg="#c4cfdf"))
                    btn.bind("<Leave>", lambda e=None, b=btn: b.config(fg=_fg))
                    return btn

                _make_beh_btn(btn_f, "-",             "none")
                _make_beh_btn(btn_f, "LOW PRIORITY",  "low")
                _make_beh_btn(btn_f, "FREEZE",        "freeze")

            elif is_sleeping:
                # ── Sleeping: show WAKE ──────────────────────────────────────
                wake_btn = tk.Label(btn_f, text=_w("▶ WAKE"),
                                    font=(_HDR, 8),
                                    bg=_DARK, fg=_TEAL, cursor="hand2",
                                    padx=5, pady=1,
                                    highlightbackground=_TEALM, highlightthickness=1)
                wake_btn.pack(side="right", padx=2)

                def _do_wake(e, p=pid):
                    if _hibm:
                        _hibm.wake_app(p)
                    if _tracker:
                        _tracker.mark_active(p)
                    _refresh_unused()

                wake_btn.bind("<Button-1>", _do_wake)
                wake_btn.bind("<Enter>", lambda e=None, b=wake_btn: b.config(fg="#ffffff"))
                wake_btn.bind("<Leave>", lambda e=None, b=wake_btn: b.config(fg=_TEAL))

            else:
                # ── Normal mode: SLEEP + IGNORE ──────────────────────────────
                ign_btn = tk.Label(btn_f, text=_w("IGNORE"),
                                   font=(_HDR, 8),
                                   bg=_DARK, fg=_MUT, cursor="hand2",
                                   padx=5, pady=1,
                                   highlightbackground=_BD, highlightthickness=1)
                ign_btn.pack(side="right", padx=(2, 0))

                def _do_ignore(e, ex=exe):
                    if _hibm:
                        _hibm.add_ignored(ex)
                    _refresh_unused()

                ign_btn.bind("<Button-1>", _do_ignore)
                ign_btn.bind("<Enter>", lambda e=None, b=ign_btn: b.config(fg=AMBER))
                ign_btn.bind("<Leave>", lambda e=None, b=ign_btn: b.config(fg=_MUT))

                slp_btn = tk.Label(btn_f, text=_w("SLEEP"),
                                   font=(_HDR, 8),
                                   bg=_DARK, fg=_TEAL, cursor="hand2",
                                   padx=5, pady=1,
                                   highlightbackground=_TEALM, highlightthickness=1)
                slp_btn.pack(side="right", padx=2)

                def _do_sleep(e, p=pid, n=name, ex=exe):
                    beh = _hibm.get_turbo_behavior(ex) if _hibm else "low"
                    if beh == "none":
                        beh = "low"
                    ok = _hibm.sleep_app(p, n, ex, beh) if _hibm else False
                    why = getattr(_hibm, "last_refusal", "") if not ok else ""
                    _refresh_unused()
                    if why:                # say why it was left alone
                        from core.in_use import text as _why
                        from utils.i18n import get_lang
                        rows = list_frame.winfo_children()
                        tk.Label(list_frame, text=f"  {n} {_why(why, get_lang())}: " + t(
                            "optimization.hib_left_alone", "left alone"), font=(_F, 8),
                            bg=_DARK, fg=AMBER, anchor="w").pack(
                            fill="x", padx=6, pady=2, **({"before": rows[0]} if rows else {}))

                slp_btn.bind("<Button-1>", _do_sleep)
                slp_btn.bind("<Enter>", lambda e=None, b=slp_btn: b.config(fg="#ffffff"))
                slp_btn.bind("<Leave>", lambda e=None, b=slp_btn: b.config(fg=_TEAL))

        if len(apps) > 10:
            tk.Label(list_frame, text=f"  + {len(apps) - 10} " + t("optimization.more", "more") + "…",
                     font=(_F, 8), bg=_DARK, fg=_SOFT, anchor="w"
                     ).pack(anchor="w", padx=6, pady=2)

        try:
            card.update_idletasks()
        except Exception:
            pass

    # ── PAGE: Ignored Apps ────────────────────────────────────────────────────
    page_ignored = tk.Frame(parent, bg=_BG)

    ign_header = tk.Label(page_ignored,
                          text=t("optimization.hib_ignored_hint",
                                 "Apps marked as ignored - they will not be "
                                 "suggested for sleep."),
                          font=(_F, 8), bg=_BG, fg=_SOFT,
                          anchor="w", justify="left")
    ign_header.pack(fill="x", padx=10, pady=(4, 2))

    ign_frame = tk.Frame(page_ignored, bg=_DARK,
                         highlightbackground=_BD, highlightthickness=1)
    ign_frame.pack(fill="x", padx=10, pady=(0, 6))

    def _refresh_ignored():
        for w in ign_frame.winfo_children():
            w.destroy()
        ignored = _hibm.ignored if _hibm else set()
        if not ignored:
            tk.Label(ign_frame, text=_w("  Ignore list is empty"),
                     font=(_F, 8), bg=_DARK, fg=_SOFT,
                     anchor="w", pady=5).pack(fill="x")
            return
        for exe_name in sorted(ignored):
            row = tk.Frame(ign_frame, bg=_DARK)
            row.pack(fill="x", padx=4, pady=2)
            tk.Label(row, text="◌", font=(_BODY, 7),
                     bg=_DARK, fg=_MUT).pack(side="left")
            tk.Label(row, text=exe_name, font=(_F, 8),
                     bg=_DARK, fg=_SOFT, anchor="w"
                     ).pack(side="left", padx=(3, 0), fill="x", expand=True)
            rm_btn = tk.Label(row, text=_w("REMOVE"),
                              font=(_HDR, 8),
                              bg=_DARK, fg=_MUT, cursor="hand2",
                              padx=5, pady=1,
                              highlightbackground=_BD, highlightthickness=1)
            rm_btn.pack(side="right", padx=2)

            def _do_remove(e, ex=exe_name):
                if _hibm:
                    _hibm.remove_ignored(ex)
                _refresh_ignored()

            rm_btn.bind("<Button-1>", _do_remove)
            rm_btn.bind("<Enter>", lambda e=None, b=rm_btn: b.config(fg=EMERALD))
            rm_btn.bind("<Leave>", lambda e=None, b=rm_btn: b.config(fg=_MUT))
        try:
            card.update_idletasks()
        except Exception:
            pass

    # ── Register pages and init ───────────────────────────────────────────────
    tab_pages["unused"]  = page_unused
    tab_pages["ignored"] = page_ignored

    _switch_tab("unused")


# ═════════════════════════════════════════════════════════════════════════════
# FEATURE CARD BUILDER  - 2-column grid, [i] expandable panel
# ═════════════════════════════════════════════════════════════════════════════

def _build_upgrade_advisor_expand(parent: tk.Frame, card: tk.Frame) -> None:
    """
    Upgrade Advisor expanded panel - the Optimization Center's own take on
    Upgrade Readiness. The Components page asks "will THIS part fit"; this
    card answers "WHAT is worth upgrading", read from the user's own 14-day
    load history (query_api), then hands concrete same-socket picks from the
    offline library and a jump into the full checker.
    """
    _BG   = "#090c14"
    _MUT  = "#4d6888"
    _SOFT = "#6b85a0"

    body = tk.Frame(parent, bg=_BG)
    body.pack(fill="x", padx=10, pady=(8, 10))
    loading = tk.Label(body, text=t("optimization.features.upgrade_advisor.reading",
                                    default="Reading your 14-day load history..."),
                       font=(_F, 8), bg=_BG, fg=_SOFT)
    loading.pack(anchor="w")

    def _line(txt, fg="#cbd5e1", font=None, pady=1):
        tk.Label(body, text=txt, font=font or (_F, 8), bg=_BG, fg=fg,
                 anchor="w", justify="left", wraplength=640).pack(
            fill="x", pady=pady)

    def _render(summ, plat, sug):
        try:
            if not body.winfo_exists():
                return
        except Exception:
            return
        try:
            loading.destroy()
        except Exception:
            pass

        cpu_avg = float(summ.get("cpu_avg") or 0)
        cpu_max = float(summ.get("cpu_max") or 0)
        gpu_avg = float(summ.get("gpu_avg") or 0)
        ram_avg = float(summ.get("ram_avg") or 0)
        ram_max = float(summ.get("ram_max") or 0)
        days    = int(summ.get("days_with_data") or 0)

        if not days or cpu_avg <= 0:
            _line(t("optimization.features.upgrade_advisor.no_data",
                    default="Not enough history yet - let PC Workman run a "
                            "day or two in the background, then reopen."),
                  fg=_SOFT)
        else:
            _line(f"{days}d:  CPU avg {cpu_avg:.0f}% (peak {cpu_max:.0f}%)"
                  + (f"  ·  GPU avg {gpu_avg:.0f}%" if gpu_avg > 0 else "")
                  + f"  ·  RAM avg {ram_avg:.0f}%",
                  fg=_MUT, font=(_M, 7))
            has_gpu = gpu_avg > 0
            if ram_avg >= 80 or ram_max >= 97:
                verdict = t("optimization.features.upgrade_advisor.v_ram",
                            default="RAM is the pressure point - adding memory "
                                    "is the cheapest, surest win.")
            elif (cpu_avg >= 70 or cpu_max >= 99) and has_gpu and gpu_avg < 55:
                verdict = t("optimization.features.upgrade_advisor.v_cpu",
                            default="CPU is the bottleneck - it runs near its "
                                    "limit while the GPU has spare power.")
            elif has_gpu and gpu_avg >= 70 and cpu_avg < 50:
                verdict = t("optimization.features.upgrade_advisor.v_gpu",
                            default="GPU is the bottleneck - it runs flat out "
                                    "while the CPU has headroom.")
            else:
                verdict = t("optimization.features.upgrade_advisor.v_ok",
                            default="No screaming bottleneck - upgrade only "
                                    "when a specific app or game feels slow.")
            _line(verdict, fg="#e2e8f0", font=(_HDR, 9), pady=(4, 2))

        picks = [x["label"] for x in (sug.get("cpu") or [])[:2]]
        picks += [x["label"] for x in (sug.get("gpu") or [])[:2]]
        if picks:
            _line(t("optimization.features.upgrade_advisor.picks",
                    default="Sensible directions for your platform "
                            "({plat}):").format(
                plat=(plat or "?")), fg=_MUT, pady=(6, 1))
            for p in picks:
                _line(f"  -  {p}", fg="#cbd5e1", font=(_M, 8))

        btn = tk.Label(body, text="OPEN UPGRADE READINESS ->",
                       font=(_M, 8, "bold"), bg=EMERALD, fg="#04110b",
                       padx=10, pady=5, cursor="hand2")
        btn.pack(anchor="w", pady=(8, 0))
        btn.bind("<Enter>", lambda e=None: btn.config(bg="#34d399"))
        btn.bind("<Leave>", lambda e=None: btn.config(bg=EMERALD))

        def _go(_e=None):
            win = _NAV.get("win")
            if win is not None and hasattr(win, "open_upgrade_readiness"):
                win.open_upgrade_readiness()
            elif _NAV.get("cb"):
                _NAV["cb"]("upgrade_readiness")
        btn.bind("<Button-1>", _go)

    def _gather():
        # Worker thread: plain data only; the page takes it (ui/bg.py)
        summ, plat_lbl, sug = {}, "", {}
        try:
            from hck_stats_engine.query_api import query_api
            summ = query_api.get_summary_stats(days=14) or {}
        except Exception:
            pass
        try:
            from core import hardware_compat as hc
            plat = hc.current_platform()
            plat_lbl = hc.platform_label(plat)
            sug = hc.suggest_upgrades(plat)
        except Exception:
            pass
        return summ, plat_lbl, sug

    _bg_ui.run(parent, _gather, lambda res: _render(*res), name="UpgradeAdvisorLoad")


def _build_features_grid(parent):
    """The features as tiles: an icon, a name, one sentence, one button."""
    # ── Header row ────────────────────────────────────────────────────────────
    hdr_row = tk.Frame(parent, bg=BG)
    hdr_row.pack(fill="x", pady=(0, 8))
    tk.Label(hdr_row, text=t("optimization.section_features", default="FEATURES"),
             font=(_F, 7, "bold"), bg=BG, fg=MUTED).pack(side="left")
    tk.Frame(hdr_row, bg=LINE, height=1).pack(
        side="left", fill="x", expand=True, padx=8)
    # (the "2 / 16 active" counter here was typed in: it said 2 whatever
    # was on; removed 2026-11-20)

    # ── Feature definitions ───────────────────────────────────────────────────
    features = [
        {
            "key":     "ram_flush",
            "title":   "Auto RAM Flush",
            "desc":    t("optimization.features.ram_flush.desc", default="Free working-set memory when usage is high"),
            "color":   VIOLET,
            "ready":   True,
            "info":    t("optimization.features.ram_flush.info"),
            "run_label": "FLUSH  RAM",
            "run_color": VIOLET,
        },
        {
            "key":     "turbo_pp",
            "title":   "Turbo Power Plan",
            "desc":    t("optimization.features.turbo_pp.desc", default="Auto-switch to custom 'Turbo PC' plan on demand"),
            "color":   BORD_L,
            "ready":   True,
            "info":    t("optimization.features.turbo_pp.info"),
            "run_label": "ACTIVATE",
            "run_color": BORD_L,
        },
        # ── TURBO - ready ─────────────────────────────────────────────────────
        {
            "key":   "turbo_svc",
            "title": "TURBO Service Stop",
            "desc":  t("optimization.features.turbo_svc.desc", default="Kill non-essential services by profile"),
            "color": BORD_L,
            "ready": True,
            "info":  "",
            "run_label": "",
            "run_color": BORD_L,
            "custom_expand": _build_svc_expand,
        },
        {
            "key":   "proc_guard",
            "title": "Process Guard",
            "desc":  t("optimization.features.proc_guard.desc", default="Suspend idle background processes"),
            "color": VIOLET,
            "ready": True,
            "info":  "",
            "run_label": "",
            "run_color": VIOLET,
            "custom_expand": _build_guard_expand,
        },
        {
            "key":   "app_hibernation",
            "title": "App Hibernation",
            "desc":  t("optimization.features.app_hibernation.desc", default="Sleep apps unused for X minutes"),
            "color": "#14b8a6",
            "ready": True,
            "info":  "",
            "run_label": "",
            "run_color": "#14b8a6",
            "custom_expand": _build_hibernation_expand,
        },
        {
            "key":   "upgrade_advisor",
            "title": "Upgrade Advisor",
            "desc":  t("optimization.features.upgrade_advisor.desc",
                       default="What to upgrade, read from your own load history"),
            "color": EMERALD,
            "ready": True,
            "info":  "",
            "run_label": "",
            "run_color": EMERALD,
            "custom_expand": _build_upgrade_advisor_expand,
        },
        {
            "key":   "receipts",
            "title": "Optimization Receipts",
            "desc":  t("optimization.features.receipts.desc",
                       default="Before/after proof for every action - no snake oil"),
            "color": "#a3e635",
            "ready": True,
            "info":  "",
            "run_label": "",
            "run_color": "#a3e635",
            "custom_expand": _build_receipts_expand,
        },
        {
            "key":   "step_guides",
            "title": _gtx({"pl": "Kroki optymalizacyjne", "en": "Optimization steps"}),
            "desc":  _gtx({"pl": "Poradniki z pełnym researchem i testami, pod konkretne problemy",
                           "en": "Guides with thorough research and tests, for concrete problems"}),
            "color": EMERALD,
            "ready": True,
            "info":  "",
            "run_label": "",
            "run_color": EMERALD,
        },
        # ── SOON (2026-07 research pass: leaders' lessons, safe-first) ────────
        # LIVE: opens the OVERCLOCK Headroom Lab (the investigator itself).
        {"key": "cpu_throttle", "title": "Thermal Throttle Investigator",
         "desc": t("optimization.features.cpu_throttle.desc", default="Is it thermal, power or headroom? Live verdict in OVERCLOCK"),
         "color": AMBER, "ready": True,
         "info": t("optimization.features.cpu_throttle.info"),
         "run_label": "OPEN", "run_color": AMBER},
        # large files and duplicates now live in Cleanup (2026-11-22); only
        # the old installers finder is still to come
        {"key": "browser_cache", "title": t("optimization.features.browser_cache.title", default="Old Installers Finder"),
         "desc": t("optimization.features.browser_cache.desc", default="Setup files left in Downloads - preview before delete"),
         "color": BLUE, "ready": False,
         "info": t("optimization.features.browser_cache.info"),
         "run_label": "RUN", "run_color": BLUE},
        # startup_opt -> moved to Quick Actions (Startup Manager)
        # Merges the old Background Limiter idea with Process Guard (one tile).
        {"key": "bg_limiter",   "title": "Responsiveness Guard",
         "desc": t("optimization.features.bg_limiter.desc", default="Gently deprioritize background hogs under pressure, auto-restore"),
         "color": VIOLET, "ready": False,
         "info": t("optimization.features.bg_limiter.info"),
         "run_label": "RUN", "run_color": VIOLET},
        # defrag_mon -> moved to Quick Actions (Disk Defragmenter)
        {"key": "net_reset",    "title": "Network Adapter Reset",
         "desc": t("optimization.features.net_reset.desc", default="Reset adapter stack on connectivity issues"),
         "color": BLUE, "ready": False,
         "info": t("optimization.features.net_reset.info"),
         "run_label": "RUN", "run_color": BLUE},
        # Registry Junk Cleaner REMOVED (2026-07): Microsoft officially
        # discourages registry cleaners. Replaced by App Leftover Scanner -
        # traces of ONE uninstalled app, always with a preview.
        {"key": "reg_clean",    "title": "App Leftover Scanner",
         "desc": t("optimization.features.reg_clean.desc", default="Find leftovers of an uninstalled app - preview, never blind-delete"),
         "color": RED, "ready": False,
         "info": t("optimization.features.reg_clean.info"),
         "run_label": "RUN", "run_color": RED},
        {"key": "gpu_watchdog", "title": "GPU Driver Watchdog",
         "desc": t("optimization.features.gpu_watchdog.desc", default="Detect and restart hung GPU driver"),
         "color": AMBER, "ready": False,
         "info": t("optimization.features.gpu_watchdog.info"),
         "run_label": "RUN", "run_color": AMBER},
        # Log rotation became silent internal maintenance - its tile slot now
        # belongs to the most-requested history feature from the research.
        {"key": "log_rotate",   "title": "What Changed?",
         "desc": t("optimization.features.log_rotate.desc", default="Correlate slowdowns with new startup apps, services and drivers"),
         "color": "#6b7280", "ready": False,
         "info": t("optimization.features.log_rotate.info"),
         "run_label": "RUN", "run_color": "#6b7280"},
        {"key": "dns_nightly",  "title": "DNS Auto-Flush",
         "desc": t("optimization.features.dns_nightly.desc", default="Nightly DNS cache flush on schedule"),
         "color": BLUE, "ready": False,
         "info": t("optimization.features.dns_nightly.info"),
         "run_label": "RUN", "run_color": BLUE},
        # perf_report -> moved to Quick Actions (Weekly Perf Report)
        {"key": "fw_monitor",   "title": "Firewall Health",
         "desc": t("optimization.features.fw_monitor.desc", default="Verify Windows Firewall is active and healthy"),
         "color": RED, "ready": False,
         "info": t("optimization.features.fw_monitor.info"),
         "run_label": "RUN", "run_color": RED},
    ]

    # ── The grid ──────────────────────────────────────────────────────────────
    outer = tk.Frame(parent, bg=BG)
    outer.pack(fill="both", expand=True)
    canvas = tk.Canvas(outer, bg=BG, highlightthickness=0)
    from ui.components.slim_scroll import SlimScroll
    sb = SlimScroll(outer, canvas.yview, bg=BG)
    grid_frame = tk.Frame(canvas, bg=BG)
    _cwin = canvas.create_window((0, 0), window=grid_frame, anchor="nw")
    canvas.configure(yscrollcommand=sb.set)
    grid_frame.bind("<Configure>",
                    lambda e=None: canvas.configure(scrollregion=(0, 0, 1, grid_frame.winfo_reqheight())))

    # Page-level wheel binding WITHOUT add="+": overwrites the previous page's
    # handler instead of stacking a new global one per visit.
    def _on_wheel(e):
        try:
            if canvas.winfo_exists() and grid_frame.winfo_reqheight() > canvas.winfo_height():
                canvas.yview_scroll(int(-1 * e.delta / 120) * 2, "units")
        except Exception:
            pass
    canvas.bind_all("<MouseWheel>", _on_wheel)
    sb.pack(side="right", fill="y", padx=(3, 0))
    canvas.pack(side="left", fill="both", expand=True)
    TOUR["canvas"], TOUR["grid"], TOUR["cards"] = canvas, grid_frame, []

    # 2026-12-18 (Marcin, after a cleaner with big tiles: as clear as that,
    # calmer, nothing that frightens): the groups lie one under another, each
    # with one line of words, and the colour stays in the icon and the button.
    items, cols = [], {"n": 0}

    def _relayout():
        if cols["n"]:
            _layout_tiles([it for it in items if not it[1].get("hidden")], cols["n"])

    def _width(e=None):
        w = canvas.winfo_width()
        if w > 1:
            canvas.itemconfigure(_cwin, width=w)
        n = 2 if 1 < w < 860 else 3             # 1: not on the screen yet
        if n != cols["n"]:
            for c in range(3):
                grid_frame.columnconfigure(c, weight=1 if c < n else 0, uniform="feat" if c < n else "")
            cols["n"] = n
            _relayout()
    canvas.bind("<Configure>", _width)

    _ARMED_UI["tiles"] = []
    by_key = {f["key"]: f for f in features}
    for title, _desc, color, keys in _FEATURE_GROUPS:
        group = [by_key[k] for k in keys if k in by_key and by_key[k]["ready"]]
        if not group:
            continue
        # the group is a word on each of its tiles: with a headline of their own
        # the eight features took a screen and a half (2026-12-19)
        for feat in group:
            feat["color"], feat["group"] = color, _gtx(title)
            tile, state = _build_feature_tile(grid_frame, feat, _relayout)
            items.append((tile, state))
            TOUR["cards"].append((tile, feat))

    # what is being prepared: one line, the names on a click
    soon = [f for f in features if not f["ready"]]
    rows = []
    line = tk.Label(grid_frame, font=(_F, 9, "bold"), bg=BG, fg="#8492a7", anchor="w", cursor="hand2")

    def _soon(show):
        line.config(text=("▾  " if show else "▸  ") + t("optimization.features.coming_next", default="COMING NEXT")
                    + f" ({len(soon)})")
        for w, st in rows:
            st["hidden"] = not show
            if not show:
                w.grid_forget()
        _relayout()
    items.append((line, {"kind": "wide", "open": False, "pady": (14, 4)}))
    for f in soon:
        rows.append((_build_soon_row(grid_frame, f), {"kind": "wide", "open": False, "hidden": True, "pady": 1}))
    items.extend(rows)
    line.bind("<Button-1>", lambda e=None: _soon(rows[0][1]["hidden"]) if rows else None)
    _width()
    _soon(False)


_FEATURE_GROUPS = [
    ({"pl": "PAMIĘĆ", "en": "MEMORY"},
     {"pl": "oddaje RAM, który programy trzymają bez potrzeby",
      "en": "gives back RAM that programs hold for nothing"},
     VIOLET, ["ram_flush", "app_hibernation"]),
    ({"pl": "PROCESOR I ZASILANIE", "en": "CPU AND POWER"},
     {"pl": "pełna moc, kiedy jej potrzebujesz, i spokój w tle",
      "en": "full power when you need it, quiet in the background"},
     BLUE, ["turbo_pp", "proc_guard", "cpu_throttle"]),
    ({"pl": "USŁUGI I START", "en": "SERVICES AND STARTUP"},
     {"pl": "mniej rzeczy w tle, szybszy start Windows",
      "en": "less in the background, a faster Windows start"},
     BORD_L, ["turbo_svc"]),
    ({"pl": "DOWODY I PORADY", "en": "PROOF AND ADVICE"},
     {"pl": "co dała każda akcja i co warto wymienić",
      "en": "what each action gained and what is worth upgrading"},
     EMERALD, ["receipts", "upgrade_advisor", "step_guides"]),
]


# the action chips on the cards, in the interface language (2026-11-20)
_RUN_TX = {
    "FLUSH  RAM": {"pl": "Oczyść RAM", "en": "Flush RAM"},
    "ACTIVATE": {"pl": "Włącz", "en": "Turn on"},
    "OPEN": {"pl": "Otwórz", "en": "Open"},
    "DEACTIVATE": {"pl": "Wyłącz", "en": "Turn off"},
    "SET UP": {"pl": "Ustaw", "en": "Set up"},
    "SHOW": {"pl": "Pokaż", "en": "Show"},
    "CLOSE": {"pl": "Zwiń", "en": "Close"},
    "DONE": {"pl": "Gotowe", "en": "Done"},
}


def _run_label(label, default="OPEN") -> str:
    """The chip on a card says "OPEN" when it has no action of its own;
    the RUN button in the expanded panel stays empty then (default None)."""
    if not label and default is None:
        return ""
    d = _RUN_TX.get(label or default)
    return _gtx(d) if d else label


# words of the opened details; English is the key
_PANEL = {"pl": {
    "Show all ({n})": "Pokaż wszystkie ({n})",
    "Show fewer": "Pokaż mniej",
    "RESTORE  ALL": "PRZYWRÓĆ WSZYSTKO",
    "STOP  PROFILE": "ZATRZYMAJ PROFIL",
    "PROFILE": "PROFIL",
    "{n} services will stop": "{n} usług do zatrzymania",
    "turbo_manager unavailable": "Moduł TURBO niedostępny",
    "Needs Administrator rights": "Potrzebne uprawnienia administratora",
    "⚠  Requires Administrator": "⚠  Wymaga uprawnień administratora",
    "{n} services stopped": "Zatrzymane usługi: {n}",
    "Nothing to restore - already running": "Nie ma czego przywracać, usługi działają",
    "  + {n} more services…": "  + jeszcze {n}…",
    "  (turbo_manager not available)": "  (moduł TURBO niedostępny)",
    "✓ stopped": "✓ zatrzymana",
    "{n} services restored": "Przywrócone usługi: {n}",
    "stopping…": "zatrzymuję…",
    "restoring…": "przywracam…",
    "IDLE THRESHOLD": "BEZCZYNNY OD",
    "WHEN IDLE": "CO ZROBIĆ",
    "SLOW DOWN": "SPOWOLNIJ",
    "FULL PAUSE": "WSTRZYMAJ",
    "AUTO": "AUTOMATYCZNIE",
    "inactive": "wyłączone",
    "monitoring…": "pilnuję…",
    "unavailable": "niedostępne",
    "✓ anti-spoof check": "✓ sprawdza podszywanie się pod procesy",
    "{n} slowed or paused": "Spowolnione lub wstrzymane: {n}",
    "RESUME ALL": "WZNÓW WSZYSTKIE",
    "  Nothing slowed or paused   -   switch AUTO on to begin": "  Nic nie jest spowolnione. Włącz automat, żeby zacząć.",
    "▶ RESUME": "▶ WZNÓW",
    "{n} resumed ✓": "Wznowione: {n} ✓",
    "paused": "wstrzymany",
    "slowed": "spowolniony",
    "  + {n} more…": "  + jeszcze {n}…",
    "INACTIVE SINCE": "NIEUŻYWANE OD",
    "TURBO Configure": "Ustaw dla TURBO",
    "Unused Apps": "Nieużywane",
    "Ignored": "Ignorowane",
    "↻ REFRESH": "↻ ODŚWIEŻ",
    "  Hibernation system unavailable": "  Usypianie jest teraz niedostępne",
    "Behaviour on TURBO:": "Gdy działa TURBO:",
    "LOW PRIORITY": "NISKI PRIORYTET",
    "FREEZE": "ZAMROŹ",
    "▶ WAKE": "▶ OBUDŹ",
    "IGNORE": "IGNORUJ",
    "SLEEP": "UŚPIJ",
    "  Ignore list is empty": "  Lista jest pusta",
    "REMOVE": "USUŃ",
    "LEFT IN PEACE  ·  {n}": "ZOSTAWIANE W SPOKOJU  ·  {n}",
    "↺ Refresh": "↺ Odśwież",
    "  Click a program to leave its memory alone. Click again to undo.": "  Kliknij program, żeby nie ruszać jego pamięci. Drugie kliknięcie cofa.",
    "PROTECTED": "CHRONIONY",
    "● running": "● działa",
    "PROTECTED · offline": "CHRONIONY · nie działa",
    "  No processes detected. Click Refresh.": "  Nie widzę procesów. Kliknij Odśwież.",
}}


def _w(en: str, **kw) -> str:
    s = _gtx({"pl": _PANEL["pl"].get(en, en), "en": en})
    return s.format(**kw) if kw else s


def _gtx(d) -> str:
    try:
        from utils.i18n import get_lang
        return d["en"] if get_lang() == "en" else d["pl"]
    except Exception:
        return d["pl"]


def _build_receipts_expand(expand_frame, card):
    """Optimization Receipts - the before/after proof panel (2026-07).
    Reads core/opt_receipts.py; every RAM Flush opens a receipt automatically."""
    _RBG = "#090c14"
    wrap = tk.Frame(expand_frame, bg=_RBG)
    wrap.pack(fill="x", padx=10, pady=(8, 10))

    tk.Label(wrap,
             text=t("optimization.features.receipts.head",
                    default="Every action gets a receipt: BEFORE at trigger, AFTER once the action has had time to work."),
             font=(_F, 8), bg=_RBG, fg="#7a9cbf", anchor="w",
             wraplength=520, justify="left").pack(anchor="w", pady=(0, 5))

    rows_frame = tk.Frame(wrap, bg=_RBG)
    rows_frame.pack(fill="x")

    def _fmt(v, suffix="%"):
        try:
            v = float(v)
            return f"{v:.0f}{suffix}" if v >= 0 else "-"
        except Exception:
            return "-"

    def _delta_col(b, a):
        try:
            if float(b) >= 0 and float(a) >= 0:
                return "#a3e635" if float(a) < float(b) else "#8a98ad"
        except Exception:
            pass
        return "#8a98ad"

    def _render():
        for w in rows_frame.winfo_children():
            w.destroy()
        try:
            from core.opt_receipts import get_receipts
            items = get_receipts()[:8]
        except Exception:
            items = []
        if not items:
            tk.Label(rows_frame,
                     text=t("optimization.features.receipts.empty",
                            default="No receipts yet - run FLUSH RAM or switch on TURBO and the first one appears here."),
                     font=(_M, 8), bg=_RBG, fg="#808da4", anchor="w"
                     ).pack(anchor="w")
            return
        import datetime as _dt
        for e in items:
            b, a = e.get("before") or {}, e.get("after")
            when = _dt.datetime.fromtimestamp(e.get("ts", 0)).strftime("%H:%M")
            row = tk.Frame(rows_frame, bg=_RBG)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=f"{e.get('action','?')} · {when}",
                     font=(_M, 8, "bold"), bg=_RBG, fg="#9fb3cc", width=34,
                     anchor="w").pack(side="left")
            if a is None:
                tk.Label(row, text=t("optimization.features.receipts.pending",
                                     default="measuring..."),
                         font=(_M, 8), bg=_RBG, fg="#808da4").pack(side="left")
            else:
                txt = (f"RAM {_fmt(b.get('ram_pct'))} → {_fmt(a.get('ram_pct'))}"
                       f"   CPU {_fmt(b.get('cpu_load'))} → {_fmt(a.get('cpu_load'))}")
                tk.Label(row, text=txt, font=(_M, 8), bg=_RBG,
                         fg=_delta_col(b.get("ram_pct"), a.get("ram_pct"))
                         ).pack(side="left")
                # What the action actually touched, measured at AFTER time.
                # "RAM 78 -> 61" is the result; "12 processes suspended" is
                # the reason, and a receipt without the reason is half a proof.
                det = e.get("detail")
                if det:
                    tk.Label(row, text=f"  ({det})", font=(_M, 8), bg=_RBG,
                             fg="#808da4").pack(side="left")

    refresh = tk.Label(wrap, text=_w("↻ REFRESH"), font=(_M, 8, "bold"),
                       bg="#0e1520", fg="#a3e635", cursor="hand2",
                       padx=8, pady=3,
                       highlightbackground="#3f6212", highlightthickness=1)
    refresh.pack(anchor="e", pady=(6, 0))
    refresh.bind("<Button-1>", lambda e=None: _render())
    _render()


# features whose button does the thing itself; the rest opens their settings
_TILE_ICONS = {"ram_flush": "ram", "app_hibernation": "moon", "turbo_pp": "plug", "proc_guard": "shield",
               "cpu_throttle": "gauge", "turbo_svc": "stack", "receipts": "receipt", "upgrade_advisor": "up",
               "step_guides": "steps"}
_TILE_BUTTON = {"ram_flush": "FLUSH  RAM", "turbo_pp": "ACTIVATE", "cpu_throttle": "OPEN", "receipts": "SHOW",
                "upgrade_advisor": "SHOW", "step_guides": "OPEN"}
_TILE_PAGE = {"cpu_throttle": "overclock", "step_guides": "step_guides"}      # these only lead to a page
_TILE_TURBO = {"turbo_pp": 0, "ram_flush": 1, "turbo_svc": 2, "app_hibernation": 3}   # place in turbo_armed_summary()


def _build_feature_tile(parent, feat: dict, relayout=None):
    """A ready feature (2026-12-18): an icon, a name, one sentence, one button.

    The button does what it says: it frees the RAM, switches the power plan or
    opens the page. A feature that is a set of choices has "Set up", which opens
    its details under the tile, over the whole width. The details are built when
    they are opened for the first time: the process lists in them used to be made
    on every visit of the page, unseen. Returns (tile, state)."""
    from ui.components import app_icons as _ic
    from ui.components import soft_tile as _st
    key, color, custom_fn = feat["key"], feat["color"], feat.get("custom_expand")
    tile = _st.Plate(parent, color, bg=BG, pad=11, stretch=True)
    FACE = _st.Plate.FACE
    box = tile.inside
    head = tk.Frame(box, bg=FACE)
    head.pack(fill="x", pady=(1, 0))
    ico = tk.Label(head, bg=FACE, image=_ic.photo(tile, ("key", 34, color, _TILE_ICONS[key], "q"),
                                                  lambda: _st.key(34, color, _TILE_ICONS[key], quiet=True)))
    ico.pack(side="left", anchor="n", padx=(0, 10), pady=(2, 0))
    words = tk.Frame(head, bg=FACE)
    words.pack(side="left", fill="both", expand=True)
    group = tk.Label(words, text=feat.get("group", ""), font=(_F, 7, "bold"), bg=FACE,
                     fg=_blend_hex(color, "#ffffff", 0.45), anchor="w")
    if feat.get("group"):
        group.pack(fill="x")
    title = tk.Label(words, text=t(f"optimization.features.{key}.title", default=feat["title"]),
                     font=(_HDR, 11, "bold"), bg=FACE, fg="#f1f5f9", anchor="w", justify="left")
    title.pack(fill="x")
    desc = tk.Label(words, text=t(f"optimization.features.{key}.desc", default=feat["desc"]), font=(_F, 9),
                    bg=FACE, fg="#9fb0c6", anchor="w", justify="left")
    desc.pack(fill="x", pady=(1, 0))
    _wrap_to_width(title, words)
    _wrap_to_width(desc, words)

    state = {"open": False, "built": False}
    details = tk.Frame(box, bg="#090c14")
    foot = tk.Frame(box, bg=FACE)
    foot.pack(side="bottom", fill="x", pady=(6, 2))
    act = _TILE_BUTTON.get(key, "SET UP")
    btn = _st.PillButton(foot, _run_label(act), fill=_blend_hex(color, "#141b28", 0.45), hot=color)
    btn.pack(side="left")
    more = None
    if act not in ("OPEN", "SET UP", "SHOW"):           # the tile acts; its choices are one click away
        more = tk.Label(foot, text=_run_label("SET UP"), font=(_F, 8, "bold"), bg=FACE, fg="#9fb0c6", cursor="hand2",
                        padx=9)
        more.pack(side="left")
    note = tk.Label(foot, text="", font=(_F, 8), bg=FACE, fg=MUTED, anchor="e")
    note.pack(side="right", fill="x", expand=True)

    def _armed():
        """"in TURBO" while the feature goes on together with it."""
        n = _TILE_TURBO.get(key)
        try:
            on = n is not None and turbo_armed_summary()[n][1]
            if note.winfo_exists():
                note.config(text=("● " + _gtx({"pl": "w TURBO", "en": "in TURBO"})) if on else "", fg=EMERALD)
        except Exception:
            pass
    _ARMED_UI.setdefault("tiles", []).append(_armed)
    _armed()

    ctl = {}

    def _build_details():
        state["built"] = True
        if custom_fn:
            custom_fn(details, tile)
            return
        _l = tk.Label(details, text=" ".join(t(f"optimization.features.{key}.info", default=feat["info"]).split()), font=(_F, 9), bg="#090c14", fg="#9fb0c6", justify="left", anchor="w")
        _l.pack(fill="x", padx=12, pady=(10, 4))
        _wrap_to_width(_l, details, 28)
        if key not in ("ram_flush", "turbo_pp"):
            return
        row = tk.Frame(details, bg="#090c14")
        row.pack(fill="x", padx=12, pady=(4, 10))
        for name, text, col in (("auto", _gtx({"pl": "Sam, gdy trzeba", "en": "By itself when needed"}), EMERALD),
                                ("turbo", _gtx({"pl": "Razem z TURBO", "en": "Together with TURBO"}), EMERALD)):
            p = tk.Canvas(row, width=32, height=15, bg="#090c14", highlightthickness=0, cursor="hand2")
            p.pack(side="left")
            _pill_cv(p, False, 32, 15, col)
            tk.Label(row, text=text, font=(_F, 9), bg="#090c14", fg=TEXT).pack(side="left", padx=(7, 22))
            ctl[name] = p

    def _toggle(e=None):
        state["open"] = not state["open"]
        tile.stretch = not state["open"]
        if state["open"]:
            if not state["built"]:
                _build_details()
                _wire_details()
            # the button stays right under the name, the details below it
            foot.pack_configure(side="top", after=head)
            details.pack(fill="x", pady=(2, 8), after=foot)
        else:
            details.pack_forget()
            foot.pack_configure(side="bottom", after=head)
        if more is None and act != "OPEN":
            btn.set(_run_label("CLOSE" if state["open"] else act))
        elif more is not None:
            more.config(text=_run_label("CLOSE" if state["open"] else "SET UP"))
        if relayout:
            relayout()

    def _wire_details():
        if key == "ram_flush":
            _wire_ram_choices(ctl["auto"], ctl["turbo"], details)
        elif key == "turbo_pp":
            _wire_tpp_choices(ctl["auto"], ctl["turbo"])

    if key == "ram_flush":
        _wire_ram_flush(btn, note, _armed, color)
    elif key == "turbo_pp":
        _wire_turbo_pp(btn, note, _armed, color)
    elif key in _TILE_PAGE:
        btn.command = lambda: _NAV["cb"](_TILE_PAGE[key]) if _NAV.get("cb") else None
    else:
        btn.command = _toggle
    if more is not None:
        more.bind("<Button-1>", _toggle)
        more.bind("<Enter>", lambda e=None: more.config(fg="#ffffff"), add="+")
        more.bind("<Leave>", lambda e=None: more.config(fg="#9fb0c6"), add="+")

    quiet = [w for w in (box, head, ico, words, group, title, desc, foot, more, note) if w is not None]

    def _hot(on):
        face = _st.Plate.FACE_HOT if on else FACE
        for w in quiet:
            w.config(bg=face)
        btn.ground(face)
        tile.paint(hot=on)

    def _leave(e=None):
        x, y = tile.winfo_pointerxy()
        if not (tile.winfo_rootx() <= x < tile.winfo_rootx() + tile.winfo_width()
                and tile.winfo_rooty() <= y < tile.winfo_rooty() + tile.winfo_height()):
            _hot(False)
    for w in [tile, btn] + quiet:
        w.bind("<Enter>", lambda e=None: _hot(True), add="+")
        w.bind("<Leave>", _leave, add="+")
    for w in (tile, box, head, ico, words, group, title, desc, foot, note):
        w.config(cursor="hand2")
        w.bind("<Button-1>", _toggle if key not in _TILE_PAGE else lambda e=None: btn.command())
    head.bind("<Configure>", lambda e=None: tile._size(), add="+")      # its text took one more line
    tile.button, tile.toggle = btn, _toggle             # tests and the feature tour
    return tile, state


def _build_soon_row(parent, feat: dict):
    """A feature that is not ready: a quiet line, nothing to press."""
    row = tk.Frame(parent, bg=BG)
    tk.Label(row, text="·", font=(_F, 9), bg=BG, fg="#5b6780").pack(side="left", padx=(10, 6))
    tk.Label(row, text=t(f"optimization.features.{feat['key']}.title", default=feat["title"]), font=(_F, 9, "bold"),
             bg=BG, fg="#9fb0c6").pack(side="left")
    tk.Label(row, text=t(f"optimization.features.{feat['key']}.desc", default=feat["desc"]), font=(_F, 9),
             bg=BG, fg="#76849a").pack(side="left", padx=(8, 0))
    return row


def _layout_tiles(items, cols: int) -> None:
    """Grid the tiles: `cols` beside each other, an open one over the whole
    width right under the row it belongs to, so nothing else changes places.
    items: [(widget, state)], state["kind"] tile | wide."""
    row, line, later = 0, [], []

    def flush():
        nonlocal row, line, later
        if line:
            for c, w in enumerate(line):
                w.grid(row=row, column=c, columnspan=1, sticky="nsew", padx=(0 if c == 0 else 4, 0 if c == cols - 1 else 4), pady=4)
            row += 1
        for w in later:
            w.grid(row=row, column=0, columnspan=cols, sticky="nsew", padx=0, pady=4)
            row += 1
        line, later = [], []
    for w, st in items:
        if st.get("kind") == "wide":
            flush()
            w.grid(row=row, column=0, columnspan=cols, sticky="ew", padx=0, pady=st.get("pady", 0))
            row += 1
            continue
        if st["open"]:
            later.append(w)
            if not line:
                flush()
            continue
        line.append(w)
        if len(line) == cols:
            flush()
    flush()


def _build_exclusion_panel(parent):
    """
    Expandable process exclusion panel for RAM Flush.
    Processes in _RAM_EXCLUDE are skipped by _do_ram_flush().
    Exclusions persist to user_prefs.json.
    """
    _EX_BG   = "#07080f"
    _EX_ROW  = "#0c0d16"
    _EX_BORD = "#141828"
    _EX_ON   = "#200810"   # excluded row background (dark bordeaux)
    _EX_HDR  = "#0d0e18"

    wrap = tk.Frame(parent, bg=_EX_BG, highlightthickness=1,
                    highlightbackground=_EX_BORD)
    wrap.pack(fill="x", padx=0, pady=(6, 0))

    # ── Header bar ──────────────────────────────────────────────
    hdr = tk.Frame(wrap, bg=_EX_HDR)
    hdr.pack(fill="x")

    count_lbl = tk.Label(hdr, text=_w("LEFT IN PEACE  ·  {n}", n=len(_RAM_EXCLUDE)),
                         font=(_HDR, 8), bg=_EX_HDR, fg=MUTED, anchor="w",
                         padx=8, pady=4)
    count_lbl.pack(side="left", fill="x", expand=True)

    refresh_btn = tk.Label(hdr, text=_w("↺ Refresh"),
                           font=(_MONO, 8), bg=_EX_HDR, fg="#6f8093",
                           cursor="hand2", padx=8, pady=4)
    refresh_btn.pack(side="right")

    hint = tk.Label(wrap,
                    text=_w("  Click a program to leave its memory alone. Click again to undo."),
                    font=(_F, 8), bg=_EX_BG, fg=MUTED, anchor="w", pady=2)
    hint.pack(fill="x")

    # ── Scrollable process list ──────────────────────────────────
    list_frame = tk.Frame(wrap, bg=_EX_BG)
    list_frame.pack(fill="x", padx=4, pady=(0, 4))

    _row_widgets: dict = {}

    _all = {"on": False}

    def _refresh_list():
        for w in list_frame.winfo_children():
            w.destroy()
        _row_widgets.clear()

        try:
            import psutil as _ps
            procs = {}
            for p in _ps.process_iter(["pid", "name"]):
                try:
                    nm = p.info["name"]
                    if not nm or p.pid <= 4:
                        continue
                    key = nm.lower()
                    if key not in procs:
                        procs[key] = nm
                except Exception:
                    continue
        except Exception:
            procs = {}

        # Excluded first (even if not running), then rest alphabetical
        excluded_names  = sorted(_RAM_EXCLUDE)
        running_names   = sorted(k for k in procs if k not in _RAM_EXCLUDE)
        ordered = [(nm, True) for nm in excluded_names] + \
                  [(nm, False) for nm in running_names]

        # a dozen is enough to look at; the rest is one click away
        short = len(_RAM_EXCLUDE) + 12
        hidden = 0 if _all["on"] else max(0, len(ordered) - short)
        for exe_lower, is_excluded in ordered[:len(ordered) - hidden]:
            display_name = procs.get(exe_lower, exe_lower)
            is_running   = exe_lower in procs

            row_bg = _EX_ON if is_excluded else _EX_ROW

            row = tk.Frame(list_frame, bg=row_bg, highlightthickness=1,
                           highlightbackground=_EX_BORD, cursor="hand2")
            row.pack(fill="x", pady=1)

            # Toggle indicator
            mark = tk.Label(row, text="✕" if is_excluded else " ",
                            font=(_MONO, 8, "bold"), bg=row_bg,
                            fg=BORD_L if is_excluded else "#1e2838",
                            width=2, padx=4)
            mark.pack(side="left", pady=3)

            # Process name
            name_col = BORD_L if is_excluded else (TEXT if is_running else MUTED)
            name_lbl = tk.Label(row, text=display_name[:36],
                                font=(_F, 8), bg=row_bg, fg=name_col,
                                anchor="w")
            name_lbl.pack(side="left", fill="x", expand=True, pady=3)

            # Running / saved badge
            if is_running:
                badge_fg  = BORD_L if is_excluded else EMERALD
                badge_txt = _w("PROTECTED") if is_excluded else _w("● running")
            else:
                badge_fg  = BORD_L
                badge_txt = _w("PROTECTED · offline")

            badge = tk.Label(row, text=badge_txt,
                             font=(_MONO, 8, "bold"), bg=row_bg,
                             fg=badge_fg, padx=6)
            badge.pack(side="right", pady=3)

            _row_widgets[exe_lower] = (row, mark, name_lbl, badge)

            def _toggle(e, k=exe_lower):
                if k in _RAM_EXCLUDE:
                    _RAM_EXCLUDE.discard(k)
                else:
                    _RAM_EXCLUDE.add(k)
                _save_exclude()
                count_lbl.config(
                    text=_w("LEFT IN PEACE  ·  {n}", n=len(_RAM_EXCLUDE)))
                _refresh_list()

            for w in (row, mark, name_lbl, badge):
                w.bind("<Button-1>", _toggle)

            def _on_enter(e, r=row, ex=is_excluded):
                try:
                    r.config(highlightbackground=BORD_L if ex else BORDER2)
                except Exception:
                    pass

            def _on_leave(e, r=row):
                try:
                    r.config(highlightbackground=_EX_BORD)
                except Exception:
                    pass

            row.bind("<Enter>", _on_enter)
            row.bind("<Leave>", _on_leave)

        if hidden or _all["on"]:
            lnk = tk.Label(list_frame, font=(_F, 9, "bold"), bg=_EX_BG, fg="#9fb0c6", cursor="hand2", pady=5,
                           text=_w("Show all ({n})", n=len(ordered)) if hidden else _w("Show fewer"))
            lnk.pack(fill="x")
            lnk.bind("<Button-1>", lambda e=None: (_all.update(on=not _all["on"]), _refresh_list()))
        if not ordered:
            tk.Label(list_frame,
                     text=_w("  No processes detected. Click Refresh."),
                     font=(_F, 8), bg=_EX_BG, fg=MUTED, pady=6
                     ).pack(fill="x")

    refresh_btn.bind("<Button-1>", lambda e=None: _refresh_list())
    refresh_btn.bind("<Enter>",
                     lambda e=None: refresh_btn.config(fg=EMERALD))
    refresh_btn.bind("<Leave>",
                     lambda e=None: refresh_btn.config(fg="#6f8093"))

    wrap.after(200, _refresh_list)
    return wrap


def _wire_ram_flush(btn, note, idle, color):
    """The tile's button frees the RAM; the note says how much."""
    def _run():
        btn.set("...")

        def _done(res):
            ok, msg, before, after = res
            freed = after - before
            btn.set(_run_label("DONE"), fill=_blend_hex(EMERALD if ok else RED, "#141b28", 0.45))
            note.config(text=_gtx({"pl": f"Zwolniono {freed} MB", "en": f"Freed {freed} MB"}) if freed > 0 else msg,
                        fg=EMERALD if ok else RED)
            _bg_ui.later(btn, 3, lambda: btn.set(_run_label("FLUSH  RAM"), fill=_blend_hex(color, "#141b28", 0.45)))
        _bg_ui.run(btn, _do_ram_flush, _done, name="ram-flush")
    btn.command = _run

    # Live status from the daemon -> the tile's note. The daemon calls the
    # listener on its own thread, so the listener only fills a mailbox; the
    # label takes it on the UI thread and unhooks itself when it is gone.
    try:
        from core.auto_optimizer import auto_optimizer as _ao
        _box = _bg_ui.Mailbox()
        _on_status = _bg_ui.listener(_box)
        _ao.register_status_listener(_on_status)
        _bg_ui.watch(note, _box,
                     lambda t: note.config(text=t, fg=AMBER if "high" in t else EMERALD),
                     on_close=lambda: _ao.unregister_status_listener(_on_status))
    except Exception:
        pass


def _switch(pill, on: bool, color, save):
    """One pill of a tile's details: drawn, bound, saved."""
    st = {"on": bool(on)}
    _pill_cv(pill, st["on"], 32, 15, color)

    def _flip(e=None):
        st["on"] = not st["on"]
        _pill_cv(pill, st["on"], 32, 15, color)
        save(st["on"])
        _refresh_armed_ui()
    pill.bind("<Button-1>", _flip)


def _wire_ram_choices(auto_pill, turbo_pill, details):
    prefs = _load_prefs().get("optimization", {})

    def _auto(v):
        _save_opt(ram_auto=v)
        # the always-on daemon owns the watcher, so it keeps running after
        # this page (or the whole app) is reopened
        from core.auto_optimizer import auto_optimizer
        auto_optimizer.set_ram_auto(v)

    def _turbo(v):
        _save_opt(ram_on_turbo=v)
        try:
            from core.auto_optimizer import auto_optimizer
            auto_optimizer.set_ram_on_turbo(v)
        except Exception:
            pass
    _switch(auto_pill, prefs.get("ram_auto", False), EMERALD, _auto)
    _switch(turbo_pill, prefs.get("ram_on_turbo", False), EMERALD, _turbo)
    try:
        _build_exclusion_panel(details)
    except Exception:
        pass


def _wire_turbo_pp(btn, note, idle, color):
    """The tile's button switches the plan on and off.

    The reconcile loop lives in core.auto_optimizer (one always-on daemon). The
    old page-bound monitor started a new infinite thread on every visit, each
    polling a destroyed widget: the "UI freezes after wandering the sidebar"
    report."""
    try:
        from core.auto_optimizer import auto_optimizer as _ao
    except Exception:
        _ao = None
    rest, lit = _blend_hex(color, "#141b28", 0.45), _blend_hex(EMERALD, "#141b28", 0.45)

    def _face(on):
        btn.set(_run_label("DEACTIVATE" if on else "ACTIVATE"), fill=lit if on else rest)
    # a plan the daemon may have switched on before this page opened
    if _ao and _ao.tpp_is_active():
        _face(True)

    def _run():
        was = _tpp_is_active()
        btn.set("...")

        def _after(res):
            ok, msg = res
            _face(not was and ok)
            note.config(text=msg, fg=MUTED if was else EMERALD if ok else RED)
        _bg_ui.run(btn, _tpp_restore if was else _tpp_run, _after, name="tpp-restore" if was else "tpp-activate")
    btn.command = _run

    # Live status from the daemon -> the note, through a mailbox (the daemon's
    # thread never touches Tk; unhooked together with the label)
    if _ao:
        _tbox = _bg_ui.Mailbox()
        _on_tpp_status = _bg_ui.listener(_tbox)
        _ao.register_status_listener(_on_tpp_status, kind="tpp")
        _bg_ui.watch(note, _tbox,
                     lambda t: note.config(text=t, fg=EMERALD if "active" in t else MUTED),
                     on_close=lambda: _ao.unregister_status_listener(_on_tpp_status))


def _wire_tpp_choices(auto_pill, turbo_pill):
    o = _load_prefs().get("optimization", {})

    def _set(pref, setter):
        def _save(v):
            _save_opt(**{pref: v})
            try:
                from core.auto_optimizer import auto_optimizer
                getattr(auto_optimizer, setter)(v)
            except Exception:
                pass
        return _save
    _switch(auto_pill, o.get("tpp_auto", False), EMERALD, _set("tpp_auto", "set_tpp_auto"))
    _switch(turbo_pill, o.get("tpp_on_turbo", False), EMERALD, _set("tpp_on_turbo", "set_tpp_on_turbo"))


# ═════════════════════════════════════════════════════════════════════════════
# MAIN PAGE BUILDER
# ═════════════════════════════════════════════════════════════════════════════

_OPT_TX = {
    "title": {"pl": "Centrum optymalizacji", "en": "Optimization Center"},
    "guide": {"pl": "Zoptymalizujmy w przewodniku", "en": "Optimize with the guide"},
    "net": {"pl": "Sprawdź połączenie", "en": "Check the connection"},
    "tour": {"pl": "Przewodnik funkcji", "en": "Feature guide"},
    "startup": {"pl": "Autostart i usługi", "en": "Startup and services"},
    "status": {"pl": "TURBO: {a} z {n} uzbrojone  ·  RAM {ram}%  ·  każda akcja zostawia paragon przed i po",
               "en": "TURBO: {a} of {n} armed  ·  RAM {ram}%  ·  every action leaves a before-and-after receipt"},
}


def _otx(key: str, **kw) -> str:
    try:
        from utils.i18n import get_lang
        lang = "en" if get_lang() == "en" else "pl"
    except Exception:
        lang = "pl"
    txt = _OPT_TX[key][lang]
    return txt.format(**kw) if kw else txt


# what the Feature guide (ui/components/feature_tour.py) walks through:
# the banner's button and every feature card with its feature dict
TOUR = {"button": None, "cards": [], "canvas": None}


def _build_opt_banner(win, parent):
    from ui.components.hero_banner import hero_banner
    try:
        armed = turbo_armed_summary()
        a, n = sum(1 for _, on in armed if on), len(armed)
    except Exception:
        a, n = 0, 0
    try:
        import psutil
        ram = int(psutil.virtual_memory().percent)
    except Exception:
        ram = 0

    def _guide():
        panel = getattr(win, "gpt_panel", None)
        if panel is not None and hasattr(panel, "ask"):
            # the same 6-step guide as in the chat
            panel.ask("optimize my pc" if _otx("title").startswith("Opt")
                      else "zoptymalizuj komputer")

    def _net():
        panel = getattr(win, "gpt_panel", None)
        if panel is not None and hasattr(panel, "ask"):
            # hck_GPT's connection test: a quick check, the speed test only after a yes
            panel.ask("check my internet" if _otx("title").startswith("Opt") else "sprawdz internet")  # folded like typed text

    def _tour():
        try:
            from ui.components.feature_tour import start_feature_tour
            start_feature_tour(win)
        except Exception as e:
            print(f"[Optimization] feature tour: {e}")
    from ui.components.hero_banner import nav_crumbs
    crumbs = nav_crumbs(win, _otx("title"),
                        [(_gtx({"pl": "Autostart", "en": "Startup"}), "startup_manager"),
                         (_gtx({"pl": "Usługi", "en": "Services"}), "services_manager")])
    _cv = hero_banner(parent, _otx("title"), _otx("status", a=a, n=n, ram=ram),
                stops=["#7c3aed", "#db2777", "#f59e0b"], height=96,
                buttons=[(_otx("guide"), _guide, True), (_otx("net"), _net, False), (_otx("tour"), _tour, False)],
                crumbs=crumbs)
    try:
        TOUR["button"] = _cv.hero_buttons[2]
    except Exception:
        TOUR["button"] = None


def build_optimization_page(self, parent):
    root_frame = tk.Frame(parent, bg=BG)
    root_frame.pack(fill="both", expand=True)

    _nav = getattr(self, "_switch_to_page", None)
    _NAV["cb"] = _nav
    _NAV["win"] = self          # Upgrade Advisor card navigates through this
    # back to where the user came from (2026-11-20: was always the Dashboard)
    # (decided on click: the page is built before the history records it)
    def _back_fn():
        if hasattr(self, "go_back") and len(self._nav_hist()):
            self.go_back()
        elif _nav:
            _nav("dashboard")
    # 2026-11-20 redesign: the shared gradient banner with one clear first
    # step (the guided optimization), the status in plain words. The
    # CPU / RAM / C: strip repeated the "live" box on the left; it is gone.
    _build_opt_banner(self, root_frame)

    body = tk.Frame(root_frame, bg=BG)
    body.pack(fill="both", expand=True, padx=12, pady=(0, 12))

    # LEFT: Quick Actions (210px - ~21 % narrower, giving Features more room)
    left = tk.Frame(body, bg=BG, width=232)
    left.pack(side="left", fill="y", padx=(0, 8))
    left.pack_propagate(False)

    # RIGHT: Feature cards grid
    right = tk.Frame(body, bg=BG)
    right.pack(side="left", fill="both", expand=True)

    _build_quick_actions(left, nav_callback=getattr(self, "_switch_to_page", None))
    _build_live_mini(left)
    _build_features_grid(right)


# ═════════════════════════════════════════════════════════════════════════════
# RAM FLUSH LOGIC  (unchanged)
# ═════════════════════════════════════════════════════════════════════════════

# The RAM-flush primitive AND the always-on AUTO watcher now live in
# core.auto_optimizer (single source of truth, runs without this page open).
# These thin wrappers keep the page's manual button and any external callers
# working, but delegate the real work to the daemon.
def _do_ram_flush():
    from core.auto_optimizer import auto_optimizer
    return auto_optimizer.flush_now()


# ═════════════════════════════════════════════════════════════════════════════
# QUICK ACTION HELPERS  (unchanged)
# ═════════════════════════════════════════════════════════════════════════════

def _run_defrag() -> tuple[bool, str]:
    """Open Windows Disk Defragmenter GUI."""
    try:
        subprocess.Popen(
            [win_tool("dfrgui")],
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return True, "Disk Defragmenter opened"
    except Exception as ex:
        return False, str(ex)[:50]


# ─────────────────────────────────────────────────────────────────────────────
# WEEKLY PERFORMANCE REPORT
# ─────────────────────────────────────────────────────────────────────────────

def _build_weekly_chart(parent, gr: int, gc: int,
                        title: str, vals: list,
                        week_labels: list,
                        color: str,
                        colspan: int = 1,
                        day_counts: list | None = None) -> None:
    """
    Bar chart cell in a grid.  vals/week_labels - N items, oldest -> newest.
    Fixed 0-100 % scale so all charts are visually comparable.
    Latest bar = full color + bright cap.  Older bars progressively dimmer.
    Area fill under trend line, dashed trend line, data-density badges.
    """
    _CARD = "#0c0f18"
    _BD   = "#151e2e"
    _MUT  = "#8f9db2"
    _GRID = "#0e1320"

    cell = tk.Frame(parent, bg=_CARD,
                    highlightbackground=_BD, highlightthickness=1)
    cell.grid(row=gr, column=gc, columnspan=colspan, sticky="nsew",
              padx=(0 if gc == 0 else 5, 0),
              pady=(0 if gr == 0 else 7, 0))

    # ── Title row ────────────────────────────────────────────────────────────
    th = tk.Frame(cell, bg=_CARD)
    th.pack(fill="x", padx=10, pady=(8, 2))

    dot = tk.Canvas(th, width=8, height=8, bg=_CARD, highlightthickness=0)
    dot.pack(side="left", padx=(0, 6))
    dot.create_oval(1, 1, 7, 7, fill=color, outline="")

    tk.Label(th, text=title, font=(_HDR, 8),
             bg=_CARD, fg="#9fb4cc").pack(side="left")

    cur_val = vals[-1] if vals else 0
    if cur_val > 0:
        tk.Label(th, text=f"{cur_val:.0f}%",
                 font=(_HDR, 10), bg=_CARD, fg=color
                 ).pack(side="right")
        tk.Label(th, text="NOW ->",
                 font=(_BODY, 7), bg=_CARD, fg=_MUT
                 ).pack(side="right", padx=(0, 4))

    # ── Chart canvas ─────────────────────────────────────────────────────────
    cv = tk.Canvas(cell, bg=_CARD, highlightthickness=0, height=118)
    cv.pack(fill="x", padx=6, pady=(0, 8))

    def _draw(e=None, _cv=cv, _vals=vals, _lbls=week_labels,
              _col=color, _dcounts=day_counts):
        _cv.delete("all")
        W = _cv.winfo_width()
        H = _cv.winfo_height()
        if W < 20 or H < 20:
            return

        pad_l   = 26
        pad_r   = 8
        pad_bot = 22   # slightly taller for day-count badge
        pad_top = 14
        chart_w  = W - pad_l - pad_r
        chart_h  = H - pad_bot - pad_top
        baseline = H - pad_bot

        # Baseline
        _cv.create_line(pad_l, baseline, W - pad_r, baseline, fill=_BD, width=1)

        # Grid lines at 25 / 50 / 75 / 100 % (fixed scale)
        for pct in [25, 50, 75, 100]:
            y = baseline - int(chart_h * pct / 100)
            _cv.create_line(pad_l, y, W - pad_r, y, fill=_GRID, width=1)
            _cv.create_text(pad_l - 3, y, text=str(pct),
                            anchor="e", font=(_BODY, 7), fill=_MUT)

        n_bars  = len(_vals)
        slot_w  = chart_w / n_bars
        bar_w   = max(5, int(slot_w * 0.52))
        trend   = []

        for i, (val, lbl) in enumerate(zip(_vals, _lbls)):
            cx = pad_l + int(slot_w * (i + 0.5))
            is_now = (i == n_bars - 1)

            # Progressive dim: latest = 0 %, oldest ≈ 72 %
            t_dim = ((n_bars - 1 - i) / (n_bars - 1)) * 0.72 if n_bars > 1 else 0
            fill  = _blend_hex(_col, "#0c1020", t_dim)

            bh = int(chart_h * min(val, 100) / 100) if val > 0 else 0
            x1, x2 = cx - bar_w // 2, cx + bar_w // 2
            y1, y2  = baseline - bh, baseline

            # Outer glow for current week
            if is_now and bh > 2:
                g = _blend_hex(_col, "#000000", 0.68)
                _cv.create_rectangle(x1 - 2, y1, x2 + 2, y2, fill=g, outline="")
            if bh > 0:
                _cv.create_rectangle(x1, y1, x2, y2, fill=fill, outline="")
                # Bright top cap on current week
                if is_now:
                    cap = _blend_hex(_col, "#ffffff", 0.28)
                    _cv.create_rectangle(x1, y1, x2, y1 + 2, fill=cap, outline="")

            # Value label above bar
            if val > 0:
                lc  = _col if is_now else _MUT
                fnt = (_BODY, 7, "bold") if is_now else (_BODY, 7)
                ty  = baseline - bh - 4 if bh > 0 else baseline - 4
                _cv.create_text(cx, ty, text=f"{val:.0f}%",
                                font=fnt, fill=lc, anchor="s")

            # X label (week label)
            lc2  = _col if is_now else _MUT
            fnt2 = (_HDR, 7) if is_now else (_BODY, 7)
            _cv.create_text(cx, baseline + 3, text=lbl,
                            font=fnt2, fill=lc2, anchor="n")

            # Day-count badge (e.g. "7d") below week label
            if _dcounts and i < len(_dcounts) and _dcounts[i] > 0:
                dc_col = _blend_hex(_col, "#000000", 0.62)
                _cv.create_text(cx, baseline + 13,
                                text=f"{_dcounts[i]}d",
                                font=(_BODY, 7), fill=dc_col, anchor="n")

            if val > 0:
                trend.append((cx, baseline - bh))

        # ── Area fill under trend line (very subtle) ──────────────────────
        if len(trend) >= 2:
            area_pts  = [trend[0]] + trend + [trend[-1]]
            flat_area = []
            for x, y in area_pts:
                flat_area.extend([x, y])
            # anchor the fill to baseline
            flat_area[-2] = trend[-1][0]
            flat_area[-1] = baseline
            flat_area.insert(0, baseline)
            flat_area.insert(0, trend[0][0])

            area_col = _blend_hex(_col, "#000000", 0.88)
            _cv.create_polygon(flat_area, fill=area_col, outline="", smooth=False)

        # ── Dashed trend line connecting bar tops ─────────────────────────
        if len(trend) >= 2:
            tc = _blend_hex(_col, "#000000", 0.48)
            for j in range(len(trend) - 1):
                _cv.create_line(trend[j][0], trend[j][1],
                                trend[j+1][0], trend[j+1][1],
                                fill=tc, width=1, dash=(3, 4))
            # Highlight dot at current (last) bar top
            lx, ly = trend[-1]
            _cv.create_oval(lx - 3, ly - 3, lx + 3, ly + 3,
                            fill=color, outline="")

    cv.bind("<Configure>", _draw)


def _generate_report_summary(week_data: list, n_weeks: int = 6) -> str:
    """1-sentence summary of n_weeks data. Used in footer and TXT export."""
    def _wa(wi, col):
        vs = [d[col] for d in week_data[wi] if (d or {}).get(col, -1) >= 0]
        return round(sum(vs) / len(vs), 1) if vs else 0.0

    def _wm(wi, col):
        vs = [d[col] for d in week_data[wi] if (d or {}).get(col, -1) >= 0]
        return round(max(vs), 1) if vs else 0.0

    parts = []

    ca = [_wa(w, "cpu_avg") for w in range(n_weeks)]
    vc = [v for v in ca if v > 0]
    if len(vc) >= 2:
        delta = vc[-1] - vc[0]
        if delta > 5:
            parts.append(f"CPU up +{delta:.0f}% vs {n_weeks} weeks ago (now {vc[-1]:.0f}%).")
        elif delta < -5:
            parts.append(f"CPU down {abs(delta):.0f}% vs {n_weeks} weeks ago (now {vc[-1]:.0f}%).")
        else:
            parts.append(f"CPU stable around {sum(vc)/len(vc):.0f}% avg.")

    ga = [_wa(w, "gpu_avg") for w in range(n_weeks)]
    vg = [v for v in ga if v > 0]
    if vg:
        bw = ga.index(max(ga)) + 1
        parts.append(f"GPU busiest in W{bw} ({max(vg):.0f}% avg).")

    ra = [_wa(w, "ram_avg") for w in range(n_weeks)]
    vr = [v for v in ra if v > 0]
    if vr:
        cur = vr[-1]
        if cur > 80:
            parts.append(f"RAM at {cur:.0f}% - consider freeing background apps.")
        else:
            parts.append(f"RAM healthy at {cur:.0f}%.")

    peaks = [_wm(w, "cpu_max") for w in range(n_weeks)]
    mp = max(peaks) if peaks else 0
    if mp > 90:
        pw = peaks.index(mp) + 1
        parts.append(f"CPU spiked {mp:.0f}% in W{pw}.")

    if not parts:
        return "No historical data yet - PC Workman needs a few days of data to build this report."

    return "   ·   ".join(parts)


def _export_report(win, week_data: list, week_labels: list, n_weeks: int = 6):
    """Save plain-text report to a user-chosen path."""
    import datetime
    import tkinter.filedialog as _fd

    path = _fd.asksaveasfilename(
        parent=win,
        defaultextension=".txt",
        filetypes=[("Text file", "*.txt"), ("All files", "*.*")],
        initialfile=f"pc_workman_report_{datetime.date.today()}.txt",
        title="Save Performance Report",
    )
    if not path:
        return

    def _wa(wi, col):
        vs = [d[col] for d in week_data[wi] if (d or {}).get(col, -1) >= 0]
        return round(sum(vs) / len(vs), 1) if vs else 0.0

    def _wm(wi, col):
        vs = [d[col] for d in week_data[wi] if (d or {}).get(col, -1) >= 0]
        return round(max(vs), 1) if vs else 0.0

    lines = [
        "PC Workman HCK - Weekly Performance Report",
        f"Generated : {datetime.datetime.now().strftime('%Y-%m-%d  %H:%M')}",
        f"Period    : {n_weeks}-week overview",
        "=" * 58,
    ]
    for wi in range(n_weeks):
        lines.append(f"\n{week_labels[wi]}")
        lines.append(f"  CPU  avg {_wa(wi,'cpu_avg'):5.1f}%   peak {_wm(wi,'cpu_max'):5.1f}%")
        lines.append(f"  GPU  avg {_wa(wi,'gpu_avg'):5.1f}%   peak {_wm(wi,'gpu_max'):5.1f}%")
        lines.append(f"  RAM  avg {_wa(wi,'ram_avg'):5.1f}%   peak {_wm(wi,'ram_max'):5.1f}%")

    lines.append("\n" + "=" * 58)
    lines.append(_generate_report_summary(week_data, n_weeks))

    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
    except Exception:
        pass


def _build_insight_card(parent, col_idx: int, name: str, color: str,
                        cur_avg: float, prev_avg: float, week_max: float,
                        _R_CARD: str, _R_BD: str, _R_TXT: str, _R_MUT: str,
                        weekly_vals: list | None = None):
    """Compact metric status card: name | big number | trend | peak | badge | sparkline."""
    card = tk.Frame(parent, bg=_R_CARD,
                    highlightbackground=_R_BD, highlightthickness=1)
    card.grid(row=0, column=col_idx, sticky="nsew",
              padx=(0 if col_idx == 0 else 6, 0))

    # Left color stripe
    tk.Frame(card, bg=color, width=3).pack(side="left", fill="y")

    inner = tk.Frame(card, bg=_R_CARD)
    inner.pack(side="left", fill="both", expand=True, padx=10, pady=7)

    # Metric name
    tk.Label(inner, text=name, font=(_HDR, 7),
             bg=_R_CARD, fg=color).pack(anchor="w")

    # Big avg number + delta arrow
    num_row = tk.Frame(inner, bg=_R_CARD)
    num_row.pack(anchor="w")

    avg_str = f"{cur_avg:.0f}%" if cur_avg > 0 else "-"
    tk.Label(num_row, text=avg_str, font=(_HDR, 16),
             bg=_R_CARD, fg=_R_TXT).pack(side="left")

    if cur_avg > 0 and prev_avg > 0:
        delta = cur_avg - prev_avg
        if delta > 3:
            arr, arr_col = f" ▲ +{delta:.0f}%", RED
        elif delta < -3:
            arr, arr_col = f" ▼ {delta:.0f}%", EMERALD
        else:
            arr, arr_col = " - stable", _R_MUT
        tk.Label(num_row, text=arr, font=(_BODY, 7),
                 bg=_R_CARD, fg=arr_col).pack(side="left", pady=(8, 0))

    # Peak + status badge row
    badge_row = tk.Frame(inner, bg=_R_CARD)
    badge_row.pack(anchor="w", pady=(2, 0))

    if week_max > 0:
        tk.Label(badge_row, text=f"peak {week_max:.0f}%",
                 font=(_BODY, 7), bg=_R_CARD, fg=_R_MUT).pack(side="left")

    if cur_avg > 0:
        if cur_avg < 60:
            st, sc = "NORMAL", EMERALD
        elif cur_avg < 80:
            st, sc = "ELEVATED", AMBER
        else:
            st, sc = "HIGH", RED
        sb = _blend_hex(sc, "#000000", 0.84)
        tk.Label(badge_row, text=f"  {st}  ",
                 font=(_HDR, 7),
                 bg=sb, fg=sc, padx=3, pady=1).pack(side="left", padx=(6, 0))

    # ── Mini sparkline (6-week trend) ────────────────────────────────────
    if weekly_vals and len(weekly_vals) >= 2:
        spk_frame = tk.Frame(inner, bg=_R_CARD)
        spk_frame.pack(fill="x", pady=(5, 0))

        # "6W TREND" label
        tk.Label(spk_frame, text="6W TREND",
                 font=(_BODY, 7), bg=_R_CARD, fg=_R_MUT).pack(anchor="w")

        spk = tk.Canvas(spk_frame, bg=_blend_hex(_R_CARD, "#ffffff", 0.03),
                        height=22, highlightthickness=0)
        spk.pack(fill="x")

        def _draw_spark(e=None, _s=spk, _v=list(weekly_vals), _c=color):
            _s.delete("all")
            W = _s.winfo_width()
            H = _s.winfo_height()
            if W < 16 or H < 8:
                return
            valid = [v for v in _v if v > 0]
            if len(valid) < 2:
                _s.create_text(W // 2, H // 2, text="no data",
                               font=(_BODY, 7), fill=_R_MUT, anchor="center")
                return
            hi  = max(valid) or 1
            lo  = min(valid)
            rng = hi - lo if hi != lo else hi

            padx, pady = 5, 3
            W2 = W - padx * 2
            H2 = H - pady * 2
            n  = len(_v)

            pts = []
            for i, v in enumerate(_v):
                if v > 0:
                    x = padx + (i / (n - 1)) * W2
                    y = pady + (1 - (v - lo) / rng) * H2
                    pts.append((x, y))

            # Area fill under spark line
            if len(pts) >= 2:
                poly_flat = [pts[0][0], H]
                for px2, py2 in pts:
                    poly_flat += [px2, py2]
                poly_flat += [pts[-1][0], H]
                area_c = _blend_hex(_c, "#000000", 0.82)
                _s.create_polygon(poly_flat, fill=area_c, outline="")

            # Line
            line_c = _blend_hex(_c, "#000000", 0.38)
            for j in range(len(pts) - 1):
                _s.create_line(pts[j][0], pts[j][1],
                               pts[j+1][0], pts[j+1][1],
                               fill=line_c, width=1)
            # Dot at current week
            if pts:
                lx, ly = pts[-1]
                _s.create_oval(lx - 2, ly - 2, lx + 2, ly + 2,
                               fill=_c, outline="")

        spk.bind("<Configure>", _draw_spark)


def _build_highlight_card(parent, week_data: list, wa_fn, wm_fn,
                          n_weeks: int,
                          _R_CARD: str, _R_BD: str, _R_MUT: str):
    """Key Highlights card - occupies (row=1, col=1) in the charts grid."""
    cell = tk.Frame(parent, bg=_R_CARD,
                    highlightbackground=_R_BD, highlightthickness=1)
    cell.grid(row=1, column=1, sticky="nsew", padx=5, pady=7)

    th = tk.Frame(cell, bg=_R_CARD)
    th.pack(fill="x", padx=10, pady=(8, 4))

    dot = tk.Canvas(th, width=8, height=8, bg=_R_CARD, highlightthickness=0)
    dot.pack(side="left", padx=(0, 6))
    dot.create_oval(1, 1, 7, 7, fill=VIOLET, outline="")
    tk.Label(th, text="KEY  HIGHLIGHTS", font=(_HDR, 8),
             bg=_R_CARD, fg="#8ba0bc").pack(side="left")

    # Separator line
    tk.Frame(cell, bg=_R_BD, height=1).pack(fill="x", padx=10)

    inner = tk.Frame(cell, bg=_R_CARD)
    inner.pack(fill="both", expand=True, padx=10, pady=(6, 10))

    bullets: list[tuple[str, str]] = []  # (color, text)

    # ── CPU trend ────────────────────────────────────────────────────────────
    ca = [wa_fn(w, "cpu_avg") for w in range(n_weeks)]
    vc = [v for v in ca if v > 0]
    if len(vc) >= 2:
        delta = vc[-1] - vc[0]
        if delta > 5:
            bullets.append((AMBER, f"CPU ▲ +{delta:.0f}% vs {n_weeks}w ago"))
        elif delta < -5:
            bullets.append((EMERALD, f"CPU ▼ {abs(delta):.0f}% vs {n_weeks}w ago"))
        else:
            bullets.append((MUTED, f"CPU stable  ~{sum(vc)/len(vc):.0f}% avg"))

    # ── Best CPU week ────────────────────────────────────────────────────────
    if vc:
        best_idx = ca.index(min(ca[i] for i in range(n_weeks) if ca[i] > 0))
        best_val  = ca[best_idx]
        is_recent = best_idx >= n_weeks - 2
        if best_val > 0:
            wlbl = "this week" if best_idx == n_weeks - 1 else f"W{best_idx + 1}"
            bullets.append((EMERALD if is_recent else MUTED,
                            f"Best CPU week: {wlbl}  ({best_val:.0f}%)"))

    # ── RAM pressure ────────────────────────────────────────────────────────
    ra = [wa_fn(w, "ram_avg") for w in range(n_weeks)]
    vr = [v for v in ra if v > 0]
    if vr:
        avg_ram = sum(vr) / len(vr)
        peak_ram = max(wm_fn(w, "ram_max") for w in range(n_weeks))
        if avg_ram > 80:
            bullets.append((RED,    f"RAM consistently high  avg {avg_ram:.0f}%"))
        elif avg_ram > 65:
            bullets.append((AMBER,  f"RAM moderate pressure  avg {avg_ram:.0f}%"))
        else:
            bullets.append((EMERALD, f"RAM healthy  avg {avg_ram:.0f}%"))
        if peak_ram > 90:
            bullets.append((RED, f"RAM peaked {peak_ram:.0f}% - check memory"))

    # ── GPU busiest week ────────────────────────────────────────────────────
    ga = [wa_fn(w, "gpu_avg") for w in range(n_weeks)]
    vg = [v for v in ga if v > 0]
    if vg:
        bw_idx = ga.index(max(ga))
        bw_lbl = "this week" if bw_idx == n_weeks - 1 else f"W{bw_idx + 1}"
        bullets.append((VIOLET, f"GPU busiest: {bw_lbl}  ({max(vg):.0f}%)"))
    elif not vg:
        bullets.append((MUTED, "GPU: no data recorded (integrated?)"))

    # ── CPU peak spike ───────────────────────────────────────────────────────
    peaks = [wm_fn(w, "cpu_max") for w in range(n_weeks)]
    mp = max((p for p in peaks if p > 0), default=0)
    if mp > 90:
        pw = peaks.index(mp) + 1
        bullets.append((RED, f"CPU spiked {mp:.0f}%  in W{pw}  - investigate"))
    elif mp > 0:
        bullets.append((MUTED, f"CPU peak: {mp:.0f}%  (no alarms)"))

    # ── Total data density ───────────────────────────────────────────────────
    total_days = sum(
        1 for w in range(n_weeks)
        for d in week_data[w] if d.get("date_str")
    )
    bullets.append((MUTED, f"{total_days} days of data  ·  {n_weeks}-week span"))

    if not bullets:
        tk.Label(inner,
                 text="Not enough data yet.\nRun PC Workman a few\nweeks to see insights.",
                 font=(_BODY, 7), bg=_R_CARD, fg=_R_MUT,
                 justify="left").pack(anchor="w")
        return

    for bul_col, text in bullets[:7]:
        row = tk.Frame(inner, bg=_R_CARD)
        row.pack(fill="x", pady=(0, 4))

        dot2 = tk.Canvas(row, width=6, height=6, bg=_R_CARD, highlightthickness=0)
        dot2.pack(side="left", pady=1, padx=(0, 7))
        dot2.create_oval(0, 0, 6, 6, fill=bul_col, outline="")

        tk.Label(row, text=text, font=(_BODY, 7),
                 bg=_R_CARD, fg="#8fa0b8", anchor="w",
                 wraplength=140).pack(side="left", fill="x", expand=True)


def _show_weekly_report(root_win) -> None:
    """Open the 6-week performance report Toplevel - 5 charts + highlights."""
    _N = 6   # weeks

    # ── Data - read from minute_avg.csv, aggregate into daily summaries ────────
    import csv as _csv

    def _load_daily_from_csv() -> list:
        """Read minute_avg.csv and return list of {date_str, cpu_avg, ram_avg, gpu_avg}."""
        try:
            from utils.paths import APP_DIR as _base
        except Exception:
            _base = os.path.normpath(
                os.path.join(os.path.dirname(__file__), "..", ".."))
        path = os.path.join(_base, "data", "logs", "minute_avg.csv")
        if not os.path.exists(path):
            return []
        daily: dict = {}
        try:
            with open(path, newline="", encoding="utf-8") as fh:
                for row in _csv.DictReader(fh):
                    ts = row.get("iso_time", "")
                    if len(ts) < 10:
                        continue
                    date = ts[:10]
                    try:
                        cpu = float(row.get("cpu_avg", 0) or 0)
                        ram = float(row.get("ram_avg", 0) or 0)
                        gpu = float(row.get("gpu_avg", 0) or 0)
                    except (ValueError, TypeError):
                        continue
                    if date not in daily:
                        daily[date] = {"cpu": [], "ram": [], "gpu": []}
                    daily[date]["cpu"].append(cpu)
                    daily[date]["ram"].append(ram)
                    daily[date]["gpu"].append(gpu)
        except Exception:
            return []

        def _avg(lst):
            return round(sum(lst) / len(lst), 1) if lst else 0.0

        return sorted(
            [
                {
                    "date_str": d,
                    "cpu_avg":  _avg(v["cpu"]),
                    "ram_avg":  _avg(v["ram"]),
                    "gpu_avg":  _avg(v["gpu"]),
                    "cpu_max":  round(max(v["cpu"]), 1) if v["cpu"] else 0.0,
                    "ram_max":  round(max(v["ram"]), 1) if v["ram"] else 0.0,
                    "gpu_max":  round(max(v["gpu"]), 1) if v["gpu"] else 0.0,
                }
                for d, v in daily.items()
            ],
            key=lambda r: r["date_str"],
        )

    raw = _load_daily_from_csv()

    # Also try metrics_store and merge (fills in gpu_temp, etc. if available)
    try:
        from hck_gpt.data.metrics_store import metrics_store as _ms
        ms_raw = _ms.daily_summary(days=_N * 7)
        if ms_raw:
            ms_dict = {r["date_str"]: r for r in ms_raw if r.get("date_str")}
            for r in raw:
                if r["date_str"] in ms_dict:
                    r.update({k: v for k, v in ms_dict[r["date_str"]].items()
                               if k not in r or r[k] == 0})
    except Exception:
        pass

    raw = sorted(raw, key=lambda r: r.get("date_str", ""))
    while len(raw) < _N * 7:
        raw.insert(0, {})
    raw = raw[-(_N * 7):]
    week_data = [raw[w * 7:(w + 1) * 7] for w in range(_N)]

    def _week_label_short(wi):
        days = [d for d in week_data[wi] if d.get("date_str")]
        if not days:
            return f"W{wi + 1}"
        return "NOW" if wi == _N - 1 else days[0]["date_str"][5:]

    def _week_label_full(wi):
        days = [d for d in week_data[wi] if d.get("date_str")]
        if not days:
            return f"Week {wi + 1}  -  no data"
        span = f"{days[0]['date_str'][5:]} -> {days[-1]['date_str'][5:]}"
        return f"Current   {span}" if wi == _N - 1 else f"W{wi + 1}   {span}"

    short_lbls = [_week_label_short(w) for w in range(_N)]
    full_labels = [_week_label_full(w) for w in range(_N)]

    def _wa(wi, col):
        vs = [d.get(col, 0.0) for d in week_data[wi] if (d or {}).get(col, -1) >= 0]
        return round(sum(vs) / len(vs), 1) if vs else 0.0

    def _wm(wi, col):
        vs = [d.get(col, 0.0) for d in week_data[wi] if (d or {}).get(col, -1) >= 0]
        return round(max(vs), 1) if vs else 0.0

    _CPU = AMBER
    _GPU = VIOLET
    _RAM = BLUE

    # Date range for header
    start_days = [d for d in week_data[0] if d.get("date_str")]
    end_days   = [d for d in week_data[-1] if d.get("date_str")]
    if start_days and end_days:
        date_range = f"{start_days[0]['date_str']}  ->  {end_days[-1]['date_str']}"
    else:
        date_range = "Last 6 weeks"

    # ── Theme ─────────────────────────────────────────────────────────────────
    _W_BG   = "#07090e"
    _W_CARD = "#0c0f18"
    _W_BD   = "#151e2e"
    _W_TXT  = "#c4cfdf"
    _W_MUT  = "#8f9db2"
    _W_SOFT = "#4a6080"

    # ── Window ────────────────────────────────────────────────────────────────
    win = tk.Toplevel(root_win)
    win.title("Weekly Performance Report - PC Workman HCK")
    win.geometry("1040x720+60+40")
    win.resizable(True, True)
    win.minsize(860, 600)
    win.configure(bg=_W_BG)
    win.grab_set()

    # ── Gradient header ────────────────────────────────────────────────────────
    hdr = tk.Canvas(win, bg="#07090e", height=72, highlightthickness=0)
    hdr.pack(fill="x")

    def _draw_hdr(e=None):
        hdr.delete("all")
        Wh = hdr.winfo_width()
        H  = 72
        for y in range(H):
            tt = y / H
            r = int(7  + (15 - 7)  * tt)
            g = int(9  + (20 - 9)  * tt)
            b = int(14 + (30 - 14) * tt)
            hdr.create_line(0, y, Wh, y, fill=_hex(r, g, b))
        hdr.create_line(0, H - 1, Wh, H - 1, fill=_W_BD)
        # Violet left accent bar (fading out)
        hdr.create_rectangle(0, 0, 4, H, fill=VIOLET, outline="")
        hdr.create_rectangle(4, 0, 6, H,
                             fill=_blend_hex(VIOLET, "#0c0f18", 0.7), outline="")
        # Title
        hdr.create_text(22, 22, text="WEEKLY PERFORMANCE REPORT",
                        anchor="w", font=(_HDR, 14), fill=_W_TXT)
        hdr.create_text(22, 46,
                        text=f"PC Workman HCK   ·   {date_range}   ·   6-week overview",
                        anchor="w", font=(_BODY, 8), fill=_W_MUT)
        # Badge
        bx = Wh - 130
        hdr.create_rectangle(bx, 20, bx + 108, 40,
                             fill="#0d1428", outline=_W_BD)
        hdr.create_text(bx + 54, 30, text="6 WEEKS  ·  HISTORY",
                        font=(_HDR, 7), fill=_W_SOFT, anchor="center")
        # ✕
        hdr.create_text(Wh - 16, 36, text="✕", anchor="center",
                        font=(_BODY, 13), fill=_W_MUT, tags="close_x")

    hdr.bind("<Configure>", _draw_hdr)
    hdr.tag_bind("close_x", "<Button-1>", lambda e=None: win.destroy())
    hdr.tag_bind("close_x", "<Enter>",
                 lambda e=None: hdr.itemconfig("close_x", fill=RED))
    hdr.tag_bind("close_x", "<Leave>",
                 lambda e=None: hdr.itemconfig("close_x", fill=_W_MUT))

    # ── Week timeline strip ────────────────────────────────────────────────────
    wk_cv = tk.Canvas(win, bg="#0b0e16", height=28, highlightthickness=0)
    wk_cv.pack(fill="x")

    def _draw_wk(e=None):
        wk_cv.delete("all")
        Ww = wk_cv.winfo_width()
        if Ww < 10:
            return
        slot = Ww / _N
        for wi in range(_N):
            cx = int(slot * (wi + 0.5))
            is_now = (wi == _N - 1)
            if wi > 0:
                wk_cv.create_line(int(slot * wi), 4, int(slot * wi), 24,
                                  fill=_W_BD)
            fg  = _W_TXT  if is_now else _W_SOFT
            fnt = (_HDR, 7) if is_now else (_BODY, 7)
            wk_cv.create_text(cx, 13, text=full_labels[wi],
                              font=fnt, fill=fg, anchor="center")
            if is_now:
                wk_cv.create_oval(cx - 3, 22, cx + 3, 28,
                                  fill=VIOLET, outline="")

    wk_cv.bind("<Configure>", _draw_wk)
    tk.Frame(win, bg=_W_BD, height=1).pack(fill="x")

    # ── Charts grid ────────────────────────────────────────────────────────────
    # Layout:  row 0 -> CPU avg  |  GPU avg  |  RAM avg
    #          row 1 -> CPU peak |  highlights card  |  RAM peak
    charts_outer = tk.Frame(win, bg=_W_BG)
    charts_outer.pack(fill="both", expand=True, padx=12, pady=(10, 4))
    for c in range(3):
        charts_outer.columnconfigure(c, weight=1)
    charts_outer.rowconfigure(0, weight=1)
    charts_outer.rowconfigure(1, weight=1)

    # Day counts per week (for density badge inside charts)
    day_counts = [sum(1 for d in week_data[w] if d.get("date_str")) for w in range(_N)]

    chart_specs = [
        (0, 0, "CPU  -  Average %",
         [_wa(w, "cpu_avg") for w in range(_N)], _CPU),
        (0, 1, "GPU  -  Average %",
         [_wa(w, "gpu_avg") for w in range(_N)], _GPU),
        (0, 2, "RAM  -  Average %",
         [_wa(w, "ram_avg") for w in range(_N)], _RAM),
        (1, 0, "CPU  -  Peak %",
         [_wm(w, "cpu_max") for w in range(_N)], _CPU),
        (1, 2, "RAM  -  Peak %",
         [_wm(w, "ram_max") for w in range(_N)], _RAM),
    ]

    for gr, gc, title, vals, col in chart_specs:
        _build_weekly_chart(charts_outer, gr, gc, title, vals, short_lbls, col,
                            day_counts=day_counts)

    # Highlights card in (1, 1)
    _build_highlight_card(charts_outer, week_data, _wa, _wm, _N,
                          _W_CARD, _W_BD, _W_MUT)

    # ── Insight strip - 3 metric cards ────────────────────────────────────────
    tk.Frame(win, bg=_W_BD, height=1).pack(fill="x", padx=12)
    ins_outer = tk.Frame(win, bg=_W_BG)
    ins_outer.pack(fill="x", padx=12, pady=(6, 0))
    for c in range(3):
        ins_outer.columnconfigure(c, weight=1)

    _metrics_ins = [
        ("CPU", _CPU,
         _wa(_N - 1, "cpu_avg"), _wa(_N - 2, "cpu_avg"), _wm(_N - 1, "cpu_max"),
         [_wa(w, "cpu_avg") for w in range(_N)]),
        ("GPU", _GPU,
         _wa(_N - 1, "gpu_avg"), _wa(_N - 2, "gpu_avg"), _wm(_N - 1, "gpu_max"),
         [_wa(w, "gpu_avg") for w in range(_N)]),
        ("RAM", _RAM,
         _wa(_N - 1, "ram_avg"), _wa(_N - 2, "ram_avg"), _wm(_N - 1, "ram_max"),
         [_wa(w, "ram_avg") for w in range(_N)]),
    ]
    for ci, (nm, col, cur, prev, peak, wvals) in enumerate(_metrics_ins):
        _build_insight_card(ins_outer, ci, nm, col, cur, prev, peak,
                            _W_CARD, _W_BD, _W_TXT, _W_MUT,
                            weekly_vals=wvals)

    # ── Footer ────────────────────────────────────────────────────────────────
    tk.Frame(win, bg=_W_BD, height=1).pack(fill="x", pady=(5, 0))
    footer = tk.Frame(win, bg="#090c14")
    footer.pack(fill="x")

    summary = _generate_report_summary(week_data, _N)
    tk.Label(footer, text=summary,
             font=(_BODY, 7), bg="#090c14", fg="#7f93ad",
             justify="left", anchor="w", wraplength=700,
             ).pack(side="left", padx=14, pady=8, fill="x", expand=True)

    btn_row = tk.Frame(footer, bg="#090c14")
    btn_row.pack(side="right", padx=12, pady=7)

    close_btn = tk.Label(btn_row, text="  CLOSE  ",
                         font=(_HDR, 7),
                         bg="#0f1520", fg=_W_SOFT, cursor="hand2",
                         padx=8, pady=4,
                         highlightbackground=_W_BD, highlightthickness=1)
    close_btn.pack(side="right", padx=(4, 0))
    close_btn.bind("<Button-1>", lambda e=None: win.destroy())
    close_btn.bind("<Enter>", lambda e=None: close_btn.config(fg=_W_TXT))
    close_btn.bind("<Leave>", lambda e=None: close_btn.config(fg=_W_SOFT))

    exp_btn = tk.Label(btn_row, text="  EXPORT .TXT  ",
                       font=(_HDR, 7),
                       bg="#0f1a2a", fg=BLUE, cursor="hand2",
                       padx=8, pady=4,
                       highlightbackground="#1e3a5f", highlightthickness=1)
    exp_btn.pack(side="right", padx=(0, 4))
    exp_btn.bind("<Button-1>",
                 lambda e=None: _export_report(win, week_data, full_labels, _N))
    exp_btn.bind("<Enter>", lambda e=None: exp_btn.config(fg="#93c5fd"))
    exp_btn.bind("<Leave>", lambda e=None: exp_btn.config(fg=BLUE))
