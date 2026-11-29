# hck_gpt/panel.py

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
from ui.theme import THEME
import time
import re
from import_core import register_component, STATUS_OK

try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"

try:
    from hck_gpt.chat_handler import ChatHandler
    HAS_CHAT_HANDLER = True
except ImportError:
    HAS_CHAT_HANDLER = False
    print("[hck_GPT] ChatHandler not available")

try:
    from hck_gpt.memory.proactive_monitor import proactive_monitor
    HAS_PROACTIVE = True
except Exception:
    HAS_PROACTIVE = False

try:
    from utils.i18n import get_lang as _i18n_get_lang, set_lang as _i18n_set_lang, register_on_change as _i18n_register
    HAS_I18N = True
except ImportError:
    HAS_I18N = False
    def _i18n_get_lang(): return "en"
    def _i18n_set_lang(_): pass
    def _i18n_register(_): pass

# process library and tooltip
try:
    from hck_gpt.process_library import process_library
    from hck_gpt.tooltip import ProcessTooltip
    HAS_PROCESS_LIBRARY = True
except ImportError:
    HAS_PROCESS_LIBRARY = False
    print("[hck_GPT] Process library not available")

# Send button - pure bordeaux terminal style  "> SEND >"
_SB_BG_N   = "#0e0006"   # very dark bordeaux background
_SB_BG_H   = "#3b0014"   # hover - mid bordeaux
_SB_BG_P   = "#5c0020"   # press - richer bordeaux
_SB_FG_N   = "#9f1239"   # text normal  (rose-900)
_SB_FG_H   = "#f43f5e"   # text hover   (rose-500)
_SB_FG_P   = "#ffffff"   # text press   (white flash)
_SB_BD_N   = "#4c0519"   # border normal
_SB_BD_H   = "#be123c"   # border hover


# ── Component / hardware-brand highlighter ────────────────────────────────────
# When a bot message names a real device or brand (Intel, RTX 4070, DDR5,
# Samsung, Ryzen…), the matched token is tagged "purple" so hardware pops out
# visually in chat. Curated + distinctive tokens only - lookarounds (not \b) so
# it runs cleanly under Python re. Case-insensitive; model numbers attach to
# their family (e.g. "RTX 3060", "i5-10400F") so the whole name lights up.
_COMPONENT_RE = re.compile(
    r'(?<![\w])('
    # CPU vendors & families
    r'Intel|AMD|Ryzen|Threadripper|Xeon|Pentium|Celeron|Athlon|'
    r'Core\s?i[3579]|i[3579]-\d{3,5}[A-Za-z]{0,2}|'
    # GPU vendors & families (+ attached model numbers)
    r'NVIDIA|GeForce|Radeon|Quadro|'
    r'RTX\s?\d{3,4}\s?[A-Za-z]{0,4}|GTX\s?\d{3,4}\s?[A-Za-z]{0,4}|'
    r'RX\s?\d{3,4}\s?[A-Za-z]{0,3}|RTX|GTX|'
    # RAM
    r'DDR[2345]|LPDDR[2345]|'
    # Storage interface + brands
    r'NVMe|'
    r'Samsung|Kingston|Crucial|Corsair|Seagate|ADATA|Hynix|Micron|Toshiba|'
    r'Western\s?Digital|G\.Skill|'
    # Motherboard / vendor brands
    r'ASUS|ASRock|Gigabyte|MSI|Biostar'
    r')(?![\w])',
    re.IGNORECASE,
)


class HCKGPTPanel:
    def __init__(self, parent, width, collapsed_h=34, expanded_h=280, max_h=420):
        self.parent = parent
        self.width = width
        self.collapsed_h = collapsed_h
        self.expanded_h = expanded_h
        self.max_h = max_h
        self.total_h = collapsed_h + expanded_h
        self.current_mode = "normal"  # normal, maximized

        # Window-mode height scaling - the main window sets these when it
        # toggles maximized view (taller window → taller chat panel).
        self._h_scale_open = 1.0   # scales expanded_h (default open height)
        self._h_scale_max  = 1.0   # scales max_h (chat "Maximize" height)

        # Visibility gate - callable set by the main window; returns False on
        # pages that must not show the banner. Checked in _on_resize so a
        # stray <Configure>/deferred call can't resurrect a hidden panel.
        self._visibility_gate = None

        self.is_open = False
        self.animating = False
        self.after_id = None
        self.cursor_visible = True

        # Insight ticker state
        self._ticker_id = None
        self._last_greeting_session = 0
        self._banner_ticker_id = None

        # First hck_GPT: message gets brand badge ("hck_GPT" label) instead of time
        self._brand_badge_once = True

        # Active tip tracking - only 1 tip visible at a time
        self._tip_active = False

        # HOT alert strip - anti-spam state
        self._hot_active = False    # is the HOT strip currently shown?
        self._hot_msg    = ""       # current message text

        # Conversation turn counter - unique bg tag per Q&A pair
        self._turn_count = 0

        # UI language: "auto" | "en" | "pl"  (synced with global i18n)
        self._ui_lang = _i18n_get_lang()

        # Hook into global language changes (e.g. Settings page switch)
        _i18n_register(self._on_i18n_lang_changed)

        # chat handler
        self.chat_handler = ChatHandler() if HAS_CHAT_HANDLER else None

        # tooltip system
        self.tooltip = ProcessTooltip(parent) if HAS_PROCESS_LIBRARY else None

        # Proactive monitor - register thread-safe callbacks, then start
        if HAS_PROACTIVE:
            try:
                # push: tip messages -> _insert_tip (replaces previous tip, yellow badge)
                #        alert messages -> add_message (standard time badge)
                # The monitor calls these on ITS thread: they only fill a
                # mailbox (no Tk, no widgets held); the panel takes the
                # items on the UI thread (ui/bg.py, 2026-11-21).
                from ui import bg as _bg_ui
                _pm_box = _bg_ui.Mailbox()
                # push: tip messages -> _insert_tip (replaces previous tip, yellow badge)
                #        alert messages -> add_message (standard time badge)
                proactive_monitor.register_push(lambda msg, b=_pm_box: b.put(("push", msg)))
                # banner: updates the banner text silently
                proactive_monitor.register_banner(lambda st, b=_pm_box: b.put(("banner", st)))
                # hot: RAM/CPU/GPU critical -> HOT strip only, never to chat
                proactive_monitor.register_hot(lambda msg, b=_pm_box: b.put(("hot", msg)))
                proactive_monitor.register_hot_clear(lambda b=_pm_box: b.put(("hot_clear", None)))

                def _pm_item(item):
                    kind, val = item
                    if kind == "push":
                        self._insert_tip(val) if "\U0001f4a1" in val else self.add_message(val)
                    elif kind == "banner":
                        self._set_banner_status(val)
                    elif kind == "hot":
                        self._set_hot(val)
                    else:
                        self._clear_hot()
                _bg_ui.watch(parent, _pm_box, _pm_item, every_ms=300)
                proactive_monitor.start()
                # Sync language immediately so first alerts match panel language
                proactive_monitor.set_language(self._ui_lang)
            except Exception:
                pass

        register_component('hck_gpt.panel', self, STATUS_OK)

        # MAIN PANEL - starts off-screen below, slides up via _animate_initial_appearance()
        self.frame = tk.Frame(parent, bg=THEME["bg_panel"])
        self.frame.place(x=0, y=800, width=self.width, height=0)

        # ========== BANNER GRADIENT ==========
        self.banner = tk.Canvas(
            self.frame,
            height=self.collapsed_h,
            bd=0,
            highlightthickness=0
        )
        self.banner.pack(side="top", fill="x")

        self._draw_gradient_banner()

        # Left accent pulse bar (3px, UI layer - animated via itemconfig)
        self._left_bar = self.banner.create_rectangle(
            0, 0, 3, self.collapsed_h, fill="#7a0f20", outline="", tags="ui"
        )

        # AI badge (bordeaux square, left side)
        _bx = 10
        _by = self.collapsed_h // 2 - 9
        self.banner.create_rectangle(_bx, _by, _bx + 22, _by + 18,
                                      fill="#5c0f1a", outline="", tags="ui")
        self.banner.create_text(_bx + 11, _by + 9, text="AI",
                                 font=(_FONT_HEAVY, 7),
                                 fill="#ffffff", anchor="center", tags="ui")

        # Main text
        self.banner_text = self.banner.create_text(
            42, self.collapsed_h // 2,
            anchor="w",
            text="hck_GPT  -  Your PC Companion",
            font=(_FONT_UI, 9, "bold"),
            fill="#f0dde0",
            tags="ui"
        )

        # ONLINE badge: dark bordeaux rect + pulsing light-red text (right side)
        _oy = self.collapsed_h // 2
        _obx1 = self.width - 64
        _obx2 = self.width - 22
        self._online_rect = self.banner.create_rectangle(
            _obx1, _oy - 7, _obx2, _oy + 7,
            fill="#1e0508", outline="#5c0f1a", tags="ui"
        )
        self._online_lbl = self.banner.create_text(
            (_obx1 + _obx2) // 2, _oy,
            anchor="center",
            text="ONLINE",
            font=(_FONT_UI, 7, "bold"),
            fill="#ff5566",
            tags="ui"
        )

        # Arrow indicator
        self.banner_arrow = self.banner.create_text(
            self.width - 8, self.collapsed_h // 2,
            anchor="e",
            text="▼",
            font=(_FONT_UI, 9),
            fill="#c0182a",
            tags="ui"
        )

        # Hover effects
        self.banner.bind("<Enter>", self._on_banner_enter)
        self.banner.bind("<Leave>", self._on_banner_leave)
        self.banner.bind("<Button-1>", self.toggle)

        # Start Bordeaux living animation
        self._start_banner_sweep()

        # Slide panel up from bottom on startup (0.7 s ease-out, 350 ms delay)
        parent.after(350, lambda: self._animate(0, self.collapsed_h, duration_ms=700))

        # ========== CHAT AREA ==========
        self.chat = tk.Frame(self.frame, bg=THEME["bg_panel"])

        control_bar = tk.Frame(self.chat, bg=THEME["bg_panel"])
        control_bar.pack(fill="x", padx=8, pady=(8, 4))
        # TIP and HOT strips are packed just above this bar, right under the
        # banner (2026-11-17), so they never take the input's place
        self._control_bar = control_bar

        # Optimization guide, always one click away (2026-11-17)
        _pl = (self._ui_lang if self._ui_lang in ("pl", "en") else "pl") == "pl"
        self._opt_btn = tk.Button(
            control_bar,
            text="⚡ Optymalizacja" if _pl else "⚡ Optimize",
            bg="#2a0b14",
            fg="#f6dbe2",
            activebackground=THEME["accent2"],
            activeforeground=THEME["text"],
            font=("Consolas", 9, "bold"),
            bd=0,
            padx=10,
            pady=4,
            command=self._start_optimize_guide,
            cursor="hand2"
        )
        self._opt_btn.pack(side="left", padx=(0, 4))

        service_btn = tk.Button(
            control_bar,
            text="🔧 Service Setup",
            bg=THEME["bg_main"],
            fg=THEME["accent"],
            activebackground=THEME["accent2"],
            activeforeground=THEME["text"],
            font=("Consolas", 9, "bold"),
            bd=0,
            padx=10,
            pady=4,
            command=self._start_service_setup,
            cursor="hand2"
        )
        service_btn.pack(side="left", padx=(0, 4))

        self.expand_btn = tk.Button(
            control_bar,
            text="⬜ Maximize",
            bg=THEME["bg_main"],
            fg=THEME["muted"],
            activebackground=THEME["accent2"],
            activeforeground=THEME["text"],
            font=("Consolas", 9),
            bd=0,
            padx=10,
            pady=4,
            command=self._toggle_maximize,
            cursor="hand2"
        )
        self.expand_btn.pack(side="left", padx=(0, 4))

        clear_btn = tk.Button(
            control_bar,
            text="🗑 Clear",
            bg=THEME["bg_main"],
            fg=THEME["muted"],
            activebackground=THEME["accent2"],
            activeforeground=THEME["text"],
            font=("Consolas", 9),
            bd=0,
            padx=8,
            pady=4,
            command=self.clear_chat,
            cursor="hand2"
        )
        clear_btn.pack(side="right")

        lang_btn = tk.Button(
            control_bar,
            text="Languages",
            bg="#111520",
            fg="#8d97a8",
            activebackground="#1a1d28",
            activeforeground="#9ca3af",
            font=("Consolas", 9),
            bd=0,
            padx=10,
            pady=4,
            command=self._show_language_popup,
            cursor="hand2",
            highlightbackground="#2a3040",
            highlightthickness=1,
        )
        lang_btn.pack(side="right", padx=(0, 6))

        report_btn = tk.Button(
            control_bar,
            text="Today Report",
            bg=THEME["bg_main"],
            fg=THEME["accent2"],
            activebackground=THEME["accent2"],
            activeforeground=THEME["text"],
            font=("Consolas", 9, "bold"),
            bd=0,
            padx=10,
            pady=4,
            command=self._run_today_report,
            cursor="hand2"
        )
        report_btn.pack(side="left", padx=(0, 4))

        # Observation note (2026-11-17): record what the PC does, stop, compare
        # with the previous recording. The button shows the running time.
        self._rec_btn = tk.Button(
            control_bar,
            text="⏺ Nagraj" if _pl else "⏺ Record",
            bg=THEME["bg_main"],
            fg="#f87171",
            activebackground=THEME["accent2"],
            activeforeground=THEME["text"],
            font=("Consolas", 9, "bold"),
            bd=0,
            padx=10,
            pady=4,
            command=self._toggle_recording,
            cursor="hand2"
        )
        self._rec_btn.pack(side="left", padx=(0, 4))
        self.chat.after(1000, self._tick_recording)

        log_container = tk.Frame(self.chat, bg=THEME["bg_panel"])
        # packed after the input row (below): pack hands out space in packing
        # order, and with the log first a TIP line was enough to push the
        # input and SEND out of the panel (long test, 2026-11-17)
        self._log_container = log_container

        scrollbar = tk.Scrollbar(log_container, bg=THEME["bg_main"],
                                troughcolor=THEME["bg_panel"],
                                activebackground=THEME["accent2"],
                                width=8, bd=0)
        scrollbar.pack(side="right", fill="y")

        self.log = tk.Text(
            log_container,
            bg=THEME["bg_panel"],
            fg=THEME["text"],
            bd=0,
            wrap="word",
            font=("Consolas", 10),
            height=10,
            yscrollcommand=scrollbar.set
        )
        self.log.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=self.log.yview)
        self.log.config(state="disabled")
        self._bind_process_tooltips()

        self.log.tag_configure("accent", foreground=THEME["accent"])
        self.log.tag_configure("accent_bold", foreground=THEME["accent"],
                               font=("Consolas", 10, "bold"))
        self.log.tag_configure("cpu", foreground="#d94545")
        self.log.tag_configure("gpu", foreground="#4b9aff")
        self.log.tag_configure("ram", foreground="#ffd24a")
        self.log.tag_configure("purple", foreground="#a855f7")
        self.log.tag_configure("green", foreground="#22c55e")
        self.log.tag_configure("red", foreground="#ef4444")
        self.log.tag_configure("yellow", foreground="#fbbf24")
        self.log.tag_configure("yellow_bold", foreground="#fbbf24",
                               font=("Consolas", 10, "bold"))
        self.log.tag_configure("muted", foreground=THEME["muted"])
        self.log.tag_configure("bold", foreground=THEME["text"],
                               font=("Consolas", 10, "bold"))
        self.log.tag_configure("header", foreground=THEME["accent"],
                               font=("Consolas", 10, "bold"),
                               underline=True)
        self.log.tag_configure("divider", foreground="#2a2d34")
        self.log.tag_configure("teal", foreground="#2dd4bf")
        self.log.tag_configure("orange", foreground="#f97316")
        self.log.tag_configure("light_purple", foreground="#c084fc")
        self.log.tag_configure("user_msg", foreground=THEME["text"])
        self.log.tag_configure("step_card", background="#3a0d1a",
                               foreground="#f6dbe2", font=(_MONOF, 10, "bold"),
                               spacing1=6, spacing3=2)
        self.log.tag_configure("verdict_ok", background="#0c2416",
                               foreground="#86efac", spacing3=2)
        self.log.tag_configure("verdict_warn", background="#2a1d05",
                               foreground="#fcd34d", spacing3=2)
        # §NOTE: a line that should be noticed - "Szybkie kroki do poprawy",
        # the offer of the optimization guide (2026-11-17)
        self.log.tag_configure("note_card", background="#262c3d",
                               foreground="#eef2ff", font=(_MONOF, 10, "bold"),
                               spacing1=4, spacing3=2)
        # §SRC: where a verdict comes from, on a yellow band ("Ocena według
        # testu połączenia z google.com", 2026-11-20)
        self.log.tag_configure("source_note", background="#facc15",
                               foreground="#1c1500", font=(_MONOF, 9, "bold"),
                               spacing1=4, spacing3=2)
        # Welcome block: near-black bg so startup table stands out subtly
        self.log.tag_configure("welcome_bg",
                               background="#060810",
                               foreground=THEME["text"])
        # Advisory tips (💡 action hints): very subtle green bg
        self.log.tag_configure("tip_green",
                               background="#071a0e",   # ~25% #10b981 on dark bg
                               foreground="#6ee7b7")

        # ── Navigation link tags - clickable [-> Name] markers ────────────────
        # _nav_callbacks: name -> callable (registered from main window)
        # _nav_link_count: unique tag ID per link so each can have its own bind
        self._nav_callbacks: dict = {}
        self._nav_link_count: int = 0
        # Pre-wire Virtual Memory - opens Windows sysdm.cpl directly, no nav needed
        self._nav_callbacks["Virtual Memory"] = self._open_virtual_memory
        # the official LibreHardwareMonitor releases page ("Zobacz sam" chip)
        self._nav_callbacks["LibreHardwareMonitor"] = self._open_lhm_page

        # ── HOT ALERT STRIP - above TIP, anti-spam system alerts ─────────────
        # Shown when RAM/CPU/GPU exceeds threshold; auto-dismissed when normal.
        # Only ONE message at a time; no repeated pop-ins while condition holds.
        _HOT_BG     = "#1a0404"   # deep crimson-night
        _HOT_BORDER = "#3d0808"
        _HOT_FG     = "#c53030"   # muted red text
        self._hot_strip = tk.Frame(
            self.chat, bg=_HOT_BG,
            highlightbackground=_HOT_BORDER, highlightthickness=1
        )
        _hb = tk.Canvas(self._hot_strip, width=30, height=14,
                        bg="#2a0606", highlightthickness=0)
        _hb.create_text(15, 7, text="HOT", fill=_HOT_FG,
                        font=("Consolas", 7, "bold"), anchor="center")
        _hb.pack(side="left", padx=(6, 0), pady=2)
        self._hot_label = tk.Label(
            self._hot_strip, text="",
            bg=_HOT_BG, fg=_HOT_FG,
            font=("Consolas", 8),
            wraplength=max(200, self.width - 80),
            justify="left", anchor="w",
            padx=5, pady=2
        )
        self._hot_label.pack(side="left", fill="x", expand=True)
        # Hidden by default - shown by _set_hot / cleared by _clear_hot

        # ── TIP STRIP - dedicated widget, always exactly one tip ──────────────
        # Lives between log and input. Shown via pack(), hidden via pack_forget().
        # Replaces the old mark-based in-log approach (which was unreliable with
        # window_create). Guarantees: max 1 tip visible, instant replacement.
        _TIP_BG = "#1c1900"   # ~10% #eab308 blended onto dark panel bg
        _TIP_FG = "#7a6200"   # dark yellow text
        self._tip_strip = tk.Frame(
            self.chat, bg=_TIP_BG,
            highlightbackground="#3a3100", highlightthickness=1
        )
        _tb = tk.Canvas(self._tip_strip, width=30, height=14,
                        bg="#2e2800", highlightthickness=0)
        _tb.create_text(15, 7, text="TIP", fill=_TIP_FG,
                        font=("Consolas", 7, "bold"), anchor="center")
        _tb.pack(side="left", padx=(6, 0), pady=2)
        self._tip_label = tk.Label(
            self._tip_strip, text="",
            bg=_TIP_BG, fg=_TIP_FG,
            font=("Consolas", 8),
            wraplength=max(200, self.width - 80),
            justify="left", anchor="w",
            padx=5, pady=2
        )
        self._tip_label.pack(side="left", fill="x", expand=True)
        # Hidden by default - _insert_tip() shows it, _remove_active_tip() hides it

        # ── Quick replies (2026-11-16): one-click answers above SEND, from
        # chat_handler.suggestions() - the guide's own choices while a guide
        # is open (ZACZYNAJMY / DALEJ / Zobacz Autostart / PRZERWIJ), two
        # starters otherwise.
        self._chips_strip = tk.Frame(self.chat, bg=THEME["bg_panel"])

        self._entry_container = tk.Frame(self.chat, bg=THEME["bg_panel"])
        entry_container = self._entry_container
        # bottom-up and before the log: the input row and the quick replies
        # get their height first, the log takes what is left
        entry_container.pack(side="bottom", fill="x", padx=8, pady=(0, 10))
        # quick replies sit on the right, over SEND (2026-11-17)
        self._chips_strip.pack(side="bottom", fill="x", padx=8, pady=(2, 2))
        log_container.pack(side="top", fill="both", expand=True, padx=8, pady=(4, 4))

        entry_wrapper = tk.Frame(entry_container, bg=THEME["accent2"], bd=0)
        entry_wrapper.pack(fill="x", side="left", expand=True)

        entry_inner = tk.Frame(entry_wrapper, bg=THEME["bg_main"])
        entry_inner.pack(fill="both", expand=True, padx=1, pady=1)

        self.entry = tk.Entry(
            entry_inner,
            bg=THEME["bg_main"],
            fg=THEME["accent"],
            bd=0,
            insertbackground=THEME["accent"],
            font=("Consolas", 11)
        )
        self.entry.pack(fill="both", expand=True, padx=8, pady=6)
        self.entry.bind("<Return>", lambda e=None: self._send())

        self.entry.bind("<FocusIn>", lambda e=None: entry_wrapper.config(bg=THEME["accent"]))
        self.entry.bind("<FocusOut>", lambda e=None: entry_wrapper.config(bg=THEME["accent2"]))

        self._start_cursor_blink()

        # ── Canvas-drawn send button - lime/bordeaux, no PNG ─────────────────
        send_wrapper = tk.Frame(entry_container, bg=THEME["bg_panel"])
        send_wrapper.pack(side="right", padx=(8, 0))

        send_lbl = tk.Label(
            send_wrapper,
            text="> SEND >",
            font=("Consolas", 9, "bold"),
            bg=_SB_BG_N, fg=_SB_FG_N,
            padx=14, pady=10,
            cursor="hand2",
            highlightthickness=1,
            highlightbackground=_SB_BD_N,
        )
        send_lbl.pack(padx=2, pady=4)
        self.send_btn = send_lbl   # keep attribute for external compatibility
        # quick replies are there from the first moment (2026-11-16)
        self.chat.after(300, self._refresh_chips)

        def _on_sb_enter(e):
            send_lbl.config(bg=_SB_BG_H, fg=_SB_FG_H,
                            highlightbackground=_SB_BD_H)

        def _on_sb_leave(e):
            send_lbl.config(bg=_SB_BG_N, fg=_SB_FG_N,
                            highlightbackground=_SB_BD_N)

        def _on_sb_press(e):
            send_lbl.config(bg=_SB_BG_P, fg=_SB_FG_P,
                            highlightbackground=_SB_BD_H)

        def _on_sb_release(e):
            send_lbl.config(bg=_SB_BG_H, fg=_SB_FG_H,
                            highlightbackground=_SB_BD_H)
            self._send()

        send_lbl.bind("<Enter>",           _on_sb_enter)
        send_lbl.bind("<Leave>",           _on_sb_leave)
        send_lbl.bind("<ButtonPress-1>",   _on_sb_press)
        send_lbl.bind("<ButtonRelease-1>", _on_sb_release)

        self._welcome()

        self._start_banner_ticker()
        # HOT strip is driven exclusively by proactive_monitor via register_hot().
        # The panel had its own duplicate monitor (_start_hot_monitor) that
        # conflicted with proactive_monitor at overlapping thresholds and also
        # contained broken Polish diacritics - removed.

        parent.bind("<Configure>", self._on_resize)

    # BORDEAUX NOIR GRADIENT BANNER (black -> deep crimson, living shimmer)
    def _draw_gradient_banner(self, phase=0.0):
        """Gradient strips with sine-wave shimmer. Tagged 'grad' - UI layer raised on top.

        Strips are created ONCE per width and recoloured via itemconfig on
        every shimmer tick - delete+create of ~350 rects at 10 fps was a
        constant CPU drain on the Tk main thread.
        """
        import math
        w = self.width
        h = self.collapsed_h

        anchors = [
            (0.00, (0,   0,   0)),    # Pure black
            (0.18, (10,  1,   3)),    # Black with crimson ghost
            (0.45, (42,  6,   14)),   # Very dark bordeaux
            (0.75, (85,  11,  22)),   # Dark crimson
            (1.00, (118, 16,  32)),   # Deep bordeaux
        ]

        strip_w = 5
        rebuild = getattr(self, "_grad_w", None) != w
        if rebuild:
            self.banner.delete("grad")
            self._grad_items = []
            self._grad_base = []   # cached per-strip (t, base r, g, b)
            self._grad_w = w

        idx = 0
        for x in range(0, w, strip_w):
            if rebuild:
                t = x / max(w - 1, 1)
                r, g, b = anchors[-1][1]
                for j in range(len(anchors) - 1):
                    if anchors[j][0] <= t <= anchors[j + 1][0]:
                        seg_t = (t - anchors[j][0]) / (anchors[j + 1][0] - anchors[j][0])
                        c0, c1 = anchors[j][1], anchors[j + 1][1]
                        r = int(c0[0] + (c1[0] - c0[0]) * seg_t)
                        g = int(c0[1] + (c1[1] - c0[1]) * seg_t)
                        b = int(c0[2] + (c1[2] - c0[2]) * seg_t)
                        break
                item = self.banner.create_rectangle(
                    x, 0, x + strip_w + 1, h,
                    fill="#000000", outline="#000000", tags="grad")
                self._grad_items.append(item)
                self._grad_base.append((t, r, g, b))

            t, r, g, b = self._grad_base[idx]
            # Living shimmer: broad sine wave travelling across the gradient
            shimmer = (math.sin(t * 5.0 + phase) + 1) / 2 * 0.16
            r2 = min(255, int(r + shimmer * 90))
            g2 = min(255, int(g + shimmer * 9))
            b2 = min(255, int(b + shimmer * 14))
            col = f"#{r2:02x}{g2:02x}{b2:02x}"
            self.banner.itemconfig(self._grad_items[idx], fill=col, outline=col)
            idx += 1

        if rebuild:
            # Bottom crimson border (1px)
            self.banner.create_rectangle(0, h - 1, w, h,
                                         fill="#9b1630", outline="", tags="grad")
            # Keep UI items (badge, text, arrow) on top of fresh gradient
            self.banner.tag_raise("ui")

    # BORDEAUX LIVING ANIMATION (shimmer + pulse, no moving lines)
    def _start_banner_sweep(self):
        """Initialize Bordeaux Noir living animation."""
        self._sweep_phase = 0.0
        self._left_bar_phase = 0.0
        self._online_pulse_phase = 0.0
        self._do_banner_sweep()

    def _do_banner_sweep(self):
        """Animation tick: gradient shimmer wave, left bar pulse, ONLINE text pulse."""
        import math
        try:
            if not self.banner.winfo_exists():
                return
            # Panel hidden (other page via place_forget) - idle cheaply
            # instead of animating an invisible gradient at 10 fps.
            if not self.frame.winfo_ismapped():
                self.banner.after(500, self._do_banner_sweep)
                return
        except Exception:
            return

        # Advance shimmer phase - sine wave travels across gradient (~6 s full cycle)
        self._sweep_phase = (self._sweep_phase + 0.105) % (math.pi * 20)
        self._draw_gradient_banner(phase=self._sweep_phase)

        # Left accent bar pulse (dark bordeaux ↔ medium crimson)
        self._left_bar_phase = (self._left_bar_phase + 0.09) % (2 * math.pi)
        p = (math.sin(self._left_bar_phase) + 1) / 2
        br = int(0x7a + p * (0xc0 - 0x7a))
        bg_ = int(0x0f + p * (0x18 - 0x0f))
        bb = int(0x20 + p * (0x2a - 0x20))
        self.banner.itemconfig(self._left_bar, fill=f"#{br:02x}{bg_:02x}{bb:02x}")

        # ONLINE text pulse (dark red ↔ bright crimson)
        self._online_pulse_phase = (self._online_pulse_phase + 0.07) % (2 * math.pi)
        op = (math.sin(self._online_pulse_phase) + 1) / 2
        o_r = int(0xcc + op * (0xff - 0xcc))
        o_g = int(0x20 + op * (0x66 - 0x20))
        o_b = int(0x30 + op * (0x55 - 0x30))
        self.banner.itemconfig(self._online_lbl, fill=f"#{o_r:02x}{o_g:02x}{o_b:02x}")

        try:
            self.banner.after(100, self._do_banner_sweep)
        except Exception:
            pass

    # HOVER EFFECTS
    def _on_banner_enter(self, event=None):
        self.banner.itemconfig(self.banner_text, fill="#ffffff")
        self.banner.itemconfig(self.banner_arrow, fill="#e8253f")

    def _on_banner_leave(self, event=None):
        self.banner.itemconfig(self.banner_text, fill="#f0dde0")
        self.banner.itemconfig(self.banner_arrow, fill="#c0182a")

    # LANGUAGE SYNC CALLBACKS

    def _on_i18n_lang_changed(self):
        """Called by i18n.set_lang() whenever the global language changes."""
        new_lang = _i18n_get_lang()
        if new_lang == self._ui_lang:
            return
        self._ui_lang = new_lang
        try:
            self._opt_btn.config(text="⚡ Optimize" if new_lang == "en" else "⚡ Optymalizacja")
        except Exception:
            pass
        if HAS_PROACTIVE:
            try:
                proactive_monitor.set_language(self._ui_lang)
            except Exception:
                pass
        try:
            self.parent.after_idle(self._refresh_welcome_for_lang)
        except Exception:
            pass

    def _refresh_welcome_for_lang(self):
        """Clear chat and re-display welcome screen in the current language."""
        try:
            if not self.log.winfo_exists():
                return
        except Exception:
            return
        self.clear_chat()
        self._brand_badge_once = True
        self._welcome()

    # WELCOME MESSAGES
    def _welcome(self):
        import threading as _threading

        lang = self._ui_lang   # resolve language once - used throughout this method

        # ── Session hours (quick sync read - DB is ready before panel init) ──
        session_suffix = ""
        try:
            from hck_stats_engine.query_api import query_api as _qapi
            _s = _qapi.get_summary_stats(days=9999)
            _hrs = _s.get("total_uptime_hours", 0) if _s else 0
            if _hrs >= 1:
                session_suffix = f"  Session: {_hrs:.0f}h"
            elif _hrs > 0:
                session_suffix = f"  Session: {int(_hrs * 60)}m"
        except Exception:
            pass

        # ── First message: brand badge ("hck_GPT") + welcome + session ──
        # Applied with welcome_bg tag so it flows into the table block visually
        try:
            if self.log.winfo_exists():
                self.log.config(state="normal")
                _wb_start = self.log.index("end - 1c")
        except Exception:
            _wb_start = None

        if lang == "pl":
            self.add_message(
                f"hck_GPT: Witaj z powrotem - PC Workman gotowy do dzialania.{session_suffix}"
            )
        else:
            self.add_message(
                f"hck_GPT: Welcome back - PC Workman is armed and ready.{session_suffix}"
            )
        self.add_message("")
        # ── 3-column table (Commands | Quick check | OPERATIONS) ──────────
        self._add_welcome_tables()

        # Extend welcome_bg tag to cover the greeting message above the table
        try:
            if _wb_start and self.log.winfo_exists():
                self.log.config(state="normal")
                _wb_end = self.log.index("end - 1c")
                self.log.tag_add("welcome_bg", _wb_start, _wb_end)
                self.log.config(state="disabled")
        except Exception:
            pass

        # Prevent auto-greeting from firing when panel first opens
        self._last_greeting_session = time.time()

        # ── Async: time-of-day greeting + yesterday's stats ──
        from ui import bg as _bg_ui
        _bg_ui.run(self.log, lambda l=lang, q=type(self)._startup_quip_lines: q(l),
                   lambda msgs: [self.add_message(m) for m in ("",) + tuple(msgs)],
                   name="hck_gpt-quip")

    def _add_welcome_tables(self):
        """
        3-column welcome table rendered directly in the log widget
        so each title gets its own color tag:
          Commands     -> teal
          Quick check  -> orange
          OPERATIONS   -> light_purple

        Column widths (chars):
          Commands:    outer=28  inner=26
          Quick check: outer=22  inner=20
          OPERATIONS:  outer=28  inner=26
          Separator:   2 spaces each
          Total:       82 chars / line
        """
        try:
            if not self.log.winfo_exists():
                return
        except Exception:
            return

        # ── content rows (inner widths: 26 | 20 | 26) ─────────────────────
        rows = [
            ("  stats · alerts · report ", "  cpu · ram · gpu   ", "  reset         wipe db   "),
            ("  temp  · health · uptime ", "  disk  ·  mb       ", "  svc reset   restore svcs"),
            ("  optimization  · commands", "                    ", "  turbo           [soon]  "),
        ]

        def _w(text, tag=None):
            if tag:
                self.log.insert("end", text, tag)
            else:
                self.log.insert("end", text)

        self.log.config(state="normal")

        # Mark start position for welcome_bg tag
        _start = self.log.index("end - 1c")

        # ── top border with colored titles ────────────────────────────────
        _w("┌─ ");           _w("Commands",    "teal")
        _w(" ───────────────┐  ┌─ ")
        _w("Quick check",   "orange")
        _w(" ──────┐  ┌─ ")
        _w("OPERATIONS",    "light_purple")
        _w(" ─────────────┐\n")

        # ── content rows ──────────────────────────────────────────────────
        for cmd, qc, ops in rows:
            _w(f"│{cmd}│  │{qc}│  │{ops}│\n")

        # ── bottom border ─────────────────────────────────────────────────
        _w("└──────────────────────────┘  └────────────────────┘  └──────────────────────────┘\n")

        # Apply near-black background to the entire welcome table
        _end = self.log.index("end - 1c")
        self.log.tag_add("welcome_bg", _start, _end)

        self.log.see("end")
        self.log.config(state="disabled")

    @staticmethod
    def _startup_quip_lines(lang="en"):
        """Time-of-day greeting + yesterday stats, as two chat lines. Runs on
        a worker thread and holds no Tk object (2026-11-21)."""
        from datetime import datetime as _dt, timedelta as _td

        # ── Greeting by hour ──────────────────────────────────────────────────
        hour = _dt.now().hour
        if lang == "pl":
            if 5 <= hour < 12:
                greeting = "Dzien dobry!"
            elif 12 <= hour < 18:
                greeting = "Milego popoludnia!"
            elif 18 <= hour < 22:
                greeting = "Dobry wieczor!"
            else:
                greeting = "Nocna sesja - szacunek."
        else:
            if 5 <= hour < 12:
                greeting = "Good morning!"
            elif 12 <= hour < 18:
                greeting = "Good afternoon!"
            elif 18 <= hour < 22:
                greeting = "Good evening!"
            else:
                greeting = "Late night session - respect."

        # ── Yesterday's data ─────────────────────────────────────────────────
        cpu_avg  = None
        top_app  = None

        try:
            from hck_stats_engine.query_api import query_api as _qapi

            # Overall avg for the last 24 h
            summary = _qapi.get_summary_stats(days=1)
            if summary:
                cpu_avg = summary.get("cpu_avg")

            # Yesterday's heaviest + longest process
            # Score = cpu_avg × total_active_seconds (impact × duration)
            yesterday_str = (_dt.now() - _td(days=1)).strftime("%Y-%m-%d")
            rows = _qapi.get_process_daily_breakdown(yesterday_str, top_n=10)
            if rows:
                def _score(r):
                    return (r.get("cpu_avg") or 0) * (r.get("total_active_seconds") or 0)
                best = max(rows, key=_score)
                raw = best.get("display_name") or best.get("process_name") or ""
                top_app = raw.replace(".exe", "").strip() or None
        except Exception:
            pass

        # ── Build messages ────────────────────────────────────────────────────
        msg1 = f"hck_GPT: {greeting}"

        if lang == "pl":
            if cpu_avg is not None and top_app:
                msg2 = (
                    f"hck_GPT: Wczoraj - CPU srednio {cpu_avg:.0f}%. "
                    f"Najdluzszy i najciezszy: {top_app}."
                )
            elif cpu_avg is not None:
                msg2 = f"hck_GPT: Wczoraj - CPU srednio {cpu_avg:.0f}%. Czysty przebieg."
            elif top_app:
                msg2 = f"hck_GPT: Wczorajszy pozeracz zasobow: {top_app}."
            else:
                msg2 = "hck_GPT: Brak danych z wczoraj - jeszcze zbieram dane."
        else:
            if cpu_avg is not None and top_app:
                msg2 = (
                    f"hck_GPT: Yesterday - CPU averaged {cpu_avg:.0f}%. "
                    f"Longest & heaviest: {top_app}."
                )
            elif cpu_avg is not None:
                msg2 = f"hck_GPT: Yesterday - CPU averaged {cpu_avg:.0f}%. Clean run."
            elif top_app:
                msg2 = f"hck_GPT: Yesterday's top offender: {top_app}."
            else:
                msg2 = "hck_GPT: No data from yesterday yet - still collecting."

        return msg1, msg2

    # TIME BADGE
    def _make_time_badge(self):
        """Create a small inline canvas badge: |R| HH:MM |R|  (red bars, dark center)."""
        badge = tk.Canvas(
            self.log,
            width=62, height=14,
            bg=THEME["bg_panel"],
            highlightthickness=0,
            cursor="arrow",
        )
        # Center dark background
        badge.create_rectangle(0, 0, 62, 14, fill="#0d0f14", outline="")
        # Left red bar
        badge.create_rectangle(0, 0, 3, 14, fill="#dc2626", outline="")
        # Right red bar
        badge.create_rectangle(59, 0, 62, 14, fill="#dc2626", outline="")
        # Thin inner accent lines (silver border)
        badge.create_line(3, 0, 3, 14, fill="#374151")
        badge.create_line(59, 0, 59, 14, fill="#374151")
        t = time.strftime("%H:%M")
        badge.create_text(31, 7, text=t, fill="#94a3b8",
                          font=("Consolas", 7, "bold"), anchor="center")
        return badge

    # BRAND BADGE (first welcome message only)
    def _make_brand_badge(self):
        """Inline badge showing 'hck_GPT' label - used for the first message only."""
        badge = tk.Canvas(
            self.log,
            width=62, height=14,
            bg=THEME["bg_panel"],
            highlightthickness=0,
            cursor="arrow",
        )
        badge.create_rectangle(0, 0, 62, 14, fill="#0d0f14", outline="")
        badge.create_rectangle(0,  0, 3,  14, fill="#dc2626", outline="")
        badge.create_rectangle(59, 0, 62, 14, fill="#dc2626", outline="")
        badge.create_line(3,  0, 3,  14, fill="#374151")
        badge.create_line(59, 0, 59, 14, fill="#374151")
        badge.create_text(31, 7, text="hck_GPT", fill="#c0182a",
                          font=("Consolas", 7, "bold"), anchor="center")
        return badge

    # USER BADGE - animated fill bar (green -> yellow -> red -> green)
    def _make_user_badge(self):
        """
        Animated 'USER' label badge.
        Fills smoothly: green -> yellow -> red -> green (≈ 9 s full cycle).
        Text color stays dark for contrast.
        """
        badge = tk.Canvas(
            self.log, width=44, height=14,
            bg=THEME["bg_panel"], highlightthickness=0, cursor="arrow",
        )
        # Color stops for the cycle
        _STOPS = [
            (34,  197,  94),   # #22c55e  green
            (234, 179,   8),   # #eab308  yellow
            (220,  38,  38),   # #dc2626  red
            (34,  197,  94),   # loop-back to green
        ]
        state = {'phase': 0.0}
        bg_rect = badge.create_rectangle(0, 0, 44, 14, fill="#22c55e", outline="")
        badge.create_text(22, 7, text="USER", fill="#071013",
                          font=("Consolas", 7, "bold"), anchor="center")

        def _tick():
            try:
                if not badge.winfo_exists():
                    return
            except Exception:
                return
            ph  = state['phase']
            seg = int(ph) % 3
            t   = ph - int(ph)
            c0, c1 = _STOPS[seg], _STOPS[seg + 1]
            r = int(c0[0] + (c1[0] - c0[0]) * t)
            g = int(c0[1] + (c1[1] - c0[1]) * t)
            b = int(c0[2] + (c1[2] - c0[2]) * t)
            badge.itemconfig(bg_rect, fill=f"#{r:02x}{g:02x}{b:02x}")
            # 0.033 step × 100 ms interval -> full 3-segment cycle ≈ 9 s
            state['phase'] = (ph + 0.033) % 3.0
            badge.after(100, _tick)

        _tick()
        return badge

    # ADD USER MESSAGE - badge + text (replaces old "> " prefix)
    def _add_user_message(self, text: str):
        """Insert user message with animated USER badge - no '>' prefix."""
        try:
            if not self.log.winfo_exists():
                return
        except Exception:
            return
        self.log.config(state="normal")
        badge = self._make_user_badge()
        self.log.window_create("end", window=badge, padx=2, pady=1)
        start_pos = self.log.index("end - 1c")
        self.log.insert("end", f" {text}\n", "user_msg")
        self._apply_inline_colors(start_pos)
        self.log.see("end")
        self.log.config(state="disabled")
        self._bind_process_tooltips()

    # CONVERSATION TURN BACKGROUND - subtle burgundy tint over Q&A pair
    _TURN_BG = "#1a1014"  # ~10 % blend of bordeaux #7a0f20 onto bg_panel #0f1114

    def _apply_turn_background(self, turn_start: str):
        """
        Apply a faint burgundy background from turn_start to the current
        end of the log, covering the user message + all AI response lines.
        Each turn gets its own unique tag so colours never bleed across turns.
        """
        try:
            if not self.log.winfo_exists():
                return
        except Exception:
            return
        try:
            self.log.config(state="normal")
            turn_end = self.log.index("end-1c")
            tag = f"turn_bg_{self._turn_count}"
            self._turn_count += 1
            self.log.tag_configure(tag, background=self._TURN_BG)
            self.log.tag_add(tag, turn_start, turn_end)
            # under the cards: a tag made later wins, and the turn tint
            # hid the §NOTE / §STEP backgrounds (2026-11-17)
            self.log.tag_lower(tag)
            self.log.config(state="disabled")
        except Exception:
            pass

    # ── NAV LINK INFRASTRUCTURE ───────────────────────────────────────────────

    def register_nav_callback(self, name: str, callback) -> None:
        """
        Register a named navigation callback for [-> Name] links in chat.
        Call this from the main window after creating the panel, e.g.:
            panel.register_nav_callback("Optimization",
                                        lambda: win._switch_to_page("optimization"))
        """
        self._nav_callbacks[name] = callback

    LHM_URL = "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases"

    def _open_lhm_page(self) -> None:
        try:
            import webbrowser
            webbrowser.open(self.LHM_URL)
        except Exception:
            pass

    def _open_virtual_memory(self) -> None:
        """Open Windows Virtual Memory settings (Advanced System Properties,
        tab 3). The window takes a moment to appear, so after ~2 s hck_GPT
        says it is opening and offers directions; the directions are given
        only if the next message asks for them (2026-11-17)."""
        try:
            import subprocess
            subprocess.Popen("control sysdm.cpl,,3", shell=True)
        except Exception:
            pass
        try:
            if self.chat_handler is not None:
                self.chat_handler.offer_vm_help()
        except Exception:
            pass

        def _say():
            pl = self._ui_lang != "en"
            self.add_message(
                "hck_GPT: Jasne, otwiera się. Jeśli potrzebujesz krótkiego "
                "wyjaśnienia, gdzie to znajdziesz, napisz." if pl else
                "hck_GPT: Sure, it is opening. If you want short directions "
                "to the setting, just ask.")
            self._refresh_chips()
        try:
            self.log.after(2000, _say)
        except Exception:
            pass

    def _nav_and_fold(self, callback) -> None:
        """Open the linked page, then fold the chat down to its bar with the
        usual animation; the bar stays on that page to keep asking
        (2026-11-16)."""
        try:
            callback()
        except Exception:
            pass
        try:
            if self.is_open:
                self.frame.after(180, lambda: self.is_open and self.close())
        except Exception:
            pass

    # ── hck_GPT decision cards (2026-11-22) ─────────────────────────────────
    def _apply_action_links(self, start_pos: str) -> None:
        """{{act:startup|<target>|<label>}} in an answer becomes the label,
        clickable: it opens hck_GPT's decision card for that program.
        Unverified ones are drawn in amber."""
        end_pos = self.log.index("end")
        idx = start_pos
        while True:
            pos = self.log.search("{{act:", idx, stopindex=end_pos)
            if not pos:
                break
            line_text = self.log.get(pos, f"{pos} lineend")
            m = re.match(r"\{\{act:([a-z]+)\|([^|}]+)\|([^}]+)\}\}", line_text)
            if not m:
                idx = f"{pos}+6c"
                continue
            kind, target, label = m.group(1), m.group(2), m.group(3)
            unverified = label.startswith("?")
            label = label.lstrip("?")
            self.log.delete(pos, f"{pos}+{len(m.group(0))}c")
            tag = f"_act_{self._nav_link_count}"
            self._nav_link_count += 1
            self.log.insert(pos, label, (tag,))
            self.log.tag_configure(tag, foreground="#fbbf24" if unverified else "#5eead4",
                                   underline=True, font=(_MONOF, 10, "bold"))
            self.log.tag_bind(tag, "<Button-1>", lambda e=None, k=kind, t=target: self.open_action_card(k, t))
            self.log.tag_bind(tag, "<Enter>", lambda e=None: self.log.config(cursor="hand2"))
            self.log.tag_bind(tag, "<Leave>", lambda e=None: self.log.config(cursor=""))
            idx = f"{pos}+{len(label)}c"
            end_pos = self.log.index("end")

    def open_action_card(self, kind: str, target: str) -> None:
        try:
            from ui.components.action_card import open_card
            open_card(self.log.winfo_toplevel(), kind, target,
                      on_done=self._action_done, on_more=self._action_more,
                      on_history=self.open_changes)
        except Exception as e:
            print(f"[hck_GPT] action card: {e}")

    def open_changes(self, tab: str = "gpt") -> None:
        try:
            from ui.components.changes_window import open_changes
            open_changes(self.log.winfo_toplevel(), tab)
        except Exception as e:
            print(f"[hck_GPT] changes: {e}")

    def _action_done(self, rec) -> None:
        try:
            from utils.i18n import get_lang
            en = get_lang() == "en"
        except Exception:
            en = False
        if rec.get("status") == "applied":
            txt = (f"hck_GPT: ✓ Done: {rec.get('label')}. It is on the list of changes with UNDO. [-> Changes]" if en else
                   f"hck_GPT: ✓ Zrobione: {rec.get('label')}. Jest na liście zmian, z przyciskiem UNDO. [-> Changes]")
        else:
            txt = ("hck_GPT: Windows did not allow that change; nothing was changed." if en else
                   "hck_GPT: Windows nie pozwolił na tę zmianę; nic nie zostało zmienione.")
        self.add_message(txt)

    def _action_more(self, proposal) -> None:
        exe = (proposal.get("exe") or proposal.get("target") or "").strip()
        if exe:
            try:
                from utils.i18n import get_lang
                en = get_lang() == "en"
            except Exception:
                en = False
            self.ask(("what is " if en else "czym jest ") + exe)

    def _apply_nav_links(self, start_pos: str) -> None:
        """
        Scan the text just inserted at start_pos for [-> Name] patterns.
        Explicit markers and known bare page names get a bright-purple link.
        This lets normal answers say "open My PC" without requiring every
        response author to remember the marker syntax.
        """
        end_pos = self.log.index("end")
        idx = start_pos
        while True:
            # Literal search, not a Tk regexp. Tcl's bracket expressions do not
            # treat "[^\]]" the way Python does, so the pattern that worked in
            # tests silently failed to match in the widget and every marker
            # rendered as plain text. Find the prefix literally, parse the rest
            # with Python's own re, which is the engine the map is written for.
            pos = self.log.search('[-> ', idx, stopindex=end_pos)
            if not pos:
                break
            line_text = self.log.get(pos, f"{pos} lineend")
            m = re.match(r'\[-> ([^\]]+)\]', line_text)
            if not m:
                idx = f"{pos}+1c"
                continue
            match_end  = f"{pos}+{len(m.group(0))}c"
            link_name  = m.group(1)
            tag        = f"_nav_{self._nav_link_count}"
            self._nav_link_count += 1
            # Guide markers leave the app for pcworkman.dev, so they are amber
            # instead of the purple used for in-app navigation. The colour is
            # the only warning a user gets that a browser is about to open.
            guide = None
            try:
                from hck_gpt.guide_links import slug_for_marker
                guide = slug_for_marker(link_name)
            except Exception:
                guide = None
            self.log.tag_configure(
                tag,
                foreground="#f59e0b" if guide else "#c084fc",
                underline=True,
                font=(_MONOF, 10, "bold"),
            )
            self.log.tag_add(tag, pos, match_end)
            if guide:
                slug, glang = guide
                def _open_guide(_e=None, s=slug, l=glang):
                    try:
                        import webbrowser
                        from hck_gpt.guide_links import url_for
                        webbrowser.open(url_for(s, l))
                    except Exception:
                        pass
                self.log.tag_bind(tag, "<Button-1>", _open_guide)
                self.log.tag_bind(tag, "<Enter>",
                                  lambda e=None: self.log.config(cursor="hand2"))
                self.log.tag_bind(tag, "<Leave>",
                                  lambda e=None: self.log.config(cursor=""))
                idx = match_end
                continue
            cb = self._nav_callbacks.get(link_name)
            if cb:
                # links that open a Windows window or the browser keep the
                # chat open: the follow-up message lands there (2026-11-17)
                _stay = link_name in ("Virtual Memory", "pcworkman.dev", "LibreHardwareMonitor",
                                      "Changes", "Disabled at startup", "Data viewer")
                self.log.tag_bind(tag, "<Button-1>",
                                  (lambda e=None, c=cb: c()) if _stay else
                                  (lambda e=None, c=cb: self._nav_and_fold(c)))
                self.log.tag_bind(tag, "<Enter>",
                                  lambda e=None: self.log.config(cursor="hand2"))
                self.log.tag_bind(tag, "<Leave>",
                                  lambda e=None: self.log.config(cursor=""))
            idx = match_end

        # Bare mentions are highlighted without changing the displayed text.
        # Values are callback names; keys are phrases users actually see in
        # Polish and English responses.
        mention_targets = {
            "Mój PC": "My PC",
            "My PC": "My PC",
            "Components": "Components",
            "Podzespoły": "Components",
            "Monitoring & Alerts": "Monitoring",
            "Monitoring": "Monitoring",
            "Fan Dashboard": "Fan Control",
            "Fan Control": "Fan Control",
            "Ustawienia": "Settings",
            "Settings": "Settings",
            "Dashboard": "Dashboard",
            "Statistics": "Statistics",
            "Statystyki": "Statistics",
        }
        for visible, target in sorted(
                mention_targets.items(), key=lambda item: len(item[0]), reverse=True):
            idx = start_pos
            while True:
                pos = self.log.search(
                    visible, idx, stopindex=end_pos, nocase=True, regexp=False
                )
                if not pos:
                    break
                match_end = f"{pos}+{len(visible)}c"
                before = self.log.get(f"{pos}-1c", pos) if self.log.compare(pos, ">", "1.0") else ""
                after = self.log.get(match_end, f"{match_end}+1c")
                if ((before and (before.isalnum() or before == "_"))
                        or (after and (after.isalnum() or after == "_"))):
                    idx = match_end
                    continue
                tag = f"_nav_{self._nav_link_count}"
                self._nav_link_count += 1
                self.log.tag_configure(
                    tag, foreground="#c084fc", underline=True,
                    font=(_MONOF, 10, "bold"),
                )
                self.log.tag_add(tag, pos, match_end)
                cb = self._nav_callbacks.get(target)
                if cb:
                    self.log.tag_bind(tag, "<Button-1>", lambda e=None, c=cb: c())
                    self.log.tag_bind(
                        tag, "<Enter>", lambda e=None: self.log.config(cursor="hand2")
                    )
                    self.log.tag_bind(
                        tag, "<Leave>", lambda e=None: self.log.config(cursor="")
                    )
                idx = match_end

    # ACTIVE TIP - hide the tip strip
    def _remove_active_tip(self) -> None:
        if not self._tip_active:
            return
        try:
            self._tip_strip.pack_forget()
        except Exception:
            pass
        self._tip_active = False

    # ── HOT ALERT STRIP ──────────────────────────────────────────────────────

    def _set_hot(self, msg: str) -> None:
        """Show (or silently update) the HOT strip. No spam: once shown stays
        until _clear_hot() is called."""
        try:
            if not self._hot_strip.winfo_exists():
                return
        except Exception:
            return
        self._hot_label.config(text=msg)
        if not self._hot_active:
            # HOT sits above TIP when TIP is visible; otherwise above entry.
            # IMPORTANT: before= requires the reference widget to be currently
            # managed by pack - _tip_strip is hidden by default (pack_forget'd),
            # so we must fall back to _entry_container when TIP is not active.
            # Both strips hang right under the banner (2026-11-17): down by
            # the input they pushed it out of a short panel
            _ref = self._tip_strip if self._tip_active else self._control_bar
            self._hot_strip.pack(side="top", fill="x", padx=0, pady=0, before=_ref)
            self._hot_active = True
        self._hot_msg = msg

    def _clear_hot(self) -> None:
        """Hide the HOT strip once conditions return to normal."""
        if not self._hot_active:
            return
        try:
            self._hot_strip.pack_forget()
        except Exception:
            pass
        self._hot_active = False
        self._hot_msg    = ""

    # INSERT TIP - show/update tip strip (guaranteed max 1 tip, instant replace)
    def _insert_tip(self, msg: str) -> None:
        try:
            if not self._tip_strip.winfo_exists():
                return
        except Exception:
            return

        if not msg or not msg.startswith("hck_GPT:"):
            return

        text = msg[len("hck_GPT:"):].lstrip().lstrip("\U0001f4a1").lstrip()
        if not text:
            return

        self._tip_label.config(text=text)

        if not self._tip_active:
            self._tip_strip.pack(
                side="top", fill="x", padx=0, pady=0,
                before=self._control_bar
            )
            self._tip_active = True

    # ADD MESSAGE
    def add_message(self, msg, badge_type: str = "time"):
        try:
            if not self.log.winfo_exists():
                return
        except Exception:
            return
        # "§CARD startup|<target>": hck_GPT opens its decision card by itself
        # (2026-11-22); the line is an instruction, not text for the chat
        if isinstance(msg, str) and msg.startswith("§CARD "):
            try:
                kind, target = msg[len("§CARD "):].split("|", 1)
                self.log.after(250, lambda k=kind.strip(), t=target.strip(): self.open_action_card(k, t))
            except ValueError:
                pass
            return
        self.log.config(state="normal")
        if msg.startswith("hck_GPT:"):
            if self._brand_badge_once:
                # First ever hck_GPT message -> brand badge + strip "hck_GPT:" prefix
                badge = self._make_brand_badge()
                self._brand_badge_once = False
                msg = msg[len("hck_GPT:"):].lstrip()
            elif badge_type == "tip":
                badge = self._make_tip_badge()
            else:
                badge = self._make_time_badge()
            self.log.window_create("end", window=badge, padx=2, pady=1)
            self.log.insert("end", " ")
        # Guide step cards and verdict bands (2026-11-16): §STEP / §OK / §WARN
        # at the start of a line pick the style; the marker is not shown
        _card_tag = None
        for _mk, _tg in (("§STEP ", "step_card"), ("§OK ", "verdict_ok"),
                         ("§WARN ", "verdict_warn"), ("§NOTE ", "note_card"),
                         ("§SRC ", "source_note")):
            if msg.startswith(_mk):
                msg = f"  {msg[len(_mk):]}  "
                _card_tag = _tg
                break
        start_pos = self.log.index("end - 1c")  # 'end - 1c' (2026-11-16): 'end' is one line past where the text
        # lands, so the first line of every message was never scanned:
        # its [-> links] were not clickable and its colours not applied
        self.log.insert("end", msg + "\n")
        end_pos = self.log.index("end - 1c")
        # Advisory tip messages (contain 💡) get a subtle green background
        if "\U0001f4a1" in msg:
            self.log.tag_add("tip_green", start_pos, end_pos)
        if _card_tag:
            self.log.tag_add(_card_tag, start_pos, end_pos)
            # above the turn background, which is configured later
            self.log.tag_raise(_card_tag)
        self._apply_action_links(start_pos)
        self._apply_inline_colors(start_pos)
        self._apply_component_colors(start_pos)
        self._apply_nav_links(start_pos)
        self.log.see("end")
        self.log.config(state="disabled")

        self._bind_process_tooltips()

    # INLINE COLOR TAGGER
    def _apply_inline_colors(self, start_pos: str):
        """Colorize keywords in the just-inserted text range [start_pos … end]."""
        end_pos = self.log.index("end")
        # (pattern, tag)  - applied in order; first match wins for overlapping
        patterns = [
            (r'\d+\.?\d*\s*°C',          "orange"),        # temperatures   -> orange
            (r'\d+\.?\d*\s*(?:MB|GB)',    "light_purple"),  # sizes          -> light purple
            (r'\d+\.?\d*%',              "teal"),           # percentages    -> teal
            (r'⚠\S*',                    "yellow"),         # warning symbol -> yellow
            (r'◈\s+\S[^\n]*',            "teal"),           # ◈ section headers -> teal
        ]
        for pattern, tag in patterns:
            idx = start_pos
            while True:
                pos = self.log.search(pattern, idx, stopindex=end_pos, regexp=True)
                if not pos:
                    break
                line_text = self.log.get(pos, f"{pos} lineend")
                m = re.match(pattern, line_text)
                if not m:
                    idx = f"{pos}+1c"
                    continue
                match_end = f"{pos}+{len(m.group(0))}c"
                self.log.tag_add(tag, pos, match_end)
                idx = match_end

    def _apply_component_colors(self, start_pos: str):
        """Tag hardware brand/model tokens (Intel, RTX 4070, DDR5, Samsung…)
        in purple so components stand out in the chat log."""
        try:
            end_pos = self.log.index("end")
            text = self.log.get(start_pos, end_pos)
        except Exception:
            return
        for m in _COMPONENT_RE.finditer(text):
            try:
                s = f"{start_pos}+{m.start()}c"
                e = f"{start_pos}+{m.end()}c"
                self.log.tag_add("purple", s, e)
            except Exception:
                continue

    def add_colored(self, text, tag=None):
        """Add text with a color tag (no newline - caller controls layout)."""
        try:
            if not self.log.winfo_exists():
                return
        except Exception:
            return
        self.log.config(state="normal")
        if tag:
            self.log.insert("end", text, tag)
        else:
            self.log.insert("end", text)
        self.log.see("end")
        self.log.config(state="disabled")

    def add_line(self):
        """Add a newline."""
        self.add_colored("\n")

    # CURSOR BLINK
    def _start_cursor_blink(self):
        def toggle():
            try:
                if not self.entry.winfo_exists():
                    return
            except Exception:
                return
            if self.cursor_visible:
                self.entry.config(insertbackground=THEME["accent"])
            else:
                self.entry.config(insertbackground="#000000")
            self.cursor_visible = not self.cursor_visible
            self.entry.after(500, toggle)

        toggle()

    # WINDOW-MODE HEIGHT SCALING
    def _eff_expanded_h(self) -> int:
        return int(self.expanded_h * self._h_scale_open)

    def _eff_max_h(self) -> int:
        return int(self.max_h * self._h_scale_max)

    def set_height_scale(self, open_scale=1.0, max_scale=1.0):
        """Called by the main window on compact↔maximized toggle.
        Recomputes total_h for the current chat mode and re-docks the panel."""
        self._h_scale_open = open_scale
        self._h_scale_max  = max_scale
        if self.current_mode == "maximized":
            self.total_h = self.collapsed_h + self._eff_max_h()
        else:
            self.total_h = self.collapsed_h + self._eff_expanded_h()
        self._on_resize()

    # TOGGLE
    def toggle(self, event=None):
        if self.animating:
            return

        if self.is_open:
            self.close()
        else:
            self.open()

    # OPEN
    def open(self):
        self.is_open = True
        # expand=True: without it the log area doesn't stretch into the
        # taller maximized-mode panel and dead space shows under the entry
        self.chat.pack(side="top", fill="both", expand=True)
        self.banner.itemconfig(self.banner_arrow, text="▲")
        self.banner.itemconfig(self.banner_text, text="hck_GPT  -  Your PC Companion")
        self._animate(self.collapsed_h, self.total_h)

        self._show_auto_greeting()

        self._start_insight_ticker()

    # CLOSE
    def close(self):
        self.is_open = False
        self.banner.itemconfig(self.banner_arrow, text="▼")
        self.banner.itemconfig(self.banner_text, text="hck_GPT  -  Your PC Companion")
        self._animate(self.total_h, self.collapsed_h,
                      on_end=lambda: self.chat.pack_forget())

        self._stop_insight_ticker()

    # AUTO-GREETING
    def _show_auto_greeting(self):
        """Show personalized greeting when panel opens (max once per 30 min)."""
        now = time.time()
        if (now - self._last_greeting_session) < 1800:
            return

        if self.chat_handler and self.chat_handler.insights:
            try:
                greeting_lines = self.chat_handler.insights.get_greeting()
                if greeting_lines:
                    self.add_message("")
                    for line in greeting_lines:
                        self.add_message(line)
                    self._last_greeting_session = now
            except Exception:
                pass

    # INSIGHT TICKER (periodic while panel is open)
    def _start_insight_ticker(self):
        """Schedule periodic insight checks while panel is open."""
        self._stop_insight_ticker()
        self._tick_insight()

    def _stop_insight_ticker(self):
        """Cancel the insight ticker."""
        if self._ticker_id is not None:
            try:
                self.frame.after_cancel(self._ticker_id)
            except Exception:
                pass
            self._ticker_id = None
        self._stop_banner_ticker()

    def _stop_banner_ticker(self):
        """Cancel the banner status ticker."""
        if self._banner_ticker_id is not None:
            try:
                self.frame.after_cancel(self._banner_ticker_id)
            except Exception:
                pass
            self._banner_ticker_id = None

    def _tick_insight(self):
        """Show contextual insight every 6 minutes - replaces previous tip (no spam)."""
        if not self.is_open:
            return

        try:
            if not self.frame.winfo_exists():
                return
        except Exception:
            return

        if self.chat_handler and self.chat_handler.insights:
            try:
                msg = self.chat_handler.insights.get_current_insight()
                if msg:
                    self._insert_tip(msg)
            except Exception:
                pass

        try:
            self._ticker_id = self.frame.after(360000, self._tick_insight)
        except Exception:
            pass

    # PROACTIVE MONITOR - silent banner update
    def _set_banner_status(self, status: str) -> None:
        """Called by proactive_monitor (via after()) to update banner text silently."""
        try:
            if not self.is_open and self.banner.winfo_exists():
                self.banner.itemconfig(
                    self.banner_text,
                    text=f"hck_GPT  -  {status}"
                )
        except Exception:
            pass

    # BANNER STATUS TICKER
    def _start_banner_ticker(self):
        """Update banner text with live status every 30 seconds."""
        self._update_banner_status()

    def _update_banner_status(self):
        """Refresh the banner with dynamic status info."""
        try:
            if not self.banner.winfo_exists():
                return
        except Exception:
            return

        if not self.is_open and self.chat_handler and self.chat_handler.insights:
            try:
                status = self.chat_handler.insights.get_banner_status()
                if status:
                    text = f"hck_GPT  -  {status}"
                    self.banner.itemconfig(self.banner_text, text=text)
            except Exception:
                pass

        try:
            self._banner_ticker_id = self.frame.after(30000, self._update_banner_status)
        except Exception:
            pass

    # TODAY REPORT (in-chat, colored)
    # ── LANGUAGE POPUP ────────────────────────────────────────────────────────
    def _show_language_popup(self):
        """Small language-selection popup anchored above the panel."""
        # Build the popup window
        pop = tk.Toplevel(self.parent)
        pop.overrideredirect(True)
        pop.configure(bg="#0d0f14",
                      highlightbackground="#2a3040", highlightthickness=1)
        pop.resizable(False, False)

        # Position: above the panel, right-aligned
        pop.update_idletasks()
        fx = self.frame.winfo_rootx()
        fy = self.frame.winfo_rooty()
        fw = self.frame.winfo_width()
        pop_w, pop_h = 188, 148
        px = fx + fw - pop_w - 4
        py = fy - pop_h - 4
        pop.geometry(f"{pop_w}x{pop_h}+{px}+{py}")

        # Title bar (thin crimson strip + label)
        tk.Frame(pop, bg="#7a0f20", height=2).pack(fill="x")
        hdr = tk.Frame(pop, bg="#0d0f14")
        hdr.pack(fill="x", padx=10, pady=(6, 4))
        tk.Label(hdr, text="UI Language",
                 font=("Consolas", 8, "bold"),
                 bg="#0d0f14", fg="#8d97a8", anchor="w").pack(side="left")
        tk.Label(hdr, text="✕",
                 font=("Consolas", 9), bg="#0d0f14", fg="#74839a",
                 cursor="hand2").pack(side="right")
        hdr.winfo_children()[-1].bind("<Button-1>", lambda e=None: pop.destroy())

        tk.Frame(pop, bg="#1a1d28", height=1).pack(fill="x")

        # Language options: (label, code, available, badge_text)
        _LANGS = [
            ("Default (auto)",  "auto", True,  ""),
            ("English",         "en",   True,  ""),
            ("Polski",          "pl",   True,  ""),
            ("Deutsch",         "de",   False, "soon"),
        ]

        for label, code, available, badge in _LANGS:
            is_sel = getattr(self, '_ui_lang', 'en') == code

            row = tk.Frame(pop, bg="#111520" if is_sel else "#0d0f14",
                           cursor="hand2" if available else "arrow")
            row.pack(fill="x", padx=5, pady=1)

            # Accent bar (left edge - visible when selected)
            tk.Frame(row, bg="#c0182a" if is_sel else "#0d0f14",
                     width=2).pack(side="left", fill="y")

            # Label
            fg = "#e2e8f0" if is_sel else ("#9ca3af" if available else "#2a3040")
            tk.Label(row, text=label,
                     font=("Consolas", 8, "bold" if is_sel else "normal"),
                     bg="#111520" if is_sel else "#0d0f14",
                     fg=fg, anchor="w", padx=7, pady=5).pack(side="left", fill="x", expand=True)

            # Badge (right side)
            if badge:
                bc = "#f59e0b" if badge.startswith("⚠") else "#374151"
                tk.Label(row, text=badge,
                         font=("Consolas", 7),
                         bg="#111520" if is_sel else "#0d0f14",
                         fg=bc, padx=5).pack(side="right")

            if available and not is_sel:
                def _select(c=code):
                    if c in ("en", "pl"):
                        _i18n_set_lang(c)   # fires _on_i18n_lang_changed -> updates _ui_lang + refreshes
                    else:
                        self._ui_lang = c
                    pop.destroy()
                row.bind("<Button-1>", lambda e=None, c=code: _select(c))
                for child in row.winfo_children():
                    child.bind("<Button-1>", lambda e=None, c=code: _select(c))

                row.bind("<Enter>", lambda e=None, r=row: r.config(bg="#161922"))
                row.bind("<Leave>", lambda e=None, r=row: r.config(bg="#0d0f14"))

        # Close when focus leaves the popup
        pop.bind("<FocusOut>", lambda e=None: pop.destroy() if pop.winfo_exists() else None)
        pop.focus_set()

    def _run_today_report(self):
        """Generate Today Report directly in the chat with colored text."""
        self.clear_chat()

        try:
            data = self._gather_report_data()
        except Exception:
            data = None

        # Header
        self.add_colored("=" * 44 + "\n", "divider")
        self.add_colored("  TODAY REPORT", "header")
        self.add_colored("  " + time.strftime("%A, %B %d  %H:%M") + "\n", "muted")
        self.add_colored("=" * 44 + "\n", "divider")

        if not data:
            self.add_colored("\nData not available yet.\n", "muted")
            return

        # SECTION 1: UPTIME
        self.add_line()
        self.add_colored("  UPTIME\n", "accent_bold")

        session_str = self._fmt_short(data.get("session_uptime", 0))
        self.add_colored("  Session:  ", "muted")
        self.add_colored(session_str + "\n", "accent")

        total_h = data.get("total_uptime_hours", 0)
        if total_h >= 24:
            total_str = f"{total_h / 24:.1f} days ({total_h:.0f}h)"
        elif total_h >= 1:
            total_str = f"{total_h:.1f}h"
        elif total_h > 0:
            total_str = f"{total_h * 60:.0f}min"
        else:
            total_str = "< 1 min"
        self.add_colored("  Lifetime: ", "muted")
        self.add_colored(total_str + "\n", "purple")

        days = data.get("days_tracked", 0)
        if days > 0:
            self.add_colored(f"  Tracked:  {days} day{'s' if days != 1 else ''}", "muted")
            pts = data.get("data_points", 0)
            if pts:
                self.add_colored(f" / {pts} points today", "muted")
            self.add_line()

        # SECTION 2: AVERAGES
        self.add_line()
        self.add_colored("  TODAY AVERAGES", "accent_bold")
        self.add_colored("               ", "muted")
        self.add_colored("avg    ", "bold")
        self.add_colored("peak\n", "bold")

        cpu_avg = data.get("cpu_avg", 0)
        cpu_max = data.get("cpu_max", 0)
        self.add_colored("  CPU  ", "muted")
        self.add_colored(f"{cpu_avg:5.1f}%", "cpu")
        self.add_colored("  ", "muted")
        self.add_colored(f"{cpu_max:5.1f}%\n", "cpu")

        gpu_avg = data.get("gpu_avg", 0)
        gpu_max = data.get("gpu_max", 0)
        self.add_colored("  GPU  ", "muted")
        self.add_colored(f"{gpu_avg:5.1f}%", "gpu")
        self.add_colored("  ", "muted")
        self.add_colored(f"{gpu_max:5.1f}%\n", "gpu")

        ram_avg = data.get("ram_avg", 0)
        ram_max = data.get("ram_max", 0)
        self.add_colored("  RAM  ", "muted")
        self.add_colored(f"{ram_avg:5.1f}%", "ram")
        self.add_colored("  ", "muted")
        self.add_colored(f"{ram_max:5.1f}%\n", "ram")

        # SECTION 3: TOP SYSTEM PROCESSES
        if data.get("top_system"):
            self.add_line()
            self.add_colored("  TOP SYSTEM PROCESSES\n", "accent_bold")
            for i, p in enumerate(data["top_system"][:5], 1):
                name = p.get("_display", p.get("process_name", "?"))
                if len(name) > 20:
                    name = name[:18] + ".."
                cpu = p.get("cpu_avg", 0)
                ram = p.get("ram_avg_mb", 0)
                rank_tag = "accent" if i == 1 else "muted"
                self.add_colored(f"  {i}. ", rank_tag)
                self.add_colored(f"{name:<20s}", "bold")
                self.add_colored(" CPU ", "muted")
                self.add_colored(f"{cpu:4.1f}%", "cpu")
                self.add_colored("  RAM ", "muted")
                self.add_colored(f"{ram:.0f}MB\n", "ram")

        # SECTION 4: TOP APPS
        if data.get("top_apps"):
            self.add_line()
            self.add_colored("  TOP APPS / GAMES / BROWSERS\n", "accent_bold")
            for i, p in enumerate(data["top_apps"][:5], 1):
                name = p.get("_display", p.get("process_name", "?"))
                if len(name) > 20:
                    name = name[:18] + ".."
                cpu = p.get("cpu_avg", 0)
                ram = p.get("ram_avg_mb", 0)
                cat = p.get("_category", "")
                rank_tag = "accent" if i == 1 else "muted"
                self.add_colored(f"  {i}. ", rank_tag)
                self.add_colored(f"{name:<20s}", "bold")

                # Category tag
                cat_tags = {
                    "Gaming": "red", "Browser": "gpu",
                    "Development": "green", "Media": "ram",
                }
                if cat and cat not in ("Unknown", "System"):
                    ctag = cat_tags.get(cat, "muted")
                    self.add_colored(f" [{cat}]", ctag)

                self.add_colored(f" {cpu:.1f}%", "cpu")
                self.add_colored(f" {ram:.0f}MB\n", "muted")

        # SECTION 5: ALERTS
        self.add_line()
        alerts = data.get("alerts_count", {})
        total = alerts.get("total", 0)
        critical = alerts.get("critical", 0)

        if total == 0:
            self.add_colored("  TEMP & VOLTAGES: NO ALERTS\n", "yellow_bold")
        elif critical > 0:
            self.add_colored(f"  TEMP & VOLTAGES: {critical} CRITICAL\n", "red")
        else:
            self.add_colored(f"  TEMP & VOLTAGES: {total} WARNING(S)\n", "yellow_bold")

        self.add_colored("=" * 44 + "\n", "divider")

    def _gather_report_data(self):
        """Gather data for the in-chat report."""
        import traceback
        data = {
            "session_uptime": 0,
            "total_uptime_hours": 0,
            "days_tracked": 0,
            "cpu_avg": 0, "gpu_avg": 0, "ram_avg": 0,
            "cpu_max": 0, "gpu_max": 0, "ram_max": 0,
            "top_system": [],
            "top_apps": [],
            "alerts_count": {"total": 0, "critical": 0, "warning": 0, "info": 0},
            "data_points": 0,
        }

        try:
            from hck_gpt.insights import insights_engine
            data["session_uptime"] = insights_engine.get_session_uptime()
        except Exception:
            pass

        try:
            from hck_stats_engine.query_api import query_api
            from hck_stats_engine.events import event_detector
            from datetime import datetime

            now = time.time()
            today_start = datetime.now().replace(
                hour=0, minute=0, second=0, microsecond=0).timestamp()

            usage = query_api.get_usage_for_range(today_start, now, max_points=60)
            if usage:
                data["data_points"] = len(usage)
                cpu_vals = [d.get("cpu_avg", 0) or 0 for d in usage]
                gpu_vals = [d.get("gpu_avg", 0) or 0 for d in usage]
                ram_vals = [d.get("ram_avg", 0) or 0 for d in usage]

                if cpu_vals:
                    data["cpu_avg"] = sum(cpu_vals) / len(cpu_vals)
                    data["cpu_max"] = max(cpu_vals)
                if gpu_vals:
                    data["gpu_avg"] = sum(gpu_vals) / len(gpu_vals)
                    data["gpu_max"] = max(gpu_vals)
                if ram_vals:
                    data["ram_avg"] = sum(ram_vals) / len(ram_vals)
                    data["ram_max"] = max(ram_vals)

            summary = query_api.get_summary_stats(days=9999)
            if summary:
                data["total_uptime_hours"] = summary.get("total_uptime_hours", 0)

            date_range = query_api.get_available_date_range()
            if date_range:
                data["days_tracked"] = date_range.get("total_days", 0)

            today_str = datetime.now().strftime("%Y-%m-%d")
            procs = query_api.get_process_daily_breakdown(today_str, top_n=20)

            try:
                from core.process_classifier import classifier
                for p in procs:
                    name = p.get("process_name", "")
                    info = classifier.classify_process(name)
                    p["_type"] = info.get("type", "unknown")
                    p["_display"] = info.get("display_name", name)
                    p["_category"] = info.get("category", "")
            except Exception:
                for p in procs:
                    p["_type"] = "unknown"
                    p["_display"] = p.get("display_name", p.get("process_name", "?"))
                    p["_category"] = p.get("category", "")

            data["top_system"] = [p for p in procs if p["_type"] == "system"][:5]
            data["top_apps"] = [
                p for p in procs
                if p["_type"] in ("browser", "program", "unknown")
                and p.get("cpu_avg", 0) > 0.5
            ][:5]

            data["alerts_count"] = event_detector.get_active_alerts_count()

        except Exception:
            traceback.print_exc()

        return data

    def _fmt_short(self, seconds):
        """Short duration format."""
        if not seconds:
            return "0s"
        seconds = float(seconds)
        if seconds < 60:
            return f"{int(seconds)}s"
        m = int(seconds // 60)
        h = m // 60
        mins = m % 60
        if h > 0:
            return f"{h}h {mins}min"
        return f"{mins}min"

    def _bind_process_tooltips(self):
        if not HAS_PROCESS_LIBRARY or not self.tooltip:
            return
        content = self.log.get("1.0", "end-1c")
        for match in re.finditer(r'\b\w+\.exe\b', content, re.IGNORECASE):
            pname = match.group(0)
            start_idx = match.start()
            line_num = content[:start_idx].count('\n') + 1
            col_num = start_idx - content[:start_idx].rfind('\n') - 1
            start_pos = f"{line_num}.{col_num}"
            end_pos = f"{line_num}.{col_num + len(pname)}"
            info = process_library.get_process_info(pname)
            if info:
                tag = f"process_{pname}_{start_idx}"
                self.log.tag_add(tag, start_pos, end_pos)
                self.log.tag_config(tag, foreground=THEME["accent2"], underline=True)
                tt = process_library.format_tooltip_text(pname)
                self.log.tag_bind(tag, "<Enter>",
                                  lambda e=None, n=pname, t=tt: self.tooltip.show(e, n, t))
                self.log.tag_bind(tag, "<Leave>", lambda e=None: self.tooltip.hide())
                # a click opens the Process Center on it (2026-11-20)
                self.log.tag_bind(tag, "<Button-1>",
                                  lambda e=None, n=pname: self._open_process(n))
                self.log.tag_bind(tag, "<Enter>",
                                  lambda e=None: self.log.config(cursor="hand2"), add="+")
                self.log.tag_bind(tag, "<Leave>",
                                  lambda e=None: self.log.config(cursor=""), add="+")

    # set by the main window: name -> opens the Process Center on it
    on_process_click = None

    def _open_process(self, name: str) -> None:
        try:
            self.tooltip.hide()
        except Exception:
            pass
        cb = self.on_process_click
        if callable(cb):
            self._nav_and_fold(lambda: cb(name))

    def set_visibility_gate(self, fn) -> None:
        """fn() -> bool; False = panel must stay hidden (non-banner page)."""
        self._visibility_gate = fn

    # RESIZE -> keep bottom docking + full parent width (maximized mode safe)
    def _on_resize(self, event=None):
        try:
            if not self.frame.winfo_exists():
                return
        except Exception:
            return

        gate = self._visibility_gate
        if gate is not None:
            try:
                if not gate():
                    self.frame.place_forget()
                    return
            except Exception:
                pass

        parent_h = self.parent.winfo_height()
        parent_w = self.parent.winfo_width()

        # Track the live parent width so the panel scales with the window
        # (compact ↔ maximized). Right-anchored banner items must follow.
        if parent_w > 120 and parent_w != self.width:
            self.width = parent_w
            self._reposition_banner_items()

        target_h = self.total_h if self.is_open else self.collapsed_h
        # Never taller than the hosting window (scaled heights + compact mode)
        if parent_h > 80:
            target_h = min(target_h, parent_h - 8)
        new_y = parent_h - target_h
        if new_y < 0:
            new_y = 0

        self.frame.place_configure(
            x=0,
            y=new_y,
            width=self.width,
            height=target_h
        )
        # Dashboard rebuilds create new siblings above this place()'d frame -
        # keep the panel on top of the stacking order or it becomes unclickable.
        self.frame.lift()

        # Keep strip labels word-wrapped to current panel width
        _wl = max(200, self.width - 80)
        try:
            self._hot_label.config(wraplength=_wl)
            self._tip_label.config(wraplength=_wl)
        except Exception:
            pass

    def _reposition_banner_items(self):
        """Re-anchor right-aligned banner canvas items after a width change."""
        try:
            _oy = self.collapsed_h // 2
            self.banner.coords(self._online_rect,
                               self.width - 64, _oy - 7,
                               self.width - 22, _oy + 7)
            self.banner.coords(self._online_lbl,
                               (self.width - 64 + self.width - 22) // 2, _oy)
            self.banner.coords(self.banner_arrow, self.width - 8, _oy)
        except Exception:
            pass

    # SMOOTH ANIMATION WITH EASING
    def _animate(self, start_h, end_h, duration_ms=200, on_end=None):
        if self.after_id:
            self.frame.after_cancel(self.after_id)

        # Guard: window must be rendered before we can position the panel.
        # winfo_height() returns 0 or 1 before the first expose event.
        parent_h = self.parent.winfo_height()
        if parent_h < 50:
            self.frame.after(
                80, lambda: self._animate(start_h, end_h, duration_ms, on_end)
            )
            return

        import time as _time
        start_time = _time.time()
        diff = end_h - start_h

        def ease_out_cubic(t):
            return 1 - pow(1 - t, 3)

        def anim():
            elapsed = (_time.time() - start_time) * 1000
            progress = min(elapsed / duration_ms, 1.0)

            eased_progress = ease_out_cubic(progress)
            current_h = start_h + (diff * eased_progress)

            y = parent_h - current_h
            if y < 0:
                y = 0

            self.frame.place_configure(height=int(current_h), y=int(y))

            if progress >= 1.0:
                self.frame.place_configure(height=end_h, y=parent_h - end_h)
                if on_end:
                    on_end()
                self.animating = False
                return

            self.after_id = self.frame.after(16, anim)

        self.animating = True
        anim()

    # SEND
    def ask(self, text: str) -> None:
        """Programmatically submit a question as if the user typed it.
        Used by feature pages (e.g. the Fan Dashboard's hck_GPT [AI] button)
        to hand a ready-made consult question to the chat."""
        try:
            if not self.entry.winfo_exists():
                return
            if not getattr(self, "is_open", True):
                self.open()          # unfold the banner so the answer is seen
            self.entry.delete(0, "end")
            self.entry.insert(0, text)
            self._send()
        except Exception:
            pass

    # ── Answer off the UI thread (2026-11-16) ─────────────────────────────────
    # process_message() used to run right here, on the Tk thread: a security
    # scan that verifies signatures through PowerShell held the whole window
    # for 18 s (freeze_dump.txt from the long test), and every unrecognised
    # question cost 4 s probing for a local Ollama. The answer is now worked
    # out on a worker thread; the UI thread polls for it and, if it takes
    # longer than _THINK_DELAY_MS, shows an animated "thinking" line.

    _THINK_DELAY_MS = 150
    _THINK_FRAMES = "⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"

    def _thinking_show(self):
        try:
            self.log.config(state="normal")
            self._think_start = self.log.index("end - 1c")
            lang = getattr(self, "_ui_lang", "pl")
            label = "myśli…" if lang == "pl" else "thinking…"
            self.log.insert("end", f"hck_GPT  {self._THINK_FRAMES[0]}  {label}\n",
                            "thinking")
            self.log.tag_configure("thinking", foreground="#8d97a8",
                                   font=(_MONOF, 9, "italic"))
            self.log.see("end")
            self.log.config(state="disabled")
            self._think_frame = 0
            self._thinking_tick()
        except Exception:
            self._think_start = None

    def _thinking_tick(self):
        if getattr(self, "_think_start", None) is None:
            return
        try:
            self._think_frame = (self._think_frame + 1) % len(self._THINK_FRAMES)
            ranges = self.log.tag_ranges("thinking")
            if ranges:
                self.log.config(state="normal")
                pos = f"{ranges[0]}+9c"
                self.log.delete(pos, f"{pos}+1c")
                self.log.insert(pos, self._THINK_FRAMES[self._think_frame], "thinking")
                self.log.config(state="disabled")
            try:
                self.send_btn.config(
                    text=f"  {self._THINK_FRAMES[self._think_frame]}  ...  ")
            except Exception:
                pass
            self._think_after = self.log.after(90, self._thinking_tick)
        except Exception:
            pass

    def _thinking_hide(self):
        try:
            if getattr(self, "_think_after", None):
                self.log.after_cancel(self._think_after)
        except Exception:
            pass
        self._think_after = None
        try:
            ranges = self.log.tag_ranges("thinking")
            if ranges:
                self.log.config(state="normal")
                self.log.delete(ranges[0], ranges[-1])
                self.log.config(state="disabled")
        except Exception:
            pass
        self._think_start = None
        try:
            self.send_btn.config(text="> SEND >")
        except Exception:
            pass

    def _send(self):
        if getattr(self, "_answer_pending", False):
            return          # one question at a time; the text stays in the box
        text = self.entry.get().strip()
        if not text:
            return

        # ── Hidden easter-egg scenes (opt-in: exact secret triggers only) ─────
        try:
            from hck_gpt import easter_eggs as _eggs
            _scene = _eggs.match(text)
        except Exception:
            _scene = None
        if _scene is not None:
            self.entry.delete(0, "end")
            self._play_easter_egg(_scene)
            return

        self.entry.delete(0, "end")

        # ── Record turn start for background grouping ─────────────────────────
        _turn_start = None
        try:
            self.log.config(state="normal")
            _turn_start = self.log.index("end - 1c")
            self.log.config(state="disabled")
        except Exception:
            pass

        # Show user message with animated USER badge
        self._add_user_message(text)

        if not self.chat_handler:
            self.add_message("hck_GPT: (Chat handler not available)")
            return

        import threading
        import time as _time
        box: dict = {}
        ui_lang = getattr(self, '_ui_lang', 'auto')

        # the worker gets the handler and plain values, never the panel
        def _work(h=self.chat_handler, b=box, t=text, lg=ui_lang):
            try:
                b["responses"] = h.process_message(t, ui_lang=lg)
            except Exception as e:
                b["responses"] = [f"hck_GPT: (error: {e})"]

        self._answer_pending = True
        started = _time.time()
        threading.Thread(target=_work, daemon=True, name="hck_gpt-answer").start()

        def _poll():
            try:
                if not self.log.winfo_exists():
                    self._answer_pending = False
                    return
            except Exception:
                self._answer_pending = False
                return
            if "responses" not in box:
                waited = (_time.time() - started) * 1000
                if (getattr(self, "_think_start", None) is None
                        and waited >= self._THINK_DELAY_MS):
                    self._thinking_show()
                if waited >= self._THINK_DELAY_MS:
                    # the SEND button spins too, so the chat bar itself
                    # shows that an answer is on its way
                    try:
                        fr = self._THINK_FRAMES[int(waited / 90) % len(self._THINK_FRAMES)]
                        self.send_btn.config(text=f"  {fr}  ...  ")
                    except Exception:
                        pass
                self.log.after(30, _poll)
                return
            self._thinking_hide()
            try:
                self.send_btn.config(text="> SEND >")
            except Exception:
                pass
            self._answer_pending = False
            self._deliver(text, box["responses"], _turn_start)

        self.log.after(15, _poll)

    # A "§PAUSE" line in an answer splits it: the first part shows at once,
    # then the thinking line spins for _PAUSE_MS and the next part follows
    # (2026-11-17, Marcin: a long answer in parts feels like the program
    # is really working on it). The chat stays busy until the last part.
    _PAUSE_MS = 2000

    def _deliver(self, text, responses, turn_start):
        """Show the answer (UI thread)."""
        _chat_cleared = False
        # Check if we need to clear chat (wizard starting)
        if text.lower() in ["yes", "y", "yeah", "ok", "sure", "tak", "t"]:
            if self.chat_handler.wizard.state == "questions":
                self.clear_chat()
                _chat_cleared = True

        segments = [[]]
        for response in responses:
            if isinstance(response, str) and response.strip() == "§PAUSE":
                segments.append([])
            else:
                segments[-1].append(response)
        # an answer that starts with §PAUSE thinks first (the guide's
        # component check); other empty parts are dropped
        segments = [s for i, s in enumerate(segments)
                    if s or (i == 0 and len(segments) > 1)] or [[]]
        self._answer_pending = True

        def _show(i):
            try:
                if not self.log.winfo_exists():
                    self._answer_pending = False
                    return
            except Exception:
                self._answer_pending = False
                return
            if i > 0:
                self._thinking_hide()
            for response in segments[i]:
                self.add_message(response)
            if i + 1 < len(segments):
                self._thinking_show()
                self.log.after(self._PAUSE_MS, lambda: _show(i + 1))
                return
            # ── Apply conversation turn background (skip if chat was cleared)
            if turn_start and not _chat_cleared:
                self._apply_turn_background(turn_start)
            self._answer_pending = False
            self._refresh_chips()

        _show(0)

    def _refresh_chips(self):
        """Redraw the quick replies for the current state of the chat."""
        strip = getattr(self, "_chips_strip", None)
        if strip is None:
            return
        try:
            for w in strip.winfo_children():
                w.destroy()
            chips = self.chat_handler.suggestions() if self.chat_handler else []
        except Exception:
            chips = []
        # right-aligned over SEND (2026-11-17): packed from the right, so
        # walk the list backwards to keep the reading order
        for label, kind, payload in reversed(chips):
            quiet = label in ("PRZERWIJ", "STOP", "POMIŃ", "SKIP") or not label.isupper()
            bg, fg, bd = (("#11151d", "#aab6c8", "#26303f") if quiet else
                          ("#3a0d1a", "#f6dbe2", "#7a1f35"))
            chip = tk.Label(strip, text=label, font=(_MONOF, 8, "bold"),
                            bg=bg, fg=fg, padx=7, pady=1, cursor="hand2",
                            highlightthickness=1, highlightbackground=bd)
            chip.pack(side="right", padx=(4, 0))

            def _click(e=None, k=kind, v=payload):
                if k == "nav":
                    cb = self._nav_callbacks.get(v)
                    if cb:
                        if v in ("Virtual Memory", "pcworkman.dev", "LibreHardwareMonitor"):
                            cb()
                        else:
                            self._nav_and_fold(cb)
                    return
                if getattr(self, "_answer_pending", False):
                    return
                self.entry.delete(0, "end")
                self.entry.insert(0, v)
                self._send()
            chip.bind("<Button-1>", _click)
            chip.bind("<Enter>", lambda e=None, c=chip: c.config(highlightbackground="#c0182a"))
            chip.bind("<Leave>", lambda e=None, c=chip, b=bd: c.config(highlightbackground=b))

    def clear_chat(self):
        """Clear the chat log and hide both TIP and HOT strips."""
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        # Also dismiss both strips so the cleared state looks consistent
        self._remove_active_tip()
        self._clear_hot()

    def _play_easter_egg(self, timeline):
        """Hidden meme scene: a silent alien/laser strip across the TOP ~30% of the
        chat, while the lyric 'words' arrive as hck_GPT messages below (with dynamic
        background colour). Ends with a confused greeting + the normal command list.
        Silent by design - audio is added later in video editing; only rhythm matters."""
        from hck_gpt import easter_eggs as _eggs
        try:
            self.clear_chat()
            self._egg_configure_tags()
            self._egg_base_bg = self.log.cget("bg")
            W = self.log.winfo_width() or 360
            H = self.log.winfo_height() or 200
            # Compact alien band pinned at the top, capped so the EXPANDED window
            # doesn't get a huge strip swallowing the chat.
            strip_h = max(48, min(int(H * 0.30), 84))
            # Top gap: enough blank lines that the lyric messages always start
            # BELOW the alien band - in both the normal and the expanded window
            # (proportional to the strip, so text is never clipped under it).
            pad_lines = max(4, strip_h // 15 + 2)
            for _ in range(pad_lines):
                try:
                    self.add_message("")
                except Exception:
                    pass
            cv = tk.Canvas(self.log.master, bg=THEME["bg_panel"],
                           highlightthickness=0, bd=0)
            cv.place(in_=self.log, relx=0, rely=0, relwidth=1.0, height=strip_h)
            cv.update_idletasks()
        except Exception:
            return
        self._egg_canvas = cv

        def on_word(txt):
            self._egg_say(str(txt))

        def on_poop():
            self._egg_say("💩 💩 💩")

        def on_end():
            try:
                if cv.winfo_exists():
                    cv.destroy()
            except Exception:
                pass
            try:
                self.log.config(bg=getattr(self, "_egg_base_bg", THEME["bg_panel"]))
            except Exception:
                pass
            self._egg_reset()

        try:
            _eggs.play(cv, timeline, on_word=on_word, on_poop=on_poop,
                       on_end=on_end, width=W, height=strip_h)
        except Exception:
            on_end()

    def _egg_configure_tags(self):
        """One-time vivid background tags for the meme messages (chat-style bg)."""
        if getattr(self, "_egg_tags_done", False):
            return
        bgs = ["#3a0a2a", "#0a2a3a", "#22330a", "#3a200a", "#10103a", "#2a0a0a"]
        for i, c in enumerate(bgs):
            try:
                self.log.tag_configure(f"egg_bg_{i}", background=c)
            except Exception:
                pass
        self._egg_tags_done = True

    def _egg_say(self, txt):
        """Add a meme line as an hck_GPT message with a random coloured background,
        and pulse the whole chat background for chaos."""
        import random
        try:
            self.log.config(state="normal")
            start = self.log.index("end-1c")
        except Exception:
            start = None
        try:
            self.add_message(f"hck_GPT: {txt}")
        except Exception:
            return
        try:
            if start is not None:
                end = self.log.index("end-1c")
                self.log.tag_add(f"egg_bg_{random.randint(0, 5)}", start, end)
            self.log.config(state="disabled")
            self.log.see("end")
            self.log.config(bg=random.choice(["#100018", "#001018", "#0a1800", "#180600"]))
        except Exception:
            pass

    def _egg_reset(self):
        """Confused greeting ('Uff... what was that') + the normal command list."""
        try:
            self.clear_chat()
        except Exception:
            pass
        lang = getattr(self, "_ui_lang", "en")
        if lang == "auto":
            try:
                from utils.i18n import get_lang
                lang = get_lang()
            except Exception:
                lang = "en"
        if lang == "pl":
            self.add_message("hck_GPT: Uff... co to bylo 😵‍💫")
        else:
            self.add_message("hck_GPT: Uff... what was that 😵‍💫")
        self.add_message("")
        try:
            self._add_welcome_tables()
        except Exception:
            try:
                self._welcome()
            except Exception:
                pass

    def _toggle_recording(self):
        """⏺ Nagraj / ⏹ stop: the chat starts or ends the observation note,
        so its answer (and the comparison) lands in the conversation."""
        if getattr(self, "_answer_pending", False):
            return
        try:
            from core import observation
            rec = observation.status()["recording"]
        except Exception:
            rec = False
        en = self._ui_lang == "en"
        self.ask(("stop recording" if en else "zakończ nagrywanie") if rec else
                 ("start recording" if en else "zacznij nagrywanie"))

    def _tick_recording(self):
        try:
            if not self._rec_btn.winfo_exists():
                return
            from core import observation
            st = observation.status()
            en = self._ui_lang == "en"
            if st["recording"]:
                s = st["seconds"]
                self._rec_btn.config(text=f"⏹ {s // 60}:{s % 60:02d}")
            else:
                self._rec_btn.config(text="⏺ Record" if en else "⏺ Nagraj")
            self._rec_btn.after(1000, self._tick_recording)
        except Exception:
            pass

    def _start_optimize_guide(self):
        """The ⚡ Optymalizacja button: starts the optimization guide as if
        the user had typed it (2026-11-17)."""
        if getattr(self, "_answer_pending", False):
            return
        self.ask("optimize my pc" if self._ui_lang == "en" else "zoptymalizuj komputer")

    def _start_service_setup(self):
        """Start the Service Setup wizard via button"""
        if self.chat_handler:
            self.clear_chat()
            responses = self.chat_handler.wizard.start()
            for response in responses:
                self.add_message(response)
        else:
            self.add_message("hck_GPT: Service Setup not available")

    def _toggle_maximize(self):
        """Toggle between normal and maximized chat log height"""
        if self.current_mode == "normal":
            self.current_mode = "maximized"
            self.log.config(height=18)
            self.expand_btn.config(text="⬛ Normal")

            if self.is_open:
                target_h = self.collapsed_h + self._eff_max_h()
                self._animate(self.total_h, target_h, on_end=lambda: setattr(self, 'total_h', target_h))
        else:
            self.current_mode = "normal"
            self.log.config(height=10)
            self.expand_btn.config(text="⬜ Maximize")

            if self.is_open:
                target_h = self.collapsed_h + self._eff_expanded_h()
                self._animate(self.total_h, target_h, on_end=lambda: setattr(self, 'total_h', target_h))
