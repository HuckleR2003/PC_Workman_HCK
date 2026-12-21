"""
Why did it turn off  -  every sudden shutdown of the last 60 days (2026-12-12)

One card each, newest open: what most likely happened and how sure that is,
the facts it stands on, what changed on the PC in the week before and one
thing to do. The thinking is in core/shutdown_story.py, this file only draws.
Opened from Activity Memory (the red band and the button), What PC Workman
knows, hck_GPT's answer and the one toast after such a start.
"""
from __future__ import annotations

import threading
import time
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR, MONO as _MONO

BG, PANEL, TEXT, MUTED = "#0a0e14", "#111722", "#e5e7eb", "#8a97ab"
COL = {"bluescreen": "#60a5fa", "hardware": "#f87171", "heat": "#fb923c", "load": "#fbbf24", "button": "#a78bfa",
       "closing": "#5eead4", "asleep": "#818cf8", "quiet": "#94a3b8", "unknown": "#94a3b8"}
DAYS = 60
_WIN = {"w": None, "obj": None}


def open_shutdowns(root, boot: float | None = None):
    """boot: the start whose card should be open (nearest one), default newest."""
    if _WIN["w"] is not None:
        try:
            _WIN["w"].lift()
            _WIN["obj"].focus(boot)
            return _WIN["obj"]
        except Exception:
            _WIN["w"] = None
    return ShutdownWindow(root, boot)


class ShutdownWindow:
    def __init__(self, root, boot=None):
        try:
            from utils.i18n import get_lang
            self.lang = "en" if get_lang() == "en" else "pl"
        except Exception:
            self.lang = "pl"
        self._t = _t = lambda pl, en: en if self.lang == "en" else pl  # noqa: E731
        self.items, self.open_boot, self.want = None, None, boot
        self.w = tk.Toplevel(root)
        _WIN["w"], _WIN["obj"] = self.w, self
        self.w.title(_t("Dlaczego się wyłączył", "Why did it turn off"))
        self.w.configure(bg=BG)
        self.w.geometry("760x560")
        self.w.minsize(560, 360)
        self.w.protocol("WM_DELETE_WINDOW", self._close)
        self.w.bind("<Escape>", lambda e=None: self._close())
        head = tk.Frame(self.w, bg=BG)
        head.pack(fill="x", padx=14, pady=(12, 2))
        self.forum = tk.Label(head, text=_t("Raport na forum ›", "Report for a forum ›"), font=(_BODY, 9, "bold"),
                              bg=BG, fg="#60a5fa", cursor="hand2")
        self.forum.pack(side="right")
        self.forum.bind("<Button-1>", lambda e=None: self._forum())
        tk.Label(head, text=_t("DLACZEGO SIĘ WYŁĄCZYŁ", "WHY DID IT TURN OFF"), font=(_MONO, 10, "bold"),
                 bg=BG, fg="#f87171", anchor="w").pack(side="left")
        self.note = tk.Label(self.w, text=_t("Czytam dziennik Windows…", "Reading the Windows log…"),
                             font=(_BODY, 9), bg=BG, fg=MUTED, anchor="w", justify="left")
        self.note.pack(fill="x", padx=14, pady=(0, 6))
        mid = tk.Frame(self.w, bg=BG)
        mid.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.cv = tk.Canvas(mid, bg=BG, highlightthickness=0)
        # a thin dark bar: Windows paints tk.Scrollbar white whatever it is told
        self.bar = tk.Canvas(mid, width=8, bg=BG, highlightthickness=0, cursor="hand2")
        self.bar.create_rectangle(1, 0, 7, 0, fill="#334155", outline="", tags="thumb")
        for ev in ("<Button-1>", "<B1-Motion>"):
            self.bar.bind(ev, self._bar_to)
        self.body = tk.Frame(self.cv, bg=BG)
        win = self.cv.create_window((0, 0), window=self.body, anchor="nw")
        self.body.bind("<Configure>", lambda e=None: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e=None: self._fit(win))
        self.cv.configure(yscrollcommand=self._bar_set)
        self.bar.pack(side="right", fill="y", padx=(6, 0))
        self.cv.pack(side="left", fill="both", expand=True)
        self.w.bind("<MouseWheel>", self._wheel)
        self._box = {}
        threading.Thread(target=self._load, daemon=True, name="shutdown_story").start()
        self.w.after(80, self._wait)

    # ── data ──────────────────────────────────────────────────────────────────
    def _load(self):
        try:
            from core import shutdown_story as s
            self._box["normal"] = s.normal_text(s.last_normal(), self.lang)
            self._box["items"] = s.stories(DAYS)
        except Exception:
            self._box["items"] = None
        self._box["done"] = True

    def _wait(self):
        try:
            if not self.w.winfo_exists():
                return
        except Exception:
            return
        if not self._box.get("done"):
            self.w.after(120, self._wait)
            return
        self.items = self._box["items"]
        self.focus(self.want)

    def focus(self, boot=None):
        """Open the card of the start nearest to `boot`."""
        if self.items:
            s = min(self.items, key=lambda i: abs(i["boot"] - boot)) if boot else self.items[0]
            self.open_boot = s["boot"]
        self._draw()

    # ── drawing ───────────────────────────────────────────────────────────────
    def _fit(self, win):
        width = self.cv.winfo_width()
        self.cv.itemconfigure(win, width=width)
        self.note.config(wraplength=max(width, 200))
        self._wrap(self.body, width)

    def _wrap(self, parent, width):
        for c in parent.winfo_children():
            if getattr(c, "_wraps", 0):
                c.config(wraplength=max(width - c._wraps, 160))
            self._wrap(c, width)

    def _line(self, parent, text, fg, font, pad=(14, 1), wraps=34):
        lb = tk.Label(parent, text=text, font=font, bg=parent["bg"], fg=fg, anchor="w", justify="left",
                      wraplength=max(self.cv.winfo_width() - wraps, 160))
        lb._wraps = wraps
        lb.pack(fill="x", padx=pad[0], pady=pad[1])
        return lb

    def _draw(self):
        _t = self._t
        from core import shutdown_story as story
        for c in self.body.winfo_children():
            c.destroy()
        if self.items is None:
            self.note.config(text=_t("Nie udało się odczytać dziennika Windows, więc nie wiem, czy były nagłe wyłączenia.",
                                     "The Windows log could not be read, so I cannot say whether there were any."))
            return
        if not self.items:
            self.note.config(text=_t(f"W {DAYS} dniach komputer ani razu nie wyłączył się nagle.",
                                     f"In {DAYS} days this PC has not once turned off suddenly."))
            if self._box.get("normal"):
                self._line(self.body, self._box["normal"], TEXT, (_BODY, 10))
            return
        n = len(self.items)
        head = _t(f"Nagłe wyłączenia w {DAYS} dniach: {n}.", f"Sudden shutdowns in {DAYS} days: {n}.")
        self.note.config(text=" ".join(x for x in (head, story.pattern(self.items, self.lang)) if x))
        for s in self.items:
            self._card(s, story.tell(s, self.lang))
        if self._box.get("normal"):
            self._line(self.body, self._box["normal"], MUTED, (_BODY, 8), pad=(2, (8, 2)), wraps=10)

    def _card(self, s, told):
        _t, is_open, col = self._t, s["boot"] == self.open_boot, COL[s["kind"]]
        outer = tk.Frame(self.body, bg=col)
        outer.pack(fill="x", pady=(0, 6))
        card = tk.Frame(outer, bg=PANEL)
        card.pack(fill="x", padx=(4, 0))
        top = tk.Frame(card, bg=PANEL)
        top.pack(fill="x", padx=12, pady=(7, 0))
        when = (_t("ok. ", "about ") if told["about"] else "") + told["when"]
        tk.Label(top, text=when, font=(_MONO, 9), bg=PANEL, fg=MUTED).pack(side="left")
        tk.Label(top, text="▾" if is_open else "▸", font=(_BODY, 10), bg=PANEL, fg=MUTED).pack(side="right")
        sure = {"known": _t("Windows to zapisał", "recorded by Windows"), "likely": _t("najpewniej", "most likely"),
                "open": _t("bez pewnej przyczyny", "cause not certain")}[told["sure"]]
        tk.Label(top, text=sure, font=(_BODY, 8), bg=PANEL, fg=col).pack(side="right", padx=(0, 8))
        self._line(card, told["head"], "#ffffff", (_HDR, 12 if is_open else 10, "bold"), pad=(12, (1, 7 if not is_open else 3)))
        if is_open:
            for f in told["facts"]:
                self._line(card, "•  " + f, TEXT, (_BODY, 9))
            self._line(card, _t("ZMIENIŁO SIĘ W TYGODNIU PRZED", "CHANGED IN THE WEEK BEFORE"), MUTED, (_MONO, 8, "bold"), pad=(12, (8, 1)))
            if told["changes"]:
                for ts, text in told["changes"][:5]:
                    self._line(card, time.strftime("%d.%m", time.localtime(ts)) + "  " + text, TEXT, (_BODY, 9))
                more = len(told["changes"]) - 5
                if more > 0:
                    self._line(card, _t(f"i jeszcze {more}", f"and {more} more"), MUTED, (_BODY, 8))
                self._line(card, _t("To wskazówka, nie dowód.", "A hint, not proof."), MUTED, (_BODY, 8))
            else:
                self._line(card, _t("Nic, co PC Workman albo Windows by zapisał.", "Nothing that PC Workman or Windows recorded."), MUTED, (_BODY, 9))
            self._line(card, _t("CO ZROBIĆ", "WHAT TO DO"), MUTED, (_MONO, 8, "bold"), pad=(12, (8, 1)))
            self._line(card, told["todo"], "#a7f3d0", (_BODY, 10), pad=(14, (0, 10)))

        def _toggle(e=None, b=s["boot"]):
            self.open_boot = None if self.open_boot == b else b
            at = self.cv.yview()[0]
            self._draw()
            self.w.update_idletasks()
            self.cv.yview_moveto(at)
        for x in [card, top] + top.winfo_children() + ([] if is_open else card.winfo_children()):
            x.config(cursor="hand2")
            x.bind("<Button-1>", _toggle)

    def _bar_set(self, a, b):
        a, b, h = float(a), float(b), self.bar.winfo_height()
        self.bar.coords("thumb", 1, a * h, 7, b * h if b - a < 0.999 else a * h)

    def _bar_to(self, e=None):
        a, b = self.cv.yview()
        if e is not None and b - a < 0.999:
            self.cv.yview_moveto(max(0.0, e.y / max(self.bar.winfo_height(), 1) - (b - a) / 2))

    def _wheel(self, e=None):
        if e is not None and self.body.winfo_height() > self.cv.winfo_height():
            self.cv.yview_scroll(int(-e.delta / 120), "units")
        return "break"

    def _forum(self):
        from ui.components.forum_window import open_forum_report
        open_forum_report(self.w.master)

    def _close(self):
        _WIN["w"], _WIN["obj"] = None, None
        try:
            self.w.destroy()
        except Exception:
            pass
