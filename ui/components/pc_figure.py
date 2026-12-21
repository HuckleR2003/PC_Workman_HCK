"""ui.components.pc_figure - a computer that fills up (2.0.0, 2026-12-19).

A monitor and a tower in black, grey and white, with a little depth. Inside the
contours it is dark; what PC Workman has learned about this PC fills it with
light from the bottom up. The number stands on the screen and changes its ink
where the light reaches it.
"""
from __future__ import annotations

from functools import lru_cache

SS = 4
W, H = 168, 116                 # the drawing's own units
INK = "#eef2f8"
SCREEN = (9, 12, 116, 77)       # the front of the screen
TOWER = (128, 22, 152, 102)


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def _draw(full: bool, size):
    """The whole figure, empty or full of light."""
    from PIL import Image, ImageDraw
    w, h = size
    k = w * SS / W
    im = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    face, side, top, deep = (("#e4e9f1", "#8d98aa", "#f8fafc", "#c3ccd9") if full else ("#161b26", "#0a0d14", "#222a38", "#0e121a"))
    edge, thin = ("#ffffff", "#5c6779") if full else ("#c9d2df", "#4a566b")

    def poly(pts, fill, line=edge, wide=1.5):
        p = [(x * k, y * k) for x, y in pts]
        d.polygon(p, fill=_rgb(fill) + (255,))
        d.line(p + [p[0]], fill=_rgb(line) + (255,), width=max(1, int(wide * k)), joint="curve")
        for x, y in p:
            r = wide * k / 2
            d.ellipse([x - r, y - r, x + r, y + r], fill=_rgb(line) + (255,))

    def box(b, r, fill, line=edge, wide=1.5):
        d.rounded_rectangle([v * k for v in b], r * k, fill=_rgb(fill) + (255,), outline=_rgb(line) + (255,) if line else None,
                            width=max(1, int(wide * k)))

    def solid(b, dx, dy):
        """The depth: a top and a right side behind the front."""
        x0, y0, x1, y1 = b
        poly([(x0, y0), (x0 + dx, y0 - dy), (x1 + dx, y0 - dy), (x1, y0)], top)
        poly([(x1, y0), (x1 + dx, y0 - dy), (x1 + dx, y1 - dy), (x1, y1)], side)

    # the foot and the neck
    poly([(34, 101), (44, 92), (92, 92), (84, 101)], top)
    poly([(34, 101), (84, 101), (84, 105), (34, 105)], face)
    poly([(84, 101), (92, 92), (92, 96), (84, 105)], side)
    poly([(56, 76), (70, 76), (70, 96), (56, 96)], deep)
    # the monitor
    x0, y0, x1, y1 = SCREEN
    solid(SCREEN, 6, 6)
    box(SCREEN, 2.5, face)
    box((x0 + 4, y0 + 4, x1 - 4, y1 - 4), 1.5, deep if not full else "#f4f7fb", thin, 0.8)
    # the tower
    tx0, ty0, tx1, ty1 = TOWER
    solid(TOWER, 9, 8)
    box(TOWER, 2, face)
    for y in (ty0 + 7, ty0 + 13):
        d.line([(tx0 + 5) * k, y * k, (tx1 - 5) * k, y * k], fill=_rgb(thin) + (255,), width=max(1, int(1.6 * k)))
    d.ellipse([(tx0 + 8.5) * k, (ty0 + 21) * k, (tx1 - 8.5) * k, (ty0 + 28) * k], outline=_rgb(thin) + (255,), width=max(1, int(1.5 * k)))
    for n in range(6):
        y = ty1 - 8 - 4.6 * n
        d.line([(tx0 + 6) * k, y * k, (tx1 - 6) * k, y * k], fill=_rgb(thin) + (255,), width=max(1, int(1.1 * k)))
    return im


def _font(px: int, bold: bool):
    from PIL import ImageFont

    from utils.fonts import _INTER_FILE
    for name in (_INTER_FILE, "segoeuib.ttf" if bold else "segoeui.ttf"):
        try:
            f = ImageFont.truetype(name, px)
            if name == _INTER_FILE:
                f.set_variation_by_axes([32, 800 if bold else 600])
            return f
        except Exception:
            continue
    return ImageFont.load_default(px)


@lru_cache(maxsize=4)
def _pair(size):
    return _draw(False, size), _draw(True, size)


def picture(share: float, number: str, word: str, width: int = W):
    """share 0..1: how full. A transparent PIL image, width x width*H/W."""
    from PIL import Image, ImageChops, ImageDraw
    size = (width, round(width * H / W))
    empty, full = _pair(size)
    big, k = empty.size, width * SS / W
    low, high = 106 * k, 5 * k                     # the foot and the top edge
    at = int(low - (low - high) * max(0.0, min(1.0, share)))
    lit = Image.new("L", big, 0)
    if share > 0:
        ImageDraw.Draw(lit).rectangle([0, at, big[0], big[1]], fill=255)
    out = Image.composite(full, empty, lit)
    # the level itself: a thin bright line, inside the contours only
    if 0 < share < 1:
        line = Image.new("L", big, 0)
        ImageDraw.Draw(line).rectangle([0, at - int(1.1 * k), big[0], at], fill=230)
        out.paste((255, 255, 255, 255), (0, 0), ImageChops.multiply(line, out.getchannel("A")))
    x = (SCREEN[0] + SCREEN[2]) / 2 * k
    words = Image.new("L", big, 0)
    d = ImageDraw.Draw(words)
    d.text((x, 39 * k), number, font=_font(int((31 if len(number) < 4 else 25) * k), True), fill=255, anchor="mm")
    d.text((x, 62 * k), word, font=_font(int(10.5 * k), False), fill=255, anchor="mm")
    ink = Image.composite(Image.new("RGB", big, _rgb("#0b0f17")), Image.new("RGB", big, _rgb(INK)), lit)
    out = Image.composite(ink.convert("RGBA"), out, words)
    return out.resize(size, Image.LANCZOS)
