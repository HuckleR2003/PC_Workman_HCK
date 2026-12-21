"""ui.components.soft_tile - buttons with a little depth (2.0.0, 2026-12-18).

Marcin: the Dashboard buttons in a light 2.5D. A tile is a rounded plate with a
visible lower edge, so it stands a few pixels above the page: it rises under the
pointer and goes down when pressed. The icon sits on a small raised key in the
colour of its page. Everything is painted by PIL (anti-aliased, no files) and
kept with the window; a hover swaps one picture, nothing is laid out again.

    SoftTile(parent, "My PC", "Centre", "pc", "#3b82f6", command=...)
    plate(w, h, accent, state) / key(size, accent, icon) / pill(w, h, fill)
"""
from __future__ import annotations

import tkinter as tk

from ui.components import app_icons as _ic
from ui.components.modern_tile import mix
from utils.fonts import HDR as _HDR, UI as _BODY

SS = 3
DEPTH = 4                   # px of the lower edge, at rest
TOP, LOW = "#1b2333", "#101622"
TEXT, SUB = "#f1f5f9", "#9aa8bd"


def _rgba(c: str, a: float = 1.0) -> tuple:
    return _ic.rgb(c) + (int(255 * a),)


def _vertical(w, h, a, b):
    """A vertical gradient a -> b."""
    from PIL import Image
    top, low = _ic.rgb(a), _ic.rgb(b)
    strip = Image.new("RGB", (1, h))
    for y in range(h):
        t = y / max(1, h - 1)
        strip.putpixel((0, y), tuple(int(top[i] + (low[i] - top[i]) * t) for i in range(3)))
    return strip.resize((w, h))


def _mask(w, h, box, r):
    from PIL import Image, ImageDraw
    m = Image.new("L", (w * SS, h * SS), 0)
    ImageDraw.Draw(m).rounded_rectangle([v * SS for v in box[:2]] + [v * SS - 1 for v in box[2:]], radius=r * SS, fill=255)
    return m.resize((w, h), Image.LANCZOS)


def lift(state: str) -> int:
    """How far below its resting place the plate is drawn."""
    return {"rest": 1, "hover": 0, "press": DEPTH - 1}[state]


def plate(w: int, h: int, accent: str, state: str = "rest", r: int = 10, strength: float = 1.0):
    """The tile without its content. w x h includes the lower edge."""
    from PIL import Image, ImageChops, ImageDraw
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    y = lift(state)
    body = h - DEPTH
    hot = state != "rest"
    # the side of the plate: what makes it stand above the page
    side = Image.new("RGBA", (w, h), _rgba(mix("#070a10", accent, (0.5 if hot else 0.3) * strength)))
    im.paste(side, (0, 0), _mask(w, h, (0, y + 2, w, h), r))
    # the plate
    face = _vertical(w, h, mix(TOP, accent, (0.24 if hot else 0.12) * strength), mix(LOW, accent, (0.12 if hot else 0.04) * strength))
    m = _mask(w, h, (0, y, w, y + body), r)
    # colour comes from the icon's side and fades out
    glow = Image.linear_gradient("L").rotate(-90).resize((w, h)).point(lambda v: int(max(0, v - 90) * (0.30 if hot else 0.20) * strength))
    face = Image.composite(Image.new("RGB", (w, h), _ic.rgb(accent)), face, glow)
    im.paste(face.convert("RGBA"), (0, 0), m)
    # one pixel of light on the upper edge, a quiet line round the rest
    inner = _mask(w, h, (1, y + 1, w - 1, y + body - 1), r - 1)
    ring = ImageChops.subtract(m, inner)
    line = Image.new("RGBA", (w, h), _rgba(mix("#2b3548", accent, (0.65 if hot else 0.22) * strength)))
    im.paste(line, (0, 0), ring)
    shine = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shine).rectangle([0, y, w, y], fill=110 if hot else 70)
    im.paste(Image.new("RGBA", (w, h), (255, 255, 255, 255)), (0, 0), ImageChops.multiply(ring, shine))
    return im


def key(size: int, accent: str, name: str = None, quiet: bool = False):
    """The raised key with the icon on it."""
    from PIL import Image, ImageChops, ImageDraw
    r, d = size * 0.28, 2
    im = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    a = mix(accent, "#1b2333", 0.62) if quiet else accent
    im.paste(Image.new("RGBA", (size, size), _rgba(mix(a, "#000000", 0.55))), (0, 0), _mask(size, size, (0, d, size, size), r))
    m = _mask(size, size, (0, 0, size, size - d), r)
    im.paste(_vertical(size, size, mix(a, "#ffffff", 0.16), mix(a, "#000000", 0.26)).convert("RGBA"), (0, 0), m)
    shine = Image.new("L", (size, size), 0)
    ImageDraw.Draw(shine).rectangle([0, 0, size, 0], fill=120)
    im.paste(Image.new("RGBA", (size, size), (255, 255, 255, 255)), (0, 0), ImageChops.multiply(m, shine))
    if name:
        g = int(size * 0.62)
        ic = _ic.draw(name, g, mix(accent, "#ffffff", 0.55) if quiet else "#ffffff", tone=0.22)
        im.alpha_composite(ic, ((size - g) // 2, (size - d - g) // 2))
    return im


def pill(w: int, h: int, fill: str, edge: str = None, r: int = 8, to: str = None):
    """A flat rounded ground; `to` is the colour of its left end."""
    from PIL import Image, ImageChops
    m = _mask(w, h, (0, 0, w, h), r)
    face = _vertical(h, w, to, fill).rotate(90, expand=True).resize((w, h)) if to else Image.new("RGB", (w, h), _ic.rgb(fill))
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im.paste(face.convert("RGBA"), (0, 0), m)
    if edge:
        ring = ImageChops.subtract(m, _mask(w, h, (1, 1, w - 1, h - 1), r - 1))
        im.paste(Image.new("RGBA", (w, h), _rgba(edge)), (0, 0), ring)
    return im


def line_h(widget, font) -> int:
    """Height of one line of *font* on this screen. On a 1440p or 4K screen
    letters grow and fixed offsets made two lines run into each other (2026-12-21)."""
    import tkinter.font as tkfont
    try:
        return int(tkfont.Font(root=widget, font=font).metrics("linespace"))
    except Exception:
        return 0


class SoftTile(tk.Canvas):
    """One button: key with an icon, a title, one quiet line under it."""

    def __init__(self, parent, title: str, sub: str, icon: str, accent: str, command=None, height: int = 58,
                 bg: str = None, key_size: int = 34):
        super().__init__(parent, height=height, bg=bg or parent.cget("bg"), highlightthickness=0, cursor="hand2",
                         takefocus=0)
        self.title, self.sub, self.icon, self.accent = title, sub, icon, accent
        self.command, self.state_, self.ks = command, "rest", key_size
        self.bind("<Configure>", lambda e=None: self._draw(force=True))
        self.bind("<Enter>", lambda e=None: self._to("hover"))
        self.bind("<Leave>", lambda e=None: self._to("rest"))
        self.bind("<ButtonPress-1>", lambda e=None: self._to("press"))
        self.bind("<ButtonRelease-1>", self._release)

    def _to(self, state):
        if state != self.state_:
            self.state_ = state
            self._draw()

    def _release(self, e=None):
        inside = e is None or (0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height())
        self._to("hover" if inside else "rest")
        if inside and self.command is not None:
            self.command()

    def _draw(self, force=False):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20 or h < 20:
            return
        self.delete("all")
        st, y = self.state_, lift(self.state_)
        ground = _ic.photo(self, ("plate", w, h, self.accent, st), lambda: plate(w, h, self.accent, st))
        if ground is not None:
            self.create_image(0, 0, image=ground, anchor="nw")
        mid = y + (h - DEPTH) // 2
        k = _ic.photo(self, ("key", self.ks, self.accent, self.icon), lambda: key(self.ks, self.accent, self.icon))
        if k is not None:
            self.create_image(10, mid + 1, image=k, anchor="w")
        x, room = 10 + self.ks + 11, w - (10 + self.ks + 11) - 8
        t = self.create_text(x, mid, text=self.title, font=(_HDR, 11, "bold"), fill=TEXT, anchor="w")
        if self.sub:
            s = self.create_text(x, mid + 1, text=self.sub, font=(_BODY, 8), fill="#c9d4e3" if st != "rest" else SUB,
                                 anchor="nw")
            self._fit(s, self.sub, room)
            self.itemconfigure(t, anchor="sw")
            self.coords(t, x, mid + 3)
            self.coords(s, x, mid + 4)
        self._fit(t, self.title, room)

    def _fit(self, item, text, room):
        """Whole letters only: a line too long for the tile ends with dots."""
        b = self.bbox(item)
        while b and b[2] - b[0] > room and len(text) > 2:
            text = text[:-1].rstrip()
            self.itemconfigure(item, text=text + "…")
            b = self.bbox(item)


CRIMSON, CRIMSON_HOT, BORDEAUX = "#c0182a", "#f0344c", "#6b0a1a"


def corner_plate(w: int, h: int, accent: str, state: str = "rest", strong: bool = False):
    """Dark navy with the accent on the left and two red corners at the bottom,
    |_ and _| : the look of the Dashboard since 1.6, painted with PIL."""
    from PIL import Image, ImageDraw
    hot = state != "rest"
    a, b = ("#080b18", "#101626") if not hot else (mix("#080b18", accent, 0.20), mix("#101626", accent, 0.30))
    if strong:                          # the large places of My PC keep the strong colours of 1.x
        a, b = mix(a, accent, 0.34 if not hot else 0.40), mix(b, accent, 0.08)
    if state == "press":
        a, b = mix(a, "#000000", 0.35), mix(b, "#000000", 0.35)
    im = _vertical(h, w, b, a).rotate(-90, expand=True).resize((w, h)).convert("RGB")
    d = ImageDraw.Draw(im)
    # light around the icon and at the right end, in the colour of the page
    for x0, span, power in ((3, 84, 0.20 if not hot else 0.30), (w, 26, 0.16 if not hot else 0.26)):
        for i in range(span):
            x = x0 + i if x0 < w // 2 else w - 1 - i
            if 0 <= x < w:
                t = power * (1 - i / span) ** 2
                for y in range(0, h, h):
                    base = im.getpixel((x, 0))
                    d.line([x, 0, x, h], fill=tuple(int(base[k] + (_ic.rgb(accent)[k] - base[k]) * t) for k in range(3)))
    d.rectangle([0, 0, 2, h], fill=_ic.rgb(accent))
    d.line([3, 0, w, 0], fill=_ic.rgb(mix("#1a2234", accent, 0.10 if not hot else 0.45)))
    x0 = int(w * 0.45)
    for x in range(x0, w):                                  # the red line grows to the right
        t = (x - x0) / max(1, w - x0)
        d.point((x, h - 1), fill=_ic.rgb(mix(mix(a, BORDEAUX, 0.4), CRIMSON_HOT if hot else CRIMSON, t)))
    arm, bw = 12 if not hot else 15, 2
    red = _ic.rgb(CRIMSON_HOT if hot else CRIMSON)
    left = _ic.rgb(CRIMSON_HOT if hot else mix(CRIMSON, BORDEAUX, 0.35))
    d.rectangle([7, h - 4 - arm, 7 + bw - 1, h - 4], fill=left)
    d.rectangle([7, h - 4 - bw + 1, 7 + arm, h - 4], fill=left)
    d.rectangle([w - 5 - bw + 1, h - 4 - arm, w - 5, h - 4], fill=red)
    d.rectangle([w - 5 - arm, h - 4 - bw + 1, w - 5, h - 4], fill=red)
    return im


class CornerTile(SoftTile):
    """A Dashboard button: red corners, and the icon standing on its own."""

    ICON, strong = 48, False

    def _draw(self, force=False):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 40 or h < 20:
            return
        self.delete("all")
        st, hot = self.state_, self.state_ != "rest"
        ground = _ic.photo(self, ("corner", w, h, self.accent, st, self.strong), lambda: corner_plate(w, h, self.accent, st, self.strong))
        if ground is not None:
            self.create_image(0, 0, image=ground, anchor="nw")
        up = {"rest": 0, "hover": -2, "press": 1}[st]       # the icon rises, the button stays
        k = _ic.photo(self, ("glow", self.ICON, self.accent, self.icon, hot), lambda: _ic.glow(self.icon, self.ICON, self.accent, hot))
        if k is not None:
            self.create_image(9, h // 2 + up, image=k, anchor="w")
        x = 9 + self.ICON + 4
        room = w - x - 8
        t = self.create_text(x, h // 2, text=self.title.upper(), font=(_HDR, 10, "bold"), fill="#ffffff", anchor="w")
        if self.sub:
            s = self.create_text(x, h // 2 + 4, text=self.sub, font=(_BODY, 8), fill="#c9d4e3" if hot else "#8f9cb3", anchor="nw")
            self._fit(s, self.sub, room)
            self.itemconfigure(t, anchor="sw")
            self.coords(t, x, h // 2 + 3)
        self._fit(t, self.title.upper(), room)


class PillButton(tk.Canvas):
    """A small button of a tile: rounded, one word or two. set() changes its
    words and colour, ground() follows the tile under it."""

    def __init__(self, parent, text: str, fill: str, hot: str, command=None, height: int = 26,
                 r: int = None, fg: str = "#ffffff", font=None, pad: int = 26):
        super().__init__(parent, height=height, width=40, bg=parent.cget("bg"), highlightthickness=0, cursor="hand2",
                         takefocus=0)
        from tkinter import font as _tkf
        self._font = _tkf.Font(root=self, font=font or (_HDR, 9, "bold"))
        self._r, self._fg, self._pad = r or height // 2, fg, pad
        self.text, self.fill, self.hot, self.command, self.over, self._h = text, fill, hot, command, False, height
        self.bind("<Enter>", lambda e=None: self._to(True))
        self.bind("<Leave>", lambda e=None: self._to(False))
        self.bind("<ButtonRelease-1>", self._release)
        self._draw()

    def set(self, text: str, fill: str = None):
        self.text, self.fill = text, fill or self.fill
        self._draw()

    def configure(self, cnf=None, **kw):
        """text and font work as on a label, for code that treats it as one."""
        again = False
        if "font" in kw:
            from tkinter import font as _tkf
            self._font, again = _tkf.Font(root=self, font=kw.pop("font")), True
        if "text" in kw:
            self.text, again = kw.pop("text"), True
        res = super().configure(cnf, **kw) if cnf or kw or not again else None
        if again:
            self._draw()
        return res
    config = configure

    def cget(self, key):
        return self.text if key == "text" else super().cget(key)

    def ground(self, bg: str):
        self.configure(bg=bg)

    def _to(self, over):
        self.over = over
        self._draw()

    def _release(self, e=None):
        inside = e is None or (0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height())
        if inside and self.command is not None:
            self.command()

    def _draw(self):
        w, h = self._font.measure(self.text) + self._pad, self._h
        fill = mix(self.fill, self.hot, 0.45) if self.over else self.fill
        edge = mix(fill, "#ffffff", 0.22)
        self.configure(width=w)
        self.delete("all")
        img = _ic.photo(self, ("pill", w, h, fill, edge, self._r), lambda: pill(w, h, fill, edge, r=self._r))
        if img is not None:
            self.create_image(0, 0, image=img, anchor="nw")
        self.create_text(w // 2, h // 2, text=self.text, font=self._font,
                         fill="#ffffff" if self.over else self._fg)


class Plate(tk.Canvas):
    """A plate other widgets are placed on (the TURBO and Optimization cards).
    `inside` is the frame for them; its colour is FACE, the plate's own."""

    FACE, FACE_HOT = "#141b28", "#1a2334"

    def __init__(self, parent, accent: str, bg: str = None, pad: int = 9, stretch: bool = False):
        super().__init__(parent, bg=bg or parent.cget("bg"), highlightthickness=0, cursor="hand2", height=10)
        self.accent, self.pad, self.hot, self.on = accent, pad, False, False
        self.stretch = stretch          # fill the height the row gives it
        self.inside = tk.Frame(self, bg=self.FACE)
        self._win = self.create_window(pad, 5, window=self.inside, anchor="nw")
        self.bind("<Configure>", lambda e=None: self._size())
        self.inside.bind("<Configure>", lambda e=None: self._size())

    def _size(self):
        w, need = self.winfo_width(), self.inside.winfo_reqheight() + 10 + DEPTH
        if int(float(self.cget("height"))) != need:
            self.configure(height=need)
        if w > 30:
            self.itemconfigure(self._win, width=w - 2 * self.pad,
                               height=max(self.winfo_height(), need) - 10 - DEPTH if self.stretch else 0)
            self.paint()

    def paint(self, hot: bool = None, on: bool = None):
        self.hot = self.hot if hot is None else hot
        self.on = self.on if on is None else on
        w, h = self.winfo_width(), max(self.winfo_height(), int(float(self.cget("height"))))
        if w < 30:
            return
        face = self.FACE_HOT if self.hot else self.FACE
        st, acc, on = ("hover" if self.hot else "rest"), self.accent, self.on
        img = _ic.photo(self, ("board", w, h, acc, st, on), lambda: _board(w, h, acc, face, self.hot or on))
        self.delete("ground")
        if img is not None:
            self.create_image(0, 0, image=img, anchor="nw", tags="ground")
            self.tag_lower("ground")


def _board(w, h, accent, face, lit):
    """Like plate(), with a flat face: labels with their own ground lie on it."""
    from PIL import Image, ImageChops, ImageDraw
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    im.paste(Image.new("RGBA", (w, h), _rgba(mix("#070a10", accent, 0.55 if lit else 0.3))), (0, 0), _mask(w, h, (0, 3, w, h), 11))
    m = _mask(w, h, (0, 1, w, h - DEPTH + 1), 11)
    im.paste(Image.new("RGBA", (w, h), _rgba(face)), (0, 0), m)
    ring = ImageChops.subtract(m, _mask(w, h, (1, 2, w - 1, h - DEPTH), 10))
    im.paste(Image.new("RGBA", (w, h), _rgba(mix("#2b3548", accent, 0.7 if lit else 0.2))), (0, 0), ring)
    shine = Image.new("L", (w, h), 0)
    ImageDraw.Draw(shine).rectangle([0, 1, w, 1], fill=80)
    im.paste(Image.new("RGBA", (w, h), (255, 255, 255, 255)), (0, 0), ImageChops.multiply(ring, shine))
    return im
