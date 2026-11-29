"""
ui/pages/monitoring_known.py - "What I know about this PC" on the Monitoring page (2026-11-28).

Marcin: the program should show much more of what it learned. The page
showed one thing (temperature per workload) while the recorded data held
five more answers, computed in core/learned_profile.py:

    1. Your typical day     hours x weekdays, hours a day, usual sleep
    2. Normal per workload  CPU / RAM / GPU and temperatures, what is unseen
    3. Your games           sessions, time, load, temperature, what holds it back
    4. Always running       programs seen on most days, and the new ones
    5. Stability, changes   sleeps, sudden shutdowns, Windows and driver changes

Everything is read on a worker thread (ui/bg.py); each card says where its
numbers come from and over how many days.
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

_WORKLOAD_DEFAULT = {"idle": "Idle", "light": "Light", "medium": "Medium", "heavy": "Heavy", "gaming": "Gaming"}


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


def build_known_section(parent):
    """The section frame; filled when the worker thread returns."""
    section = tk.Frame(parent, bg=PANEL)
    section.pack(fill="x", padx=15, pady=(0, 8))
    tk.Frame(section, bg=ACCENT, height=2).pack(fill="x")
    hdr = tk.Frame(section, bg=PANEL)
    hdr.pack(fill="x", padx=14, pady=(10, 2))
    tk.Label(hdr, text="🔎", font=(_BODY, 13), bg=PANEL).pack(side="left")
    tk.Label(hdr, text=" " + _t("monitoring.known.header", default="WHAT I KNOW ABOUT THIS PC"),
             font=(_HDR, 13, "bold"), bg=PANEL, fg="#a5f3fc").pack(side="left")
    tk.Label(section, text=_t("monitoring.known.sub",
                              default="Read from what PC Workman recorded on this PC: minutes, game sessions, "
                                      "processes and the Windows log. Each card says over how many days."),
             font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w", justify="left",
             wraplength=900).pack(fill="x", padx=14, pady=(0, 6))
    body = tk.Frame(section, bg=PANEL)
    body.pack(fill="x", padx=12, pady=(0, 10))
    loading = tk.Label(body, text=_t("monitoring.ui.collecting", default="Collecting data…"),
                       font=(_BODY, 9), bg=PANEL, fg=DIM)
    loading.pack(anchor="w", padx=4, pady=8)

    def _work():
        from core.learned_profile import collect
        return collect()

    def _done(data):
        try:
            if not body.winfo_exists():
                return
        except Exception:
            return
        try:
            loading.destroy()
        except Exception:
            pass
        render(body, data or {})

    try:
        from ui import bg as _bg_ui
        _bg_ui.run(section, _work, _done, name="known-pc")
    except Exception:
        _done(_work())
    return section


def render(body, data: dict) -> None:
    """Draw the five cards (also used by tests with made-up data)."""
    if not data:
        tk.Label(body, text=_t("monitoring.known.empty", default="Nothing recorded yet. Give it a day."),
                 font=(_BODY, 9), bg=PANEL, fg=DIM).pack(anchor="w", padx=4, pady=8)
        return
    _rhythm_card(body, data.get("rhythm") or {})
    row = tk.Frame(body, bg=PANEL)
    row.pack(fill="x")
    row.grid_columnconfigure(0, weight=1, uniform="k")
    row.grid_columnconfigure(1, weight=1, uniform="k")
    left = tk.Frame(row, bg=PANEL)
    left.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
    right = tk.Frame(row, bg=PANEL)
    right.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
    _norms_card(left, data.get("norms") or {})
    _stability_card(right, data.get("stability") or {})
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


def _line(parent, text, fg=TEXT, font=None, pady=(2, 0)):
    lb = tk.Label(parent, text=text, font=font or (_BODY, 9), bg=CARD, fg=fg, anchor="w",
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
    _line(inner, _t("monitoring.known.rhythm_legend",
                    default="Each square is one hour of one weekday; the brighter, the more minutes the PC was on then."),
          DIM, (_BODY, 7), (4, 0))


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


# ── 2. normal per workload ────────────────────────────────────────────────────
def _norms_card(parent, norms: dict) -> None:
    inner = _card(parent, _t("monitoring.known.norms_title", default="NORMAL FOR EACH WORKLOAD"),
                  _t("monitoring.known.last_30", default="last 30 days"))
    head = tk.Frame(inner, bg=CARD)
    head.pack(fill="x")
    cols = [("", 10), (_t("monitoring.known.col_time", default="time"), 12), ("CPU", 6), ("RAM", 6), ("GPU", 6),
            (_t("monitoring.known.col_gpu_temp", default="GPU °C"), 9)]
    for txt, wd in cols:
        tk.Label(head, text=txt, font=(_MONO, 7, "bold"), bg=CARD, fg=DIM, width=wd, anchor="w").pack(side="left")
    unseen = []
    for wk in ("idle", "light", "medium", "heavy", "gaming"):
        n = norms.get(wk) or {}
        name = _t(f"monitoring.learn.bucket.{wk}", default=_WORKLOAD_DEFAULT[wk])
        if not n.get("minutes"):
            unseen.append(name)
            continue
        row = tk.Frame(inner, bg=CARD)
        row.pack(fill="x")
        temp = (f"{_num(n.get('gpu_temp'))}/{_num(n.get('gpu_temp_max'))}" if n.get("gpu_temp") is not None else "--")
        vals = [(name, 10, TEXT), (_minutes(n["minutes"]), 12, MUTED), (_num(n.get("cpu"), "%"), 6, "#60a5fa"),
                (_num(n.get("ram"), "%"), 6, "#fbbf24"), (_num(n.get("gpu"), "%"), 6, "#34d399"), (temp, 9, "#fb923c")]
        for txt, wd, fg in vals:
            tk.Label(row, text=txt, font=(_MONO, 8), bg=CARD, fg=fg, width=wd, anchor="w").pack(side="left")
    _line(inner, _t("monitoring.known.norms_note",
                    default="Average of the minutes in each workload; GPU °C is average / highest. A minute of a detected game counts as gaming."),
          DIM, (_BODY, 7), (6, 0))
    if unseen:
        _line(inner, _t("monitoring.known.unseen", default="Not seen yet: {l}.", l=", ".join(unseen)), WARN_C, (_BODY, 8))


# ── 3. games ──────────────────────────────────────────────────────────────────
_HELD = {"ram": ("monitoring.known.held_ram", "the memory (RAM over 85% on average)", BAD_C),
         "gpu": ("monitoring.known.held_gpu", "the graphics card (over 90% on average)", WARN_C),
         "cpu": ("monitoring.known.held_cpu", "the processor (over 85% on average)", WARN_C),
         "none": ("monitoring.known.held_none", "nothing, there is room to spare", OK_C),
         "unknown": ("monitoring.known.held_unknown", "not measured", DIM)}


def _games_card(parent, games: list) -> None:
    inner = _card(parent, _t("monitoring.known.games_title", default="YOUR GAMES"),
                  _t("monitoring.known.last_30", default="last 30 days"))
    if not games:
        _line(inner, _t("monitoring.known.games_empty", default="No game sessions recorded yet."), DIM)
        return
    for g in games[:8]:
        row = tk.Frame(inner, bg=CARD)
        row.pack(fill="x", pady=(4, 0))
        tk.Label(row, text=g["name"], font=(_BODY, 9, "bold"), bg=CARD, fg=TEXT, anchor="w").pack(side="left")
        tk.Label(row, text="  " + _t("monitoring.known.game_time", default="{s} sessions · {t}",
                                     s=g["sessions"], t=_minutes(g["minutes"])),
                 font=(_BODY, 8), bg=CARD, fg=MUTED).pack(side="left")
        key, default, col = _HELD.get(g.get("held_back", "unknown"), _HELD["unknown"])
        stats = _t("monitoring.known.game_stats",
                   default="RAM {r} (peak {rp}) · GPU {g} · CPU {c} · GPU {t} (max {tm})",
                   r=_num(g.get("ram"), "%"), rp=_num(g.get("ram_peak"), "%"), g=_num(g.get("gpu"), "%"),
                   c=_num(g.get("cpu"), "%"), t=_num(g.get("gpu_temp"), " °C"), tm=_num(g.get("gpu_temp_max"), " °C"))
        _line(inner, stats, "#9fb1c7", (_MONO, 8), (0, 0))
        _line(inner, _t("monitoring.known.held_by", default="Held back by: {x}", x=_t(key, default=default)), col,
              (_BODY, 8), (0, 2))


# ── 4. always running ─────────────────────────────────────────────────────────
def _programs_card(parent, p: dict) -> None:
    inner = _card(parent, _t("monitoring.known.progs_title", default="ALWAYS RUNNING"),
                  _t("monitoring.known.last_days", default="last {n} days with records", n=p.get("days", 0)))
    daily = p.get("daily") or []
    if not daily:
        _line(inner, _t("monitoring.known.progs_empty", default="Not enough days recorded yet."), DIM)
    else:
        _line(inner, _t("monitoring.known.progs_line",
                        default="Programs seen on most days (Windows itself and games left out), with what each process usually takes:"),
              MUTED, (_BODY, 8))
        for r in daily:
            row = tk.Frame(inner, bg=CARD)
            row.pack(fill="x")
            tk.Label(row, text=r["name"][:34], font=(_BODY, 9), bg=CARD, fg=TEXT, width=34, anchor="w").pack(side="left")
            tk.Label(row, text=_t("monitoring.known.prog_days", default="{d} days", d=r["days"]), font=(_MONO, 8),
                     bg=CARD, fg=MUTED, width=9, anchor="w").pack(side="left")
            tk.Label(row, text=f"RAM {r['ram_mb']} MB", font=(_MONO, 8), bg=CARD, fg="#fbbf24", width=13,
                     anchor="w").pack(side="left")
            tk.Label(row, text=f"CPU {r['cpu']:.1f}%", font=(_MONO, 8), bg=CARD, fg="#60a5fa", anchor="w").pack(side="left")
    new = p.get("new") or []
    if new:
        _line(inner, _t("monitoring.known.progs_new", default="New this week: {l}.",
                        l=", ".join(n["name"] for n in new)), WARN_C, (_BODY, 8), (6, 0))
    elif daily:
        _line(inner, _t("monitoring.known.progs_no_new", default="Nothing new started running this week."),
              DIM, (_BODY, 8), (6, 0))


# ── 5. stability and changes ──────────────────────────────────────────────────
def _stability_card(parent, s: dict) -> None:
    inner = _card(parent, _t("monitoring.known.stab_title", default="STABILITY AND CHANGES"),
                  _t("monitoring.known.last_n", default="last {n} days", n=s.get("days", 14)))
    if "error" in s:
        _line(inner, _t("monitoring.known.stab_empty", default="The Windows log could not be read."), DIM)
        return
    _line(inner, _t("monitoring.known.stab_sleep", default="Sleeps: {n} ({h} h asleep). Normal shutdowns: {o}.",
                    n=s.get("sleeps", 0), h=_num(s.get("sleep_hours"), "", 0), o=s.get("offs", 0)))
    crashes = s.get("crashes") or []
    if crashes:
        when = ", ".join(datetime.fromtimestamp(ts).strftime("%d.%m %H:%M") for ts in crashes[-6:])
        _line(inner, _t("monitoring.known.stab_crash",
                        default="Sudden shutdowns: {n} ({w}). Windows started without having shut down: power loss, a freeze or a reset.",
                        n=len(crashes), w=when), BAD_C if len(crashes) >= 3 else WARN_C)
        if len(crashes) >= 3:
            _line(inner, _t("monitoring.known.stab_crash_tip",
                            default="Several in two weeks: check the power supply and temperatures first; ask hck_GPT \"why does my PC restart\"."),
                  MUTED, (_BODY, 8))
    else:
        _line(inner, _t("monitoring.known.stab_no_crash", default="No sudden shutdowns."), OK_C)
    changes = s.get("changes") or []
    if changes:
        for c in changes[:4]:
            _line(inner, f"{datetime.fromtimestamp(c['ts']).strftime('%d.%m')}  {c['text']}", "#c4b5fd", (_BODY, 8))
    else:
        _line(inner, _t("monitoring.known.stab_no_changes", default="No Windows or graphics driver updates in this period."),
              DIM, (_BODY, 8))
