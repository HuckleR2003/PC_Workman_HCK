"""ui.components.two_days - the last 48 hours in one small chart (2.0.0, 2026-12-19).

Processor blue, memory yellow, graphics green, 0 to 100 %. Drawn with PIL, so
the lines are smooth; the line breaks where the PC was off. The mouse over it
shows the moment and its three values.
"""
from __future__ import annotations

import tkinter as tk
from datetime import datetime

from utils.fonts import MONO as _MONO, UI as _BODY

SERIES = (("CPU", "#3b82f6"), ("RAM", "#fbbf24"), ("GPU", "#10b981"))
CARD, EDGE, GRID, SOFT, TEXT = "#12151c", "#232a38", "#1d2330", "#8492a8", "#e6ebf4"
GAP = 2.5                       # slices without a measurement that break the line


class TwoDays(tk.Canvas):
    L, R, TOP, LOW = 34, 14, 26, 18

    def __init__(self, parent, data: dict, lang: str, span: float, step: float):
        super().__init__(parent, bg=parent.cget("bg"), highlightthickness=0, height=128, width=400)
        self.points, self.now, self.lang, self.span, self.step = data["points"], data["now"], lang, span, step
        self._size, self._img = None, None
        self.has_gpu = any(p[3] > 0.5 for p in self.points)
        self.bind("<Motion>", self._over)
        self.bind("<Leave>", lambda e=None: self._legend())

    def lay(self, width: int, height: int = 128):
        if (width, height) == self._size:
            return
        self._size = (width, height)
        self.configure(width=width, height=height)
        self._draw()

    def x(self, ts: float) -> float:
        w = self._size[0] - self.L - self.R
        return self.L + w * (ts - (self.now - self.span)) / self.span

    def y(self, v: float) -> float:
        h = self._size[1] - self.TOP - self.LOW
        return self.TOP + h * (1 - max(0.0, min(100.0, v)) / 100)

    def runs(self, i: int) -> list:
        """The line of one reading, in pieces."""
        out = [[]]
        for n, p in enumerate(self.points):
            if n and p[0] - self.points[n - 1][0] > GAP * self.step:
                out.append([])
            out[-1].append((self.x(p[0]), self.y(p[i])))
        return out

    def _draw(self):
        from PIL import Image, ImageDraw, ImageTk
        w, h = self._size
        k, (L, R, T) = 3, (self.L, self.R, self.TOP)
        im = Image.new("RGB", (w * k, h * k), self.cget("bg"))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, w * k - 1, h * k - 1], 10 * k, fill=CARD, outline=EDGE, width=k)
        for v in (0, 50, 100):
            d.line([L * k, self.y(v) * k, (w - R) * k, self.y(v) * k], fill=GRID, width=k)
        mids, t = [], datetime.fromtimestamp(self.now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        while t > self.now - self.span:
            mids.append(t)
            d.line([self.x(t) * k, T * k, self.x(t) * k, self.y(0) * k], fill="#333d52", width=k)
            t -= 86400
        for i in (2, 3, 1) if self.has_gpu else (2, 1):          # the processor on top
            for run in self.runs(i):
                pts = [(x * k, y * k) for x, y in run]
                if len(pts) == 1:
                    pts.append((pts[0][0] + 2 * k, pts[0][1]))
                d.line(pts, fill=SERIES[i - 1][1], width=int(1.8 * k), joint="curve")
        self._img = ImageTk.PhotoImage(im.resize((w, h), Image.LANCZOS), master=self)
        self.delete("all")
        self.create_image(0, 0, image=self._img, anchor="nw")
        for v in (0, 50, 100):
            self.create_text(L - 6, self.y(v), text=f"{v}%" if v == 100 else str(v), font=(_MONO, 7), fill=SOFT, anchor="e")
        # the day begins at its line, the hours stand between
        from hck_gpt.greeting import day_word
        for m in mids:
            for hour in (0, 6, 12, 18):
                t = m + hour * 3600
                if (hour % 12 and w < 620) or t > self.now or not L + 16 < self.x(t) < w - R - 20:
                    continue
                self.create_text(self.x(t), h - 10, text=f"{hour}:00" if hour else day_word(t, self.now, self.lang),
                                 font=(_MONO, 7) if hour else (_BODY, 8, "bold"), fill="#5f6d83" if hour else "#a9b6ca")
        self._legend()

    def _legend(self, at=None):
        """Averages, or the moment under the mouse."""
        self.delete("leg")
        if at is None:
            from hck_gpt.greeting import AVERAGE
            what = AVERAGE[self.lang == "en"]
            vals = [sum(p[i] for p in self.points) / len(self.points) for i in (1, 2, 3)]
        else:
            from hck_gpt.greeting import day_word
            what = f"{day_word(at[0], self.now, self.lang)} {datetime.fromtimestamp(at[0]):%H:%M}"
            vals = at[1:]
            x = self.x(at[0])
            self.create_line(x, self.TOP, x, self.y(0), fill="#55627a", tags="leg")
        x, tight = self.L, self._size[0] < 430
        for (name, col), v, i in zip(SERIES, vals, (1, 2, 3)):
            if i == 3 and not self.has_gpu:
                continue
            self.create_line(x, 13, x + 12, 13, fill=col, width=3, capstyle="round", tags="leg")
            t = self.create_text(x + 18, 13, text=f"{v:.0f}%" if tight and at is not None else f"{name}  {v:.0f}%", font=(_BODY, 8, "bold"), fill=TEXT, anchor="w", tags="leg")
            if at is not None:
                px, py = self.x(at[0]), self.y(at[i])
                self.create_oval(px - 3.5, py - 3.5, px + 3.5, py + 3.5, fill=col, outline=CARD, width=2, tags="leg")
            x = self.bbox(t)[2] + 16
        if tight and at is None:
            return
        self.create_text(self._size[0] - self.R, 13, text=what, font=(_BODY, 8), fill=SOFT, anchor="e", tags="leg")

    def _over(self, e):
        if not self.points or not self._size:
            return
        near = min(self.points, key=lambda p: abs(self.x(p[0]) - e.x))
        self._legend(near if abs(self.x(near[0]) - e.x) < 14 else None)
