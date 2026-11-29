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
    "receipt": {"pl": "OSTATNI PARAGON TURBO", "en": "THE LAST TURBO RECEIPT"},
    "receipt_none": {"pl": "Jeszcze nie było. Po Launch PC Workman zmierzy RAM i procesor przed i 30 s po.",
                     "en": "None yet. After a Launch PC Workman measures the RAM and CPU before and 30 s after."},
    "measuring": {"pl": "mierzę…", "en": "measuring…"},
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
    pl = lang == "pl"
    root = tk.Frame(parent, bg=BG)
    root.pack(fill="both", expand=True)
    state = {"open": None, "plan_exists": None}
    refs = {}

    def _go_features():
        try:
            app.current_view = None
            app._switch_to_page("optimization")
        except Exception:
            pass

    def _launch():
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
    hero = hero_banner(root, _tx("title", lang), _tx("sub", lang),
                       stops=["#7f1d1d", "#b45309", "#6d28d9"], height=118,
                       crumbs=nav_crumbs(app, _tx("title", lang)),
                       buttons=[(_tx("launch", lang), _launch, True), (_tx("all", lang), _go_features, False)])
    refs["launch_btn"] = (getattr(hero, "hero_buttons", None) or [None])[0]

    # ── status strip ──────────────────────────────────────────────────────────
    strip = tk.Frame(root, bg=BG)
    strip.pack(fill="x", padx=16, pady=(8, 2))
    refs["state"] = tk.Label(strip, text="", font=(_HDR, 11, "bold"), bg=BG, fg=MUTED)
    refs["state"].pack(side="left")
    refs["armed"] = tk.Label(strip, text="", font=(_BODY, 9), bg=BG, fg=MUTED)
    refs["armed"].pack(side="left", padx=(12, 0))
    game = tk.Frame(strip, bg=BG, cursor="hand2")
    game.pack(side="right")
    refs["game_box"] = tk.Label(game, text="", font=(_BODY, 10, "bold"), bg=BG, fg=MUTED)
    refs["game_box"].pack(side="left")
    gl = tk.Label(game, text=_tx("auto_game", lang), font=(_BODY, 9), bg=BG, fg=TEXT)
    gl.pack(side="left", padx=(4, 0))

    def _toggle_game(e=None):
        _osv().set_turbo_option("auto_on_game", not _osv().turbo_options()["auto_on_game"])
        _refresh()
    for w in (game, refs["game_box"], gl):
        w.bind("<Button-1>", _toggle_game)
    refs["msg"] = tk.Label(root, text="", font=(_BODY, 8, "bold"), bg=BG, fg=GREEN, anchor="w")
    refs["msg"].pack(fill="x", padx=16)

    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True, padx=16, pady=(4, 10))
    left = tk.Frame(body, bg=BG)
    left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg=BG, width=330)
    right.pack(side="left", fill="y", padx=(10, 0))

    feat_box = _section(left, _tx("features", lang))
    refs["feat_box"] = feat_box
    will_box = _section(right, _tx("will", lang))
    refs["will_box"] = will_box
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
        refs["armed"].config(text=txt)
        if refs.get("launch_btn") is not None:
            try:
                refs["launch_btn"].config(text=_tx("stop" if on else "launch", lang))
            except Exception:
                pass
        opts = osv.turbo_options()
        refs["game_box"].config(text="☑" if opts["auto_on_game"] else "☐",
                                fg=GREEN if opts["auto_on_game"] else MUTED)
        if msg is not None:
            refs["msg"].config(text=msg)
        _draw_will(refs["will_box"], osv.turbo_preview(lang), lang)
        _draw_features(refs["feat_box"], opts, osv.turbo_preview(lang), state, lang, _refresh, _go_features)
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
        root.after(2000, _tick)

    _refresh()
    root.after(400, _tick)
    root.turbo_refresh = _refresh           # tests
    root.turbo_state = state
    return root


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
                 wraplength=290).pack(side="left", fill="x", padx=(5, 0))
    if not any_armed:
        tk.Label(box, text=_tx("nothing", lang), font=(_BODY, 8), bg=PANEL, fg=MUTED,
                 wraplength=300, justify="left", anchor="w").pack(fill="x")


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
    elif key == "App Hibernation":
        tk.Label(f, text=_tx("hib_note", lang) + ("  " + p["text"] if armed else ""), font=(_BODY, 8),
                 bg=PANEL2, fg=TEXT, anchor="w", justify="left", wraplength=560).pack(fill="x", pady=(6, 0))
    elif key == "Service Stop":
        tk.Label(f, text=_tx("svc_note", lang) + ("  " + p["text"] if armed else ""), font=(_BODY, 8),
                 bg=PANEL2, fg=TEXT, anchor="w", justify="left", wraplength=560).pack(fill="x", pady=(6, 0))


def _draw_receipt(box, r, lang):
    sig = (r or {}).get("id"), bool((r or {}).get("after"))
    if getattr(box, "_sig", None) == sig:
        return
    box._sig = sig
    _clear(box)
    if not r:
        tk.Label(box, text=_tx("receipt_none", lang), font=(_BODY, 8), bg=PANEL, fg=MUTED,
                 wraplength=300, justify="left", anchor="w").pack(fill="x")
        return
    when = time.strftime("%d.%m %H:%M", time.localtime(r.get("ts", 0)))
    tk.Label(box, text=f"{when}" + (f"  ·  {r['detail']}" if r.get("detail") else ""),
             font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w", wraplength=300,
             justify="left").pack(fill="x")
    b, a = r.get("before") or {}, r.get("after")
    for key, label in (("ram_pct", "RAM"), ("cpu_load", "CPU")):
        row = tk.Frame(box, bg=PANEL)
        row.pack(fill="x", pady=(2, 0))
        tk.Label(row, text=label, font=(_BODY, 9, "bold"), bg=PANEL, fg=TEXT, width=5,
                 anchor="w").pack(side="left")
        bv = b.get(key, -1)
        if a is None:
            val = f"{bv:.0f}% → " + _tx("measuring", lang)
            col = MUTED
        else:
            av = a.get(key, -1)
            val = f"{bv:.0f}% → {av:.0f}%"
            col = GREEN if av < bv else MUTED
        tk.Label(row, text=val, font=(_HDR, 9, "bold"), bg=PANEL, fg=col).pack(side="left")
