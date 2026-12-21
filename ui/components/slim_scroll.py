"""
ui/components/slim_scroll.py - a thin dark scrollbar (2026-12-18).

The Windows one is white and 17 px wide on a dark page. Same use as
tk.Scrollbar: SlimScroll(parent, command=cv.yview), cv.configure(yscrollcommand=bar.set).
It disappears when there is nothing to scroll.
"""
from __future__ import annotations

import tkinter as tk


class SlimScroll(tk.Canvas):
    W = 10

    def __init__(self, parent, command, bg="#0a0e14", color="#2c3748", hot="#4b5d78"):
        super().__init__(parent, width=self.W, bg=bg, highlightthickness=0)
        self.command, self.color, self.hot = command, color, hot
        self.a, self.b, self._grab, self._in = 0.0, 1.0, None, False
        self.bind("<Configure>", lambda e=None: self._draw())
        self.bind("<Enter>", lambda e=None: self._hover(True))
        self.bind("<Leave>", lambda e=None: self._hover(False))
        self.bind("<Button-1>", self._press)
        self.bind("<B1-Motion>", self._drag)
        self.bind("<ButtonRelease-1>", self._release)

    def set(self, first, last):
        a, b = float(first), float(last)
        if (a, b) != (self.a, self.b):
            self.a, self.b = a, b
            self._draw()

    def _thumb(self):
        h = max(1, self.winfo_height())
        size = max(28, (self.b - self.a) * h)           # long pages keep a thumb one can catch
        room = 1 - (self.b - self.a)
        y = (self.a / room) * (h - size) if room > 0 else 0
        return y, y + size, h - size, room

    def _draw(self):
        self.delete("all")
        if self.b - self.a >= 0.999:
            return
        y0, y1, _, _ = self._thumb()
        on = self._in or self._grab is not None
        r = 3 if on else 2
        m = self.W / 2
        self.create_line(m, y0 + r + 1, m, y1 - r - 1, width=2 * r, capstyle="round", fill=self.hot if on else self.color)

    def _hover(self, on):
        self._in = on
        self._draw()

    def _press(self, e=None):
        if e is None:
            return
        y0, y1, _, _ = self._thumb()
        if not y0 <= e.y <= y1:
            self._to(e.y - (y1 - y0) / 2)
            y0 = self._thumb()[0]
        self._grab = e.y - y0
        self._draw()

    def _drag(self, e=None):
        if e is not None and self._grab is not None:
            self._to(e.y - self._grab)

    def _release(self, e=None):
        self._grab = None
        self._draw()

    def _to(self, y):
        _, _, free, room = self._thumb()
        if free > 0:
            self.command("moveto", min(1.0, max(0.0, y / free)) * room)
