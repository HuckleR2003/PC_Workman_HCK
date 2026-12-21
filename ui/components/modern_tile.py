# ui/components/modern_tile.py
"""The 2.0.0 card look (2026-12-07), shared by the My PC tiles.

Before 2.0.0 every big tile in My PC was a full-width colour gradient
(bordeaux to yellow to purple, amber to red, red to purple). Next to the
calm DeepMonitor, TURBO and Driver Center pages they looked loud and older
than the rest. A 2.0.0 tile is a dark card: 1 px border, a 3 px accent bar on
the left, the icon in a soft tinted square, white title, muted subtitle and a
tinted chip on the right. Hover lifts the card and colours the border.

Everything is drawn on one Canvas, so the callers keep their own sizes and
click zones.
"""
from __future__ import annotations

CARD_BG = "#121722"
CARD_BG_HOVER = "#182031"
CARD_BORDER = "#232b3a"
TEXT = "#f1f5f9"
SUB = "#94a3b8"


def _rgb(c: str):
    c = c.lstrip("#")
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def mix(a: str, b: str, t: float) -> str:
    """Colour between a (t=0) and b (t=1)."""
    ra, rb = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(int(ra[i] + (rb[i] - ra[i]) * t) for i in range(3))


def rgb_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(int(v) for v in rgb)


def draw_card(canvas, x0: int, y0: int, x1: int, y1: int, accent: str,
              hover: bool = False, tag: str = "card") -> None:
    """Background, border and accent bar of one card (or one pane)."""
    bg = CARD_BG_HOVER if hover else CARD_BG
    border = mix(CARD_BORDER, accent, 0.55) if hover else CARD_BORDER
    canvas.create_rectangle(x0, y0, x1 - 1, y1 - 1, fill=bg, outline=border, tags=tag)
    canvas.create_rectangle(x0, y0, x0 + 3, y1 - 1, fill=accent, outline="", tags=tag)
    # a faint wash of the accent from the left, so cards are told apart at a glance
    wash_w = max(40, (x1 - x0) // 3)
    steps = 12
    for i in range(steps):
        t = i / steps
        col = mix(bg, accent, 0.10 * (1 - t))
        xa = x0 + 4 + int(wash_w * t)
        xb = x0 + 4 + int(wash_w * (t + 1 / steps)) + 1
        canvas.create_rectangle(xa, y0 + 1, xb, y1 - 2, fill=col, outline="", tags=tag)


def draw_icon(canvas, cx: int, cy: int, text: str, accent: str, font,
              size: int = 26, tag: str = "card") -> None:
    """Icon glyph on a soft round glow (a hard tinted square until the
    second 2.0.0 pass: Marcin found the squares too visible)."""
    h = size // 2
    # three rings fading out from the centre: a glow, not a shape
    for r, t in ((h, 0.05), (h - 3, 0.09), (h - 6, 0.13)):
        if r > 2:
            canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                               fill=mix(CARD_BG, accent, t), outline="", tags=tag)
    canvas.create_text(cx, cy, text=text, font=font, fill=mix(accent, "#ffffff", 0.35), tags=tag)


def draw_chip(canvas, x_right: int, cy: int, text: str, accent: str, font,
              tag: str = "card") -> int:
    """Tinted chip anchored at its right edge. Returns its left x."""
    import tkinter.font as tkf
    w = tkf.Font(font=font).measure(text) + 16
    x0 = x_right - w
    canvas.create_rectangle(x0, cy - 9, x_right, cy + 9,
                            fill=mix(CARD_BG, accent, 0.25), outline=mix(CARD_BG, accent, 0.6), tags=tag)
    canvas.create_text(x0 + w // 2, cy, text=text, font=font, fill=mix(accent, "#ffffff", 0.55), tags=tag)
    return x0


# ── Vivid cards (second 2.0.0 pass, 2026-12-07) ─────────────────────────────
# Marcin: My PC keeps its strong colours and gradients. The 2.0.0 polish is in
# the finish: a smoother gradient, a light top edge and a shaded bottom edge,
# a soft white glow behind the icon and dark glass chips, not in grey cards.

def grad_at(stops, t: float) -> str:
    """Colour at t (0..1) along a list of hex stops."""
    if len(stops) == 1:
        return stops[0]
    t = min(1.0, max(0.0, t))
    seg = t * (len(stops) - 1)
    i = min(int(seg), len(stops) - 2)
    return mix(stops[i], stops[i + 1], seg - i)


def brighten(c: str, k: float) -> str:
    r, g, b = _rgb(c)
    return "#%02x%02x%02x" % tuple(min(255, int(v * k)) for v in (r, g, b))


def draw_gradient_card(canvas, x0: int, y0: int, x1: int, y1: int, stops,
                       hover: bool = False, tag: str = "card") -> None:
    k = 1.14 if hover else 1.0
    w = max(1, x1 - x0)
    for x in range(x0, x1, 2):
        col = brighten(grad_at(stops, (x - x0) / w), k)
        canvas.create_rectangle(x, y0, x + 2, y1, fill=col, outline="", tags=tag)
    # light top edge and a shaded bottom: depth without a border
    for x in range(x0, x1, 8):
        base = brighten(grad_at(stops, (x - x0) / w), k)
        canvas.create_rectangle(x, y0, x + 8, y0 + 1, fill=mix(base, "#ffffff", 0.35),
                                outline="", tags=tag)
        canvas.create_rectangle(x, y1 - 2, x + 8, y1, fill=mix(base, "#000000", 0.35),
                                outline="", tags=tag)


def draw_icon_glow(canvas, cx: int, cy: int, text: str, base: str, font,
                   size: int = 28, tag: str = "card") -> None:
    """White glyph on a soft white glow over a coloured background."""
    h = size // 2
    for r, t in ((h, 0.08), (h - 3, 0.14), (h - 6, 0.2)):
        if r > 2:
            canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                               fill=mix(base, "#ffffff", t), outline="", tags=tag)
    canvas.create_text(cx, cy, text=text, font=font, fill="#ffffff", tags=tag)


def draw_glass_chip(canvas, x_right: int, cy: int, text: str, base: str, font,
                    tint: str = None, tag: str = "card") -> int:
    """Dark glass chip on a coloured background; tint colours its edge."""
    import tkinter.font as tkf
    w = tkf.Font(font=font).measure(text) + 16
    x0 = x_right - w
    fill = mix(base, "#000000", 0.45)
    edge = mix(fill, tint, 0.8) if tint else mix(base, "#ffffff", 0.3)
    canvas.create_rectangle(x0, cy - 9, x_right, cy + 9, fill=fill, outline=edge, tags=tag)
    canvas.create_text(x0 + w // 2, cy, text=text, font=font, fill="#ffffff", tags=tag)
    return x0
