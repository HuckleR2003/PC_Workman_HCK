"""ui.components.fan_live_chart - what a driven fan really does (2026-12-19).

Three lanes over one time axis: what was asked for, the speed that came of it,
and the processor's temperature. Three quantities, so three lanes: nothing is
squeezed onto a second scale. Everything drawn was measured; the dashed line in
every lane is the reading taken just before the first change. The axis holds
the last half an hour. Move the mouse
for the values of a moment.
"""
from __future__ import annotations

import tkinter as tk

from core import fan_control as fc
from utils.fonts import HDR as _HDR, UI as _BODY

BG, LANE, GRID, TXT, SOFT = "#0b0f19", "#0d1220", "#1b2640", "#f1f5f9", "#9aa8bd"
CYAN, GREEN, AMBER, RED = "#22c1dc", "#22c55e", "#f59e0b", "#ef4444"
LEFT, RIGHT, TOP, FOOT, GAP = 128, 18, 10, 24, 10
SHORTEST = 60.0                 # seconds on the axis at the start


def _t(pl, en):
    from utils.i18n import get_lang
    return pl if get_lang() == "pl" else en


def clock(sec: float) -> str:
    s = int(sec)
    return f"{s // 3600}:{s // 60 % 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def lanes(track: list) -> list:
    """[(name, unit, colour, index in a sample, low, high, (mark, its name))]"""
    def near(k, step, least):
        """A close look, yet never so close that a wobble looks like a change."""
        lo, hi = min(s[k] for s in track), max(s[k] for s in track)
        more = max(0, least - (hi - lo)) / 2
        return max(0, int((lo - more) // step) * step), int(-(-(hi + more) // step)) * step
    rpm, hot = near(2, 100, 600), near(3, 5, 20)
    return [(_t("Ustawione", "Asked for"), "%", CYAN, 1, 0, 100, (fc.FLOOR, _t("najmniej", "lowest"))),
            (_t("Obroty", "Speed"), "rpm", GREEN, 2, *rpm, None),
            (_t("Procesor", "Processor"), "°C", AMBER, 3, *hot, (fc.HOT_C, _t("oddaje płycie", "back to the board")))]


class FanLiveChart(tk.Canvas):
    def __init__(self, parent, trial=None, height=170):
        super().__init__(parent, bg=BG, highlightthickness=0, height=height)
        self.trial, self.at = trial or fc.TRIAL, None
        self.bind("<Configure>", lambda e=None: self.draw())
        self.bind("<Motion>", self._move)
        self.bind("<Leave>", lambda e=None: self._move(None))

    def _move(self, e):
        self.at = e.x if e is not None else None
        self.draw()

    def draw(self):
        self.delete("all")
        w, h, track = self.winfo_width(), self.winfo_height(), list(self.trial.track)
        if w < 200 or h < 90 or not track:
            return
        t0, x1 = track[0][0], w - RIGHT
        span = max(SHORTEST, track[-1][0] - t0)
        lane_h = (h - TOP - FOOT - 2 * GAP) / 3

        def px(t):
            return LEFT + (x1 - LEFT) * (t - t0) / span
        pick = None
        if self.at is not None and LEFT <= self.at <= x1:
            pick = min(track, key=lambda s: abs(px(s[0]) - self.at))
        for i, (name, unit, color, k, lo, hi, mark) in enumerate(lanes(track)):
            y0 = TOP + i * (lane_h + GAP)
            y1 = y0 + lane_h

            def py(v, y0=y0, y1=y1, lo=lo, hi=hi):
                return y1 - 4 - (y1 - y0 - 8) * (max(lo, min(hi, v)) - lo) / (hi - lo)
            self.create_rectangle(LEFT, y0, x1, y1, fill=LANE, outline="")
            for v in (lo, hi):
                self.create_line(LEFT, py(v), x1, py(v), fill=GRID)
                self.create_text(LEFT - 5, py(v), text=f"{v:.0f}", font=(_BODY, 7), fill="#66728a", anchor="e")
            if mark and lo <= mark[0] <= hi:
                self.create_line(LEFT, py(mark[0]), x1, py(mark[0]), fill="#5b2333", dash=(2, 4))
                self.create_text(x1 - 4, py(mark[0]) - 1, text=f"{mark[1]} {mark[0]:.0f}{unit}", font=(_BODY, 7), fill=SOFT, anchor="se")
            before = (self.trial.before or track[0])[k]
            self.create_line(LEFT, py(before), x1, py(before), fill="#475569", dash=(5, 4))
            pts = []
            for s in track:
                if k == 1 and pts:                       # a setting jumps, it does not glide
                    pts += [px(s[0]), pts[-1]]
                pts += [px(s[0]), py(s[k])]
            if len(pts) >= 4:
                self.create_line(*pts, fill=color, width=2, joinstyle="round")
            now = pick or track[-1]
            x, y = px(now[0]), py(now[k])
            self.create_oval(x - 4, y - 4, x + 4, y + 4, fill=color, outline=BG, width=2)
            mid = (y0 + y1) / 2
            self.create_oval(10, mid - 17, 16, mid - 11, fill=color, outline="")
            self.create_text(21, mid - 14, text=name, font=(_BODY, 8), fill=SOFT, anchor="w")
            self.create_text(10, mid + 5, text=f"{now[k]:.0f} {unit}", font=(_HDR, 13, "bold"), fill=TXT, anchor="w")
            if lane_h > 62:
                self.create_text(10, mid + 23, text=_t(f"przed: {before:.0f}", f"before: {before:.0f}"), font=(_BODY, 7), fill=SOFT, anchor="w")
        if pick:
            self.create_line(px(pick[0]), TOP, px(pick[0]), h - FOOT, fill="#64748b")
        for part in (0, 0.25, 0.5, 0.75, 1):
            self.create_text(LEFT + (x1 - LEFT) * part, h - FOOT + 5, text=clock(t0 - self.trial.before[0] + span * part if self.trial.before else span * part), font=(_BODY, 7), fill=SOFT,
                             anchor="nw" if part == 0 else "ne" if part == 1 else "n")
