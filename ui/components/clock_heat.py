"""ui/components/clock_heat.py - the map of the clock (2.0.0, 2026-12-18).

Drawn from core/clock_map.py: the brighter a place, the longer the PC worked
there. Across: watts (graphics card) or load (processor); up: the clock. The
line is the usual clock, the dot is now with the last minute behind it. Point
at a column to read it.

    m = ClockHeat(parent, height=230)      m.cv.pack()
    m.show(view, accent, limit=130, top=2130)        m.live((x, y) or None)
"""
from __future__ import annotations

import math
import tkinter as tk

from ui.components import app_icons as _ic
from ui.components.modern_tile import mix
from utils.fonts import UI as _BODY

BG, GRID, MUTED, TEXT = "#0b1018", "#1a2333", "#7d8da5", "#dbe4f0"
L, R, T, B = 46, 14, 12, 26
TRAIL = 30


def _t(pl, en):
    from utils.i18n import get_lang
    return pl if get_lang() == "pl" else en


def ramp(accent: str) -> list:
    """256 colours of one hue: the ground, the part's colour, nearly white."""
    stops = ((0.0, BG), (0.10, mix(BG, accent, .22)), (0.55, accent), (0.85, mix(accent, "#ffffff", .55)), (1.0, "#fffbe8"))
    out = []
    for i in range(256):
        f = i / 255
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            if f <= b:
                out.append(_ic.rgb(mix(ca, cb, (f - a) / (b - a))))
                break
    return out


def picture(cells: dict, box: tuple, w: int, h: int, accent: str):
    """box = first and last column and row of the grid."""
    from PIL import Image, ImageFilter
    x0, x1, y0, y1 = box
    grid = Image.new("L", (x1 - x0 + 1, y1 - y0 + 1), 0)
    top = math.log1p(max(cells.values(), default=1.0))
    for (x, y), s in cells.items():
        if x0 <= x <= x1 and y0 <= y <= y1:
            grid.putpixel((x - x0, y1 - y), int(40 + 215 * math.log1p(s) / top))
    im = grid.resize((w, h), Image.BILINEAR).filter(ImageFilter.GaussianBlur(3))
    hi = im.getextrema()[1] or 1
    im = im.point(lambda v: min(255, int(v * 255 / hi)))
    lut = ramp(accent)
    return Image.merge("RGB", [im.point([c[i] for c in lut]) for i in range(3)])


def nice(span: float, want: int) -> float:
    raw = span / max(1, want)
    p = 10 ** math.floor(math.log10(raw))
    return next(m * p for m in (1, 2, 2.5, 5, 10) if raw <= m * p)


class ClockHeat:
    def __init__(self, parent, height: int = 230):
        self.cv = tk.Canvas(parent, height=height, bg=BG, highlightthickness=0)
        self.v, self.accent, self.limit, self.top, self.empty = None, "#10b981", None, None, ""
        self.trail, self.at, self._img, self._hover, self._curve = [], None, None, None, []
        self.cv.bind("<Configure>", lambda e=None: self.draw())
        self.cv.bind("<Motion>", self._motion)
        self.cv.bind("<Leave>", lambda e=None: self._point(None))

    def show(self, view: dict, accent: str, limit=None, top=None, empty: str = ""):
        if self.v is None or view["part"] != self.v["part"]:
            self.trail, self.at = [], None
        self.v, self.accent, self.limit, self.top, self.empty = view, accent, limit, top, empty
        self.draw()

    def live(self, at):
        self.at = at
        if at:
            self.trail = (self.trail + [at])[-TRAIL:]
        self._dots()

    # ── geometry ──────────────────────────────────────────────────────────────
    def _frame(self):
        v = self.v
        xs, ys = [c[0] for c in v["cells"]], [c[1] for c in v["cells"]]
        hi_y = max(ys) + 1
        if self.top and self.top / v["sy"] < hi_y * 1.25:
            hi_y = max(hi_y, int(self.top // v["sy"]) + 1)
        lo_y = min(ys)
        pad = max(2, int((hi_y - lo_y) * .08))
        hi_x = max(xs) + 1
        if v["part"] == "cpu":
            hi_x = 19
        elif self.limit:
            hi_x = max(hi_x, int(self.limit // v["sx"]) + 1)
        return 0 if v["part"] == "cpu" else max(0, min(xs) - 2), hi_x, max(0, lo_y - pad), hi_y + pad

    def _xy(self, x, y):
        x0, x1, y0, y1 = self.box
        w, h = self.cv.winfo_width() - L - R, self.cv.winfo_height() - T - B
        return (L + (x / self.v["sx"] - x0) / (x1 - x0 + 1) * w,
                T + h - (y / self.v["sy"] - y0) / (y1 - y0 + 1) * h)

    def draw(self):
        cv = self.cv
        W, H = cv.winfo_width(), cv.winfo_height()
        if W < 120 or H < 80:
            return
        cv.delete("all")
        self._curve = []
        if not self.v or not self.v["cells"]:
            cv.create_text(W / 2, H / 2, text=self.empty, font=(_BODY, 10), fill=MUTED, width=W - 80, justify="center")
            return
        self.box = self._frame()
        x0, x1, y0, y1 = self.box
        w, h = W - L - R, H - T - B
        try:
            from PIL import ImageTk
            self._img = ImageTk.PhotoImage(picture(self.v["cells"], self.box, w, h, self.accent), master=cv)
            cv.create_image(L, T, image=self._img, anchor="nw")
        except Exception:
            self._img = None
        sx, sy = self.v["sx"], self.v["sy"]
        unit = "W" if self.v["part"] == "gpu" else "%"
        s = nice((y1 - y0 + 1) * sy, 4)
        y = math.ceil(y0 * sy / s) * s
        while y <= (y1 + 1) * sy:
            py = self._xy(0, y)[1]
            cv.create_line(L, py, W - R, py, fill=GRID)
            cv.create_text(L - 6, py, text=f"{y:.0f}", anchor="e", font=(_BODY, 7), fill=MUTED)
            y += s
        cv.create_text(L + 6, T + 9, text="MHz", anchor="w", font=(_BODY, 7, "bold"), fill=MUTED)
        s = nice((x1 - x0 + 1) * sx, 7)
        x = math.ceil(x0 * sx / s) * s
        while x <= (x1 + 1) * sx:
            px = self._xy(x, 0)[0]
            cv.create_text(min(px, W - R - 14), H - B + 11, text=f"{x:.0f} {unit}", font=(_BODY, 7), fill=MUTED)
            x += s
        if self.limit:
            px = self._xy(self.limit, 0)[0]
            if L < px <= W - R + 1:
                cv.create_line(px, T, px, H - B, fill="#f59e0b", dash=(4, 3))
                cv.create_text(px - 6, H - B - 9, text=_t("limit mocy", "power limit"), anchor="e", font=(_BODY, 7, "bold"), fill="#fbbf24")
        if self.top:
            py = self._xy(0, self.top)[1]
            if T <= py < H - B:
                cv.create_line(L, py, W - R, py, fill="#64748b", dash=(2, 4))
                cv.create_text(W - R - 6, py - 7 if py > T + 14 else py + 8, text=_t("najwyższy zegar", "highest clock"), anchor="e", font=(_BODY, 7), fill="#94a3b8")
        from core.clock_map import curve
        self._curve = curve(self.v, 600.0 if self.v.get("coarse") else 20.0)
        # a step of the grid may end a little past the limit; the line does not
        pts = [self._xy(min(a, self.limit) if self.limit and a - self.limit < sx else a, b) for a, b in self._curve]
        if len(pts) >= 3:
            flat = [c for p in pts for c in p]
            cv.create_line(*flat, fill="#05070b", width=4, smooth=True)
            cv.create_line(*flat, fill="#ffffff", width=2, smooth=True)
        self._dots()
        self._point(self._hover)

    def _dots(self):
        cv = self.cv
        cv.delete("live")
        if not self.v or not self.v["cells"] or not hasattr(self, "box"):
            return
        W, H = cv.winfo_width(), cv.winfo_height()

        def put(x, y, r, col, edge=""):
            px, py = self._xy(x, y)
            px, py = min(max(px, L + 4), W - R - 4), min(max(py, T + 4), H - B - 4)
            cv.create_oval(px - r, py - r, px + r, py + r, fill=col, outline=edge, width=2 if edge else 0, tags="live")
            return px, py
        n = len(self.trail)
        for i, (x, y) in enumerate(self.trail[:-1]):
            put(x, y, 1.5 + 1.5 * i / max(1, n), mix(BG, "#f43f5e", .25 + .5 * i / max(1, n)))
        if self.at:
            px, py = put(*self.at, 6, "#f43f5e", "#ffffff")
            right = px > W - 90
            cv.create_text(px + (-12 if right else 12), py - 10, text=_t("teraz", "now"), anchor="e" if right else "w",
                           font=(_BODY, 8, "bold"), fill="#ffffff", tags="live")

    # ── reading a column ──────────────────────────────────────────────────────
    def _motion(self, e=None):
        if e is not None:
            self._point(e.x)

    def read(self, px):
        """(x, usual clock, seconds) of the column under px, or None."""
        if not self.v or not self.v["cells"] or not hasattr(self, "box"):
            return None
        x0, x1, *_ = self.box
        w = self.cv.winfo_width() - L - R
        col = int(x0 + (px - L) / w * (x1 - x0 + 1))
        got = sorted((y, s) for (x, y), s in self.v["cells"].items() if x == col)
        if not got or not L <= px <= L + w:
            return None
        total = sum(s for _, s in got)
        run = 0.0
        for y, s in got:
            run += s
            if run >= total / 2:
                break
        return (col + .5) * self.v["sx"], (y + .5) * self.v["sy"], total

    def _point(self, px):
        self._hover = px
        cv = self.cv
        cv.delete("tip")
        got = self.read(px) if px is not None else None
        if not got:
            return
        x, y, s = got
        gx, gy = self._xy(x, y)
        H = cv.winfo_height()
        cv.create_line(gx, T, gx, H - B, fill="#ffffff", stipple="gray50", tags="tip")
        cv.create_oval(gx - 4, gy - 4, gx + 4, gy + 4, fill="#ffffff", outline="", tags="tip")
        unit = "W" if self.v["part"] == "gpu" else "%"
        m = s / 60
        long = f"{m / 60:.1f} h" if m >= 90 else f"{m:.0f} min" if m >= 1 else f"{s:.0f} s"
        if _t("pl", "en") == "pl":
            long = long.replace(".", ",")
        text = _t(f"Przy {x:.0f} {unit} zwykle {y:.0f} MHz\nprzez {long}", f"At {x:.0f} {unit} usually {y:.0f} MHz\nfor {long}")
        left = gx > cv.winfo_width() / 2
        t = cv.create_text(gx + (-12 if left else 12), T + 14, text=text, anchor="ne" if left else "nw", font=(_BODY, 9), fill=TEXT, tags="tip")
        b = cv.bbox(t)
        cv.create_rectangle(b[0] - 8, b[1] - 6, b[2] + 8, b[3] + 6, fill="#141c2a", outline="#33415a", tags="tip")
        cv.tag_raise(t)
