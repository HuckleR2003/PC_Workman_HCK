"""ui.components.banner_tile - the wide colour buttons of My PC (2026-12-19).

The strong colours of 1.x with a ground of their own: a gradient, light falling
across it, and at the right a quiet drawing that says what the place is about
(a pulse line, a track of hexagons, speed arcs, board traces, rising bars). Painted with PIL and kept with the window; a hover swaps one picture.

    Banner(parent, title, sub, icon, stops, motif, command, height)
    Banner(..., quiet=True)     the smaller dark ones
    .say(sub) / .badge(text)
"""
from __future__ import annotations

import math
import tkinter as tk

from ui.components import app_icons as _ic
from ui.components.modern_tile import mix
from utils.fonts import HDR as _HDR, UI as _BODY

SS = 2


def _gradient(w, h, stops):
    from PIL import Image
    pts = [_ic.rgb(c) for c in stops]
    strip = Image.new("RGB", (w, 1))
    for x in range(w):
        t = x / max(1, w - 1) * (len(pts) - 1)
        i = min(int(t), len(pts) - 2)
        f = t - i
        f = f * f * (3 - 2 * f)                       # no visible seam at a stop
        strip.putpixel((x, 0), tuple(int(pts[i][k] + (pts[i + 1][k] - pts[i][k]) * f) for k in range(3)))
    return strip.resize((w, h))


def _wave(d, w, h, ink):
    pts, x0 = [], int(w * 0.46)
    for x in range(x0, w + 4, 3):
        t = (x - x0) / (w - x0)
        y = 0.60 - 0.12 * math.sin(t * 9) - 0.06 * math.sin(t * 23)
        for at, up in ((0.34, 0.42), (0.37, -0.26), (0.74, 0.34), (0.765, -0.20)):
            y -= up * math.exp(-((t - at) / 0.012) ** 2)
        pts.append((x, y * h))
    d.polygon(pts + [(w + 4, h), (x0, h)], fill=ink(20))
    d.line(pts, fill=ink(120), width=2 * SS, joint="curve")


def _hex(d, w, h, ink):
    r = h * 0.30
    for row in range(-1, 4):
        for col in range(0, 12):
            cx = w - col * r * 1.80 - (r * 0.9 if row % 2 else 0)
            cy = row * r * 1.56 + r * 0.2
            t = 1 - (w - cx) / (w * 0.55)
            if t > 0:
                pts = [(cx + r * 0.9 * math.sin(a * math.pi / 3), cy + r * 0.9 * math.cos(a * math.pi / 3)) for a in range(6)]
                d.polygon(pts, outline=ink(int(95 * t)), fill=ink(int(26 * t)) if (row + col) % 3 == 0 else None, width=SS)


def _arcs(d, w, h, ink):
    cx, cy = w * 0.83, h * 1.02
    for n, r in enumerate((0.74, 0.59, 0.44, 0.29)):
        R = h * r
        d.arc([cx - R, cy - R, cx + R, cy + R], 180, 360, fill=ink(60), width=2 * SS)
        d.arc([cx - R, cy - R, cx + R, cy + R], 180, 318 - n * 26, fill=ink(150 - 22 * n), width=3 * SS)
    a = math.radians(312)
    d.line([cx, cy, cx + h * 0.68 * math.cos(a), cy + h * 0.68 * math.sin(a)], fill=ink(190), width=2 * SS)


def _traces(d, w, h, ink):
    x0 = w * 0.55
    for n in range(7):
        y = h * (0.10 + 0.135 * n)
        bend = x0 + (w - x0) * (0.22 + 0.10 * ((n * 3) % 5))
        y2 = y + h * (0.135 if n % 2 else -0.135)
        d.line([(x0 + 14 * n, y), (bend, y), (bend + abs(y2 - y), y2), (w, y2)], fill=ink(64), width=SS, joint="curve")
        d.ellipse([x0 + 14 * n - 5, y - 5, x0 + 14 * n + 5, y + 5], outline=ink(130), width=SS)


def _bars(d, w, h, ink):
    n, x0 = 9, w * 0.60
    step = (w - x0) / n
    for i in range(n):
        top = h * (0.80 - 0.62 * (i / (n - 1)) ** 1.3)
        d.rounded_rectangle([x0 + i * step, top, x0 + i * step + step * 0.55, h + 12], radius=3 * SS, fill=ink(26 + 7 * i))


def _rings(d, w, h, ink):
    cx, cy = w * 0.88, h * 0.5
    for n in range(5):
        R = h * (0.16 + 0.17 * n)
        d.ellipse([cx - R, cy - R, cx + R, cy + R], outline=ink(110 - 20 * n), width=SS)


MOTIFS = {"wave": _wave, "hex": _hex, "arcs": _arcs, "traces": _traces, "bars": _bars, "rings": _rings}


def ground(w: int, h: int, stops, motif: str = "", state: str = "rest", quiet: bool = False, r: int = 10):
    """The picture under the words, rounded, with nothing outside the corners."""
    from PIL import Image, ImageChops, ImageDraw
    W, H, hot = w * SS, h * SS, state != "rest"
    if quiet:
        a = stops[0]
        stops = [mix("#101726", a, 0.34 if hot else 0.22), mix("#111827", a, 0.14 if hot else 0.06), mix("#0f1522", a, 0.10 if hot else 0.03)]
    im = _gradient(W, H, stops).convert("RGB")
    # deeper at the bottom, so white words read on the bright colours too
    shade = Image.linear_gradient("L").resize((W, H)).point(lambda v: int(v * (0.22 if hot else 0.38)))
    im = Image.composite(Image.new("RGB", (W, H), (6, 8, 16)), im, shade)
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for x, wide, a in ((0.30, 0.10, 12), (0.43, 0.035, 18), (0.66, 0.16, 9)):      # light across
        x *= W
        d.polygon([(x, 0), (x + wide * W, 0), (x + wide * W - H * 0.7, H), (x - H * 0.7, H)], fill=(255, 255, 255, a))
    if motif in MOTIFS:
        art = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        k = (0.55 if quiet else 1.0) * (1.25 if hot else 1.0)
        MOTIFS[motif](ImageDraw.Draw(art), W, H, lambda v: (255, 255, 255, min(255, int(v * k))))
        # it fades towards the words
        fade = Image.linear_gradient("L").rotate(90).resize((W, H)).point(lambda v: int(255 * max(0.0, min(1.0, (v / 255 - 0.52) / 0.36))))
        art.putalpha(ImageChops.multiply(art.getchannel("A"), fade))
        lay = Image.alpha_composite(lay, art)
    im = Image.alpha_composite(im.convert("RGBA"), lay)
    if state == "press":
        im = Image.alpha_composite(im, Image.new("RGBA", (W, H), (0, 0, 0, 60)))
    mask = Image.new("L", (W, H), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, H - 1], radius=r * SS, fill=255)
    inner = Image.new("L", (W, H), 0)
    ImageDraw.Draw(inner).rounded_rectangle([SS, SS, W - 1 - SS, H - 1 - SS], radius=(r - 1) * SS, fill=255)
    edge = Image.new("RGBA", (W, H), (255, 255, 255, 90 if hot else 38))
    im = Image.composite(Image.alpha_composite(im, edge), im, ImageChops.subtract(mask, inner))
    im.putalpha(mask)
    return im.resize((w, h), Image.LANCZOS)


class Banner(tk.Canvas):
    def __init__(self, parent, title: str, sub: str, icon: str, stops, motif: str = "", command=None,
                 height: int = 58, quiet: bool = False, big: bool = False):
        super().__init__(parent, height=height, width=60, bg=parent.cget("bg"), highlightthickness=0, cursor="hand2", takefocus=0)
        self.title, self.sub, self.icon, self.stops = title, sub, icon, tuple([stops] if isinstance(stops, str) else stops)
        self.motif, self.command, self.quiet, self.big = motif, command, quiet, big
        self.more, self.chip, self.state_ = "", "", "rest"
        self.bind("<Configure>", lambda e=None: self._draw())
        self.bind("<Enter>", lambda e=None: self._to("hover"))
        self.bind("<Leave>", lambda e=None: self._to("rest"))
        self.bind("<ButtonPress-1>", lambda e=None: self._to("press"))
        self.bind("<ButtonRelease-1>", self._release)

    def say(self, sub: str = None, more: str = None):
        if sub is not None:
            self.sub = sub
        if more is not None:
            self.more = more
        self._draw()

    def badge(self, text: str):
        self.chip = text or ""
        self._draw()

    def _to(self, state):
        if state != self.state_:
            self.state_ = state
            self._draw()

    def _release(self, e=None):
        inside = e is None or (0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height())
        self._to("hover" if inside else "rest")
        if inside and self.command is not None:
            self.command()

    def _fit(self, item, text, room):
        b = self.bbox(item)
        while b and b[2] - b[0] > room and len(text) > 2:
            text = text[:-1].rstrip()
            self.itemconfigure(item, text=text + "…")
            b = self.bbox(item)

    def _sizes(self, h: int) -> tuple:
        """(title, the line under it): a higher button speaks louder."""
        if self.quiet:
            return (10, 8) if h < 60 else (11, 9) if h < 76 else (13, 10)
        if self.big:
            return (15, 9) if h < 150 else (17, 10) if h < 190 else (20, 11)
        return (13, 9) if h < 84 else (15, 10) if h < 108 else (17, 11)

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60 or h < 24:
            return
        st, hot = self.state_, self.state_ != "rest"
        self.delete("all")
        img = _ic.photo(self, ("banner", w, h, self.stops, self.motif, st, self.quiet),
                        lambda: ground(w, h, self.stops, self.motif, st, self.quiet))
        if img is not None:
            self.create_image(0, 0, image=img, anchor="nw")
        size = min(64, int(h * 0.34)) if self.big else min(50, int(h * 0.44)) if not self.quiet else min(38, int(h * 0.50))
        title, small = self._sizes(h)
        colour = mix(self.stops[0], "#ffffff", 0.30) if self.quiet else "#ffffff"
        box = int(size * 1.6)
        ic = _ic.photo(self, ("banner-ic", box, colour, self.icon, hot), lambda: _ic.glow(self.icon, box, colour, hot))
        x = 10 if not self.quiet else 7
        if ic is not None:
            self.create_image(x, h // 2, image=ic, anchor="w")
        x += box + (7 if not self.quiet else 4)
        right = w - 14
        if w >= 230 or not self.quiet:          # a narrow one keeps the room for its words
            arrow = self.create_text(right, h // 2, text="›", font=(_HDR, title + 2, "bold"),
                                     fill="#ffffff" if hot else "#dfe6f2", anchor="e")
            right = self.bbox(arrow)[0] - 10
        else:
            right, x = w - 4, x - 4
        if self.chip:
            c = self.create_text(right - 10, h // 2, text=self.chip, font=(_BODY, small - 1, "bold"), fill="#ffffff", anchor="e")
            self._fit(c, self.chip, (w - x) // 2)
            b = self.bbox(c)
            cw, ch = b[2] - b[0] + 20, b[3] - b[1] + 8
            dark = mix(self.stops[-1], "#05070d", 0.70)
            from ui.components.soft_tile import pill
            p = _ic.photo(self, ("banner-chip", cw, ch, dark), lambda: pill(cw, ch, dark, mix(dark, "#ffffff", 0.30), r=ch // 2))
            if p is not None:
                self.create_image(b[0] - 10, h // 2, image=p, anchor="w", tags="chip")
                self.tag_lower("chip", c)
            right = b[0] - 18
        room = right - x
        lines = [(self.title, (_HDR, title, "bold"), "#ffffff", 2)]
        if self.sub:
            lines.append((self.sub, (_BODY, small), "#eef2f9" if not self.quiet else "#a9b6ca", 1))
        if self.more and h >= 84:
            lines.append((self.more, (_BODY, small, "bold"), "#ffffff", 1))
        items = [self.create_text(x, 0, text=t, font=f, fill=c, anchor="nw") for t, f, c, _g in lines]
        tall = [self.bbox(i)[3] - self.bbox(i)[1] for i in items]
        gap = 3 if self.big else 0
        y = (h - sum(tall) - gap * (len(items) - 1)) // 2
        for i, (t, f, _c, _g), k in zip(items, lines, tall):
            self.coords(i, x, y)
            b = self.bbox(i)
            if b[2] - b[0] > room and f[1] > 8:              # a size smaller before it is cut
                self.itemconfigure(i, font=(f[0], f[1] - 1, *f[2:]))
            self._fit(i, t, room)
            y += k + gap
