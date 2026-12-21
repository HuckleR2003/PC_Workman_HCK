"""
Duplicates window  -  Cleanup › Duplicates (2026-11-21)
Scan the user's folders (core/duplicates.py), show each group with the
oldest copy marked as the one that stays, nothing ticked; ticked copies go
to the Recycle Bin after a confirmation.
"""
from __future__ import annotations

import os
import threading
import time
import tkinter as tk
from tkinter import messagebox

from utils.fonts import UI as _BODY, MONO as _MONO
from utils.win_tools import win_tool

BG = "#0a0e14"
PANEL = "#0f141c"
PANEL2 = "#131a24"
LINE = "#1f2937"
TEXT = "#e5e7eb"
MUTED = "#8a97ab"
DIM = "#64748b"
GREEN = "#22c55e"
AMBER = "#fbbf24"
SHOW_GROUPS = 60

_WIN = {"w": None}


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f} {unit}" if unit in ("B", "KB") else f"{n:.1f} {unit}"
        n /= 1024.0
    return f"{n:.1f} GB"


def open_duplicates(parent):
    if _WIN["w"] is not None:
        try:
            _WIN["w"].lift()
            return
        except Exception:
            _WIN["w"] = None
    DuplicatesWindow(parent)


class DuplicatesWindow:
    def __init__(self, parent):
        from core import duplicates
        self.dup = duplicates
        self.lang = _lang()
        L = self.lang

        def _t(pl, en):
            return en if L == "en" else pl
        self._t = _t
        self.w = tk.Toplevel(parent)
        _WIN["w"] = self.w
        self.w.title(_t("Duplikaty w Twoich folderach", "Duplicates in your folders"))
        self.w.configure(bg=BG)
        self.w.geometry("900x620")
        self.w.protocol("WM_DELETE_WINDOW", self._close)
        self.pr = None
        self.result = None
        self.ticked: set = set()
        self._vars: list = []

        top = tk.Frame(self.w, bg=BG)
        top.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(top, text=_t("DUPLIKATY", "DUPLICATES"), font=(_MONO, 10, "bold"), bg=BG,
                 fg=GREEN).pack(side="left")
        self.scan_btn = tk.Label(top, text=_t("SKANUJ", "SCAN"), font=(_MONO, 9, "bold"),
                                 bg="#065f46", fg="#ffffff", padx=12, pady=3, cursor="hand2")
        self.scan_btn.pack(side="right")
        self.scan_btn.bind("<Button-1>", lambda e=None: self._scan())
        folders = ", ".join(os.path.basename(p) for _k, p in duplicates.user_folders())
        tk.Label(self.w, text=_t(
            f"Szukam tych samych plików (od 1 MB) w: {folders}. Najstarsza kopia zawsze zostaje, "
            "nic nie jest zaznaczone samo, a zaznaczone idą do Kosza, skąd można je przywrócić. "
            "Pliki programów i AppData nie są czytane.",
            f"I look for the same file (1 MB and up) in: {folders}. The oldest copy always stays, "
            "nothing is ticked by itself, and what you tick goes to the Recycle Bin, where it can be "
            "restored. Program files and AppData are not read."),
            font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w", justify="left", wraplength=860).pack(
            fill="x", padx=14)
        self.status = tk.Label(self.w, text="", font=(_BODY, 9, "bold"), bg=BG, fg=TEXT, anchor="w")
        self.status.pack(fill="x", padx=14, pady=(6, 4))

        mid = tk.Frame(self.w, bg=BG)
        mid.pack(fill="both", expand=True, padx=14)
        self.cv = tk.Canvas(mid, bg=BG, highlightthickness=0)
        from ui.components.slim_scroll import SlimScroll
        sb = SlimScroll(mid, self.cv.yview, bg=self.cv.cget("bg"))
        self.body = tk.Frame(self.cv, bg=BG)
        win = self.cv.create_window((0, 0), window=self.body, anchor="nw")
        self.cv.bind("<Configure>", lambda e=None: self.cv.itemconfigure(win, width=e.width if e is not None else self.cv.winfo_width()))
        self.body.bind("<Configure>", lambda e=None: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cv.configure(yscrollcommand=sb.set)
        self.cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        # the window's own wheel; "break" keeps the Cleanup page behind it still
        self.w.bind("<MouseWheel>", lambda ev=None: (self.cv.yview_scroll(int(-ev.delta / 120), "units") if ev is not None else None, "break")[1])

        bottom = tk.Frame(self.w, bg=BG)
        bottom.pack(fill="x", padx=14, pady=10)
        self.go_btn = tk.Label(bottom, text="", font=(_BODY, 9, "bold"), padx=12, pady=4)
        self.go_btn.pack(side="right")
        self.go_btn.bind("<Button-1>", lambda e=None: self._to_bin())
        self.sel_lbl = tk.Label(bottom, text="", font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w")
        self.sel_lbl.pack(side="left")
        self._paint_go()
        self.status.config(text=_t("Naciśnij SKANUJ. Zwykle trwa to od kilkunastu sekund do kilku minut.",
                                   "Press SCAN. It usually takes from a few seconds to a few minutes."),
                           fg=MUTED)

    # ── scan ────────────────────────────────────────────────────────────────
    def _scan(self):
        if self.pr is not None and self.result is None:
            self.pr.stop = True
            return
        self.pr = self.dup.Progress()
        self.result = None
        self.ticked.clear()
        self.scan_btn.config(text=self._t("STOP", "STOP"), bg="#7f1d1d")
        box = {}

        def _work(pr=self.pr):
            box["r"] = self.dup.scan(pr=pr)
        threading.Thread(target=_work, daemon=True, name="duplicates").start()
        self._wait(box)

    def _wait(self, box):
        if not self._alive():
            return
        _t = self._t
        if "r" not in box:
            pr = self.pr
            st = (_t(f"Przeglądam pliki: {pr.files:,}", f"Listing files: {pr.files:,}") if pr.stage == "list"
                  else _t(f"Porównuję zawartość: {_size(pr.bytes_hashed)} przeczytane",
                          f"Comparing contents: {_size(pr.bytes_hashed)} read"))
            self.status.config(text=st.replace(",", " "), fg=MUTED)
            self.w.after(300, lambda: self._wait(box))
            return
        self.result = box["r"]
        self.scan_btn.config(text=_t("SKANUJ PONOWNIE", "SCAN AGAIN"), bg="#065f46")
        self._draw()

    # ── list ────────────────────────────────────────────────────────────────
    def _draw(self):
        _t = self._t
        for c in self.body.winfo_children():
            c.destroy()
        self._vars = []          # Tk drops a checkbox's tick when its variable is collected
        r = self.result or {"groups": []}
        groups = r["groups"]
        waste = sum(g["waste"] for g in groups)
        if not groups:
            self.status.config(text=_t(f"Brak duplikatów wśród {r.get('files', 0)} plików.",
                                       f"No duplicates among {r.get('files', 0)} files."), fg=GREEN)
        else:
            more = len(groups) - SHOW_GROUPS
            self.status.config(text=_t(
                f"{len(groups)} grup duplikatów, do odzyskania do {_size(waste)} "
                f"({r['files']} plików, {r['seconds']:.0f} s)." + (f" Pokazuję {SHOW_GROUPS} największych." if more > 0 else ""),
                f"{len(groups)} duplicate groups, up to {_size(waste)} to get back "
                f"({r['files']} files, {r['seconds']:.0f} s)." + (f" Showing the {SHOW_GROUPS} largest." if more > 0 else "")),
                fg=TEXT)
        for g in groups[:SHOW_GROUPS]:
            self._group(g)
        self._paint_go()

    def _group(self, g):
        _t = self._t
        box = tk.Frame(self.body, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        box.pack(fill="x", pady=(0, 6))
        n = len(g["files"])
        word = "kopie" if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else "kopii"
        tk.Label(box, text=_t(f"{n} {word} po {_size(g['size'])}  ·  do odzyskania {_size(g['waste'])}",
                              f"{n} copies of {_size(g['size'])}  ·  {_size(g['waste'])} to get back"),
                 font=(_BODY, 8, "bold"), bg=PANEL, fg=AMBER, anchor="w").pack(fill="x", padx=8, pady=(4, 2))
        for i, f in enumerate(g["files"]):
            row = tk.Frame(box, bg=PANEL)
            row.pack(fill="x", padx=8, pady=(0, 2))
            if i == 0:
                tk.Label(row, text=_t("zostaje", "stays"), font=(_BODY, 7, "bold"), bg="#064e3b",
                         fg="#d1fae5", width=8).pack(side="left")
            else:
                var = tk.BooleanVar(value=f["path"] in self.ticked)
                self._vars.append(var)
                tk.Checkbutton(row, variable=var, bg=PANEL, activebackground=PANEL, selectcolor=PANEL2,
                               fg=GREEN, activeforeground=GREEN,
                               command=lambda p=f["path"], v=var: self._tick(p, v.get())).pack(side="left")
            when = time.strftime("%d.%m.%Y", time.localtime(f["mtime"]))
            tk.Label(row, text=when, font=(_MONO, 8), bg=PANEL, fg=DIM, width=11).pack(side="left", padx=(4, 4))
            path = f["path"]
            short = path if len(path) < 95 else path[:30] + "…" + path[-62:]
            lbl = tk.Label(row, text=short, font=(_BODY, 8), bg=PANEL, fg=TEXT, anchor="w", cursor="hand2")
            lbl.pack(side="left", fill="x")
            lbl.bind("<Button-1>", lambda e=None, p=path: self._show(p))

    def _tick(self, path, on):
        (self.ticked.add if on else self.ticked.discard)(path)
        self._paint_go()

    def _show(self, path):
        try:
            import subprocess
            subprocess.Popen([win_tool("explorer"), "/select,", path])
        except Exception:
            pass

    def _chosen(self):
        out = []
        for g in (self.result or {}).get("groups", [])[:SHOW_GROUPS]:
            for p in self.dup.removable(g, self.ticked):
                out.append((p, g["size"]))
        return out

    def _paint_go(self):
        ch = self._chosen()
        total = sum(s for _p, s in ch)
        on = bool(ch)
        self.go_btn.config(text=self._t(f"Do Kosza ({len(ch)})", f"To the Recycle Bin ({len(ch)})"),
                           bg="#7f1d1d" if on else PANEL2, fg="#ffffff" if on else DIM,
                           cursor="hand2" if on else "arrow")
        self.sel_lbl.config(text=self._t(f"Zaznaczone: {_size(total)}", f"Ticked: {_size(total)}") if on else "")

    def _to_bin(self):
        ch = self._chosen()
        if not ch:
            return
        _t = self._t
        total = sum(s for _p, s in ch)
        if not messagebox.askyesno(
                _t("Do Kosza", "To the Recycle Bin"),
                _t(f"Przenieść {len(ch)} kopii ({_size(total)}) do Kosza? Najstarsza kopia każdego pliku zostaje. "
                   "Z Kosza można je przywrócić.",
                   f"Move {len(ch)} copies ({_size(total)}) to the Recycle Bin? The oldest copy of each file stays. "
                   "They can be restored from the Recycle Bin."),
                parent=self.w):
            return
        from core.cleanup import to_recycle_bin
        # the list may be hours old: look at every file once more
        picked = {p for p, _s in ch}
        ready = [p for g in self.result["groups"]
                 for p in self.dup.still_safe(g, [f["path"] for f in g["files"] if f["path"] in picked])]
        done = to_recycle_bin(ready)
        total = sum(s for p, s in ch if not os.path.exists(p))
        left = len(ch) - done
        try:
            from core.opt_receipts import record as _receipt
            _receipt("Duplicates to Recycle Bin", detail=f"{done} files, {_size(total)}")
        except Exception:
            pass
        gone = {p for p, _s in ch if not os.path.exists(p)}
        for g in self.result["groups"]:
            g["files"] = [f for f in g["files"] if f["path"] not in gone]
            g["waste"] = g["size"] * max(0, len(g["files"]) - 1)
        self.result["groups"] = [g for g in self.result["groups"] if len(g["files"]) > 1]
        self.ticked -= gone
        self._draw()
        text = _t(f"✓ {len(gone)} kopii w Koszu ({_size(total)}).",
                  f"✓ {len(gone)} copies in the Recycle Bin ({_size(total)}).")
        if left > 0:
            text += _t(f" Zostawione, bo zmieniły się od skanu albo są w użyciu: {left}.",
                       f" Left alone, changed since the scan or in use: {left}.")
        self.status.config(text=text, fg=GREEN)

    def _alive(self):
        try:
            return bool(self.w.winfo_exists())
        except Exception:
            return False

    def _close(self):
        if self.pr is not None:
            self.pr.stop = True
        _WIN["w"] = None
        self.w.destroy()
