"""
ui/pages/guides_page.py - step-by-step guides with ticking (2026-12-18).

RAM, processor, graphics card, disk and XMP. The same steps as on the
website, but here the program looks at this PC first and lights the steps one
by one: CHECKED (green, nothing to tick), TO DO (with this PC's number) or a
box the user ticks. On top: how far you are, what to start with, and the
number before and after.

The texts and the states come from core/guides.py. The checks run on a worker
thread that only puts plain results in a mailbox (ui/bg.py).
"""
from __future__ import annotations

import time
import tkinter as tk
import webbrowser

from utils.fonts import UI as _BODY, HDR as _HDR
from core import guides as G
from ui import bg as _bg
from ui.components.fit import wrap_to_width
from ui.components.slim_scroll import SlimScroll
from ui.pages.activity_memory import PANEL, _blend
from ui.pages.monitoring_deck import CRIT_C, DIM, MUTED, OK_C, SOFT, TEXT, TILE, WARN_C, card, link, soft_button

BG = "#0a0e14"
LINE = "#1a2230"
COLOR = {"ram": "#fbbf24", "cpu": "#3b82f6", "gpu": "#10b981", "disk": "#38bdf8", "xmp": "#a78bfa"}
OFF = "#2a3444"

_TX = {
    "title": {"pl": "Centrum kroków optymalizacyjnych", "en": "Optimization steps center"},
    "sub": {"pl": "Poradniki krok po kroku, z pełnym researchem i testami. Co już w porządku, świeci na zielono, resztę odhaczasz.",
            "en": "Step-by-step guides with thorough research and tests. What is already fine lights up green, you tick off the rest."},
    "opt": {"pl": "Optymalizacja", "en": "Optimization"},
    "again": {"pl": "Sprawdź ponownie", "en": "Check again"},
    "web": {"pl": "Ten poradnik na stronie", "en": "This guide on the website"},
    "tab.ram": {"pl": "RAM", "en": "RAM"}, "tab.cpu": {"pl": "Procesor", "en": "Processor"},
    "tab.gpu": {"pl": "Karta graficzna", "en": "Graphics card"}, "tab.disk": {"pl": "Dysk", "en": "Disk"},
    "tab.xmp": {"pl": "XMP", "en": "XMP"},
    "of": {"pl": "{a} z {b}", "en": "{a} of {b}"},
    "steps": {"pl": "{n} kroków", "en": "{n} steps"},
    "ring": {"pl": "gotowe", "en": "done"},
    "ring_all": {"pl": "wszystko gotowe", "en": "all done"},
    "c_checked": {"pl": "sprawdzone przez program", "en": "checked by the program"},
    "c_yours": {"pl": "odhaczone przez Ciebie", "en": "ticked by you"},
    "c_todo": {"pl": "do zrobienia", "en": "to do"},
    "c_na": {"pl": "nie dotyczy", "en": "does not apply"},
    "looking": {"pl": "Sprawdzam ten komputer: {a} z {b}", "en": "Checking this PC: {a} of {b}"},
    "first": {"pl": "ZACZNIJ OD TEGO", "en": "START WITH THIS"},
    "first_done": {"pl": "Nic więcej nie trzeba. Jeśli komputer działa dobrze, zostaw go w spokoju.",
                   "en": "Nothing more is needed. If the PC works well, leave it alone."},
    "ba": {"pl": "PRZED I PO", "en": "BEFORE AND AFTER"},
    "ba.ram": {"pl": "Zwykłe użycie RAM poza grami", "en": "Usual RAM use outside games"},
    "ba.cpu": {"pl": "Zwykłe użycie procesora poza grami", "en": "Usual processor use outside games"},
    "ba.gpu": {"pl": "Zwykła temperatura karty w grach", "en": "Usual temperature of the card in games"},
    "ba.disk": {"pl": "Wolne miejsce na dysku z Windows", "en": "Free space on the Windows drive"},
    "ba.xmp": {"pl": "Prędkość pamięci", "en": "Speed of the memory"},
    "ba_wait": {"pl": "Czekam na pomiary", "en": "Waiting for measurements"},
    "ba_none": {"pl": "Za mało zapisanej historii. Wynik pojawi się sam.", "en": "Too little recorded history. The result will show up on its own."},
    "ba_before": {"pl": "Tak jest dziś. Zrób krok z listy, a wynik po zmianie pojawi się obok.",
                  "en": "This is today. Do a step from the list and the result will appear next to it."},
    "ba_after": {"pl": "Zmiana z {d}. Zbieram nowe pomiary, potrzebuję około 2 godzin pracy komputera.",
                 "en": "Changed on {d}. Collecting new measurements, about 2 hours of use are needed."},
    "ba_better": {"pl": "Od zmiany z {d} jest lepiej.", "en": "Better since the change of {d}."},
    "ba_same": {"pl": "Od zmiany z {d} prawie bez różnicy.", "en": "Almost no difference since the change of {d}."},
    "ba_worse": {"pl": "Od zmiany z {d} jest gorzej. Mógł zmienić się sposób używania komputera.",
                 "en": "Worse since the change of {d}. The way the PC is used may have changed."},
    "ba_reset": {"pl": "Mierz od dziś", "en": "Measure from today"},
    "ok": {"pl": "SPRAWDZONE", "en": "CHECKED"},
    "fixed": {"pl": "POPRAWIONE {d}", "en": "FIXED {d}"},
    "done": {"pl": "ZROBIONE {d}", "en": "DONE {d}"},
    "todo": {"pl": "DO ZROBIENIA", "en": "TO DO"},
    "na": {"pl": "NIE DOTYCZY", "en": "NOT FOR THIS PC"},
    "wait": {"pl": "sprawdzam…", "en": "checking…"},
    "effect": {"pl": "Zwykły efekt", "en": "Usual effect"},
    "e1": {"pl": "mały", "en": "small"}, "e2": {"pl": "średni", "en": "medium"}, "e3": {"pl": "duży", "en": "big"},
    "measured": {"pl": "Zmierzone: ", "en": "Measured: "},
    "skip": {"pl": "Czego nie robić", "en": "What not to do"},
    "unknown": {"pl": "Tego program nie widzi, więc odhacz samodzielnie, gdy zrobisz.",
                "en": "The program cannot see this one, so tick it yourself when it is done."},
    "seen": {"pl": "Ten krok zaświeci się na zielono bez klikania, gdy odczyt się zmieni.",
             "en": "This step turns green on its own when the reading changes."},
    "win": {"pl": "Otwórz w Windows", "en": "Open in Windows"},
    "go.process": {"pl": "Centrum procesów", "en": "Process Center"},
    "go.startup": {"pl": "Menedżer autostartu", "en": "Startup Manager"},
    "go.programs": {"pl": "Nieużywane programy", "en": "Unused programs"},
    "go.xmp": {"pl": "Poradnik XMP", "en": "XMP guide"},
    "go.upgrade": {"pl": "Co warto wymienić", "en": "What is worth upgrading"},
    "go.fans": {"pl": "Wentylatory", "en": "Fans"},
    "go.drivers": {"pl": "Centrum sterowników", "en": "Driver Center"},
    "go.games": {"pl": "Twoje gry", "en": "Your games"},
    "go.stability": {"pl": "Raport zdrowia", "en": "Health report"},
    "go.cleanup": {"pl": "Oczyszczanie", "en": "Cleanup"},
    "more": {"pl": "Czytaj: {n}", "en": "Read: {n}"},
    "items": {"pl": "Używasz tego rzadko, ale celowo? Kliknij Zostaw, a program przestanie to doradzać.",
              "en": "Used rarely, but on purpose? Click Keep and the program stops bringing it up."},
    "keep": {"pl": "Zostaw", "en": "Keep"},
    "rest": {"pl": "i jeszcze {n}, cała lista jest w oknie niżej", "en": "and {n} more, the whole list is in the window below"},
    "kept": {"pl": "Zostawione przez Ciebie: {n}", "en": "Kept by you: {n}"},
}


def _lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _tx(key, **kw) -> str:
    s = _TX[key][_lang()]
    return s.format(**kw) if kw else s


def _day(ts) -> str:
    return time.strftime("%d.%m", time.localtime(ts))


def _number(v, unit: str) -> str:
    s = f"{v:.1f}".rstrip("0").rstrip(".") if v % 1 else f"{v:.0f}"
    return (s.replace(".", ",") if _lang() == "pl" else s) + unit


def _wrap(lb) -> None:
    """Text as wide as the label itself is laid out (width=1 and fill="x"), so
    neither padding nor a neighbour can cut its last word."""
    wrap_to_width(lb, lb)


def _click(widget, cmd) -> None:
    """A click anywhere on the widget, except on parts with a click of their own."""
    if not getattr(widget, "own_click", False):
        widget.bind("<Button-1>", lambda e=None: cmd())
        try:
            widget.config(cursor="hand2")
        except tk.TclError:
            pass
        for c in widget.winfo_children():
            _click(c, cmd)


class _Mark:
    """The sign at the start of a row: a box to tick, or what the program saw."""
    S = 22

    def __init__(self, parent, bg):
        self.cv = tk.Canvas(parent, width=self.S, height=self.S, bg=bg, highlightthickness=0)
        self.state, self._grow = None, 0

    def set(self, state, animate=False):
        was, self.state = self.state, state
        if animate and state == "done" and was != "done":
            self._step(0.35)
        else:
            self._draw(1.0)

    def _step(self, k):
        if not self.cv.winfo_exists() or self.state != "done":
            return
        self._draw(min(k, 1.0))
        if k < 1.0:
            self.cv.after(22, lambda: self._step(k + 0.16))

    def _draw(self, k):
        cv, s = self.cv, self.S
        cv.delete("all")
        a, b = 2, s - 3
        if self.state in ("ok", "done"):
            m, r = s / 2, (s / 2 - 2) * k
            if self.state == "ok":
                cv.create_oval(m - r, m - r, m + r, m + r, fill=OK_C, outline="")
            else:
                cv.create_rectangle(m - r, m - r, m + r, m + r, fill=OK_C, outline="")
            cv.create_line(6.5, 11.5, 9.7, 14.7, 15.5, 7.5, fill="#04130a", width=2)
        elif self.state == "todo":
            cv.create_oval(a, a, b, b, outline=WARN_C, width=2)
            cv.create_line(s / 2, 6, s / 2, 12, fill=WARN_C, width=2)
            cv.create_oval(s / 2 - 1.5, 14, s / 2 + 1, 16.5, fill=WARN_C, outline="")
        elif self.state == "na":
            cv.create_line(6, s / 2, s - 6, s / 2, fill="#4b5768", width=2)
        else:
            cv.create_rectangle(a, a, b, b, outline="#5b6a80", width=2)


class _Row:
    """One step. The line is always there; the text and buttons are built on the first click."""

    def __init__(self, page, parent, step):
        self.page, self.step, self.lang = page, step, _lang()
        self.r, self.open, self.more = None, False, None
        self.waiting = False
        self.f = tk.Frame(parent, bg=TILE)
        # two steps beside each other (2026-12-19); an opened one grows in its own column
        n = len(parent.winfo_children()) - 1
        for c in (0, 1):
            parent.grid_columnconfigure(c, weight=1, uniform="steps")
        self.f.grid(row=n // 2, column=n % 2, sticky="new", padx=(10, 3) if n % 2 == 0 else (3, 10), pady=(0, 5))
        self.strip = tk.Frame(self.f, bg=OFF, width=3)
        self.strip.pack(side="left", fill="y")
        self.body = tk.Frame(self.f, bg=TILE)
        self.body.pack(side="left", fill="x", expand=True)
        self.line = tk.Frame(self.body, bg=TILE)
        self.line.pack(fill="x", padx=(9, 10), pady=7)
        self.mark = _Mark(self.line, TILE)
        self.mark.cv.pack(side="left", padx=(0, 10))
        self.mark.cv.own_click = True
        self.mark.cv.config(cursor="hand2")
        self.mark.cv.bind("<Button-1>", lambda e=None: self.toggle_tick())
        # a place of its own, so the effect bars of all rows stand in one column
        slot = tk.Frame(self.line, bg=TILE, width=126, height=22)
        slot.pack_propagate(False)
        slot.pack(side="right", padx=(6, 0))
        self.pill = tk.Label(slot, text="", font=(_BODY, 7, "bold"), bg=TILE, fg=MUTED, padx=8, pady=2)
        self.pill.pack(side="right")
        if step.get("effect"):
            self._effect(step["effect"]).pack(side="right", padx=(8, 0))
        else:
            tk.Frame(self.line, bg=TILE, width=19).pack(side="right", padx=(8, 0))
        mid = tk.Frame(self.line, bg=TILE)
        mid.pack(side="left", fill="x", expand=True)
        self.name = tk.Label(mid, text=step["title"][self.lang], font=(_BODY, 10, "bold"), bg=TILE, fg=TEXT,
                             anchor="w", justify="left", width=1)
        self.name.pack(fill="x")
        _wrap(self.name)
        self.said = tk.Label(mid, text="", font=(_BODY, 8), bg=TILE, fg=SOFT, anchor="w", justify="left", width=1)
        _wrap(self.said)
        _click(self.f, self.toggle)

    def _effect(self, n):
        cv = tk.Canvas(self.line, width=19, height=14, bg=TILE, highlightthickness=0)
        for i in range(3):
            h = 4 + i * 4
            cv.create_rectangle(i * 6 + 1, 14 - h, i * 6 + 4, 14, outline="",
                                fill=COLOR[self.page.guide] if i < n else OFF)
        return cv

    def update(self, r, waiting=False, animate=False):
        """r: one row of core.guides.view()."""
        self.r, self.waiting = r, waiting
        st, res = r["state"], r["result"] or {}
        bg = _blend(OK_C, TILE, 0.07) if st in ("ok", "done") else TILE
        if self.f.cget("bg") != bg:
            self._paint(self.f, self.f.cget("bg"), bg)
        self.strip.config(bg={"ok": OK_C, "done": OK_C, "todo": WARN_C}.get(st, OFF))
        self.mark.set(st, animate)
        text, fg = "", MUTED
        if waiting:
            text = _tx("wait")
        elif st == "ok":
            text, fg = (_tx("fixed", d=_day(r["fixed"])) if r["fixed"] else _tx("ok")), "#4ade80"
        elif st == "done":
            text, fg = _tx("done", d=_day(r["ticked"])), "#86efac"
        elif st == "todo":
            text, fg = _tx("todo"), "#fbbf24"
        elif st == "na":
            text = _tx("na")
        self.pill.config(text=text, fg=fg, bg=bg if fg == MUTED else _blend(fg, bg, 0.14))
        self.name.config(fg=MUTED if st == "na" else TEXT)
        said = res.get(self.lang) or ""
        if said:
            self.said.config(text=said, fg="#fbbf24" if st == "todo" or res.get("bad") else
                             "#a7c9b4" if st == "ok" else MUTED if st == "na" else "#9db4d4")
            if not self.said.winfo_manager():
                self.said.pack(fill="x")
        elif self.said.winfo_manager():
            self.said.pack_forget()
        if self.more is not None:
            self._draw_hint()
            self._draw_items()

    def _paint(self, w, old, new):
        try:
            if w.cget("bg") == old:
                w.config(bg=new)
        except tk.TclError:
            pass
        for c in w.winfo_children():
            self._paint(c, old, new)

    def _hint(self):
        st = (self.r or {}).get("state")
        if self.waiting or st in ("ok", "na"):
            return ""
        return _tx("seen") if st == "todo" else _tx("unknown") if st == "open" and not (self.r or {}).get("result") else ""

    def _draw_hint(self):
        n, text = self.step.get("effect"), self._hint()
        if n:
            text = f"{_tx('effect')}: {_tx('e' + str(n))}. {text}"
        self.hint.config(text=text.strip())
        if text and not self.hint.winfo_manager():
            at = {"before": self.buttons} if self.buttons.winfo_manager() else {}
            self.hint.pack(fill="x", pady=(3, 0), **at)
        elif not text:
            self.hint.pack_forget()

    ITEMS = 5

    def _draw_items(self):
        """The programs a step speaks about, each with "Keep"."""
        res = (self.r or {}).get("result") or {}
        rows, kept = res.get("items") or [], res.get("kept") or 0
        want = None if self.waiting or not (rows or kept) else ([x["name"] for x in rows], kept)
        if want == self._items or (want is None and self.waiting):
            return
        self._items = want
        for w in self.items.winfo_children():
            w.destroy()
        if want is None:
            self.items.pack_forget()
            return
        bg = self.items.cget("bg")
        from core.unused_programs import size_text
        for x in rows[:self.ITEMS]:
            f = tk.Frame(self.items, bg=bg)
            f.pack(fill="x", pady=1)
            b = link(f, _tx("keep"), lambda n=x["name"]: self.page.keep_program(n), bg=bg)
            b.pack(side="right", padx=(10, 0))
            tk.Label(f, text=f"{size_text(x['bytes'], self.lang)}  ·  {x[self.lang]}", font=(_BODY, 8), bg=bg, fg=MUTED).pack(side="right")
            tk.Label(f, text=x["name"], font=(_BODY, 9), bg=bg, fg=TEXT, anchor="w", width=1).pack(side="left", fill="x", expand=True)
        last = [_tx("rest", n=len(rows) - self.ITEMS)] if len(rows) > self.ITEMS else []
        last += [_tx("kept", n=kept)] if kept else []
        for text in last + ([_tx("items")] if rows else []):
            lb = tk.Label(self.items, text=text, font=(_BODY, 8), bg=bg, fg=MUTED, anchor="w", justify="left", width=1)
            lb.pack(fill="x", pady=(2, 0))
            _wrap(lb)
        self.items.pack(fill="x", pady=(6, 0), after=self.hint if self.hint.winfo_manager() else self.told)

    def toggle_tick(self):
        st = (self.r or {}).get("state")
        if st in ("open", "done") and not self.waiting:
            self.page.tick(self.step["id"], st == "open")
        else:
            self.toggle()

    def toggle(self, show=None):
        self.open = (not self.open) if show is None else show
        if self.open:
            if self.more is None:
                self._build_more()
            self.more.pack(fill="x", padx=(41, 12), pady=(0, 10))
        elif self.more is not None:
            self.more.pack_forget()

    def _build_more(self):
        bg = self.f.cget("bg")
        self.more = m = tk.Frame(self.body, bg=bg)
        s, lang = self.step, self.lang

        def _text(txt, fg, size=9, pady=0):
            lb = tk.Label(m, text=txt, font=(_BODY, size), bg=bg, fg=fg, anchor="w", justify="left", width=1)
            lb.pack(fill="x", pady=pady)
            _wrap(lb)
            return lb
        self.told = _text(s["text"][lang], SOFT)
        ms = s.get("measured")
        if ms:
            lb = self.told = _text(_tx("measured") + ms[lang] + f" ({ms['site']})", "#8fb3d9", 8, (5, 0))
            lb.config(cursor="hand2")
            lb.bind("<Button-1>", lambda e=None: webbrowser.open(ms["url"]))
        self.hint = _text("", MUTED, 8, (3, 0))
        self.items, self._items = tk.Frame(m, bg=bg), None
        row = self.buttons = tk.Frame(m, bg=bg)
        row.pack(fill="x", pady=(6, 0))
        self._draw_hint()
        go = G.GO.get(s["id"])
        if go and go != self.page.guide:
            soft_button(row, _tx("go." + go) + "  →", lambda: self.page.go(go), COLOR[self.page.guide]).pack(side="left", padx=(0, 8))
        if s.get("open"):
            soft_button(row, _tx("win"), lambda: self.page.open_windows(s["open"]), "#64748b").pack(side="left", padx=(0, 8))
        mo = s.get("more")
        if mo:
            link(row, _tx("more", n=mo[lang]), lambda: self.page.read(mo["slug"]), bg=bg).pack(side="left")
        if not row.winfo_children():
            row.pack_forget()
        self._draw_items()


class GuidesPage:

    def __init__(self, app, parent, guide="ram", step=None):
        self.app, self.lang = app, _lang()
        self.guide, self.results, self.rows, self.heads = None, {}, {}, []
        self.run_no, self.reading = 0, False
        G.forget(visit=True)                # whoever comes back wants to see what changed
        self._behind = set(G.ORDER)         # tabs whose numbers come from an earlier visit
        self._away = None
        self.root = tk.Frame(parent, bg=BG)
        self.root.pack(fill="both", expand=True)
        from ui.components.hero_banner import hero_banner, nav_crumbs
        hero_banner(self.root, _tx("title"), _tx("sub"), stops=["#fbbf24", "#10b981", "#3b82f6"], height=104,
                    crumbs=nav_crumbs(app, _tx("title"), [(_tx("opt"), "optimization")]),
                    buttons=[(_tx("again"), self.again, True), (_tx("web"), lambda: self.read(None), False)])
        self._tabs()
        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=(14, 4), pady=(8, 8))
        self.cv = tk.Canvas(outer, bg=BG, highlightthickness=0)
        sb = SlimScroll(outer, self.cv.yview, BG)
        self.body = tk.Frame(self.cv, bg=BG)
        win = self.cv.create_window((0, 0), window=self.body, anchor="nw")
        self.cv.bind("<Configure>", lambda e=None: self.cv.itemconfigure(win, width=e.width))
        self.body.bind("<Configure>", lambda e=None: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True, padx=(0, 6))
        self.cv.bind_all("<MouseWheel>", self._wheel)
        self.root.bind("<Destroy>", lambda e=None: setattr(self, "run_no", -1), add="+")
        self.show(guide if guide in G.load() else "ram", step)

    def _wheel(self, e=None):
        if e is not None and self.cv.winfo_exists() and self.body.winfo_height() > self.cv.winfo_height():
            self.cv.yview_scroll(int(-e.delta / 120) * 2, "units")

    # ── tabs ─────────────────────────────────────────────────────────────
    def _tabs(self):
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=14, pady=(10, 0))
        self.tab = {}
        for i, g in enumerate(G.ORDER):
            f = tk.Frame(bar, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            bar.grid_columnconfigure(i, weight=1, uniform="t")
            n = tk.Label(f, text=_tx("tab." + g), font=(_HDR, 10, "bold"), bg=PANEL, fg=SOFT, anchor="w", width=1)
            n.pack(fill="x", padx=11, pady=(6, 0))
            c = tk.Label(f, text="", font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w", width=1)
            c.pack(fill="x", padx=11)
            b = tk.Canvas(f, height=3, bg=OFF, highlightthickness=0)
            b.pack(fill="x", padx=11, pady=(4, 8))
            b.share = 0.0
            b.bind("<Configure>", lambda e=None, b=b, g=g: self._bar(b, g))
            _click(f, lambda g=g: self.show(g))
            self.tab[g] = (f, n, c, b)

    def _bar(self, b, g, share=None):
        if share is not None:
            b.share = share
        b.delete("all")
        if b.share:
            b.create_rectangle(0, 0, b.winfo_width() * b.share, 4, fill=COLOR[g], outline="")

    def _draw_tabs(self):
        for g, (f, n, c, b) in self.tab.items():
            on = g == self.guide
            bg = _blend(COLOR[g], PANEL, 0.13) if on else PANEL
            f.config(bg=bg, highlightbackground=COLOR[g] if on else LINE)
            n.config(bg=bg, fg="#ffffff" if on else SOFT)
            c.config(bg=bg)
            k = self._view if on and not self.reading else G.counts(g)
            if k:
                c.config(text=_tx("of", a=k["done"], b=k["total"]))
                self._bar(b, g, k["done"] / max(1, k["total"]))
            else:
                c.config(text=_tx("steps", n=len(G.load()[g]["steps"])))
                self._bar(b, g, 0)

    # ── one guide ────────────────────────────────────────────────────────
    def show(self, guide, step=None):
        if guide == self.guide and step is None:
            return
        self.guide, self.data = guide, G.load()[guide]
        self.app._guides_open = guide
        self.results, self.rows, self.heads = {}, {}, []
        for w in self.body.winfo_children():
            w.destroy()
        self._view = G.view(guide, {})
        self._top()
        for i, st in enumerate(self._view["stages"]):
            self._stage(i, st)
        self._skip()
        self.cv.yview_moveto(0)
        self._read()
        if step:
            self.jump(step)

    def _top(self):
        from ui.components.arc_gauge import ArcGauge
        col = COLOR[self.guide]
        self.intro = tk.Label(self.body, text=self.data["intro"][self.lang], font=(_BODY, 9), bg=BG, fg="#a9b5c6",
                              anchor="w", justify="left", width=1)
        self.intro.pack(fill="x", pady=(2, 8))
        _wrap(self.intro)
        row = tk.Frame(self.body, bg=BG)
        row.pack(fill="x", pady=(0, 10))
        for i, w in enumerate((30, 40, 30)):
            row.grid_columnconfigure(i, weight=w, uniform="top")
        a = card(row, col)
        a.grid(row=0, column=0, sticky="nsew")
        g = tk.Frame(a, bg=PANEL)
        g.pack(fill="both", expand=True, padx=10, pady=(8, 6))
        self.ring = ArcGauge(g, 104, PANEL)
        self.ring.cv.pack(side="left")
        self.legend = tk.Frame(g, bg=PANEL)
        self.legend.pack(side="left", fill="x", expand=True, padx=(8, 0))
        b = card(row, WARN_C)
        b.grid(row=0, column=1, sticky="nsew", padx=8)
        self._cap(b, _tx("first"), "#fcd34d")
        self.first = tk.Frame(b, bg=PANEL)
        self.first.pack(fill="both", expand=True, padx=10, pady=(2, 8))
        c = card(row, "#14b8a6")
        c.grid(row=0, column=2, sticky="nsew")
        self._cap(c, _tx("ba"), "#5eead4")
        self.ba = tk.Frame(c, bg=PANEL)
        self.ba.pack(fill="both", expand=True, padx=12, pady=(0, 8))

    @staticmethod
    def _cap(parent, text, fg):
        tk.Label(parent, text=text, font=(_HDR, 9, "bold"), bg=PANEL, fg=fg, anchor="w").pack(fill="x", padx=12, pady=(7, 2))

    def _stage(self, i, st):
        box = tk.Frame(self.body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        box.pack(fill="x", pady=(0, 8))
        h = {"open": True, "box": box, "stage": st["stage"], "count": None}
        if st["stage"]:
            top = tk.Frame(box, bg=PANEL)
            top.pack(fill="x", padx=12, pady=9)
            h["arrow"] = tk.Label(top, text="▾", font=(_BODY, 10), bg=PANEL, fg=MUTED, width=2)
            h["arrow"].pack(side="left")
            h["count"] = tk.Label(top, text="", font=(_HDR, 10, "bold"), bg=PANEL, fg=MUTED)
            h["count"].pack(side="right")
            h["todo"] = tk.Label(top, text="", font=(_BODY, 8, "bold"), bg=PANEL, fg="#fbbf24")
            h["todo"].pack(side="right", padx=(0, 12))
            tk.Label(top, text=f"{i + 1}. {st['stage']['title'][self.lang]}", font=(_HDR, 11, "bold"), bg=PANEL,
                     fg=TEXT).pack(side="left", padx=(4, 10))
            tk.Label(top, text=st["stage"]["time"][self.lang], font=(_BODY, 8), bg=PANEL, fg=DIM).pack(side="left")
            _click(top, lambda h=h: self.fold(h))
        h["rows"] = tk.Frame(box, bg=PANEL)
        h["rows"].pack(fill="x", pady=(0 if st["stage"] else 10, 5))
        for r in st["rows"]:
            row = _Row(self, h["rows"], r["step"])
            row.stage = i
            self.rows[r["step"]["id"]] = row
        self.heads.append(h)
        # a long guide opens on its first stage, the rest is one click away
        if i and len(self.data["steps"]) > 10:
            self.fold(h, False)

    def fold(self, h, show=None):
        h["open"] = (not h["open"]) if show is None else show
        if h["open"]:
            h["rows"].pack(fill="x", pady=(0, 5))
        else:
            h["rows"].pack_forget()
        h["arrow"].config(text="▾" if h["open"] else "▸")

    def _skip(self):
        box = tk.Frame(self.body, bg=_blend(CRIT_C, PANEL, 0.05), highlightthickness=1,
                       highlightbackground=_blend(CRIT_C, LINE, 0.3))
        box.pack(fill="x", pady=(0, 8))
        text = self.data["skip"][self.lang]
        head, _, rest = text.partition(": ")
        bg = box.cget("bg")
        tk.Label(box, text=_tx("skip") if self.guide != "xmp" else head, font=(_HDR, 10, "bold"), bg=bg, fg="#fca5a5",
                 anchor="w").pack(fill="x", padx=14, pady=(8, 0))
        at = next((i for i, c in enumerate(rest) if c.isalpha()), 0)
        rest = rest[:at] + rest[at:at + 1].upper() + rest[at + 1:]
        lb = tk.Label(box, text=rest, font=(_BODY, 9), bg=bg, fg=SOFT, anchor="w", justify="left", width=1)
        lb.pack(fill="x", padx=14, pady=(2, 10))
        _wrap(lb)

    # ── reading this PC ──────────────────────────────────────────────────
    def _read(self):
        from core.guide_checks import CHECKS
        self.run_no += 1
        self.reading = True
        no, guide, box, live = self.run_no, self.guide, _bg.Mailbox(), {"on": True}
        behind = set(self._behind)
        self._live, old = live, getattr(self, "_live", None)
        if old:
            old["on"] = False               # a reading for another tab stops after its step
        self._wait = {i for i in self.rows if i in CHECKS}
        self._total = len(self._wait)

        def _work():
            G.run(guide, lambda i, r: box.put((i, r)), stop=lambda: not live["on"])
            box.put((None, G.before_after(guide) if live["on"] else None))
            # then the other tabs, so their numbers are from today as well (2026-12-20)
            for g in [x for x in G.ORDER if x != guide and x in behind]:
                G.run(g, stop=lambda: not live["on"], light=True)
                if not live["on"]:
                    return
                box.put(("tab", g))

        def _got(item):
            if no != self.run_no:
                return
            i, r = item
            if i == "tab":
                self._behind.discard(r)
                self._draw_tabs()
                return
            if i is None:
                self.reading, self._wait = False, set()
                self._behind.discard(guide)
                self._draw_before_after(r)
            else:
                self.results[i] = r
                self._wait.discard(i)
            self.refresh(only=i)
        import threading
        # the page is drawn first, then the reading starts
        self.body.after(150, lambda: threading.Thread(target=_work, name="guides", daemon=True).start())
        _bg.watch(self.body, box, _got)
        self._draw_before_after(None)
        self.refresh()

    def again(self):
        G.forget()
        self._behind = set(G.ORDER)
        self._read()

    # ── the user went to change something and came back ───────────────────
    def open_windows(self, target):
        if G.open_target(target):
            self._left()

    def _left(self):
        """Another window has the answer to a step now: read again on return."""
        first, self._away = self._away is None, {"at": time.time(), "gone": False}
        if first:
            self.body.after(700, self._back)

    def _back(self):
        away = self._away
        if away is None or self.run_no < 0 or not self.root.winfo_exists():
            return
        try:
            f = self.root.focus_displayof()
            here = f is not None and f.winfo_toplevel() is self.root.winfo_toplevel()
        except (KeyError, tk.TclError):
            here = False
        if here and away["gone"]:
            self._away = None
            G.forget(visit=True)
            self._behind = set(G.ORDER)
            self._read()
            return
        away["gone"] = away["gone"] or not here
        if time.time() - away["at"] < 1800:
            self.body.after(700, self._back)
        else:
            self._away = None

    def keep_program(self, name):
        """"Keep": this one stays, and the steps about unused programs look again."""
        from core import kept_programs
        guide, steps = self.guide, [i for i in ("ram.uninstall", "disk.apps") if i in self.rows]

        def _work():
            kept_programs.keep(name)
            G.drop("ram.uninstall", "disk.apps")
            return {i: G.check(i) for i in steps}

        def _done(got):
            if guide != self.guide:
                return
            self.results.update(got)
            for i in got:
                self.refresh(only=i, animate=i)
            if not self.reading:
                G.remember_counts(guide, self._view)
        _bg.run(self.body, _work, _done)

    def refresh(self, only=None, animate=None):
        v = self._view = G.view(self.guide, self.results)
        for r in v["rows"]:
            i = r["step"]["id"]
            if only is None or i == only:
                self.rows[i].update(r, waiting=i in self._wait, animate=i == animate)
        for h, st in zip(self.heads, v["stages"]):
            if h["count"] is not None:
                full = st["done"] == st["total"]
                h["count"].config(text=_tx("of", a=st["done"], b=st["total"]), fg=OK_C if full else MUTED)
                h["todo"].config(text=f"{_tx('c_todo')}: {st['todo']}" if st["todo"] else "")
                h["box"].config(highlightbackground=_blend(OK_C, LINE, 0.55) if full else LINE)
        share = v["done"] / max(1, v["total"])
        self.ring.set(share, OK_C if share >= 1 else COLOR[self.guide], None, f"{v['done']}/{v['total']}", _tx("ring"))
        self._draw_legend(v)
        self._draw_first(v)
        self._draw_tabs()

    def _draw_legend(self, v):
        want = [(OK_C, v["checked"], _tx("c_checked")), ("#86efac", v["yours"], _tx("c_yours")),
                (WARN_C, v["todo"], _tx("c_todo")), ("#4b5768", v["na"], _tx("c_na"))]
        rows = [x for x in want if x[1]]
        if self.reading:
            rows = rows[:3] + [(None, "", _tx("looking", a=self._total - len(self._wait), b=self._total))]
        if getattr(self.legend, "shown", None) == rows:
            return
        self.legend.shown = rows
        for w in self.legend.winfo_children():
            w.destroy()
        for col, n, text in rows:
            f = tk.Frame(self.legend, bg=PANEL)
            f.pack(fill="x", pady=1)
            if col:
                tk.Label(f, text=str(n), font=(_HDR, 11, "bold"), bg=PANEL, fg=col, width=2, anchor="e").pack(
                    side="left", anchor="n")
            lb = tk.Label(f, text=text, font=(_BODY, 8), bg=PANEL, fg=SOFT if col else MUTED, anchor="w",
                          justify="left", width=1)
            lb.pack(side="left", fill="x", expand=True, padx=(5, 0), pady=(3, 0))
            _wrap(lb)

    def _draw_first(self, v):
        want = [(r["step"]["id"], r["state"]) for r in v["first"]] if not self.reading or v["todo"] else ["wait"]
        if getattr(self.first, "shown", None) == want:
            return
        self.first.shown = want
        for w in self.first.winfo_children():
            w.destroy()
        if want == ["wait"] or not want:
            lb = tk.Label(self.first, text=_tx("wait") if want else _tx("first_done"), font=(_BODY, 9), bg=PANEL,
                          fg=MUTED if want else "#86efac", anchor="w", justify="left", width=1)
            lb.pack(fill="x", padx=2, pady=4)
            _wrap(lb)
            return
        for n, r in enumerate(v["first"], 1):
            s = r["step"]
            f = tk.Frame(self.first, bg=TILE)
            f.pack(fill="x", pady=(0, 4))
            tk.Label(f, text=str(n), font=(_HDR, 11, "bold"), bg=TILE, fg=WARN_C if r["state"] == "todo" else MUTED,
                     width=2).pack(side="left", padx=(6, 2))
            tk.Label(f, text="›", font=(_HDR, 12), bg=TILE, fg=MUTED).pack(side="right", padx=8)
            lb = tk.Label(f, text=s["title"][self.lang], font=(_BODY, 9, "bold"), bg=TILE, fg=TEXT, anchor="w",
                          justify="left", width=1)
            lb.pack(side="left", fill="x", expand=True, pady=4)
            _wrap(lb)
            _click(f, lambda i=s["id"]: self.jump(i))

    def _draw_before_after(self, d):
        for w in self.ba.winfo_children():
            w.destroy()
        unit = G.UNIT[self.guide]

        def _small(text, fg=MUTED):
            lb = tk.Label(self.ba, text=text, font=(_BODY, 8), bg=PANEL, fg=fg, anchor="w", justify="left", width=1)
            lb.pack(fill="x")
            _wrap(lb)
        _small(_tx("ba." + self.guide), SOFT)
        if d is None or d["before"] is None:
            _small(_tx("ba_wait") if d is None else _tx("ba_none"))
            return
        row = tk.Frame(self.ba, bg=PANEL)
        row.pack(fill="x", pady=(1, 1))
        done = d["after"] is not None
        col = {True: OK_C, False: WARN_C, None: TEXT}[d["better"]]
        tk.Label(row, text=_number(d["before"], unit), font=(_HDR, 13 if done else 18, "bold"), bg=PANEL,
                 fg=MUTED if done else TEXT).pack(side="left", anchor="s")
        if done:
            tk.Label(row, text=" → ", font=(_HDR, 12), bg=PANEL, fg=MUTED).pack(side="left", anchor="s")
            tk.Label(row, text=_number(d["after"], unit), font=(_HDR, 18, "bold"), bg=PANEL, fg=col).pack(side="left", anchor="s")
        if not d["changed"]:
            _small(_tx("ba_before"))
            return
        day = _day(d["changed"])
        _small(_tx("ba_after" if not done else {True: "ba_better", False: "ba_worse", None: "ba_same"}[d["better"]], d=day),
               col if done and d["better"] is not None else MUTED)
        link(self.ba, _tx("ba_reset"), self._measure_again).pack(anchor="w", pady=(2, 0))

    def _measure_again(self):
        guide = self.guide
        _bg.run(self.body, lambda: (G.restart_measuring(guide), G.before_after(guide))[1], self._draw_before_after)

    # ── what the user does ───────────────────────────────────────────────
    def tick(self, step_id, on):
        G.tick(step_id, on)
        self.refresh(only=step_id, animate=step_id)
        guide, v = self.guide, self._view
        if not self.reading:
            G.remember_counts(guide, v)
        _bg.run(self.body, lambda: G.before_after(guide), self._draw_before_after)

    def jump(self, step_id):
        row = self.rows.get(step_id)
        if row is None:
            return
        h = self.heads[row.stage]
        if h["stage"] and not h["open"]:
            self.fold(h, True)
        row.toggle(True)
        self.body.update_idletasks()
        y = row.f.winfo_rooty() - self.body.winfo_rooty()
        self.cv.yview_moveto(max(0, y - 60) / max(1, self.body.winfo_reqheight()))

    def read(self, slug):
        from hck_gpt.guide_links import url_for
        webbrowser.open(url_for(slug or self.data["guide"], self.lang))

    def go(self, where):
        if where in G.ORDER:
            self.show(where)
        else:
            if where in ("process", "programs"):    # a window of its own, this page stays
                self._left()
            go_to(self.app, where, self.guide)


def go_to(app, where, part=None) -> None:
    """One of the places a step or a finding leads to."""
    if where == "process":
        app.open_process_center()
    elif where == "programs":
        from ui.components.programs_window import open_programs
        open_programs(app.root)
    elif where == "upgrade":
        app.open_upgrade_readiness(part if part in ("ram", "cpu", "gpu") else None)
    elif where == "drivers":
        app.open_driver_center()
    else:
        app._open_page_fresh({"startup": "startup_manager", "fans": "fan_control", "games": "profile",
                              "stability": "health_report", "cleanup": "cleanup"}[where])


def open_guide(app, guide="ram", step=None) -> None:
    """Open a guide from anywhere: a tile, the health report, hck_GPT."""
    app._guides_open, app._guides_step = guide, step
    app._open_page_fresh("step_guides")


def build_guides_page(app, parent) -> GuidesPage:
    step, app._guides_step = getattr(app, "_guides_step", None), None
    return GuidesPage(app, parent, getattr(app, "_guides_open", None) or "ram", step)
