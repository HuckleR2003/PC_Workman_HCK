"""
List of changes  -  what was changed on this PC, with a way back (2026-11-22)

Three tabs:
  * hck_GPT suggestions: every decision taken on hck_GPT's card, newest
    first, with the date and a big red UNDO while it is in effect;
  * Right now: everything PC Workman changed for a while (paused and slowed
    apps, services stopped by TURBO, the power plan), with one button that
    puts all of it back (core/change_journal.py);
  * Disabled at startup: every startup entry that is off, however it was
    switched off (hck_GPT, PC Workman's Startup Manager, Task Manager or
    Windows Settings), with "Turn back on".
"See the .json file" shows the history file in Explorer.
"""
from __future__ import annotations

import os
import threading
import time
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR, MONO as _MONO
from utils.win_tools import win_tool

BG = "#0a0e14"
PANEL = "#111722"
ROW2 = "#0d121b"
TEXT = "#e5e7eb"
MUTED = "#8a97ab"
GREEN = "#22c55e"
RED = "#dc2626"
VIOLET = "#a78bfa"
AMBER = "#fbbf24"

_WIN = {"w": None}


def _pl(n, one, few, many):
    n = abs(int(n))
    if n == 1:
        return one
    return few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def open_changes(root, tab: str = "gpt"):
    if _WIN["w"] is not None:
        try:
            _WIN["w"].lift()
            _WIN["obj"].show(tab)
            return _WIN["obj"]
        except Exception:
            _WIN["w"] = None
    return ChangesWindow(root, tab)


class ChangesWindow:
    def __init__(self, root, tab="gpt"):
        from core import gpt_actions
        self.ga = gpt_actions
        L = _lang()
        self._t = lambda pl, en: en if L == "en" else pl  # noqa: E731
        _t = self._t
        self.w = tk.Toplevel(root)
        _WIN["w"], _WIN["obj"] = self.w, self
        self.w.title(_t("Lista zmian", "List of changes"))
        self.w.configure(bg=BG)
        self.w.geometry("820x560")
        self.w.protocol("WM_DELETE_WINDOW", self._close)
        top = tk.Frame(self.w, bg=BG)
        top.pack(fill="x", padx=14, pady=(12, 6))
        tk.Label(top, text=_t("LISTA ZMIAN", "LIST OF CHANGES"), font=(_MONO, 10, "bold"), bg=BG, fg=VIOLET).pack(side="left")
        js = tk.Label(top, text=_t("zobacz plik .json", "see the .json file"), font=(_BODY, 8, "underline"),
                      bg=BG, fg=MUTED, cursor="hand2")
        js.pack(side="right")
        js.bind("<Button-1>", lambda e=None: self._show_json())
        tabs = tk.Frame(self.w, bg=BG)
        tabs.pack(fill="x", padx=14)
        self.tab_btn = {}
        for key, text in (("now", _t("Teraz zmienione", "Changed right now")),
                          ("gpt", _t("Sugestie hck_GPT", "hck_GPT suggestions")),
                          ("startup", _t("Wyłączone w autostarcie", "Disabled at startup"))):
            b = tk.Label(tabs, text=text, font=(_BODY, 9, "bold"), padx=12, pady=5, cursor="hand2")
            b.pack(side="left", padx=(0, 4))
            b.bind("<Button-1>", lambda e=None, k=key: self.show(k))
            self.tab_btn[key] = b
        self.note = tk.Label(self.w, text="", font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w", justify="left",
                             wraplength=780)
        self.note.pack(fill="x", padx=14, pady=(6, 4))
        mid = tk.Frame(self.w, bg=BG)
        mid.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        self.cv = tk.Canvas(mid, bg=BG, highlightthickness=0)
        from ui.components.slim_scroll import SlimScroll
        sb = SlimScroll(mid, self.cv.yview, bg=self.cv.cget("bg"))
        self.body = tk.Frame(self.cv, bg=BG)
        win = self.cv.create_window((0, 0), window=self.body, anchor="nw")
        self.cv.bind("<Configure>", lambda e=None: self.cv.itemconfigure(
            win, width=e.width if e is not None else self.cv.winfo_width()))
        self.body.bind("<Configure>", lambda e=None: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.configure(yscrollcommand=sb.set)
        self.cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.w.bind("<MouseWheel>", lambda ev=None: (self.cv.yview_scroll(int(-ev.delta / 120), "units")
                                                    if ev is not None else None, "break")[1])
        self.show(tab)

    def show(self, tab):
        self.tab = tab
        for k, b in self.tab_btn.items():
            b.config(bg="#4c1d95" if k == tab else "#1f2937", fg="#ffffff" if k == tab else MUTED)
        for c in self.body.winfo_children():
            c.destroy()
        if tab == "gpt":
            self._gpt()
        elif tab == "now":
            self._now()
        else:
            tk.Label(self.body, text=self._t("Czytam autostart…", "Reading startup…"), font=(_BODY, 9),
                     bg=BG, fg=MUTED).pack(anchor="w")
            box = {}
            threading.Thread(target=lambda: box.setdefault("d", self.ga.disabled_startup()), daemon=True).start()
            self._wait(box)

    def _wait(self, box):
        try:
            if not self.w.winfo_exists():
                return
        except Exception:
            return
        if "d" not in box:
            self.w.after(120, lambda: self._wait(box))
            return
        if self.tab == "startup":
            for c in self.body.winfo_children():
                c.destroy()
            self._startup(box["d"])

    # ── hck_GPT suggestions ───────────────────────────────────────────────────
    def _gpt(self):
        _t = self._t
        h = self.ga.history()
        self.note.config(text=_t(
            f"{len(h)} {_pl(len(h), 'decyzja podjęta', 'decyzje podjęte', 'decyzji podjętych')} na kartach hck_GPT, "
            "od najnowszej. UNDO przywraca dokładnie stan sprzed zmiany.",
            f"{len(h)} decisions taken on hck_GPT's cards, newest first. UNDO restores exactly the state before."))
        if not h:
            tk.Label(self.body, text=_t("Jeszcze nic. Gdy zgodzisz się na propozycję hck_GPT, pojawi się tutaj.",
                                        "Nothing yet. When you agree to a hck_GPT suggestion, it appears here."),
                     font=(_BODY, 9), bg=BG, fg=MUTED).pack(anchor="w", pady=10)
            return
        what = {"startup": _t("Wyłączone z autostartu", "Turned off at startup"),
                "service": _t("Usługa na ręczny start", "Service set to manual"),
                "power": _t("Plan zasilania", "Power plan")}
        for i, a in enumerate(h):
            bg = PANEL if i % 2 == 0 else ROW2
            row = tk.Frame(self.body, bg=bg)
            row.pack(fill="x", pady=1)
            when = time.strftime("%d.%m.%Y %H:%M", time.localtime(a.get("ts", 0)))
            tk.Label(row, text=when, font=(_MONO, 8), bg=bg, fg=MUTED, width=17, anchor="w").pack(side="left", padx=(8, 4), pady=6)
            col = tk.Frame(row, bg=bg)
            col.pack(side="left", fill="x", expand=True)
            tk.Label(col, text=a.get("label", a.get("target", "")), font=(_BODY, 10, "bold"), bg=bg, fg=TEXT,
                     anchor="w").pack(fill="x")
            tk.Label(col, text=what.get(a.get("kind"), a.get("kind")), font=(_BODY, 8), bg=bg, fg=MUTED,
                     anchor="w").pack(fill="x")
            st = a.get("status")
            if st == "applied":
                b = tk.Label(row, text="UNDO", font=(_BODY, 10, "bold"), bg=RED, fg="#ffffff", padx=16, pady=4,
                             cursor="hand2")
                b.pack(side="right", padx=8)
                b.bind("<Button-1>", lambda e=None, rid=a["id"], b=b: (b.unbind("<Button-1>"), b.config(bg="#1f2937"),
                                                                        self._undo(rid)))
            elif st == "undone":
                t2 = time.strftime("%d.%m %H:%M", time.localtime(a.get("undone_ts", 0)))
                tk.Label(row, text=_t(f"cofnięte {t2}", f"undone {t2}"), font=(_BODY, 8), bg=bg, fg=VIOLET).pack(side="right", padx=10)
            else:
                tk.Label(row, text=_t("nie udało się", "failed"), font=(_BODY, 8), bg=bg, fg=AMBER).pack(side="right", padx=10)

    def _undo(self, rid):
        self.note.config(text=self._t("Cofam…", "Undoing…"))
        from ui import bg as _bg
        _bg.run(self.w, lambda: self.ga.undo(rid), self._undone, lambda _e: self._undone(False), name="changes-undo")

    def _undone(self, ok):
        if not ok:
            from tkinter import messagebox
            messagebox.showwarning(self._t("UNDO", "UNDO"), self._t(
                "Nie udało się cofnąć. Uruchom PC Workman jako administrator i spróbuj ponownie.",
                "Could not undo. Run PC Workman as administrator and try again."), parent=self.w)
        if self.tab == "gpt":
            self.show("gpt")

    # ── changed for a while ───────────────────────────────────────────────────
    def _now(self):
        from core import undo_all
        _t = self._t
        items = undo_all.open_changes()
        self.note.config(text=_t(
            "To, co PC Workman zmienił na chwilę i sam przywróci: wstrzymane i spowolnione programy, usługi "
            "zatrzymane przez TURBO, plan zasilania. Możesz cofnąć wszystko od razu, TURBO też się wtedy wyłączy.",
            "What PC Workman changed for a while and puts back by itself: paused and slowed apps, services TURBO "
            "stopped, the power plan. You can undo all of it at once; TURBO goes off too."))
        if not items:
            tk.Label(self.body, text=_t("Nic. Windows jest dokładnie taki, jak go ustawiono.",
                                        "Nothing. Windows is exactly as it was set."),
                     font=(_BODY, 9), bg=BG, fg=MUTED).pack(anchor="w", pady=10)
            return
        bar = tk.Frame(self.body, bg=BG)
        bar.pack(fill="x", pady=(0, 6))
        b = tk.Label(bar, text=_t("Cofnij wszystko", "Undo everything"), font=(_BODY, 10, "bold"), bg=RED,
                     fg="#ffffff", padx=16, pady=5, cursor="hand2")
        b.pack(side="left")
        b.bind("<Button-1>", lambda e=None: self._undo_all(b))
        for i, it in enumerate(items):
            bg = PANEL if i % 2 == 0 else ROW2
            row = tk.Frame(self.body, bg=bg)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=time.strftime("%d.%m %H:%M", time.localtime(it["ts"])), font=(_MONO, 8), bg=bg,
                     fg=MUTED, width=12, anchor="w").pack(side="left", padx=(8, 4), pady=6)
            col = tk.Frame(row, bg=bg)
            col.pack(side="left", fill="x", expand=True)
            name = it["label"] + (f"  ×{it['count']}" if it["count"] > 1 else "")
            tk.Label(col, text=name, font=(_BODY, 10, "bold"), bg=bg, fg=TEXT, anchor="w").pack(fill="x")
            what = {"paused": _t("wstrzymany", "paused"), "slowed": _t("spowolniony", "slowed down"),
                    "service": _t("usługa zatrzymana", "service stopped"),
                    "power": _t("plan zasilania zmieniony przez TURBO", "power plan changed by TURBO")}[it["what"]]
            if it["needs_admin"]:
                what += _t(" · cofnięcie wymaga administratora", " · undoing needs administrator")
            tk.Label(col, text=what, font=(_BODY, 8), bg=bg, fg=AMBER if it["needs_admin"] else MUTED,
                     anchor="w").pack(fill="x")

    def _undo_all(self, btn):
        from core import undo_all
        btn.unbind("<Button-1>")
        btn.config(text=self._t("Cofam…", "Undoing…"), bg="#1f2937")
        box = {}
        threading.Thread(target=lambda: box.setdefault("left", undo_all.run()), daemon=True).start()

        def _poll():
            try:
                if not self.w.winfo_exists():
                    return
            except Exception:
                return
            if "left" not in box:
                self.w.after(120, _poll)
                return
            if self.tab == "now":
                self.show("now")
                if box["left"]:
                    self.note.config(text=self._t(
                        f"Nie wszystko się udało, zostało: {box['left']}. Usługi Windows "
                        "przywraca tylko programowi uruchomionemu jako administrator.",
                        f"Not everything worked, left: {box['left']}. Windows lets only a program run as "
                        "administrator start services again."))
        _poll()

    # ── every disabled startup entry ──────────────────────────────────────────
    def _startup(self, items):
        _t = self._t
        self.note.config(text=_t(
            f"{len(items)} {_pl(len(items), 'wpis autostartu jest wyłączony', 'wpisy autostartu są wyłączone', 'wpisów autostartu jest wyłączonych')}, "
            "niezależnie od tego, gdzie je wyłączono: hck_GPT, "
            "Menedżer autostartu PC Workman, Menedżer zadań albo Ustawienia Windows.",
            f"{len(items)} startup entries are off, wherever they were switched off: hck_GPT, PC Workman's "
            "Startup Manager, Task Manager or Windows Settings."))
        if not items:
            tk.Label(self.body, text=_t("Żaden wpis nie jest wyłączony.", "No entry is off."), font=(_BODY, 9),
                     bg=BG, fg=MUTED).pack(anchor="w", pady=10)
            return
        src_txt = {"hck_GPT": "hck_GPT", "PC Workman": _t("Menedżer autostartu", "Startup Manager"),
                   "Windows": _t("poza PC Workman (Menedżer zadań, Ustawienia)", "outside PC Workman (Task Manager, Settings)")}
        for i, it in enumerate(items):
            bg = PANEL if i % 2 == 0 else ROW2
            row = tk.Frame(self.body, bg=bg)
            row.pack(fill="x", pady=1)
            col = tk.Frame(row, bg=bg)
            col.pack(side="left", fill="x", expand=True, padx=8, pady=5)
            tk.Label(col, text=it["name"][:60], font=(_BODY, 10, "bold"), bg=bg, fg=TEXT, anchor="w").pack(fill="x")
            meta = src_txt.get(it["source"], it["source"]) + (f" · {it['when']}" if it["when"] else "")
            tk.Label(col, text=meta, font=(_BODY, 8), bg=bg, fg=MUTED, anchor="w").pack(fill="x")
            b = tk.Label(row, text=_t("Włącz z powrotem", "Turn back on"), font=(_BODY, 9, "bold"), bg="#1f2937",
                         fg=GREEN, padx=10, pady=4, cursor="hand2")
            b.pack(side="right", padx=8)
            b.bind("<Button-1>", lambda e=None, x=it: self._enable(x))

    def _enable(self, it):
        from tkinter import messagebox
        if not messagebox.askyesno(self._t("Autostart", "Startup"), self._t(
                f"Włączyć {it['name']} z powrotem w autostarcie?", f"Turn {it['name']} back on at startup?"),
                parent=self.w):
            return
        if not self.ga.enable_startup(it["entry"]):
            messagebox.showwarning(self._t("Autostart", "Startup"), self._t(
                "Nie udało się. Wpisy dla wszystkich użytkowników wymagają administratora.",
                "It did not work. Entries for all users need administrator."), parent=self.w)
        self.show("startup")

    def _show_json(self):
        p = self.ga._path()
        try:
            import subprocess
            if os.path.exists(p):
                subprocess.Popen([win_tool("explorer"), "/select,", p])
            else:
                os.makedirs(os.path.dirname(p), exist_ok=True)
                os.startfile(os.path.dirname(p))
        except Exception:
            pass

    def _close(self):
        _WIN["w"] = None
        try:
            self.w.destroy()
        except Exception:
            pass
