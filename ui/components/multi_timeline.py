"""
ui/components/multi_timeline.py - several lines on the Activity Memory chart (2026-12-18).

The same chart as behind the Dashboard's CPU / RAM / GPU cards: real time on
the x axis, long gaps squeezed into banners that say what they were, games
and heavy stretches marked behind the data, drag to move, wheel to zoom,
double click to look closer. Here it carries more than one line, each with a
box to tick (SeriesPicker). Used by Monitoring & Learning (load beside
temperature) and by the HARDWARE view of Activity Memory.

Two charts can be linked: the crosshair follows on both, so a hot moment and
the load that made it are read together.

Only measured temperatures are drawn. The old Monitoring chart drew
35 + load x 0.5 when the processor had no sensor, which was no reading.
"""
from __future__ import annotations

import math
import tkinter as tk

from utils.i18n import t
from ui.pages.activity_memory import (
    DIM, MUTED, PANEL, STEP, TEXT, WINE, GAME_COL, TimelineChart, _BODY, _MONO, _blend, _num, _sc, fmt_minutes,
    fmt_moment, gap_at, segments)

TICK_OFF = "#334155"
SPIKE_COL = "#f43f5e"


class MultiTimeline(TimelineChart):
    """lines: [(key, name, color)]; field: "avg" (load in %) or "temp" (°C)."""

    def __init__(self, parent, lines, on_pan, on_zoom, on_drill, field="avg", title="", empty=""):
        self.lines = list(lines)
        self.field = field
        self.empty = empty
        self.series = {}
        self.on = [k for k, _n, _c in lines]
        self.norm = None            # (low, high, text): what is usual here
        self.spikes = []            # [(ts, value, key)]
        self._mate = None
        self._quiet = False
        super().__init__(parent, lines[0][2], on_pan, on_zoom, on_drill, title=title)

    # data
    def set_series(self, series: dict, start, end, resolution, norm=None, spikes=(), **bands):
        """series: {key: history points}; bands: sessions, periods, sleeps, power."""
        self.series = {k: series.get(k) or [] for k, _n, _c in self.lines}
        self.norm = norm
        self.spikes = list(spikes)
        longest = max(series.values(), key=len, default=[]) if series else []
        self.set_data(longest, start, end, resolution, **bands)

    def show(self, on):
        """Which lines to draw (the boxes under the chart)."""
        self.on = [k for k, _n, _c in self.lines if k in on]
        self.draw()

    def link(self, other):
        """The crosshair of one chart follows on the other."""
        self._mate, other._mate = other, self

    def visible(self):
        return [(k, n, c) for k, n, c in self.lines if k in self.on]

    def has_values(self) -> bool:
        return any(p.get(self.field) is not None for k, _n, _c in self.visible() for p in self.series.get(k) or [])

    # geometry: the same margins on every chart, so linked ones line up
    def _geom(self):
        W, H = max(self.cv.winfo_width(), 50), max(self.cv.winfo_height(), 50)
        return W, H, 44, 14, 16, 26

    def _yaxis(self):
        if self.field != "temp":
            return 0.0, 100.0, "%", (0, 25, 50, 75, 100) if self.cv.winfo_height() > 130 else (0, 50, 100)
        vals = [p["temp"] for k, _n, _c in self.visible() for p in self.series.get(k) or []
                if p.get("temp") is not None]
        if self.norm:
            vals += [self.norm[0], self.norm[1]]
        if not vals:
            return 20.0, 90.0, "°", (20, 90)
        lo = math.floor((min(vals) - 3) / 10) * 10
        hi = max(math.ceil((max(vals) + 3) / 10) * 10, lo + 30)
        step = 10 if hi - lo <= 40 else 20
        if self.cv.winfo_height() <= 130:
            step = max(step, (hi - lo) // 20 * 10 or 10)
        marks = list(range(int(lo), int(hi), step))
        if hi - marks[-1] < step * 0.6 and len(marks) > 1:
            marks.pop()
        return float(lo), float(hi), "°", tuple(marks) + (int(hi),)

    # drawing
    def _draw_lines(self, cv, W, PL, PR, PT, cw, ch, vy, x):
        shown = self.visible()
        if not shown or not self.has_values():
            cv.create_text(PL + cw / 2, PT + ch / 2, text=t("activity.pick_line") if not shown else
                           self.empty or t("activity.temp_none"), font=(_BODY, 9), fill=MUTED,
                           width=max(cw - 40, 100), justify="center")
            return
        if self.norm:
            lo, hi, label = self.norm
            for v in (lo, hi):
                cv.create_line(PL, vy(v), W - PR, vy(v), fill=_blend("#34d399", PANEL, 0.55), dash=(6, 4))
            if label:
                cv.create_text(PL + 5, vy(hi) - 2, text=label, anchor="sw", font=(_BODY, 7),
                               fill=_blend("#34d399", TEXT, 0.5))
        solo = len(shown) == 1
        for key, _name, color in shown:
            pts = [p for p in self.series.get(key) or [] if p.get(self.field) is not None]
            band = _blend(color, PANEL, 0.20)
            for seg in segments(pts, self.resolution):
                if len(seg) == 1:
                    px, py = x(seg[0]["ts"]), vy(seg[0][self.field])
                    cv.create_oval(px - 2, py - 2, px + 2, py + 2, fill=color, outline="")
                    continue
                if solo and self.field == "avg":
                    # one line alone has room for its lowest-highest band
                    top = [c for p in seg for c in (x(p["ts"]), vy(p["max"]))]
                    bot = [c for p in reversed(seg) for c in (x(p["ts"]), vy(p["min"]))]
                    cv.create_polygon(top + bot, fill=band, outline="")
                cv.create_line([c for p in seg for c in (x(p["ts"]), vy(p[self.field]))], fill=color, width=2)
        for ts, v, key in self.spikes:
            if key in self.on:
                px, py = x(ts), vy(v)
                if PL <= px <= W - PR:
                    cv.create_polygon(px - 4, py - 9, px + 4, py - 9, px, py - 3, fill=SPIKE_COL, outline=PANEL)

    # hover
    def _set_hover(self, x):
        super()._set_hover(x)
        mate = self._mate
        if mate is None or self._quiet:
            return
        mate._quiet = True
        try:
            mate.mirror(None if x is None else self._ts_at(x))
        finally:
            mate._quiet = False

    def mirror(self, ts):
        """The linked chart points at this moment: show it here too."""
        W, _H, PL, PR, _PT, _PB = self._geom()
        self._set_hover(None if ts is None else self._x(ts, PL, W - PL - PR))

    def _draw_hover(self, cv, W, H, PL, PR, PT, ch, cw, vy, x):
        hx = self.hover_x
        if not PL <= hx <= W - PR:
            return
        ts = self._ts_at(hx)
        j = self._nearest(ts)
        g = self._gap_for(hx, PL) if j is None or gap_at(getattr(self, "_pieces", None) or [], hx - PL) else None
        dots = []
        if g is not None:
            lines = self._gap_tip(g)
        elif j is None:
            lines = [(MUTED, fmt_moment(ts, self.resolution)), (DIM, t("activity.tip_off"))]
        else:
            at = self.points[j]["ts"]
            hx = x(at)
            lines = [(TEXT, fmt_moment(at, self.resolution))]
            for key, name, color in self.visible():
                p = self._at(key, at)
                v = p.get(self.field) if p else None
                if v is None:
                    continue
                dots.append((vy(v), color))
                if self.field == "temp":
                    lines.append((color, f"{name}  {_num(v, 0)} °C"))
                else:
                    lines.append((color, f"{name}  {_num(v, 0)}%   ({_num(p['min'], 0)}-{_num(p['max'], 0)}%)"))
            for s in self.sessions:
                if s["timestamp"] <= at + STEP[self.resolution] and at <= s["end"]:
                    lines.append((_blend(GAME_COL, TEXT, 0.5), t("activity.tip_game", m=fmt_minutes(s["minutes"]),
                                                                who=s.get("process_name") or "-")))
                    break
            else:
                for per in self.periods:
                    if per["timestamp"] <= at + STEP[self.resolution] and at <= per["end"]:
                        lines.append((_blend(WINE, TEXT, 0.35), t("activity.tip_period", m=per["minutes"],
                                                                  who=per.get("process_name") or "-")))
                        break
        cv.create_line(hx, PT, hx, PT + ch, fill=_blend("#94a3b8", PANEL, 0.6), dash=() if j is not None and g is None
                       else (2, 3))
        for y, color in dots:
            cv.create_oval(hx - 4, y - 4, hx + 4, y + 4, fill=color, outline="#ffffff")
        if self._quiet and g is not None:
            return                      # the other chart already explains the gap
        ids = [cv.create_text(0, 0, text=s, anchor="w", fill=col, font=(_BODY, 9, "bold") if i == 0 else (_BODY, 9))
               for i, (col, s) in enumerate(lines)]
        tw = max((cv.bbox(i) or (0, 0, 0, 0))[2] - (cv.bbox(i) or (0, 0, 0, 0))[0] for i in ids) + 22
        th = len(lines) * _sc(16) + 10
        tx = hx + 12 if hx + 12 + tw < W - 2 else max(2, hx - 12 - tw)
        ty = max(2, min(PT + 4, H - th - 2))
        box = cv.create_rectangle(tx, ty, tx + tw, ty + th, fill="#0b0f16", outline="#334155")
        for n, i in enumerate(ids):
            cv.tag_raise(i, box)
            cv.coords(i, tx + 11, ty + _sc(13) + n * _sc(16))

    def _at(self, key, ts):
        """The point of one line at a moment of the shared axis."""
        idx = getattr(self, "_index", None)
        if idx is None or idx[0] is not self.series:
            idx = self._index = (self.series, {k: {p["ts"]: p for p in v} for k, v in self.series.items()})
        d = idx[1].get(key) or {}
        p = d.get(ts)
        if p is None:
            near = [q for q in self.series.get(key) or [] if abs(q["ts"] - ts) <= STEP[self.resolution] * 1.5]
            p = min(near, key=lambda q: abs(q["ts"] - ts), default=None)
        return p


class SeriesPicker:
    """A box to tick for every line, in the line's own colour. One always
    stays on: an empty chart looks broken, not chosen."""

    def __init__(self, parent, lines, changed, on=None, side="left"):
        self.changed = changed
        self.lines = list(lines)
        self.on = list(on) if on is not None else [k for k, _n, _c in lines]
        self.boxes = {}
        bg = parent.cget("bg")
        for key, name, color in self.lines:
            f = tk.Frame(parent, bg=bg, cursor="hand2")
            f.pack(side=side, padx=(0, _sc(14)))
            d = _sc(14)
            cv = tk.Canvas(f, width=d, height=d, bg=bg, highlightthickness=0)
            cv.pack(side="left")
            lb = tk.Label(f, text=name, font=(_BODY, 9, "bold"), bg=bg, fg=TEXT)
            lb.pack(side="left", padx=(5, 0))
            val = tk.Label(f, text="", font=(_MONO, 8), bg=bg, fg=MUTED)
            val.pack(side="left", padx=(5, 0))
            self.boxes[key] = (cv, lb, val, color)
            for w in (f, cv, lb, val):
                w.bind("<Button-1>", lambda e=None, k=key: self.toggle(k))
        self.paint()

    def toggle(self, key):
        if key in self.on:
            if len(self.on) == 1:
                return
            self.on.remove(key)
        else:
            self.on = [k for k, _n, _c in self.lines if k in self.on or k == key]
        self.paint()
        self.changed(list(self.on))

    def set_value(self, key, text):
        if key in self.boxes:
            self.boxes[key][2].config(text=text)

    def paint(self):
        for key, (cv, lb, _val, color) in self.boxes.items():
            on = key in self.on
            d = _sc(14)
            cv.delete("all")
            cv.create_rectangle(1, 1, d - 2, d - 2, fill=color if on else "", outline=color if on else TICK_OFF, width=1)
            if on:
                cv.create_line(d * .22, d * .5, d * .42, d * .70, d * .76, d * .26, fill="#0b0f16", width=2)
            lb.config(fg=TEXT if on else MUTED)
