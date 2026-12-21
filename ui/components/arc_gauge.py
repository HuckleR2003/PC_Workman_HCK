"""
ui/components/arc_gauge.py - a smooth arc gauge (2026-12-18).

Tk draws arcs without smoothing: a thick one has teeth. This one is drawn
four times larger with Pillow and scaled down, then shown as a picture.

    draw(size, used, color, worst=None) -> PIL image
    ArcGauge(parent, size, bg)            .set(used, color, worst, big, small)

used and worst are 0..1 of the limit. The white notch is the worst moment.
"""
from __future__ import annotations

import math
import tkinter as tk

from utils.fonts import UI as _BODY, HEAVY as _HEAVY

START, SWEEP = 150, 240         # degrees, clockwise from 3 o'clock
TRACK = "#1b2432"


def _rgb(c: str) -> tuple:
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def draw(size: int, used, color: str, worst=None, bg: str = "#0f141c", width: float = 0.10):
    from PIL import Image, ImageDraw
    k = 4
    s = size * k
    im = Image.new("RGB", (s, s), _rgb(bg))
    d = ImageDraw.Draw(im)
    w = int(s * width)
    m = w // 2 + k * 2
    box = (m, m, s - m, s - m)
    r = (s - 2 * m) / 2 - w / 2

    def cap(angle, col):
        a = math.radians(angle)
        x, y = s / 2 + r * math.cos(a), s / 2 + r * math.sin(a)
        d.ellipse((x - w / 2, y - w / 2, x + w / 2, y + w / 2), fill=col)
    d.arc(box, START, START + SWEEP, fill=_rgb(TRACK), width=w)
    cap(START, _rgb(TRACK))
    cap(START + SWEEP, _rgb(TRACK))
    if used is not None and used > 0:
        end = START + SWEEP * min(1.0, used)
        d.arc(box, START, end, fill=_rgb(color), width=w)
        cap(START, _rgb(color))
        cap(end, _rgb(color))
    if worst is not None:
        a = math.radians(START + SWEEP * max(0.0, min(1.0, worst)))
        r0, r1 = r - w * 0.75, r + w * 0.75
        d.line((s / 2 + r0 * math.cos(a), s / 2 + r0 * math.sin(a),
                s / 2 + r1 * math.cos(a), s / 2 + r1 * math.sin(a)), fill=(248, 250, 252), width=int(k * 2.5))
    return im.resize((size, size), Image.LANCZOS)


class ArcGauge:
    def __init__(self, parent, size: int, bg: str):
        self.size, self.bg = size, bg
        self.cv = tk.Canvas(parent, width=size, height=int(size * 0.80), bg=bg, highlightthickness=0)
        self._img = None
        self._key = None

    def set(self, used, color, worst=None, big="--", small=""):
        key = (None if used is None else round(used, 2), color, None if worst is None else round(worst, 2), big, small)
        if key == self._key:
            return
        self._key = key
        cv, s = self.cv, self.size
        cv.delete("all")
        try:
            from PIL import ImageTk
            self._img = ImageTk.PhotoImage(draw(s, used, color, worst, self.bg), master=cv)
            cv.create_image(s / 2, s / 2, image=self._img)
        except Exception:
            # without Pillow: the plain Tk arc, with its teeth
            m = s * 0.08
            box = (m, m, s - m, s - m)
            cv.create_arc(box, start=-30, extent=240, style="arc", outline=TRACK, width=s * 0.1)
            if used:
                cv.create_arc(box, start=210, extent=-240 * min(1.0, used), style="arc", outline=color, width=s * 0.1)
        cv.create_text(s / 2, s * 0.45, text=big, font=(_HEAVY, -int(s * 0.225)), fill="#f1f5f9")
        cv.create_text(s / 2, s * 0.64, text=small, font=(_BODY, 8), fill="#8d97a8")
