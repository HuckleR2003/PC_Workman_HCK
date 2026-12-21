# ui/pages/settings_page.py
"""Settings page - two-column compact layout with AI section highlight."""

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
import json
import os

from ui.theme import THEME

# Centralized i18n - graceful fallback if utils not on path yet
try:
    from utils.i18n import t as _t, set_lang as _i18n_set_lang, get_lang as _i18n_get_lang
    _HAS_I18N = True
except ImportError:
    _HAS_I18N = False
    def _t(key: str, **kw) -> str: return key      # noqa: E731
    def _i18n_set_lang(code: str) -> None: pass
    def _i18n_get_lang() -> str: return "en"

# ── Font system ────────────────────────────────────────────────────────────────
try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_BODY = _UIF
_MONO = _MONOF

from ui.components.fit import wrap_to_width as _wrap_to_width

# ── Colour palette ─────────────────────────────────────────────────────────────
_BG       = THEME["bg_main"]
_PANEL    = "#10141a"
_BORDER   = "#1c2230"
_TEXT     = THEME["text"]
_MUTED    = "#6b7c93"
_ACCENT   = THEME["accent"]       # neon mint
_ACCENT2  = THEME["accent2"]      # neon blue
_WARN     = "#f59e0b"
_DANGER   = "#ef4444"
_GREEN    = "#10b981"

# hck_GPT / AI section - indigo palette
_AI_BG    = _PANEL
_AI_PANEL = "#11132a"
_AI_BD    = _BORDER
_AI_BAR   = "#818cf8"
_AI_TEXT  = "#c7d2fe"
_AI_MUTED = "#6366f1"


try:
    # MSIX/Store-safe: the app dir next to the exe is read-only there
    from utils.paths import APP_DIR as _APP_DIR
except Exception:
    _APP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
_SETTINGS_FILE = os.path.join(_APP_DIR, "settings", "app_settings.json")

# ── Persistence ───────────────────────────────────────────────────────────────

def _load_settings() -> dict:
    from utils.prefs_io import load_json
    data = load_json(_SETTINGS_FILE, {})
    return data if isinstance(data, dict) else {}


def _save_settings(data: dict) -> None:
    """Merge this page's values into app_settings.json under the file lock.
    A plain overwrite with the page's own copy would wipe keys another part
    of the app saved after the page was built."""
    from utils.prefs_io import edit_json
    edit_json(_SETTINGS_FILE, lambda current: current.update(data))


# ── Layout helpers ────────────────────────────────────────────────────────────

def _section_header(
    parent: tk.Widget,
    title: str,
    accent: str = _MUTED,
    bg: str = _BG,
) -> tk.Frame:
    """3 px coloured left bar + uppercase label."""
    row = tk.Frame(parent, bg=bg)
    row.find_section = title                  # ui/components/settings_search.py
    row.pack(fill="x", pady=(14, 5))
    tk.Frame(row, bg=accent, width=3).pack(side="left", fill="y")
    tk.Label(
        row, text=title.upper(),
        font=(_BODY, 7, "bold"),
        bg=bg, fg=accent, anchor="w", padx=8,
    ).pack(side="left", anchor="w")
    return row


def _card(parent: tk.Widget, pady_top: int = 0, padx: int = 0) -> tk.Frame:
    """Standard settings card with a 1 px border."""
    outer = tk.Frame(parent, bg=_BORDER)
    outer.pack(fill="x", padx=padx, pady=(pady_top, 0))
    inner = tk.Frame(outer, bg=_PANEL)
    inner.pack(fill="x", padx=1, pady=1)
    return inner


def _setting_row(
    card: tk.Widget,
    label: str,
    sublabel: str = "",
    right_widget_factory=None,
    separator: bool = True,
    bg: str = _PANEL,
    border: str = _BORDER,
    pady: int = 4,
) -> tk.Frame:
    """One compact row inside a card."""
    row = tk.Frame(card, bg=bg)
    row.find = (label, sublabel)
    row.pack(fill="x", padx=12, pady=pady)

    # The control goes in FIRST (2026-11-15). pack() gives space in packing
    # order: with the text first, a long description took the whole row and
    # the control fell outside it. "Run as administrator" had no visible
    # switch at all, and "Balanced" was cut in half.
    if right_widget_factory:
        right_widget_factory(row)

    left = tk.Frame(row, bg=bg)
    left.pack(side="left", fill="both", expand=True)

    title_lbl = tk.Label(
        left, text=label,
        font=(_BODY, 9), bg=bg, fg=_TEXT, anchor="w",
    )
    title_lbl.pack(anchor="w", fill="x")
    _wrap_to_width(title_lbl, left)

    if sublabel:
        sub_lbl = tk.Label(
            left, text=sublabel,
            font=(_BODY, 7), bg=bg, fg=_MUTED, anchor="w",
        )
        sub_lbl.pack(anchor="w", fill="x")
        _wrap_to_width(sub_lbl, left)       # wraps instead of being cut off

    if separator:
        tk.Frame(card, bg=border, height=1).pack(fill="x", padx=12)

    return row


# ── Toggle - square bordeaux gaming style ────────────────────────────────────

class _ToggleSquare:
    """Square gaming toggle. ON = bordeaux, OFF = dark. Calls on_change(bool)."""
    W, H = 44, 22

    def __init__(self, parent: tk.Widget, initial: bool, on_change=None,
                 bg: str = _PANEL):
        self._on_change = on_change
        self._state     = initial
        self._bg        = bg

        self.canvas = tk.Canvas(
            parent, width=self.W, height=self.H,
            bg=bg, highlightthickness=0, cursor="hand2",
        )
        self.canvas.pack(side="right", padx=(8, 0))
        self.canvas.bind("<Button-1>", self._toggle)
        self._draw()

    def _draw(self):
        c = self.canvas
        c.delete("all")
        if self._state:
            # ON - bordeaux
            c.create_rectangle(0, 0, self.W - 1, self.H - 1,
                                fill="#3b0014", outline="#be123c", width=1)
            c.create_line(4, self.H // 2, self.W - 4, self.H // 2,
                          fill="#500724", width=1)
            c.create_rectangle(self.W - 18, 4, self.W - 5, self.H - 5,
                                fill="#f43f5e", outline="")
        else:
            # OFF - dark neutral
            c.create_rectangle(0, 0, self.W - 1, self.H - 1,
                                fill="#0d1018", outline="#2d3748", width=1)
            c.create_line(4, self.H // 2, self.W - 4, self.H // 2,
                          fill="#1e293b", width=1)
            c.create_rectangle(5, 4, 18, self.H - 5,
                                fill="#374151", outline="")

    def _toggle(self, _=None):
        self._state = not self._state
        self._draw()
        if self._on_change:
            self._on_change(self._state)

    def get(self) -> bool:
        return self._state

    def set(self, value: bool):
        if self._state != value:
            self._state = value
            self._draw()


# backward-compat alias
_TogglePill = _ToggleSquare


# ── Language chip selector ─────────────────────────────────────────────────────

class _LangSelector:
    """Row of pill chips for language selection."""

    def __init__(self, parent: tk.Widget, current: str,
                 options: list, on_change=None, bg: str = _PANEL):
        self._on_change = on_change
        self._current = current
        self._chips: dict = {}

        frame = tk.Frame(parent, bg=bg)
        frame.pack(side="right", padx=(8, 0))

        for code, label, available in options:
            chip = tk.Label(
                frame, text=label,
                font=(_BODY, 9, "bold"),
                padx=12, pady=3,
                cursor="hand2" if available else "arrow",
                relief="flat",
            )
            chip.pack(side="left", padx=3)
            self._chips[code] = chip
            if available:
                chip.bind("<Button-1>", lambda e=None, c=code: self._select(c))

        self._refresh()

    def _refresh(self):
        for code, chip in self._chips.items():
            if code == self._current:
                chip.config(bg=_ACCENT, fg="#000000")
            else:
                chip.config(bg=_BORDER, fg=_MUTED)

    def _select(self, code: str):
        self._current = code
        self._refresh()
        if self._on_change:
            self._on_change(code)

    def get(self) -> str:
        return self._current


# ── Alert sensitivity chips ───────────────────────────────────────────────────

class _SensitivityChips:
    """Low / Normal / High chips for alert sensitivity."""
    OPTIONS = [("low", "Low"), ("normal", "Normal"), ("high", "High")]
    _COLORS  = {
        "low": "#3b82f6", "normal": "#f59e0b", "high": "#ef4444",
        "quiet": "#64748b", "balanced": "#6366f1", "companion": "#c026d3",
    }

    def __init__(self, parent: tk.Widget, current: str, on_change=None,
                 bg: str = _PANEL, options=None):
        self._on_change = on_change
        self._current   = current
        self._chips: dict = {}

        frame = tk.Frame(parent, bg=bg)
        frame.pack(side="right", padx=(8, 0))

        for val, lbl in (options if options is not None else self.OPTIONS):
            chip = tk.Label(
                frame, text=lbl,
                font=(_BODY, 8, "bold"),
                padx=9, pady=2, cursor="hand2", relief="flat",
            )
            chip.pack(side="left", padx=2)
            self._chips[val] = chip
            chip.bind("<Button-1>", lambda e=None, v=val: self._select(v))

        self._refresh()

    def _refresh(self):
        for val, chip in self._chips.items():
            if val == self._current:
                col = self._COLORS.get(val, _ACCENT)
                chip.config(bg=col, fg="#ffffff")
            else:
                chip.config(bg=_BORDER, fg=_MUTED)

    def _select(self, val: str):
        self._current = val
        self._refresh()
        if self._on_change:
            self._on_change(val)

    def get(self) -> str:
        return self._current


# ── Turbo threshold chips ─────────────────────────────────────────────────────

class _ThresholdChips:
    """3/5/10 MIN chips for TURBO idle threshold."""
    OPTIONS = [(180, "3 min"), (300, "5 min"), (600, "10 min")]

    def __init__(self, parent: tk.Widget, current: int, on_change=None):
        self._on_change = on_change
        self._current = current
        self._chips: dict = {}

        frame = tk.Frame(parent, bg=_PANEL)
        frame.pack(side="right", padx=(8, 0))

        for val, lbl in self.OPTIONS:
            chip = tk.Label(
                frame, text=lbl,
                font=(_BODY, 9, "bold"),
                padx=10, pady=3, cursor="hand2", relief="flat",
            )
            chip.pack(side="left", padx=3)
            self._chips[val] = chip
            chip.bind("<Button-1>", lambda e=None, v=val: self._select(v))

        self._refresh()

    def _refresh(self):
        for val, chip in self._chips.items():
            if val == self._current:
                chip.config(bg="#7c3aed", fg="#ffffff")
            else:
                chip.config(bg=_BORDER, fg=_MUTED)

    def _select(self, val: int):
        self._current = val
        self._refresh()
        if self._on_change:
            self._on_change(val)

    def get(self) -> int:
        return self._current


# ── Main settings page ────────────────────────────────────────────────────────

class SettingsPage:
    """
    Two-column compact settings page built inside a scrollable tk.Frame.
    Attach via:  page.frame  -> place/pack in parent.
    show_header=False when used inside an overlay that already has a title.
    app=None  - pass the main window to enable live sidebar auto-hide wiring.
    """

    def __init__(self, parent: tk.Widget, show_header: bool = True, app=None):
        self._settings    = _load_settings()
        self._show_header = show_header
        self._app         = app          # main window reference (optional)

        outer = tk.Frame(parent, bg=_BG)
        self.frame = outer

        outer.grid_rowconfigure(0, weight=1)
        outer.grid_columnconfigure(0, weight=1)

        canvas = tk.Canvas(outer, bg=_BG, highlightthickness=0)
        from ui.components.slim_scroll import SlimScroll
        scrollbar = SlimScroll(outer, canvas.yview, bg=canvas.cget("bg"))
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        self._scroll_frame = tk.Frame(canvas, bg=_BG)
        self._win_id = canvas.create_window((0, 0), window=self._scroll_frame, anchor="nw")
        self._canvas = canvas

        def _on_content(e):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_canvas(e):
            canvas.itemconfig(self._win_id, width=e.width)
            canvas.configure(scrollregion=canvas.bbox("all"))

        def _on_mousewheel(e):
            try:
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
            except Exception:
                pass

        self._scroll_frame.bind("<Configure>", _on_content)
        canvas.bind("<Configure>", _on_canvas)

        def _on_map(e=None):
            outer.update_idletasks()
            canvas.configure(scrollregion=canvas.bbox("all"))
            if canvas.winfo_width() > 1:
                canvas.itemconfig(self._win_id, width=canvas.winfo_width())

        outer.bind("<Map>", lambda e=None: outer.after(20, _on_map))
        canvas.bind("<Enter>", lambda e=None: canvas.bind_all("<MouseWheel>", _on_mousewheel))
        canvas.bind("<Leave>", lambda e=None: canvas.unbind_all("<MouseWheel>"))

        self._build(self._scroll_frame)

    # ── Language-change rebuild ───────────────────────────────────────────────

    def _rebuild(self) -> None:
        """Destroy all settings content and rebuild in the new language."""
        try:
            if not self._scroll_frame.winfo_exists():
                return
        except Exception:
            return
        # Destroy all child widgets inside the scroll frame
        for child in self._scroll_frame.winfo_children():
            try:
                child.destroy()
            except Exception:
                pass
        # Reload settings (language may have changed)
        self._settings = _load_settings()
        # Rebuild content
        self._build(self._scroll_frame)

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build(self, parent: tk.Widget):
        # ── Page header ───────────────────────────────────────────────────────
        if self._show_header:
            header = tk.Frame(parent, bg="#0a0d13")
            header.pack(fill="x")
            tk.Label(
                header, text=_t("settings.page_title"),
                font=(_BODY, 15, "bold"),
                bg="#0a0d13", fg=_TEXT, anchor="w", padx=18, pady=10,
            ).pack(side="left")
            tk.Label(
                header, text=_t("settings.page_subtitle"),
                font=(_BODY, 8), bg="#0a0d13", fg=_MUTED, anchor="e", padx=16,
            ).pack(side="right", pady=10)
        else:
            tk.Frame(parent, bg=_BG, height=6).pack()

        tk.Frame(parent, bg=_BORDER, height=1).pack(fill="x")

        from ui.components.settings_search import SearchBox
        self.search = SearchBox(parent, parent, self._canvas, _i18n_get_lang())

        # ── What is used most in view, the rest in four groups (2026-12-19) ──
        body = tk.Frame(parent, bg=_BG)
        body.pack(fill="x")
        body.columnconfigure(0, weight=1, uniform="set")
        body.columnconfigure(1, weight=1, uniform="set")
        left = tk.Frame(body, bg=_BG)
        left.grid(row=0, column=0, sticky="new", padx=(12, 6), pady=(2, 8))
        right = tk.Frame(body, bg=_BG)
        right.grid(row=0, column=1, sticky="new", padx=(6, 12), pady=(2, 8))

        _section_header(left, _t("settings.section.main"), accent=_ACCENT2)
        self._main = _card(left)
        _section_header(right, _t("settings.section.speaks"), accent=_AI_BAR)
        self._speaks = _card(right)
        tk.Frame(left, bg=_BG, height=8).pack()
        tk.Frame(right, bg=_BG, height=8).pack()

        adv = self._fold(left, "advanced", "sliders", "#fb923c", self._sum_advanced)
        data = self._fold(left, "data", "shield", "#f87171")
        talk = self._fold(right, "gpt", "chat", "#818cf8", self._sum_gpt)
        toast = self._fold(right, "toasts", "bell", "#c084fc", self._sum_toasts)

        self._build_pc_general(self._main, _card(adv.body))
        self._build_turbo(adv.body)
        self._build_hck_gpt(talk.body)
        self._build_notifications(toast.body)
        self._build_data_privacy(data.body)
        self._build_about(right)

        tk.Frame(parent, bg=_BG, height=20).pack()

    # ── Language ──────────────────────────────────────────────────────────────

    def _fold(self, parent, key: str, icon: str, accent: str, summary=None):
        """One group; it opens the way it was left."""
        from ui.components.fold import Fold

        def _keep(opened):
            was = [k for k in (self._settings.get("settings_open") or []) if k != key]
            self._settings["settings_open"] = was + ([key] if opened else [])
            _save_settings(self._settings)
        f = Fold(parent, icon, accent, _t(f"settings.fold.{key}"), _t(f"settings.fold.{key}_sub"), summary, _keep,
                 key in (self._settings.get("settings_open") or []))
        f.pack(fill="x", pady=(0, 6))
        self.folds = getattr(self, "folds", {})
        self.folds[key] = f
        return f

    def _count_on(self, keys) -> str:
        n = sum(1 for k, default in keys if self._settings.get(k, default))
        return _t("settings.fold.on_of").replace("{n}", str(n)).replace("{all}", str(len(keys)))

    _GPT_KEYS = (("gpt_proactive_alerts", True), ("gpt_morning_brief", True), ("gpt_process_spike", True),
                 ("gpt_curiosity", True), ("gpt_digest", True))
    _TOAST_KEYS = (("toast_temp_spike", True), ("toast_ram_pressure", True), ("toast_weekly_recap", True),
                   ("toast_new_process", False), ("toast_gaming_recap", True), ("gaming_launch_toast", True))

    def _sum_gpt(self) -> str:
        return self._count_on(self._GPT_KEYS)

    def _sum_toasts(self) -> str:
        return self._count_on(self._TOAST_KEYS)

    def _sum_advanced(self) -> str:
        return _t("settings.fold.admin_on") if self._settings.get("run_as_admin") else ""

    def _build_language(self, card: tk.Widget):
        # Prefer the live i18n state (may differ from saved JSON if changed this session)
        current_lang = _i18n_get_lang() if _HAS_I18N else self._settings.get("language", "en")

        def _on_lang_change(code):
            self._settings["language"] = code
            _save_settings(self._settings)
            _i18n_set_lang(code)   # update centralized i18n (fires nav rebuild etc.)
            # Rebuild this settings page after a short delay so i18n is settled
            try:
                self._scroll_frame.after(60, self._rebuild)
            except Exception:
                pass

        def _right(row):
            self._lang_sel = _LangSelector(row, current_lang, [("en", "EN", True), ("pl", "PL", True)],
                                           on_change=_on_lang_change)
        _setting_row(card, _t("settings.language.label"), _t("settings.language.notice"), right_widget_factory=_right)

    # ── PC WORKMAN - GENERAL (replaces Appearance) ────────────────────────────

    def _build_pc_general(self, card: tk.Widget, adv: tk.Widget):
        """card: in view. adv: the group of the rarely needed ones."""
        self._build_language(card)
        BG, BD = _PANEL, _BORDER

        # ── 1. Anonymous telemetry (ON by default this release) - INFO + TURN ──
        _net_box = {}

        def _kick_send():
            """Fire one telemetry send right now (off-thread) so enabling it gives
            instant confirmation instead of waiting for the next app start."""
            import threading as _th

            def _go():
                try:
                    from core.telemetry import report_if_due as _s
                    _s("")
                except Exception:
                    pass

            _th.Thread(target=_go, daemon=True, name="telemetry-now").start()

        def _on_quick_toggle(v):
            from core import network as _net
            _net.set_network(v, v)   # ON = allowed + telemetry · OFF = full offline
            if v:
                _kick_send()

        def _make_info_btn(parent, compact=False):
            """INFO chip that opens the 'what PC Workman collects' presentation.
            Available PERMANENTLY - before AND after the first TURN."""
            info = tk.Label(parent, text=("ⓘ INFO" if compact else "INFO"),
                            font=(_BODY, 8, "bold"), bg="#241a3a", fg="#c4b5fd",
                            padx=(10 if compact else 16), pady=(4 if compact else 6),
                            cursor="hand2")
            info.bind("<Button-1>", lambda e=None: _net_dialog())
            info.bind("<Enter>", lambda e=None: info.config(bg="#2f2150"))
            info.bind("<Leave>", lambda e=None: info.config(bg="#241a3a"))
            return info

        def _render_net_widget():
            box = _net_box.get("c")
            try:
                if not box or not box.winfo_exists():
                    return
            except Exception:
                return
            for w in box.winfo_children():
                w.destroy()
            from core import network as _net
            if _net.telemetry_touched():
                # After the first TURN: ON/OFF toggle PLUS a permanent INFO button,
                # so the resource/data dialog is always one click away.
                _ToggleSquare(box, _net.telemetry_enabled(), _on_quick_toggle, bg=BG)
                _make_info_btn(box, compact=True).pack(side="right", padx=(0, 8))
            else:
                # Before the first TURN: a prominent INFO button only.
                _make_info_btn(box, compact=False).pack(side="right")

        def _net_dialog():
            from core import network as _net
            try:
                from utils.i18n import get_lang
                _pl = get_lang() == "pl"
            except Exception:
                _pl = False

            def L(en, plt):
                return plt if _pl else en

            import json as _json
            try:
                from core import telemetry
                payload_txt = _json.dumps(telemetry.build_payload(""), indent=2,
                                          ensure_ascii=False)
            except Exception:
                payload_txt = "{}"

            dlg = tk.Toplevel(card)
            dlg.title(L("Anonymous telemetry", "Anonimowa telemetria"))
            dlg.configure(bg="#0a0e14")
            dlg.resizable(False, False)
            try:
                dlg.transient(card.winfo_toplevel())
                dlg.grab_set()
            except Exception:
                pass

            wrap = tk.Frame(dlg, bg="#0a0e14", padx=20, pady=16)
            wrap.pack(fill="both", expand=True)
            tk.Label(wrap, text="📊 " + L("Anonymous telemetry", "Anonimowa telemetria"),
                     font=(_HDR, 14, "bold"), bg="#0a0e14", fg="#f3e8ff",
                     anchor="w").pack(fill="x")
            tk.Label(wrap, text=L(
                "PC Workman shares an anonymous snapshot that helps improve the app. "
                "Turn it here anytime, OFF means zero "
                "network traffic.",
                "PC Workman wysyła anonimowy zrzut, który pomaga ulepszać program. "
                "Włączysz tutaj w każdej chwili, a WYŁ oznacza "
                "zero ruchu sieciowego."),
                font=(_BODY, 9), bg="#0a0e14", fg="#9ca3af", anchor="w",
                justify="left", wraplength=470).pack(fill="x", pady=(8, 12))

            for en, plt in [
                ("Anonymous - a one-way hash of a random number, never your name, machine or IP.",
                 "Anonimowo - jednokierunkowy skrót losowej liczby, nigdy nazwa, maszyna ani IP."),
                ("Minimal - hardware models, screen sizes, Windows and app version only, at most once "
                 "a day. No load, no usage time, no files, no process names, no content.",
                 "Minimalnie - tylko modele sprzętu, rozmiary ekranów, wersja Windows i programu, najwyżej "
                 "raz dziennie. Bez obciążenia, czasu używania, plików, nazw procesów i treści."),
                ("Verifiable - the exact data is shown below, the code is open-source, "
                 "and OFF means zero traffic (check with a firewall).",
                 "Sprawdzalnie - dokładne dane masz niżej, kod jest open-source, a WYŁ "
                 "= zero ruchu (sprawdź firewallem)."),
                ("Reversible - turn it off anytime.",
                 "Odwracalnie - wyłączysz w każdej chwili."),
            ]:
                rf = tk.Frame(wrap, bg="#0a0e14")
                rf.pack(fill="x", pady=1)
                tk.Label(rf, text="✓", font=(_BODY, 9, "bold"), bg="#0a0e14",
                         fg="#22c55e").pack(side="left", anchor="n", padx=(0, 6))
                tk.Label(rf, text=L(en, plt), font=(_BODY, 8), bg="#0a0e14",
                         fg="#cbd5e1", anchor="w", justify="left",
                         wraplength=440).pack(side="left", fill="x")

            tk.Label(wrap, text=L("Exactly what is sent:",
                     "Dokładnie to, co jest wysyłane:"),
                     font=(_BODY, 8, "bold"), bg="#0a0e14", fg="#8d97a8",
                     anchor="w").pack(fill="x", pady=(12, 4))
            box = tk.Text(wrap, height=11, width=58, font=(_MONO, 8), bg="#06080d",
                          fg="#86efac", bd=0, padx=8, pady=6, wrap="none")
            box.insert("1.0", payload_txt)
            box.config(state="disabled")
            box.pack(fill="x")

            btns = tk.Frame(wrap, bg="#0a0e14")
            btns.pack(fill="x", pady=(14, 0))
            close = tk.Label(btns, text=L("Close", "Zamknij"),
                             font=(_BODY, 9, "bold"), bg="#1a1f2e", fg="#9ca3af",
                             padx=16, pady=8, cursor="hand2")
            close.pack(side="left")
            close.bind("<Button-1>", lambda e=None: dlg.destroy())

            turn = tk.Label(btns, font=(_BODY, 10, "bold"), padx=22, pady=8,
                            cursor="hand2")
            turn.pack(side="right")

            def _paint_turn():
                if not _net.telemetry_touched():
                    turn.config(text="TURN", bg="#7c3aed", fg="#ffffff")
                elif _net.telemetry_enabled():
                    turn.config(text="ON", bg="#166534", fg="#86efac")
                else:
                    turn.config(text="OFF", bg="#3a1010", fg="#fca5a5")

            def _do_turn(_=None):
                new = not _net.telemetry_enabled()
                _net.set_network(new, new)
                _net.set_touched()
                _paint_turn()
                _render_net_widget()
                if new:
                    _kick_send()

            turn.bind("<Button-1>", _do_turn)
            _paint_turn()

            dlg.update_idletasks()
            try:
                top = card.winfo_toplevel()
                x = top.winfo_rootx() + (top.winfo_width() - dlg.winfo_width()) // 2
                y = top.winfo_rooty() + (top.winfo_height() - dlg.winfo_height()) // 2
                dlg.geometry(f"+{max(x, 0)}+{max(y, 0)}")
            except Exception:
                pass
            dlg.wait_window()

        def _build_net_widget(r):
            c = tk.Frame(r, bg=BG)
            c.pack(side="right")
            _net_box["c"] = c
            _render_net_widget()
            return c

        _setting_row(
            card,
            _t("settings.general.internet_label"),
            _t("settings.general.internet_desc"),
            right_widget_factory=_build_net_widget,
            separator=True,
            bg=BG, border=BD,
        )

        # ── 2. Restart Turbo Settings (RESET button) ──────────────────────────
        def _build_reset_btn(row):
            btn = tk.Label(
                row, text=_t("settings.general.reset_btn"),
                font=(_MONO, 8, "bold"),
                bg="#3b0014", fg="#f43f5e",
                padx=10, pady=5, cursor="hand2",
                relief="flat",
                highlightthickness=1,
                highlightbackground="#be123c",
            )
            btn.pack(side="right", padx=(8, 0))

            def _do_reset():
                for k in ("turbo_idle_seconds", "turbo_auto_power_plan",
                          "turbo_restore_on_exit"):
                    self._settings.pop(k, None)
                _save_settings(self._settings)
                btn.config(text=_t("settings.general.reset_done"), fg="#10b981",
                           highlightbackground="#10b981")
                btn.after(2200, lambda: btn.config(
                    text=_t("settings.general.reset_btn"), fg="#f43f5e",
                    highlightbackground="#be123c",
                ))

            btn.bind("<Button-1>", lambda e=None: _do_reset())
            btn.bind("<Enter>",    lambda e=None: btn.config(bg="#5c001e"))
            btn.bind("<Leave>",    lambda e=None: btn.config(bg="#3b0014"))

        _setting_row(
            adv,
            _t("settings.general.reset_label"),
            _t("settings.general.reset_desc"),
            right_widget_factory=_build_reset_btn,
            separator=True,
            bg=BG, border=BD,
        )

        # ── 3. Launch at Windows startup ──────────────────────────────────────
        # The switch shows what Windows will really do (the Run value), not a
        # flag that may be stale; core/autostart.py owns the value (2.0.0).
        try:
            from core import autostart as _autostart
            at_startup = _autostart.is_enabled()
        except Exception:
            _autostart = None
            at_startup = self._settings.get("launch_at_startup", False)

        def _on_startup(v):
            self._settings["launch_at_startup"] = v
            self._settings["launch_at_startup_user_off"] = not v
            if _autostart is not None:
                _autostart.set_enabled(v, by_user=True)
            else:
                _save_settings(self._settings)

        # The Store version starts with Windows through the package's own startup
        # task (AppxManifest: windows.startupTask), which Windows lets only the
        # user switch on. A Run value written from the package would land in its
        # private registry and do nothing (2026-11-30).
        try:
            from utils.install_kind import is_store as _is_store
            _store = _is_store()
        except Exception:
            _store = False

        def _store_button(r):
            b = tk.Label(r, text=_t("settings.general.startup_store_btn", default="Open"),
                         font=(_BODY, 8, "bold"), bg="#1e2a3d", fg="#e0f2fe", padx=12, pady=4, cursor="hand2")

            def _open(_e=None):
                try:
                    os.startfile("ms-settings:startupapps")
                except Exception:
                    try:
                        from utils.install_kind import open_task_manager_startup
                        open_task_manager_startup()
                    except Exception:
                        pass
            b.bind("<Button-1>", _open)
            return b

        _setting_row(
            card,
            _t("settings.general.startup_label"),
            _t("settings.general.startup_store_desc",
               default="In the Store version Windows switches this on: Settings > Apps > Startup, PC Workman.")
            if _store else _t("settings.general.startup_desc"),
            right_widget_factory=_store_button if _store else (lambda r: _ToggleSquare(r, at_startup, _on_startup, bg=BG)),
            separator=True,
            bg=BG, border=BD,
        )

        # ── 3a. Run as administrator (asks via UAC at next launch) ────────────
        as_admin = self._settings.get("run_as_admin", False)

        def _on_admin(v):
            self._settings["run_as_admin"] = v
            _save_settings(self._settings)

        _setting_row(
            adv,
            _t("settings.general.admin_label", default="Uruchamiaj jako administrator"),
            _t("settings.general.admin_desc",
               default="Przy starcie poproś o podniesienie uprawnień (UAC). "
                       "Potrzebne dla wpisów HKLM, niektórych usług i planów zasilania. "
                       "Nie dotyczy instalacji z Microsoft Store."),
            right_widget_factory=lambda r: _ToggleSquare(r, as_admin, _on_admin, bg=BG),
            separator=True,
            bg=BG, border=BD,
        )

        # ── 3a2. Diagnostic console at startup (2026-11-15) ──────────────────
        # Next to the other "what happens at launch" options. ON: the console
        # shows the startup live and closes by itself 3 s after the window is
        # ready. Read by startup.py before the first print, so it applies from
        # the next launch.
        show_console = self._settings.get("show_startup_console", False)

        def _on_console(v):
            self._settings["show_startup_console"] = bool(v)
            _save_settings(self._settings)

        _setting_row(
            adv,
            _t("settings.general.console_label",
               default="Show diagnostic console at startup"),
            _t("settings.general.console_desc",
               default="Shows what PC Workman loads while it starts. Closes "
                       "by itself 3 seconds after the window is ready. "
                       "Applies from the next launch."),
            right_widget_factory=lambda r: _ToggleSquare(r, show_console,
                                                         _on_console, bg=BG),
            separator=True,
            bg=BG, border=BD,
        )

        # ── 3b. Create desktop shortcut ───────────────────────────────────────
        # Store/MSIX installs live in WindowsApps where users can't right-click
        # -> "create shortcut", so we do it for them. Works for the ZIP .exe and
        # dev runs too. MSIX needs the AUMID link (shell:AppsFolder\PFN!AppId).
        def _create_desktop_shortcut() -> bool:
            """Normal shortcut. Logic lives in utils/shortcuts.py (one place:
            the Store AUMID was wrong here once and the shortcut opened
            nothing)."""
            try:
                from utils.shortcuts import create_shortcut
                return create_shortcut()
            except Exception:
                return False

        def _create_admin_shortcut():
            """Elevated shortcut. Returns (ok, note); note == 'store' means the
            install is packaged and Windows will not elevate it that way."""
            try:
                from utils.shortcuts import create_admin_shortcut
                return create_admin_shortcut()
            except Exception:
                return False, "error"

        def _build_shortcut_btn(row):
            btn = tk.Label(
                row, text=_t("settings.general.shortcut_btn", default="Utwórz"),
                font=(_MONO, 8, "bold"),
                bg="#001a2e", fg="#38bdf8",
                padx=10, pady=5, cursor="hand2",
                relief="flat", highlightthickness=1,
                highlightbackground="#0369a1",
            )
            btn.pack(side="right", padx=(8, 0))

            def _do(_=None):
                ok = _create_desktop_shortcut()
                if ok:
                    btn.config(text=_t("settings.general.shortcut_done",
                                       default="✓ Skrót na pulpicie"),
                               fg="#10b981", highlightbackground="#10b981")
                else:
                    btn.config(text=_t("settings.general.shortcut_fail",
                                       default="Nie udało się"),
                               fg="#f43f5e", highlightbackground="#be123c")
                btn.after(2600, lambda: btn.config(
                    text=_t("settings.general.shortcut_btn", default="Utwórz"),
                    fg="#38bdf8", highlightbackground="#0369a1"))

            btn.bind("<Button-1>", _do)
            return btn

        _setting_row(
            card,
            _t("settings.general.shortcut_label", default="Skrót na pulpicie"),
            _t("settings.general.shortcut_desc",
               default="Utwórz klasyczny skrót do PC Workmana na pulpicie "
                       "(działa też dla instalacji z Microsoft Store)."),
            right_widget_factory=_build_shortcut_btn,
            separator=True,
            bg=BG, border=BD,
        )

        # ── 4. Auto-hide sidebar ──────────────────────────────────────────────
        auto_hide = self._settings.get("sidebar_auto_hide", False)

        def _on_auto_hide(v):
            self._settings["sidebar_auto_hide"] = v
            _save_settings(self._settings)
            # Wire live to sidebar if app reference is available
            sidebar = getattr(self._app, "sidebar", None)
            if sidebar and hasattr(sidebar, "set_auto_hide"):
                sidebar.set_auto_hide(v)

        _setting_row(
            card,
            _t("settings.general.autohide_label"),
            _t("settings.general.autohide_desc"),
            right_widget_factory=lambda r: _ToggleSquare(r, auto_hide, _on_auto_hide, bg=BG),
            separator=True,
            bg=BG, border=BD,
        )

        # ── 4b. Hide the sidebar on the Optimization Center (2026-11-20) ─────
        opt_hide = self._settings.get("optimization_hide_sidebar", True)

        def _on_opt_hide(v):
            self._settings["optimization_hide_sidebar"] = v
            _save_settings(self._settings)

        _setting_row(
            adv,
            _t("settings.general.opt_autohide_label"),
            _t("settings.general.opt_autohide_desc"),
            right_widget_factory=lambda r: _ToggleSquare(r, opt_hide, _on_opt_hide, bg=BG),
            separator=True,
            bg=BG, border=BD,
        )

        # ── 5. Temperature unit ───────────────────────────────────────────────
        temp_unit = self._settings.get("temp_unit", "C")

        def _on_temp_unit(code):
            self._settings["temp_unit"] = code
            _save_settings(self._settings)

        def _temp_right(row):
            _LangSelector(row, temp_unit,
                          [("C", "°C", True), ("F", "°F", True)],
                          on_change=_on_temp_unit)

        _setting_row(
            card,
            _t("settings.general.temp_unit_label"),
            _t("settings.general.temp_unit_desc"),
            right_widget_factory=_temp_right,
            separator=False,
            bg=BG, border=BD,
        )

        # ── 6. Debug Control Center (bordeaux special row) ────────────────────
        debug_outer = tk.Frame(adv, bg="#1a0008")   # bordeaux-tinted outer strip
        debug_outer.pack(fill="x")

        # Left bordeaux accent bar
        tk.Frame(debug_outer, bg="#be123c", width=3).pack(side="left", fill="y")

        debug_inner = tk.Frame(debug_outer, bg="#140006")
        debug_inner.pack(fill="both", expand=True)

        debug_row = tk.Frame(debug_inner, bg="#140006")
        debug_row.pack(fill="x", padx=12, pady=6)

        left_d = tk.Frame(debug_row, bg="#140006")
        left_d.pack(side="left", fill="both", expand=True)

        tk.Label(
            left_d, text=_t("settings.general.debug_label"),
            font=(_BODY, 9, "bold"),
            bg="#140006", fg="#fca5a5", anchor="w",
        ).pack(anchor="w")
        tk.Label(
            left_d, text=_t("settings.general.debug_desc"),
            font=(_BODY, 7),
            bg="#140006", fg="#a84a5e", anchor="w",
        ).pack(anchor="w")

        btn_dbg = tk.Label(
            debug_row, text=_t("settings.general.debug_btn"),
            font=(_BODY, 8, "bold"),
            bg="#3b0000", fg="#ef4444",
            padx=10, pady=5, cursor="hand2",
            relief="flat",
            highlightthickness=1, highlightbackground="#7f1d1d",
        )
        btn_dbg.pack(side="right")
        btn_dbg.bind("<Button-1>", lambda e=None: self._open_debug_center())
        btn_dbg.bind("<Enter>", lambda e=None: btn_dbg.config(bg="#5c0000"))
        btn_dbg.bind("<Leave>", lambda e=None: btn_dbg.config(bg="#3b0000"))

    # ── TURBO ─────────────────────────────────────────────────────────────────

    def _build_turbo(self, parent: tk.Widget):
        tk.Label(parent, text=_t("settings.section.turbo").upper(), font=(_BODY, 7, "bold"), bg=parent.cget("bg"),
                 fg=_WARN, anchor="w").pack(fill="x", padx=12, pady=(10, 3))
        card = _card(parent)

        idle_s = self._settings.get("turbo_idle_seconds", 300)

        def _on_threshold(val):
            self._settings["turbo_idle_seconds"] = val
            _save_settings(self._settings)
            try:
                from core.turbo_manager import turbo_processes  # noqa
                # was `_idle_seconds`, an attribute nothing reads: the
                # setting was saved and never applied
                turbo_processes.idle_threshold = int(val)
            except Exception:
                pass

        _setting_row(card, _t("settings.turbo.threshold_label"),
                     _t("settings.turbo.threshold_desc"),
                     right_widget_factory=lambda r: _ThresholdChips(r, idle_s, _on_threshold))

        auto_pp = self._settings.get("turbo_auto_power_plan", True)

        def _on_auto_pp(v):
            self._settings["turbo_auto_power_plan"] = v
            _save_settings(self._settings)

        _setting_row(card, _t("settings.turbo.power_plan_label"),
                     _t("settings.turbo.power_plan_desc"),
                     right_widget_factory=lambda r: _TogglePill(r, auto_pp, _on_auto_pp))

        restore_svcs = self._settings.get("turbo_restore_on_exit", True)

        def _on_restore(v):
            self._settings["turbo_restore_on_exit"] = v
            _save_settings(self._settings)

        _setting_row(card, _t("settings.turbo.restore_label"),
                     _t("settings.turbo.restore_desc"),
                     right_widget_factory=lambda r: _TogglePill(r, restore_svcs, _on_restore),
                     separator=False)

    # ── hck_GPT (AI section, indigo theme) ───────────────────────────────────

    def _build_hck_gpt(self, parent: tk.Widget):
        card = _card(parent)

        # ── Which engine answers: CORE, or Ollama for open questions ─────────
        ollama_outer = tk.Frame(card, bg="#2e1065")   # vivid violet accent border
        ollama_outer.pack(fill="x", padx=1, pady=(0, 0))

        ollama_card = tk.Frame(ollama_outer, bg="#0f0a28")
        ollama_card.pack(fill="x", padx=1, pady=1)

        # Dual top bar: indigo + fuchsia
        tk.Frame(ollama_card, bg="#4f46e5", height=1).pack(fill="x")
        tk.Frame(ollama_card, bg="#7c3aed", height=1).pack(fill="x")

        ollama_row = tk.Frame(ollama_card, bg="#0f0a28")
        ollama_row.find = (_t("settings.hck_gpt.ollama_label"), _t("settings.hck_gpt.ollama_desc"))
        ollama_row.pack(fill="x", padx=12, pady=(8, 8))

        left_o = tk.Frame(ollama_row, bg="#0f0a28")
        left_o.pack(side="left", fill="both", expand=True)

        # Title + badge
        title_row = tk.Frame(left_o, bg="#0f0a28")
        title_row.pack(anchor="w")

        tk.Label(
            title_row, text=_t("settings.hck_gpt.ollama_label"),
            font=(_BODY, 9, "bold"),
            bg="#0f0a28", fg="#a5b4fc", anchor="w",
        ).pack(side="left")

        tk.Label(
            title_row, text=f" {_t('settings.hck_gpt.ollama_badge_local')} ",
            font=(_BODY, 7, "bold"),
            bg="#1e40af", fg="#bfdbfe",
            padx=5, pady=1,
        ).pack(side="left", padx=(7, 0))

        tk.Label(
            left_o,
            text=_t("settings.hck_gpt.ollama_desc"),
            font=(_BODY, 7),
            bg="#0f0a28", fg="#a5b4fc",
            anchor="w", justify="left",
            wraplength=340,
        ).pack(anchor="w", pady=(4, 0))
        state = tk.Label(left_o, text=_t("settings.hck_gpt.ollama_checking"), font=(_BODY, 7, "bold"),
                         bg="#0f0a28", fg="#94a3b8", anchor="w", justify="left", wraplength=340)
        state.pack(anchor="w", pady=(4, 0))
        self._engine_state = state

        def _paint(st):
            if not st or not state.winfo_exists():
                return
            on = st["choice"] == "ollama"
            key, col = ("ready", "#4ade80") if st["model"] else (("no_model" if st["running"] else "absent"), "#94a3b8")
            if on:
                key, col = ("on", "#4ade80") if st["model"] else (key + "_on", "#fbbf24")
            state.config(text=_t("settings.hck_gpt.ollama_" + key, model=st["model"]), fg=col)

        def _look():
            from hck_gpt.engine.hybrid_engine import hybrid_engine
            return hybrid_engine.look()

        def _on_engine(v):
            from hck_gpt.engine.hybrid_engine import hybrid_engine
            from ui import bg
            hybrid_engine.choose("ollama" if v else "core")
            self._settings["gpt_engine"] = "ollama" if v else "core"
            state.config(text=_t("settings.hck_gpt.ollama_checking"), fg="#94a3b8")
            bg.run(state, _look, _paint)
        from hck_gpt.engine.hybrid_engine import engine_choice
        self._engine_toggle = _ToggleSquare(ollama_row, engine_choice() == "ollama", _on_engine, bg="#0f0a28")
        from ui import bg as _bg
        _bg.run(state, _look, _paint)

        # Thin separator after Ollama row
        tk.Frame(card, bg=_AI_BD, height=1).pack(fill="x", padx=10, pady=(4, 0))

        # ── Regular AI rows ───────────────────────────────────────────────────
        def _ai_row(lbl, sub, key, default, last=False):
            val = self._settings.get(key, default)

            def _on_change(v):
                self._settings[key] = v
                _save_settings(self._settings)

            _setting_row(
                card, lbl, sub,
                right_widget_factory=lambda r: _ToggleSquare(r, val, _on_change, bg=_AI_BG),
                separator=not last,
                bg=_AI_BG, border=_AI_BD,
            )

        mode_val = self._settings.get("gpt_proactive_mode", "balanced")

        def _on_mode(value):
            self._settings["gpt_proactive_mode"] = value
            _save_settings(self._settings)

        _setting_row(
            self._speaks,
            _t("settings.hck_gpt.mode_label"),
            _t("settings.hck_gpt.mode_desc"),
            right_widget_factory=lambda row: _SensitivityChips(
                row, mode_val, _on_mode, bg=_PANEL,
                options=[
                    ("quiet", _t("settings.hck_gpt.mode_quiet")),
                    ("balanced", _t("settings.hck_gpt.mode_balanced")),
                    ("companion", _t("settings.hck_gpt.mode_companion")),
                ],
            ),
            separator=True,
            bg=_PANEL, border=_BORDER,
        )

        _ai_row(
            _t("settings.hck_gpt.proactive_label"),
            _t("settings.hck_gpt.proactive_desc"),
            "gpt_proactive_alerts", True,
        )
        _ai_row(
            _t("settings.hck_gpt.morning_label"),
            _t("settings.hck_gpt.morning_desc"),
            "gpt_morning_brief", True,
        )
        _ai_row(
            _t("settings.hck_gpt.spike_label"),
            _t("settings.hck_gpt.spike_desc"),
            "gpt_process_spike", True,
        )
        _ai_row(
            _t("settings.hck_gpt.curiosity_label"),
            _t("settings.hck_gpt.curiosity_desc"),
            "gpt_curiosity", True,
        )
        _ai_row(
            _t("settings.hck_gpt.digest_label"),
            _t("settings.hck_gpt.digest_desc"),
            "gpt_digest", True,
            last=True,
        )

    # ── Notifications ─────────────────────────────────────────────────────────

    def _build_notifications(self, parent: tk.Widget):
        card = _card(parent)

        sens_val = self._settings.get("alert_sensitivity", "normal")

        def _on_sens(v):
            self._settings["alert_sensitivity"] = v
            _save_settings(self._settings)

        _setting_row(
            self._speaks, _t("settings.notifications.sensitivity_label"),
            _t("settings.notifications.sensitivity_desc"),
            right_widget_factory=lambda r: _SensitivityChips(
                r, sens_val, _on_sens, bg=_PANEL,
                options=[
                    ("low",    _t("settings.notifications.sens_low")),
                    ("normal", _t("settings.notifications.sens_normal")),
                    ("high",   _t("settings.notifications.sens_high")),
                ],
            ),
            separator=False,
            bg=_PANEL, border=_BORDER,
        )

        rows = [
            ("toast_temp_spike",     _t("settings.notifications.temp_spike_label"),  _t("settings.notifications.temp_spike_desc"), True),
            ("toast_ram_pressure",   _t("settings.notifications.ram_label"),         _t("settings.notifications.ram_desc"),        True),
            ("toast_weekly_recap",   _t("settings.notifications.weekly_label"),      _t("settings.notifications.weekly_desc"),     True),
            ("toast_new_process",    _t("settings.notifications.new_proc_label"),    _t("settings.notifications.new_proc_desc"),   False),
            ("toast_gaming_recap",   _t("settings.notifications.gaming_label"),      _t("settings.notifications.gaming_desc"),     True),
            ("gaming_launch_toast",  _t("settings.notifications.gaming_launch_label", default="Gaming launch reminders"),
                                     _t("settings.notifications.gaming_launch_desc",  default='Subtle 2s tip when a game starts - "Good luck!", custom messages per game'),
                                     True),
        ]

        for i, (key, label, sub, default) in enumerate(rows):
            val     = self._settings.get(key, default)
            is_last = (i == len(rows) - 1)

            def _make_handler(k):
                def handler(v):
                    self._settings[k] = v
                    _save_settings(self._settings)
                return handler

            def _make_right(v, cb, bg=_PANEL):
                def factory(row):
                    _ToggleSquare(row, v, on_change=cb, bg=bg)
                return factory

            _setting_row(card, label, sub,
                         right_widget_factory=_make_right(val, _make_handler(key)),
                         separator=not is_last,
                         bg=_PANEL, border=_BORDER)

    # ── Data & Privacy ────────────────────────────────────────────────────────

    def _build_data_privacy(self, parent: tk.Widget):
        card = _card(parent)

        _setting_row(card, _t("settings.data_privacy.retention_label"),
                     _t("settings.data_privacy.retention_desc"),
                     separator=True)

        # every approved change in one place, with UNDO (2026-11-22)
        def _changes_right(row):
            btn = tk.Label(
                row, text=_t("settings.data_privacy.changes_btn", "Open list"),
                font=(_BODY, 8, "bold"),
                bg=_ACCENT2, fg="#ffffff",
                padx=10, pady=3, cursor="hand2", relief="flat",
            )
            btn.pack(side="right", padx=(8, 0))

            def _open(e=None):
                try:
                    from ui.components.changes_window import open_changes
                    open_changes(row.winfo_toplevel(), "gpt")
                except Exception as exc:
                    print(f"[Settings] changes: {exc}")
            btn.bind("<Button-1>", _open)

        # the raw data viewer (2026-11-22, ui/components/data_viewer.py)
        def _viewer_right(row):
            btn = tk.Label(
                row, text=_t("settings.data_privacy.viewer_btn", "Open viewer"),
                font=(_BODY, 8, "bold"),
                bg=_ACCENT2, fg="#ffffff",
                padx=10, pady=3, cursor="hand2", relief="flat",
            )
            btn.pack(side="right", padx=(8, 0))

            def _open(e=None):
                try:
                    from ui.components.data_viewer import open_viewer
                    open_viewer(row.winfo_toplevel(), "chat")
                except Exception as exc:
                    print(f"[Settings] viewer: {exc}")
            btn.bind("<Button-1>", _open)

        _setting_row(card, _t("settings.data_privacy.viewer_label", "Data viewer"),
                     _t("settings.data_privacy.viewer_desc", "Raw data PC Workman keeps, each with its file."),
                     right_widget_factory=_viewer_right)

        _setting_row(card, _t("settings.data_privacy.changes_label", "Approved changes"),
                     _t("settings.data_privacy.changes_desc", "hck_GPT's suggestions with UNDO and every startup entry that is off."),
                     right_widget_factory=_changes_right)

        def _export_right(row):
            btn = tk.Label(
                row, text=_t("settings.data_privacy.export_btn"),
                font=(_BODY, 8, "bold"),
                bg=_ACCENT2, fg="#ffffff",
                padx=10, pady=3, cursor="hand2", relief="flat",
            )
            btn.pack(side="right", padx=(8, 0))
            btn.bind("<Button-1>", lambda e=None: self._export_data())

        _setting_row(card, _t("settings.data_privacy.export_label"),
                     _t("settings.data_privacy.export_desc"),
                     right_widget_factory=_export_right)

        def _reset_right(row):
            btn = tk.Label(
                row, text=_t("settings.data_privacy.reset_btn"),
                font=(_BODY, 8, "bold"),
                bg=_DANGER, fg="#ffffff",
                padx=10, pady=3, cursor="hand2", relief="flat",
            )
            btn.pack(side="right", padx=(8, 0))
            btn.bind("<Button-1>", lambda e=None: self._confirm_reset(row.winfo_toplevel()))

        _setting_row(card, _t("settings.data_privacy.reset_label"),
                     _t("settings.data_privacy.reset_desc"),
                     right_widget_factory=_reset_right, separator=False)

    # ── About ─────────────────────────────────────────────────────────────────

    def _build_about(self, parent: tk.Widget):
        _section_header(parent, _t("settings.section.about"), accent=_MUTED)
        card = _card(parent)

        # the number comes from utils/app_version.py; the locale held "1.7.4"
        # for months (2026-11-17)
        try:
            from utils.app_version import APP_VERSION as _V
        except Exception:
            _V = "?"
        # 2.0.0: a button that opens the update dialog, which asks before it
        # goes online to compare with GitHub's newest release
        def _upd_right(row):
            lbl = tk.Label(
                row, text=_t("settings.about.update_btn", default="Check for updates  ▶"),
                font=(_BODY, 8, "bold"), bg="#065f46", fg="#ecfdf5",
                padx=10, pady=3, cursor="hand2",
            )
            lbl.pack(side="right", padx=(8, 0))
            lbl.bind("<Button-1>", lambda e=None: self._open_update_dialog(row))

        _setting_row(card, _t("settings.about.app_label"),
                     _t("settings.about.app_desc").replace("{version}", _V),
                     right_widget_factory=_upd_right)
        _setting_row(card, _t("settings.about.author_label"), _t("settings.about.author_desc"))

        def _gh_right(row):
            lbl = tk.Label(
                row, text=_t("settings.about.github_btn"),
                font=(_BODY, 8, "bold"),
                bg=_PANEL, fg=_ACCENT2,
                padx=0, cursor="hand2",
            )
            lbl.pack(side="right", padx=(8, 0))
            lbl.bind("<Button-1>", lambda e=None: self._open_github())

        _setting_row(card, _t("settings.about.source_label"),
                     _t("settings.about.source_desc"),
                     right_widget_factory=_gh_right)

        # reviews: always here for who looks for it (core/review_ask.py)
        def _review_right(row):
            from core import review_ask
            b = tk.Label(row, text=_t("settings.about.review_btn"), font=(_BODY, 8, "bold"),
                         bg=_PANEL, fg=_ACCENT2, cursor="hand2")
            b.pack(side="right", padx=(8, 0))
            b.bind("<Button-1>", lambda e=None: review_ask.open_page())
        _setting_row(card, _t("settings.about.review_label"), _t("settings.about.review_desc"),
                     right_widget_factory=_review_right, separator=False)

    def _open_debug_center(self) -> None:
        """Until 2.0.0 this button asked for a key and always refused."""
        app = getattr(self, "app", None) or getattr(self, "_app", None)
        if app is not None:
            app._switch_to_page("debug_center")

    # ── Actions ───────────────────────────────────────────────────────────────

    def _export_data(self):
        import tkinter.filedialog as fd
        import shutil

        # APP_DIR: in the exe __file__ is inside _internal, where no logs are
        # written, so "Export" copied nothing (found 2026-11-15)
        data_dir = os.path.join(_APP_DIR, "data", "logs")
        dest = fd.askdirectory(title="Export logs to folder…")
        if dest:
            try:
                for fname in ("raw_usage.csv", "minute_avg.csv"):
                    src = os.path.join(data_dir, fname)
                    if os.path.exists(src):
                        shutil.copy2(src, dest)
            except Exception as exc:
                print(f"[Settings] Export error: {exc}")

    def _confirm_reset(self, root: tk.Tk):
        dlg = tk.Toplevel(root)
        dlg.title(_t("settings.data_privacy.confirm_title"))
        dlg.configure(bg="#0a0d13")
        dlg.resizable(False, False)
        dlg.grab_set()

        w, h = 360, 160
        dlg.geometry(f"{w}x{h}+{root.winfo_rootx() + 60}+{root.winfo_rooty() + 80}")

        tk.Label(dlg, text=_t("settings.data_privacy.confirm_question"),
                 font=(_BODY, 13, "bold"), bg="#0a0d13", fg=_TEXT,
                 padx=24, pady=18).pack(anchor="w")
        tk.Label(dlg, text=_t("settings.data_privacy.confirm_body"),
                 font=(_BODY, 9), bg="#0a0d13", fg=_MUTED,
                 wraplength=310, padx=24).pack(anchor="w")

        btn_row = tk.Frame(dlg, bg="#0a0d13")
        btn_row.pack(side="bottom", fill="x", padx=24, pady=16)

        tk.Label(btn_row, text=_t("common.cancel"), font=(_BODY, 10, "bold"),
                 bg=_BORDER, fg=_TEXT, padx=16, pady=6,
                 cursor="hand2").pack(side="right", padx=4)
        btn_row.winfo_children()[-1].bind("<Button-1>", lambda e=None: dlg.destroy())

        def _do_reset():
            self._reset_data()
            dlg.destroy()

        tk.Label(btn_row, text=_t("settings.data_privacy.reset_btn"), font=(_BODY, 10, "bold"),
                 bg=_DANGER, fg="#ffffff", padx=16, pady=6,
                 cursor="hand2").pack(side="right", padx=4)
        btn_row.winfo_children()[-1].bind("<Button-1>", lambda e=None: _do_reset())

    def _reset_data(self):
        # APP_DIR, see _export_data: in the exe "Reset" deleted nothing
        base = _APP_DIR
        to_clear = [
            os.path.join(base, "data", "logs", "raw_usage.csv"),
            os.path.join(base, "data", "logs", "minute_avg.csv"),
            os.path.join(base, "data", "process_info", "process_statistics.json"),
        ]
        for path in to_clear:
            try:
                if os.path.exists(path):
                    os.remove(path)
            except Exception:
                pass
        print("[Settings] Data reset complete.")

    def _open_update_dialog(self, w=None):
        app = getattr(self, "app", None) or getattr(self, "_app", None)
        if app is not None and hasattr(app, "_show_update_dialog"):
            app._show_update_dialog(w)

    def _open_github(self):
        import webbrowser
        webbrowser.open("https://github.com/HuckleR2003/PC_Workman_HCK")
