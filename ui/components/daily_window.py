"""
ui/components/daily_window.py - every program that runs here day after day (2026-12-18).

The Programs view shows the few that take the most. This window has all of
them: what each one is, whether it is needed (core/what_is.py, the same words
as on the startup list), on how many of the last days it ran and what one
process of it usually takes. Sorted by a click on a column; a click on a row
opens the Process Center on it. Reads only.

(programs_window.py is another list: what is installed and can be removed.)
"""
from __future__ import annotations

import tkinter as tk
from datetime import datetime

from utils.fonts import UI as _BODY, MONO as _MONO, HDR as _HDR
from utils.i18n import t
from ui import bg as _bg
from ui.components.process_ref import LEVEL_COL

BG = "#0a0e14"
ROWS = ("#0e131c", "#121926")
HOT = "#1b2436"
TEXT = "#e2e8f0"
MUTED = "#8d97a8"
DIM = "#74839a"
_OPEN = {"w": None}


def w(key, **kw) -> str:
    return t("monitoring.progs." + key, **kw)


def open_daily(root, data: dict, app=None):
    if _OPEN["w"] is not None:
        try:
            _OPEN["w"].win.lift()
            return _OPEN["w"]
        except tk.TclError:
            _OPEN["w"] = None
    _OPEN["w"] = DailyWindow(root, data, app)
    return _OPEN["w"]


class DailyWindow:
    COLS = (("days", 8), ("ram_mb", 9), ("cpu", 8))        # the width in characters

    def __init__(self, root, data: dict, app=None):
        self.app, self.days = app, data.get("days", 0)
        self.rows = [dict(r) for r in data.get("all") or data.get("daily") or []]
        self.new = data.get("new") or []
        self.sort = "ram_mb"
        self.what = {}
        self.win = tk.Toplevel(root)
        self.win.title(w("title"))
        self.win.configure(bg=BG)
        self.win.geometry("860x560")
        self.win.minsize(620, 360)
        self.win.bind("<Escape>", lambda e=None: self.close())
        self.win.protocol("WM_DELETE_WINDOW", self.close)
        tk.Label(self.win, text=w("title"), font=(_HDR, 14, "bold"), bg=BG, fg=TEXT, anchor="w").pack(
            fill="x", padx=18, pady=(14, 0))
        tk.Label(self.win, text=w("sub", n=len(self.rows), d=self.days), font=(_BODY, 9), bg=BG, fg=MUTED,
                 anchor="w").pack(fill="x", padx=18, pady=(2, 8))
        self.head = tk.Frame(self.win, bg=BG)
        self.head.pack(fill="x", padx=(18, 18))
        self.heads = {}
        for key, width in reversed(self.COLS):
            self._head(key, width).pack(side="right", padx=(0, 6))
        self._head("name", 0).pack(side="left", padx=(10, 0))
        box = tk.Frame(self.win, bg=BG)
        box.pack(fill="both", expand=True, padx=(18, 8), pady=(4, 14))
        self.cv = tk.Canvas(box, bg=BG, highlightthickness=0)
        from ui.components.slim_scroll import SlimScroll
        sb = SlimScroll(box, self.cv.yview, bg=self.cv.cget("bg"))
        self.list = tk.Frame(self.cv, bg=BG)
        self.list.bind("<Configure>", lambda e=None: self.cv.configure(scrollregion=self.cv.bbox("all")))
        wid = self.cv.create_window((0, 0), window=self.list, anchor="nw")
        self.cv.bind("<Configure>", lambda e=None: self.cv.itemconfig(wid, width=self.cv.winfo_width()))
        self.cv.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        # "break": the event would go on to the page's bind_all and scroll it too
        self.win.bind("<MouseWheel>", self._wheel)
        self.draw()
        from utils.i18n import get_lang
        lang = "en" if get_lang() == "en" else "pl"
        exes = [r.get("exe") or r["name"] for r in self.rows]

        def work():
            from core.what_is import look
            return {e: look(e, lang=lang) for e in exes}
        _bg.run(self.win, work, self._known, name="daily-what")

    def _wheel(self, e):
        if self.list.winfo_height() > self.cv.winfo_height():
            self.cv.yview_scroll(int(-e.delta / 120), "units")
        return "break"

    def close(self):
        _OPEN["w"] = None
        self.win.destroy()

    def _head(self, key, width):
        lb = tk.Label(self.head, text="", font=(_MONO, 9, "bold"), bg=BG, fg=MUTED, cursor="hand2",
                      anchor="e" if width else "w", width=width)
        lb.bind("<Button-1>", lambda e=None: self.by(key))
        self.heads[key] = lb
        return lb

    def by(self, key):
        """Sort by this column."""
        self.sort = key
        self.draw()

    def _known(self, what):
        self.what = what
        self.draw()

    def draw(self):
        for x in self.list.winfo_children():
            x.destroy()
        for key, lb in self.heads.items():
            lb.config(text=w("c_" + key), fg="#c7d2fe" if key == self.sort else MUTED)
        rows = sorted(self.rows, key=(lambda r: r["name"].lower()) if self.sort == "name" else lambda r: -r[self.sort])
        for i, r in enumerate(rows):
            self._row(i, r, self.what.get(r.get("exe") or r["name"]))
        if self.new:
            tk.Label(self.list, text=w("new"), font=(_BODY, 8, "bold"), bg=BG, fg="#fbbf24", anchor="w").pack(
                fill="x", pady=(12, 2))
            for n in self.new:
                tk.Label(self.list, text=f"{datetime.fromtimestamp(n['first']):%d.%m}   {n['name']}", font=(_BODY, 9),
                         bg=BG, fg=TEXT, anchor="w").pack(fill="x")

    def _row(self, i, r, info):
        base = ROWS[i % 2]
        row = tk.Frame(self.list, bg=base)
        row.pack(fill="x")
        shown = {"days": (f"{r['days']}/{self.days}", MUTED), "ram_mb": (f"{r['ram_mb']} MB", "#fbbf24"),
                 "cpu": (f"{r['cpu']:.1f}%", "#60a5fa")}
        for key, width in reversed(self.COLS):
            tk.Label(row, text=shown[key][0], font=(_MONO, 9), bg=base, fg=shown[key][1], width=width, anchor="e").pack(
                side="right", padx=(0, 6))
        left = tk.Frame(row, bg=base)
        left.pack(side="left", fill="x", expand=True, padx=10, pady=5)
        line = tk.Frame(left, bg=base)
        line.pack(fill="x")
        tk.Label(line, text=r["name"], font=(_BODY, 10, "bold"), bg=base, fg=TEXT).pack(side="left")
        if info:
            tk.Label(line, text="● " + info["verdict"], font=(_BODY, 8), bg=base, fg=LEVEL_COL.get(info["level"], MUTED),
                     anchor="w").pack(side="left", padx=(10, 0))
            tk.Label(left, text=" · ".join(x for x in (info["vendor"], info["what"]) if x), font=(_BODY, 8), bg=base,
                     fg=DIM, anchor="w").pack(fill="x")
        fn = getattr(self.app, "open_process_center", None)
        todo, whole = [row], []
        while todo:
            x = todo.pop()
            whole.append(x)
            todo += x.winfo_children()

        def paint(col):
            for x in whole:
                x.config(bg=col)
        for x in whole:
            x.bind("<Enter>", lambda e=None: paint(HOT))
            x.bind("<Leave>", lambda e=None: paint(base))
            if callable(fn):
                x.config(cursor="hand2")
                x.bind("<Button-1>", lambda e=None: fn(r.get("exe") or r["name"]))
