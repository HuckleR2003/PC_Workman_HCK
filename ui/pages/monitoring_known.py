"""
ui/pages/monitoring_known.py - the cards of the learned panel (2026-11-28, refreshed 2026-12-18).

Marcin: the program should show much more of what it learned. Computed in
core/learned_profile.py and core/monitor_facts.py, drawn here:

    Your typical day     hours x weekdays, hours a day, usual sleep
    Today                beside it: today against a usual day
    Your games           sessions, time, load, temperature, what holds it back
    Always running       the programs seen on most days; all of them in a
                         window (ui/components/daily_window.py)

Stability has its own file (monitoring_stability.py), the normal of each
workload sits in the learning centre (monitoring_learn.py).
"""
from __future__ import annotations

import tkinter as tk
from datetime import datetime

try:
    from utils.i18n import t as _t
except ImportError:  # pragma: no cover
    def _t(key, default="", **kw):
        return (default or key).format(**kw) if kw else (default or key)
from utils.fonts import UI as _BODY, MONO as _MONO, HDR as _HDR

PANEL = "#0c1018"
CARD = "#10151e"
TEXT = "#e2e8f0"
MUTED = "#8d97a8"
DIM = "#74839a"
ACCENT = "#22d3ee"
OK_C = "#22c55e"
WARN_C = "#f59e0b"
BAD_C = "#ef4444"
GRID0 = "#111827"
ROWS = ("#0d121b", "#161e2b")

def _hm(hours) -> str:
    if hours is None:
        return "--"
    h = int(hours) % 24
    m = int(round((hours - int(hours)) * 60)) % 60
    return f"{h:02d}:{m:02d}"


def _num(v, unit="", nd=0) -> str:
    if v is None:
        return "--"
    return f"{v:.{nd}f}{unit}"


def _minutes(m) -> str:
    if m >= 60:
        return _t("monitoring.known.hours_min", default="{h} h {m} min", h=int(m // 60), m=int(m % 60))
    return _t("monitoring.known.min", default="{m} min", m=int(m))


def render(body, data: dict) -> None:
    """The cards one under the other (the tests draw them with made-up data)."""
    if not data:
        tk.Label(body, text=_t("monitoring.known.empty", default="Nothing recorded yet. Give it a day."),
                 font=(_BODY, 9), bg=PANEL, fg=DIM).pack(anchor="w", padx=4, pady=8)
        return
    day_view(body, data.get("rhythm") or {}, data.get("today") or {})
    _games_card(body, data.get("games") or [])
    _programs_card(body, data.get("programs") or {})


def _card(parent, title: str, note: str = "") -> tk.Frame:
    c = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground="#1e293b")
    c.pack(fill="x", pady=(0, 8))
    head = tk.Frame(c, bg=CARD)
    head.pack(fill="x", padx=12, pady=(8, 4))
    tk.Label(head, text=title, font=(_MONO, 9, "bold"), bg=CARD, fg="#a5f3fc").pack(side="left")
    if note:
        tk.Label(head, text=note, font=(_BODY, 7), bg=CARD, fg=DIM).pack(side="right")
    inner = tk.Frame(c, bg=CARD)
    inner.pack(fill="x", padx=12, pady=(0, 10))
    return inner


def _line(parent, text, fg=TEXT, font=None, pady=(2, 0), bg=CARD):
    lb = tk.Label(parent, text=text, font=font or (_BODY, 9), bg=bg, fg=fg, anchor="w",
                  justify="left", wraplength=400)
    lb.pack(fill="x", pady=pady)
    try:
        from ui.components.fit import wrap_to_width
        wrap_to_width(lb, parent)       # the half-width cards cut long lines
    except Exception:
        pass
    return lb


# ── 1. typical day ────────────────────────────────────────────────────────────
def _rhythm_card(parent, r: dict) -> None:
    days = r.get("days_seen", 0)
    inner = _card(parent, _t("monitoring.known.rhythm_title", default="YOUR TYPICAL DAY"),
                  _t("monitoring.known.last_days", default="last {n} days with records", n=days))
    if not r.get("minutes"):
        _line(inner, _t("monitoring.known.rhythm_empty", default="Not enough minutes recorded yet."), DIM)
        return
    busiest = ", ".join(f"{h:02d}:00" for h in r.get("busiest") or [])
    _line(inner, _t("monitoring.known.rhythm_line",
                    default="On average {h} h a day. Busiest hours: {b}. Quietest: {q}.",
                    h=str(r.get("hours_per_day")).replace(".", "," if _is_pl() else "."), b=busiest or "--",
                    q=f"{r['quietest']:02d}:00" if r.get("quietest") is not None else "--"))
    if r.get("sleep_from") is not None:
        _line(inner, _t("monitoring.known.rhythm_sleep",
                        default="It usually goes to sleep around {a} and wakes around {b} (median of nights in the Windows log).",
                        a=_hm(r["sleep_from"]), b=_hm(r["sleep_to"])), MUTED)
    grid = r.get("grid") or [[0] * 24 for _ in range(7)]
    cell, gap, left_w, top_h = 22, 2, 34, 14
    w = left_w + 24 * (cell + gap)
    h = top_h + 7 * (cell + gap)
    cv = tk.Canvas(inner, width=w, height=h, bg=CARD, highlightthickness=0)
    cv.pack(anchor="w", pady=(8, 0))
    peak = max(max(row) for row in grid) or 1
    names = _t("monitoring.ui.weekdays", default="Mon,Tue,Wed,Thu,Fri,Sat,Sun").split(",")
    for hr in range(0, 24, 3):
        cv.create_text(left_w + hr * (cell + gap) + cell / 2, 6, text=f"{hr:02d}", font=(_MONO, 7), fill=DIM)
    for d in range(7):
        y = top_h + d * (cell + gap)
        cv.create_text(left_w - 6, y + cell / 2, text=names[d] if d < len(names) else "", anchor="e",
                       font=(_MONO, 7), fill=MUTED)
        for hr in range(24):
            v = grid[d][hr]
            x = left_w + hr * (cell + gap)
            cv.create_rectangle(x, y, x + cell, y + cell, outline="", fill=_heat(v / peak if v else 0.0))
    legend = _t("monitoring.known.rhythm_legend",
                default="Each square is one hour of one weekday; the brighter, the more minutes the PC was on then.")
    foot = _line(inner, legend, DIM, (_BODY, 8), (4, 0))

    def _hover(e=None):
        d = hr = -1
        if e is not None and e.x >= left_w and e.y >= top_h:
            hr, d = int((e.x - left_w) // (cell + gap)), int((e.y - top_h) // (cell + gap))
        cv.delete("hot")
        if not (0 <= d < 7 and 0 <= hr < 24):
            foot.config(text=legend, fg=DIM)
            return
        x, y = left_w + hr * (cell + gap), top_h + d * (cell + gap)
        cv.create_rectangle(x, y, x + cell - 1, y + cell - 1, outline="#f8fafc", tags="hot")
        foot.config(text=_t("monitoring.known.rhythm_cell", default="{d} {h}:00 - {h}:59: {m} with the PC on", d=names[d],
                            h=f"{hr:02d}", m=_minutes(grid[d][hr])), fg=TEXT)
    cv.bind("<Motion>", _hover)
    cv.bind("<Leave>", lambda e=None: _hover(None))


def day_view(parent, rhythm: dict, today: dict) -> None:
    """The typical day, and in the room beside it today against a usual one."""
    from ui.pages.monitoring_deck import side_by_side
    box = tk.Frame(parent, bg=PANEL)
    box.pack(fill="x")
    left, right = tk.Frame(box, bg=PANEL), tk.Frame(box, bg=PANEL)
    side_by_side(box, left, right, stretch=False, at=900)
    _rhythm_card(left, rhythm)
    _today_card(right, today)


def _today_card(parent, d: dict) -> None:
    """Today against a usual day: a bar for today, a notch for the usual one."""
    inner = _card(parent, _t("monitoring.known.today_title", default="TODAY AGAINST A USUAL DAY"),
                  _t("monitoring.known.last_days", default="last {n} days with records", n=d.get("days", 0))
                  if d.get("days") else "")
    parts = d.get("parts") or {}
    if not parts:
        _line(inner, _t("monitoring.known.today_empty", default="Nothing recorded today yet."), DIM)
        return
    usual_h = d.get("usual_hours")
    rows = [(_t("monitoring.known.today_on", default="PC on"), d["hours"], usual_h,
             max(usual_h * 1.5, d["hours"]) if usual_h else 24.0, "#a5b4fc", " h")]
    for key, name, col in (("cpu", "CPU", "#3b82f6"), ("ram", "RAM", "#fbbf24"), ("gpu", "GPU", "#10b981")):
        if key in parts:
            rows.append((name, parts[key][0], parts[key][1], 100.0, col, "%"))
    for name, v, usual, top, col, unit in rows:
        _against(inner, name, v, usual, top, col, unit)
    pk = d.get("peak") or {}
    if pk:
        load, part = max((pk.get("gpu") or 0, "GPU"), (pk.get("cpu") or 0, "CPU"))
        _line(inner, _t("monitoring.known.today_peak", default="Hardest hour: {h}, {p} {v}% on average.",
                        h=f"{datetime.fromtimestamp(pk['ts']):%H:00}", p=part, v=f"{load:.0f}")
              + (f" {pk['who']}." if pk.get("who") else ""), "#c4cfdf", (_BODY, 9), (10, 0))


def _against(inner, name, v, usual, top, col, unit) -> None:
    line = tk.Frame(inner, bg=CARD)
    line.pack(fill="x", pady=(6, 0))
    nd = 1 if unit == " h" else 0
    tk.Label(line, text=name, font=(_BODY, 9), bg=CARD, fg=MUTED).pack(side="left")
    tk.Label(line, text=_num(v, unit, nd), font=(_HDR, 11, "bold"), bg=CARD, fg=TEXT).pack(side="right")
    if usual is not None:
        tk.Label(line, text=_t("monitoring.known.today_usual", default="usually {v}", v=_num(usual, unit, nd)),
                 font=(_BODY, 8), bg=CARD, fg=DIM).pack(side="right", padx=(0, 8))
    bar = tk.Canvas(inner, height=10, width=120, bg=CARD, highlightthickness=0)
    bar.pack(fill="x", pady=(2, 0))

    def draw(e=None):
        bar.delete("all")
        w = max(bar.winfo_width(), 20)
        bar.create_rectangle(0, 3, w, 8, fill="#1b2230", outline="")
        bar.create_rectangle(0, 3, max(2, w * min(1.0, v / top)), 8, fill=col, outline="")
        if usual is not None:
            x = min(w - 2, w * min(1.0, usual / top))
            bar.create_rectangle(x - 1, 0, x + 1, 10, fill="#f8fafc", outline="")
    bar.bind("<Configure>", draw)


def _heat(k: float) -> str:
    if k <= 0:
        return GRID0
    lo, hi = (0x0e, 0x3a, 0x46), (0x22, 0xd3, 0xee)
    k = 0.15 + 0.85 * min(1.0, k)
    return "#" + "".join(f"{int(a + (b - a) * k):02x}" for a, b in zip(lo, hi))


def _is_pl() -> bool:
    try:
        from utils.i18n import get_lang
        return get_lang() == "pl"
    except Exception:
        return False


# ── 2. games ──────────────────────────────────────────────────────────────────
_HELD = {"ram": ("monitoring.known.held_ram", "the memory (RAM over 85% on average)", BAD_C),
         "gpu": ("monitoring.known.held_gpu", "the graphics card (over 90% on average)", WARN_C),
         "cpu": ("monitoring.known.held_cpu", "the processor (over 85% on average)", WARN_C),
         "none": ("monitoring.known.held_none", "nothing, there is room to spare", OK_C),
         "unknown": ("monitoring.known.held_unknown", "not measured", DIM)}
# measured in the game itself, every few seconds (core/game_verdict.py)
_HELD_PLAY = {"ram": ("monitoring.known.play_ram", "memory (RAM)", BAD_C),
              "vram": ("monitoring.known.play_vram", "the card's memory (VRAM)", WARN_C),
              "gpu": ("monitoring.known.play_gpu", "the graphics card, as it should be", OK_C),
              "cpu": ("monitoring.known.play_cpu", "the processor", WARN_C),
              "heat": ("monitoring.known.play_heat", "heat", BAD_C),
              "cap": ("monitoring.known.play_cap", "a frame limit, not the hardware", OK_C),
              "mixed": ("monitoring.known.play_mixed", "sometimes the card, sometimes the processor", OK_C),
              "none": _HELD["none"]}


def _games_card(parent, games: list) -> None:
    inner = _card(parent, _t("monitoring.known.games_title", default="YOUR GAMES"),
                  _t("monitoring.known.last_30", default="last 30 days"))
    if not games:
        _line(inner, _t("monitoring.known.games_empty", default="No game sessions recorded yet."), DIM)
        return
    for i, g in enumerate(games[:8]):
        base = ROWS[i % 2]          # every other game on a lighter ground
        box = tk.Frame(inner, bg=base)
        box.pack(fill="x")
        cell = tk.Frame(box, bg=base)
        cell.pack(fill="x", padx=10, pady=6)
        row = tk.Frame(cell, bg=base)
        row.pack(fill="x")
        tk.Label(row, text=g["name"], font=(_BODY, 10, "bold"), bg=base, fg=TEXT, anchor="w").pack(side="left")
        tk.Label(row, text="  " + _t("monitoring.known.game_time", default="{s} sessions · {t}",
                                     s=g["sessions"], t=_minutes(g["minutes"])),
                 font=(_BODY, 8), bg=base, fg=MUTED).pack(side="left")
        key, default, col = (_HELD_PLAY if g.get("held_from") == "play" else _HELD).get(
            g.get("held_back", "unknown"), _HELD["unknown"])
        stats = _t("monitoring.known.game_stats",
                   default="RAM {r} (peak {rp}) · GPU {g} · CPU {c} · GPU {t} (max {tm})",
                   r=_num(g.get("ram"), "%"), rp=_num(g.get("ram_peak"), "%"), g=_num(g.get("gpu"), "%"),
                   c=_num(g.get("cpu"), "%"), t=_num(g.get("gpu_temp"), " °C"), tm=_num(g.get("gpu_temp_max"), " °C"))
        _line(cell, stats, "#9fb1c7", (_MONO, 8), (1, 0), base)
        _line(cell, _t("monitoring.known.held_by", default="Held back by: {x}", x=_t(key, default=default)), col,
              (_BODY, 8), (0, 0), base)


# ── 3. always running ─────────────────────────────────────────────────────────
def _programs_card(parent, p: dict, app=None) -> None:
    """The heaviest few in two columns; the whole list is in its window."""
    inner = _card(parent, _t("monitoring.known.progs_title", default="ALWAYS RUNNING"),
                  _t("monitoring.known.last_days", default="last {n} days with records", n=p.get("days", 0)))
    daily = p.get("daily") or []
    if not daily:
        _line(inner, _t("monitoring.known.progs_empty", default="Not enough days recorded yet."), DIM)
        return
    _line(inner, _t("monitoring.known.progs_line",
                    default="Programs seen on most days (Windows itself and games left out), with what each process usually takes:"),
          MUTED, (_BODY, 8))
    grid = tk.Frame(inner, bg=CARD)
    grid.pack(fill="x", pady=(4, 0))
    for c in (0, 1):
        grid.grid_columnconfigure(c, weight=1, uniform="pr")
    top = daily[:8]
    most = max(r["ram_mb"] for r in top) or 1
    half = (len(top) + 1) // 2
    for i, r in enumerate(top):
        _program_row(grid, r, i % half, i // half, r["ram_mb"] / most, app)

    def more(e=None):
        from ui.components.daily_window import open_daily
        open_daily(inner.winfo_toplevel(), p, app)
    foot = tk.Frame(inner, bg=CARD)
    foot.pack(fill="x", pady=(8, 0))
    go = tk.Label(foot, text=_t("monitoring.known.progs_more", default="All {n} with details",
                                n=len(p.get("all") or daily)) + "  ›",
                  font=(_BODY, 9, "bold"), bg="#1d1b3a", fg="#c7d2fe", padx=14, pady=5, cursor="hand2")
    go.pack(side="right")
    go.bind("<Button-1>", more)
    go.bind("<Enter>", lambda e=None: go.config(bg="#312e81"))
    go.bind("<Leave>", lambda e=None: go.config(bg="#1d1b3a"))
    left = tk.Frame(foot, bg=CARD)
    left.pack(side="left", fill="x", expand=True)
    new = p.get("new") or []
    if new:
        _line(left, _t("monitoring.known.progs_new", default="New this week: {l}.", l=", ".join(n["name"] for n in new)),
              WARN_C, (_BODY, 8))
    else:
        _line(left, _t("monitoring.known.progs_no_new", default="Nothing new started running this week."), DIM, (_BODY, 8))


def _program_row(grid, r, row, col, share, app) -> None:
    from ui.components import process_ref
    base = ROWS[row % 2]
    f = tk.Frame(grid, bg=base)
    f.grid(row=row, column=col, sticky="ew", padx=(0, 4) if col == 0 else (4, 0))
    cpu = tk.Label(f, text=f"{r['cpu']:.1f}%", font=(_MONO, 8), bg=base, fg="#60a5fa", width=6, anchor="e")
    cpu.pack(side="right", padx=(0, 8))
    ram = tk.Label(f, text=f"{r['ram_mb']} MB", font=(_MONO, 8), bg=base, fg="#fbbf24", width=8, anchor="e")
    ram.pack(side="right")
    name = tk.Label(f, text=r["name"], font=(_BODY, 9), bg=base, fg=TEXT, anchor="w")
    name.pack(fill="x", padx=(8, 4), pady=(4, 0))
    bar = tk.Frame(f, bg="#1e2736", height=3)
    bar.pack(fill="x", padx=8, pady=(2, 5))
    tk.Frame(bar, bg="#b58a1a", height=3).place(x=0, y=0, relwidth=max(0.02, share), relheight=1)
    process_ref.bind([f, name, ram, cpu], r.get("exe") or r["name"], app)
