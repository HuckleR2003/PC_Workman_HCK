"""
ui/components/finding_window.py - a finding that opens (2026-12-18)
===================================================================
Every line like "RAM 8 GB is usually 81% full" lights up under the mouse and
opens a small window: what it is, why, what to do (with buttons that go there),
the events behind it, the guide with ticking, hck_GPT, and IGNORE where a
finding may be left alone.

    finding_row(parent, app, finding, text, on_change)   the line itself
    open_finding(app, finding, on_change)                the window
    ignored_line(parent, findings, app, on_change, bg)   "1 thing ignored"

The words come from core/finding_info.py, the rules of ignoring from
core/ignored.py. The Windows log is read on a worker thread; the window is
there at once and fills in what the log adds.
"""
from __future__ import annotations

import tkinter as tk

from ui.components.fit import wrap_to_width
from utils.fonts import UI as _BODY, HDR as _HDR

BG, PANEL, HOVER, LINE = "#0a0e14", "#0f141c", "#1b2333", "#1f2937"
TEXT, MUTED, GREEN, VIOLET = "#e5e7eb", "#8d97a8", "#34d399", "#a78bfa"
SEV = {2: "#f87171", 1: "#fbbf24", 0: "#34d399"}
IGNORED = "#7c8aa5"
_WIN = {"obj": None}

_TX = {
    "what": {"pl": "CO TO JEST", "en": "WHAT IT IS"},
    "why": {"pl": "DLACZEGO", "en": "WHY"},
    "todo": {"pl": "CO ZROBIĆ", "en": "WHAT TO DO"},
    "events": {"pl": "ZDARZENIA", "en": "EVENTS"},
    "guide": {"pl": "Poradnik krok po kroku", "en": "Step-by-step guide"},
    "ask": {"pl": "Zapytaj hck_GPT", "en": "Ask hck_GPT"},
    "ignore": {"pl": "IGNORUJ", "en": "IGNORE"},
    "restore": {"pl": "PRZYWRÓĆ", "en": "BRING BACK"},
    "is_ignored": {"pl": "Zignorowane przez Ciebie", "en": "Ignored by you"},
    "done": {"pl": "Zignorowane. Wynik zdrowia policzy się od nowa.", "en": "Ignored. The health score will be counted again."},
    "back": {"pl": "Przywrócone. Znów liczy się do wyniku.", "en": "Brought back. It counts again."},
    "more": {"pl": "i {n} wcześniejszych", "en": "and {n} earlier"},
    "sev": {2: {"pl": "DO NAPRAWY", "en": "TO FIX"}, 1: {"pl": "WARTO POPRAWIĆ", "en": "WORTH IMPROVING"},
            0: {"pl": "W PORZĄDKU", "en": "FINE"}, "once": {"pl": "DO SPRAWDZENIA", "en": "TO CHECK"}},
    "n_ignored": {"pl": ("{n} rzecz zignorowana", "{n} rzeczy zignorowane", "{n} rzeczy zignorowanych"),
                  "en": ("{n} thing ignored", "{n} things ignored", "{n} things ignored")},
}
# what ignoring means for each kind, said before the click
_TIP = {
    "event": {"pl": ("Zignorujesz tylko to jedno zdarzenie.", "Gdy pojawi się następne, znów będą widoczne oba.",
                     "Wynik zdrowia wzrośnie, ale pokaże, że coś jest zignorowane."),
              "en": ("Only this one event is ignored.", "When another one comes, both are visible again.",
                     "The health score goes up, but it shows that something is ignored.")},
    "gpu_driver": {"pl": ("Zostawiasz ten sterownik celowo.", "Przypomnę za pół roku."),
                   "en": ("You keep this driver on purpose.", "You will be reminded in half a year.")},
    "startup_heavy": {"pl": ("Te programy mają startować z Windows.", "Wróci, gdy dojdzie kolejny ciężki program."),
                      "en": ("These programs are meant to start with Windows.", "It comes back when another heavy one is added.")},
    "process_up": {"pl": ("Wiesz, skąd to większe zużycie.", "Wróci za 30 dni albo gdy program weźmie o połowę więcej."),
                   "en": ("You know where the higher use comes from.", "It comes back in 30 days, or when it takes half as much again.")},
}
_GO = {
    "process": {"pl": "Centrum procesów", "en": "Process Center"}, "startup": {"pl": "Autostart", "en": "Startup"},
    "cleanup": {"pl": "Oczyszczanie", "en": "Cleanup"}, "programs": {"pl": "Programy", "en": "Programs"},
    "upgrade": {"pl": "Co pasuje", "en": "What fits"}, "drivers": {"pl": "Sterowniki", "en": "Drivers"},
    "games": {"pl": "Ostatnie gry", "en": "Last games"}, "guide": {"pl": "Poradnik", "en": "Guide"},
    "win": {"pl": "Otwórz w Windows", "en": "Open in Windows"}, "shutdowns": {"pl": "Pokaż", "en": "Show"},
    "forum": {"pl": "Raport", "en": "Report"},
}


def _lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _tx(key, lang=None, **kw) -> str:
    s = _TX[key][lang or _lang()]
    return s.format(**kw) if kw else s


def count_text(n: int, lang: str | None = None) -> str:
    """"1 rzecz zignorowana", "2 rzeczy zignorowane", "5 rzeczy zignorowanych"."""
    one, few, many = _TX["n_ignored"][lang or _lang()]
    form = one if n == 1 else few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many
    return form.format(n=n)


def _label(parent, text, size=9, fg=TEXT, bold=False, bg=PANEL, font=_BODY):
    """A text as wide as the room it gets, wrapped to it."""
    lb = tk.Label(parent, text=text, font=(font, size, "bold") if bold else (font, size), bg=bg, fg=fg,
                  anchor="w", justify="left", width=1)
    wrap_to_width(lb, lb)
    return lb


def _button(parent, text, cmd, bg="#1e2740", fg="#dbe4f5", hot="#2c3960", size=8):
    b = tk.Label(parent, text=text, font=(_BODY, size, "bold"), bg=bg, fg=fg, padx=10, pady=4, cursor="hand2")
    b.bind("<Button-1>", lambda e=None: cmd())
    b.bind("<Enter>", lambda e=None: b.config(bg=hot))
    b.bind("<Leave>", lambda e=None: b.config(bg=bg))
    return b


# ── the line ──────────────────────────────────────────────────────────────────
def finding_row(parent, app, f: dict, text: str, on_change=None, size=9, bg=PANEL, padx=8):
    """One finding as a button as wide as its list. Returns the row."""
    sev = f.get("sev", 0)
    row = tk.Frame(parent, bg=bg, cursor="hand2")
    row.pack(fill="x", padx=padx, pady=1)
    edge = tk.Frame(row, bg=bg, width=3)
    edge.pack(side="left", fill="y")
    col = IGNORED if f.get("ignored") else SEV.get(sev, MUTED)
    dot = tk.Label(row, text="●", font=(_BODY, size), bg=bg, fg=col)
    dot.pack(side="left", anchor="n", padx=(3, 0), pady=2)
    arrow = tk.Label(row, text="›", font=(_HDR, size + 3, "bold"), bg=bg, fg="#3b475c")
    arrow.pack(side="right", padx=(4, 6))
    lb = _label(row, text, size, TEXT if sev else MUTED, bg=bg)
    lb.pack(side="left", fill="x", expand=True, padx=(4, 0), pady=2)
    parts = (row, dot, arrow, lb)

    def _paint(on):
        for w in parts:
            w.config(bg=HOVER if on else bg)
        edge.config(bg=col if on else bg)
        arrow.config(fg="#ffffff" if on else "#3b475c")
    for w in (*parts, edge):
        w.bind("<Enter>", lambda e=None: _paint(True))
        w.bind("<Leave>", lambda e=None: _paint(False))
        w.bind("<Button-1>", lambda e=None: open_finding(app, f, on_change))
    row.finding = f
    return row


def ignored_line(parent, findings, app, on_change=None, bg=PANEL, size=8):
    """"1 thing ignored ›": opens the newest of them. None when there is none."""
    gone = [f for f in findings or [] if f.get("ignored")]
    if not gone:
        return None
    lb = tk.Label(parent, text=count_text(len(gone)) + " ›", font=(_BODY, size, "bold"), bg=bg, fg=IGNORED, cursor="hand2")
    lb.bind("<Enter>", lambda e=None: lb.config(fg=TEXT))
    lb.bind("<Leave>", lambda e=None: lb.config(fg=IGNORED))
    lb.bind("<Button-1>", lambda e=None: open_finding(app, gone[0], on_change))
    return lb


# ── the window ────────────────────────────────────────────────────────────────
def open_finding(app, f: dict, on_change=None):
    old = _WIN["obj"]
    if old is not None:
        old.close()
    _WIN["obj"] = FindingWindow(app, f, on_change)
    return _WIN["obj"]


def open_by_key(app, key: str) -> None:
    """From a link in the chat: the finding as it is now. Nothing opens when
    it is gone in the meantime."""
    from core.pc_insight import findings
    from ui import bg
    bg.run(_root_of(app), findings, lambda fs: next(
        (open_finding(app, f) for f in fs if link_key(f) == key), None), name="finding-link")


def link_key(f: dict) -> str:
    d = f.get("data") or {}
    more = {"process_up": d.get("name"), "guide_step": d.get("step"), "usage_up": d.get("comp")}.get(f["code"])
    return f"{f['code']}:{more}" if more else f["code"]


def _root_of(app):
    return getattr(app, "root", None) or tk._default_root


def _read(f: dict, lang: str) -> dict:
    """Worker thread: what the Windows log adds, and whether it can be ignored."""
    from core import ignored
    from core.finding_info import info
    hw = off = None
    if f["code"] == "hw_errors":
        from core.hw_events import details
        hw = details(30)
        try:
            from core.shutdown_story import stories
            off = [s["boot"] for s in stories(30) or []]
        except Exception:
            off = None
    return {"info": info(f, lang, hw, off), "can": ignored.can_ignore(f, hw)}


class FindingWindow:
    W = 700

    def __init__(self, app, f, on_change=None):
        self.app, self.f, self.on_change, self.lang = app, dict(f), on_change, _lang()
        self.can = False
        root = _root_of(app)
        w = self.w = tk.Toplevel(root)
        w.withdraw()
        w.title("PC Workman")
        w.configure(bg=BG)
        w.minsize(480, 300)
        w.protocol("WM_DELETE_WINDOW", self.close)
        w.bind("<Escape>", lambda e=None: self.close())
        tk.Frame(w, bg=self._col(), height=3).pack(fill="x")
        self.head = tk.Frame(w, bg=BG)
        self.head.pack(fill="x", padx=18, pady=(14, 8))
        self.foot = tk.Frame(w, bg="#0d121b")
        self.foot.pack(side="bottom", fill="x")
        mid = tk.Frame(w, bg=BG)
        mid.pack(fill="both", expand=True, padx=(18, 8), pady=(0, 6))
        from ui.components.slim_scroll import SlimScroll
        cv = self.cv = tk.Canvas(mid, bg=BG, highlightthickness=0, height=100)
        bar = SlimScroll(mid, cv.yview, bg=BG)
        bar.pack(side="right", fill="y", padx=(4, 0))
        cv.pack(side="left", fill="both", expand=True)
        cv.configure(yscrollcommand=bar.set)
        self.body = tk.Frame(cv, bg=BG)
        item = cv.create_window(0, 0, window=self.body, anchor="nw")
        cv.bind("<Configure>", lambda e=None: cv.itemconfigure(item, width=max(1, cv.winfo_width())))
        self.body.bind("<Configure>", lambda e=None: cv.configure(scrollregion=(0, 0, 1, self.body.winfo_reqheight())))
        w.bind("<MouseWheel>", self._wheel)
        from core.finding_info import info
        self._draw(info(self.f, self.lang))
        self._size(root)
        w.deiconify()
        w.lift()
        w.after(60, lambda: self._size(None))     # a hidden window has not wrapped its texts yet
        from ui import bg
        bg.run(w, lambda: _read(self.f, self.lang), self._got, name="finding")

    def _got(self, r):
        self.can = r["can"]
        if r["info"] != self.i:
            self._draw(r["info"])
            self._size(None)
        else:
            self._footer()
            self._size(None)

    def _col(self):
        return IGNORED if self.f.get("ignored") else SEV.get(self.f.get("sev", 0), MUTED)

    def _wheel(self, e=None):
        if e is not None and self.body.winfo_reqheight() > self.cv.winfo_height():
            self.cv.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"                           # the page behind the window stays where it is

    def _size(self, root):
        """As tall as the text needs, inside the screen; next to nothing else moves."""
        w = self.w
        x = y = None
        if root is not None:
            try:
                x = root.winfo_rootx() + (root.winfo_width() - self.W) // 2
                y = root.winfo_rooty() + 40
            except tk.TclError:
                pass
            w.geometry(f"{self.W}x420" + (f"+{max(0, x)}+{max(0, y)}" if x is not None else ""))
        for _ in range(3):                       # the texts wrap to the width they get
            w.update_idletasks()
        need = self.head.winfo_reqheight() + self.body.winfo_reqheight() + self.foot.winfo_reqheight() + 40
        height = max(300, min(need, w.winfo_screenheight() - 160, 680))
        w.geometry(f"{max(self.W, w.winfo_width())}x{height}")

    # ── what is in it ─────────────────────────────────────────────────────────
    def _card(self, key):
        c = tk.Frame(self.body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        c.pack(fill="x", pady=(0, 8))
        tk.Label(c, text=_tx(key, self.lang), font=(_BODY, 8, "bold"), bg=PANEL, fg=MUTED, anchor="w").pack(
            fill="x", padx=14, pady=(9, 2))
        return c

    def _draw(self, i):
        self.i = i
        for p in (self.head, self.body):
            for c in p.winfo_children():
                c.destroy()
        d = self.f.get("data") or {}
        # one record is a thing to look at; "to fix" would say more than is known
        once = self.f["code"] == "hw_errors" and (d.get("whea") or 0) + (d.get("bsod") or 0) == 1
        pill = _tx("is_ignored", self.lang) if self.f.get("ignored") else \
            _TX["sev"]["once" if once else self.f.get("sev", 0)][self.lang]
        tk.Label(self.head, text=pill.upper(), font=(_BODY, 7, "bold"), bg="#151c28", fg=self._col(), padx=8, pady=3).pack(
            side="right", anchor="n", padx=(10, 0), pady=(4, 0))
        _label(self.head, i["title"], 15, "#ffffff", True, BG, _HDR).pack(side="left", fill="x", expand=True)

        c = self._card("what")
        _label(c, i["what"], 10).pack(fill="x", padx=14, pady=(0, 10))
        if i["events"]:
            c = self._card("events")
            from core.finding_info import when
            for ts, text in i["events"][:5]:
                r = tk.Frame(c, bg=PANEL)
                r.pack(fill="x", padx=14, pady=1)
                tk.Label(r, text=when(ts, self.lang), font=(_BODY, 9, "bold"), bg=PANEL, fg=self._col()).pack(side="left", anchor="n")
                _label(r, text, 9).pack(side="left", fill="x", expand=True, padx=(10, 0))
            if len(i["events"]) > 5:
                _label(c, _tx("more", self.lang, n=len(i["events"]) - 5), 8, MUTED).pack(fill="x", padx=14)
            tk.Frame(c, bg=PANEL, height=8).pack()
        if i["why"]:
            c = self._card("why")
            for text in i["why"]:
                _label(c, text, 9).pack(fill="x", padx=14, pady=(0, 5))
            tk.Frame(c, bg=PANEL, height=4).pack()
        if i["todo"]:
            c = self._card("todo")
            for n, (text, action) in enumerate(i["todo"], 1):
                r = tk.Frame(c, bg=PANEL)
                r.pack(fill="x", padx=14, pady=3)
                tk.Label(r, text=str(n), font=(_HDR, 11, "bold"), bg=PANEL, fg="#fbbf24" if self.f.get("sev") else GREEN,
                         width=2, anchor="w").pack(side="left", anchor="n")
                if action:
                    kind, target = action
                    name = _GO[target if kind in ("page", "window") else kind][self.lang]
                    _button(r, name + " ›", lambda a=action: self.do(a)).pack(side="right", anchor="n", padx=(12, 0))
                _label(r, text, 9).pack(side="left", fill="x", expand=True, pady=(2, 0))
            tk.Frame(c, bg=PANEL, height=7).pack()
        self._footer()

    def _footer(self, said=""):
        for c in self.foot.winfo_children():
            c.destroy()
        row = tk.Frame(self.foot, bg="#0d121b")
        row.pack(fill="x", padx=18, pady=10)
        if self.i["guide"]:
            _button(row, _tx("guide", self.lang), lambda: self.do(("guide", self.i["guide"][0]), self.i["guide"][1]),
                    "#065f46", "#ffffff", "#0b7a5b", 9).pack(side="left", padx=(0, 8))
        if self.i["ask"] and getattr(self.app, "gpt_panel", None) is not None:
            _button(row, _tx("ask", self.lang), self.ask, "#4c1d95", "#ffffff", "#5b21b6", 9).pack(side="left")
        if self.f.get("ignored"):
            _button(row, _tx("restore", self.lang), self.restore, "#1b2436", "#cbd5e1", "#2a3650").pack(side="right")
        elif self.can:
            tip = tk.Label(row, text="ⓘ", font=(_BODY, 12), bg="#0d121b", fg=MUTED, cursor="question_arrow")
            tip.pack(side="right", padx=(6, 0))
            b = self.ignore_btn = _button(row, _tx("ignore", self.lang), self.ignore, "#1b2436", "#cbd5e1", "#2a3650")
            b.pack(side="right")
            from ui.components.yourpc_page import _hover_tip
            kind = "event" if self.f["code"] in ("hw_errors", "restarts") else self.f["code"]
            for x in (tip, b):
                _hover_tip(x, list(_TIP[kind][self.lang]), 250)
        if said:
            tk.Label(self.foot, text=said, font=(_BODY, 9, "bold"), bg="#0d121b", fg=GREEN, anchor="w").pack(
                fill="x", padx=18, pady=(0, 10))

    # ── what the buttons do ───────────────────────────────────────────────────
    def do(self, action, step=None):
        kind, target = action
        if kind == "win":                        # Windows opens beside it, the steps stay readable
            from core.guides import open_target
            open_target(target)
            return
        if kind == "window":
            root = _root_of(self.app)
            self.close()
            if target == "forum":
                from ui.components.forum_window import open_forum_report
                open_forum_report(root)
            else:
                from ui.components.shutdown_window import open_shutdowns
                open_shutdowns(root, max((ts for ts, _ in self.i["events"]), default=None))
            return
        self.close()
        if kind == "guide":
            from ui.pages.guides_page import open_guide
            open_guide(self.app, target, step)
        elif target == "process":
            self.app.open_process_center((self.f.get("data") or {}).get("name") if self.f["code"] == "process_up" else None)
        else:
            from ui.pages.guides_page import go_to
            go_to(self.app, target, "ram" if self.f["code"] == "ram_small" else None)

    def ask(self):
        from ui.components.ask_gpt import ask
        self.close()
        ask(self.app, self.i["ask"], self.i["ask"])

    def ignore(self):
        from core import ignored
        if ignored.ignore(self.f):
            self.f.update(ignored=ignored.key_of(self.f), was=self.f.get("sev", 0), sev=0)
            self._changed("done")

    def restore(self):
        from core import ignored
        ignored.restore(self.f["ignored"])
        self.f.pop("ignored", None)
        self.f["sev"] = self.f.pop("was", 1)
        self.can = True
        self._changed("back")

    def _changed(self, said):
        self.w.winfo_children()[0].config(bg=self._col())
        self._draw(self.i)
        self._footer(_tx(said, self.lang))
        self._size(None)
        if self.on_change:
            self.on_change()

    def close(self):
        if _WIN["obj"] is self:
            _WIN["obj"] = None
        try:
            self.w.destroy()
        except tk.TclError:
            pass
