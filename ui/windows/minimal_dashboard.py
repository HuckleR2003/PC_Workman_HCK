"""ui.windows.minimal_dashboard - the Minimal window's Dashboard (2026-11-28).

The small window in the screen's corner, redrawn in the look of the full
window: three cards (CPU, RAM, GPU) with the last minute as a line, the real
temperature or "--" when nothing measures it, the programs that take the most,
and four ways into the full window.

Replaced (2026-11-28): a matplotlib chart with SESSION / 1H / 4H buttons that
showed the last 30 seconds whichever was pressed, an Optimization page whose
two buttons did nothing, and a "Your PC" page that showed temperatures made
up from the load (35 °C + load x 0.5, a RAM "temperature" too).
"""
from __future__ import annotations

import tkinter as tk
from collections import deque

from utils.fonts import UI as _BODY, MONO as _MONO, HDR as _HDR

try:
    from utils.i18n import t as _t
except Exception:                                    # pragma: no cover
    def _t(key, default=None, **kw):
        return (default or key).format(**kw) if kw else (default or key)

BG = "#0b0d10"
CARD = "#10151e"
CARD_HI = "#141b27"
EDGE = "#1e293b"
TEXT = "#e2e8f0"
MUTED = "#8d97a8"
DIM = "#74839a"
OK_C = "#22c55e"
WARN_C = "#f59e0b"
HOT_C = "#ef4444"

COMPONENTS = (("cpu", "CPU", "#3b82f6"), ("ram", "RAM", "#fbbf24"), ("gpu", "GPU", "#10b981"))
HISTORY = 60                   # one point a second: the last minute
ROWS = 8                       # processes in the list


def group_processes(procs: list) -> list:
    """One row per program: copies of the same name (svchost.exe x 12)
    summed, with how many there are; the order of the first copy kept."""
    out, seen = [], {}
    for p in procs:
        name = p.get("name") or "?"
        g = seen.get(name)
        if g is None:
            g = dict(p)
            g["count"] = 1
            g["cpu_percent"] = float(p.get("cpu_percent") or 0)
            g["ram_MB"] = float(p.get("ram_MB") or 0)
            seen[name] = g
            out.append(g)
        else:
            g["count"] += 1
            g["cpu_percent"] += float(p.get("cpu_percent") or 0)
            g["ram_MB"] += float(p.get("ram_MB") or 0)
    out.sort(key=lambda r: r["cpu_percent"] + r["ram_MB"] / 1000.0, reverse=True)
    return out


def _mix(c1: str, c2: str, k: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{int(x * k + y * (1 - k)):02x}" for x, y in zip(a, b))


def reading(key: str, sample: dict, sensors: dict | None = None, ram_total_gb: float | None = None) -> tuple:
    """(text, colour) for the small line under a card's number.
    CPU / GPU: a temperature only when something measures it ('~' marks the
    CPU estimate), never one made up from the load. RAM: used of total."""
    s = sensors or {}
    if key == "ram":
        pct = float(sample.get("ram_percent") or 0)
        if ram_total_gb:
            used = ram_total_gb * pct / 100
            return _t("minimal.ram_used", default="{u} of {t} GB", u=f"{used:.1f}", t=f"{ram_total_gb:.0f}"), MUTED
        return "--", DIM
    v = s.get(f"{key}_temp", -1) or -1
    if key == "gpu" and not s.get("gpu_ok"):
        v = -1
    if v <= 0:
        return _t("minimal.temp_none", default="temp --"), DIM
    est = key == "cpu" and s.get("cpu_temp_src") != "sensor"
    col = HOT_C if v >= 85 else WARN_C if v >= 75 else MUTED
    return f"{'~' if est else ''}{v:.0f} °C", col


class MinimalDashboard:
    """Built into `parent` (the Dashboard page frame). `go(target)` opens a
    page of the full window: 'activity_cpu', 'optimization', 'my_pc', ..."""

    def __init__(self, parent, go=None, on_process_click=None):
        self.parent = parent
        self.go = go or (lambda target: None)
        self.on_process_click = on_process_click
        self.history = {k: deque(maxlen=HISTORY) for k, _n, _c in COMPONENTS}
        self.cards = {}
        self.tab = "apps"
        self.procs = {"apps": [], "system": []}
        self._build()

    # ── layout ────────────────────────────────────────────────────────────
    def _build(self):
        p = self.parent
        head = tk.Frame(p, bg=BG)
        head.pack(fill="x", padx=12, pady=(10, 0))
        tk.Label(head, text="PC WORKMAN", font=(_HDR, 11, "bold"), bg=BG, fg=TEXT).pack(side="left")
        tk.Label(head, text=" MINI ", font=(_MONO, 7, "bold"), bg="#1e2a3d", fg="#93c5fd").pack(side="left", padx=(8, 0))
        self.live = tk.Label(head, text="● " + _t("minimal.live", default="live"), font=(_MONO, 8), bg=BG, fg=OK_C)
        self.live.pack(side="left", padx=(10, 0))

        row = tk.Frame(p, bg=BG)
        row.pack(fill="x", padx=12, pady=(10, 0))
        for c in range(3):
            row.grid_columnconfigure(c, weight=1, uniform="card")
        for c, (key, name, color) in enumerate(COMPONENTS):
            self.cards[key] = self._card(row, c, key, name, color)

        low = tk.Frame(p, bg=BG)
        low.pack(fill="both", expand=True, padx=12, pady=(10, 44))
        low.grid_columnconfigure(0, weight=3, uniform="low")
        low.grid_columnconfigure(1, weight=2, uniform="low")
        low.grid_rowconfigure(0, weight=1)
        self._processes(low)
        self._actions(low)

    def _card(self, parent, col, key, name, color):
        box = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE, cursor="hand2")
        box.grid(row=0, column=col, sticky="ew", padx=(0 if col == 0 else 4, 0 if col == 2 else 4))
        top = tk.Frame(box, bg=CARD)
        top.pack(fill="x", padx=10, pady=(7, 0))
        title = tk.Label(top, text=name, font=(_MONO, 8, "bold"), bg=CARD, fg=color)
        title.pack(side="left")
        sub = tk.Label(top, text="", font=(_MONO, 7), bg=CARD, fg=DIM)
        sub.pack(side="right")
        pct = tk.Label(box, text="--", font=(_HDR, 20, "bold"), bg=CARD, fg=TEXT, anchor="w")
        pct.pack(fill="x", padx=10)
        cv = tk.Canvas(box, height=30, bg=CARD, highlightthickness=0)
        cv.pack(fill="x", padx=10, pady=(0, 8))
        card = {"box": box, "top": top, "title": title, "sub": sub, "pct": pct, "cv": cv,
                "color": color, "hot": False}

        def hot(on):
            card["hot"] = on
            bg = CARD_HI if on else CARD
            for w in (box, top, title, sub, pct, cv):
                w.config(bg=bg)
            box.config(highlightbackground=color if on else EDGE)
            self._spark(key)

        for w in (box, top, title, sub, pct, cv):
            w.bind("<Enter>", lambda e=None: hot(True))
            w.bind("<Leave>", lambda e=None: hot(False))
            w.bind("<Button-1>", lambda e=None, k=key: self.go(f"activity_{k}"))
        cv.bind("<Configure>", lambda e=None, k=key: self._spark(k))
        return card

    def _processes(self, parent):
        box = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        box.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        head = tk.Frame(box, bg=CARD)
        head.pack(fill="x", padx=10, pady=(8, 4))
        tk.Label(head, text=_t("minimal.top_title", default="TAKING THE MOST"), font=(_MONO, 8, "bold"),
                 bg=CARD, fg="#a5f3fc").pack(side="left")
        self.tabs = {}
        for key, default in (("system", "System"), ("apps", "Programs")):
            lb = tk.Label(head, text=_t(f"minimal.tab_{key}", default=default), font=(_BODY, 8, "bold"),
                          bg=CARD, fg=DIM, padx=8, pady=1, cursor="hand2")
            lb.pack(side="right", padx=(4, 0))
            lb.bind("<Button-1>", lambda e=None, k=key: self.set_tab(k))
            self.tabs[key] = lb
        self.rows = tk.Frame(box, bg=CARD)
        self.rows.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        self._paint_tabs()

    def _actions(self, parent):
        box = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        box.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        tk.Label(box, text=_t("minimal.go_title", default="OPEN IN THE FULL WINDOW"), font=(_MONO, 8, "bold"),
                 bg=CARD, fg="#a5f3fc").pack(anchor="w", padx=10, pady=(8, 4))
        self.action_subs = {}
        for target, icon, color, default, sub in (
                ("optimization", "⚡", "#10b981", "Optimization", "Services, startup, cleanup"),
                ("my_pc", "▣", "#3b82f6", "My PC", "Hardware, health, upgrades"),
                ("activity_hardware", "◔", "#fbbf24", "History", "CPU, RAM and GPU over time"),
                ("monitoring_alerts", "◎", "#818cf8", "Monitoring & Learning", "Temperatures, what it learned")):
            self.action_subs[target] = self._action(box, target, icon, color,
                                                    _t(f"minimal.go.{target}", default=default),
                                                    _t(f"minimal.go.{target}_sub", default=sub))

    def _action(self, parent, target, icon, color, title, sub):
        row = tk.Frame(parent, bg=CARD, cursor="hand2")
        row.pack(fill="x", padx=6, pady=(0, 2))
        bar = tk.Frame(row, bg=CARD, width=3)
        bar.pack(side="left", fill="y")
        ic = tk.Label(row, text=icon, font=(_BODY, 12), bg=CARD, fg=color, width=2)
        ic.pack(side="left", padx=(4, 4))
        txt = tk.Frame(row, bg=CARD)
        txt.pack(side="left", fill="x", expand=True, pady=4)
        t1 = tk.Label(txt, text=title, font=(_BODY, 9, "bold"), bg=CARD, fg=TEXT, anchor="w")
        t1.pack(fill="x")
        t2 = tk.Label(txt, text=sub, font=(_BODY, 7), bg=CARD, fg=DIM, anchor="w")
        t2.pack(fill="x")
        arrow = tk.Label(row, text="›", font=(_BODY, 12), bg=CARD, fg=DIM)
        arrow.pack(side="right", padx=(0, 6))
        parts = (row, ic, txt, t1, t2, arrow)

        def hot(on):
            bg = CARD_HI if on else CARD
            for w in parts:
                w.config(bg=bg)
            bar.config(bg=color if on else CARD)
            arrow.config(fg=color if on else DIM)

        for w in parts:
            w.bind("<Enter>", lambda e=None: hot(True))
            w.bind("<Leave>", lambda e=None: hot(False))
            w.bind("<Button-1>", lambda e=None: self.go(target))
        return t2

    # ── updates ───────────────────────────────────────────────────────────
    def update(self, sample: dict, sensors: dict | None = None, ram_total_gb: float | None = None) -> None:
        for key, _n, _c in COMPONENTS:
            v = max(0.0, min(100.0, float(sample.get(f"{key}_percent") or 0)))
            self.history[key].append(v)
            card = self.cards[key]
            card["pct"].config(text=f"{v:.0f}%")
            text, col = reading(key, sample, sensors, ram_total_gb)
            card["sub"].config(text=text, fg=col)
            self._spark(key)

    def _spark(self, key):
        card = self.cards[key]
        cv = card["cv"]
        cv.delete("all")
        vals = list(self.history[key])
        w = max(cv.winfo_width(), 40)
        h = 30
        cv.create_line(0, h - 1, w, h - 1, fill=EDGE)
        if len(vals) < 2:
            return
        step = w / (HISTORY - 1)
        x0 = w - step * (len(vals) - 1)
        pts = []
        for i, v in enumerate(vals):
            pts += [x0 + i * step, h - 2 - (h - 4) * v / 100.0]
        bg = CARD_HI if card["hot"] else CARD
        cv.create_polygon([pts[0], h] + pts + [pts[-2], h], fill=_mix(card["color"], bg, 0.4 if card["hot"] else 0.22),
                          outline="")
        cv.create_line(pts, fill=card["color"], width=1.5)

    def set_tab(self, key: str) -> None:
        self.tab = key
        self._paint_tabs()
        self._render_rows()

    def _paint_tabs(self):
        for k, lb in self.tabs.items():
            on = k == self.tab
            lb.config(bg="#1e2a3d" if on else CARD, fg="#e0f2fe" if on else DIM)

    def set_processes(self, apps: list, system: list) -> None:
        self.procs = {"apps": apps[:ROWS], "system": system[:ROWS]}
        self._render_rows()

    def _render_rows(self):
        for w in self.rows.winfo_children():
            w.destroy()
        procs = self.procs.get(self.tab) or []
        if not procs:
            tk.Label(self.rows, text=_t("minimal.no_procs", default="reading processes..."), font=(_BODY, 8),
                     bg=CARD, fg=DIM).pack(anchor="w", pady=4)
            return
        top_cpu = max((p.get("cpu_percent") or 0) for p in procs) or 1
        for i, p in enumerate(procs):
            name = p.get("display_name") or p.get("name") or "?"
            cpu = float(p.get("cpu_percent") or 0)
            ram = float(p.get("ram_MB") or 0)
            if p.get("count", 1) > 1:
                name = f"{name[:19]} ×{p['count']}"
            row = tk.Frame(self.rows, bg=CARD, cursor="hand2")
            row.pack(fill="x", pady=2)
            num = tk.Label(row, text=f"{i + 1}", font=(_MONO, 8, "bold"), bg=CARD, fg=DIM, width=2, anchor="w")
            num.pack(side="left")
            nm = tk.Label(row, text=name[:24], font=(_BODY, 8, "bold" if i == 0 else "normal"), bg=CARD, fg=TEXT,
                          anchor="w")
            nm.pack(side="left")
            ram_l = tk.Label(row, text=f"{ram:,.0f} MB".replace(",", " "), font=(_MONO, 7), bg=CARD, fg="#fbbf24",
                             width=9, anchor="e")
            ram_l.pack(side="right")
            cpu_l = tk.Label(row, text=f"{cpu:.0f}%", font=(_MONO, 7), bg=CARD, fg="#60a5fa", width=4, anchor="e")
            cpu_l.pack(side="right")
            bar = tk.Canvas(row, width=46, height=4, bg=CARD, highlightthickness=0)
            bar.pack(side="right", padx=(0, 4))
            bar.create_rectangle(0, 0, 46, 4, fill="#1b2230", outline="")
            bar.create_rectangle(0, 0, max(2, int(46 * min(cpu / top_cpu, 1.0))), 4, fill="#3b82f6", outline="")
            from ui.components.process_ref import tip
            tip([row, num, nm, ram_l, cpu_l, bar], p.get("name") or name)
            if self.on_process_click:
                for w in (row, num, nm, ram_l, cpu_l, bar):
                    w.bind("<Button-1>", lambda e=None, n=p.get("name") or name: self.on_process_click(e, n))
