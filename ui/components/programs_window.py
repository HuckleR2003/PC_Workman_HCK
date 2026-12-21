"""
What can I uninstall  -  size and last use (2026-12-12)

Every installed program with the space it takes and when it was last used,
the long unused ones first. Nothing is removed here: the button opens the
list of installed apps in Windows. Data: core/unused_programs.py.
"""
from __future__ import annotations

import os
import threading
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR, MONO as _MONO

BG, PANEL, ROW, TEXT, MUTED, AMBER, BLUE = "#0a0e14", "#111722", "#141b28", "#e5e7eb", "#8a97ab", "#fbbf24", "#3b82f6"
_WIN = {"w": None}
_TX = {
    "title": {"pl": "Co mogę odinstalować",
              "en": "What can I uninstall"},
    "busy": {"pl": "Sprawdzam programy…",
             "en": "Checking the programs…"},
    "sizes": {"pl": "Liczę rozmiary: {i} z {n}…",
              "en": "Measuring sizes: {i} of {n}…"},
    "head": {"pl": "Nieużywane od 3 miesięcy: {n}. Razem {s}.",
             "en": "Not used for 3 months: {n}. Together {s}."},
    "none": {"pl": "Wszystkie programy były używane w ostatnich 3 miesiącach.",
             "en": "Every program was used in the last 3 months."},
    "young": {"pl": "Zapisy użycia są jeszcze za krótkie, żeby coś doradzić. Na razie same rozmiary.",
              "en": "The usage records are still too short to advise anything. Only sizes for now."},
    "stale": {"pl": "Nieużywane",
              "en": "Unused"},
    "all": {"pl": "Wszystkie",
            "en": "All"},
    "kept": {"pl": "Zostawione",
             "en": "Kept"},
    "keep": {"pl": "Zostaw",
             "en": "Keep"},
    "unkeep": {"pl": "Cofnij",
               "en": "Undo"},
    "all_kept": {"pl": "Nieużywane od 3 miesięcy zostawiasz świadomie: {n}.",
                 "en": "Not used for 3 months and kept on purpose: {n}."},
    "windows": {"pl": "Odinstaluj w Windows",
                "en": "Uninstall in Windows"},
    "folder": {"pl": "Folder",
               "en": "Folder"},
    "addons": {"pl": "i dodatki: {n}",
               "en": "and add-ons: {n}"},
    "about": {"pl": "Ostatnie użycie biorę z zapisów Windows, Steama i PC Workman na tym komputerze, od {d}. Nie widzę programów uruchamianych inaczej, więc „nie widziany” to wskazówka, nie wyrok. Sterowników, bibliotek i części Windows tu nie ma, aplikacje ze Sklepu są na liście Windows.",
              "en": "The last use comes from the records of Windows, Steam and PC Workman on this PC, since {d}. Programs started in other ways are not seen, so \"not seen\" is a hint, not a verdict. Drivers, libraries and parts of Windows are left out; Store apps are on Windows' own list."},
    "gone": {"pl": "Pominięte wpisy po programach, których plików już nie ma: {n}.",
             "en": "Skipped entries of programs whose files are gone: {n}."},
    "fail": {"pl": "Nie udało się odczytać listy programów.",
             "en": "The list of programs could not be read."},
}


def open_programs(root):
    if _WIN["w"] is not None:
        try:
            _WIN["w"].w.lift()
            return _WIN["w"]
        except Exception:
            _WIN["w"] = None
    return ProgramsWindow(root)


class ProgramsWindow:
    def __init__(self, root):
        try:
            from utils.i18n import get_lang
            self.lang = "en" if get_lang() == "en" else "pl"
        except Exception:
            self.lang = "pl"
        self.sh = {"data": None, "at": 0, "n": 0, "done": False, "stop": False}
        self.tab, self._drawn = None, None
        self.w = tk.Toplevel(root)
        _WIN["w"] = self
        self.w.title(self._tx("title"))
        self.w.configure(bg=BG)
        self.w.geometry("780x600")
        self.w.minsize(620, 380)
        self.w.protocol("WM_DELETE_WINDOW", self._close)
        self.w.bind("<Escape>", lambda e=None: self._close())
        top = tk.Frame(self.w, bg=BG)
        top.pack(fill="x", padx=14, pady=(12, 0))
        tk.Label(top, text=self._tx("title"), font=(_HDR, 14, "bold"), bg=BG, fg="#ffffff").pack(side="left")
        self.go = tk.Label(top, text=self._tx("windows"), font=(_BODY, 9, "bold"), bg="#1d4ed8", fg="#ffffff", padx=14, pady=5, cursor="hand2")
        self.go.pack(side="right")
        self.go.bind("<Button-1>", lambda e=None: _open("ms-settings:appsfeatures"))
        self.head = tk.Label(self.w, text=self._tx("busy"), font=(_BODY, 10, "bold"), bg=BG, fg=MUTED, anchor="w")
        self.head.pack(fill="x", padx=14, pady=(6, 6))
        bar = tk.Frame(self.w, bg=BG)
        bar.pack(fill="x", padx=14, pady=(0, 6))
        self.chips = {}
        for k in ("stale", "kept", "all"):
            c = tk.Label(bar, text=self._tx(k), font=(_BODY, 9, "bold"), bg=PANEL, fg=MUTED, padx=12, pady=4, cursor="hand2")
            c.pack(side="left", padx=(0, 6))
            c.bind("<Button-1>", lambda e=None, v=k: self.show(v))
            self.chips[k] = c
        self.prog = tk.Label(bar, text="", font=(_BODY, 8), bg=BG, fg=MUTED)
        self.prog.pack(side="right")
        self.about = tk.Label(self.w, text="", font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w", justify="left", wraplength=740)
        self.about.pack(side="bottom", fill="x", padx=14, pady=(6, 10))
        self.about.bind("<Configure>", lambda e=None: self.about.config(wraplength=max(self.about.winfo_width() - 4, 200)))
        box = tk.Frame(self.w, bg=BG)
        box.pack(fill="both", expand=True, padx=14)
        self.cv = tk.Canvas(box, bg=BG, highlightthickness=0)
        from ui.components.slim_scroll import SlimScroll
        sb = SlimScroll(box, self.cv.yview, bg=self.cv.cget("bg"))
        sb.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.configure(yscrollcommand=sb.set)
        self.list = tk.Frame(self.cv, bg=BG)
        item = self.cv.create_window((0, 0), window=self.list, anchor="nw")
        self.list.bind("<Configure>", lambda e=None: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.bind("<Configure>", lambda e=None: self.cv.itemconfig(item, width=self.cv.winfo_width()))
        self.w.bind("<MouseWheel>", lambda e=None: self.cv.yview_scroll(int(-e.delta / 120) * 2, "units") if e is not None else None)
        threading.Thread(target=self._work, daemon=True, name="programs").start()
        self._tick()

    def _tx(self, k, **kw):
        s = _TX[k][self.lang]
        return s.format(**kw) if kw else s

    # worker: the list first, then the real sizes
    def _work(self):
        sh = self.sh
        try:
            from core import unused_programs as up
            data = up.programs()
            sh["n"] = sum(1 for r in data["rows"] if r["folder"] and not r["exact"])
            sh["data"] = data

            def _one(_r):
                sh["at"] += 1
            up.measure(data["rows"], on_row=_one, stop=lambda: sh["stop"])
            if not sh["stop"]:
                data["rows"] = up.order(data["rows"])
                up.keep(data)
        except Exception as e:
            print(f"[Programs] {e}")
        sh["done"] = True

    def _tick(self):
        try:
            if not self.w.winfo_exists():
                return
        except Exception:
            return
        sh = self.sh
        if sh["data"] is None and sh["done"]:
            self.head.config(text=self._tx("fail"), fg="#f87171")
            return
        if sh["data"] is not None:
            state = "done" if sh["done"] else "list"
            if state != self._drawn:
                self._drawn = state
                self.show(self.tab)
            self.prog.config(text="" if sh["done"] else self._tx("sizes", i=sh["at"], n=sh["n"]))
            if sh["done"]:
                return
        self.w.after(150, self._tick)

    def show(self, tab=None, same=False):
        from core import unused_programs as up
        data = self.sh["data"]
        if data is None:
            return
        s = up.summary(data)
        self.tab = tab = tab or ("stale" if s["stale"] else None)
        tab = tab or "all"
        for k, n in (("stale", len(s["stale"])), ("kept", len(s["kept"])), ("all", s["count"])):
            self.chips[k].config(text=f"{self._tx(k)}  {n}", bg="#334155" if k == tab else PANEL, fg="#ffffff" if k == tab else MUTED)
        if s["stale"]:
            self.head.config(text=self._tx("head", n=len(s["stale"]), s=up.size_text(s["bytes"], self.lang)), fg=AMBER)
        elif s["kept"]:
            self.head.config(text=self._tx("all_kept", n=len(s["kept"])), fg="#34d399")
        else:
            import datetime as dt
            young = not s["since"] or (dt.date.today() - s["since"]).days < up.STALE_DAYS
            self.head.config(text=self._tx("young" if young else "none"), fg=MUTED if young else "#34d399")
        since = s["since"].strftime("%d.%m.%Y") if s["since"] else "?"
        self.about.config(text=self._tx("about", d=since) + (" " + self._tx("gone", n=len(s["gone"])) if s["gone"] else ""))
        for w in self.list.winfo_children():
            w.destroy()
        rows = s[tab] if tab in ("stale", "kept") else sorted(data["rows"], key=lambda r: -(r["bytes"] or 0))
        top = max([r["bytes"] or 0 for r in rows] + [1])
        for r in rows:
            self._row(r, top, up, data["since"], None if not r["stale"] else r not in s["kept"])
        if not same:
            self.cv.yview_moveto(0)

    def _keep(self, name, on):
        from core import kept_programs
        kept_programs.keep(name, on)
        self.show(self.tab, same=True)

    def _row(self, r, top, up, since, keep=None):
        """keep: True offers "Keep", False takes it back, None: in use, nothing to say."""
        row = tk.Frame(self.list, bg=ROW)
        row.pack(fill="x", pady=1)
        act = tk.Label(row, text="" if keep is None else self._tx("keep" if keep else "unkeep"), font=(_BODY, 8), bg=ROW,
                       fg="#93c5fd", width=7, cursor="" if keep is None else "hand2")
        act.pack(side="right", padx=(0, 6))
        if keep is not None:
            act.bind("<Button-1>", lambda e=None: self._keep(r["name"], keep))
        fold = tk.Label(row, text=self._tx("folder") if r["folder"] else "", font=(_BODY, 8), bg=ROW, fg="#93c5fd", width=7,
                        cursor="hand2" if r["folder"] else "")
        fold.pack(side="right", padx=(0, 6))
        if r["folder"]:
            fold.bind("<Button-1>", lambda e=None, p=r["folder"]: _open(p))
        tk.Label(row, text=up.last_text(r, since, self.lang), font=(_BODY, 8), bg=ROW, fg=AMBER if r["stale"] else MUTED,
                 width=26, anchor="w").pack(side="right", padx=(10, 0))
        size = up.size_text(r["bytes"], self.lang)
        tk.Label(row, text=size, font=(_MONO, 9, "bold"), bg=ROW, fg=TEXT, width=9, anchor="e").pack(side="right")
        bar = tk.Canvas(row, width=90, height=5, bg=ROW, highlightthickness=0)
        bar.pack(side="right", padx=(8, 4))
        bar.create_rectangle(0, 0, 90, 5, fill="#1f2937", outline="")
        bar.create_rectangle(0, 0, max(2, int(90 * (r["bytes"] or 0) / top)), 5, fill=BLUE, outline="")
        left = tk.Frame(row, bg=ROW)
        left.pack(side="left", fill="x", expand=True, padx=10, pady=5)
        tk.Label(left, text=r["name"], font=(_BODY, 9, "bold"), bg=ROW, fg=TEXT, anchor="w", width=1).pack(fill="x")
        sub = ", ".join(x for x in ("Steam" if r["steam"] else r["publisher"], r["folder"][:2].upper() if r["folder"] else "",
                                    self._tx("addons", n=r["addons"]) if r["addons"] else "") if x)
        tk.Label(left, text=sub, font=(_BODY, 7), bg=ROW, fg=MUTED, anchor="w", width=1).pack(fill="x")

    def _close(self):
        self.sh["stop"] = True
        _WIN["w"] = None
        try:
            self.w.destroy()
        except Exception:
            pass


def _open(target):
    try:
        os.startfile(target)
    except Exception as e:
        print(f"[Programs] {e}")
