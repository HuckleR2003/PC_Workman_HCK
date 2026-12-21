"""ui.components.period_graph - one sensor over a period (2.0.0, 2026-12-07).

A strip under the DeepMonitor table: click a reading and it draws that
sensor over the chosen period from the DeepMonitor history
(core.time_travel.series).

    line        average of each time slice
    band        the slice's own min..max, so a short peak still shows
    dashed      the period average
    red / blue  the highest and the lowest point, with value and time
    amber dot   the live value now (when the period reaches today)
    gaps        the line breaks where PC Workman was not running
"""
from __future__ import annotations

import datetime as _dt
import tkinter as tk

from utils.fonts import UI as _BODY

BG = "#0a0d14"
GRID = "#161c2a"
AXIS = "#6b7280"
LINE = "#60a5fa"
BAND = "#16233d"
AVG = "#a78bfa"
HI = "#ef4444"
LO = "#38bdf8"
LIVE = "#fbbf24"
TEXT = "#cbd5e1"

_PL_MON = ["sty", "lut", "mar", "kwi", "maj", "cze", "lip", "sie", "wrz", "paź", "lis", "gru"]
_EN_MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _L(pl, en):
    return en if _lang() == "en" else pl


def tick_text(ts: float, span_s: float) -> str:
    d = _dt.datetime.fromtimestamp(ts)
    if span_s <= 36 * 3600:
        return f"{d:%H:%M}"
    mon = (_EN_MON if _lang() == "en" else _PL_MON)[d.month - 1]
    return f"{d.day} {mon}"


def when_text(ts: float) -> str:
    d = _dt.datetime.fromtimestamp(ts)
    mon = (_EN_MON if _lang() == "en" else _PL_MON)[d.month - 1]
    return f"{d.day} {mon} {d:%H:%M}"


class PeriodGraph(tk.Frame):
    """Header (title, info, close) + canvas. show() draws, message() explains."""

    HEIGHT = 190

    def __init__(self, parent, on_close=None):
        super().__init__(parent, bg=BG)
        self._data = None
        self._fmt = str
        self._avg = None
        self._live = None
        head = tk.Frame(self, bg=BG)
        head.pack(fill="x", padx=10, pady=(6, 0))
        self._title = tk.Label(head, text="", font=(_BODY, 9, "bold"), bg=BG, fg=TEXT)
        self._title.pack(side="left")
        close = tk.Label(head, text="✕", font=(_BODY, 9, "bold"), bg=BG, fg=AXIS, cursor="hand2", padx=4)
        close.pack(side="right")
        close.bind("<Button-1>", lambda e=None: on_close() if on_close else None)
        close.bind("<Enter>", lambda e=None: close.config(fg=HI))
        close.bind("<Leave>", lambda e=None: close.config(fg=AXIS))
        self._info = tk.Label(head, text="", font=(_BODY, 7), bg=BG, fg=AXIS)
        self._info.pack(side="right", padx=(0, 10))
        self.canvas = tk.Canvas(self, bg=BG, height=self.HEIGHT, highlightthickness=0, bd=0)
        self.canvas.pack(fill="x", padx=6, pady=(2, 6))
        self.canvas.bind("<Configure>", lambda e=None: self._redraw())
        self._msg = None

    # ── public ────────────────────────────────────────────────────────────────

    def show(self, title, data, fmt, avg=None, live=None, info=""):
        self._title.config(text=title)
        self._info.config(text=info)
        self._data, self._fmt, self._avg, self._live, self._msg = data, fmt, avg, live, None
        self._redraw()

    def message(self, title, text):
        self._title.config(text=title)
        self._info.config(text="")
        self._data, self._msg = None, text
        self._redraw()

    # ── drawing ───────────────────────────────────────────────────────────────

    def _redraw(self):
        c = self.canvas
        c.delete("all")
        w = max(c.winfo_width(), 200)
        h = self.HEIGHT
        if self._msg is not None or not self._data:
            c.create_text(w // 2, h // 2, text=self._msg or "", fill=AXIS, font=(_BODY, 9),
                          width=w - 40, justify="center")
            return
        pts = self._data.get("points") or []
        real = [p for p in pts if p]
        if not real:
            return
        L, R, T, B = 62, 14, 14, 24
        x0, x1 = self._data["first"], max(self._data["last"], self._data["first"] + 1)
        live = self._live
        if live is not None:
            import time as _time
            x1 = max(x1, _time.time())
        lo = min(p[2] for p in real)
        hi = max(p[3] for p in real)
        if live is not None:
            lo, hi = min(lo, live), max(hi, live)
        pad = (hi - lo) * 0.12 or max(abs(hi) * 0.05, 1.0)
        ylo, yhi = lo - pad, hi + pad

        def X(ts):
            return L + (ts - x0) / (x1 - x0) * (w - L - R)

        def Y(v):
            return T + (yhi - v) / (yhi - ylo) * (h - T - B)

        # grid + y labels
        for i in range(4):
            v = ylo + (yhi - ylo) * i / 3
            y = Y(v)
            c.create_line(L, y, w - R, y, fill=GRID)
            c.create_text(L - 6, y, text=self._fmt(v), fill=AXIS, font=(_BODY, 7), anchor="e")
        # x labels
        span = x1 - x0
        for i in range(5):
            ts = x0 + span * i / 4
            c.create_text(X(ts), h - B + 12, text=tick_text(ts, span), fill=AXIS, font=(_BODY, 7),
                          anchor=("w" if i == 0 else "e" if i == 4 else "center"))
        # band + line per continuous segment
        segs, cur = [], []
        for p in pts:
            if p is None:
                if cur:
                    segs.append(cur)
                cur = []
            else:
                cur.append(p)
        if cur:
            segs.append(cur)
        for s in segs:
            if len(s) == 1:
                x = X(s[0][0])
                c.create_line(x, Y(s[0][3]), x, Y(s[0][2]), fill=BAND, width=3)
                c.create_oval(x - 1.5, Y(s[0][1]) - 1.5, x + 1.5, Y(s[0][1]) + 1.5, fill=LINE, outline="")
                continue
            poly = [(X(p[0]), Y(p[3])) for p in s] + [(X(p[0]), Y(p[2])) for p in reversed(s)]
            c.create_polygon(*[v for xy in poly for v in xy], fill=BAND, outline="")
            c.create_line(*[v for p in s for v in (X(p[0]), Y(p[1]))], fill=LINE, width=1.5)
        # period average
        if self._avg is not None and ylo <= self._avg <= yhi:
            y = Y(self._avg)
            c.create_line(L, y, w - R, y, fill=AVG, dash=(4, 3))
            c.create_text(w - R - 2, y - 7, text=_L("średnia ", "avg ") + self._fmt(self._avg),
                          fill=AVG, font=(_BODY, 7), anchor="e")
        # extremes
        top = max(real, key=lambda p: p[3])
        bot = min(real, key=lambda p: p[2])
        for p, val, col, dy in ((top, top[3], HI, -9), (bot, bot[2], LO, 9)):
            x, y = X(p[0]), Y(val)
            c.create_oval(x - 3, y - 3, x + 3, y + 3, fill=col, outline="")
            anchor = "w" if x < w * 0.6 else "e"
            c.create_text(x + (6 if anchor == "w" else -6), y + dy,
                          text=f"{self._fmt(val)} · {when_text(p[0])}", fill=col,
                          font=(_BODY, 7, "bold"), anchor=anchor)
        # live value
        if live is not None:
            x, y = w - R, Y(live)
            c.create_oval(x - 3.5, y - 3.5, x + 3.5, y + 3.5, fill=LIVE, outline="")
