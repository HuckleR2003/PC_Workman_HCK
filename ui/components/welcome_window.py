# ui/components/welcome_window.py
"""Welcome window, shown once (2.0.0, 2026-12-11).

The first launch of a new install, and the first launch after the update to
2.0.0, open one small window instead of the start-up toasts:
  - what PC Workman does, in one line,
  - where the important things are (updates, reporting a bug, hck_GPT),
  - three quick choices that already have their defaults (hck_GPT style,
    start with Windows, language),
  - one calm line about the anonymous hardware snapshot, its switch, and two
    folds: the short list of fields and what the data is for.

Every choice writes the same setting the Settings page writes, so the two can
never disagree. Nothing here runs in a thread. Closing the window in any way
counts as "seen"; it can be opened again with open_welcome().

Settings (settings/app_settings.json):
  welcome_seen   str, the WELCOME_VERSION the window was shown for
"""
from __future__ import annotations

import os
import sys
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR, HEAVY as _HEAVY, MONO as _MONO

try:
    from utils.i18n import t as _t, get_lang as _get_lang, set_lang as _set_lang
except Exception:  # pragma: no cover - i18n always ships with the app
    def _t(key, default=None, **kw):
        return default or key

    def _get_lang():
        return "en"

    def _set_lang(code):
        pass

WELCOME_VERSION = "2.0.0"

BG = "#0a0e14"
CARD = "#111722"
CARD_EDGE = "#1d2533"
TEXT = "#e6eef6"
MUTED = "#8a97ab"
FAINT = "#5d6879"
VIOLET = "#a78bfa"
VIOLET_DIM = "#2e1f5e"
GREEN = "#10b981"
GREEN_HOV = "#34d399"
GREEN_DARK = "#0b2a22"

_WIN = {"w": None}

# The order and the labels of the anonymous snapshot. test_welcome_window
# checks these keys against core.telemetry.build_payload(), so the list the
# user reads is always the list that is sent.
TELEMETRY_FIELDS = (
    ("schema", "welcome.f_schema", "Format version of the report"),
    ("install_id", "welcome.f_install_id", "Random install number, one-way hashed"),
    ("app_version", "welcome.f_app_version", "PC Workman version"),
    ("os", "welcome.f_os", "Windows version"),
    ("country", "welcome.f_country", "Country from the Windows region setting"),
    ("cpu", "welcome.f_cpu", "Processor model"),
    ("cpu_cores", "welcome.f_cpu_cores", "Number of processor cores"),
    ("gpu", "welcome.f_gpu", "Graphics card model"),
    ("ram_gb", "welcome.f_ram_gb", "Amount of RAM"),
    ("ram_mhz", "welcome.f_ram_mhz", "RAM speed"),
    ("disks", "welcome.f_disks", "Drive models, sizes and types (up to 4)"),
    ("motherboard", "welcome.f_motherboard", "Motherboard maker and model"),
    ("screens", "welcome.f_screens", "Screen sizes and refresh rates"),
)


# ── Settings ──────────────────────────────────────────────────────────────────

def _settings_file() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "app_settings.json")


def _load() -> dict:
    from utils.prefs_io import load_json
    d = load_json(_settings_file(), {})
    return d if isinstance(d, dict) else {}


def _save(values: dict) -> None:
    from utils.prefs_io import edit_json
    edit_json(_settings_file(), lambda cur: cur.update(values))


def should_show() -> bool:
    """True until the window was shown for WELCOME_VERSION."""
    try:
        return _load().get("welcome_seen") != WELCOME_VERSION
    except Exception:
        return False


def mark_seen() -> None:
    try:
        _save({"welcome_seen": WELCOME_VERSION})
    except Exception:
        pass


def _autostart_applicable() -> bool:
    """The Run value is ours to write only in the frozen ZIP build. The Store
    version has its own startup task, and a run from the sources must never
    put python.exe into the user's Run key."""
    if not getattr(sys, "frozen", False):
        return False
    try:
        from utils.install_kind import is_store
        return not is_store()
    except Exception:
        return True


# ── Small widgets ─────────────────────────────────────────────────────────────

class _Switch(tk.Canvas):
    """A small on/off switch. value -> callback(bool)."""

    W, H = 38, 20

    def __init__(self, parent, value: bool, on_change, bg=CARD, enabled=True):
        super().__init__(parent, width=self.W, height=self.H, bg=bg,
                         highlightthickness=0, cursor="hand2" if enabled else "arrow")
        self.value = bool(value)
        self._cb = on_change
        self._enabled = enabled
        self.bind("<Button-1>", self._toggle)
        self._draw()

    def _draw(self):
        self.delete("all")
        on = self.value
        track = GREEN if on else "#2a3342"
        if not self._enabled:
            track = "#1f2733"
        r = self.H // 2
        self.create_oval(0, 0, self.H, self.H, fill=track, outline="")
        self.create_oval(self.W - self.H, 0, self.W, self.H, fill=track, outline="")
        self.create_rectangle(r, 0, self.W - r, self.H, fill=track, outline="")
        x = self.W - r if on else r
        self.create_oval(x - r + 3, 3, x + r - 3, self.H - 3, fill="#f4f7fb", outline="")

    def _toggle(self, _e=None):
        if not self._enabled:
            return
        self.value = not self.value
        self._draw()
        try:
            self._cb(self.value)
        except Exception as exc:
            print(f"[Welcome] switch: {exc}")


class _Chips(tk.Frame):
    """Segmented choice: options [(value, label)], one selected."""

    def __init__(self, parent, options, value, on_change, bg=CARD):
        super().__init__(parent, bg=bg)
        self._cb = on_change
        self._btns = {}
        self.value = value
        for val, label in options:
            b = tk.Label(self, text=label, font=(_BODY, 9, "bold"), padx=10, pady=3,
                         cursor="hand2")
            b.pack(side="left", padx=(0, 4))
            b.bind("<Button-1>", lambda e=None, v=val: self.select(v, fire=True))
            self._btns[val] = b
        self.select(value, fire=False)

    def select(self, value, fire=True):
        self.value = value
        for v, b in self._btns.items():
            if v == value:
                b.configure(bg=VIOLET_DIM, fg="#ede9fe")
            else:
                b.configure(bg="#18202c", fg=MUTED)
        if fire:
            try:
                self._cb(value)
            except Exception as exc:
                print(f"[Welcome] choice: {exc}")


# ── The window ────────────────────────────────────────────────────────────────

class WelcomeWindow:
    WIDTH = 720

    def __init__(self, root, on_updates=None, on_report_bug=None, on_ask_gpt=None):
        self.root = root
        self._on_updates = on_updates
        self._on_report_bug = on_report_bug
        self._on_ask_gpt = on_ask_gpt
        self._show_fields = False
        self._show_why = False

        self.w = tk.Toplevel(root)
        _WIN["w"] = self.w
        self.w.configure(bg=BG)
        self.w.resizable(False, True)
        try:
            self.w.transient(root)
        except Exception:
            pass
        try:
            from utils import app_icon
            app_icon.apply(self.w)
        except Exception:
            pass
        self.w.protocol("WM_DELETE_WINDOW", self.close)
        self.w.bind("<Escape>", lambda e=None: self.close())

        # Scrollable body, so a short screen or 125% scaling never hides the
        # button: the footer stays pinned below it.
        self.footer = tk.Frame(self.w, bg=BG)
        self.footer.pack(side="bottom", fill="x")
        mid = tk.Frame(self.w, bg=BG)
        mid.pack(side="top", fill="both", expand=True)
        self.cv = tk.Canvas(mid, bg=BG, highlightthickness=0, width=self.WIDTH)
        from ui.components.slim_scroll import SlimScroll
        self.sb = SlimScroll(mid, self.cv.yview, bg=self.cv.cget("bg"))
        self.body = tk.Frame(self.cv, bg=BG)
        self._win_id = self.cv.create_window((0, 0), window=self.body, anchor="nw")
        self.cv.configure(yscrollcommand=self.sb.set)
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.bind("<Configure>", self._on_canvas)
        self.body.bind("<Configure>", self._on_body)
        self.w.bind("<MouseWheel>", self._on_wheel)

        self._build()
        self._place()
        mark_seen()
        try:
            self.w.lift()
            self.w.focus_force()
        except Exception:
            pass

    # ── layout helpers ────────────────────────────────────────────────────
    def _on_canvas(self, e):
        self.cv.itemconfigure(self._win_id, width=e.width)

    def _on_body(self, _e=None):
        self.cv.configure(scrollregion=self.cv.bbox("all"))
        self._fit()

    def _on_wheel(self, e):
        if self.cv.bbox("all") and self.body.winfo_height() > self.cv.winfo_height():
            self.cv.yview_scroll(int(-e.delta / 120), "units")

    def _max_body_h(self) -> int:
        try:
            screen = self.w.winfo_screenheight()
        except Exception:
            screen = 768
        limit = screen - 180
        try:
            # never taller than the main window (1300x645 at 125% must fit)
            rh = self.root.winfo_height()
            if rh >= 400:
                limit = min(limit, rh - 60)
        except Exception:
            pass
        return max(300, limit - self.footer.winfo_reqheight())

    def _fit(self):
        """Grow with the content, up to the screen; scroll beyond that."""
        self.w.update_idletasks()
        need = self.body.winfo_reqheight()
        h = min(need, self._max_body_h())
        self.cv.configure(height=h)
        if need > h:
            if not self.sb.winfo_ismapped():
                self.sb.pack(side="right", fill="y")
        elif self.sb.winfo_ismapped():
            self.sb.pack_forget()

    def _place(self):
        self.w.update_idletasks()
        w = self.w.winfo_reqwidth()
        h = self.w.winfo_reqheight()
        try:
            rx, ry = self.root.winfo_rootx(), self.root.winfo_rooty()
            rw, rh = self.root.winfo_width(), self.root.winfo_height()
            if rw < 200 or rh < 200:
                raise ValueError
            x = rx + (rw - w) // 2
            y = ry + max(0, (rh - h) // 3)
        except Exception:
            x = (self.w.winfo_screenwidth() - w) // 2
            y = (self.w.winfo_screenheight() - h) // 3
        self.w.geometry(f"+{max(0, x)}+{max(0, y)}")

    def _card(self, parent, pady=(0, 10)):
        edge = tk.Frame(parent, bg=CARD_EDGE)
        edge.pack(fill="x", padx=22, pady=pady)
        inner = tk.Frame(edge, bg=CARD)
        inner.pack(fill="x", padx=1, pady=1)
        return inner

    def _section_label(self, parent, key, default):
        tk.Label(parent, text=_t(key, default).upper(), font=(_MONO, 8, "bold"),
                 bg=BG, fg=FAINT, anchor="w").pack(fill="x", padx=24, pady=(2, 3))

    # ── content ───────────────────────────────────────────────────────────
    def _build(self):
        for child in list(self.body.winfo_children()) + list(self.footer.winfo_children()):
            child.destroy()
        self.w.title(_t("welcome.window_title", "Welcome to PC Workman"))
        self._build_header()
        self._build_where()
        self._build_setup()
        self._build_data()
        self._build_footer()
        self.body.update_idletasks()
        self._on_body()

    def _build_header(self):
        head = tk.Frame(self.body, bg=BG)
        head.pack(fill="x", padx=22, pady=(14, 8))
        mark = tk.Canvas(head, width=46, height=46, bg=BG, highlightthickness=0)
        mark.pack(side="left", anchor="n")
        mark.create_oval(2, 2, 44, 44, outline=VIOLET, width=2)
        mark.create_oval(8, 8, 38, 38, fill=VIOLET_DIM, outline="")
        mark.create_text(23, 18, text="PC", fill="#c4b5fd", font=(_MONO, 8, "bold"))
        mark.create_text(23, 30, text="WK", fill=VIOLET, font=(_MONO, 8, "bold"))
        txt = tk.Frame(head, bg=BG)
        txt.pack(side="left", fill="x", expand=True, padx=(14, 0))
        try:
            from utils.app_version import APP_VERSION as ver
        except Exception:
            ver = WELCOME_VERSION
        tk.Label(txt, text=_t("welcome.title", "Welcome to PC Workman {version}", version=ver),
                 font=(_HEAVY, 15), bg=BG, fg=TEXT, anchor="w").pack(fill="x")
        tk.Label(txt, text=_t("welcome.subtitle",
                              "It learns what is normal for this computer while it runs, "
                              "and tells you in plain words when something is not."),
                 font=(_BODY, 10), bg=BG, fg=MUTED, anchor="w", justify="left",
                 wraplength=self.WIDTH - 110).pack(fill="x", pady=(3, 0))

    def _build_where(self):
        self._section_label(self.body, "welcome.where_label", "Where things are")
        rows = (
            ("⟳", "welcome.where_updates", "Updates",
             "welcome.where_updates_hint", "Setup & Drivers, the big green PLAY",
             self._on_updates),
            ("✉", "welcome.where_bug", "Report a bug",
             "welcome.where_bug_hint", "HCK Labs, or just tell hck_GPT what went wrong",
             self._on_report_bug),
            ("✦", "welcome.where_gpt", "Ask hck_GPT",
             "welcome.where_gpt_hint", "Polish or English. It goes online only when you say yes.",
             self._on_ask_gpt),
        )
        grid = tk.Frame(self.body, bg=BG)
        grid.pack(fill="x", padx=22, pady=(0, 10))
        for i, (icon, k1, d1, k2, d2, cb) in enumerate(rows):
            grid.columnconfigure(i, weight=1, uniform="where")
            edge = tk.Frame(grid, bg=CARD_EDGE)
            edge.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 4, 0 if i == 2 else 4))
            tile = tk.Frame(edge, bg=CARD, cursor="hand2" if cb else "arrow")
            tile.pack(fill="both", expand=True, padx=1, pady=1)
            top = tk.Frame(tile, bg=CARD)
            top.pack(fill="x", padx=10, pady=(8, 0))
            tk.Label(top, text=icon, font=(_BODY, 11), bg=CARD, fg=VIOLET).pack(side="left")
            tk.Label(top, text=_t(k1, d1), font=(_HDR, 10), bg=CARD, fg=TEXT,
                     anchor="w").pack(side="left", padx=(6, 0))
            hint = tk.Label(tile, text=_t(k2, d2), font=(_BODY, 9), bg=CARD, fg=MUTED,
                            anchor="nw", justify="left", wraplength=(self.WIDTH - 90) // 3 - 14)
            hint.pack(fill="both", expand=True, padx=10, pady=(2, 9))
            if cb:
                for wdg in (tile, top, hint) + tuple(top.winfo_children()):
                    wdg.bind("<Button-1>", lambda e=None, f=cb: self._go(f))

    def _go(self, fn):
        self.close()
        try:
            fn()
        except Exception as exc:
            print(f"[Welcome] link: {exc}")

    def _setting_row(self, card, k1, d1, k2, d2, widget_factory, first=False):
        if not first:
            tk.Frame(card, bg=CARD_EDGE, height=1).pack(fill="x", padx=12)
        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x", padx=12, pady=5)
        col = tk.Frame(row, bg=CARD)
        col.pack(side="left", fill="x", expand=True)
        tk.Label(col, text=_t(k1, d1), font=(_HDR, 10), bg=CARD, fg=TEXT, anchor="w").pack(fill="x")
        if k2:
            tk.Label(col, text=_t(k2, d2), font=(_BODY, 9), bg=CARD, fg=MUTED, anchor="w",
                     justify="left", wraplength=self.WIDTH - 400).pack(fill="x")
        widget_factory(row).pack(side="right", padx=(10, 0))
        return row

    def _build_setup(self):
        self._section_label(self.body, "welcome.setup_label", "Quick setup")
        card = self._card(self.body)
        s = _load()

        def _on_mode(v):
            _save({"gpt_proactive_mode": v})

        self._setting_row(
            card, "welcome.mode", "hck_GPT style",
            "welcome.mode_hint", "How often it speaks up on its own. Critical alerts always come through.",
            lambda r: _Chips(r, [
                ("quiet", _t("settings.hck_gpt.mode_quiet", "Quiet")),
                ("balanced", _t("settings.hck_gpt.mode_balanced", "Balanced")),
                ("companion", _t("settings.hck_gpt.mode_companion", "Companion")),
            ], s.get("gpt_proactive_mode", "balanced"), _on_mode), first=True)

        if _autostart_applicable() or not getattr(sys, "frozen", False):
            try:
                from core import autostart
                on = autostart.is_enabled() and autostart.points_here()
            except Exception:
                on = bool(s.get("launch_at_startup", True))

            def _on_auto(v):
                if not _autostart_applicable():
                    print("[Welcome] autostart: not written outside the ZIP build")
                    return
                from core import autostart
                autostart.set_enabled(v, by_user=True)

            self._setting_row(
                card, "welcome.autostart", "Start with Windows",
                "welcome.autostart_hint", "It learns only while it runs. Quiet in the tray.",
                lambda r: _Switch(r, on if getattr(sys, "frozen", False) else True, _on_auto))


    def _build_data(self):
        card = self._card(self.body, pady=(2, 10))
        try:
            from core import network
            on = network.telemetry_enabled()
        except Exception:
            network, on = None, True

        def _on_tel(v):
            if network is None:
                return
            network.set_network(True if v else network.network_allowed(), telemetry=v)
            network.set_touched()

        row = tk.Frame(card, bg=CARD)
        row.pack(fill="x", padx=12, pady=(7, 3))
        tk.Label(row, text=_t("welcome.data_line",
                              "Once a day PC Workman sends a short, anonymous snapshot of the "
                              "hardware. You can switch it off here or in Settings."),
                 font=(_BODY, 9), bg=CARD, fg=MUTED, anchor="w", justify="left",
                 wraplength=self.WIDTH - 140).pack(side="left", fill="x", expand=True)
        _Switch(row, on, _on_tel).pack(side="right", padx=(10, 0))

        links = tk.Frame(card, bg=CARD)
        links.pack(fill="x", padx=12, pady=(0, 7))
        self._link(links, "welcome.show_fields",
                   "Short list of data (sent encrypted)",
                   self._show_fields, self._toggle_fields).pack(anchor="w")
        self._link(links, "welcome.show_why", "What the anonymous data is for",
                   self._show_why, self._toggle_why).pack(anchor="w", pady=(1, 0))
        if self._show_fields:
            self._fields_box(card)
        if self._show_why:
            self._why_box(card)

    def _link(self, parent, key, default, opened, cb):
        arrow = "▾" if opened else "▸"
        lbl = tk.Label(parent, text=f"{arrow} {_t(key, default)}", font=(_BODY, 9, "underline"),
                       bg=CARD, fg=VIOLET, cursor="hand2", anchor="w")
        lbl.bind("<Button-1>", lambda e=None: cb())
        return lbl

    def _toggle_fields(self):
        self._show_fields = not self._show_fields
        self._build()
        if self._show_fields:
            self.cv.yview_moveto(1.0)      # the opened fold sits at the bottom

    def _toggle_why(self):
        self._show_why = not self._show_why
        self._build()
        if self._show_why:
            self.cv.yview_moveto(1.0)      # the opened fold sits at the bottom

    def _fields_box(self, card):
        box = tk.Frame(card, bg="#0d121b")
        box.pack(fill="x", padx=12, pady=(0, 8))
        for key, k, d in TELEMETRY_FIELDS:
            r = tk.Frame(box, bg="#0d121b")
            r.pack(fill="x", padx=10, pady=1)
            tk.Label(r, text="•", font=(_BODY, 9), bg="#0d121b", fg=VIOLET).pack(side="left")
            tk.Label(r, text=_t(k, d), font=(_BODY, 9), bg="#0d121b", fg=TEXT,
                     anchor="w").pack(side="left", padx=(6, 0))
        tk.Label(box, text=_t("welcome.fields_never",
                              "Never: your name, files, programs, what you do, IP address."),
                 font=(_BODY, 9, "bold"), bg="#0d121b", fg=GREEN_HOV, anchor="w",
                 justify="left", wraplength=self.WIDTH - 110).pack(fill="x", padx=10, pady=(4, 8))

    def _why_box(self, card):
        box = tk.Frame(card, bg="#0d121b")
        box.pack(fill="x", padx=12, pady=(0, 10))
        for k, d in (
            ("welcome.why_1", "It shows which processors, boards and graphics cards PC Workman "
                              "really runs on, so the sensors can be checked where it matters."),
            ("welcome.why_2", "It shows which Windows versions still need support before anything "
                              "is dropped."),
            ("welcome.why_3", "It draws the map of countries: only the region set in Windows, "
                              "never a person."),
        ):
            tk.Label(box, text="• " + _t(k, d), font=(_BODY, 9), bg="#0d121b", fg=TEXT,
                     anchor="w", justify="left",
                     wraplength=self.WIDTH - 110).pack(fill="x", padx=10, pady=(6, 0))
        more = tk.Label(box, text=_t("welcome.why_policy", "Full privacy policy  ›"),
                        font=(_BODY, 9, "underline"), bg="#0d121b", fg=VIOLET, cursor="hand2",
                        anchor="w")
        more.pack(fill="x", padx=10, pady=(6, 8))
        more.bind("<Button-1>", lambda e=None: self._open_policy())

    def _open_policy(self):
        import webbrowser
        url = ("https://pcworkman.dev/privacy.html" if _get_lang() == "pl"
               else "https://pcworkman.dev/privacy_en.html")
        try:
            webbrowser.open(url)
        except Exception:
            pass

    def _build_footer(self):
        tk.Frame(self.footer, bg=CARD_EDGE, height=1).pack(fill="x")
        bar = tk.Frame(self.footer, bg=BG)
        bar.pack(fill="x", padx=22, pady=9)
        def _on_lang(code):
            _save({"language": code})
            _set_lang(code)
            self.w.after(30, self._build)

        _Chips(bar, [("pl", "Polski"), ("en", "English")], _get_lang(), _on_lang,
               bg=BG).pack(side="left")
        tk.Label(bar, text=_t("welcome.footer_note", "Everything here can be changed in Settings."),
                 font=(_BODY, 9), bg=BG, fg=FAINT).pack(side="left", padx=(12, 0))
        btn = tk.Label(bar, text=_t("welcome.start", "Let's go  ▶"), font=(_HDR, 11),
                       bg=GREEN, fg="#04140e", padx=18, pady=7, cursor="hand2")
        btn.pack(side="right")
        btn.bind("<Button-1>", lambda e=None: self.close())
        btn.bind("<Enter>", lambda e=None: btn.configure(bg=GREEN_HOV))
        btn.bind("<Leave>", lambda e=None: btn.configure(bg=GREEN))

    def close(self):
        mark_seen()
        _WIN["w"] = None
        try:                                  # the first snapshot may go now
            from core import telemetry
            telemetry.welcome_closed()
        except Exception:
            pass
        try:
            self.w.destroy()
        except Exception:
            pass


def open_welcome(root, **callbacks):
    """Open the window (or bring the open one forward)."""
    w = _WIN.get("w")
    if w is not None:
        try:
            if w.winfo_exists():
                w.lift()
                w.focus_force()
                return None
        except Exception:
            pass
    return WelcomeWindow(root, **callbacks)
