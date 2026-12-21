"""ui.components.app_icons - one set of icons for the whole program (2.0.0, 2026-12-18).

The sidebar used characters of the system font ("▣", "◷", "❊", "⚙"): each from
another typeface, of another size and weight, different on every Windows. These
are drawn: a 24 x 24 grid, one line width, round ends, and a soft second tone
inside. PIL draws them at 5x and scales them down, so they are crisp at any
size and no image files are shipped.

    icon("fan", 20, "#8b5cf6", master=widget) -> ImageTk.PhotoImage | None
    draw("fan", 20, "#8b5cf6")                -> PIL image (transparent)

The image has to be kept by the caller's root: it is cached there, never in this
module (see part_icons: a module cache outlives its window).
"""
from __future__ import annotations

import math

GRID = 24.0
SS = 5                      # supersampling
STROKE = 1.8
TONE = 0.24                 # strength of the second tone


class _Pen:
    def __init__(self, px: int, color, stroke: float = STROKE):
        from PIL import Image, ImageDraw
        self.s = px * SS / GRID
        self.im = Image.new("L", (px * SS, px * SS), 0)          # line
        self.fl = Image.new("L", (px * SS, px * SS), 0)          # second tone
        self.d, self.f = ImageDraw.Draw(self.im), ImageDraw.Draw(self.fl)
        self.w = max(1, int(round(stroke * self.s)))

    def _p(self, pts):
        return [(x * self.s, y * self.s) for x, y in pts]

    def _cap(self, x, y, w):
        r = w / 2
        self.d.ellipse([x - r, y - r, x + r, y + r], fill=255)

    def line(self, *pts, close=False, k=1.0):
        p = self._p(pts + ((pts[0],) if close else ()))
        w = max(1, int(round(self.w * k)))
        self.d.line(p, fill=255, width=w)
        for x, y in p:
            self._cap(x, y, w)

    def circle(self, x, y, r, tone=False, solid=False):
        s = self.s
        box = [(x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s]
        if solid:
            self.d.ellipse(box, fill=255)
            return
        if tone:
            self.f.ellipse(box, fill=255)
        h = self.w / 2
        self.d.ellipse([box[0] - h, box[1] - h, box[2] + h, box[3] + h], outline=255, width=self.w)

    def rect(self, x0, y0, x1, y1, r=2.0, tone=False, solid=False):
        s, h = self.s, self.w / 2
        box = [x0 * s, y0 * s, x1 * s, y1 * s]
        if solid:
            self.d.rounded_rectangle(box, radius=r * s, fill=255)
            return
        if tone:
            self.f.rounded_rectangle(box, radius=r * s, fill=255)
        self.d.rounded_rectangle([box[0] - h, box[1] - h, box[2] + h, box[3] + h],
                                 radius=r * s + h, outline=255, width=self.w)

    def arc(self, x, y, r, a0, a1):
        n = max(6, int(abs(a1 - a0) / 6))
        self.line(*[(x + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
                     y + r * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)])

    def tone(self, *pts):
        self.f.polygon(self._p(pts), fill=255)

    def solid(self, *pts):
        self.d.polygon(self._p(pts), fill=255)

    def poly(self, *pts):
        """A closed outline with the second tone inside."""
        self.tone(*pts)
        self.line(*pts, close=True)


# ── the set ──────────────────────────────────────────────────────────────────
def _pc(p):
    p.rect(3, 4, 21, 16, 2.2, tone=True)
    p.line((12, 16), (12, 20))
    p.line((8, 20), (16, 20))


def _home(p):
    p.tone((5.5, 10), (12, 4.5), (18.5, 10), (18.5, 20), (5.5, 20))
    p.line((3.2, 11.4), (12, 4), (20.8, 11.4))
    p.line((5.5, 10), (5.5, 20), (18.5, 20), (18.5, 10))
    p.line((10, 20), (10, 14.4), (14, 14.4), (14, 20))


def _pulse(p):
    p.rect(3, 4, 21, 20, 3, tone=True)
    p.line((6, 12.6), (9, 12.6), (11, 8.2), (13.4, 16), (15.2, 12.6), (18, 12.6))


def _processes(p):
    for i, y in enumerate((6, 12, 18)):
        p.circle(5, y, 1.5, solid=True)
        p.line((9.6, y), ((20, 16.5, 18.5)[i], y))


def _bolt(p):
    p.poly((13, 3), (5, 13.6), (11, 13.6), (10, 21), (19, 9.8), (12.8, 9.8))


def _sliders(p):
    for y, x in ((6, 15), (12, 8), (18, 13)):
        p.line((4, y), (20, y))
        p.circle(x, y, 2.4, solid=True)


def _broom(p):
    p.line((19.6, 4.4), (13.4, 10.6))
    p.poly((10.4, 8.8), (15.2, 13.6), (10.2, 20.4), (3.6, 13.8))
    p.line((7.4, 12.4), (11.6, 16.6))


def _fan(p):
    p.circle(12, 12, 9)
    for a in (0, 90, 180, 270):             # four blades bent the same way
        pts = []
        for i in range(0, 360, 15):
            u, v = 4.3 + 2.7 * math.cos(math.radians(i)), 1.0 + 1.75 * math.sin(math.radians(i))
            c, s = math.cos(math.radians(a + 22)), math.sin(math.radians(a + 22))
            pts.append((12 + u * c - v * s, 12 + u * s + v * c))
        p.solid(*pts)
    p.circle(12, 12, 1.7, solid=True)


def _gauge(p):
    p.tone(*[(12 + 9 * math.cos(math.radians(a)), 14 + 9 * math.sin(math.radians(a))) for a in range(155, 386, 10)])
    p.arc(12, 14, 9, 155, 385)
    p.line((12, 14), (16.4, 8.8))
    p.circle(12, 14, 1.7, solid=True)


def _drivers(p):
    p.rect(6.5, 6.5, 17.5, 17.5, 2, tone=True)
    for t in (9.5, 14.5):
        for q in (((t, 3), (t, 6.5)), ((t, 17.5), (t, 21)), ((3, t), (6.5, t)), ((17.5, t), (21, t))):
            p.line(*q)
    p.line((9.8, 12.2), (11.5, 13.9), (14.4, 10.4))


def _pad(p):
    p.poly((7.5, 6.5), (16.5, 6.5), (19.4, 8.2), (21.4, 15.6), (20.4, 18.2), (18, 18.4), (15.2, 15), (8.8, 15), (6, 18.4),
           (3.6, 18.2), (2.6, 15.6), (4.6, 8.2))
    p.line((8.6, 8.9), (8.6, 12.5), k=0.9)
    p.line((6.8, 10.7), (10.4, 10.7), k=0.9)
    p.circle(15, 11.9, 0.95, solid=True)
    p.circle(17.1, 9.6, 0.95, solid=True)


def _board(p):
    p.rect(3.4, 3.4, 20.6, 20.6, 2.4, tone=True)
    p.rect(7, 7, 13, 13, 1)
    p.line((16.6, 7), (16.6, 13))
    p.line((7, 17), (13, 17))
    p.circle(16.6, 17, 0.9, solid=True)


def _gear(p):
    out = []
    for i in range(8):
        a = i * 45
        for da, r in ((-13, 9.2), (13, 9.2), (19, 6.9), (26, 6.9)):
            t = math.radians(a + da)
            out.append((12 + r * math.cos(t), 12 + r * math.sin(t)))
    p.poly(*out)
    p.circle(12, 12, 2.7)


def _book(p):
    p.poly((12, 6.6), (9.4, 5), (3, 5), (3, 18), (9.4, 18), (12, 19.8), (14.6, 18), (21, 18), (21, 5), (14.6, 5))
    p.line((12, 6.6), (12, 19.4))


def _steps(p):
    p.rect(4, 3.5, 20, 20.5, 2.6, tone=True)
    p.line((7.4, 8.8), (8.9, 10.2), (11.2, 7.2))
    p.line((14, 8.8), (16.8, 8.8))
    p.line((7.4, 15.4), (8.9, 16.8), (11.2, 13.8))
    p.line((14, 15.4), (16.8, 15.4))


def _heart(p):
    pts = []
    for i in range(0, 360, 10):
        t = math.radians(i)
        pts.append((12 + 0.56 * 16 * math.sin(t) ** 3,
                    11.6 - 0.56 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))))
    p.poly(*pts)
    p.line((6.6, 12), (9.4, 12), (11, 9), (13.2, 14.4), (14.6, 12), (17.4, 12))


def _search(p):
    p.circle(10.6, 10.6, 6.4, tone=True)
    p.line((15.4, 15.4), (20.4, 20.4))


def _right(p):
    p.line((9.4, 6), (15.2, 12), (9.4, 18))


def _down(p):
    p.line((6, 9.4), (12, 15.2), (18, 9.4))


def _back(p):
    p.line((20, 12), (4.6, 12))
    p.line((10.6, 6), (4.4, 12), (10.6, 18))


def _bars(p):
    p.line((3.6, 20.4), (20.4, 20.4))
    for x, y in ((5, 12.6), (10.2, 7.6), (15.4, 4)):
        p.rect(x, y, x + 3.4, 17.4, 1, tone=True)


def _flask(p):
    p.line((8.6, 3.6), (15.4, 3.6))
    p.tone((7, 14), (17, 14), (19.4, 19.4), (17.8, 20.6), (6.2, 20.6), (4.6, 19.4))
    p.line((10, 3.6), (10, 9.4), (4.6, 18.6), (5, 20), (6.2, 20.6), (17.8, 20.6), (19, 20), (19.4, 18.6), (14, 9.4), (14, 3.6))
    p.line((7.2, 14.6), (16.8, 14.6))


def _compass(p):
    p.circle(12, 12, 9)
    p.poly((16.2, 7.8), (13.6, 13.6), (7.8, 16.2), (10.4, 10.4))


def _thermo(p):
    p.line((9.4, 13.6), (9.4, 5.4))
    p.arc(12, 5.4, 2.6, 180, 360)
    p.line((14.6, 5.4), (14.6, 13.6))
    p.arc(12, 16.8, 4.1, -51, 231)
    p.circle(12, 16.8, 2.1, solid=True)
    p.line((12, 16), (12, 9.4))


def _ram(p):
    p.rect(2.8, 7, 21.2, 16, 1.6, tone=True)
    for x in (7, 12, 17):
        p.line((x, 10.2), (x, 12.8))
    for x in (6, 10, 14, 18):
        p.line((x, 16), (x, 19))


def _moon(p):
    out = [(12 + 8.6 * math.cos(math.radians(a)), 12 + 8.6 * math.sin(math.radians(a))) for a in range(20, 285, 8)]
    inn = [(16.4 + 6.9 * math.cos(math.radians(a)), 8 + 6.9 * math.sin(math.radians(a))) for a in range(232, 33, -8)]
    p.poly(*(out + inn))


def _plug(p):
    p.line((8.6, 3.4), (8.6, 8))
    p.line((15.4, 3.4), (15.4, 8))
    p.poly((5.6, 8), (18.4, 8), (18.4, 11.4), (15.4, 15.6), (8.6, 15.6), (5.6, 11.4))
    p.line((12, 15.6), (12, 20.8))


def _stack(p):
    p.poly((12, 3.6), (21, 8.2), (12, 12.8), (3, 8.2))
    p.line((3, 12.4), (12, 17), (21, 12.4))
    p.line((3, 16.4), (12, 21), (21, 16.4))


def _shield(p):
    p.poly((12, 3), (19.6, 5.8), (19.6, 11.6), (17.4, 16.6), (12, 21), (6.6, 16.6), (4.4, 11.6), (4.4, 5.8))
    p.line((8.6, 11.8), (11.2, 14.4), (15.6, 9.4))


def _receipt(p):
    p.poly((5.4, 3.4), (18.6, 3.4), (18.6, 20.6), (16, 18.8), (13.4, 20.6), (10.6, 20.6), (8, 18.8), (5.4, 20.6))
    p.line((9, 8.2), (15, 8.2))
    p.line((9, 12.4), (13, 12.4))


def _up(p):
    p.circle(12, 12, 9, tone=True)
    p.line((12, 16.6), (12, 7.8))
    p.line((8.2, 11.4), (12, 7.6), (15.8, 11.4))


def _bell(p):
    p.poly((12, 4), (16, 6), (17.2, 11), (19, 16.4), (5, 16.4), (6.8, 11), (8, 6))
    p.line((10, 19.6), (14, 19.6))


def _clock(p):
    p.circle(12, 12, 9, tone=True)
    p.line((12, 7), (12, 12), (15.6, 14))


def _download(p):
    p.line((12, 3.6), (12, 14.6))
    p.line((7.6, 10.4), (12, 14.8), (16.4, 10.4))
    p.line((4, 16), (4, 20.2), (20, 20.2), (20, 16))


def _globe(p):
    p.circle(12, 12, 9, tone=True)
    p.line((3, 12), (21, 12))
    p.line(*[(12 + 4 * math.cos(math.radians(a)), 12 + 9 * math.sin(math.radians(a))) for a in range(0, 360, 12)], close=True)


def _trash(p):
    p.line((4, 6.4), (20, 6.4))
    p.line((9, 6.2), (9, 3.6), (15, 3.6), (15, 6.2))
    p.poly((6, 6.4), (18, 6.4), (17, 20.6), (7, 20.6))
    p.line((10.2, 10.4), (10.4, 16.6))
    p.line((13.8, 10.4), (13.6, 16.6))


def _gpu(p):
    p.rect(2.6, 6, 21.4, 16.6, 2, tone=True)
    p.circle(8.6, 11.3, 2.7)
    p.line((14.6, 9.4), (18, 9.4))
    p.line((14.6, 13.2), (18, 13.2))
    p.line((6, 16.6), (6, 20))
    p.line((10.6, 16.6), (10.6, 20))


def _disk(p):
    p.poly((6, 4.4), (18, 4.4), (21, 13), (21, 19.6), (3, 19.6), (3, 13))
    p.line((3, 13), (21, 13))
    p.circle(17, 16.3, 1.2, solid=True)


def _change(p):
    p.line((4, 8), (19, 8))
    p.line((15.2, 4.2), (19.2, 8), (15.2, 11.8))
    p.line((20, 16), (5, 16))
    p.line((8.8, 12.2), (4.8, 16), (8.8, 19.8))


def _dock(p):
    """A window with its right part taken."""
    p.rect(3, 4, 21, 20, 2.4)
    p.tone((14, 4), (21, 4), (21, 20), (14, 20))
    p.line((14, 4), (14, 20))


def _undock(p):
    """A window with its bottom part taken."""
    p.rect(3, 4, 21, 20, 2.4)
    p.tone((3, 13.4), (21, 13.4), (21, 20), (3, 20))
    p.line((3, 13.4), (21, 13.4))


def _expand(p):
    """Two arrows into the corners."""
    p.line((14, 4), (20, 4), (20, 10))
    p.line((20, 4), (13.6, 10.4))
    p.line((10, 20), (4, 20), (4, 14))
    p.line((4, 20), (10.4, 13.6))


def _shrink(p):
    """The same two arrows back to the middle."""
    p.line((20.4, 9.8), (14.2, 9.8), (14.2, 3.6))
    p.line((14.2, 9.8), (20.6, 3.4))
    p.line((3.6, 14.2), (9.8, 14.2), (9.8, 20.4))
    p.line((9.8, 14.2), (3.4, 20.6))


def _rec(p):
    p.circle(12, 12, 8.6)
    p.circle(12, 12, 4, solid=True)


def _stop(p):
    p.circle(12, 12, 8.6)
    p.rect(8.8, 8.8, 15.2, 15.2, 1.2, solid=True)


def _send(p):
    p.poly((4, 4.4), (20.6, 12), (4, 19.6), (7, 12))
    p.line((7, 12), (13, 12))


def _chat(p):
    p.poly((4, 4.4), (20, 4.4), (20, 16), (12.4, 16), (8, 20.2), (8, 16), (4, 16))
    for x in (8.4, 12, 15.6):
        p.circle(x, 10.2, 1.15, solid=True)


def _user(p):
    p.circle(12, 8, 4, tone=True)
    p.arc(12, 21.4, 7.8, 192, 348)


def _grid(p):
    for x, y in ((4, 4), (13.4, 4), (4, 13.4), (13.4, 13.4)):
        p.rect(x, y, x + 6.6, y + 6.6, 1.6, tone=True)


def _bench(p):
    """A stopwatch with its hand past the start."""
    p.circle(12, 13.4, 7.6, tone=True)
    p.line((10, 2.8), (14, 2.8))
    p.line((12, 2.8), (12, 5.6))
    p.line((18.2, 6.2), (19.6, 7.6))
    p.line((12, 13.4), (15.4, 9.8))


def _mark(p):
    """The program's own sign: a diamond in a diamond."""
    p.poly((12, 2.6), (21.4, 12), (12, 21.4), (2.6, 12))
    p.solid((12, 7.8), (16.2, 12), (12, 16.2), (7.8, 12))


DRAW = {
    "pc": _pc, "home": _home, "pulse": _pulse, "processes": _processes, "bolt": _bolt, "sliders": _sliders,
    "broom": _broom, "fan": _fan, "gauge": _gauge, "drivers": _drivers, "board": _board, "gear": _gear, "book": _book,
    "steps": _steps, "heart": _heart, "search": _search, "right": _right, "down": _down, "back": _back,
    "bars": _bars, "flask": _flask, "compass": _compass, "thermo": _thermo, "ram": _ram, "moon": _moon,
    "plug": _plug, "stack": _stack, "shield": _shield, "receipt": _receipt, "up": _up, "clock": _clock, "bell": _bell,
    "download": _download, "globe": _globe, "trash": _trash, "gpu": _gpu, "disk": _disk, "change": _change,
    "expand": _expand, "shrink": _shrink, "dock": _dock, "undock": _undock, "rec": _rec, "stop": _stop, "send": _send,
    "chat": _chat, "user": _user, "grid": _grid, "mark": _mark, "pad": _pad, "bench": _bench,
}


def rgb(c: str) -> tuple:
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def draw(name: str, size: int, color: str, tone: float = TONE, stroke: float = STROKE):
    """The icon as a transparent PIL image."""
    from PIL import Image, ImageChops
    p = _Pen(size, color, stroke)
    DRAW[name](p)
    soft = p.fl.point(lambda v: int(v * tone))
    alpha = ImageChops.lighter(soft, p.im).resize((size, size), Image.LANCZOS)
    im = Image.new("RGBA", (size, size), rgb(color) + (0,))
    im.putalpha(alpha)
    return im


def glow(name: str, size: int, accent: str, hot: bool = False, stroke: float = 1.6):
    """The icon standing on its own, flat, in its own light (2026-12-19).

    One clean contour, a breath of colour inside and a soft halo around it.
    size is the whole picture, with room for the halo.
    """
    from PIL import Image, ImageChops, ImageFilter
    face = int(size * 0.74)
    p = _Pen(face, accent, stroke)
    DRAW[name](p)
    big = size * SS
    at = (big - p.im.width) // 2
    line, inside = (Image.new("L", (big, big), 0) for _ in range(2))
    line.paste(p.im, (at, at))
    inside.paste(p.fl, (at, at))
    c = rgb(accent)
    mix = lambda a, b, t: tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
    out = Image.new("RGBA", (big, big), c + (0,))

    def lay(mask, color, power=1.0):
        out.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", (big, big), color).split(), mask.point(lambda v: min(255, int(v * power))))))

    whole = ImageChops.lighter(line, inside)
    lay(whole.filter(ImageFilter.GaussianBlur(size * 0.10 * SS)), c, 0.62 if hot else 0.42)       # the halo
    lay(line.filter(ImageFilter.GaussianBlur(size * 0.028 * SS)), c, 1.0 if hot else 0.75)         # the light of the line
    lay(inside, c, 0.26 if hot else 0.17)
    lay(line, mix(c, (255, 255, 255), 0.66 if hot else 0.46))
    return out.resize((size, size), Image.LANCZOS)


def hck_mark(size: int, hot: bool = False):
    """The mark of HCK_Labs from pcworkman.dev (docs/favicon.svg), without its ground."""
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
    big = size * 8
    k = big / 48 * 0.94
    off = (big - 48 * k) / 2
    P = lambda x, y: (off + x * k, off + y * k)

    def curve(a, b, c, d, n=24):
        return [P(*(sum(w * v[i] for w, v in zip(((1 - t) ** 3, 3 * t * (1 - t) ** 2, 3 * t * t * (1 - t), t ** 3), (a, b, c, d)))
                    for i in (0, 1))) for t in (q / n for q in range(n + 1))]

    red = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(red)
    for y in (1, 37.5):
        d.polygon(curve((1.5, y + 9.5), (7, y + 4.56), (9, y), (17, y)) + curve((46.5, y), (41, y + 4.56), (39, y + 9.5), (31, y + 9.5)), fill=255)
    tint = Image.new("RGB", (64, 64))
    for y in range(64):
        for x in range(64):
            t = ((63 - x) + y) / 126
            a, b, u = ((255, 104, 108), (236, 32, 48), t * 2) if t < 0.5 else ((236, 32, 48), (158, 18, 34), t * 2 - 1)
            tint.putpixel((x, y), tuple(int(a[i] + (b[i] - a[i]) * u) for i in range(3)))
    tint = tint.resize((big, big), Image.BILINEAR)
    cyan = Image.new("L", (big, big), 0)
    d = ImageDraw.Draw(cyan)
    w = int(4.7 * k)
    for pts in ([(5.7, 13.5), (5.7, 34.5)], [(12.6, 13.5), (12.6, 34.5)], [(5.7, 24), (12.6, 24)],
                [(29, 15.8), (22.6, 15.8), (20.7, 17.7), (20.7, 30.3), (22.6, 32.2), (29, 32.2)],
                [(35, 13.5), (35, 34.5)], [(44, 14.1), (37.2, 24), (44, 33.9)], [(35, 24), (38, 24)]):
        d.line([P(*p) for p in pts], fill=255, width=w, joint="curve")
    out = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    halo = lambda m, c, r, p: out.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", (big, big), c).split(), m.filter(ImageFilter.GaussianBlur(size * r * 8)).point(lambda v: int(v * p)))))
    halo(red, (236, 32, 48), 0.05, 0.75 if hot else 0.45)
    halo(cyan, (47, 230, 240), 0.04, 0.55 if hot else 0.3)
    out.alpha_composite(Image.merge("RGBA", (*tint.split(), red)))
    out.alpha_composite(Image.merge("RGBA", (*Image.new("RGB", (big, big), (47, 230, 240)).split(), ImageChops.subtract(cyan, red))))
    return out.resize((size, size), Image.LANCZOS)


def root_cache(master) -> dict:
    """Images of one window, gone together with it."""
    root = master.winfo_toplevel()._root()
    cache = getattr(root, "_pcw_app_icons", None)
    if cache is None:
        cache = root._pcw_app_icons = {}
    return cache


def photo(master, key, make):
    """make() -> PIL image, drawn once per window and key. None without PIL."""
    try:
        cache = root_cache(master)
    except Exception:
        return None
    if key not in cache:
        try:
            from PIL import ImageTk
            cache[key] = ImageTk.PhotoImage(make(), master=master)
        except Exception:
            cache[key] = None
    return cache[key]


SHEEN = ((0.0, "#ffffff"), (0.30, "#f7c3cd"), (0.62, "#cf2a4f"), (1.0, "#8d1535"))


def sheen(name: str, size: int, master=None):
    """The chat's own look: white light at the top left going into burgundy."""
    if master is None or name not in DRAW:
        return None

    def make():
        from PIL import Image
        im = draw(name, size, "#ffffff", 0.34)
        box = im.getchannel("A").getbbox() or (0, 0, size, size)
        low, far = box[0] + box[1], max(1, box[2] + box[3] - 2 - box[0] - box[1])
        ink = Image.new("RGB", (size, size))
        for y in range(size):
            for x in range(size):
                t = max(0.0, min(1.0, (x + y - low) / far))
                for (a, ca), (b, cb) in zip(SHEEN, SHEEN[1:]):
                    if t <= b:
                        f, p, q = (t - a) / (b - a), rgb(ca), rgb(cb)
                        ink.putpixel((x, y), tuple(int(p[i] + (q[i] - p[i]) * f) for i in range(3)))
                        break
        ink.putalpha(im.getchannel("A"))
        return ink
    return photo(master, ("sheen", name, size), make)


def icon(name: str, size: int = 20, color: str = "#9ca3af", master=None, tone: float = TONE):
    if master is None or name not in DRAW:
        return None
    return photo(master, ("i", name, size, color, round(tone, 2)), lambda: draw(name, size, color, tone))


def save_preview(path: str, size: int = 20, zoom: int = 1, color: str = "#c4b5fd", bg: str = "#0d0f12") -> None:
    """All icons side by side, for looking at them."""
    from PIL import Image
    names, cols = list(DRAW), 10
    cell = size * zoom + 16
    sheet = Image.new("RGBA", (cell * cols, cell * math.ceil(len(names) / cols)), bg)
    for i, n in enumerate(names):
        im = draw(n, size, color)
        im = im.resize((size * zoom, size * zoom), Image.NEAREST) if zoom > 1 else im
        sheet.paste(im, (cell * (i % cols) + 8, cell * (i // cols) + 8), im)
    sheet.save(path)
