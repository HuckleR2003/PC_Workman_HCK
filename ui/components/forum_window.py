"""
Report for a forum  -  one click, then paste (2026-12-12)

The text is on the clipboard as soon as it is ready; the window shows exactly
what was copied, lets the user add what the problem is and switch the
language, and copies again after every change made here. Content:
core/forum_report.py. Nothing is sent from here.
"""
from __future__ import annotations

import threading
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR, MONO as _MONO

BG, PANEL, TEXT, MUTED, GREEN = "#0a0e14", "#111722", "#e5e7eb", "#8a97ab", "#34d399"
_WIN = {"w": None}
_TX = {
    "title": {"pl": "Raport na forum",
              "en": "Report for a forum"},
    "busy": {"pl": "Zbieram dane, to potrwa kilka sekund…",
             "en": "Gathering, this takes a few seconds…"},
    "ok": {"pl": "✓ Skopiowane. Wklej na forum (Ctrl+V).",
           "en": "✓ Copied. Paste it on the forum (Ctrl+V)."},
    "again": {"pl": "Kopiuj",
              "en": "Copy"},
    "note": {"pl": "Co się dzieje? (opcjonalnie, trafi na początek)",
             "en": "What is the problem? (optional, goes on top)"},
    "left": {"pl": "Bez nazwy użytkownika i komputera, folderów, numerów seryjnych oraz nazw programów i gier. Tekst możesz poprawić przed skopiowaniem.",
             "en": "Without your user or computer name, folders, serial numbers or the names of programs and games. You can edit the text before copying."},
    "fail": {"pl": "Nie udało się zebrać danych.",
             "en": "The data could not be gathered."},
}


def open_forum_report(root):
    if _WIN["w"] is not None:
        try:
            _WIN["w"].w.lift()
            return _WIN["w"]
        except Exception:
            _WIN["w"] = None
    return ForumWindow(root)


class ForumWindow:
    def __init__(self, root):
        try:
            from utils.i18n import get_lang
            self.ui = "en" if get_lang() == "en" else "pl"
        except Exception:
            self.ui = "pl"
        self.lang, self._box, self._made = self.ui, {}, {}
        self.w = tk.Toplevel(root)
        _WIN["w"] = self
        self.w.title(self._tx("title"))
        self.w.configure(bg=BG)
        self.w.geometry("720x600")
        self.w.minsize(520, 380)
        self.w.protocol("WM_DELETE_WINDOW", self._close)
        self.w.bind("<Escape>", lambda e=None: self._close())
        head = tk.Frame(self.w, bg=BG)
        head.pack(fill="x", padx=14, pady=(12, 0))
        self.copy_btn = tk.Label(head, text=self._tx("again"), font=(_HDR, 10, "bold"), bg="#065f46", fg="#ffffff",
                                 padx=16, pady=5, cursor="hand2")
        self.copy_btn.pack(side="right")
        self.copy_btn.bind("<Button-1>", lambda e=None: self.copy())
        self.chips = {}
        for lg in ("en", "pl"):
            c = tk.Label(head, text=lg.upper(), font=(_MONO, 9, "bold"), bg=PANEL, fg=MUTED, padx=8, pady=5, cursor="hand2")
            c.pack(side="right", padx=(0, 6))
            c.bind("<Button-1>", lambda e=None, v=lg: self.switch(v))
            self.chips[lg] = c
        tk.Label(head, text=self._tx("title"), font=(_HDR, 14, "bold"), bg=BG, fg="#ffffff").pack(side="left")
        self.state = tk.Label(self.w, text=self._tx("busy"), font=(_BODY, 9, "bold"), bg=BG, fg=MUTED, anchor="w")
        self.state.pack(fill="x", padx=14, pady=(4, 4))
        tk.Label(self.w, text=self._tx("note"), font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w").pack(fill="x", padx=14)
        self.note = tk.Entry(self.w, font=(_BODY, 10), bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat")
        self.note.pack(fill="x", padx=14, pady=(2, 8), ipady=5)
        self.note.bind("<KeyRelease>", lambda e=None: self._later())
        left = tk.Label(self.w, text=self._tx("left"), font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w", justify="left", wraplength=690)
        left.pack(side="bottom", fill="x", padx=14, pady=(6, 10))
        left.bind("<Configure>", lambda e=None: left.config(wraplength=max(left.winfo_width() - 4, 200)))
        self.txt = tk.Text(self.w, font=(_MONO, 9), bg=PANEL, fg=TEXT, insertbackground=TEXT, relief="flat", wrap="word", padx=10, pady=8, undo=True)
        self.txt.pack(fill="both", expand=True, padx=14)
        self._after = None
        self.switch(self.lang)

    def _tx(self, k):
        return _TX[k][self.ui]

    def switch(self, lang):
        self.lang = lang
        for k, c in self.chips.items():
            c.config(bg="#334155" if k == lang else PANEL, fg="#ffffff" if k == lang else MUTED)
        if lang in self._made:
            self._show()
            return
        self.state.config(text=self._tx("busy"), fg=MUTED)

        def _work():
            try:
                from core.forum_report import gather
                self._box[lang] = gather(lang)
            except Exception as e:
                print(f"[ForumReport] {e}")
                self._box[lang] = []
        threading.Thread(target=_work, daemon=True, name="forum-report").start()
        self._wait(lang)

    def _wait(self, lang):
        try:
            if not self.w.winfo_exists():
                return
        except Exception:
            return
        if lang not in self._box:
            self.w.after(120, lambda: self._wait(lang))
            return
        self._made[lang] = self._box.pop(lang)
        if lang == self.lang:
            self._show()

    def _show(self):
        from core.forum_report import text
        rows = self._made.get(self.lang)
        if not rows:
            self.state.config(text=self._tx("fail"), fg="#f87171")
            return
        at = self.txt.yview()[0]
        self.txt.delete("1.0", "end")
        self.txt.insert("1.0", text(rows, self.note.get(), self.lang))
        self.txt.yview_moveto(at)
        self.copy()

    def _later(self):
        if self._after:
            self.w.after_cancel(self._after)
        self._after = self.w.after(500, self._show)

    def copy(self):
        body = self.txt.get("1.0", "end").strip()
        if not body:
            return
        self.w.clipboard_clear()
        self.w.clipboard_append(body)
        self.state.config(text=self._tx("ok"), fg=GREEN)

    def _close(self):
        _WIN["w"] = None
        try:
            self.w.destroy()
        except Exception:
            pass
