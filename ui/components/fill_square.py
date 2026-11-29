"""ui.components.fill_square - a square that fills from the centre while
something loads (2026-11-28, Marcin's list: Cleanup's data takes a while,
show it filling with colour by how much has loaded, with a line to wait).

    fs = FillSquare(parent, bg, size=96)
    fs.set(done, total, text)      progress from real steps, not from a clock
    fs.stop()

Nested squares grow outwards from the middle: the share that has loaded is
the share of the square that is coloured. The colour runs from violet to
green as it fills; the newest ring breathes gently so a long step (a big
TEMP folder) still looks alive.
"""
from __future__ import annotations

import math
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR

STOPS = ("#6d28d9", "#2563eb", "#0ea5e9", "#10b981", "#34d399")
EMPTY = "#161c28"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"


def _mix(a: str, b: str, t: float) -> str:
    ra, ga, ba = int(a[1:3], 16), int(a[3:5], 16), int(a[5:7], 16)
    rb, gb, bb = int(b[1:3], 16), int(b[3:5], 16), int(b[5:7], 16)
    return "#%02x%02x%02x" % (round(ra + (rb - ra) * t), round(ga + (gb - ga) * t),
                              round(ba + (bb - ba) * t))


def colour_at(frac: float) -> str:
    """The colour of the ring that is `frac` of the way out."""
    frac = max(0.0, min(1.0, frac))
    pos = frac * (len(STOPS) - 1)
    i = min(int(pos), len(STOPS) - 2)
    return _mix(STOPS[i], STOPS[i + 1], pos - i)


def rings(done: int, total: int, steps: int = 12) -> list:
    """[(half_size_fraction, colour)] innermost first: the filled share.
    The side grows with the square root, so the coloured AREA equals the
    share loaded (the first version grew the side linearly: at 38% only a
    sixth of the square was coloured)."""
    share = 0.0 if total <= 0 else max(0.0, min(1.0, done / total))
    n = int(round(share * steps))
    return [(math.sqrt((i + 1) / steps), colour_at(i / max(steps - 1, 1))) for i in range(n)]


class FillSquare:
    def __init__(self, parent, bg: str, size: int = 96, text: str = ""):
        self.size, self.bg = size, bg
        self.done, self.total, self.text = 0, 0, text
        self._phase = 0.0
        self._after = None
        self.frame = tk.Frame(parent, bg=bg)
        self.cv = tk.Canvas(self.frame, width=size, height=size, bg=bg, highlightthickness=0)
        self.cv.pack(side="left", padx=(0, 14))
        right = tk.Frame(self.frame, bg=bg)
        right.pack(side="left", fill="y")
        self.lbl = tk.Label(right, text=text, font=(_BODY, 10, "bold"), bg=bg, fg=TEXT,
                            anchor="w", justify="left")
        self.lbl.pack(anchor="w", pady=(size // 2 - 22, 0))
        self.sub = tk.Label(right, text="", font=(_HDR, 9), bg=bg, fg=MUTED, anchor="w")
        self.sub.pack(anchor="w")
        self._draw()
        self._tick()

    def pack(self, **kw):
        self.frame.pack(**kw)
        return self

    def set(self, done: int, total: int, text: str | None = None, sub: str | None = None):
        self.done, self.total = done, total
        if text is not None:
            self.lbl.config(text=text)
        if sub is not None:
            self.sub.config(text=sub)
        self._draw()

    def _draw(self):
        cv, s = self.cv, self.size
        cv.delete("all")
        c = s / 2
        cv.create_rectangle(1, 1, s - 1, s - 1, fill=EMPTY, outline="")
        rs = rings(self.done, self.total)
        # outermost first so the inner rings sit on top
        for i, (frac, col) in enumerate(reversed(rs)):
            h = frac * (s / 2 - 1)
            if i == 0:                         # the newest ring breathes
                col = _mix(col, "#ffffff", 0.18 * (0.5 + 0.5 * math.sin(self._phase)))
            cv.create_rectangle(c - h, c - h, c + h, c + h, fill=col, outline="")
        pct = 0 if self.total <= 0 else round(100 * min(self.done, self.total) / self.total)
        cv.create_text(c, c, text=f"{pct}%", font=(_HDR, 12, "bold"), fill=TEXT)

    def _tick(self):
        try:
            if not self.cv.winfo_exists():
                return
        except Exception:
            return
        self._phase += 0.35
        self._draw()
        self._after = self.cv.after(120, self._tick)

    def stop(self):
        try:
            if self._after:
                self.cv.after_cancel(self._after)
        except Exception:
            pass
        self._after = None
