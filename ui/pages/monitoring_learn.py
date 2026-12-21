"""
ui/pages/monitoring_learn.py - the knowledge panel of Monitoring & Learning (2026-11-28).

Marcin: the page should not be a wall of cards that could scare someone.
"What PC Workman has learned" becomes one panel with views to switch:

    Learning centre   per workload: how far it learned (a small bar with the
                      learned range in its middle), time observed, the usual
                      CPU / RAM / GPU, and small tiles around it
    Your day          hours x weekdays, usual sleep, today against a usual day
    Games             each game: time, load, temperature, what holds it back
    Stability         health, sudden shutdowns, Windows Update, the firewall
                      (monitoring_stability.py)
    Programs          what runs every day, what is new
    Everything        how the learning went, then every learned and stored
                      figure, in tiles that open on a click (for us: is the
                      learning right and current)

The tiles of the learning centre lead on (2026-12-18): the games to Games,
the normal to Everything, the rest to the history behind the number.

Only one view shows at a time. Numbers come from core.thermal_baseline (now)
and core.learned_profile (read once on a worker thread).
"""
from __future__ import annotations

import tkinter as tk

from utils.fonts import UI as _BODY, MONO as _MONO, HDR as _HDR

try:
    from utils.i18n import t as _t
except ImportError:  # pragma: no cover
    def _t(key, default="", **kw):
        return (default or key).format(**kw) if kw else (default or key)

from ui.components.fit import wrap_to_width
from ui.pages import monitoring_known as mk

PANEL = "#0c1018"
CARD = "#10151e"
CARD_HI = "#141b27"
EDGE = "#1e293b"
TEXT = "#e2e8f0"
MUTED = "#8d97a8"
DIM = "#74839a"
VIOLET = "#818cf8"
OK_C = "#22c55e"
WARN_C = "#f59e0b"

LEVEL_COL = {"no_data": "#334155", "initializing": "#64748b", "learning": "#818cf8",
             "basic": "#38bdf8", "trained": "#34d399", "calibrated": "#22c55e"}

VIEWS = [("learn", "Learning centre"), ("day", "Your day"), ("games", "Games"),
         ("stability", "Stability"), ("programs", "Programs"), ("all", "Everything")]
WORKLOADS = [("idle", "Idle"), ("light", "Light"), ("medium", "Medium"), ("heavy", "Heavy"), ("gaming", "Gaming")]

_STATE = {"view": "learn", "fact": 0}       # the chosen view stays while the program runs


def _tb():
    try:
        from core.thermal_baseline import thermal_baseline
        return thermal_baseline
    except Exception:
        return None


def build_learn_panel(parent, app=None):
    tb = _tb()
    section = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=EDGE)
    section.pack(fill="x", padx=15, pady=(10, 10))
    tk.Frame(section, bg="#6366f1", height=2).pack(fill="x")

    top = tk.Frame(section, bg=PANEL)
    top.pack(fill="x", padx=14, pady=(10, 0))
    from ui.components import app_icons as _ic          # an emoji here cost 0.7 s: Windows loads its emoji font
    tk.Label(top, image=_ic.icon("pulse", 18, VIOLET, master=top) or "", bg=PANEL).pack(side="left")
    tk.Label(top, text=" " + _t("monitoring.learn.header", default="WHAT PC WORKMAN HAS LEARNED"),
             font=(_HDR, 12, "bold"), bg=PANEL, fg="#c7d2fe").pack(side="left")
    reb = tk.Label(top, text="↻ " + _t("monitoring.learn2.rebuild", default="Rebuild"), font=(_MONO, 7, "bold"),
                   bg="#13182a", fg=VIOLET, cursor="hand2", padx=8, pady=2)
    reb.pack(side="right")
    upd = tk.Label(top, text="", font=(_MONO, 7), bg=PANEL, fg=DIM)
    upd.pack(side="right", padx=(0, 8))

    # view switcher
    chips_row = tk.Frame(section, bg=PANEL)
    chips_row.pack(fill="x", padx=12, pady=(10, 6))
    body = tk.Frame(section, bg=PANEL)
    body.pack(fill="x", padx=12, pady=(0, 10))
    data = {"profile": None}
    chips = {}

    def paint():
        for key, lb in chips.items():
            on = key == _STATE["view"]
            lb.config(bg="#312e81" if on else "#121826", fg="#e0e7ff" if on else MUTED)

    def show(key):
        _STATE["view"] = key
        paint()
        for w in body.winfo_children():
            w.destroy()
        prof = data["profile"]
        if key == "learn":
            _view_learn(body, tb, prof, app, show)
        elif prof is None:
            tk.Label(body, text=_t("monitoring.ui.collecting", default="Collecting data…"), font=(_BODY, 9),
                     bg=PANEL, fg=DIM).pack(anchor="w", padx=4, pady=10)
        elif key == "day":
            mk.day_view(body, prof.get("rhythm") or {}, prof.get("today") or {})
        elif key == "games":
            games_view(body, prof.get("games") or [])
        elif key == "stability":
            from ui.pages.monitoring_stability import StabilityView
            StabilityView(body, prof.get("stability") or {}, app)
        elif key == "programs":
            mk._programs_card(body, prof.get("programs") or {}, app)
        elif key == "all":
            story_strip(body, prof.get("story") or [])
            _view_all(body, prof.get("everything") or [])

    for key, default in VIEWS:
        lb = tk.Label(chips_row, text=_t(f"monitoring.learn2.view.{key}", default=default), font=(_BODY, 9, "bold"),
                      bg="#121826", fg=MUTED, padx=12, pady=5, cursor="hand2")
        lb.pack(side="left", padx=(0, 6))
        lb.bind("<Button-1>", lambda e=None, k=key: show(k))
        lb.bind("<Enter>", lambda e=None, w=lb, k=key: w.config(fg=TEXT) if k != _STATE["view"] else None)
        lb.bind("<Leave>", lambda e=None: paint())
        chips[key] = lb

    def load():
        def _work():
            from core.learned_profile import collect
            return collect()

        def _done(prof):
            data["profile"] = prof or {}
            try:
                if body.winfo_exists():
                    show(_STATE["view"])
            except Exception:
                pass
        try:
            from ui import bg as _bg_ui
            _bg_ui.run(section, _work, _done, name="learn-panel")
        except Exception:
            _done(_work())

    def rebuild(_=None):
        reb.config(text="↻ …", fg=DIM)

        def _work():
            if tb is not None:
                tb.rebuild(force=True)
            try:
                from core.voltage_analyzer import voltage_analyzer
                voltage_analyzer.rebuild(force=True)
            except Exception:
                pass
            from core.learned_profile import collect
            return collect()

        def _done(prof):
            data["profile"] = prof or {}
            reb.config(text="↻ " + _t("monitoring.learn2.rebuild", default="Rebuild"), fg=VIOLET)
            _upd()
            show(_STATE["view"])
        try:
            from ui import bg as _bg_ui
            _bg_ui.run(section, _work, _done, name="learn-rebuild")
        except Exception:
            _done(_work())

    def _upd():
        if tb is not None:
            try:
                upd.config(text=rebuilt_ago(float(tb._raw.get("last_update", 0) or 0)))
            except Exception:
                pass

    reb.bind("<Button-1>", rebuild)
    _upd()
    show(_STATE["view"])
    load()
    section.show_view = show        # other parts of the page lead here
    return section


# ── learning centre ──────────────────────────────────────────────────────────
def learned_bar(parent, pct: int, level: str, text: str, width: int = 170, bg=CARD) -> tk.Canvas:
    """A small bar filled to how far a workload is learned, the learned range in its middle."""
    cv = tk.Canvas(parent, width=width, height=18, bg=bg, highlightthickness=0)
    cv.create_rectangle(0, 2, width, 16, fill="#161c28", outline="")
    fw = int(width * max(0, min(pct, 100)) / 100)
    if fw:
        cv.create_rectangle(0, 2, fw, 16, fill=LEVEL_COL.get(level, VIOLET), outline="")
    cv.create_text(width / 2, 9, text=text, font=(_MONO, 8, "bold"), fill="#f8fafc" if fw > width * 0.45 else TEXT)
    return cv


def _view_learn(body, tb, prof, app, show=None) -> None:
    wrap = tk.Frame(body, bg=PANEL)
    wrap.pack(fill="x")
    wrap.grid_columnconfigure(0, weight=0)
    wrap.grid_columnconfigure(1, weight=1, minsize=300)
    left = tk.Frame(wrap, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
    right = tk.Frame(wrap, bg=PANEL)
    right.grid(row=0, column=1, sticky="nsew")
    right.below = None

    def place(e=None):
        """Beside the table, or under it when the window is narrow."""
        below = wrap.winfo_width() < left.winfo_reqwidth() + 330
        if below == right.below:
            return
        right.below = below
        left.grid_configure(columnspan=2 if below else 1, padx=(0, 0 if below else 8))
        right.grid_configure(row=1 if below else 0, column=0 if below else 1, columnspan=2 if below else 1,
                             pady=(8 if below else 0, 0))
        wrap.grid_columnconfigure(1, minsize=0 if below else 300)
    wrap.bind("<Configure>", place)

    if tb is None:
        tk.Label(left, text=_t("monitoring.learn2.no_engine", default="The learning engine is not available."),
                 font=(_BODY, 9), bg=CARD, fg=DIM).pack(anchor="w", padx=12, pady=12)
        return
    try:
        pm = tb.primary_metric()
        unit = tb.metric_unit(pm)
        status = tb.training_status(pm)
        head = tb.metric_label(pm).upper()
    except Exception:
        pm, unit, status, head = "cpu_load", "%", {}, "CPU"
    norms = (prof or {}).get("norms") or {}

    hdr = tk.Frame(left, bg=CARD)
    hdr.pack(fill="x", padx=12, pady=(10, 2))
    tk.Label(hdr, text=_t("monitoring.learn2.by_workload", default="BY WORKLOAD · {m}", m=head),
             font=(_MONO, 8, "bold"), bg=CARD, fg="#fbbf24").pack(side="left")
    table = tk.Frame(left, bg=CARD)
    table.pack(fill="x", padx=12)
    for c, px in enumerate((92, 182, 92, 150, 110)):
        table.grid_columnconfigure(c, minsize=px)
    heads = ("", _t("monitoring.learn2.col_learned", default="learned · usual range"),
             _t("monitoring.known.col_time", default="time"), "CPU · RAM · GPU", "")
    for c, txt in enumerate(heads):
        tk.Label(table, text=txt, font=(_MONO, 7, "bold"), bg=CARD, fg=DIM, anchor="w").grid(
            row=0, column=c, sticky="w", pady=(0, 2))
    for r, (key, default) in enumerate(WORKLOADS, start=1):
        info = status.get(key) or {}
        n = int(info.get("n", 0))
        level = info.get("level", "no_data")
        pct = int(info.get("training_pct", 0))
        tk.Label(table, text=_t(f"monitoring.learn.bucket.{key}", default=default), font=(_MONO, 8), bg=CARD,
                 fg=TEXT, anchor="w").grid(row=r, column=0, sticky="w", pady=2)
        rng = (f"{info.get('p5', 0):.0f}-{info.get('p95', 0):.0f}{unit}" if n >= 20
               else _t("monitoring.learn2.no_data", default="no data yet") if n == 0
               else _t("monitoring.learn2.learning", default="learning…"))
        learned_bar(table, pct, level, rng).grid(row=r, column=1, sticky="w", padx=(0, 10))
        nm = norms.get(key) or {}
        mins = nm.get("minutes")
        tk.Label(table, text=mk._minutes(mins) if mins else "--", font=(_MONO, 8), bg=CARD, fg=MUTED,
                 anchor="w").grid(row=r, column=2, sticky="w")
        loads = (f"{mk._num(nm.get('cpu'), '%')} · {mk._num(nm.get('ram'), '%')} · {mk._num(nm.get('gpu'), '%')}"
                 if mins else "--")
        tk.Label(table, text=loads, font=(_MONO, 8), bg=CARD, fg="#9fb1c7", anchor="w").grid(row=r, column=3, sticky="w")
        tk.Label(table, text=_t(f"monitoring.learn.level.{level}", default=level), font=(_MONO, 8, "bold"), bg=CARD,
                 fg=LEVEL_COL.get(level, MUTED), anchor="w").grid(row=r, column=4, sticky="w")
    tk.Label(left, text=_t("monitoring.learn2.bar_note",
                           default="The bar fills as each workload is learned; inside it, the range that is normal here (5-95%)."),
             font=(_BODY, 7), bg=CARD, fg=DIM, anchor="w", justify="left", wraplength=520).pack(fill="x", padx=12,
                                                                                                    pady=(6, 10))
    _side_tiles(right, tb, pm, status, prof, app, show)
    standing_strip(wrap, (prof or {}).get("standing") or [], app)
    fact_strip(wrap, (prof or {}).get("facts") or [])
    # three small 24 h charts stood here: the load chart right below shows the
    # same day, larger, and its tiles open the same histories (2026-12-18)


def standing_strip(wrap, standing: list, app=None) -> bool:
    """One amber strip per standing item (2026-12-05): learned from days of
    history, worded as in hck_GPT. A click opens where it is improved."""
    if not standing:
        return False
    try:
        from utils.i18n import get_lang
        lang = get_lang()
    except Exception:
        lang = "en"
    from core.standing_issues import line
    box = tk.Frame(wrap, bg=PANEL)
    box.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    for issue in standing:
        txt = line(issue, lang, link=False)
        if not txt:
            continue
        strip = tk.Frame(box, bg=CARD, highlightthickness=1, highlightbackground=WARN_C)
        strip.pack(fill="x", pady=(0, 4))
        lb = tk.Label(strip, text="●  " + txt + ("  →" if app is not None else ""), font=(_BODY, 8),
                      bg=CARD, fg=WARN_C, anchor="w", justify="left", wraplength=900, cursor="hand2")
        lb.pack(fill="x", padx=10, pady=6)

        def _go(e=None):
            # app is the main window or a page holding it as .app
            fn = (getattr(app, "open_upgrade_readiness", None)
                  or getattr(getattr(app, "app", None), "open_upgrade_readiness", None))
            try:
                if fn:
                    fn("ram")
            except Exception:
                pass
        if app is not None:
            lb.bind("<Button-1>", _go)
    return True


FACT_BG, FACT_EDGE, FACT_FG = "#1b1230", "#4c3a86", "#c4b5fd"


def fact_strip(wrap, facts: list) -> bool:
    """CIEKAWOSTKA (2026-12-18): one true fact about this PC, the same badge and
    colour as in hck_GPT. A click anywhere shows the next one."""
    if not facts:
        return False
    try:
        from utils.i18n import get_lang
        i = 0 if get_lang() == "pl" else 1
    except Exception:
        i = 1
    strip = tk.Frame(wrap, bg=FACT_BG, highlightthickness=1, highlightbackground=FACT_EDGE, cursor="hand2")
    strip.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    badge = tk.Label(strip, text=_t("monitoring.learn2.fact", default="DID YOU KNOW"), font=(_MONO, 7, "bold"), bg="#2e1f52",
                     fg=FACT_FG, padx=6, pady=2)
    badge.pack(side="left", padx=(10, 10), pady=8)
    big = tk.Label(strip, text="", font=(_HDR, 14, "bold"), bg=FACT_BG, fg="#ede9fe")
    big.pack(side="left")
    more = tk.Label(strip, text="", font=(_MONO, 7, "bold"), bg=FACT_BG, fg=FACT_FG)
    more.pack(side="right", padx=10)
    txt = tk.Label(strip, text="", font=(_BODY, 8), bg=FACT_BG, fg="#cfc7ea", anchor="w", justify="left", width=1)
    txt.pack(side="left", fill="x", expand=True, padx=(12, 6), pady=6)
    wrap_to_width(txt, txt, pad=4)

    def draw():
        n = _STATE["fact"] % len(facts)
        f = facts[n]
        big.config(text=f["big"][i])
        txt.config(text=f["text"][i])
        more.config(text=f"{n + 1}/{len(facts)}  ›" if len(facts) > 1 else "")

    def nxt(e=None):
        _STATE["fact"] = (_STATE["fact"] + 1) % len(facts)
        draw()
    for w in (strip, badge, big, txt, more):
        w.bind("<Button-1>", nxt)
    strip.bind("<Enter>", lambda e=None: strip.config(highlightbackground=FACT_FG))
    strip.bind("<Leave>", lambda e=None: strip.config(highlightbackground=FACT_EDGE))
    draw()
    return True


def _tile(parent, row, col, title, big, sub="", col_big=TEXT, click=None):
    """One figure. With click: it lights up under the mouse and leads on.

    width=1 on the labels: the grid alone decides how wide a tile is. With a
    width of their own the wrapped texts widened the tile, the tile re-wrapped
    the texts, and at some window sizes that never ended (2026-12-18)."""
    t = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    t.grid(row=row, column=col, sticky="nsew")
    tk.Label(t, text=title, font=(_MONO, 7, "bold"), bg=CARD, fg=DIM, anchor="w", width=1).pack(fill="x", padx=10, pady=(8, 0))
    big_l = tk.Label(t, text=big, font=(_HDR, 15, "bold"), bg=CARD, fg=col_big, anchor="w", width=1)
    big_l.pack(fill="x", padx=10)
    wrap_to_width(big_l, t, pad=24)      # "a short while" on a narrow screen
    if sub:
        lb = tk.Label(t, text=sub, font=(_BODY, 7), bg=CARD, fg=MUTED, anchor="w", justify="left", wraplength=120, width=1)
        lb.pack(fill="x", padx=10, pady=(0, 8))
        wrap_to_width(lb, t, pad=26)
    if click is not None:
        tk.Label(t, text="›", font=(_HDR, 12), bg=CARD, fg=VIOLET).place(relx=1.0, x=-8, y=3, anchor="ne")
        from ui.pages.monitoring_stability import light_up
        light_up(t, VIOLET, click)
    return t


def shift_tile(shift: dict) -> tuple:
    """(big, sub, color) of "warmer or cooler than before" for the same load."""
    d = (shift or {}).get("delta")
    if d is None:
        left = (shift or {}).get("days_left")
        return ("…", _t("monitoring.learn2.shift_wait", default="first answer in about {n} days", n=left) if left
                else _t("monitoring.learn2.shift_none", default="needs a temperature sensor"), MUTED)
    part = shift["part"].upper()
    if abs(d) < 1.0:
        return (_t("monitoring.learn2.shift_same", default="no change"),
                _t("monitoring.learn2.shift_sub", default="{p}, same load, last week", p=part), OK_C)
    if d > 0:
        sub = _t("monitoring.learn2.shift_up", default="{p} warmer than before at the same load", p=part)
    else:
        sub = _t("monitoring.learn2.shift_down", default="{p} cooler than before at the same load", p=part)
    return f"{d:+.1f} °C".replace("-", "−"), sub, OK_C if d < 0 else WARN_C if d >= 3 else TEXT


def _arrange(right) -> None:
    """The tiles six in a row under the table, three beside it, two when
    it is tight: the page stays
    as short as the window lets it."""
    tiles = right.grid_slaves()[::-1]
    state = {"n": 0}

    def place(e=None):
        w = e.width if e is not None else 500
        n = 2 if w < 420 else 6 if getattr(right, "below", False) and w >= 780 else 3
        if n == state["n"]:
            return
        state["n"] = n
        for c in range(6):
            right.grid_columnconfigure(c, weight=1 if c < n else 0, uniform="t" if c < n else "")
        rows = (len(tiles) + n - 1) // n
        for r in range(3):
            right.grid_rowconfigure(r, weight=1 if r < rows else 0)
        for i, t in enumerate(tiles):
            t.grid(row=i // n, column=i % n, sticky="nsew", padx=(0 if i % n == 0 else 8, 0),
                   pady=(0 if i < n else 8, 0))
    place()
    right.bind("<Configure>", place)


def _side_tiles(right, tb, pm, status, prof, app, show=None) -> None:
    try:
        from utils.i18n import get_lang
        lang = get_lang()
    except Exception:
        lang = "en"
    try:
        pct = tb.overall_training_pct(pm)
        hours = tb.total_observed_hours()
        since = tb.learning_since_str(lang)
        rare = set(tb.training_breakdown(pm)["rare"])
    except Exception:
        pct, hours, since, rare = 0, 0.0, "-", set()
    col = OK_C if pct >= 80 else WARN_C if pct >= 40 else VIOLET

    def history(span):
        """All the parts on one time axis, as far back as the number speaks of."""
        if hasattr(app, "open_activity_memory"):
            return lambda: app.open_activity_memory("hardware", span=span)
        return None
    _tile(right, 0, 0, _t("monitoring.learn2.t_known", default="KNOWS YOUR NORMAL"), f"{pct}%",
          _t("monitoring.learn.observed", default="{h} h observed", h=f"{hours:.1f}"), col,
          (lambda: show("all")) if show else None)
    _tile(right, 0, 1, _t("monitoring.learn2.t_since", default="LEARNING FOR"), since,
          _t("monitoring.learn2.t_since_sub", default="the longer, the smarter the alerts"), TEXT, history("ALL"))
    still = [_t(f"monitoring.learn.bucket.{k}", default=d) for k, d in WORKLOADS
             if (status.get(k) or {}).get("level") not in ("trained", "calibrated") and k not in rare]
    rare_l = [_t(f"monitoring.learn.bucket.{k}", default=d) for k, d in WORKLOADS
              if k in rare and (status.get(k) or {}).get("level") not in ("trained", "calibrated")]
    _tile(right, 1, 0, _t("monitoring.learn2.t_next", default="STILL LEARNING"),
          str(len(still)), ", ".join(still) or _t("monitoring.learn2.nothing", default="nothing"),
          WARN_C if still else OK_C)
    _tile(right, 1, 1, _t("monitoring.learn2.t_rare", default="RARE ON THIS PC"), str(len(rare_l)),
          ", ".join(rare_l) or "-", MUTED)
    games = (prof or {}).get("games") or []
    _tile(right, 2, 0, _t("monitoring.learn2.t_games", default="GAMES SEEN"), str(len(games)),
          ", ".join(g["name"] for g in games[:3]) or "-", TEXT, (lambda: show("games")) if show else None)
    # sudden shutdowns stood here: they have the whole Stability view now
    big, sub, col = shift_tile((prof or {}).get("shift") or {})
    _tile(right, 2, 1, _t("monitoring.learn2.t_shift", default="CHANGE OF YOUR NORMAL"), big, sub, col, history("30D"))
    _arrange(right)


# ── games: the list and a ranking beside it (2026-11-28) ─────────────────────
def games_view(body, games: list) -> None:
    wrap = tk.Frame(body, bg=PANEL)
    wrap.pack(fill="x")
    wrap.grid_columnconfigure(0, weight=3)
    wrap.grid_columnconfigure(1, weight=2)
    left = tk.Frame(wrap, bg=PANEL)
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
    right = tk.Frame(wrap, bg=PANEL)
    right.grid(row=0, column=1, sticky="nsew")
    mk._games_card(left, games)
    ranking(right, games)


MEDAL = ("#fbbf24", "#cbd5e1", "#d97706")


def ranking(parent, games: list) -> None:
    """Top games by total time: the most played first, with a bar of its share."""
    box = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    box.pack(fill="x")
    tk.Label(box, text=_t("monitoring.learn2.top_games", default="MOST PLAYED"), font=(_MONO, 9, "bold"), bg=CARD,
             fg="#a5f3fc").pack(anchor="w", padx=12, pady=(8, 6))
    top = sorted(games, key=lambda g: -g["minutes"])[:8]
    if not top:
        tk.Label(box, text="-", font=(_BODY, 9), bg=CARD, fg=DIM).pack(anchor="w", padx=12, pady=(0, 10))
        return
    most = top[0]["minutes"] or 1
    total = sum(g["minutes"] for g in games) or 1
    for i, g in enumerate(top):
        row = tk.Frame(box, bg=CARD)
        row.pack(fill="x", padx=12, pady=(0, 6))
        line = tk.Frame(row, bg=CARD)
        line.pack(fill="x")
        tk.Label(line, text=f"{i + 1}", font=(_HDR, 11, "bold"), bg=CARD, fg=MEDAL[i] if i < 3 else DIM,
                 width=2, anchor="w").pack(side="left")
        tk.Label(line, text=g["name"], font=(_BODY, 9, "bold" if i == 0 else "normal"), bg=CARD, fg=TEXT,
                 anchor="w").pack(side="left")
        share = g["minutes"] / total * 100
        tk.Label(line, text=f"{mk._minutes(g['minutes'])}  ·  {share:.0f}%", font=(_MONO, 8),
                 bg=CARD, fg=MUTED).pack(side="right")
        bar = tk.Canvas(row, height=4, bg=CARD, highlightthickness=0)
        bar.pack(fill="x", padx=(26, 0), pady=(2, 0))
        k = g["minutes"] / most
        colr = MEDAL[i] if i < 3 else VIOLET

        def _d(e=None, c=bar, k=k, colr=colr):
            c.delete("all")
            w = c.winfo_width()
            c.create_rectangle(0, 0, w, 4, fill="#1b2230", outline="")
            c.create_rectangle(0, 0, max(3, int(w * k)), 4, fill=colr, outline="")
        bar.bind("<Configure>", _d)
    tk.Label(box, text=_t("monitoring.known.last_30", default="last 30 days"), font=(_BODY, 7), bg=CARD,
             fg=DIM).pack(anchor="e", padx=12, pady=(0, 8))


# ── how the learning went (2026-12-18) ───────────────────────────────────────
STORY_COL = {"first": "#818cf8", "game": "#8b5cf6", "longest": "#8b5cf6", "hot": "#f59e0b", "busiest": "#22d3ee",
             "change": "#60a5fa"}


def story_text(e: dict) -> tuple:
    """(heading, line) of one moment."""
    key = e["key"]
    if key == "change":
        what = e.get("what") if e.get("what") in ("windows", "gpu_driver", "memory_integrity") else "windows"
        return _t(f"activity.sys_{what}", default="Windows update"), (e.get("text") or "").split(": ")[-1]
    v = mk._minutes(e["min"]) if e.get("min") else f"{e.get('temp') or 0:.0f} °C"
    return (_t(f"monitoring.story.{key}", default=key),
            _t(f"monitoring.story.{key}_sub", default="{who} {v}", who=e.get("who") or "", v=v))


def story_strip(body, story: list) -> None:
    """The first record, the first game, the records of this PC and the
    changes of Windows, in the order they happened."""
    if len(story) < 2:
        return
    from datetime import datetime
    from ui.pages.activity_memory import _sc
    box = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    box.pack(fill="x", pady=(0, 10))
    tk.Label(box, text=_t("monitoring.story.title", default="HOW I GOT TO KNOW THIS PC"), font=(_HDR, 10, "bold"), bg=CARD,
             fg="#a5f3fc", anchor="w").pack(fill="x", padx=12, pady=(8, 0))
    cv = tk.Canvas(box, height=_sc(84), bg=CARD, highlightthickness=0)
    cv.pack(fill="x", padx=12, pady=(2, 8))

    def draw(e=None):
        cv.delete("all")
        w = max(cv.winfo_width(), 200)
        fit = max(2, int(w // _sc(128)))
        items = story if len(story) <= fit else story[:1] + story[-(fit - 1):]
        step = w / len(items)
        y = _sc(10)
        cv.create_line(6, y, (len(items) - 1) * step + 6, y, fill="#2a3446", width=2)
        for i, ev in enumerate(items):
            x = i * step + 6
            col = STORY_COL.get(ev["key"], VIOLET)
            cv.create_oval(x - 5, y - 5, x + 5, y + 5, fill=col, outline=CARD, width=2)
            head, line = story_text(ev)
            top = cv.create_text(x - 5, y + _sc(9), text=f"{datetime.fromtimestamp(ev['ts']):%d.%m}", anchor="nw",
                                 font=(_MONO, 8), fill=col)
            mid = cv.create_text(x - 5, cv.bbox(top)[3], text=head, anchor="nw", font=(_BODY, 8, "bold"), fill=TEXT,
                                 width=step - 12)
            cv.create_text(x - 5, cv.bbox(mid)[3], text=line, anchor="nw", font=(_BODY, 8), fill=MUTED, width=step - 12)
        need = cv.bbox("all")[3] + 4
        if abs(need - int(cv.cget("height"))) > 3:
            cv.config(height=need)
    cv.bind("<Configure>", draw)



# ── everything ───────────────────────────────────────────────────────────────
_PREFIX = {"cpu_temp": ("monitoring.all.p.cpu_temp", "CPU temp"), "gpu_temp": ("monitoring.all.p.gpu_temp", "GPU temp"),
           "cpu_load": ("monitoring.all.p.cpu_load", "CPU load"), "event": ("monitoring.all.p.event", "Events"),
           "power": ("monitoring.all.p.power", "Windows log"), "rail": ("monitoring.all.p.rail", "Rail")}


def row_label(label: str) -> str:
    """'gpu_temp:idle' -> 'GPU temp · Idle', 'minutes' -> its own translation."""
    if ":" in label:
        a, b = label.split(":", 1)
        key, default = _PREFIX.get(a, (f"monitoring.all.p.{a}", a))
        bucket = dict(WORKLOADS).get(b)
        second = (_t(f"monitoring.learn.bucket.{b}", default=bucket) if bucket
                  else _t(f"monitoring.all.k.{b}", default=b.replace("_", " ")))
        return f"{_t(key, default=default)} · {second}"
    return _t(f"monitoring.all.r.{label}", default=label.replace("_", " "))


_LEVELS = ("no_data", "initializing", "learning", "basic", "trained", "calibrated")


def row_value(value: str) -> str:
    """The learning level at the end of a norm row in the interface language."""
    head, sep, last = value.rpartition(" · ")
    if sep and last in _LEVELS:
        return f"{head}{sep}{_t(f'monitoring.learn.level.{last}', default=last)}"
    return value


def rebuilt_ago(ts: float, now: float = None) -> str:
    """'przeliczono 3 h temu' / 'rebuilt 3 h ago' (last_update_str() was English only)."""
    import time as _time
    if not ts:
        return ""
    d = max(0.0, (_time.time() if now is None else now) - ts)
    if d < 3600:
        v = _t("monitoring.learn2.ago_min", default="{n} min", n=max(1, int(d / 60)))
    elif d < 86400:
        v = _t("monitoring.learn2.ago_h", default="{n} h", n=int(d / 3600))
    else:
        v = _t("monitoring.learn2.ago_d", default="{n} d", n=int(d / 86400))
    return _t("monitoring.learn2.rebuilt_ago", default="rebuilt {t} ago", t=v)


def _view_all(body, tiles: list) -> None:
    tk.Label(body, text=_t("monitoring.all.intro",
                           default="Every figure PC Workman has learned or stored, for checking that the learning is right and current. Click a tile to open it."),
             font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w", justify="left", wraplength=900).pack(fill="x", pady=(0, 6))
    grid = tk.Frame(body, bg=PANEL)
    grid.pack(fill="x")
    for c in range(3):
        grid.grid_columnconfigure(c, weight=1, uniform="a")
    for i, t in enumerate(tiles):
        _all_tile(grid, i // 3, i % 3, t)
    tk.Label(body, text=_t("monitoring.all.legend",
                           default="n = recorded minutes · ± = standard deviation · a-b = the 5-95% range · the word is the learning level."),
             font=(_BODY, 7), bg=PANEL, fg=DIM, anchor="w").pack(fill="x", pady=(4, 0))


def _all_tile(grid, r, c, tile) -> None:
    box = tk.Frame(grid, bg=CARD, highlightthickness=1, highlightbackground=EDGE, cursor="hand2")
    box.grid(row=r, column=c, sticky="new", padx=4, pady=4)
    head = tk.Frame(box, bg=CARD)
    head.pack(fill="x", padx=10, pady=(8, 8))
    title = tk.Label(head, text=_t(f"monitoring.all.tile.{tile['key']}", default=tile["key"]).upper(),
                     font=(_MONO, 7, "bold"), bg=CARD, fg=DIM, anchor="w")
    title.pack(anchor="w")
    big = tk.Label(head, text=tile.get("head", ""), font=(_HDR, 14, "bold"), bg=CARD, fg=TEXT, anchor="w")
    big.pack(side="left")
    arrow = tk.Label(head, text="›", font=(_HDR, 14), bg=CARD, fg=VIOLET)
    arrow.pack(side="right")
    detail = tk.Frame(box, bg=CARD_HI)
    for label, value in tile.get("rows") or []:
        line = tk.Frame(detail, bg=CARD_HI)
        line.pack(fill="x", padx=10, pady=(3, 0))
        if len(value) > 18:          # long values go under their label, short ones beside it
            tk.Label(line, text=row_label(label), font=(_BODY, 8), bg=CARD_HI, fg=MUTED, anchor="w").pack(fill="x")
            v = tk.Label(line, text=row_value(value), font=(_MONO, 8), bg=CARD_HI, fg=TEXT, anchor="w",
                         justify="left", wraplength=240)
            v.pack(fill="x")
            try:
                from ui.components.fit import wrap_to_width
                wrap_to_width(v, line)
            except Exception:
                pass
        else:
            tk.Label(line, text=row_label(label), font=(_BODY, 8), bg=CARD_HI, fg=MUTED, anchor="w").pack(side="left")
            tk.Label(line, text=row_value(value), font=(_MONO, 8), bg=CARD_HI, fg=TEXT, anchor="e").pack(side="right")
    state = {"open": False}

    def toggle(_=None):
        state["open"] = not state["open"]
        if state["open"]:
            detail.pack(fill="x", pady=(0, 8))
            arrow.config(text="⌄")
        else:
            detail.pack_forget()
            arrow.config(text="›")
    for w in (box, head, title, big, arrow):
        w.bind("<Button-1>", toggle)
