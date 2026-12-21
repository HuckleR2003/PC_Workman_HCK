"""ui.components.fold - a group of settings behind one line (2026-12-19).

Forty rows on three screens were thirty too many for somebody who came to
switch one thing. What is used most stays in view, the rest waits in four
groups that say what is inside and how it is set. Any number can be open at
once, and they stay the way they were left.

    f = Fold(parent, icon, accent, title, sub, summary, on_change, opened)
    f.body          put the rows here          f.open() / f.close()
    reveal(widget)  opens every Fold the widget is in (the search uses it)
"""
from __future__ import annotations

import tkinter as tk

from ui.components import app_icons as _ic
from ui.components.modern_tile import mix
from utils.fonts import HDR as _HDR, UI as _BODY

BG, EDGE, TEXT, SUB = "#12161f", "#222a3a", "#e6ebf4", "#8d9ab0"


class Fold(tk.Frame):
    def __init__(self, parent, icon: str, accent: str, title: str, sub: str = "", summary=None,
                 on_change=None, opened: bool = False):
        super().__init__(parent, bg=EDGE)
        self.accent, self.summary, self.on_change, self.opened = accent, summary, on_change, False
        self.head = tk.Frame(self, bg=BG, cursor="hand2", takefocus=0)
        self.head.find_section = title                 # ui/components/settings_search.py
        self.head.pack(fill="x", padx=1, pady=1)
        ic = _ic.icon(icon, 20, accent, self)
        self._icon = tk.Label(self.head, bg=BG, cursor="hand2")
        if ic is not None:
            self._icon.config(image=ic)
            self._icon.image = ic
        self._icon.pack(side="left", padx=(12, 10), pady=9)
        self._arrow = tk.Label(self.head, bg=BG, cursor="hand2")
        self._arrow.pack(side="right", padx=(6, 12))
        self._state = tk.Label(self.head, font=(_BODY, 8, "bold"), bg=BG, fg=accent, cursor="hand2")
        self._state.pack(side="right", padx=(8, 0))
        words = tk.Frame(self.head, bg=BG, cursor="hand2")
        words.pack(side="left", fill="x", expand=True, pady=6)
        self._title = tk.Label(words, text=title, font=(_HDR, 10, "bold"), bg=BG, fg=TEXT, anchor="w", cursor="hand2")
        self._title.pack(anchor="w")
        self._sub = tk.Label(words, text=sub, font=(_BODY, 8), bg=BG, fg=SUB, anchor="w", cursor="hand2", justify="left")
        self._sub.pack(anchor="w", fill="x")
        from ui.components.fit import wrap_to_width
        wrap_to_width(self._sub, words)
        self.body = tk.Frame(self, bg=BG)
        self.body.fold = self
        self._all = (self.head, words, self._icon, self._arrow, self._state, self._title, self._sub)
        for w in self._all:
            w.bind("<Button-1>", self.flip)
            w.bind("<Enter>", lambda e=None: self._hot(True))
            w.bind("<Leave>", lambda e=None: self._hot(False))
        self._paint()
        if opened:
            self.open(quiet=True)

    def _hot(self, on: bool):
        bg = mix(BG, self.accent, 0.10) if on else BG
        for w in self._all:
            w.config(bg=bg)

    def _paint(self):
        ic = _ic.icon("down" if self.opened else "right", 16, self.accent if self.opened else SUB, self)
        if ic is not None:
            self._arrow.config(image=ic)
            self._arrow.image = ic
        else:
            self._arrow.config(text="▾" if self.opened else "›", fg=SUB)
        said = ""
        if not self.opened and self.summary is not None:
            try:
                said = self.summary() or ""
            except Exception:
                said = ""
        self._state.config(text=said)
        self.config(bg=mix(EDGE, self.accent, 0.45) if self.opened else EDGE)

    def flip(self, e=None):
        self.close() if self.opened else self.open()

    def open(self, quiet: bool = False):
        if not self.opened:
            self.opened = True
            self.body.pack(fill="x", padx=1, pady=(0, 1))
            self._paint()
            if not quiet and self.on_change is not None:
                self.on_change(True)

    def close(self):
        if self.opened:
            self.opened = False
            self.body.pack_forget()
            self._paint()
            if self.on_change is not None:
                self.on_change(False)


def reveal(widget) -> bool:
    """Open every group the widget stands in. True when something opened."""
    did, w = False, widget
    while w is not None:
        f = getattr(w, "fold", None)
        if isinstance(f, Fold) and not f.opened:
            f.open()
            did = True
        w = getattr(w, "master", None)
    return did
