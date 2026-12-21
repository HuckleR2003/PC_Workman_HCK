"""Fan dashboard UI and controls."""

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import re
import tkinter as tk
from tkinter import ttk, messagebox
import math
import time
from typing import List, Tuple, Optional, Dict, Callable
import json
import os


def _L(pl: str, en: str) -> str:
    """Polish or English by the interface language (2026-12-06, audit 2.0 K10)."""
    try:
        from utils.i18n import get_lang
        return en if get_lang() == "en" else pl
    except Exception:
        return en

# ── Font system ────────────────────────────────────────────────────────────────
try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_BODY = _UIF
_MONO = _MONOF

try:
    import psutil
except ImportError:
    psutil = None

try:
    from PIL import Image, ImageTk
except ImportError:
    Image = None
    ImageTk = None

PAGE, CARD, CHIP = "#0b0e16", "#101624", "#1c2536"

# Import base classes
from ui.components.fan_curve_editor import FanCurvePoint

# Every file this page reads or writes lives in APP_DIR (2026-11-15). The paths
# were relative to the CURRENT folder: started from the Windows autostart that
# is C:\\Windows\\System32, so Apply, Save Profile and Export failed silently.
try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:                                   # pragma: no cover
    _APP_DIR = os.getcwd()

try:
    from utils.i18n import t as _t
except Exception:                                   # pragma: no cover
    def _t(key, default=None, **kw):
        return default if default is not None else key


def _part_name(name) -> str:
    """'12th Gen Intel(R) Core(TM) i5-12400F' -> 'Core i5-12400F', 'NVIDIA GeForce RTX 3050' -> 'GeForce RTX 3050'."""
    s = re.sub(r"(?i)\((r|tm)\)|\b\d+th gen\b|\b(nvidia|intel|amd)\b|\bcpu\b.*|@.*|\d+-core.*", "", str(name or ""))
    return " ".join(s.split())[:24]


class FanData:
    """Fan data container"""
    def __init__(self, source: str, rpm: int, percent: float, temp: float, connected: bool):
        self.source = source
        self.rpm = rpm
        self.percent = percent
        self.temp = temp
        self.connected = connected

    def update(self, rpm: int, percent: float, temp: float):
        """Update fan data"""
        self.rpm = rpm
        self.percent = percent
        self.temp = temp


class FanAIEngine:
    """AI Engine for generating fan curves"""
    @staticmethod
    def generate_curve(profile: str) -> List[FanCurvePoint]:
        """Generate predefined curve based on profile. The "ai" profile
        (shown as "hck_GPT - AI") is shaped by the LEARNED thermal baseline:
        the curve's knee lands just above this machine's usual gaming p95,
        so fans stay quiet inside YOUR normal and ramp exactly where this
        PC historically starts running hot."""
        if profile == "ai":
            knee = 74.0                       # sensible fallback knee
            try:
                from core.thermal_baseline import thermal_baseline as _tb
                pm = _tb.primary_metric()
                if "temp" in pm:              # only temp metrics make a knee
                    st = _tb.training_status(pm)
                    for bucket in ("gaming", "heavy", "medium"):
                        info = st.get(bucket, {})
                        if int(info.get("n", 0)) >= 20:
                            knee = min(88.0, max(55.0,
                                                 float(info.get("p95", 74))))
                            break
            except Exception:
                pass
            k = int(knee)
            pts = [(20, 22), (40, 30), (max(41, k - 14), 42),
                   (k, 62), (min(99, k + 8), 84), (100, 100)]
            # keep temps strictly increasing after the clamps above
            out, last = [], -10
            for t, s in pts:
                t = max(t, last + 3)
                out.append((min(t, 100), s))
                last = t
            return [FanCurvePoint(t, s) for t, s in out]

        curves = {
            "silent": [(20, 20), (40, 25), (60, 40), (80, 60), (100, 75)],
            "balanced": [(20, 25), (40, 35), (60, 50), (80, 70), (100, 90)],
            "performance": [(20, 40), (40, 50), (60, 65), (80, 85), (100, 100)],
        }
        curve_data = curves.get(profile, curves["balanced"])
        return [FanCurvePoint(temp, speed) for temp, speed in curve_data]


class CompactFanCurveGraph(tk.Canvas):
    """Modern fan-curve chart (2026-07-18 redesign).

    - dark->bright-red gradient under the curve: the fill follows the curve
      height, so pushing points up literally heats the chart up
    - dual axes: % (left) and the resulting RPM (right, follows MAX FAN SPEED)
    - points are monotonic in temperature: they cannot overlap or slide
      behind their neighbours
    - view-first safety: the chart opens LOCKED. Hovering shows a quiet grey
      padlock with "Click"; clicking unlocks editing and reveals the
      hck_GPT [AI] consult button in the top-right corner.
    """

    PAD_L, PAD_R, PAD_T, PAD_B = 44, 56, 18, 26
    MIN_GAP = 3          # deg C between neighbouring points

    def __init__(self, parent, width=550, height=170, on_curve_change=None,
                 get_max_rpm=None, get_min_pct=None, get_set_rpm=None,
                 on_ai_consult=None):
        super().__init__(parent, bg="#0b0f19", width=width, height=height,
                         highlightthickness=0)
        self.width, self.height = width, height
        self._area_img = None
        self.on_curve_change = on_curve_change
        self.get_max_rpm = get_max_rpm or (lambda: 2400)
        self.get_min_pct = get_min_pct or (lambda: 0)
        self.get_set_rpm = get_set_rpm or (lambda: 0)
        self.on_ai_consult = on_ai_consult

        self.points = [FanCurvePoint(t, s) for t, s in
                       [(0, 25), (20, 30), (40, 40), (60, 55), (80, 75), (100, 90)]]

        self.locked = True
        self._hover = False
        self._live_temp = None
        self._driven = None
        self._ai_btn = None
        self.dragging_point = None

        self.bind("<Button-1>", self._on_click)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Enter>", lambda e=None: self._set_hover(True))
        self.bind("<Leave>", lambda e=None: self._set_hover(False))
        self.bind("<Configure>", self._resized)
        self._draw()

    def _resized(self, e):
        """The chart takes the room the page gives it (2.0.0)."""
        if e.width > 120 and e.height > 80 and (e.width, e.height) != (self.width, self.height):
            self.width, self.height = e.width, e.height
            self._draw()

    def _area(self, gw, gh):
        """The warm area and the line, anti-aliased. None without Pillow."""
        if Image is None:
            return None
        try:
            from PIL import ImageDraw
            w, h, k = int(gw), int(gh), 2
            tint = Image.new("RGB", (w, 1))
            for x in range(w):
                c = self._heat(self.speed_at(x / w * 100.0))
                tint.putpixel((x, 0), tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)))
            xs = list(range(0, w * k + 1, 6)) + [w * k]
            top = [(x, (1 - self.speed_at(x / (w * k) * 100.0) / 100.0) * h * k) for x in xs]
            mask = Image.new("L", (w * k, h * k), 0)
            ImageDraw.Draw(mask).polygon([(0, h * k)] + top + [(w * k, h * k)], fill=255)
            mask = mask.resize((w, h), Image.LANCZOS)
            fade = Image.linear_gradient("L").resize((w, h)).point(lambda v: 205 - int(v * 0.62))
            from PIL import ImageChops
            im = tint.resize((w, h)).convert("RGBA")
            im.putalpha(ImageChops.multiply(mask, fade))
            line = Image.new("RGBA", (w * k, h * k), (248, 113, 113, 0))
            ImageDraw.Draw(line).line(top, fill=(252, 140, 140, 255), width=3 * k, joint="curve")
            im.alpha_composite(line.resize((w, h), Image.LANCZOS))
            return ImageTk.PhotoImage(im, master=self)
        except Exception:
            return None

    # ── Geometry helpers ─────────────────────────────────────────────────────
    def _gw(self):
        return self.width - self.PAD_L - self.PAD_R

    def _gh(self):
        return self.height - self.PAD_T - self.PAD_B

    def _px(self, temp):
        return self.PAD_L + self._gw() * temp / 100.0

    def _py(self, speed):
        return self.PAD_T + self._gh() * (1 - speed / 100.0)

    def speed_at(self, temp: float) -> float:
        """Linear interpolation of the curve, clamped to the MIN FAN SPEED
        floor - feeds the live fan cards AND the gradient fill, so moving
        the MIN slider visibly lifts the whole chart floor."""
        try:
            floor = float(self.get_min_pct() or 0)
        except Exception:
            floor = 0.0
        pts = sorted(self.points, key=lambda p: p.temp)
        if not pts:
            return floor
        if temp <= pts[0].temp:
            return max(floor, float(pts[0].speed))
        for a, b in zip(pts, pts[1:]):
            if temp <= b.temp:
                span = max(b.temp - a.temp, 1e-6)
                f = (temp - a.temp) / span
                return max(floor, a.speed + (b.speed - a.speed) * f)
        return max(floor, float(pts[-1].speed))

    def set_driven(self, now) -> None:
        """(temperature, percent, rpm) of the fan PC Workman drives, or None."""
        if now != self._driven:
            self._driven = now
            self._draw()

    def set_live_temp(self, temp) -> None:
        self._live_temp = temp
        self._draw()

    # ── Colors ───────────────────────────────────────────────────────────────
    @staticmethod
    def _blend(c1, c2, t):
        t = max(0.0, min(1.0, t))
        a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
        b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
        return "#%02x%02x%02x" % tuple(
            int(a[i] + (b[i] - a[i]) * t) for i in range(3))

    def _heat(self, speed):
        """Fill color for a given speed: deep dark red -> bright alarm red."""
        return self._blend("#2a0b10", "#ef4444", (speed / 100.0) ** 1.25)

    # ── Drawing ──────────────────────────────────────────────────────────────
    def _draw(self):
        self.delete("all")
        gw, gh = self._gw(), self._gh()
        max_rpm = int(self.get_max_rpm() or 2400)

        self.create_rectangle(0, 0, self.width, self.height,
                              fill="#0b0f19", outline="")
        self.create_rectangle(self.PAD_L, self.PAD_T, self.PAD_L + gw,
                              self.PAD_T + gh, fill="#0d1220",
                              outline="")

        for i in range(0, 101, 25):
            y = self._py(i)
            self.create_line(self.PAD_L, y, self.PAD_L + gw, y,
                             fill="#16203a", width=1, dash=(2, 3))
        for t in range(0, 101, 20):
            x = self._px(t)
            self.create_line(x, self.PAD_T, x, self.PAD_T + gh,
                             fill="#131b30", width=1)

        # gradient area under the curve: vertical strips whose color follows
        # the interpolated speed (dark red low -> bright red high)
        pts = sorted(self.points, key=lambda p: p.temp)
        step = 3
        self._area_img = self._area(gw, gh)
        if self._area_img is not None:
            self.create_image(self.PAD_L, self.PAD_T, image=self._area_img, anchor="nw")
        for sx in range(0, int(gw) if self._area_img is None else 0, step):
            temp = (sx / gw) * 100.0
            sp = self.speed_at(temp)
            x0 = self.PAD_L + sx
            y0 = self._py(sp)
            base = self._heat(sp)
            self.create_rectangle(x0, y0, x0 + step, self.PAD_T + gh,
                                  fill=base, outline="")
            self.create_rectangle(x0, y0, x0 + step,
                                  min(y0 + 5, self.PAD_T + gh),
                                  fill=self._blend(base, "#f87171", 0.45),
                                  outline="")

        if len(pts) > 1 and self._area_img is None:
            coords = []
            for p in pts:
                coords += [self._px(p.temp), self._py(p.speed)]
            self.create_line(*coords, fill="#f87171", width=2, smooth=True)

        # MIN floor line (green) and SET manual-override line (cyan)
        try:
            floor = float(self.get_min_pct() or 0)
        except Exception:
            floor = 0.0
        if floor > 0:
            fy = self._py(floor)
            self.create_line(self.PAD_L, fy, self.PAD_L + gw, fy,
                             fill="#10b981", width=1, dash=(5, 3))
            self.create_text(self.PAD_L + 4, fy - 2, text="MIN",
                             fill="#10b981", font=(_MONO, 7, "bold"),
                             anchor="sw")
        try:
            set_rpm = float(self.get_set_rpm() or 0)
        except Exception:
            set_rpm = 0.0
        if set_rpm > 0 and max_rpm > 0:
            sp_pct = min(100.0, set_rpm / max_rpm * 100.0)
            sy = self._py(sp_pct)
            self.create_line(self.PAD_L, sy, self.PAD_L + gw, sy,
                             fill="#22d3ee", width=1, dash=(6, 3))
            self.create_text(self.PAD_L + gw - 4, sy - 2,
                             text=f"SET {int(set_rpm)}",
                             fill="#22d3ee", font=(_MONO, 7, "bold"),
                             anchor="se")

        if self._live_temp is not None and 0 <= self._live_temp <= 100:
            lx = self._px(self._live_temp)
            self.create_line(lx, self.PAD_T, lx, self.PAD_T + gh,
                             fill="#f59e0b", width=1, dash=(4, 3))
            self.create_text(lx, self.PAD_T + 2,
                             text=f"{self._live_temp:.0f}\u00b0",
                             fill="#f59e0b", font=(_BODY, 7, "bold"),
                             anchor="s")

        for p in pts:
            x, y = self._px(p.temp), self._py(p.speed)
            self.create_oval(x - 6, y - 6, x + 6, y + 6,
                             fill="#f8fafc" if not self.locked else "#fca5a5",
                             outline="#ef4444", width=2)

        if self._driven:
            x, y = self._px(min(100, self._driven[0])), self._py(self._driven[1])
            self.create_oval(x - 8, y - 8, x + 8, y + 8, fill="", outline="#22c1dc", width=2)
            self.create_oval(x - 4, y - 4, x + 4, y + 4, fill="#22c1dc", outline="")
            side = "w" if x < self.PAD_L + gw * 0.7 else "e"
            self.create_text(x + (13 if side == "w" else -13), y, text=f"{self._driven[1]:.0f}%  \u00b7  {self._driven[2]} rpm",
                             fill="#f1f5f9", font=(_BODY, 9, "bold"), anchor=side)

        self.create_text(self.PAD_L - 8, self.PAD_T - 9, text="%",
                         fill="#8aa0bc", font=(_MONO, 7, "bold"), anchor="e")
        self.create_text(self.PAD_L + gw + 8, self.PAD_T - 9, text="RPM",
                         fill="#8aa0bc", font=(_MONO, 7, "bold"), anchor="w")
        for i in range(0, 101, 25):
            y = self._py(i)
            self.create_text(self.PAD_L - 8, y, text=f"{i}",
                             fill="#8a97ab", font=(_MONO, 7), anchor="e")
            self.create_text(self.PAD_L + gw + 8, y,
                             text=f"{int(max_rpm * i / 100)}",
                             fill="#8a97ab", font=(_MONO, 7), anchor="w")
        for t in range(0, 101, 20):
            self.create_text(self._px(t), self.PAD_T + gh + 10,
                             text=f"{t}\u00b0", fill="#8a97ab",
                             font=(_MONO, 7), anchor="n")

        # what the curve asks for now; without a temperature there is no "now"
        if self._live_temp is not None:
            sp = self.speed_at(self._live_temp)
            self.create_text(self.PAD_L + 10, self.PAD_T + 8,
                             text=(f"{self._live_temp:.0f}\u00b0C \u2192 {sp:.0f}%  "
                                   f"\u00b7  {int(max_rpm * sp / 100)} RPM"),
                             fill="#fca5a5", font=(_MONO, 9, "bold"), anchor="nw")

        if self.locked and self._hover:
            self.create_rectangle(self.PAD_L, self.PAD_T, self.PAD_L + gw,
                                  self.PAD_T + gh, fill="#05070d",
                                  outline="", stipple="gray50")
            cx = self.PAD_L + gw / 2
            cy = self.PAD_T + gh / 2 - 8
            g = "#94a3b8"
            self.create_arc(cx - 9, cy - 16, cx + 9, cy + 2, start=0,
                            extent=180, style="arc", outline=g, width=2)
            self.create_rectangle(cx - 12, cy - 4, cx + 12, cy + 12,
                                  fill="#1a2130", outline=g, width=2)
            self.create_oval(cx - 2, cy + 1, cx + 2, cy + 5, fill=g,
                             outline=g)
            self.create_text(cx, cy + 24, text=_L("Kliknij", "Click"), fill=g,
                             font=(_MONO, 8), anchor="n")

    def _set_hover(self, on):
        if self._hover != on:
            self._hover = on
            if self.locked:
                self._draw()

    def _show_ai_button(self):
        if self._ai_btn is not None:
            return
        b = tk.Label(self, text=" hck_GPT  [AI] ", font=(_MONO, 8, "bold"),
                     bg="#161b2c", fg="#a5b4fc", cursor="hand2",
                     highlightbackground="#31395c", highlightthickness=1,
                     padx=6, pady=3)
        b.place(relx=1.0, x=-10, y=8, anchor="ne")
        b.bind("<Enter>", lambda e=None: b.config(fg="#e0e7ff", bg="#1d2440"))
        b.bind("<Leave>", lambda e=None: b.config(fg="#a5b4fc", bg="#161b2c"))
        b.bind("<Button-1>",
               lambda e=None: self.on_ai_consult() if self.on_ai_consult else None)
        self._ai_btn = b

    # ── Interaction ──────────────────────────────────────────────────────────
    def _on_click(self, event):
        if self.locked:
            self.locked = False
            self._show_ai_button()
            self._draw()
            return
        for i, p in enumerate(self.points):
            if (abs(event.x - self._px(p.temp)) < 10
                    and abs(event.y - self._py(p.speed)) < 10):
                self.dragging_point = i
                return

    def _on_drag(self, event):
        if self.locked or self.dragging_point is None:
            return
        i = self.dragging_point
        speed = (1 - (event.y - self.PAD_T) / max(self._gh(), 1)) * 100
        temp = ((event.x - self.PAD_L) / max(self._gw(), 1)) * 100
        # monotonic X: a point can never pass its neighbours
        lo = self.points[i - 1].temp + self.MIN_GAP if i > 0 else 0
        hi = (self.points[i + 1].temp - self.MIN_GAP
              if i < len(self.points) - 1 else 100)
        self.points[i].temp = int(max(lo, min(hi, temp)))
        self.points[i].speed = int(max(0, min(100, speed)))
        self._draw()

    def _on_release(self, event):
        if self.dragging_point is not None:
            self.dragging_point = None
            if self.on_curve_change:
                self.on_curve_change(self.points)

    def load_curve(self, points):
        self.points = sorted(points, key=lambda p: p.temp)
        self._draw()

    def update_realtime_data(self, current_temp, temps):
        self.set_live_temp(current_temp)


class VerticalGradientSlider(tk.Canvas):
    """
    Vertical slider with gradient background
    Bottom (0%) = GREEN (cool)
    Top (100%) = RED (hot)
    Visual heat metaphor!
    """

    def __init__(self, parent, label: str, min_val: int, max_val: int,
                 default: int, unit: str, on_change: Callable):
        super().__init__(parent, bg="#0a0e27", width=60, height=150,
                        highlightthickness=0, cursor="hand2")

        self.label = label
        self.min_val = min_val
        self.max_val = max_val
        self.value = default
        self.unit = unit
        self.on_change = on_change

        self.slider_width = 12
        self.slider_height = 120
        self.slider_x = 24  # Center
        self.slider_y = 10

        self.dragging = False

        self.bind("<Button-1>", self._on_click)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)

        self._draw()

    def _draw(self):
        """Draw vertical slider with gradient"""
        self.delete("all")

        # Gradient background (Green bottom -> Red top)
        for i in range(self.slider_height):
            # Ratio: 0 (bottom/green) to 1 (top/red)
            ratio = i / self.slider_height

            # Gradient: green (#10b981) -> yellow (#fbbf24) -> red (#ef4444)
            if ratio < 0.5:
                # Green to Yellow
                r = int(16 + (251 - 16) * (ratio * 2))
                g = int(185 + (191 - 185) * (ratio * 2))
                b = int(129 + (36 - 129) * (ratio * 2))
            else:
                # Yellow to Red
                r = int(251 + (239 - 251) * ((ratio - 0.5) * 2))
                g = int(191 + (68 - 191) * ((ratio - 0.5) * 2))
                b = int(36 + (68 - 36) * ((ratio - 0.5) * 2))

            color = f"#{r:02x}{g:02x}{b:02x}"

            self.create_rectangle(
                self.slider_x - self.slider_width // 2,
                self.slider_y + i,
                self.slider_x + self.slider_width // 2,
                self.slider_y + i + 1,
                fill=color, outline=""
            )

        # Border
        self.create_rectangle(
            self.slider_x - self.slider_width // 2,
            self.slider_y,
            self.slider_x + self.slider_width // 2,
            self.slider_y + self.slider_height,
            outline="#8b5cf6", width=2
        )

        # Slider handle
        percent = (self.value - self.min_val) / (self.max_val - self.min_val)
        # Invert: high value = top, low = bottom
        handle_y = self.slider_y + self.slider_height - int(percent * self.slider_height)

        # Glow
        self.create_oval(
            self.slider_x - 10, handle_y - 10,
            self.slider_x + 10, handle_y + 10,
            fill="", outline="#a855f7", width=2
        )

        # Handle
        self.create_oval(
            self.slider_x - 8, handle_y - 8,
            self.slider_x + 8, handle_y + 8,
            fill="#ffffff", outline="#8b5cf6", width=2
        )

        # Label (top)
        self.create_text(
            30, 5,
            text=self.label, fill="#94a3b8",
            font=(_BODY, 7, "bold"), anchor="n"
        )

        # Value (bottom)
        self.create_text(
            30, self.slider_y + self.slider_height + 10,
            text=f"{self.value}{self.unit}",
            fill="#ffffff", font=(_BODY, 9, "bold"), anchor="n"
        )

    def _on_click(self, event):
        """Handle click"""
        self.dragging = True
        self._update_value(event.y)

    def _on_drag(self, event):
        """Handle drag"""
        if self.dragging:
            self._update_value(event.y)

    def _on_release(self, event):
        """Handle release"""
        self.dragging = False

    def _update_value(self, y):
        """Update value from Y position"""
        # Clamp to slider area
        y = max(self.slider_y, min(self.slider_y + self.slider_height, y))

        # Calculate value (inverted: top = max, bottom = min)
        percent = 1.0 - (y - self.slider_y) / self.slider_height
        value = int(self.min_val + percent * (self.max_val - self.min_val))

        # Snap to nearest 5
        value = round(value / 5) * 5
        value = max(self.min_val, min(self.max_val, value))

        if value != self.value:
            self.value = value
            self._draw()
            self.on_change(value)

    def set_value(self, value: int):
        """Set value programmatically"""
        self.value = max(self.min_val, min(self.max_val, value))
        self._draw()


# ============================================================
# TRAPEZOIDAL PROFILE BUTTON (MSI AFTERBURNER STYLE)
# ============================================================

class TrapezoidalProfileButton(tk.Canvas):
    """
    Trapezoidal profile button with gradient (like MSI Afterburner)
    Active: Red gradient
    Inactive: Dark gray
    """

    def __init__(self, parent, label: str, profile_id: str, on_click: Callable):
        super().__init__(parent, bg="#0f1117", width=100, height=30,
                        highlightthickness=0, cursor="hand2")

        self.label = label
        self.profile_id = profile_id
        self.on_click = on_click
        self.active = False

        self.bind("<Button-1>", lambda e=None: self._handle_click())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

        self._draw()

    def _draw(self):
        """Draw trapezoidal button"""
        self.delete("all")
        width = 100
        height = 30

        # Trapezoid points (slanted edges)
        x1, y1 = 8, 0      # Top left
        x2, y2 = 92, 0     # Top right
        x3, y3 = 100, height  # Bottom right
        x4, y4 = 0, height    # Bottom left

        if self.active:
            # RED GRADIENT for active (CLIPPED to trapezoid shape)
            # First draw background trapezoid
            self.create_polygon([x1, y1, x2, y2, x3, y3, x4, y4],
                               fill="#8b0000", outline="", smooth=False)

            # Draw gradient lines ONLY within trapezoid bounds
            for i in range(width):
                ratio = i / width
                # Gradient: dark red -> bright red
                r = int(139 + (239 - 139) * ratio)
                g = int(0 + (68 - 0) * ratio)
                b = int(0 + (68 - 0) * ratio)
                color = f"#{r:02x}{g:02x}{b:02x}"

                # Calculate y range for this x position (trapezoid bounds)
                if i < 8:
                    y_start = y1
                    y_end = y4
                elif i > 92:
                    y_start = y2
                    y_end = y3
                else:
                    # Interpolate between trapezoid edges
                    t = (i - 8) / (92 - 8)
                    y_start = 0
                    y_end = height

                self.create_line(i, y_start, i, y_end, fill=color, width=1)

            text_color = "#ffffff"
        else:
            # Dark gray for inactive
            self.create_polygon([x1, y1, x2, y2, x3, y3, x4, y4],
                               fill="#1a1d24", outline="", smooth=False)
            text_color = "#64748b"

        # Border outline (subtle)
        self.create_polygon([x1, y1, x2, y2, x3, y3, x4, y4],
                           fill="", outline="#334155", width=1, smooth=False)

        # Text (centered, uppercase)
        self.create_text(
            width // 2, height // 2,
            text=self.label.upper(),
            font=(_BODY, 8, "bold"),
            fill=text_color,
            anchor="center"
        )

    def _handle_click(self):
        """Handle click"""
        self.on_click(self.profile_id)

    def _on_enter(self, event):
        """Hover effect - lighten slightly"""
        if not self.active:
            self.delete("all")
            width = 100
            height = 30
            x1, y1 = 8, 0
            x2, y2 = 92, 0
            x3, y3 = 100, height
            x4, y4 = 0, height

            self.create_polygon([x1, y1, x2, y2, x3, y3, x4, y4],
                               fill="#252932", outline="#334155", width=1, smooth=False)
            self.create_text(
                width // 2, height // 2,
                text=self.label.upper(),
                font=(_BODY, 8, "bold"),
                fill="#94a3b8",
                anchor="center"
            )

    def _on_leave(self, event):
        """Unhover"""
        self._draw()

    def set_active(self, active: bool):
        """Set active state"""
        self.active = active
        self._draw()


# ============================================================
# ADVANCED COOLING CONTROL PANEL
# ============================================================

class AdvancedCoolingPanel(tk.Frame):
    """
    Advanced Cooling Control panel (right side)
    - PWM/DC Mode control
    - Multi-fan sync
    - Update period
    - Temperature source selection
    - Fan health monitoring
    """

    def __init__(self, parent, on_option_change: Callable):
        super().__init__(parent, bg="#1a1d24", width=220)
        self.pack_propagate(False)
        self.on_option_change = on_option_change

        # Header
        tk.Label(self, text="⚙️ ADVANCED COOLING", font=(_BODY, 9, "bold"),
                bg="#1a1d24", fg="#8b5cf6").pack(pady=(10, 5))

        self._build_controls()

    def _build_controls(self):
        """Build advanced controls"""
        # PWM/DC Mode
        self._create_option("Control Mode", ["PWM", "DC", "Auto"], "PWM")

        # Multi-fan sync
        self._create_option("Multi-Fan Sync", ["Enabled", "Disabled"], "Disabled")

        # Update period
        self._create_option("Update Period", ["0.5s", "1s", "2s", "5s"], "2s")

        # Temperature source
        self._create_option("Temp Source", ["CPU", "GPU", "Board", "Average"], "Average")

        # 0dB Mode (stop fans at low temp)
        self._create_option("0dB Mode", ["On", "Off"], "Off")

        # Separator
        tk.Frame(self, bg="#334155", height=2).pack(fill="x", padx=10, pady=10)

        # Fan Health Status
        tk.Label(self, text="🔧 FAN HEALTH", font=(_BODY, 8, "bold"),
                bg="#1a1d24", fg="#94a3b8").pack(pady=5)

        self.health_text = tk.Label(self, text="✅ All fans OK\n⚡ PWM Active\n🌡️ Temp: 55°C",
                                   font=(_BODY, 7), bg="#1a1d24", fg="#10b981",
                                   justify="left", wraplength=180)
        self.health_text.pack(padx=10, pady=5)

    def _create_option(self, label: str, options: List[str], default: str):
        """Create option dropdown"""
        frame = tk.Frame(self, bg="#1a1d24")
        frame.pack(fill="x", padx=10, pady=5)

        # Label
        tk.Label(frame, text=label, font=(_BODY, 7, "bold"),
                bg="#1a1d24", fg="#94a3b8").pack(anchor="w")

        # Dropdown
        var = tk.StringVar(value=default)
        dropdown = ttk.Combobox(frame, textvariable=var, values=options,
                               state="readonly", width=18, font=(_BODY, 7))
        dropdown.pack(fill="x", pady=(2, 0))
        dropdown.bind("<<ComboboxSelected>>",
                     lambda e=None: self.on_option_change(label, var.get()))

    def update_health(self, status: str, mode: str, temp: float):
        """Update health display"""
        self.health_text.config(text=f"{status}\n{mode}\n🌡️ Temp: {temp:.1f}°C")


# ============================================================
# SAVE PROFILE DIALOG
# ============================================================

class SaveProfileDialog:
    """
    Small Save Profile Dialog
    - Choose P1 or P2 to save current curve
    - Load configuration file option
    """

    def __init__(self, parent, curve_points, options, sliders):
        self.curve_points = curve_points
        self.options = options
        self.sliders = sliders
        self.parent_widget = parent

        # Create small top-level window
        self.dialog = tk.Toplevel(parent)
        self.dialog.title(_L("Zapisz profil", "Save Profile"))
        self.dialog.geometry("400x250")
        self.dialog.configure(bg="#0f1117")
        self.dialog.resizable(False, False)
        self.dialog.transient(parent)
        self.dialog.grab_set()

        # Center window
        self.dialog.update_idletasks()
        x = (self.dialog.winfo_screenwidth() // 2) - (200)
        y = (self.dialog.winfo_screenheight() // 2) - (125)
        self.dialog.geometry(f"+{x}+{y}")

        self._build_ui()

    def _build_ui(self):
        """Build small dialog UI"""
        # Header
        header = tk.Frame(self.dialog, bg="#1a1d24", height=40)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(header, text=_L("Zapisz profil krzywej", "Save Fan Curve Profile"), font=(_BODY, 11, "bold"),
                bg="#1a1d24", fg="#ffffff").pack(side="left", padx=15, pady=8)

        # Close button
        close_btn = tk.Label(header, text="✖", font=(_BODY, 10, "bold"),
                            bg="#1a1d24", fg="#8a97ab", cursor="hand2", padx=8)
        close_btn.pack(side="right", padx=8)
        close_btn.bind("<Button-1>", lambda e=None: self.dialog.destroy())
        close_btn.bind("<Enter>", lambda e=None: close_btn.config(fg="#ef4444"))
        close_btn.bind("<Leave>", lambda e=None: close_btn.config(fg="#8a97ab"))

        # Main content
        content = tk.Frame(self.dialog, bg="#0f1117")
        content.pack(fill="both", expand=True, padx=20, pady=15)

        # Section 1: Save to Profile Slot
        tk.Label(content, text=_L("Zapisz bieżącą krzywą do:", "Save current curve to:"), font=(_BODY, 9, "bold"),
                bg="#0f1117", fg="#94a3b8").pack(anchor="w", pady=(0, 8))

        profile_btns = tk.Frame(content, bg="#0f1117")
        profile_btns.pack(fill="x", pady=(0, 20))

        for slot in ["P1", "P2"]:
            btn = tk.Label(profile_btns, text=_L(f"Profil {slot}", f"Profile {slot}"), font=(_BODY, 10, "bold"),
                          bg="#8b5cf6", fg="#ffffff", cursor="hand2", pady=10)
            btn.pack(side="left", fill="x", expand=True, padx=3)
            btn.bind("<Button-1>", lambda e=None, s=slot: self._save_to_slot(s))

            def make_hover(b):
                b.bind("<Enter>", lambda e=None: b.config(bg="#a855f7"))
                b.bind("<Leave>", lambda e=None: b.config(bg="#8b5cf6"))
            make_hover(btn)

        # Separator
        tk.Frame(content, bg="#334155", height=1).pack(fill="x", pady=(0, 15))

        # Section 2: Load Configuration File
        tk.Label(content, text=_L("Wczytaj konfigurację:", "Load configuration:"), font=(_BODY, 9, "bold"),
                bg="#0f1117", fg="#94a3b8").pack(anchor="w", pady=(0, 8))

        load_btn = tk.Label(content, text=_L("📁 Wczytaj z pliku", "📁 Load from File"), font=(_BODY, 10, "bold"),
                           bg="#06b6d4", fg="#ffffff", cursor="hand2", pady=10)
        load_btn.pack(fill="x")
        load_btn.bind("<Button-1>", lambda e=None: self._load_from_file())
        load_btn.bind("<Enter>", lambda e=None: load_btn.config(bg="#0891b2"))
        load_btn.bind("<Leave>", lambda e=None: load_btn.config(bg="#06b6d4"))

    def _save_to_slot(self, slot):
        """Save profile to P1/P2 slot"""
        data = {
            "name": f"Profile {slot}",
            "curve": [(p.temp, p.speed) for p in self.curve_points],
            "options": self.options,
            "timestamp": time.time()
        }

        # Save to data/profiles/ directory
        profiles_dir = os.path.join(_APP_DIR, "data", "profiles")
        os.makedirs(profiles_dir, exist_ok=True)

        filename = os.path.join(profiles_dir, f"profile_{slot.lower()}.json")

        try:
            from utils.prefs_io import save_json
            if not save_json(filename, data):
                raise OSError(f"could not write {filename}")

            messagebox.showinfo(_L("Zapisano", "Saved"), _L(f"✅ Krzywa zapisana w profilu {slot}!", f"✅ Fan curve saved to Profile {slot}!"))
            self.dialog.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save profile: {e}")

    def _load_from_file(self):
        """Load configuration from JSON file"""
        from tkinter import filedialog

        filename = filedialog.askopenfilename(
            title="Load Fan Curve Configuration",
            filetypes=[("JSON files", "*.json"), ("All files", "*.*")],
            initialdir=os.path.join(_APP_DIR, "data", "profiles")
        )

        if not filename:
            return

        try:
            with open(filename, "r") as f:
                data = json.load(f)

            # Extract curve points
            curve_data = data.get("curve", [])

            messagebox.showinfo("Loaded", f"✅ Configuration loaded from file!\n{len(curve_data)} curve points imported.")

            self.dialog.destroy()
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load configuration: {e}")


# ============================================================
# MAIN ULTIMATE DASHBOARD
# ============================================================

class FanDashboardUltimate:
    """
    ULTIMATE Fan Dashboard
    - LEFT: Vertical gradient sliders (green bottom -> red top)
    - TOP: Color-coded profile buttons
    - CENTER: Interactive fan curve graph
    - RIGHT: Advanced cooling controls (PWM/DC, Multi-fan sync, 0dB mode)
    """

    def __init__(self, parent):
        self.parent = parent
        self.fans = {
            "FAN 1": FanData("CPU", 1200, 55, 48.5, True),
            "FAN 2": FanData("BOARD", 950, 42, 38.2, True),
            "FAN 3": FanData("GPU", 1500, 68, 62.3, True),
            "FAN 4": FanData("AUX", 800, 35, 32.1, True),
        }

        self.current_profile = "balanced"
        self.options = {
            "hysteresis": 3,
            "target_temp": 70,
            "min_speed": 20,
            "max_speed": 100,
        }
        self.slider_vals: dict = {}     # slider label -> value (live/EDITING)
        self._slider_ctl: dict = {}     # slider label -> setter (repaints)
        self._fan_cards: dict = {}
        # THE APPLY RULE (2026-07-18): the chart+sliders are an EDITING draft;
        # the fan cards always show the APPLIED state. Touching anything
        # enters config mode (yellow cards, "FANS - configuring" title);
        # Apply/Revert exits it, re-locks the chart, snaps cards back.
        self._applied: dict = {}        # {"curve": [(t,s)...], "sliders": {}}
        self._config_mode = False
        self._suppress_config = False   # True while loading/exiting

        self._build_ui()
        self._load_applied()     # restore the last APPLIED curve/sliders
        if not self._applied:    # first run: current defaults ARE the applied
            self._applied = self._snapshot_editing()

        # Live ring refresh + chat hook: hck_GPT can apply the learned
        # "hck_GPT - AI" profile on request ("zmień profil wentylatorów").
        try:
            from import_core import register_component
            register_component("ui.fan_dashboard", self)
        except Exception:
            pass
        try:
            self.parent.after(800, self._tick_cards)
        except Exception:
            pass

    # ── Config-mode state machine (THE APPLY RULE) ───────────────────────────
    def _snapshot_editing(self) -> dict:
        return {"curve": [(p.temp, p.speed) for p in self.graph.points],
                "sliders": dict(self.slider_vals)}

    def _enter_config_mode(self):
        if self._config_mode or self._suppress_config:
            return
        self._config_mode = True
        try:
            self._fans_title.config(
                text=self._txt("FANS - wartości podczas konfiguracji",
                               "FANS - values while configuring"),
                fg="#f59e0b")
        except Exception:
            pass
        for refs in self._fan_cards.values():
            try:
                refs["card"].config(highlightbackground="#f59e0b")
                refs["accent"].config(bg="#f59e0b")
            except Exception:
                pass
        self._update_live()

    def _exit_config_mode(self):
        self._config_mode = False
        try:
            self._fans_title.config(text=_L("WENTYLATORY", "FANS"), fg="#9aa8bd")
        except Exception:
            pass
        for refs in self._fan_cards.values():
            try:
                refs["card"].config(highlightbackground="#1e2535")
                refs["accent"].config(bg="#ef4444")
            except Exception:
                pass
        # the padlock comes back: viewing is safe, editing needs a click
        try:
            self.graph.locked = True
            if self.graph._ai_btn is not None:
                self.graph._ai_btn.destroy()
                self.graph._ai_btn = None
            self.graph._draw()
        except Exception:
            pass
        self._update_live()    # cards snap to the applied values instantly

    def _active_state(self):
        """(curve, sliders) the FAN CARDS should reflect: the editing draft
        in config mode (live preview), the APPLIED state otherwise."""
        if self._config_mode or not self._applied:
            return ([(p.temp, p.speed) for p in self.graph.points],
                    dict(self.slider_vals))
        return (self._applied.get("curve", []),
                self._applied.get("sliders", {}))

    def _pct_at(self, temp: float) -> float:
        curve, sl = self._active_state()
        floor = float(sl.get("MIN FAN SPEED", 0) or 0)
        pts = sorted(curve)
        if not pts:
            return floor
        if temp <= pts[0][0]:
            return max(floor, float(pts[0][1]))
        for (t1, s1), (t2, s2) in zip(pts, pts[1:]):
            if temp <= t2:
                f = (temp - t1) / max(t2 - t1, 1e-6)
                return max(floor, s1 + (s2 - s1) * f)
        return max(floor, float(pts[-1][1]))

    def _active_max_rpm(self) -> int:
        _, sl = self._active_state()
        return int(sl.get("MAX FAN SPEED", 2400) or 2400)

    @staticmethod
    def _txt(pl: str, en: str) -> str:
        try:
            from utils.i18n import get_lang
            return pl if get_lang() == "pl" else en
        except Exception:
            return pl

    def apply_ai_profile(self) -> bool:
        """Switch to the learned hck_GPT - AI profile AND apply it (chat
        asked for a real plan change, not a draft). Marshalled to the main
        thread - chat handlers may run off it."""
        try:
            def _do():
                self._on_profile_change("ai")
                self._apply(silent=True)
            # the chat's thread only queues it; the UI thread runs it
            from ui import bg as _bg_ui
            _bg_ui.post(_do)
            return True
        except Exception:
            return False

    def _consult_ai(self):
        """hck_GPT [AI] button: unfold the chat banner and hand it the
        consult question in the app's language."""
        q = self._txt("Hej, czy moje temperatury są w porządku? "
                      "Chyba będę konfigurować wentylatory ;)",
                      "Hey, are my temperatures okay? "
                      "I think I'm about to configure my fans ;)")
        try:
            from import_core import COMPONENTS
            panel = COMPONENTS.get("hck_gpt.panel")
            if panel is not None and hasattr(panel, "ask"):
                panel.ask(q)
        except Exception:
            pass

    def _build_ui(self):
        """The page (2.0.0, 2026-12-19): profiles and the title of the curve in
        one line, then the fans on the left and a chart that takes all the room
        there is. It was 550 x 170 px in a window of 1250."""
        main = tk.Frame(self.parent, bg=PAGE)
        main.pack(fill="both", expand=True, padx=12, pady=(8, 42))    # the chat strip lies over the last 34 px
        self._build_top(main)
        middle = tk.Frame(main, bg=PAGE)
        middle.pack(fill="both", expand=True, pady=(8, 0))
        self._build_left_panel(middle)
        self._build_center_panel(middle)

    def _build_top(self, parent):
        from ui.components import soft_tile as _st
        row = tk.Frame(parent, bg=PAGE)
        row.pack(fill="x")
        tk.Label(row, text=_L("PROFILE", "PROFILES"), font=(_HDR, 9, "bold"), bg=PAGE,
                 fg="#9aa8bd").pack(side="left", padx=(2, 10))
        self.profile_buttons = {}
        self._profile_accent = {"default": "#64748b", "silent": "#10b981", "performance": "#f59e0b", "ai": "#8b5cf6"}
        for pid, label in (("default", _L("Domyślny", "Default")), ("silent", _L("Cichy", "Silent")),
                           ("performance", _L("Wydajny", "Performance")), ("ai", "hck_GPT")):
            b = _st.PillButton(row, label, CHIP, "#334155", height=30, pad=26, fg="#cbd5e1",
                               command=lambda p=pid: self._on_profile_change(p))
            b.pack(side="left", padx=(0, 6))
            self.profile_buttons[pid] = b
        tk.Frame(row, bg="#263145", width=1, height=26).pack(side="left", padx=(10, 14))
        self._chart_title = tk.Label(row, text=_L("KRZYWA WENTYLATORÓW", "FAN CURVE"), font=(_HDR, 11, "bold"), bg=PAGE,
                                     fg="#ffffff")
        self._chart_title.pack(side="left")
        _st.PillButton(row, _L("Zapytaj hck_GPT", "Ask hck_GPT"), "#1e1b3a", "#8b5cf6", height=28, pad=22,
                       fg="#c4b5fd", command=self._consult_ai).pack(side="right")
        self._live_on = False                           # its button comes with the first trial
        self._live_btn = _st.PillButton(row, _L("Pokaż na żywo", "Show live"), CHIP, "#22c1dc", height=28, pad=22, fg="#cbd5e1",
                                        command=lambda: self._show_live(not self._live_on))
        self._hint_lbl = tk.Label(row, text=_L("kliknij wykres, by edytować", "click the chart to edit"),
                                  font=(_BODY, 8), bg=PAGE, fg="#7f8da3")
        self._hint_lbl.pack(side="left", padx=(12, 0))
        self._set_profile_chip_active("default")

    def _set_profile_chip_active(self, active_id):
        for pid, chip in self.profile_buttons.items():
            on = pid == active_id
            chip._active, chip._fg = on, "#ffffff" if on else "#cbd5e1"
            chip.set(chip.text, self._profile_accent.get(pid, "#64748b") if on else CHIP)

    def _build_left_panel(self, parent):
        """The readings in a thin strip, then one card per fan."""
        left = tk.Frame(parent, bg=PAGE, width=300)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)
        self._build_readings(left)
        self._fans_title = tk.Label(left, text=_L("WENTYLATORY", "FANS"), font=(_HDR, 9, "bold"),
                                    bg=PAGE, fg="#9aa8bd")
        self._fans_title.pack(anchor="w", padx=2, pady=(9, 0))

        # === FAN STATUS CARDS (4 fans in a grid - 2x2) ===
        fans_container = tk.Frame(left, bg=PAGE)
        fans_container.pack(fill="x", pady=(5, 2))

        # Real component names (hardcoded "i5-13600K"/"RTX 4070" placeholders
        # showed OTHER PEOPLE'S hardware until 2026-07-18)
        cpu_model = gpu_model = ""
        try:
            from hck_gpt.memory.user_knowledge import user_knowledge
            hw = user_knowledge.get_all_hardware() or {}
            cpu_model = _part_name(hw.get("cpu_model"))
            gpu_model = _part_name(hw.get("gpu_model"))
        except Exception:
            pass
        fan_info = [
            ("CPU FAN", cpu_model or self._txt("Chłodzenie procesora", "CPU cooler")),
            ("GPU FAN", gpu_model or self._txt("Chłodzenie karty", "GPU cooler")),
            # No invented positions ("Case front" / "Case rear"): the label
            # is filled with the sensor's own name when a fan is detected.
            ("FAN 1", ""),
            ("FAN 2", ""),
        ]

        self._fan_cards = {}
        for fan_name, model in fan_info:      # one under another, full width (2.0.0)
            self._create_fan_card(fans_container, fan_name, model, 0)

        # where the speeds come from and how to get them (stage B, D7:
        # read and guide, no control in 2.0.0)
        try:
            from ui.components.fan_rpm_guide import build_rpm_guide
            self._rpm_guide = build_rpm_guide(left)
            self._rpm_guide.pack(fill="x", pady=(0, 5))
        except Exception:
            self._rpm_guide = None

        # Sliders moved UNDER the chart (2026-07-18) - they shape the graph,
        # so they now live right next to it, side by side.
        self.sliders = {}    # legacy dict kept for SaveProfileDialog

    def _create_fan_card(self, parent, name, model, rpm):
        """One fan tile across the whole panel (2.0.0, 2026-12-07; it was a
        2x2 grid of small rings): name and model, the temperature it
        follows, one big number, a % bar, a 2-minute mini chart and one line
        saying where the number comes from. A measurement says "measured",
        the curve's target says "plan": never one dressed up as the other."""
        card = tk.Frame(parent, bg="#131722",
                        highlightbackground="#1d2738", highlightthickness=1)
        card.pack(fill="x", pady=(0, 6))
        accent = tk.Frame(card, bg="#ef4444", width=3)
        accent.pack(side="left", fill="y")
        body = tk.Frame(card, bg="#131722")
        body.pack(side="left", fill="both", expand=True, padx=(9, 8), pady=(5, 6))

        top = tk.Frame(body, bg="#131722")
        top.pack(fill="x")
        shown = {"CPU FAN": "CPU", "GPU FAN": "GPU", "FAN 1": _L("Obudowa 1", "Case 1"), "FAN 2": _L("Obudowa 2", "Case 2")}.get(name, name)
        tk.Label(top, text=shown, font=(_HDR, 9, "bold"), bg="#131722",
                 fg="#e5e7eb").pack(side="left")
        model_lbl = tk.Label(top, text=model, font=(_BODY, 8), bg="#131722",
                             fg="#8593a8")
        model_lbl.pack(side="left", padx=(6, 0))
        status_lbl = tk.Label(top, text="", font=(_MONO, 9, "bold"),
                              bg="#131722", fg="#10b981")
        status_lbl.pack(side="right")

        mid = tk.Frame(body, bg="#131722")
        mid.pack(fill="x", pady=(2, 0))
        big = tk.Label(mid, text="--", font=(_HDR, 18, "bold"), bg="#131722",
                       fg="#4b5563")
        big.pack(side="left")
        unit = tk.Label(mid, text="", font=(_BODY, 8, "bold"), bg="#131722",
                        fg="#8593a8")
        unit.pack(side="left", padx=(5, 0), pady=(8, 0))
        spark = tk.Canvas(mid, bg="#131722", width=120, height=30,
                          highlightthickness=0)
        spark.pack(side="right")

        bar = tk.Canvas(body, bg="#131722", height=6, highlightthickness=0)
        bar.pack(fill="x", pady=(3, 0))
        src = tk.Label(body, text="", font=(_BODY, 7), bg="#131722",
                       fg="#6b7280", anchor="w")
        src.pack(fill="x", pady=(2, 0))
        from collections import deque
        self._fan_cards[name] = {"card": card, "accent": accent,
                                 "status": status_lbl, "model": model_lbl,
                                 "big": big, "unit": unit, "spark": spark,
                                 "bar": bar, "src": src, "hist": deque(maxlen=60)}
        self._paint_card(self._fan_cards[name], "--", "", None, "", None)

    def _paint_card(self, refs, value, unit, pct, caption, hist_val, measured=False):
        """Fill one tile. pct=None: an empty bar. hist_val feeds the mini
        chart (the last 2 minutes, one point per refresh)."""
        try:
            col = "#f59e0b" if self._config_mode else ("#e5e7eb" if value != "--" else "#4b5563")
            refs["big"].config(text=value, fg=col)
            refs["unit"].config(text=unit, fg="#10b981" if measured else "#8593a8")
            refs["src"].config(text=caption)
            bar = refs["bar"]
            bar.delete("all")
            w = max(bar.winfo_width(), 200)
            bar.create_rectangle(0, 0, w, 6, fill="#232b3d", outline="")
            if pct is not None:
                p = max(0.0, min(100.0, float(pct)))
                c = "#f87171" if p >= 75 else "#ef4444" if p >= 40 else "#b91c1c"
                if measured:
                    c = "#10b981" if p < 75 else "#f59e0b"
                if p > 0:
                    bar.create_rectangle(0, 0, max(2, w * p / 100.0), 6, fill=c, outline="")
            if hist_val is not None:
                refs["hist"].append(float(hist_val))
            else:
                refs["hist"].clear()
            self._draw_spark(refs["spark"], list(refs["hist"]),
                             "#10b981" if measured else "#ef4444")
        except Exception:
            pass

    @staticmethod
    def _draw_spark(cv, pts, color):
        try:
            cv.delete("all")
        except Exception:
            return
        w, h = 120, 30
        cv.create_line(0, h - 1, w, h - 1, fill="#1e2535")
        if len(pts) < 2:
            return
        lo, hi = min(pts), max(pts)
        span = (hi - lo) or 1.0
        n = len(pts)
        xy = []
        for i, v in enumerate(pts):
            xy += [w - (n - 1 - i) * (w / 59.0), h - 3 - (v - lo) / span * (h - 8)]
        cv.create_line(*xy, fill=color, width=2, smooth=True)
        cv.create_oval(xy[-2] - 2, xy[-1] - 2, xy[-2] + 2, xy[-1] + 2, fill=color, outline="")

    def _card_values(self, name, t, fan, gpu_pct, max_rpm, plan_word, none_word):
        """(value, unit, pct, caption, hist_val, measured) for one tile."""
        if fan:
            pct = fan["rpm"] / max(max_rpm, 1) * 100.0
            cap = _L(f"pomiar  ·  pasek względem {max_rpm} rpm", f"measured  ·  bar against {max_rpm} rpm")
            return (f"{fan['rpm']}", "rpm", pct, cap, fan["rpm"], True)
        if name == "GPU FAN" and gpu_pct is not None:
            cap = (_L("pomiar karty: wentylator stoi (tryb 0 dB, rusza pod obciążeniem)",
                      "the card's reading: fan stopped (0 dB mode, spins under load)")
                   if gpu_pct < 1 else
                   _L("pomiar karty graficznej (sterownik)", "measured by the graphics card (driver)"))
            return (f"{gpu_pct:.0f}%", _L("pomiar", "measured"), gpu_pct, cap, gpu_pct, True)
        if t is not None and name in ("CPU FAN", "GPU FAN"):
            plan = self._pct_at(t)
            cap = _L("brak czujnika obrotów: cel krzywej, nie pomiar",
                     "no speed sensor: the curve's target, not a reading")
            return (f"{plan:.0f}%", plan_word, plan, cap, plan, False)
        return ("--", "", None, none_word, None, False)

    @staticmethod
    def _measured_by_card() -> dict:
        """Map fans the sensor daemon reports onto the four cards. Empty
        values mean 'not measured'. Never invents a fan."""
        try:
            from core import fan_sensors
            fans = fan_sensors.measured()
        except Exception:
            fans = []
        cpu = next((f for f in fans if "cpu" in f["name"].lower()), None)
        gpu = next((f for f in fans if "gpu" in f["name"].lower()), None)
        rest = [f for f in fans if f is not cpu and f is not gpu]
        return {"CPU FAN": cpu, "GPU FAN": gpu,
                "FAN 1": rest[0] if rest else None,
                "FAN 2": rest[1] if len(rest) > 1 else None}

    def _show_case_cards(self, names):
        """Case fan tiles only when something measures them (stage B,
        2026-12-07): two empty "--" tiles took the room the guide below
        needs to say how to get the readings."""
        names = list(names)
        if names == getattr(self, "_case_visible", None):
            return
        self._case_visible = names
        try:
            for n in ("FAN 1", "FAN 2"):
                self._fan_cards[n]["card"].pack_forget()
            for n in names:
                self._fan_cards[n]["card"].pack(fill="x", pady=(0, 6))
            # three or four fans: the line under each gives its room to the next one,
            # and "how to get the readings" is no longer a question
            for refs in self._fan_cards.values():
                refs["src"].pack_forget()
                if not names:
                    refs["src"].pack(fill="x", pady=(2, 0))
            if self._rpm_guide is not None:
                self._rpm_guide.pack_forget()
                old = (self._rpm_guide.rpm_guide["state"]["res"] or {}).get("old")
                if not names or old:
                    self._rpm_guide.pack(fill="x", pady=(0, 5))
        except Exception:
            pass

    def _tick_cards(self):
        """Live refresh loop (2 s) - the work lives in _update_live so the
        Apply/Revert transitions can refresh the cards instantly too."""
        try:
            if not self.parent.winfo_exists():
                return
        except Exception:
            return
        self._update_live()
        try:
            self.parent.after(2000, self._tick_cards)
        except Exception:
            pass

    def _update_live(self):
        """One refresh pass: real temps from live_sensors; the ring percent
        comes from the APPLIED curve (or the editing draft in config mode),
        so the cards show what the fans are actually asked to do."""
        cpu_t = gpu_t = None
        s = {}
        try:
            from hck_gpt.data.live_sensors import snapshot as _ls
            s = _ls()
            v = s.get("cpu_temp");  cpu_t = float(v) if v and v > 0 else None
            v = s.get("gpu_temp");  gpu_t = float(v) if v and v > 0 else None
        except Exception:
            pass
        # What the ring means (2026-11-14): the PERCENT is the plan, i.e. what
        # the curve asks for at the current temperature. The line under it is
        # the MEASURED speed when a sensor daemon reports that fan, and the
        # word "plan" when nothing measures it. It used to print
        # max_rpm * percent as if it were an RPM reading, and the two case
        # fan cards repeated the CPU/GPU numbers for fans nobody detected.
        measured = self._measured_by_card()
        plan_word = _t("fan_control.card_plan", "plan")
        none_word = _t("fan_control.card_no_sensor", "no sensor")
        temps = {"CPU FAN": cpu_t, "GPU FAN": gpu_t}
        # the card's own fan reading (nvidia-smi fan.speed): -1 or missing
        # when the card has none (laptops, AMD without a sensor), 2026-12-07
        gpu_pct = None
        try:
            v = s.get("gpu_fan_pct")
            if gpu_t is not None and v is not None and float(v) >= 0:
                gpu_pct = float(v)
        except Exception:
            gpu_pct = None
        max_rpm = self._active_max_rpm()
        for name, refs in self._fan_cards.items():
            t = temps.get(name)
            fan = measured.get(name)
            try:
                if name in temps:
                    refs["status"].config(
                        text=(f"{name[:3]} {t:.0f}°C" if t is not None else ""),
                        fg="#f59e0b" if self._config_mode else "#10b981")
                elif fan and refs.get("model") is not None:
                    refs["model"].config(text=fan["name"][:22])
                vals = self._card_values(name, t, fan, gpu_pct, max_rpm, plan_word, none_word)
                self._paint_card(refs, *vals)
            except Exception:
                return
        self._show_case_cards([n for n in ("FAN 1", "FAN 2") if measured.get(n)])
        # live temp marker on the chart follows the CPU (or GPU) sensor
        try:
            self.graph.set_live_temp(cpu_t if cpu_t is not None else gpu_t)
        except Exception:
            pass
        # component tiles (BOARD / CPU / GPU / FAN) follow live sensors too
        try:
            mb_t = None
            try:
                v = s.get("mb_temp_sys")
                mb_t = float(v) if v and v > 0 else None
            except Exception:
                pass
            ref_t = cpu_t if cpu_t is not None else gpu_t
            fan_pct = self._pct_at(ref_t) if ref_t is not None else None
            tiles = getattr(self, "_temp_tiles", {})
            vals = {"BOARD": mb_t, "CPU": cpu_t, "GPU": gpu_t}
            for name, t_val in vals.items():
                if name in tiles:
                    tiles[name]["val"].config(
                        text=f"{t_val:.0f}°C" if t_val is not None else "--")
            if "FAN" in tiles:
                tiles["FAN"]["val"].config(
                    text=f"{fan_pct:.0f}%" if fan_pct is not None else "--")
        except Exception:
            pass

    def _create_modern_slider(self, parent, label, min_val, max_val, default,
                              unit, width=210):
        """Interactive slider (2026-07-18): the old one was a static drawing
        with no bindings at all - dragging did nothing. Now: click/drag
        anywhere on the track, heat-gradient fill, live value box; values
        land in self.slider_vals and reshape the chart live."""
        container = tk.Frame(parent, bg=PAGE)
        container.pack(fill="x", pady=2)
        # label stays the state key; only the shown text is translated
        tk.Label(container, text=_L({"MIN FAN SPEED": "MIN. OBROTY", "MAX FAN SPEED": "MAKS. OBROTY", "SET FAN SPEED": "USTAWIONE OBROTY"}.get(label, label), label), font=(_BODY, 8),
                 bg=PAGE, fg="#94a3b8").pack(anchor="w", pady=(0, 3))

        slider_row = tk.Frame(container, bg=PAGE)
        slider_row.pack(fill="x")
        W, H = width, 22

        # The value box goes first, the track takes what is left (2026-12-13):
        # on a 1024-1366 px screen three full tracks left the third slider
        # 8 px wide, so SET FAN SPEED could not be used at all.
        value_box = tk.Frame(slider_row, bg=CARD, width=66, height=H,
                             highlightbackground="#1d2738",
                             highlightthickness=1)
        value_box.pack(side="right")
        value_box.pack_propagate(False)
        value_label = tk.Label(value_box, text="", font=(_MONO, 7, "bold"),
                               bg=CARD, fg="#ffffff")
        value_label.pack(expand=True)
        track = tk.Canvas(slider_row, bg=PAGE, width=W, height=H,
                          highlightthickness=0)
        track.pack(side="left", padx=(0, 6))

        self.slider_vals[label] = default

        def _blend(c1, c2, t):
            t = max(0.0, min(1.0, t))
            a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
            b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
            return "#%02x%02x%02x" % tuple(
                int(a[i] + (b[i] - a[i]) * t) for i in range(3))

        def _paint():
            track.delete("all")
            val = self.slider_vals[label]
            f = (val - min_val) / max(max_val - min_val, 1)
            px = int(6 + f * (W - 12))
            track.create_rectangle(6, 9, W - 6, 13, fill="#1c2334",
                                   outline="")
            seg = 6
            for x in range(6, px, seg):
                ft = (x - 6) / max(W - 12, 1)
                track.create_rectangle(x, 9, min(x + seg, px), 13,
                                       fill=_blend("#5b1220", "#ef4444", ft),
                                       outline="")
            track.create_oval(px - 6, 5, px + 6, 17, fill="#e5e7eb",
                              outline="#ef4444", width=2)
            value_label.config(text=f"{val} {unit}")

        def _set_from_x(x):
            f = max(0.0, min(1.0, (x - 6) / max(W - 12, 1)))
            step = 50 if max_val > 500 else 1
            val = min_val + f * (max_val - min_val)
            self.slider_vals[label] = int(round(val / step) * step)
            _paint()
            self._enter_config_mode()   # touching a slider = configuring
            try:
                self.graph._draw()      # axes/floor/SET line follow live
            except Exception:
                pass

        track.bind("<Button-1>", lambda e=None: _set_from_x(e.x))
        track.bind("<B1-Motion>", lambda e=None: _set_from_x(e.x))

        def _set_val(v):
            self.slider_vals[label] = int(v)
            _paint()
            try:
                self.graph._draw()
            except Exception:
                pass
        self._slider_ctl[label] = _set_val

        def _fit(e):
            nonlocal W
            room = max(40, min(width, e.width - 66 - 8))
            if room != W:
                W = room
                track.config(width=W)
                _paint()
        slider_row.bind("<Configure>", _fit, add="+")
        _paint()

    def _build_center_panel(self, parent):
        """The chart, the sliders that shape it, the buttons, who is in charge."""
        center = tk.Frame(parent, bg=PAGE)
        center.pack(side="left", fill="both", expand=True)
        from ui.components.fan_trial_card import TrialCard
        # from the bottom up, so a low window takes the room from the chart
        self._trial_card = TrialCard(center, curve=lambda: self._active_state()[0], on_tick=self._trial_tick)
        self._trial_card.pack(side="bottom", fill="x", pady=(8, 0))
        self._build_action_buttons_inline(center)
        srow = tk.Frame(center, bg=PAGE)
        srow.pack(side="bottom", fill="x", pady=(6, 0))
        self.graph = CompactFanCurveGraph(
            center, width=550, height=170,
            on_curve_change=self._on_curve_change,
            get_max_rpm=lambda: self.slider_vals.get("MAX FAN SPEED", 2400),
            get_min_pct=lambda: self.slider_vals.get("MIN FAN SPEED", 0),
            get_set_rpm=lambda: self.slider_vals.get("SET FAN SPEED", 0),
            on_ai_consult=self._consult_ai)
        self.graph.pack(side="top", fill="both", expand=True)
        from ui.components.fan_live_chart import FanLiveChart
        self._live_chart = FanLiveChart(center)
        if self._live_chart.trial.on:                   # a trial goes on while the page is away
            self._show_live(True)
        for i, (lab, mn, mx, dv, unit) in enumerate((
                ("MIN FAN SPEED", 0, 100, 20, "%"),
                ("MAX FAN SPEED", 600, 3000, 2400, "RPM"),
                ("SET FAN SPEED", 0, 3000, 0, "RPM"))):
            srow.grid_columnconfigure(i, weight=1, uniform="slider")
            col = tk.Frame(srow, bg=PAGE)
            col.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))
            self._create_modern_slider(col, lab, mn, mx, dv, unit, width=420)

    # ── the curve, or what the driven fan really does (2026-12-19) ──
    def _show_live(self, on: bool):
        self._live_on = on
        a, b = (self.graph, self._live_chart) if on else (self._live_chart, self.graph)
        a.pack_forget()
        b.pack(side="top", fill="both", expand=True)
        self._chart_title.config(text=_L("NA ŻYWO", "LIVE") if on else _L("KRZYWA WENTYLATORÓW", "FAN CURVE"))
        self._hint_lbl.config(text=_L("ustawienie, obroty i temperatura", "the setting, the speed and the temperature") if on
                              else _L("kliknij wykres, by edytować", "click the chart to edit"))
        self._live_btn.set(_L("Pokaż krzywą", "Show the curve") if on else _L("Pokaż na żywo", "Show live"), CHIP)
        if not self._live_btn.winfo_manager():
            self._live_btn.pack(side="right", padx=(0, 8))
        self._live_chart.draw()

    def _trial_tick(self, running: bool, turned: bool):
        if not hasattr(self, "_live_chart"):
            return
        if turned and running:
            self._show_live(True)
        s = self._live_chart.trial.state()
        self.graph.set_driven((s["cpu"], s["percent"], s["rpm"]) if running and s.get("cpu") is not None else None)
        if self._live_on:
            self._live_chart.draw()

    def _build_action_buttons_inline(self, parent):
        from ui.components import soft_tile as _st
        section = tk.Frame(parent, bg=PAGE)
        section.pack(side="bottom", fill="x", pady=(8, 0))
        for text, cb, fill, hot, fg in (
                (_L("Zastosuj", "Apply"), self._apply, "#059669", "#34d399", "#ffffff"),
                (_L("Cofnij", "Revert"), self._revert, CHIP, "#475569", "#cbd5e1"),
                (_L("Zapisz profil", "Save profile"), self._save_profile, CHIP, "#8b5cf6", "#cbd5e1"),
                (_L("Eksportuj", "Export"), self._export, CHIP, "#0891b2", "#cbd5e1"),
                (_L("Resetuj", "Reset"), self._reset, CHIP, "#b45309", "#cbd5e1")):
            _st.PillButton(section, text, fill, hot, command=cb, height=30, pad=30, fg=fg).pack(side="left", padx=(0, 7))
        self._said = tk.Label(section, text="", font=(_BODY, 8), bg=PAGE, fg="#34d399", anchor="w", justify="left", width=1)
        self._said.pack(side="left", fill="x", expand=True, padx=(6, 0))

    def _say(self, text, color="#34d399"):
        """What a button did, next to the button. It was a window to close."""
        self._said.config(text=text, fg=color)
        self._say_no = getattr(self, "_say_no", 0) + 1
        no = self._say_no
        self._said.after(7000, lambda: self._said.config(text="") if no == self._say_no and self._said.winfo_exists() else None)

    def _build_readings(self, parent):
        """Board, processor, card, curve: small icons at the left, live values."""
        from ui.components import app_icons as _ic
        strip = tk.Frame(parent, bg=PAGE)
        strip.pack(fill="x")
        self._temp_tiles = {}
        for i, (key, icon, accent, word) in enumerate((("BOARD", "board", "#3b82f6", _L("Płyta", "Board")),
                                                       ("CPU", "drivers", "#ef4444", "CPU"), ("GPU", "gpu", "#10b981", "GPU"),
                                                       ("FAN", "fan", "#8b5cf6", _L("Krzywa", "Curve")))):
            strip.grid_columnconfigure(i, weight=1, uniform="r")
            cell = tk.Frame(strip, bg=CARD, highlightthickness=1, highlightbackground="#1d2738")
            cell.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 5, 0))
            img = _ic.photo(parent, ("glow", 26, accent, icon, False), lambda n=icon, a=accent: _ic.glow(n, 26, a))
            (tk.Label(cell, image=img, bg=CARD) if img is not None else tk.Label(cell, bg=CARD)).pack(pady=(6, 0))
            val = tk.Label(cell, text="--", font=(_HDR, 10, "bold"), bg=CARD, fg="#e2e8f0")
            val.pack()
            tk.Label(cell, text=word, font=(_BODY, 7), bg=CARD, fg="#8fa0b8").pack(pady=(0, 5))
            self._temp_tiles[key] = {"val": val, "accent": accent}

    # ============================================================
    # CALLBACKS
    # ============================================================

    def _on_profile_change(self, profile_id):
        """Handle profile change (a draft until APPLY confirms it)"""
        self.current_profile = profile_id
        self._set_profile_chip_active(profile_id)
        self._enter_config_mode()

        # Load curve based on profile
        if profile_id == "ai":
            curve = FanAIEngine.generate_curve("ai")
        elif profile_id.startswith("profile"):
            # P1/P2: load from saved file if exists
            slot_num = profile_id[-1]
            filename = os.path.join(_APP_DIR, "data", "profiles", f"profile_p{slot_num}.json")

            if os.path.exists(filename):
                try:
                    with open(filename, "r") as f:
                        data = json.load(f)
                        curve_data = data.get("curve", [])
                        curve = [FanCurvePoint(temp, speed) for temp, speed in curve_data]
                    print(f"[Ultimate] Loaded saved curve from {filename}")
                except Exception as e:
                    print(f"[Ultimate] Failed to load profile: {e}")
                    curve = FanAIEngine.generate_curve("balanced")
            else:
                print(f"[Ultimate] Profile file not found, using default balanced curve")
                curve = FanAIEngine.generate_curve("balanced")
        elif profile_id == "default":
            # Default: balanced curve
            curve = FanAIEngine.generate_curve("balanced")
        else:
            # silent, balanced, performance
            curve = FanAIEngine.generate_curve(profile_id)

        self.graph.load_curve(curve)

    def _on_curve_change(self, points):
        """Dragging curve points = configuring: yellow preview mode."""
        self._enter_config_mode()

    def _on_slider_change(self, label, value):
        """Handle slider change"""
        print(f"[Ultimate] {label} = {value}")
        self.options[label.lower().replace(" ", "_").replace("°", "")] = value

    def _on_advanced_option_change(self, option: str, value: str):
        """Handle advanced option change"""
        print(f"[Ultimate] Advanced: {option} = {value}")
        self.options[option.lower().replace(" ", "_")] = value

    # ── Persistence (2026-07-18): Apply used to show "applied successfully"
    #    while saving NOTHING. Now it persists curve+profile+sliders to
    #    settings/fan_dashboard.json, which is reloaded on every open.
    _STATE_PATH = os.path.join(_APP_DIR, "settings", "fan_dashboard.json")

    def _apply(self, silent: bool = False):
        """THE APPLY RULE: confirm the editing draft as the new applied
        state, persist it, exit config mode and re-lock the chart."""
        try:
            data = {"profile": self.current_profile,
                    **self._snapshot_editing()}
            from utils.prefs_io import save_json
            if not save_json(self._STATE_PATH, data):
                raise OSError(f"could not write {self._STATE_PATH}")
            self._applied = {"curve": data["curve"],
                             "sliders": data["sliders"]}
            self._exit_config_mode()
            if not silent:
                self._say(_t("fan_control.apply_saved"))
        except Exception as e:
            if not silent:
                messagebox.showerror(_L("Zastosuj", "Apply"), _L(f"Nie udało się zapisać: {e}", f"Save failed: {e}"))

    def _load_applied(self) -> None:
        """Restore the last APPLIED state (curve + sliders + profile).
        Loading is NOT configuring - config-mode triggers are suppressed."""
        try:
            with open(self._STATE_PATH, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return
        self._suppress_config = True
        try:
            curve = [FanCurvePoint(t, s) for t, s in data.get("curve", [])]
            if len(curve) >= 2:
                self.graph.load_curve(curve)
            prof = data.get("profile")
            if prof in getattr(self, "profile_buttons", {}):
                self.current_profile = prof
                self._set_profile_chip_active(prof)
            for lab, v in (data.get("sliders") or {}).items():
                setter = self._slider_ctl.get(lab)
                if setter:
                    setter(v)
            self._applied = {"curve": [(p.temp, p.speed)
                                       for p in self.graph.points],
                             "sliders": dict(self.slider_vals)}
        except Exception:
            pass
        finally:
            self._suppress_config = False

    def _revert(self):
        """Throw the draft away: back to the last APPLIED state."""
        if os.path.exists(self._STATE_PATH):
            self._load_applied()
        else:
            self._suppress_config = True
            try:
                self.current_profile = "default"
                self._set_profile_chip_active("default")
                self.graph.load_curve(FanAIEngine.generate_curve("balanced"))
            finally:
                self._suppress_config = False
        self._exit_config_mode()
        self._say(_L("Szkic odrzucony, wrócił zapisany plan.", "Draft dropped, your saved plan is back."), "#cbd5e1")

    def _save_profile(self):
        """Open Save Profile Dialog with graph preview"""
        SaveProfileDialog(self.parent, self.graph.points, self.options, self.sliders)

    def _export(self):
        """Export all settings to JSON"""
        data = {
            "curve": [(p.temp, p.speed) for p in self.graph.points],
            "options": self.options,
            "sliders": dict(self.slider_vals),
        }
        export_path = os.path.join(_APP_DIR, "settings", "fan_settings_ultimate.json")
        from utils.prefs_io import save_json
        save_json(export_path, data)
        self._say(_L("Zapisane w settings/fan_settings_ultimate.json", "Saved in settings/fan_settings_ultimate.json"))

    def _reset(self):
        """Reset to defaults (curve + all three sliders)."""
        self._on_profile_change("default")
        for lab, dv in (("MIN FAN SPEED", 20), ("MAX FAN SPEED", 2400),
                        ("SET FAN SPEED", 0)):
            setter = self._slider_ctl.get(lab)
            if setter:
                setter(dv)
        self._say(_L("Wartości domyślne. Zastosuj, żeby je zachować.", "Defaults are in. Apply keeps them."), "#fbbf24")


# ============================================================
# FACTORY FUNCTION
# ============================================================

def create_fan_dashboard(parent):
    """Create Fan Dashboard instance"""
    return FanDashboardUltimate(parent)
