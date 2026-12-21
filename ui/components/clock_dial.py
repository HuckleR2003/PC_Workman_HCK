"""ui/components/clock_dial.py - a clock of a processor, drawn like a cockpit
instrument (2.0.0, 2026-12-18).

The face (metal ring, scale, the red field above the rated boost) is painted
once for a size and scale; a new reading paints the arc and the needle on it.
The needle moves in a few steps and rests: no timer runs while nothing changes.

    d = ClockDial(parent, 190, "#3b82f6", bg)      d.cv.pack()
    d.scale(top=5000, rated=4400)                  d.set(4190, "MHz", "66 %")
"""
from __future__ import annotations

import math
import tkinter as tk

from ui.components import app_icons as _ic
from ui.components.modern_tile import mix
from utils.fonts import HEAVY as _HEAVY, UI as _BODY

START, SWEEP = 150.0, 240.0             # degrees, clockwise from 3 o'clock
K = 3
LOW, MID, HIGH = (163, 230, 53), (245, 158, 11), (192, 24, 42)


def heat(f: float) -> tuple:
    """Lime at rest, amber, bordeaux at the limit: the colours of the bars."""
    a, b, t = (LOW, MID, f / 0.55) if f <= 0.55 else (MID, HIGH, (f - 0.55) / 0.45)
    return tuple(int(a[i] + (b[i] - a[i]) * max(0.0, min(1.0, t))) for i in range(3))


def _at(c, r, deg):
    a = math.radians(deg)
    return c + r * math.cos(a), c + r * math.sin(a)


def step_for(top: float) -> int:
    return 1000 if top > 2600 else 500


def face(size: int, accent: str, bg: str, top: float, rated: float):
    """The still part, K times larger."""
    from PIL import Image, ImageDraw, ImageFilter
    s = size * K
    c = s / 2
    base = Image.new("RGB", (s, s), _ic.rgb(bg))
    # a soft light of the part's colour behind the instrument
    glow = Image.new("L", (s, s), 0)
    ImageDraw.Draw(glow).ellipse((s * .07, s * .07, s * .93, s * .93), fill=90)
    glow = glow.filter(ImageFilter.GaussianBlur(s * .03))
    base.paste(Image.new("RGB", (s, s), _ic.rgb(accent)), (0, 0), glow)
    # the metal ring: light from above
    ring = Image.linear_gradient("L").resize((s, s))
    metal = Image.composite(Image.new("RGB", (s, s), (28, 35, 48)), Image.new("RGB", (s, s), (126, 141, 166)), ring)
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).ellipse((s * .055, s * .055, s * .945, s * .945), fill=255)
    base.paste(metal, (0, 0), m)
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).ellipse((s * .080, s * .080, s * .920, s * .920), fill=255)
    inner = Image.composite(Image.new("RGB", (s, s), (15, 21, 32)), Image.new("RGB", (s, s), (4, 6, 10)), ring)
    base.paste(inner, (0, 0), m)
    d = ImageDraw.Draw(base)
    w = int(s * .052)
    box = (c - s * .365, c - s * .365, c + s * .365, c + s * .365)
    d.arc(box, START, START + SWEEP, fill=(30, 39, 54), width=w)
    if rated and rated < top:
        # above the rated boost: overclocking country
        d.arc(box, START + SWEEP * rated / top, START + SWEEP, fill=(74, 20, 34), width=w)
    step = step_for(top)
    v = 0
    while v <= top + 1:
        a = START + SWEEP * v / top
        big = v % step == 0
        r0, r1 = s * .302, s * (.270 if big else .286)
        d.line((*_at(c, r0, a), *_at(c, r1, a)), fill=(203, 213, 225) if big else (90, 104, 126), width=int(K * (1.6 if big else 1)))
        v += step / 5
    if rated and rated <= top:
        a = START + SWEEP * rated / top
        d.line((*_at(c, s * .395, a), *_at(c, s * .335, a)), fill=(248, 250, 252), width=int(K * 2.2))
    # glass: a faint light on the upper half
    shine = Image.new("L", (s, s), 0)
    ImageDraw.Draw(shine).ellipse((s * .14, s * .09, s * .86, s * .50), fill=13)
    base.paste(Image.new("RGB", (s, s), (255, 255, 255)), (0, 0), shine.filter(ImageFilter.GaussianBlur(s * .02)))
    return base


def paint(still, size: int, frac):
    """The face with the arc and the needle for one reading, at real size."""
    from PIL import Image, ImageDraw
    im = still.copy()
    if frac is not None:
        s = im.width
        c = s / 2
        d = ImageDraw.Draw(im)
        frac = max(0.0, min(1.0, frac))
        w = int(s * .052)
        box = (c - s * .365, c - s * .365, c + s * .365, c + s * .365)
        n = max(1, int(frac * 60))
        for i in range(n):
            a0 = START + SWEEP * frac * i / n
            d.arc(box, a0, START + SWEEP * frac * (i + 1) / n + .6, fill=heat(frac * (i + 1) / n), width=w)
        a = START + SWEEP * frac
        col = heat(frac)
        # the needle is short: the middle belongs to the number
        tip, l, r = _at(c, s * .335, a), _at(c, s * .232, a - 3.4), _at(c, s * .232, a + 3.4)
        d.polygon([tip, l, r], fill=tuple(min(255, v + 60) for v in col))
    return im.resize((size, size), Image.LANCZOS)


class ClockDial:
    def __init__(self, parent, size: int, accent: str, bg: str):
        self.size, self.accent, self.bg = size, accent, bg
        self.h = int(size * .97)
        self.cv = tk.Canvas(parent, width=size, height=self.h, bg=bg, highlightthickness=0)
        self.top, self.rated = 5000.0, 0.0
        self._still = self._img = self._job = None
        self.value = self.shown = None
        self._texts = ("", "", "")
        self._draw(None)

    def scale(self, top: float, rated: float = 0.0):
        step = step_for(top) / 2
        top = math.ceil(max(top, 500.0) / step) * step
        if (top, rated) == (self.top, self.rated) and self._still is not None:
            return
        self.top, self.rated, self._still = top, rated, None
        self._draw(self.shown)

    def set(self, value, small: str = "", state: str = ""):
        self.value = value if value is not None and value > 0 else None
        self._texts = ("–" if self.value is None else f"{self.value:.0f}", small, state)
        if self._job is not None:
            try:
                self.cv.after_cancel(self._job)
            except tk.TclError:
                pass
            self._job = None
        if self.value is None or self.shown is None or not self.cv.winfo_viewable() or \
                abs(self.value - self.shown) < self.top * .012:
            self._draw(self.value)
        else:
            self._walk(self.shown, self.value, 1)

    def _walk(self, a, b, i, n=8):
        self._job = None
        if not self.cv.winfo_exists():
            return
        t = 1 - (1 - i / n) ** 3
        self._draw(a + (b - a) * t)
        if i < n:
            self._job = self.cv.after(38, lambda: self._walk(a, b, i + 1, n))

    def _draw(self, v):
        self.shown = v
        cv, s = self.cv, self.size
        try:
            from PIL import ImageTk
            if self._still is None:
                self._still = face(s, self.accent, self.bg, self.top, self.rated)
            self._img = ImageTk.PhotoImage(paint(self._still, s, None if v is None else v / self.top), master=cv)
        except Exception:
            self._img = None
        cv.delete("all")
        if self._img is not None:
            cv.create_image(0, 0, image=self._img, anchor="nw")
        c = s / 2
        step = step_for(self.top)
        for g in range(0, int(self.top) + 1, step):
            x, y = _at(c, s * .228, START + SWEEP * g / self.top)
            cv.create_text(x, y, text=f"{g / 1000:g}", font=(_BODY, -max(8, int(s * .050))), fill="#8fa0b8")
        big, small, state = self._texts
        cv.create_text(c, c - s * .005, text=big, font=(_HEAVY, -int(s * .140)), fill="#f8fafc")
        cv.create_text(c, c + s * .100, text=small, font=(_BODY, -max(9, int(s * .060))), fill="#9fb0c7")
        if state:
            cv.create_text(c, c + s * .300, text=state, font=(_BODY, -max(9, int(s * .062)), "bold"), fill=mix(self.accent, "#ffffff", .45))
