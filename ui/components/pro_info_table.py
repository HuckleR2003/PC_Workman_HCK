"""
pro_info_table.py -- DeepMonitor
Live sensor table with time travel (2.0.0, 2026-12-06).

Layout:
    [ DeepMonitor  czujniki na żywo + historia ]  [Zwiń] [Reset] [Pauza] [Zapisz dane]
    [ MIN / MAX: (Od dzisiaj) 3 DNI  7 DNI  MIESIĄC  WSZYSTKO        od 18 lis · 438 próbek ]
    +-----------------+--------+--------+--------+---------+
    | Czujnik         | Teraz  |  Min   |  Max   | Średnia |
    | [ikonka] Procesor                         hck_GPT >  |   <- click: fold
    |   Temperatury                                        |
    |     Pakiet        52 C     38 C     81 C     47 C    |
    | ...                                                  |
    [ Kliknij sekcję, by ją zwinąć · prawy przycisk: zapytaj hck_GPT ]

Min / Max / Average come from the DeepMonitor history (core.time_travel,
one sample every 5 minutes, kept 183 days) for the chosen period, with the
window's own per-second extremes folded in, so a spike seen live is never
lost. Since 2026-12-07 every sample also keeps the min and max seen every
2 s before it, so a spike while the window was closed counts too. Rows the history does not store (per-core load, fans) show the
extremes seen since the window opened and no average.
"""

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
from tkinter import ttk, filedialog
import threading
import datetime
import subprocess  # noqa: F401

try:
    import psutil
except ImportError:
    psutil = None

try:
    from core.hardware_sensors import get_cpu_temp, get_gpu_temp, get_gpu_usage
except ImportError:
    get_cpu_temp = get_gpu_temp = get_gpu_usage = None

try:
    from core import time_travel as _tt
except Exception:
    _tt = None


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _L(pl, en):
    return en if _lang() == "en" else pl


# ── Font system ───────────────────────────────────────────────────────────────
try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_BODY = _UIF
_MONO = _MONOF

# ── Palette ───────────────────────────────────────────────────────────────────
_BG       = "#0d1017"
_BG_CAT   = "#101624"
_BG_BAR   = "#07090f"
_FG       = "#ffffff"
_FG_DIM   = "#7b8597"
_FG_HDR   = "#94a3b8"
_ACCENT   = "#be123c"
_GREEN    = "#34d399"
_AMBER    = "#fbbf24"
_RED      = "#ef4444"
_BTN_BG   = "#111827"
_BTN_HOV  = "#1e293b"
_BTN_FG   = "#9ca3af"
_LINK     = "#a78bfa"

# Sub-section row backgrounds (very subtle tints - not distracting)
_BG_TEMP_ROW  = "#060c14"   # cool blue-night tint
_BG_UTIL_ROW  = "#08060f"   # deep indigo tint
_BG_TEMP_WARM = "#0e0b00"   # warm amber tint
_BG_UTIL_WARM = "#0c0800"
_BG_TEMP_HOT  = "#160500"   # deep red tint
_BG_UTIL_HOT  = "#120306"

# Sub-section header bg/fg per category
_SUB_TEMP = ("#060e18", "#4f8fc0")   # Temperatures: dark blue bg, steel blue text
_SUB_UTIL = ("#080610", "#7c6db0")   # Utilization:  dark indigo, muted violet
_SUB_CLK  = ("#050f0a", "#3f9a73")   # Clocks:       dark emerald, teal
_SUB_MEM  = ("#0a0c10", "#6b7c92")   # Memory:       dark slate, slate-blue
_SUB_PWR  = ("#0f0c02", "#b59a2a")   # Power:        dark gold, gold
_SUB_DFLT = ("#0b0f19", "#6b7280")   # Default grey


# ── Value format functions ────────────────────────────────────────────────────
def _f_temp(v):  return f"{v:.1f} C"
def _f_pct(v):   return f"{v:.1f} %"
def _f_mhz(v):   return f"{v/1000:.3f} GHz" if v >= 1000 else f"{v:.0f} MHz"
def _f_gb(v):    return f"{v:.2f} GB"
def _f_mb(v):    return f"{v:.0f} MB"
def _f_volt(v):  return f"{v:.3f} V"
def _f_rpm(v):   return f"{v:.0f} RPM"
def _f_watt(v):  return f"{v:.1f} W"

# Tag functions (return tag name for that severity)
def _t_temp(v):  return "t_ok"   if v < 70 else ("t_warm" if v < 83 else "t_hot")
def _t_util(v):  return "u_ok"   if v < 70 else ("u_warm" if v < 88 else "u_hot")
def _t_pct(v):   return "ok"     if v < 70 else ("warm"   if v < 88 else "hot")
def _t_disk(v):  return "ok"     if v < 80 else ("warm"   if v < 93 else "hot")

_FMTS = {
    "temp":  (_f_temp, _t_temp),
    "util":  (_f_pct,  _t_util),
    "pct":   (_f_pct,  _t_pct),
    "mhz":   (_f_mhz,  lambda v: "ok"),
    "gb":    (_f_gb,   lambda v: "ok"),
    "mb":    (_f_mb,   lambda v: "ok"),
    "volt":  (_f_volt, lambda v: "ok"),
    "rpm":   (_f_rpm,  lambda v: "ok"),
    "disk":  (_f_pct,  _t_disk),
    "watt":  (_f_watt, lambda v: "ok"),
}

# Table row -> column of the DeepMonitor history (core.time_travel)
_HIST_MAP = {
    "cpu_t_pkg": "cpu_temp", "cpu_util": "cpu_load", "cpu_clk_cur": "cpu_mhz",
    "cpu_pw": "cpu_power", "cpu_vcore": "mb_volt_vcore",
    "gpu_t_core": "gpu_temp", "gpu_util": "gpu_load", "gpu_mem_pct": "gpu_vram_pct",
    "gpu_pw": "gpu_power",
    "ram_pct": "ram_pct", "ram_used": "ram_used_gb", "swap_pct": "swap_pct",
    "mb_volt_12v": "mb_volt_12v", "mb_volt_5v": "mb_volt_5v", "mb_volt_33v": "mb_volt_33v",
    "mb_temp_sys": "mb_temp_sys", "mb_temp_vrm": "mb_temp_vrm",
}

# Component sections: iid -> (icon, pl, en, name in a question pl, en)
_CATS = {
    "cat_cpu":  ("cpu",   "Procesor",        "Processor",   "procesor",       "CPU"),
    "cat_gpu":  ("gpu",   "Karta graficzna", "Graphics card", "karta graficzna", "graphics card"),
    "cat_mb":   ("board", "Płyta główna",    "Motherboard", "płyta główna",   "motherboard"),
    "cat_mem":  ("ram",   "Pamięć RAM",      "Memory",      "pamięć RAM",     "RAM"),
    "cat_disk": ("disk",  "Dyski",           "Drives",      "dyski",          "drives"),
}

_PERIOD_REFRESH_MS = 5 * 60 * 1000

def _period_pill(period):
    return {"today": _L("Od dzisiaj", "Since today"), "3d": _L("3 DNI", "3 DAYS"),
            "7d": _L("7 DNI", "7 DAYS"), "month": _L("MIESIĄC", "MONTH"),
            "all": _L("WSZYSTKO", "ALL")}.get(period, period)


def _period_short(period):
    """For the Min / Max headings: 'Max · 7 dni'."""
    return {"today": _L("dziś", "today"), "3d": _L("3 dni", "3 days"),
            "7d": _L("7 dni", "7 days"), "month": _L("miesiąc", "month"),
            "all": _L("całość", "all")}.get(period, period)


def _samples_word(n):
    if _lang() == "en":
        return "sample" if n == 1 else "samples"
    if n == 1:
        return "próbka"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return "próbki"
    return "próbek"


def ask_texts(period, component=None, column=None, disk=None):
    """(q_pl, q_en) the DeepMonitor menu sends to hck_GPT. One of component
    ("cat_cpu"...), column (a core.time_travel column) or disk ("C:")."""
    ph_pl = {"today": "dzisiaj", "3d": "przez ostatnie 3 dni", "7d": "przez ostatnie 7 dni",
             "month": "przez ostatni miesiąc", "all": "od początku historii"}.get(period, "")
    ph_en = {"today": "today", "3d": "over the last 3 days", "7d": "over the last 7 days",
             "month": "over the last month", "all": "over all history"}.get(period, "")
    if component:
        c = _CATS.get(component, ("", "", "", "komputer", "PC"))
        return (f"Jaki jest stan: {c[3]}? Min, max i średnia {ph_pl}.",
                f"How is my {c[4]} doing? Min, max and average {ph_en}.")
    if disk:
        return (f"Jak zmieniała się zajętość dysku {disk} {ph_pl}?",
                f"How did the usage of drive {disk} change {ph_en}?")
    names = getattr(_tt, "NAMES", {}) if _tt else {}
    n_pl, n_en = names.get(column, (column, column))
    return (f"Jak zmieniała się {n_pl} {ph_pl}?", f"How did the {n_en} change {ph_en}?")


# ── Key readings (2026-12-07): pinned rows mirrored at the top ───────────────
# Saved in settings/user_prefs.json under PIN_KEY; until the user changes the
# pins, the defaults below are shown ("disk:fullest" = the fullest drive).
try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:
    import os as _os
    _APP_DIR = _os.path.normpath(_os.path.join(_os.path.dirname(__file__), "..", ".."))
import os
PREFS_PATH = os.path.join(_APP_DIR, "settings", "user_prefs.json")
PIN_KEY = "deepmonitor_pinned"
DEFAULT_PINS = ("cpu_t_pkg", "cpu_util", "cpu_pw", "gpu_t_core", "gpu_util", "gpu_pw",
                "ram_pct", "disk:fullest")
TOP = "cat_top"
MIRROR = "top::"

def _top_name(iid):
    """Clear names for the usual pins; any other row gets 'CPU · Clocks · Current'."""
    return {
        "cpu_t_pkg":   _L("CPU · temperatura", "CPU · temperature"),
        "cpu_util":    _L("CPU · obciążenie", "CPU · load"),
        "cpu_pw":      _L("CPU · pobór mocy", "CPU · power draw"),
        "cpu_clk_cur": _L("CPU · taktowanie", "CPU · clock"),
        "gpu_t_core":  _L("GPU · temperatura", "GPU · temperature"),
        "gpu_util":    _L("GPU · obciążenie", "GPU · load"),
        "gpu_pw":      _L("GPU · pobór mocy", "GPU · power draw"),
        "gpu_mem_pct": _L("GPU · zajętość VRAM", "GPU · VRAM usage"),
        "ram_pct":     _L("RAM · zajętość", "RAM · load"),
    }.get(iid)


def _short_part(cat):
    return {"cat_cpu": "CPU", "cat_gpu": "GPU", "cat_mb": _L("Płyta", "Board"),
            "cat_mem": "RAM", "cat_disk": _L("Dysk", "Drive")}.get(cat)


def load_pins():
    """The saved pin list, or None when the user never changed it."""
    try:
        from utils.prefs_io import load_json
        v = (load_json(PREFS_PATH, {}) or {}).get(PIN_KEY)
    except Exception:
        return None
    return [str(x) for x in v] if isinstance(v, list) else None


def save_pins(pins):
    try:
        from utils.prefs_io import update_json
        update_json(PREFS_PATH, {}, **{PIN_KEY: list(pins)})
        return True
    except Exception:
        return False



class DeepMonitorTable(tk.Frame):
    """Sensor table with sections, time travel and Ask hck_GPT."""

    def __init__(self, parent, app=None):
        super().__init__(parent, bg=_BG)
        self._app        = app
        self._paused     = False
        self._stop_ev    = threading.Event()
        self._store: dict = {}   # iid -> {current, min, max, type, label}
        self._pause_btn  = None
        self._fold_btn   = None
        self._period     = "today"
        self._hist: dict = {}
        self._hist_box: dict = {}  # filled by the loader thread, read by _poll_hist
        self._hist_token = 0
        self._pills: dict = {}
        self._images: list = []  # Tk images vanish without a reference
        self._graph = None       # PeriodGraph strip, open after a click on a reading
        self._graph_iid = None
        self._graph_box: dict = {}
        self._graph_token = 0
        self._footer = None
        self._thr: dict = {}     # "cpu_thr" / "gpu_thr" -> (known, [reasons]) now
        self._drives: dict = {}  # disk number -> core.disk_health entry
        self._dsk_sub = None     # "Health and temperature" under Drives, made on first data
        self._pins: list = []    # pinned row iids, in order (Key readings)
        self._ready = False      # rows made after _populate get their mirror at once

        # Parent-driven destruction skips the destroy() override below -
        # <Destroy> always fires, so the 2 s update loop can't outlive the page.
        self.bind("<Destroy>",
                  lambda e=None: self._stop_ev.set() if e is not None and e.widget is self else None,
                  add="+")

        self._build_action_bar()
        self._build_period_bar()
        self._build_tree()
        self._build_footer()
        self._populate()
        self._build_top()
        self._load_history()
        self._sched_update()
        self.after(_PERIOD_REFRESH_MS, self._sched_history)

    # ── ACTION BAR ────────────────────────────────────────────────────────────

    def _bar_button(self, bar, text, cmd, save_ref=None, pass_event=False):
        b = tk.Label(bar, text=text, font=(_MONO, 8, "bold"),
                     bg=_BTN_BG, fg=_BTN_FG, padx=10, pady=3,
                     cursor="hand2", relief="flat")
        b.pack(side="right", padx=(0, 6), pady=5)
        if pass_event:
            b.bind("<Button-1>", lambda e=None: cmd(e))
        else:
            b.bind("<Button-1>", lambda e=None: cmd())
        b.bind("<Enter>", lambda e=None: b.config(bg=_BTN_HOV, fg=_FG))
        b.bind("<Leave>", lambda e=None: b.config(bg=_BTN_BG, fg=_AMBER if (b is self._pause_btn and self._paused) else _BTN_FG))
        if save_ref:
            setattr(self, save_ref, b)
        return b

    def _build_action_bar(self):
        bar = tk.Frame(self, bg=_BG_BAR, height=36)
        bar.pack(fill="x")
        bar.pack_propagate(False)

        tk.Label(bar, text="DeepMonitor", font=(_MONO, 9, "bold"),
                 bg=_BG_BAR, fg=_ACCENT).pack(side="left", padx=(12, 0))
        tk.Label(bar, text="  " + _L("czujniki na żywo + historia", "live sensors + history"),
                 font=(_BODY, 8), bg=_BG_BAR, fg=_FG_DIM).pack(side="left")

        self._bar_button(bar, _L("Zapisz dane", "Save data"), self._save_menu, pass_event=True)
        self._bar_button(bar, _L("Pauza", "Pause"), self._toggle_pause, "_pause_btn")
        self._bar_button(bar, "Reset", self._reset_minmax)
        self._bar_button(bar, _L("Zwiń wszystko", "Collapse all"), self._toggle_fold_all, "_fold_btn")

    # ── TIME TRAVEL BAR ───────────────────────────────────────────────────────

    def _build_period_bar(self):
        bar = tk.Frame(self, bg="#0a0d14", height=38)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Frame(self, bg="#1a2030", height=1).pack(fill="x")

        tk.Label(bar, text=_L("MIN / MAX / ŚREDNIA", "MIN / MAX / AVERAGE"),
                 font=(_BODY, 7, "bold"), bg="#0a0d14", fg=_FG_DIM).pack(side="left", padx=(12, 8))

        for period in (_tt.PERIODS if _tt else ("today",)):
            big = period == "today"
            p = tk.Label(bar, text=_period_pill(period),
                         font=(_BODY, 9 if big else 7, "bold"),
                         padx=12 if big else 8, pady=3 if big else 2,
                         cursor="hand2", bd=0)
            p.pack(side="left", padx=(0, 6 if big else 4), pady=6)
            p.bind("<Button-1>", lambda e=None, pp=period: self._set_period(pp))
            p.bind("<Enter>", lambda e=None, w=p, pp=period: w.config(fg=_FG) if pp != self._period else None)
            p.bind("<Leave>", lambda e=None: self._paint_pills())
            self._pills[period] = p

        self._info = tk.Label(bar, text="", font=(_BODY, 7), bg="#0a0d14", fg=_FG_DIM)
        self._info.pack(side="right", padx=(0, 12))
        self._paint_pills()

    def _paint_pills(self):
        for period, p in self._pills.items():
            on = period == self._period
            try:
                p.config(bg=_ACCENT if on else _BTN_BG, fg=_FG if on else _BTN_FG)
            except Exception:
                pass

    def _set_period(self, period):
        if period == self._period:
            return
        self._period = period
        self._paint_pills()
        self._update_headings()
        self._load_history()   # an open graph follows when the history arrives

    # ── HISTORY (read in a thread; Tk only touched from _poll_hist) ──────────

    def _load_history(self):
        if not _tt:
            self._info.config(text=_L("historia niedostępna", "history not available"))
            return
        self._hist_token += 1
        token, period = self._hist_token, self._period
        self._info.config(text=_L("wczytuję historię…", "loading history…"))

        # The thread holds only the plain dict, never self: if it held the
        # widget and outlived the window, the widget would be freed on that
        # thread and Tcl aborts the whole program ("Tcl_AsyncDelete: async
        # handler deleted by the wrong thread").
        box = self._hist_box

        def _work(box=box, token=token, period=period):
            try:
                st = _tt.stats(period)
            except Exception:
                st = {}
            # warmer than usual at the same load (core/history_alert.py)
            try:
                from core.history_alert import drift
                st = dict(st or {}, drift=drift().get("findings") or [])
            except Exception:
                pass
            box[token] = st

        threading.Thread(target=_work, daemon=True, name="DeepMonitorHistory").start()
        self.after(150, self._poll_hist, token)

    def _poll_hist(self, token):
        if self._stop_ev.is_set():
            return
        if token not in self._hist_box:
            self.after(150, self._poll_hist, token)
            return
        st = self._hist_box.pop(token)
        if token != self._hist_token:
            return  # the user picked another period meanwhile
        self._hist = st or {}
        self._info.config(text=self._info_text())
        self._show_drift((st or {}).get("drift") or [])
        for iid in self._store:
            self._render(iid)
        if self._graph_iid:
            self._open_graph(self._graph_iid)   # new period or 5-minute refresh

    # ── "Warmer than usual" strip (core/history_alert.py, 2026-12-07) ───────
    def _show_drift(self, findings):
        """One amber line above the table while a part runs warmer than its
        own usual at the same load; hidden otherwise. Click: its graph."""
        self._drift = list(findings or [])
        strip = getattr(self, "_drift_strip", None)
        if not self._drift:
            if strip is not None:
                strip.pack_forget()
            return
        try:
            from core.history_alert import short
        except Exception:
            return
        if strip is None:
            strip = tk.Label(self, bg="#2a1f08", fg=_AMBER, font=(_BODY, 8, "bold"),
                             anchor="w", padx=12, pady=4, cursor="hand2")
            strip.bind("<Button-1>", lambda e=None: self._open_drift())
            self._drift_strip = strip
        lang = _lang()
        if getattr(self, "_drift_open", None) == self._drift[0].get("key"):
            self._drift_full()   # opened by a click: the history reload keeps the full sentence
        else:
            self._drift_open = None
            txt = "  ·  ".join(short(f, lang) for f in self._drift[:3])
            strip.config(text="▲ " + txt + _L("   (kliknij: wykres i powody)", "   (click: graph and causes)"),
                         wraplength=0)
        try:
            strip.pack(fill="x", before=self._tree_wrap)
        except Exception:
            strip.pack(fill="x")

    def _open_drift(self):
        """Click on the strip: the full sentence with the numbers and the
        usual causes, and the part's graph over 7 days."""
        if not getattr(self, "_drift", None):
            return
        f = self._drift[0]
        if not self._drift_full():
            return
        self._drift_open = f.get("key")
        iid = f.get("iid")
        if iid and iid in self._store:
            if self._period in ("today", "3d"):
                self._set_period("7d")
            self._open_graph(iid)

    def _drift_full(self) -> bool:
        try:
            from core.history_alert import message
            text = message(self._drift[0], _lang())
        except Exception:
            return False
        strip = getattr(self, "_drift_strip", None)
        if strip is not None:
            strip.config(text="▲ " + text, justify="left",
                         wraplength=max(300, self.winfo_width() - 40))
        return True

    def _sched_history(self):
        if self._stop_ev.is_set():
            return
        if not self._paused:
            self._load_history()
        self.after(_PERIOD_REFRESH_MS, self._sched_history)

    def _info_text(self):
        st = self._hist
        if not st:
            return _L("historia jeszcze pusta: zapisuje się co 5 min",
                      "no history yet: it is saved every 5 min")
        n = st.get("samples", 0)
        if not n:
            return _L("brak zapisów z tego okresu: min/max z tego okna",
                      "no records in this period: min/max from this window")
        first = _tt.first_day_text(st, _lang())
        txt = f"{first} · {n} {_samples_word(n)} " + _L("co 5 min", "every 5 min")
        if self._period == "all":
            txt += _L(" (do 6 mies.)", " (up to 6 months)")
        return txt

    def _hist_of(self, iid):
        """{min, max, avg, ...} of this row in the chosen period, or None."""
        if not self._hist:
            return None
        if iid.startswith("dsk") and iid.endswith("_temp"):
            m = self._dsk_mount(iid)
            return (self._hist.get("disks", {}).get(m) or {}).get("temp") if m else None
        if iid.startswith("disk_"):
            parts = iid.split("_")
            if len(parts) == 3:
                mount = f"{parts[1].upper()}:\\"
                key = "pct" if parts[2] == "pct" else "free_gb"
                return (self._hist.get("disks", {}).get(mount) or {}).get(key)
            return None
        col = _HIST_MAP.get(iid)
        return (self._hist.get("cols") or {}).get(col) if col else None

    # ── TREEVIEW ─────────────────────────────────────────────────────────────

    def _build_tree(self):
        SN = "DM.Treeview"
        st = ttk.Style()
        try:
            st.theme_use("clam")
        except Exception:
            pass

        st.configure(SN,
            background=_BG, foreground=_FG, fieldbackground=_BG,
            borderwidth=0, rowheight=22, font=(_BODY, 8),
        )
        st.configure(f"{SN}.Heading",
            background=_BG_BAR, foreground=_FG_HDR,
            font=(_BODY, 7, "bold"), relief="flat", borderwidth=0,
        )
        st.map(SN,
            background=[("selected", "#141e30"), ("!selected", _BG)],
            foreground=[("selected", _FG),       ("!selected", _FG)],
        )

        wrap = tk.Frame(self, bg=_BG)
        wrap.pack(fill="both", expand=True)
        self._tree_wrap = wrap

        self._tree = ttk.Treeview(
            wrap,
            style=SN,
            columns=("value", "min", "max", "avg"),
            show="tree headings",
            selectmode="none",
        )

        self._tree.heading("#0",    text="  " + _L("Czujnik", "Sensor"), anchor="w")
        self._tree.heading("value", text=_L("Teraz", "Now"), anchor="center")
        self._tree.column("#0",    width=220, minwidth=160, stretch=True)
        for col in ("value", "min", "max", "avg"):
            self._tree.column(col, width=92, minwidth=70, anchor="center", stretch=False)
        self._update_headings()

        # ── Category headers ──────────────────────────────────────────────────
        self._tree.tag_configure("cat",
            font=(_HDR, 9), foreground="#dde4ef",
            background=_BG_CAT)

        # ── Sub-section headers (per category type) ───────────────────────────
        for tag, (bg, fg) in [
            ("sub_temp", _SUB_TEMP),
            ("sub_util", _SUB_UTIL),
            ("sub_clk",  _SUB_CLK),
            ("sub_mem",  _SUB_MEM),
            ("sub_pwr",  _SUB_PWR),
            ("sub",      _SUB_DFLT),
        ]:
            self._tree.tag_configure(tag,
                font=(_BODY, 8, "bold"),
                foreground=fg, background=bg)

        # ── Temperature data rows (blue-night tint, heats up to red) ──────────
        self._tree.tag_configure("t_ok",   foreground=_FG,    background=_BG_TEMP_ROW)
        self._tree.tag_configure("t_warm", foreground=_AMBER, background=_BG_TEMP_WARM)
        self._tree.tag_configure("t_hot",  foreground=_RED,   background=_BG_TEMP_HOT)

        # ── Utilization data rows (indigo tint, heats up to red) ──────────────
        self._tree.tag_configure("u_ok",   foreground=_FG,    background=_BG_UTIL_ROW)
        self._tree.tag_configure("u_warm", foreground=_AMBER, background=_BG_UTIL_WARM)
        self._tree.tag_configure("u_hot",  foreground=_RED,   background=_BG_UTIL_HOT)

        # ── Generic value rows ────────────────────────────────────────────────
        self._tree.tag_configure("ok",    foreground=_FG,    background=_BG)
        self._tree.tag_configure("green", foreground=_GREEN, background=_BG)
        self._tree.tag_configure("warm",  foreground=_AMBER, background=_BG)
        self._tree.tag_configure("hot",   foreground=_RED,   background=_BG)
        self._tree.tag_configure("na",    foreground=_FG_DIM, background=_BG)
        # a reading core/sensor_sanity.py flagged: shown, greyed, never alarming
        self._tree.tag_configure("fake",  foreground="#6b7280", background="#0b0d12")

        from ui.components.slim_scroll import SlimScroll
        sb = SlimScroll(wrap, self._tree.yview, bg=_BG)
        self._tree.configure(yscrollcommand=sb.set)
        self._tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        self._tree.bind("<MouseWheel>",
            lambda e=None: self._tree.yview_scroll(-1 * (getattr(e, "delta", 0) // 120), "units"))
        self._tree.bind("<Button-1>", self._on_click)
        self._tree.bind("<Button-3>", self._on_menu)

    def _update_headings(self):
        short = _period_short(self._period)
        try:
            self._tree.heading("min", text=f"Min · {short}", anchor="center")
            self._tree.heading("max", text=f"Max · {short}", anchor="center")
            self._tree.heading("avg", text=_L("Średnia", "Average"), anchor="center")
        except Exception:
            pass

    def _build_footer(self):
        foot = tk.Frame(self, bg=_BG_BAR, height=24)
        foot.pack(fill="x", side="bottom")
        foot.pack_propagate(False)
        self._footer = foot
        hint = _L("Kliknij odczyt: wykres · kliknij sekcję: zwiń · prawy przycisk: przypnij, zapytaj hck_GPT",
                  "Click a reading: graph · click a section: fold · right click: pin, ask hck_GPT")
        tk.Label(foot, text=hint, font=(_BODY, 7), bg=_BG_BAR,
                 fg=_FG_DIM).pack(side="left", padx=12)

    # ── INSERT HELPERS ────────────────────────────────────────────────────────

    def _cat(self, iid):
        if iid == TOP:
            kind, pl, en = "star", "Najważniejsze", "Key readings"
        else:
            kind, pl, en, _qpl, _qen = _CATS[iid]
        img = None
        try:
            from ui.components.part_icons import icon
            img = icon(kind, 16, master=self)
        except Exception:
            img = None
        ask = "hck_GPT ›" if self._app is not None and iid != TOP else ""
        kw = {"image": img} if img else {}
        if img:
            self._images.append(img)
        return self._tree.insert("", "end", iid=iid,
            text=f"  {_L(pl, en)}", values=("", "", "", ask),
            open=True, tags=("cat",), **kw)

    def _sub(self, parent, label, stype=""):
        """Sub-section header. stype: 'temp' | 'util' | 'clk' | 'mem' | 'pwr' | ''"""
        tag = {"temp": "sub_temp", "util": "sub_util", "clk": "sub_clk",
               "mem": "sub_mem", "pwr": "sub_pwr"}.get(stype, "sub")
        return self._tree.insert(parent, "end",
            text=f"  {label}", values=("", "", "", ""),
            open=True, tags=(tag,))

    def _row(self, parent, iid, label, dtype, depth=2):
        indent = "  " * depth
        self._tree.insert(parent, "end",
            iid=iid, text=f"{indent}{label}",
            values=("…", "…", "…", ""),
            tags=("na",))
        self._store[iid] = {"current": None, "min": None, "max": None, "type": dtype,
                            "label": f"{indent}{label}", "fake": False}
        if self._ready and iid in self._pins:
            self._add_mirror(iid)   # a pinned board sensor that appeared later
            self._top_placeholder()

    # ── KEY READINGS (pinned rows mirrored at the top) ────────────────────────

    def _resolve_default_pins(self):
        pins = []
        for p in DEFAULT_PINS:
            if p == "disk:fullest":
                best, best_pct = None, -1.0
                for iid in self._store:
                    if iid.startswith("disk_") and iid.endswith("_pct"):
                        mount = iid.split("_")[1].upper() + ":\\"
                        try:
                            pct = psutil.disk_usage(mount).percent if psutil else 0.0
                        except Exception:
                            pct = 0.0
                        if pct > best_pct:
                            best, best_pct = iid, pct
                if best:
                    pins.append(best)
            elif p in self._store:
                pins.append(p)
        return pins

    def _build_top(self):
        saved = load_pins()
        self._pins = saved if saved is not None else self._resolve_default_pins()
        for iid in self._pins:
            if iid in self._store:
                self._add_mirror(iid)
        self._top_placeholder()
        self._ready = True

    def _top_placeholder(self):
        has = any(c != "top_empty" for c in self._tree.get_children(TOP))
        if has and self._tree.exists("top_empty"):
            self._tree.delete("top_empty")
        elif not has and not self._tree.exists("top_empty"):
            self._tree.insert(TOP, "end", iid="top_empty", values=("", "", "", ""), tags=("na",),
                              text="    " + _L("Prawy przycisk na odczycie: Przypnij do Najważniejszych",
                                             "Right click a reading: Pin to Key readings"))

    def _top_label(self, iid):
        name = _top_name(iid)
        if name:
            return name
        label = " ".join(str(self._store.get(iid, {}).get("label", iid)).split())
        parts = []
        cat = self._component_of(iid)
        if _short_part(cat):
            parts.append(_short_part(cat))
        parent = self._tree.parent(iid)
        if parent and parent not in _CATS and parent != "cpu_cores":
            parts.append(" ".join(str(self._tree.item(parent, "text")).split()))
        parts.append(label)
        return " · ".join(parts)

    def _add_mirror(self, iid):
        m = MIRROR + iid
        if self._tree.exists(m) or iid not in self._store:
            return
        self._tree.insert(TOP, "end", iid=m, text="    " + self._top_label(iid),
                          values=("…", "…", "…", ""), tags=("na",))
        self._sync_mirror(iid)

    def _sync_mirror(self, iid):
        """Copy the original row's values, colour and note onto its mirror."""
        m = MIRROR + iid
        try:
            if not self._tree.exists(m):
                return
            store = self._store[iid]
            text = str(self._tree.item(iid, "text"))
            note = text[len(store["label"]):] if text.startswith(store["label"]) else ""
            self._tree.item(m, text="    " + self._top_label(iid) + note,
                            values=self._tree.item(iid, "values"),
                            tags=self._tree.item(iid, "tags"))
        except Exception:
            pass

    @staticmethod
    def _orig(iid):
        return iid[len(MIRROR):] if iid and iid.startswith(MIRROR) else iid

    def is_pinned(self, iid):
        return self._orig(iid) in self._pins

    def pin(self, iid):
        iid = self._orig(iid)
        if iid not in self._store or iid in self._pins:
            return
        self._pins.append(iid)
        self._add_mirror(iid)
        self._top_placeholder()
        self._tree.item(TOP, open=True)
        save_pins(self._pins)

    def unpin(self, iid):
        iid = self._orig(iid)
        if iid not in self._pins:
            return
        self._pins.remove(iid)
        if self._tree.exists(MIRROR + iid):
            self._tree.delete(MIRROR + iid)
        self._top_placeholder()
        save_pins(self._pins)

    # ── POPULATE TREE ─────────────────────────────────────────────────────────

    def _populate(self):
        # ── Key readings: first, filled by _build_top() once every row exists
        self._cat(TOP)

        # ── CPU ──────────────────────────────────────────────────────────────
        cpu = self._cat("cat_cpu")

        t_sub = self._sub(cpu, _L("Temperatury", "Temperatures"), "temp")
        self._row(t_sub, "cpu_t_pkg", _L("Pakiet", "Package"), "temp")
        n_log = (psutil.cpu_count(logical=True) if psutil else 0) or 0
        if psutil and hasattr(psutil, "sensors_temperatures"):
            self._row(t_sub, "cpu_t_core_max", _L("Rdzeń (max)", "Core (Max)"), "temp")
        # per-core temperatures come only from psutil.sensors_temperatures,
        # which Windows does not have: rows that stayed "..." forever
        if psutil and hasattr(psutil, "sensors_temperatures"):
            for i in range(n_log):
                self._row(t_sub, f"cpu_t_c{i}", f"{_L('Rdzeń', 'Core')} #{i}", "temp")

        u_sub = self._sub(cpu, _L("Obciążenie", "Utilization"), "util")
        self._row(u_sub, "cpu_util", _L("Procesor", "Processor"), "util")
        # every logical core (was the first 8: an i5-12400F has 12), folded
        # by default so twelve rows do not push the rest off the screen
        if n_log:
            cores = self._tree.insert(u_sub, "end", iid="cpu_cores",
                text=f"  {_L('Rdzenie', 'Cores')} ({n_log})", values=("", "", "", ""),
                open=False, tags=("sub",))
            for i in range(n_log):
                self._row(cores, f"cpu_u_c{i}", f"{_L('Rdzeń', 'Core')} #{i}", "util")

        c_sub = self._sub(cpu, _L("Zegary", "Clocks"), "clk")
        self._row(c_sub, "cpu_clk_cur",  _L("Bieżący", "Current"),    "mhz")
        self._row(c_sub, "cpu_clk_base", _L("Bazowy", "Base speed"), "mhz")
        self._row(c_sub, "cpu_thr", _L("Co ogranicza zegar", "Clock limited by"), "thr")

        p_sub = self._sub(cpu, _L("Moc i napięcie", "Power and voltage"), "pwr")
        self._row(p_sub, "cpu_pw",    _L("Pobór mocy", "Power draw"), "watt")
        self._row(p_sub, "cpu_vcore", "Vcore", "volt")

        # ── GPU ──────────────────────────────────────────────────────────────
        gpu = self._cat("cat_gpu")

        gt_sub = self._sub(gpu, _L("Temperatury", "Temperatures"), "temp")
        self._row(gt_sub, "gpu_t_core", _L("Rdzeń", "Core"), "temp")

        gu_sub = self._sub(gpu, _L("Obciążenie", "Utilization"), "util")
        self._row(gu_sub, "gpu_util",    _L("Obciążenie GPU", "GPU Load"), "util")
        self._row(gu_sub, "gpu_mem_pct", _L("Zajętość VRAM", "VRAM usage"), "util")

        gm_sub = self._sub(gpu, _L("Pamięć VRAM", "VRAM"), "mem")
        self._row(gm_sub, "gpu_mem_used",  _L("Użyta", "Used"),  "mb")
        self._row(gm_sub, "gpu_mem_total", _L("Razem", "Total"), "mb")

        gc_sub = self._sub(gpu, _L("Zegar", "Clock"), "clk")
        self._row(gc_sub, "gpu_clk", _L("Rdzeń", "Core"), "mhz")
        self._row(gc_sub, "gpu_thr", _L("Co ogranicza zegar", "Clock limited by"), "thr")

        gp_sub = self._sub(gpu, _L("Moc", "Power"), "pwr")
        self._row(gp_sub, "gpu_pw", _L("Pobór mocy", "Power draw"), "watt")

        gf_sub = self._sub(gpu, _L("Chłodzenie", "Cooling"), "clk")
        self._row(gf_sub, "gpu_fan", _L("Wentylator", "Fan"), "pct")

        # ── Motherboard (2026-11-21): rails, every board temperature, fans;
        # rows for temperatures and fans appear as the sensors report them
        mb = self._cat("cat_mb")
        self._mb_t = self._sub(mb, _L("Temperatury", "Temperatures"), "temp")
        self._mb_v = self._sub(mb, _L("Napięcia", "Voltages"), "clk")
        self._row(self._mb_v, "mb_volt_12v", "+12V", "volt")
        self._row(self._mb_v, "mb_volt_5v", "+5V", "volt")
        self._row(self._mb_v, "mb_volt_33v", "+3.3V", "volt")
        self._mb_f = self._sub(mb, _L("Wentylatory", "Fans"), "clk")
        self._tree.insert(mb, 0, iid="mb_none", values=("", "", "", ""), tags=("na",),
                          text="  " + _L("Brak czujników płyty (wymaga LibreHardwareMonitor)",
                                             "No board sensors (needs LibreHardwareMonitor)"))

        # ── RAM ──────────────────────────────────────────────────────────────
        mem = self._cat("cat_mem")
        self._row(mem, "ram_pct",   _L("Zajętość", "Load"),         "util", depth=1)
        self._row(mem, "ram_used",  _L("Użyta", "Used"),            "gb",   depth=1)
        self._row(mem, "ram_avail", _L("Dostępna", "Available"),    "gb",   depth=1)
        self._row(mem, "ram_total", _L("Razem", "Total"),           "gb",   depth=1)
        self._row(mem, "swap_pct",  _L("Plik wymiany: zajętość", "Swap load"), "pct", depth=1)
        self._row(mem, "swap_used", _L("Plik wymiany: użyty", "Swap used"),    "gb",  depth=1)

        # ── Storage ──────────────────────────────────────────────────────────
        disk = self._cat("cat_disk")
        used_l, free_l = _L("zajęte", "Used"), _L("wolne", "Free")
        drives = []
        if psutil:
            try:
                for p in psutil.disk_partitions():
                    if not p.fstype:
                        continue
                    drives.append(p.device[:2] if len(p.device) >= 2 else p.device)
            except Exception:
                drives = []
        for dr in drives or ["C:"]:
            k = dr.replace(":", "").replace("\\", "").lower()
            self._row(disk, f"disk_{k}_pct",  f"{dr}  {used_l}", "disk", depth=1)
            self._row(disk, f"disk_{k}_free", f"{dr}  {free_l}", "gb",   depth=1)

    # ── CLICK, FOLD, ASK ──────────────────────────────────────────────────────

    def _on_click(self, e=None):
        if e is None:
            return None
        iid = self._orig(self._tree.identify_row(e.y))
        if not iid:
            return None
        tags = self._tree.item(iid, "tags") or ()
        if ("cat" in tags and iid != TOP and self._tree.identify_column(e.x) == "#4"
                and self._app is not None):
            self._ask_component(iid)
            return "break"
        if "cat" in tags or any(str(t).startswith("sub") for t in tags):
            self._tree.item(iid, open=not self._tree.item(iid, "open"))
            return "break"
        if iid in self._store and iid != "mb_none":
            self._open_graph(iid)
        return None

    # ── PERIOD GRAPH (history read in a thread; Tk only in _poll_graph) ──────

    def _graph_key(self, iid):
        """What core.time_travel.series() reads for this row, or None."""
        if iid.startswith("dsk") and iid.endswith("_temp"):
            m = self._dsk_mount(iid)
            return ("disk", m, "temp") if m else None
        if iid.startswith("disk_"):
            parts = iid.split("_")
            if len(parts) == 3:
                return ("disk", f"{parts[1].upper()}:\\", "pct" if parts[2] == "pct" else "free_gb")
            return None
        return _HIST_MAP.get(iid)

    def _graph_title(self, iid):
        label = " ".join(str(self._store.get(iid, {}).get("label", iid)).split())
        cat = self._component_of(iid)
        part = _L(_CATS[cat][1], _CATS[cat][2]) if cat else ""
        return f"{part}: {label} · {_period_pill(self._period)}" if part else label

    def _open_graph(self, iid):
        if self._graph is None:
            try:
                from ui.components.period_graph import PeriodGraph
            except Exception:
                return
            self._graph = PeriodGraph(self, on_close=self._close_graph)
            tk.Frame(self._graph, bg="#1a2030", height=1).place(x=0, y=0, relwidth=1)
            if self._footer is not None:
                self._graph.pack(side="bottom", fill="x", after=self._footer)
            else:
                self._graph.pack(side="bottom", fill="x")
        self._graph_iid = iid
        kind = self._store.get(iid, {}).get("type")
        if kind in ("thr", "dstate"):
            try:
                msg = self._thr_message(iid) if kind == "thr" else self._dstate_message(iid)
                self._graph.message(self._graph_title(iid), msg)
            except Exception:
                pass
            return
        key = self._graph_key(iid)
        if key is None or not _tt:
            self._graph.message(self._graph_title(iid), _L(
                "Ten odczyt nie trafia do historii. Co 5 minut zapisują się: temperatury, obciążenie, "
                "taktowanie, moc, napięcia, RAM i dyski.",
                "This reading is not stored in the history. Every 5 minutes PC Workman saves "
                "temperatures, load, clock, power, voltages, RAM and drives."))
            return
        self._graph.message(self._graph_title(iid), _L("wczytuję…", "loading…"))
        self._graph_token += 1
        token, period, box = self._graph_token, self._period, self._graph_box

        def _work(box=box, token=token, period=period, key=key):
            try:
                data = _tt.series(key, period)
            except Exception:
                data = {}
            box[token] = data

        threading.Thread(target=_work, daemon=True, name="DeepMonitorGraph").start()
        self.after(120, self._poll_graph, token, iid)

    def _poll_graph(self, token, iid):
        if self._stop_ev.is_set() or self._graph is None:
            return
        if token not in self._graph_box:
            self.after(120, self._poll_graph, token, iid)
            return
        data = self._graph_box.pop(token)
        if token != self._graph_token:
            return
        store = self._store.get(iid) or {}
        if not data:
            self._graph.message(self._graph_title(iid), _L(
                "Brak zapisów tego czujnika w tym okresie. Wybierz dłuższy okres albo WSZYSTKO.",
                "No records of this sensor in this period. Pick a longer one or ALL."))
            return
        fmt = _FMTS.get(store.get("type"), _FMTS["pct"])[0]
        h = self._hist_of(iid)
        n = data.get("n", 0)
        self._graph.show(self._graph_title(iid), data, fmt,
                         avg=h.get("avg") if h else None, live=store.get("current"),
                         info=f"{n} {_samples_word(n)} " + (
                             _L("co 5 min · pas = min-max ze skokami co 2 s", "every 5 min · band = min-max with 2 s spikes")
                             if (self._hist or {}).get("peak_rows") else
                             _L("co 5 min · pas = min-max", "every 5 min · band = min-max")))

    def _close_graph(self):
        if self._graph is not None:
            try:
                self._graph.destroy()
            except Exception:
                pass
        self._graph = None
        self._graph_iid = None

    def _toggle_fold_all(self):
        tops = self._tree.get_children("")
        any_open = any(self._tree.item(i, "open") for i in tops)
        for i in tops:
            self._tree.item(i, open=not any_open)
        if self._fold_btn is not None:
            self._fold_btn.config(text=_L("Rozwiń wszystko", "Expand all") if any_open
                                  else _L("Zwiń wszystko", "Collapse all"))

    def _component_of(self, iid):
        iid = self._orig(iid)
        while iid and iid not in _CATS:
            iid = self._tree.parent(iid)
        return iid or None

    def _ask(self, q):
        try:
            from ui.components.ask_gpt import ask
            ask(self._app, q[0], q[1])
        except Exception:
            pass

    def _ask_component(self, cat_iid):
        self._ask(ask_texts(self._period, component=cat_iid))

    def _menu_items(self, iid):
        """[(label, fn)] for the right-click menu of a row."""
        items = []
        iid = self._orig(iid)
        if not iid or iid not in self._store and iid not in _CATS:
            return items
        pin_item = None
        if iid in self._store and iid != "mb_none":
            if iid in self._pins:
                pin_item = (_L("Odepnij z Najważniejszych", "Unpin from Key readings"),
                            lambda i=iid: self.unpin(i))
            else:
                pin_item = (_L("Przypnij do Najważniejszych", "Pin to Key readings"),
                            lambda i=iid: self.pin(i))
        if iid in self._store and self._graph_key(iid) is not None:
            items.append((_L(f"Pokaż wykres: {_period_short(self._period)}",
                             f"Show graph: {_period_short(self._period)}"),
                          lambda i=iid: self._open_graph(i)))
        if self._app is None:
            return items + ([pin_item] if pin_item else [])
        cat = self._component_of(iid)
        if iid.startswith("disk_") and iid.endswith("_pct"):
            drive = iid.split("_")[1].upper() + ":"
            items.append((_L(f"Zapytaj hck_GPT: dysk {drive}, {_period_short(self._period)}",
                             f"Ask hck_GPT: drive {drive}, {_period_short(self._period)}"),
                          lambda d=drive: self._ask(ask_texts(self._period, disk=d))))
        col = _HIST_MAP.get(iid)
        if col and _tt:
            n_pl, n_en = _tt.NAMES.get(col, (col, col))
            items.append((_L(f"Zapytaj hck_GPT: {n_pl}, {_period_short(self._period)}",
                             f"Ask hck_GPT: {n_en}, {_period_short(self._period)}"),
                          lambda c=col: self._ask(ask_texts(self._period, column=c))))
        if cat:
            _k, pl, en, _a, _b = _CATS[cat]
            items.append((_L(f"Zapytaj hck_GPT o stan: {pl}", f"Ask hck_GPT how it is doing: {en}"),
                          lambda c=cat: self._ask_component(c)))
        return items + ([pin_item] if pin_item else [])

    def _on_menu(self, e=None):
        if e is None:
            return None
        iid = self._tree.identify_row(e.y)
        items = self._menu_items(iid)
        if items:
            try:
                from ui.components.ask_gpt import choice_menu
                choice_menu(e, items)
            except Exception:
                pass
        return "break"

    # ── UPDATE SCHEDULER ─────────────────────────────────────────────────────

    def _sched_update(self):
        if self._stop_ev.is_set():
            return
        if not self._paused:
            try:
                self._fetch_all()
            except Exception:
                pass
        self.after(2000, self._sched_update)

    def _fetch_all(self):
        self._upd_cpu()
        self._upd_gpu()
        self._upd_throttle()
        self._upd_drives()
        self._upd_board()
        self._upd_memory()
        self._upd_storage()

    # ── SENSOR READS ──────────────────────────────────────────────────────────

    def _upd_cpu(self):
        # Package temp via hardware_sensors
        try:
            if get_cpu_temp:
                t = get_cpu_temp()
                if t is not None:
                    self._set("cpu_t_pkg", float(t), "temp")
        except Exception:
            pass

        # Per-core temps via psutil (Windows: requires LibreHardwareMonitor or WMI)
        try:
            if psutil and hasattr(psutil, "sensors_temperatures"):
                all_t = psutil.sensors_temperatures() or {}
                entries = (all_t.get("coretemp")
                           or all_t.get("cpu_thermal")
                           or all_t.get("k10temp") or [])
                pkg_val    = None
                core_max   = None
                cores_only = []
                for e in entries:
                    lbl = (e.label or "").lower()
                    if "package" in lbl or "tdie" in lbl:
                        pkg_val = e.current
                    if "core" in lbl:
                        cores_only.append(e)
                        core_max = max(core_max, e.current) if core_max else e.current
                if pkg_val is not None:
                    self._set("cpu_t_pkg",      pkg_val,  "temp")
                if core_max is not None:
                    self._set("cpu_t_core_max", core_max, "temp")
                for i, e in enumerate(cores_only):
                    k = f"cpu_t_c{i}"
                    if k in self._store:
                        self._set(k, e.current, "temp")
        except Exception:
            pass

        # Utilization
        try:
            if psutil:
                # own measuring window (utils.cpu_sampler): psutil's shared one
                # was reset by the collector and showed 0.0 % here (2026-11-21)
                from utils.cpu_sampler import percent as _cpu_pct
                self._set("cpu_util", _cpu_pct("deepmonitor"), "util")
                for i, pct in enumerate(_cpu_pct("deepmonitor", percpu=True) or []):
                    k = f"cpu_u_c{i}"
                    if k in self._store:
                        self._set(k, float(pct), "util")
        except Exception:
            pass

        # Clocks. psutil reports the BASE clock on Windows ("2500 MHz" on an
        # i5-12400F running at 4400); the collector measures the real one, so
        # "Current" takes it from there when it is fresh (2026-11-21)
        try:
            if psutil:
                freq = psutil.cpu_freq()
                real = None
                try:
                    from hck_gpt.data import live_sensors as _ls
                    if _ls.is_fresh(10.0):
                        real = _ls.get("cpu_mhz")
                except Exception:
                    real = None
                if real and real > 0:
                    self._set("cpu_clk_cur", float(real), "mhz")
                elif freq:
                    self._set("cpu_clk_cur", freq.current, "mhz")
                if freq:
                    base = freq.min if freq.min and freq.min > 0 else freq.max
                    if base:
                        self._set("cpu_clk_base", base, "mhz")
        except Exception:
            pass

    def _upd_gpu(self):
        try:
            if get_gpu_temp:
                t = get_gpu_temp()
                if t is not None:
                    self._set("gpu_t_core", float(t), "temp")
        except Exception:
            pass
        try:
            if get_gpu_usage:
                u = get_gpu_usage()
                if u is not None:
                    self._set("gpu_util", float(u), "util")
        except Exception:
            pass
        # VRAM via the collector's shared fetcher (cached ~1.5 s) - no extra
        # nvidia-smi subprocess per refresh; ONE-producer rule.
        try:
            from core.live_collector import fetch_gpu_smi
            smi = fetch_gpu_smi()
            if smi.get("ok"):
                used_mb  = float(smi.get("mem_used", -1))
                total_mb = float(smi.get("mem_total", -1))
                if used_mb >= 0 and total_mb > 0:
                    self._set("gpu_mem_used",  used_mb,  "mb")
                    self._set("gpu_mem_total", total_mb, "mb")
                    self._set("gpu_mem_pct",
                              used_mb / total_mb * 100.0, "util")
        except Exception:
            pass

    # ── Why a clock is held back (core/throttle.py, 2026-12-07) ─────────────
    def _upd_throttle(self):
        try:
            from hck_gpt.data.live_sensors import snapshot
            ls = snapshot()
        except Exception:
            return
        clk = ls.get("gpu_clk_gr", -1.0)
        if isinstance(clk, (int, float)) and clk > 0:
            self._set("gpu_clk", float(clk), "mhz")
        cpu_known = (ls.get("cpu_limit_pct") or -1.0) >= 0
        self._thr["cpu_thr"] = (cpu_known, list(ls.get("cpu_limit") or []))
        self._thr["gpu_thr"] = (bool(ls.get("gpu_limit_known")), list(ls.get("gpu_limit") or []))
        for iid in ("cpu_thr", "gpu_thr"):
            self._render(iid)

    def _thr_period(self, iid):
        """{reason: {"secs", "last_ts"}} of this part in the chosen period."""
        part = iid[:3] + "_"
        lim = (self._hist or {}).get("limits") or {}
        return {k[len(part):]: v for k, v in lim.items() if k.startswith(part)}

    def _render_thr(self, iid):
        store = self._store[iid]
        known, reasons = self._thr.get(iid, (False, []))
        try:
            from core import throttle as thr
        except Exception:
            return
        now = thr.now_text(reasons, _lang()) if known else "—"
        tag = ("warm" if reasons else "green") if known else "na"
        per = self._thr_period(iid)
        secs = sum(v["secs"] for v in per.values())
        note = ""
        if secs:
            note = f"  ·  {_period_short(self._period)}: {thr.duration_text(secs, _lang())}"
        try:
            self._tree.item(iid, text=store["label"] + note, values=(now, "", "", ""), tags=(tag,))
        except Exception:
            pass
        self._sync_mirror(iid)

    def _thr_message(self, iid):
        from core import throttle as thr
        lang = _lang()
        part = iid[:3]
        known, reasons = self._thr.get(iid, (False, []))
        lines = []
        if not known:
            lines.append(_L("Teraz: brak odczytu (dla GPU potrzebna karta NVIDIA).",
                            "Now: no reading (the GPU needs an NVIDIA card)."))
        else:
            lines.append(_L("Teraz: ", "Now: ") + thr.now_text(reasons, lang) + ".")
        per = self._thr_period(iid)
        if per:
            items = sorted(per.items(), key=lambda kv: -kv[1]["secs"])
            lines.append(_L(f"W okresie {_period_short(self._period)}: ",
                            f"Over {_period_short(self._period)}: ") + "; ".join(
                f"{thr.label(r, lang)} {thr.duration_text(v['secs'], lang)}"
                f" ({_L('ostatnio', 'last')} {_tt.when_text(v['last_ts'], lang) if _tt else ''})"
                for r, v in items) + ".")
        elif (self._hist or {}).get("peak_rows"):
            lines.append(_L("W tym okresie nic nie ograniczało zegara pod obciążeniem.",
                            "Nothing held the clock back under load in this period."))
        else:
            lines.append(_L("Historia ograniczeń zbiera się od tej wersji, co 2 s, gdy PC Workman działa.",
                            "The history of limits is collected from this version on, every 2 s while PC Workman runs."))
        adv = thr.advice(part, reasons or [r for r, _v in sorted(per.items(), key=lambda kv: -kv[1]["secs"])][:1], lang)
        if adv:
            lines.append(adv)
        return "\n".join(lines)

    def _upd_memory(self):
        try:
            if not psutil:
                return
            vm  = psutil.virtual_memory()
            gb  = 1024 ** 3
            self._set("ram_pct",   vm.percent,           "util")
            self._set("ram_used",  vm.used      / gb,    "gb")
            self._set("ram_avail", vm.available / gb,    "gb")
            self._set("ram_total", vm.total     / gb,    "gb")
            sw = psutil.swap_memory()
            self._set("swap_pct",  sw.percent,           "pct")
            self._set("swap_used", sw.used      / gb,    "gb")
        except Exception:
            pass

    # ── Drive health and temperature (core/disk_health.py, 2026-12-07) ──────
    def _upd_drives(self):
        try:
            from hck_gpt.data.live_sensors import snapshot
            drives = snapshot().get("drives") or []
        except Exception:
            return
        for d in drives:
            num = d.get("num", -1)
            if num is None or num < 0:
                continue
            if self._dsk_sub is None:
                # first in Drives: a drive's state matters more than its free space
                self._dsk_sub = self._sub("cat_disk", _L("Stan i temperatura", "Health and temperature"), "temp")
                self._tree.move(self._dsk_sub, "cat_disk", 0)
            self._drives[num] = d
            lets = ", ".join(d.get("letters") or [])
            name = str(d.get("name") or f"Disk {num}") + (f" ({lets})" if lets else "")
            self._ensure(self._dsk_sub, f"dsk{num}", name, "dstate")
            self._render(f"dsk{num}")
            if d.get("temp") is not None:
                self._ensure(self._dsk_sub, f"dsk{num}_temp",
                             f"{d.get('letters', ['?'])[0] if d.get('letters') else num}  "
                             + _L("temperatura", "temperature"), "temp")
                self._set(f"dsk{num}_temp", float(d["temp"]), "temp")

    def _dsk_mount(self, iid):
        """The mount ("C:" plus a backslash) of a dsk<N>_temp row: the drive's first letter, where the
        history keeps its temperature."""
        try:
            num = int(iid[3:].split("_")[0])
        except ValueError:
            return None
        lets = (self._drives.get(num) or {}).get("letters") or []
        return lets[0].upper() + "\\" if lets else None

    def _render_dstate(self, iid):
        store = self._store[iid]
        try:
            from core import disk_health as dh
            d = self._drives.get(int(iid[3:])) or {}
        except Exception:
            return
        lvl = d.get("level", "unknown")
        bits = []
        if d.get("used_pct") is not None:
            bits.append(_L(f"zużycie {d['used_pct']}%", f"{d['used_pct']}% worn"))
        if d.get("power_on_h") is not None:
            bits.append(f"{int(d['power_on_h'])} h")
        note = ("  ·  " + " · ".join(bits)) if bits else ""
        tag = {"ok": "green", "warn": "warm", "bad": "hot"}.get(lvl, "na")
        try:
            self._tree.item(iid, text=store["label"] + note,
                            values=(dh.state_text(lvl, _lang()), "", "", ""), tags=(tag,))
        except Exception:
            pass
        self._sync_mirror(iid)

    def _dstate_message(self, iid):
        from core import disk_health as dh
        lang = _lang()
        d = self._drives.get(int(iid[3:])) or {}
        lines = [_L("Stan: ", "State: ") + dh.state_text(d.get("level", "unknown"), lang) + "."]
        lines += [dh.reason_text(r, d, lang) for r in d.get("reasons") or []]
        lines.append(" · ".join(dh.detail_lines(d, lang)))
        return "\n".join(x for x in lines if x)

    def _upd_storage(self):
        try:
            if not psutil:
                return
            gb = 1024 ** 3
            for p in psutil.disk_partitions():
                if not p.fstype:
                    continue
                dr = p.device[:2] if len(p.device) >= 2 else p.device
                k  = dr.replace(":", "").replace("\\", "").lower()
                try:
                    u = psutil.disk_usage(p.mountpoint)
                    self._set(f"disk_{k}_pct",  u.percent, "disk")
                    self._set(f"disk_{k}_free", u.free / gb, "gb")
                except Exception:
                    pass
        except Exception:
            pass

    # ── Board, Vcore, GPU fan, power; false sensors marked (2026-11-21) ───────
    def _ensure(self, parent, iid, label, dtype):
        if iid not in self._store:
            self._row(parent, iid, label, dtype)

    def _val(self, iid, v, dtype, reason=None):
        """Show one reading. A reason from core/sensor_sanity.py either
        marks the row as a false sensor (value greyed, min/max untouched)
        or adds a note (GPU fan quiet mode)."""
        store = self._store.get(iid)
        if store is None or v is None:
            return
        try:
            v = float(v)
        except (TypeError, ValueError):
            return
        if v < 0:
            return
        try:
            from core.sensor_sanity import reason_text
            note = reason_text(reason, _lang(), short=True) if reason else ""
        except Exception:
            note = ""
        if reason in ("impossible", "jumps", "stuck"):
            fmt_fn = _FMTS.get(dtype, _FMTS["pct"])[0]
            store["current"] = None
            store["fake"] = True
            try:
                self._tree.item(iid, text=f"{store['label']}  ·  {note}",
                                values=(fmt_fn(v) + "  ✗", "—", "—", "—"), tags=("fake",))
            except Exception:
                pass
            self._sync_mirror(iid)
            return
        self._set(iid, v, dtype)
        try:
            self._tree.item(iid, text=f"{store['label']}  ·  {note}" if note else store["label"])
            if reason == "stopped_hot":
                self._tree.item(iid, tags=("hot",))
        except Exception:
            pass
        self._sync_mirror(iid)

    @staticmethod
    def _slug(name):
        return "".join(c if c.isalnum() else "_" for c in str(name).lower())[:40]

    def _upd_board(self):
        try:
            from hck_gpt.data import live_sensors as ls
            snap = ls.snapshot()
            if not ls.is_fresh(15.0):
                return
        except Exception:
            return
        flags = snap.get("sensor_flags") or {}
        raw = snap.get("mb_raw") or {}

        def _raw(k):
            return raw.get(k, snap.get(k, -1.0))

        # power draw: 0 W is "no reading", not a value
        for iid, key in (("cpu_pw", "cpu_power"), ("gpu_pw", "gpu_power")):
            w = snap.get(key, -1)
            if isinstance(w, (int, float)) and w > 0:
                self._val(iid, w, "watt", flags.get(key))

        self._val("cpu_vcore", _raw("mb_volt_vcore"), "volt", flags.get("mb_volt_vcore"))
        try:
            from core.sensor_sanity import gpu_fan_state
            st = gpu_fan_state(snap.get("gpu_fan_pct", -1), snap.get("gpu_load", -1),
                               snap.get("gpu_temp", -1))
        except Exception:
            st = None
        self._val("gpu_fan", snap.get("gpu_fan_pct", -1), "pct", st)

        if snap.get("mb_source") and self._tree.exists("mb_none"):
            self._tree.delete("mb_none")
        temps = snap.get("mb_temps") or []
        if temps:
            seen = set()
            for t in temps:
                iid = "mbt_" + self._slug(t.get("name"))
                if iid in seen:
                    continue
                seen.add(iid)
                self._ensure(self._mb_t, iid, t.get("name", "Temperature"), "temp")
                self._val(iid, t.get("c"), "temp", t.get("flag"))
        else:
            for key, label in (("mb_temp_sys", _L("System", "System")), ("mb_temp_vrm", "VRM")):
                v = _raw(key)
                if v is not None and v >= 0:
                    self._ensure(self._mb_t, key, label, "temp")
                    self._val(key, v, "temp", flags.get(key))
        for key in ("mb_volt_12v", "mb_volt_5v", "mb_volt_33v"):
            self._val(key, _raw(key), "volt", flags.get(key))
        try:
            from core.sensor_sanity import FAN_MAX_RPM
        except Exception:
            FAN_MAX_RPM = 15000
        for f in snap.get("fans") or []:
            iid = "fan_" + self._slug(f.get("name"))
            self._ensure(self._mb_f, iid, f.get("name", "Fan"), "rpm")
            rpm = f.get("rpm", -1)
            self._val(iid, rpm, "rpm", "impossible" if (rpm or 0) > FAN_MAX_RPM else None)

    # ── CORE SET / RENDER ─────────────────────────────────────────────────────

    def _set(self, iid: str, raw: float, dtype: str):
        store = self._store.get(iid)
        if store is None:
            return
        store["type"] = dtype
        store["current"] = raw
        store["fake"] = False
        if store["min"] is None or raw < store["min"]:
            store["min"] = raw
        if store["max"] is None or raw > store["max"]:
            store["max"] = raw
        self._render(iid)

    def _row_values(self, iid):
        """(now, min, max, avg, tag) of a row: the period's history with the
        window's own extremes folded in."""
        store = self._store[iid]
        fmt_fn, tag_fn = _FMTS.get(store["type"], _FMTS["pct"])
        h = self._hist_of(iid)
        if _tt:
            lo, hi = _tt.merge_live(h, store["min"], store["max"])
        else:
            lo, hi = store["min"], store["max"]
        cur = store["current"]
        now = fmt_fn(cur) if cur is not None else ("—" if h else "…")
        return (now,
                fmt_fn(lo) if lo is not None else ("…" if cur is None and not h else "—"),
                fmt_fn(hi) if hi is not None else ("…" if cur is None and not h else "—"),
                fmt_fn(h["avg"]) if h and h.get("avg") is not None else "—",
                tag_fn(cur) if cur is not None else "na")

    def _render(self, iid):
        store = self._store.get(iid)
        if store is None or store.get("fake"):
            return
        if store["type"] == "thr":
            self._render_thr(iid)
            return
        if store["type"] == "dstate":
            self._render_dstate(iid)
            return
        now, lo, hi, avg, tag = self._row_values(iid)
        try:
            self._tree.item(iid, values=(now, lo, hi, avg), tags=(tag,))
        except Exception:
            pass
        self._sync_mirror(iid)

    # ── BUTTON ACTIONS ────────────────────────────────────────────────────────

    def _toggle_pause(self):
        self._paused = not self._paused
        if self._pause_btn:
            if self._paused:
                self._pause_btn.config(text=_L("Wznów", "Resume"), fg=_AMBER, bg=_BTN_HOV)
            else:
                self._pause_btn.config(text=_L("Pauza", "Pause"), fg=_BTN_FG, bg=_BTN_BG)

    def _reset_minmax(self):
        """Forget the extremes seen since the window opened; the period's
        history stays (it is the record, not this window's memory)."""
        for s in self._store.values():
            s["min"] = None
            s["max"] = None
        for iid in self._store:
            self._render(iid)
        if not self._paused:
            try:
                self._fetch_all()
            except Exception:
                pass

    def _save_menu(self, e=None):
        items = [
            (_L("Ten widok (.txt / .csv)", "This view (.txt / .csv)"), self._save_data),
            (_L(f"Historia: {_period_pill(self._period)} (.csv, każda próbka)",
                f"History: {_period_pill(self._period)} (.csv, every sample)"), self._export_history),
        ]
        try:
            from ui.components.ask_gpt import choice_menu
            if choice_menu(e, items) is None:
                self._save_data()
        except Exception:
            self._save_data()

    def _save_data(self):
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        path = filedialog.asksaveasfilename(
            title=_L("Zapisz odczyt DeepMonitora", "Save DeepMonitor snapshot"),
            defaultextension=".txt",
            filetypes=[("Text file", "*.txt"), ("CSV", "*.csv"), ("All", "*.*")],
            initialfile=f"deepmonitor_{ts}.txt",
        )
        if not path:
            return
        try:
            self.write_snapshot(path)
        except Exception as exc:
            print(f"[DeepMonitor] Save failed: {exc}")

    def snapshot_rows(self):
        """[(sensor, now, min, max, avg)] of every row that has a reading."""
        out = []
        for iid in self._store:
            try:
                vals = self._tree.item(iid, "values")
                name = self._tree.item(iid, "text").strip()
            except Exception:
                continue
            if vals and any(str(v) not in ("…", "", "—") for v in vals):
                out.append((name,) + tuple(str(v) for v in vals[:4]))
        return out

    def write_snapshot(self, path):
        rows = self.snapshot_rows()
        period = _period_pill(self._period)
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        head = (_L("Czujnik", "Sensor"), _L("Teraz", "Now"), f"Min ({period})",
                f"Max ({period})", _L("Średnia", "Average"))
        if str(path).lower().endswith(".csv"):
            import csv
            with open(path, "w", newline="", encoding="utf-8") as fh:
                w = csv.writer(fh)
                w.writerow(head)
                w.writerows(rows)
            return
        lines = [f"DeepMonitor - {stamp} - {period} ({self._info.cget('text')})", "",
                 f"{head[0]:<44} {head[1]:<14} {head[2]:<18} {head[3]:<18} {head[4]:<14}",
                 "-" * 110]
        for r in rows:
            lines.append(f"{r[0]:<44} {r[1]:<14} {r[2]:<18} {r[3]:<18} {r[4]:<14}")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))

    def _export_history(self):
        if not _tt:
            return
        ts = datetime.datetime.now().strftime("%Y%m%d")
        path = filedialog.asksaveasfilename(
            title=_L("Eksport historii DeepMonitora", "Export DeepMonitor history"),
            defaultextension=".csv", filetypes=[("CSV", "*.csv")],
            initialfile=f"deepmonitor_history_{self._period}_{ts}.csv",
        )
        if not path:
            return
        n = _tt.export_csv(self._period, path)
        self._info.config(text=_L(f"zapisano {n} {_samples_word(n)} do CSV",
                                  f"saved {n} {_samples_word(n)} to CSV") if n
                          else _L("brak zapisów z tego okresu", "no records in this period"))

    def destroy(self):
        self._stop_ev.set()
        super().destroy()


# Compatibility alias
ProInfoTable = DeepMonitorTable


def create_pro_info_table(parent, app=None):
    return DeepMonitorTable(parent, app=app)
