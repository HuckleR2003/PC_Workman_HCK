"""ui.pages.turbo_boost - the Turbo Boost page (2026-11-28).

The Dashboard's Turbo Boost button had "Configure", which led to the whole
Optimization Center, and "Launch". Marcin's list for the next version: a page
of its own that says plainly what Turbo Boost is, configures each feature
once, and starts it with one button.

  - what Launch would do RIGHT NOW, before it is clicked, per feature, with
    the reason a feature would not work (no administrator rights);
  - one minimalist row per feature (Turbo Power Plan, RAM Flush, App
    Hibernation, Service Stop): a click unfolds its options, which stay grey
    until "Active in Turbo mode" is ticked;
      RAM Flush       when the RAM stays high, or every 5 / 15 / 30 / 60 min
      Power plan      created already or created on the first Launch, and
                      what Turbo switches to: MAX / default / eco
      App Hibernation and Service Stop: what they would touch, Configure
  - "turn on by itself when a game starts" (core/turbo_auto);
  - the last Turbo receipt: RAM and CPU before and after.

Every option is the same pref the Optimization Center's cards use
(optimization_services.turbo_options / set_turbo_option): no second copy.

2.0.0 (2026-12-07), the modern tab from Marcin's list: one big PLAY in the
middle (a click turns TURBO on, the same button turns it off), under it the
folded list of what TURBO will do and "More in Features", and the
measurement: RAM, CPU and active processes before and 30 s after. When
nothing moved by more than noise it says "no measurable change": a "faster"
we cannot show is the snake oil the research warned about.
"""
from __future__ import annotations

import threading
import time
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR

BG = "#0a0e14"
PANEL = "#0f141c"
PANEL2 = "#131a24"
LINE = "#1f2937"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"
DIM = "#4b5563"
WINE = "#7f1d1d"
WINE_L = "#fca5a5"
GREEN = "#34d399"
AMBER = "#fbbf24"
CHIP = "#1a2230"
CHIP_ON = "#7f1d1d"

_TX = {
    "title": {"pl": "Turbo Boost", "en": "Turbo Boost"},
    "sub": {"pl": "Skonfiguruj raz, przyspieszaj jednym przyciskiem. Turbo włącza naraz wszystko, co tu zaznaczysz, a drugi klik przywraca komputer do zwykłego stanu.",
            "en": "Set it up once, speed up with one button. Turbo turns on everything you tick here at once, and a second click puts the PC back as it was."},
    "launch": {"pl": "Launch Turbo", "en": "Launch Turbo"},
    "stop": {"pl": "Wyłącz Turbo", "en": "Turn Turbo off"},
    "all": {"pl": "Wszystkie funkcje", "en": "All features"},
    "state_on": {"pl": "TURBO WŁĄCZONE", "en": "TURBO ON"},
    "state_off": {"pl": "TURBO WYŁĄCZONE", "en": "TURBO OFF"},
    "armed": {"pl": "{a} z {n} funkcji uzbrojonych", "en": "{a} of {n} features armed"},
    "by_game": {"pl": "włączone przez grę: {g}", "en": "turned on by a game: {g}"},
    "auto_game": {"pl": "Włączaj samo, gdy wykryję grę (i wyłączaj po grze)",
                  "en": "Turn on by itself when a game starts (and off after it)"},
    "will": {"pl": "CO TURBO ZROBI PO KLIKNIĘCIU", "en": "WHAT TURBO WILL DO ON LAUNCH"},
    "features": {"pl": "FUNKCJE TURBO", "en": "TURBO FEATURES"},
    "active_in": {"pl": "Aktywne w trybie Turbo", "en": "Active in Turbo mode"},
    "configure": {"pl": "Konfiguruj ›", "en": "Configure ›"},
    "off_word": {"pl": "nie bierze udziału", "en": "not taking part"},
    "ram_when": {"pl": "Kiedy czyścić RAM:", "en": "When to flush the RAM:"},
    "ram_high": {"pl": "gdy wysoki", "en": "when high"},
    "plan_to": {"pl": "Ustawiaj zawsze, gdy Turbo aktywne:", "en": "Always set while Turbo is on:"},
    "plan_exists": {"pl": "Plan „Turbo PC” jest utworzony w Windows.", "en": "The \"Turbo PC\" plan exists in Windows."},
    "plan_new": {"pl": "Plan „Turbo PC” utworzy się przy pierwszym Launch (kopia planu Wysoka wydajność).",
                 "en": "The \"Turbo PC\" plan is created on the first Launch (a copy of High performance)."},
    "plan_checking": {"pl": "Sprawdzam plany zasilania…", "en": "Checking the power plans…"},
    "plan_admin": {"pl": "Zmiana planu wymaga uruchomienia PC Workmana jako administrator.",
                   "en": "Changing the plan needs PC Workman run as administrator."},
    "hib_note": {"pl": "Wybrane aplikacje zasypiają, gdy Turbo jest włączone, i budzą się po wyłączeniu.",
                 "en": "The chosen apps sleep while Turbo is on and wake up when it goes off."},
    "svc_note": {"pl": "Usługi z profilu zatrzymują się na czas Turbo i wracają po wyłączeniu. Wymaga praw administratora.",
                 "en": "The profile's services stop while Turbo is on and come back afterwards. Needs administrator rights."},
    "receipt": {"pl": "OSTATNI POMIAR TURBO", "en": "THE LAST TURBO MEASUREMENT"},
    "receipt_none": {"pl": "Jeszcze nie było. Po włączeniu PC Workman zmierzy RAM, procesor i aktywne procesy przed i 30 s po.",
                     "en": "None yet. After a launch PC Workman measures the RAM, CPU and active processes before and 30 s after."},
    "measuring": {"pl": "mierzę…", "en": "measuring…"},
    "measuring_long": {"pl": "Mierzę: wynik 30 s po włączeniu.", "en": "Measuring: the result 30 s after the launch."},
    "no_change": {"pl": "Brak mierzalnej zmiany: RAM, procesor i aktywne procesy są jak przed TURBO.",
                  "en": "No measurable change: the RAM, CPU and active processes are as they were before TURBO."},
    "changed": {"pl": "Zmierzona zmiana 30 s po włączeniu.", "en": "A measured change 30 s after the launch."},
    "row_ram": {"pl": "RAM", "en": "RAM"},
    "row_cpu": {"pl": "Procesor", "en": "CPU"},
    "row_procs": {"pl": "Aktywne procesy", "en": "Active processes"},
    "play_off": {"pl": "Kliknij, aby włączyć", "en": "Click to turn on"},
    "play_on": {"pl": "Kliknij, aby wyłączyć", "en": "Click to turn off"},
    "will_fold": {"pl": "Co TURBO zrobi ({n})", "en": "What TURBO will do ({n})"},
    "more": {"pl": "Więcej w Features ›", "en": "More in Features ›"},
    "settings": {"pl": "USTAWIENIA FUNKCJI", "en": "FEATURE SETTINGS"},
    "sub2": {"pl": "Jeden przycisk włącza wszystko, co zaznaczysz po prawej. Drugi klik przywraca komputer do zwykłego stanu.",
             "en": "One button turns on everything you tick on the right. A second click puts the PC back as it was."},
    "fired": {"pl": "✓ Turbo włączone: {x}", "en": "✓ Turbo on: {x}"},
    "nothing": {"pl": "Turbo włączone, ale żadna funkcja nie jest uzbrojona: zaznacz coś poniżej.",
                "en": "Turbo is on, but no feature is armed: tick something below."},
    "off_done": {"pl": "Turbo wyłączone: wszystko wraca do zwykłego stanu.", "en": "Turbo off: everything goes back as it was."},
}
_NAMES = {"Turbo Power Plan": {"pl": "Plan zasilania Turbo", "en": "Turbo Power Plan"},
          "RAM Flush": {"pl": "RAM Flush", "en": "RAM Flush"},
          "App Hibernation": {"pl": "Usypianie aplikacji", "en": "App Hibernation"},
          "Service Stop": {"pl": "Zatrzymanie usług", "en": "Service Stop"}}
_PLAN_MODES = ("max", "default", "eco")
_PLAN_MODE_TEXT = {"max": {"pl": "MAX", "en": "MAX"}, "default": {"pl": "domyślny", "en": "default"},
                   "eco": {"pl": "eco", "en": "eco"}}


def feature_name(key: str, lang: str) -> str:
    return (_NAMES.get(key) or {"pl": key, "en": key})["pl" if lang == "pl" else "en"]
_RAM_EVERY = (0, 5, 15, 30, 60)


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _tx(k, lang, **kw):
    s = _TX[k][lang]
    return s.format(**kw) if kw else s


def _osv():
    from ui.pages import optimization_services as osv
    return osv


def last_turbo_receipt():
    try:
        from core.opt_receipts import get_receipts
        for r in get_receipts():
            if r.get("action") == "Turbo Boost":
                return r
    except Exception:
        pass
    return None


def build_turbo_boost_page(app, parent):
    lang = _lang()
    root = tk.Frame(parent, bg=BG)
    root.pack(fill="both", expand=True)
    state = {"open": None, "plan_exists": None, "will_open": False, "hover": False}
    refs = {}

    def _go_features():
        try:
            app.current_view = None
            app._switch_to_page("optimization")
        except Exception:
            pass

    def _launch(e=None):
        osv = _osv()
        on = not osv.is_turbo_active()
        res = osv.launch_turbo(on)
        try:
            app.turbo_active = res["on"]
        except Exception:
            pass
        if on:
            names = [feature_name(n, lang) for n, ok in res["applied"] if ok]
            msg = _tx("fired", lang, x=", ".join(names)) if names else _tx("nothing", lang)
        else:
            msg = _tx("off_done", lang)
        _refresh(msg)

    from ui.components.hero_banner import hero_banner, nav_crumbs
    hero_banner(root, _tx("title", lang), _tx("sub2", lang),
                stops=["#7f1d1d", "#b45309", "#6d28d9"], height=104,
                crumbs=nav_crumbs(app, _tx("title", lang)))

    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True, padx=16, pady=(8, 10))
    right = tk.Frame(body, bg=BG)
    right.pack(side="right", fill="y", padx=(12, 0))
    left = tk.Frame(body, bg=BG)
    left.pack(side="left", fill="both", expand=True)
    center = tk.Frame(left, bg=BG)
    center.pack(anchor="n")

    # ── the big PLAY ──────────────────────────────────────────────────────────
    play = tk.Canvas(center, width=PLAY, height=PLAY, bg=BG, highlightthickness=0, cursor="hand2")
    play.pack(pady=(4, 2))
    play.bind("<Button-1>", _launch)
    play.bind("<Enter>", lambda e=None: (state.update(hover=True), _draw_play(play, _osv().is_turbo_active(), True)))
    play.bind("<Leave>", lambda e=None: (state.update(hover=False), _draw_play(play, _osv().is_turbo_active(), False)))
    refs["play"] = play
    refs["state"] = tk.Label(center, text="", font=(_HDR, 13, "bold"), bg=BG, fg=MUTED)
    refs["state"].pack()
    refs["armed"] = tk.Label(center, text="", font=(_BODY, 9), bg=BG, fg=MUTED)
    refs["armed"].pack()
    refs["msg"] = tk.Label(center, text="", font=(_BODY, 8, "bold"), bg=BG, fg=GREEN,
                           wraplength=460, justify="center")
    refs["msg"].pack(pady=(2, 0))

    # ── folded "what TURBO will do" + More in Features ───────────────────────
    fold = tk.Frame(center, bg=BG)
    fold.pack(fill="x", pady=(8, 0))
    links = tk.Frame(fold, bg=BG)
    links.pack()
    refs["will_head"] = tk.Label(links, text="", font=(_BODY, 9, "bold"), bg=BG, fg=TEXT, cursor="hand2")
    refs["will_head"].pack(side="left")
    tk.Label(links, text="   ·   ", font=(_BODY, 9), bg=BG, fg=DIM).pack(side="left")
    more = tk.Label(links, text=_tx("more", lang), font=(_BODY, 9, "bold"), bg=BG, fg="#a78bfa", cursor="hand2")
    more.pack(side="left")
    more.bind("<Button-1>", lambda e=None: _go_features())
    will_wrap = tk.Frame(fold, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
    refs["will_wrap"] = will_wrap
    will_box = tk.Frame(will_wrap, bg=PANEL)
    will_box.pack(fill="x", padx=12, pady=8)
    refs["will_box"] = will_box

    def _toggle_will(e=None):
        state["will_open"] = not state["will_open"]
        _refresh()
    refs["will_head"].bind("<Button-1>", _toggle_will)

    game = tk.Frame(center, bg=BG, cursor="hand2")
    game.pack(pady=(8, 0))
    refs["game_box"] = tk.Label(game, text="", font=(_BODY, 10, "bold"), bg=BG, fg=MUTED)
    refs["game_box"].pack(side="left")
    gl = tk.Label(game, text=_tx("auto_game", lang), font=(_BODY, 9), bg=BG, fg=TEXT)
    gl.pack(side="left", padx=(4, 0))

    def _toggle_game(e=None):
        _osv().set_turbo_option("auto_on_game", not _osv().turbo_options()["auto_on_game"])
        _refresh()
    for w in (game, refs["game_box"], gl):
        w.bind("<Button-1>", _toggle_game)

    feat_box = _section(right, _tx("settings", lang))
    refs["feat_box"] = feat_box
    rec_box = _section(right, _tx("receipt", lang))
    refs["rec_box"] = rec_box

    def _check_plan():
        try:
            from core.auto_optimizer import auto_optimizer
            state["plan_exists"] = bool(auto_optimizer.tpp_plan_exists())
        except Exception:
            state["plan_exists"] = False
    threading.Thread(target=_check_plan, daemon=True, name="turbo-plan-check").start()

    def _refresh(msg=None):
        try:
            if not root.winfo_exists():
                return
        except Exception:
            return
        osv = _osv()
        on = osv.is_turbo_active()
        armed = osv.turbo_armed_summary()
        _draw_play(refs["play"], on, state["hover"])
        refs["state"].config(text=_tx("state_on" if on else "state_off", lang),
                             fg=WINE_L if on else MUTED)
        txt = _tx("armed", lang, a=sum(1 for _, a in armed if a), n=len(armed))
        try:
            from core.turbo_auto import started_by_game
            g = started_by_game()
            if on and g:
                txt += "  ·  " + _tx("by_game", lang, g=g)
        except Exception:
            pass
        refs["armed"].config(text=txt + "  ·  " + _tx("play_on" if on else "play_off", lang))
        opts = osv.turbo_options()
        refs["game_box"].config(text="☑" if opts["auto_on_game"] else "☐",
                                fg=GREEN if opts["auto_on_game"] else MUTED)
        if msg is not None:
            refs["msg"].config(text=msg)
        preview = osv.turbo_preview(lang)
        n = sum(1 for p in preview if p["armed"])
        refs["will_head"].config(text=("▾ " if state["will_open"] else "▸ ") + _tx("will_fold", lang, n=n))
        if state["will_open"]:
            _draw_will(refs["will_box"], preview, lang)
            if not refs["will_wrap"].winfo_manager():
                refs["will_wrap"].pack(fill="x", pady=(6, 0))
        else:
            refs["will_wrap"].pack_forget()
        _draw_features(refs["feat_box"], opts, preview, state, lang, _refresh, _go_features)
        _draw_receipt(refs["rec_box"], last_turbo_receipt(), lang)

    def _tick():
        try:
            if not root.winfo_exists():
                return
        except Exception:
            return
        if state.get("_plan_seen") != state["plan_exists"]:
            state["_plan_seen"] = state["plan_exists"]
            _refresh()
        else:
            _draw_receipt(refs["rec_box"], last_turbo_receipt(), lang)
        state["after"] = root.after(2000, _tick)

    def _cancel(e=None):
        if e is not None and e.widget is not root:
            return
        try:
            root.after_cancel(state.get("after"))
        except Exception:
            pass
    root.bind("<Destroy>", _cancel, add="+")
    _refresh()
    state["after"] = root.after(400, _tick)
    root.turbo_refresh = _refresh           # tests
    root.turbo_state = state
    root.turbo_launch = _launch
    refs["toggle_will"], refs["more"], refs["go_features"] = _toggle_will, more, _go_features
    root.turbo_refs = refs
    return root


PLAY = 132


def _draw_play(cv, on, hover):
    """The big round button: PLAY when off, STOP when on."""
    try:
        cv.delete("all")
    except Exception:
        return
    s = PLAY
    m = s / 2
    ring = WINE_L if on else ("#f59e0b" if hover else "#b45309")
    fill = ("#b91c1c" if hover else "#991b1b") if on else ("#9f1d1d" if hover else WINE)
    cv.create_oval(3, 3, s - 3, s - 3, outline=ring, width=2)
    cv.create_oval(13, 13, s - 13, s - 13, fill=fill, outline="")
    if on:
        cv.create_rectangle(m - 15, m - 15, m + 15, m + 15, fill="#fee2e2", outline="")
    else:
        cv.create_polygon(m - 11, m - 21, m - 11, m + 21, m + 23, m, fill="#fee2e2", outline="")


# ── drawing ───────────────────────────────────────────────────────────────────

def _section(parent, title):
    f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
    f.pack(fill="x", pady=(0, 8))
    tk.Label(f, text=title, font=(_BODY, 7, "bold"), bg=PANEL, fg=MUTED, anchor="w").pack(
        fill="x", padx=12, pady=(8, 4))
    inner = tk.Frame(f, bg=PANEL)
    inner.pack(fill="x", padx=12, pady=(0, 8))
    return inner


def _clear(f):
    for w in f.winfo_children():
        w.destroy()


def _draw_will(box, preview, lang):
    _clear(box)
    any_armed = False
    for p in preview:
        if not p["armed"]:
            continue
        any_armed = True
        name = feature_name(p["name"], lang)
        row = tk.Frame(box, bg=PANEL)
        row.pack(fill="x", pady=1)
        tk.Label(row, text="⚠" if p["blocked"] else "›", font=(_BODY, 9, "bold"), bg=PANEL,
                 fg=AMBER if p["blocked"] else WINE_L).pack(side="left", anchor="n")
        t = f"{name}: {p['text']}" + (f" ({p['blocked']})" if p["blocked"] else "")
        tk.Label(row, text=t, font=(_BODY, 8), bg=PANEL, fg=TEXT, anchor="w", justify="left",
                 wraplength=360).pack(side="left", fill="x", padx=(5, 0))
    if not any_armed:
        tk.Label(box, text=_tx("nothing", lang), font=(_BODY, 8), bg=PANEL, fg=MUTED,
                 wraplength=360, justify="left", anchor="w").pack(fill="x")


def _chip(parent, text, on, enabled, cmd):
    bg = CHIP_ON if (on and enabled) else CHIP
    fg = TEXT if (on and enabled) else (MUTED if enabled else DIM)
    w = tk.Label(parent, text=text, font=(_BODY, 8, "bold"), bg=bg, fg=fg, padx=8, pady=2,
                 cursor="hand2" if enabled else "arrow")
    w.pack(side="left", padx=(5, 0))
    if enabled:
        w.bind("<Button-1>", lambda e=None: cmd())
    return w


def _draw_features(box, opts, preview, state, lang, refresh, go_features):
    _clear(box)
    pl = lang == "pl"
    osv = _osv()
    by_name = {p["name"]: p for p in preview}
    for key in ("Turbo Power Plan", "RAM Flush", "App Hibernation", "Service Stop"):
        p = by_name.get(key, {"armed": False, "text": "", "blocked": None})
        armed = p["armed"]
        name = feature_name(key, lang)
        row = tk.Frame(box, bg=PANEL2, cursor="hand2")
        row.pack(fill="x", pady=(0, 4))
        head = tk.Frame(row, bg=PANEL2)
        head.pack(fill="x", padx=10, pady=6)
        tk.Label(head, text="▾" if state["open"] == key else "▸", font=(_BODY, 9), bg=PANEL2,
                 fg=MUTED).pack(side="left")
        tk.Label(head, text=name, font=(_HDR, 10, "bold"), bg=PANEL2, fg=TEXT).pack(side="left", padx=(6, 0))
        tk.Label(head, text=("ON" if armed else "OFF"), font=(_BODY, 7, "bold"),
                 bg=WINE if armed else CHIP, fg=WINE_L if armed else MUTED, padx=6, pady=1).pack(side="right")
        tk.Label(head, text=(p["text"] if armed else _tx("off_word", lang)), font=(_BODY, 8),
                 bg=PANEL2, fg=MUTED if armed else DIM).pack(side="right", padx=(0, 10))

        def _toggle_open(e=None, k=key):
            state["open"] = None if state["open"] == k else k
            refresh()
        for w in [row, head] + list(head.winfo_children()):
            w.bind("<Button-1>", _toggle_open)
        if state["open"] != key:
            continue
        opts_f = tk.Frame(row, bg=PANEL2)
        opts_f.pack(fill="x", padx=28, pady=(0, 8))
        _feature_options(opts_f, key, opts, armed, p, state, lang, refresh, go_features)


def _feature_options(f, key, opts, armed, p, state, lang, refresh, go_features):
    pl = lang == "pl"
    osv = _osv()
    first = tk.Frame(f, bg=PANEL2)
    first.pack(fill="x")
    # "Active in Turbo mode": the switch that unlocks the rest
    if key in ("Turbo Power Plan", "RAM Flush"):
        flag = "tpp_on_turbo" if key == "Turbo Power Plan" else "ram_on_turbo"
        box = tk.Label(first, text="☑" if armed else "☐", font=(_BODY, 11, "bold"), bg=PANEL2,
                       fg=GREEN if armed else MUTED, cursor="hand2")
        box.pack(side="left")
        lbl = tk.Label(first, text=_tx("active_in", lang), font=(_BODY, 9, "bold"), bg=PANEL2,
                       fg=TEXT, cursor="hand2")
        lbl.pack(side="left", padx=(4, 0))
        for w in (box, lbl):
            w.bind("<Button-1>", lambda e=None, fl=flag, a=armed: (osv.set_turbo_option(fl, not a), refresh()))
    cfg = tk.Label(first, text=_tx("configure", lang), font=(_BODY, 8, "bold"), bg=PANEL2,
                   fg="#a78bfa", cursor="hand2")
    cfg.pack(side="right")
    cfg.bind("<Button-1>", lambda e=None: go_features())

    if key == "RAM Flush":
        r = tk.Frame(f, bg=PANEL2)
        r.pack(fill="x", pady=(6, 0))
        tk.Label(r, text=_tx("ram_when", lang), font=(_BODY, 8), bg=PANEL2,
                 fg=TEXT if armed else DIM).pack(side="left")
        for m in _RAM_EVERY:
            t = _tx("ram_high", lang) if m == 0 else ("1 h" if m == 60 else f"{m} min")
            _chip(r, t, opts["ram_every"] == m, armed,
                  lambda m=m: (osv.set_turbo_option("ram_every", m), refresh()))
    elif key == "Turbo Power Plan":
        pe = state.get("plan_exists")
        msg = _tx("plan_checking", lang) if pe is None else _tx("plan_exists" if pe else "plan_new", lang)
        tk.Label(f, text=msg, font=(_BODY, 8, "bold"), bg=PANEL2, fg=GREEN if pe else AMBER,
                 anchor="w").pack(fill="x", pady=(6, 0))
        r = tk.Frame(f, bg=PANEL2)
        r.pack(fill="x", pady=(4, 0))
        tk.Label(r, text=_tx("plan_to", lang), font=(_BODY, 8), bg=PANEL2,
                 fg=TEXT if armed else DIM).pack(side="left")
        for mode in _PLAN_MODES:
            t = _PLAN_MODE_TEXT[mode]["pl" if pl else "en"]
            _chip(r, t, opts["tpp_mode"] == mode, armed,
                  lambda mode=mode: (osv.set_turbo_option("tpp_mode", mode), refresh()))
        if p.get("blocked"):
            tk.Label(f, text=_tx("plan_admin", lang), font=(_BODY, 8), bg=PANEL2, fg=AMBER,
                     anchor="w").pack(fill="x", pady=(4, 0))
            _admin_btn(f)
    elif key == "App Hibernation":
        tk.Label(f, text=_tx("hib_note", lang) + ("  " + p["text"] if armed else ""), font=(_BODY, 8),
                 bg=PANEL2, fg=TEXT, anchor="w", justify="left", wraplength=330).pack(fill="x", pady=(6, 0))
    elif key == "Service Stop":
        tk.Label(f, text=_tx("svc_note", lang) + ("  " + p["text"] if armed else ""), font=(_BODY, 8),
                 bg=PANEL2, fg=TEXT, anchor="w", justify="left", wraplength=330).pack(fill="x", pady=(6, 0))
        _admin_btn(f)


def _admin_btn(parent):
    from ui.components import admin_button
    b = admin_button.add(parent, "turbo_boost")
    if b is not None:
        b.pack(anchor="w", pady=(6, 0))


def _draw_receipt(box, r, lang):
    sig = (r or {}).get("id"), bool((r or {}).get("after"))
    if getattr(box, "_sig", None) == sig:
        return
    box._sig = sig
    _clear(box)
    if not r:
        tk.Label(box, text=_tx("receipt_none", lang), font=(_BODY, 8), bg=PANEL, fg=MUTED,
                 wraplength=360, justify="left", anchor="w").pack(fill="x")
        return
    from core.opt_receipts import compare
    c = compare(r)
    when = time.strftime("%d.%m %H:%M", time.localtime(r.get("ts", 0)))
    detail = ", ".join(feature_name(x.strip(), lang) for x in str(r.get("detail") or "").split(",") if x.strip())
    tk.Label(box, text=f"{when}" + (f"  ·  {detail}" if detail else ""),
             font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w", wraplength=360,
             justify="left").pack(fill="x")
    label = {"ram_pct": _tx("row_ram", lang), "cpu_load": _tx("row_cpu", lang),
             "procs": _tx("row_procs", lang)}
    for key, bv, av, better in c["rows"]:
        row = tk.Frame(box, bg=PANEL)
        row.pack(fill="x", pady=(2, 0))
        tk.Label(row, text=label[key], font=(_BODY, 9, "bold"), bg=PANEL, fg=TEXT, width=15,
                 anchor="w").pack(side="left")
        unit = "" if key == "procs" else "%"
        if av is None:
            val, col = f"{bv:.0f}{unit} → " + _tx("measuring", lang), MUTED
        else:
            val = f"{bv:.0f}{unit} → {av:.0f}{unit}"
            col = GREEN if better else MUTED
        tk.Label(row, text=val, font=(_HDR, 9, "bold"), bg=PANEL, fg=col).pack(side="left")
    if not c["done"]:
        verdict, col = _tx("measuring_long", lang), MUTED
    elif c["changed"]:
        verdict, col = _tx("changed", lang), GREEN
    else:
        verdict, col = _tx("no_change", lang), AMBER
    tk.Label(box, text=verdict, font=(_BODY, 8, "bold"), bg=PANEL, fg=col, anchor="w",
             wraplength=360, justify="left").pack(fill="x", pady=(4, 0))
