"""ui.components.gpt_bar - the pieces of the hck_GPT panel (2026-12-19).

    BarButton    icon and a word (or the icon alone with a tip), rounded
    OneLine      its buttons in one line; with no room only the chosen one
                 keeps its word
    MethodCards  the ways to speed up this PC, as small colour cards
    TopicsView   what can I ask: the questions of the chosen topic

The bar was seven buttons of four shapes, with emoji that each drew in its
own size. Now one shape: an icon of the program's own set, white light going
into burgundy, and one word.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import font as _tkf

from ui.components import app_icons as _ic
from ui.components.modern_tile import mix
from ui.components.soft_tile import pill
from utils.fonts import HDR as _HDR, UI as _BODY

BURGUNDY = "#c2274c"
REST, EDGE, HOT, TEXT, SOFT = "#161a24", "#262d3c", "#222a3a", "#e6ebf4", "#a9b6ca"


class BarButton(tk.Canvas):
    """accent: the colour of the chosen one. icon "": the word alone.
    on=True: the chosen one of a group.
    config(text=...) works as on a label; word() hides and shows the word."""

    def __init__(self, parent, icon: str, text: str, command=None, accent: str = BURGUNDY, height: int = 27,
                 strong: bool = False, tip: str = "", words: bool = True, size: int = 9):
        super().__init__(parent, height=height, width=30, bg=parent.cget("bg"), highlightthickness=0,
                         cursor="hand2", takefocus=0)
        self._font = _tkf.Font(root=self, font=(_BODY, size, "bold"))
        self.name, self.text, self.command, self.accent = icon, text, command, accent
        self.strong, self.on, self.words, self._h, self._over, self._tip = strong, False, words, height, False, None
        self.tip = tip
        self.bind("<Enter>", lambda e=None: self._to(True))
        self.bind("<Leave>", lambda e=None: self._to(False))
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Destroy>", lambda e=None: self._tip_off())
        self._draw()

    def set(self, text: str = None, icon: str = None, on: bool = None, words: bool = None, tip: str = None,
            accent: str = None):
        new = {"text": text, "name": icon, "on": on, "words": words, "tip": tip, "accent": accent}
        new = {k: v for k, v in new.items() if v is not None and getattr(self, k) != v}
        if new:
            self.__dict__.update(new)
            self._draw()

    def configure(self, cnf=None, **kw):
        if "text" in kw:
            self.set(text=kw.pop("text"))
            if not kw and cnf is None:
                return None
        return super().configure(cnf, **kw)
    config = configure

    def cget(self, key):
        return self.text if key == "text" else super().cget(key)

    def _to(self, over):
        self._over = over
        self._draw()
        self._tip_off()
        if over and (self.tip or not self.words):
            self._wait = self.after(450, self._tip_on)

    def _tip_on(self):
        said = self.tip or self.text
        try:
            t = self._tip = tk.Toplevel(self)
            t.overrideredirect(True)
            t.attributes("-topmost", True)
            tk.Label(t, text=said, font=(_BODY, 8), bg="#0c0f16", fg=TEXT, padx=8, pady=4, justify="left",
                     highlightthickness=1, highlightbackground="#33405a").pack()
            t.update_idletasks()
            x = self.winfo_rootx() + self.winfo_width() // 2 - t.winfo_reqwidth() // 2
            right = self.winfo_toplevel().winfo_rootx() + self.winfo_toplevel().winfo_width() - t.winfo_reqwidth() - 4
            t.geometry(f"+{max(2, min(x, right))}+{self.winfo_rooty() + self._h + 5}")
        except tk.TclError:
            self._tip = None

    def _tip_off(self):
        w, self._wait = getattr(self, "_wait", None), None
        try:
            if w:
                self.after_cancel(w)
            if self._tip is not None:
                self._tip.destroy()
        except tk.TclError:
            pass
        self._tip = None

    def _release(self, e=None):
        inside = e is None or (0 <= e.x < self.winfo_width() and 0 <= e.y < self.winfo_height())
        self._tip_off()
        if inside and self.command is not None:
            self.command()

    def wish(self) -> int:
        """The width it takes."""
        if not self.name:
            return 24 + self._font.measure(self.text)
        return 27 + (self._font.measure(self.text) + 13 if self.words else 4)

    def _draw(self):
        h, w = self._h, self.wish()
        fill, edge = REST, EDGE
        if self.strong or self.on:
            fill, edge = mix("#10131b", self.accent, 0.22), mix("#10131b", self.accent, 0.55)
        if self._over:
            fill, edge = mix(fill, HOT, 0.7), mix(edge, self.accent, 0.5)
        super().configure(width=w)
        self.delete("all")
        img = _ic.photo(self, ("bar", w, h, fill, edge), lambda: pill(w, h, fill, edge, r=8))
        if img is not None:
            self.create_image(0, 0, image=img, anchor="nw")
        ic = _ic.sheen(self.name, 15, self)
        x = 16 if self.words else w // 2
        if ic is not None:
            self.create_image(x, h // 2, image=ic)
        if self.words:
            self.create_text(27 if self.name else 12, h // 2, text=self.text, font=self._font, anchor="w",
                             fill=TEXT if (self._over or self.on or self.strong) else SOFT)


class OneLine(tk.Frame):
    """Buttons side by side, always in one line."""

    def __init__(self, parent, gap: int = 5):
        super().__init__(parent, bg=parent.cget("bg"), height=27, width=1)
        self.gap = gap
        self.bind("<Configure>", lambda e=None: self.lay())

    def lay(self, width: int = 0):
        width = width or self.winfo_width()
        kids = [c for c in self.winfo_children() if isinstance(c, BarButton)]
        if width < 40 or not kids:
            return
        for c in kids:
            c.set(words=True)
        if sum(c.wish() + self.gap for c in kids) - self.gap > width:
            for c in kids:
                c.set(words=c.on)
        x = 0
        for c in kids:
            c.place(x=x, y=0)
            x += c.wish() + self.gap


class MethodCards(tk.Frame):
    """rows: hck_gpt/optimize_menu.methods(); open_(link); ask(question)"""

    def __init__(self, parent, rows, buttons, note, open_, ask):
        super().__init__(parent, bg=parent.cget("bg"))
        from ui.components.banner_tile import Banner
        self.cards = [Banner(self, name, line, icon, colours, art, lambda g=go: open_(g), 44)
                      for _i, icon, colours, art, go, name, line in rows]
        self.asks = tk.Frame(self, bg=self.cget("bg"))
        self.chips = [BarButton(self.asks, icon, text, lambda q=text: ask(q), strong=n == 0) for n, (icon, text) in enumerate(buttons)]
        self.note = tk.Label(self.asks, text=note, font=(_BODY, 8), bg=self.cget("bg"), fg="#a9b6ca", justify="left", anchor="w")
        self._cols = 0

    def lay(self, width: int):
        n = 1 if width < 430 else 2 if width < 700 else 3
        for i in range(3):
            self.columnconfigure(i, weight=1 if i < n else 0, uniform="m" if i < n else "", minsize=width // n if i < n else 0)
        if n != self._cols:
            self._cols = n
            for i, c in enumerate(self.cards):
                c.grid(row=i // n, column=i % n, sticky="ew", padx=(0, 6), pady=(0, 6 if n > 1 else 3))
                c.configure(height=44 if n > 1 else 39)
            for w in (*self.chips, self.note):
                w.pack_forget()
                w.pack(side="left" if n > 1 else "top", anchor="w", padx=(0, 7), pady=(0, 0 if n > 1 else 4))
            self.note.config(wraplength=max(160, width - 10 if n == 1 else width - sum(c.wish() + 7 for c in self.chips) - 20))
            self.asks.grid(row=9, column=0, columnspan=n, sticky="w", pady=(2, 2))


class TopicsView(tk.Frame):
    """The questions of the chosen topic; the topics themselves are one line
    of buttons in the bar (self.row). A click on a question asks it. `recent`
    is what was asked since the start."""

    TX = {"pl": {"recent": "Ostatnie", "or": "Kliknij pytanie albo napisz własne na dole."},
          "en": {"recent": "Recent", "or": "Click a question or type your own below."}}

    def __init__(self, parent, lang: str, on_ask, bg: str, bar):
        super().__init__(parent, bg=bg)
        from hck_gpt.topics import topics
        self.tx, self.on_ask, self._cols, self.chosen = self.TX["en" if lang == "en" else "pl"], on_ask, 0, None
        self.topics = {t[0]: t for t in topics(lang)}
        self.row = OneLine(bar)
        self.chips = {}
        for tid, icon, _accent, title, _q in self.topics.values():
            self.chips[tid] = BarButton(self.row, icon, title, lambda t=tid: self.show(t))
        self.list = tk.Frame(self, bg=bg)
        self.list.pack(fill="both", expand=True, pady=(4, 0))
        self.hint = tk.Label(self.list, text=self.tx["or"], font=(_BODY, 8), bg=bg, fg="#7c8aa0", anchor="w")
        self.bind("<Configure>", lambda e=None: self._columns())

    def destroy(self):
        self.row.destroy()
        super().destroy()

    def set_recent(self, asked: list):
        had = "recent" in self.topics
        self.topics.pop("recent", None)
        if asked:
            self.topics["recent"] = ("recent", "clock", BURGUNDY, self.tx["recent"], list(asked)[:9])
            if not had:
                self.chips["recent"] = BarButton(self.row, "clock", self.tx["recent"], lambda: self.show("recent"))
                self.row.lay()

    def _columns(self):
        w = self.winfo_width()
        n = 1 if w < 560 else 2 if w < 860 else 3
        if n != self._cols and w > 40:
            self._cols = n
            self.show(self.chosen or "speed")

    def show(self, tid: str):
        if tid not in self.topics:
            tid = "speed"
        self.chosen = tid
        for k, c in self.chips.items():
            c.set(on=(k == tid))
        self.row.lay()
        for w in self.list.winfo_children():
            if w is not self.hint:
                w.destroy()
        n, accent = max(1, self._cols), "#e0506f"
        for i in range(3):
            self.list.columnconfigure(i, weight=1 if i < n else 0, uniform="q" if i < n else "")
        qs = self.topics[tid][4]
        for i, q in enumerate(qs):
            self._question(q, accent).grid(row=i // n, column=i % n, sticky="ew", padx=2, pady=2)
        self.hint.grid(row=99, column=0, columnspan=3, sticky="w", padx=4, pady=(6, 0))

    def _question(self, q: str, accent: str):
        f = tk.Frame(self.list, bg="#12161f", cursor="hand2", highlightthickness=1, highlightbackground="#1f2635")
        a = tk.Label(f, text="›", font=(_HDR, 11, "bold"), bg="#12161f", fg=accent, cursor="hand2")
        a.pack(side="left", padx=(9, 5))
        b = tk.Label(f, text=q, font=(_BODY, 9), bg="#12161f", fg="#d5deeb", anchor="w", cursor="hand2", pady=4)
        b.pack(side="left", fill="x", expand=True)

        def paint(hot):
            bg = "#1c2433" if hot else "#12161f"
            for w in (f, a, b):
                w.config(bg=bg)
            f.config(highlightbackground=accent if hot else "#1f2635")
        for w in (f, a, b):
            w.bind("<Button-1>", lambda e=None: self.on_ask(q))
            w.bind("<Enter>", lambda e=None: paint(True))
            w.bind("<Leave>", lambda e=None: paint(False))
        return f
