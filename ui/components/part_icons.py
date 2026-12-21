"""ui.components.part_icons - small symbolic icons for hardware parts
(2.0.0, 2026-12-06). Drawn with PIL at 4x and scaled down, so they stay
crisp at 18 px without shipping image files.

    icon(kind, size=18) -> ImageTk.PhotoImage | None
    kinds: cpu, gpu, board, ram, disk, power, fan, temp, star
"""
from __future__ import annotations



COLORS = {
    "cpu":   "#60a5fa",
    "gpu":   "#34d399",
    "board": "#a78bfa",
    "ram":   "#fbbf24",
    "disk":  "#f472b6",
    "power": "#facc15",
    "fan":   "#22d3ee",
    "temp":  "#f87171",
    "star":  "#f59e0b",
}


def _draw(kind: str, s: int, col: str):
    from PIL import Image, ImageDraw
    k = 4
    S = s * k
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w = max(2, S // 16)
    dark = "#0d1017"

    def R(x0, y0, x1, y1, **kw):
        d.rounded_rectangle([x0 * S, y0 * S, x1 * S, y1 * S], radius=S * 0.06, **kw)

    if kind == "cpu":
        R(.22, .22, .78, .78, outline=col, width=w)
        R(.36, .36, .64, .64, fill=col)
        for t in (.32, .5, .68):
            for (x0, y0, x1, y1) in ((t, .06, t, .2), (t, .8, t, .94), (.06, t, .2, t), (.8, t, .94, t)):
                d.line([x0 * S, y0 * S, x1 * S, y1 * S], fill=col, width=w)
    elif kind == "gpu":
        R(.06, .24, .94, .74, outline=col, width=w)
        d.ellipse([.18 * S, .32 * S, .52 * S, .66 * S], outline=col, width=w)
        d.ellipse([.31 * S, .45 * S, .39 * S, .53 * S], fill=col)
        for y in (.38, .49, .6):
            d.line([.6 * S, y * S, .84 * S, y * S], fill=col, width=w)
        d.line([.2 * S, .74 * S, .2 * S, .88 * S], fill=col, width=w)
        d.line([.36 * S, .74 * S, .36 * S, .88 * S], fill=col, width=w)
    elif kind == "board":
        R(.08, .08, .92, .92, outline=col, width=w)
        R(.18, .18, .46, .46, fill=col)
        for x in (.58, .7, .82):
            d.line([x * S, .18 * S, x * S, .5 * S], fill=col, width=w)
        d.line([.18 * S, .64 * S, .82 * S, .64 * S], fill=col, width=w)
        d.line([.18 * S, .78 * S, .6 * S, .78 * S], fill=col, width=w)
    elif kind == "ram":
        R(.06, .3, .94, .66, outline=col, width=w)
        for x in (.18, .34, .5, .66):
            R(x, .38, x + .1, .58, fill=col)
        for x in (.14, .26, .38, .5, .62, .74, .86):
            d.line([x * S, .66 * S, x * S, .78 * S], fill=col, width=w)
    elif kind == "disk":
        R(.12, .14, .88, .86, outline=col, width=w)
        d.ellipse([.3 * S, .26 * S, .7 * S, .66 * S], outline=col, width=w)
        d.ellipse([.46 * S, .42 * S, .54 * S, .5 * S], fill=col)
        d.line([.5 * S, .46 * S, .74 * S, .76 * S], fill=col, width=w)
    elif kind == "power":
        d.polygon([(.56 * S, .06 * S), (.22 * S, .56 * S), (.46 * S, .56 * S),
                   (.4 * S, .94 * S), (.78 * S, .4 * S), (.54 * S, .4 * S)], fill=col)
    elif kind == "fan":
        d.ellipse([.08 * S, .08 * S, .92 * S, .92 * S], outline=col, width=w)
        for a in (0, 120, 240):
            d.pieslice([.2 * S, .2 * S, .8 * S, .8 * S], a, a + 55, fill=col)
        d.ellipse([.42 * S, .42 * S, .58 * S, .58 * S], fill=dark)
    elif kind == "temp":
        R(.4, .06, .6, .66, outline=col, width=w)
        d.ellipse([.28 * S, .58 * S, .72 * S, .96 * S], fill=col)
        d.line([.5 * S, .3 * S, .5 * S, .66 * S], fill=col, width=w * 2)
    elif kind == "star":
        import math
        pts = []
        for i in range(10):
            r = .46 if i % 2 == 0 else .19
            a = math.radians(-90 + i * 36)
            pts.append(((.5 + r * math.cos(a)) * S, (.54 + r * math.sin(a)) * S))
        d.polygon(pts, fill=col)
    return im.resize((s, s), Image.LANCZOS)


def icon(kind: str, size: int = 18, master=None):
    """A Tk image for the part, or None when PIL is missing.

    Cached on the window's root, not in this module: a Tk image keeps its
    interpreter alive, so a module-level cache outlived closed windows and
    their interpreters could be freed later from another thread
    ("Tcl_AsyncDelete: async handler deleted by the wrong thread")."""
    root = None
    try:
        root = master.winfo_toplevel()._root() if master is not None else None
    except Exception:
        root = None
    cache = getattr(root, "_pcw_part_icons", None) if root is not None else None
    if cache is None:
        cache = {}
        if root is not None:
            try:
                root._pcw_part_icons = cache
            except Exception:
                pass
    key = (kind, size)
    if key in cache:
        return cache[key]
    try:
        from PIL import ImageTk
        img = ImageTk.PhotoImage(_draw(kind, size, COLORS.get(kind, "#9ca3af")), master=master)
    except Exception:
        img = None
    if root is not None:
        cache[key] = img
    return img


def save_preview(path: str, size: int = 48) -> None:
    """All icons side by side, for checking how they look."""
    from PIL import Image
    kinds = list(COLORS)
    sheet = Image.new("RGBA", (size * len(kinds) + 8 * (len(kinds) + 1), size + 16), "#0d1017")
    for i, k in enumerate(kinds):
        sheet.paste(_draw(k, size, COLORS[k]), (8 + i * (size + 8), 8), _draw(k, size, COLORS[k]))
    sheet.save(path)
