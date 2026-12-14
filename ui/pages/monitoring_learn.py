"""
ui/pages/monitoring_learn.py - the knowledge panel of Monitoring & Learning (2026-11-28).

Marcin: the page should not be a wall of cards that could scare someone.
"What PC Workman has learned" becomes one panel with views to switch:

    Learning centre   per workload: how far it learned (a small bar with the
                      learned range in its middle), time observed, the usual
                      CPU / RAM / GPU, and small tiles around it
    Your day          hours x weekdays, hours a day, usual sleep
    Games             each game: time, load, temperature, what holds it back
    Stability         sleeps, sudden shutdowns, Windows and driver changes
    Programs          what runs every day, what is new
    Everything        every learned and stored figure, in tiles that open on
                      a click (for us: is the learning right and current)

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

_STATE = {"view": "learn"}       # the chosen view stays while the program runs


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
    tk.Label(top, text="🧠", font=(_BODY, 13), bg=PANEL).pack(side="left")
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
            _view_learn(body, tb, prof, app)
        elif prof is None:
            tk.Label(body, text=_t("monitoring.ui.collecting", default="Collecting data…"), font=(_BODY, 9),
                     bg=PANEL, fg=DIM).pack(anchor="w", padx=4, pady=10)
        elif key == "day":
            mk._rhythm_card(body, prof.get("rhythm") or {})
        elif key == "games":
            games_view(body, prof.get("games") or [])
        elif key == "stability":
            mk._stability_card(body, prof.get("stability") or {})
        elif key == "programs":
            mk._programs_card(body, prof.get("programs") or {})
        elif key == "all":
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


def _view_learn(body, tb, prof, app) -> None:
    wrap = tk.Frame(body, bg=PANEL)
    wrap.pack(fill="x")
    wrap.grid_columnconfigure(0, weight=3)
    wrap.grid_columnconfigure(1, weight=2)
    left = tk.Frame(wrap, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
    right = tk.Frame(wrap, bg=PANEL)
    right.grid(row=0, column=1, sticky="nsew")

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
    _side_tiles(right, tb, pm, status, prof, app)
    charts = tk.Frame(wrap, bg=PANEL)
    charts.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(8, 0))
    mini_charts(charts, (prof or {}).get("recent") or {}, app)


def _tile(parent, row, col, title, big, sub="", col_big=TEXT):
    t = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    t.grid(row=row, column=col, sticky="nsew", padx=(0 if col == 0 else 4, 0 if col == 1 else 4), pady=(0, 8))
    tk.Label(t, text=title, font=(_MONO, 7, "bold"), bg=CARD, fg=DIM, anchor="w").pack(fill="x", padx=10, pady=(8, 0))
    big_l = tk.Label(t, text=big, font=(_HDR, 15, "bold"), bg=CARD, fg=col_big, anchor="w")
    big_l.pack(fill="x", padx=10)
    wrap_to_width(big_l, t, pad=24)      # "a short while" on a narrow screen
    if sub:
        lb = tk.Label(t, text=sub, font=(_BODY, 7), bg=CARD, fg=MUTED, anchor="w", justify="left", wraplength=160)
        lb.pack(fill="x", padx=10, pady=(0, 8))
    return t


def _side_tiles(right, tb, pm, status, prof, app) -> None:
    right.grid_columnconfigure(0, weight=1, uniform="t")
    right.grid_columnconfigure(1, weight=1, uniform="t")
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
    _tile(right, 0, 0, _t("monitoring.learn2.t_known", default="KNOWS YOUR NORMAL"), f"{pct}%",
          _t("monitoring.learn.observed", default="{h} h observed", h=f"{hours:.1f}"), col)
    _tile(right, 0, 1, _t("monitoring.learn2.t_since", default="LEARNING FOR"), since,
          _t("monitoring.learn2.t_since_sub", default="the longer, the smarter the alerts"))
    still = [_t(f"monitoring.learn.bucket.{k}", default=d) for k, d in WORKLOADS
             if (status.get(k) or {}).get("level") not in ("trained", "calibrated") and k not in rare]
    rare_l = [_t(f"monitoring.learn.bucket.{k}", default=d) for k, d in WORKLOADS
              if k in rare and (status.get(k) or {}).get("level") not in ("trained", "calibrated")]
    _tile(right, 1, 0, _t("monitoring.learn2.t_next", default="STILL LEARNING"),
          str(len(still)), ", ".join(still) or _t("monitoring.learn2.nothing", default="nothing"),
          WARN_C if still else OK_C)
    _tile(right, 1, 1, _t("monitoring.learn2.t_rare", default="RARE ON THIS PC"), str(len(rare_l)),
          ", ".join(rare_l) or "-", MUTED)
    stab = (prof or {}).get("stability") or {}
    games = (prof or {}).get("games") or []
    crashes = len(stab.get("crashes") or [])
    _tile(right, 2, 0, _t("monitoring.learn2.t_games", default="GAMES SEEN"), str(len(games)),
          ", ".join(g["name"] for g in games[:3]) or "-")
    _tile(right, 2, 1, _t("monitoring.learn2.t_crash", default="SUDDEN SHUTDOWNS"), str(crashes),
          _t("monitoring.known.last_n", default="last {n} days", n=stab.get("days", 14)),
          "#ef4444" if crashes >= 3 else WARN_C if crashes else OK_C)
    # the CPU / RAM / GPU history links became the three small charts (2026-11-28)


# ── three small charts: the last 24 h of CPU, RAM and GPU (2026-11-28) ─────────
CHART_COLS = (("cpu", "CPU", "#3b82f6"), ("ram", "RAM", "#fbbf24"), ("gpu", "GPU", "#10b981"))


def mini_charts(parent, recent: dict, app=None) -> None:
    """Side by side, light up under the mouse like the Dashboard's cards, a click
    opens that component's full history."""
    for c in range(3):
        parent.grid_columnconfigure(c, weight=1, uniform="mc")
    for c, (key, name, color) in enumerate(CHART_COLS):
        mini_chart(parent, c, key, name, color, recent.get(key) or [], app)


def _mix(c1: str, c2: str, k: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x * k + y * (1 - k)):02x}" for x, y in zip(a, b))


def mini_chart(parent, col, key, name, color, values, app=None) -> tk.Frame:
    box = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE, cursor="hand2")
    box.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 4, 0 if col == 2 else 4))
    head = tk.Frame(box, bg=CARD)
    head.pack(fill="x", padx=10, pady=(6, 0))
    title = tk.Label(head, text=f"{name} · 24 h", font=(_MONO, 7, "bold"), bg=CARD, fg=DIM)
    title.pack(side="left")
    vals = [v for v in values if v is not None]
    avg = sum(vals) / len(vals) if vals else None
    now_v = next((v for v in reversed(values) if v is not None), None)
    info = tk.Label(head, text=(_t("monitoring.learn2.chart_avg", default="avg {a}% · last {n}%",
                                   a=f"{avg:.0f}", n=f"{now_v:.0f}") if avg is not None else "--"),
                    font=(_MONO, 7), bg=CARD, fg=MUTED)
    info.pack(side="right")
    cv = tk.Canvas(box, height=44, bg=CARD, highlightthickness=0)
    cv.pack(fill="x", padx=10, pady=(2, 8))
    state = {"hot": False}

    def draw(e=None):
        cv.delete("all")
        w = max(cv.winfo_width(), 40)
        h = 44
        if not vals:
            cv.create_text(w / 2, h / 2, text=_t("monitoring.learn2.no_data", default="no data yet"),
                           font=(_BODY, 8), fill=DIM)
            return
        n = len(values)
        fill = _mix(color, CARD, 0.42 if state["hot"] else 0.24)
        seg = []
        for i, v in enumerate(values):
            x = i / max(n - 1, 1) * w
            if v is None:
                if len(seg) >= 2:
                    _area(cv, seg, h, fill, color)
                seg = []
                continue
            seg.append((x, h - 2 - (h - 4) * max(0.0, min(v, 100.0)) / 100.0))
        if len(seg) >= 2:
            _area(cv, seg, h, fill, color)
        elif len(seg) == 1:
            cv.create_oval(seg[0][0] - 2, seg[0][1] - 2, seg[0][0] + 2, seg[0][1] + 2, fill=color, outline="")

    def hot(on):
        state["hot"] = on
        bg = CARD_HI if on else CARD
        for w in (box, head, title, info, cv):
            w.config(bg=bg)
        box.config(highlightbackground=color if on else EDGE)
        title.config(fg=color if on else DIM)
        draw()

    def click(_=None):
        if app is not None and hasattr(app, "open_activity_memory"):
            app.open_activity_memory(key)
    for w in (box, head, title, info, cv):
        w.bind("<Enter>", lambda e=None: hot(True))
        w.bind("<Leave>", lambda e=None: hot(False))
        w.bind("<Button-1>", click)
    cv.bind("<Configure>", draw)
    return box


def _area(cv, pts, h, fill, line):
    poly = [pts[0][0], h] + [c for p in pts for c in p] + [pts[-1][0], h]
    cv.create_polygon(poly, fill=fill, outline="")
    cv.create_line([c for p in pts for c in p], fill=line, width=1.5)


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
