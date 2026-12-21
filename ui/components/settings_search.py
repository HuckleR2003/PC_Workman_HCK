"""ui.components.settings_search - "where was that switch?" (2026-12-13).

Settings grew to about forty rows in seven sections, in two columns. A box on
top finds a row by any word of its name, its description or its section, with
or without Polish letters, and takes the person to it: the page scrolls and a
bar marks the row for a moment. Nothing is hidden while typing. A row in a
closed group (ui/components/fold.py) is found too, and its group opens.

Rows announce themselves: row.find = (title, description), a section's header
has header.find_section = title. The list is read from the page when the
person starts typing, so it can never disagree with what is on it.
"""
from __future__ import annotations

import tkinter as tk
import unicodedata

from utils.fonts import UI as _BODY

BG, PANEL, LINE, TEXT, MUTED, ACCENT = "#0f1117", "#151a24", "#2a3346", "#e2e8f0", "#93a1b5", "#fbbf24"
MOST = 7

TX = {"pl": {"hint": "Szukaj w ustawieniach, np. autostart, temperatura, dane",
             "none": "Nie ma takiego ustawienia. Spróbuj jednego słowa."},
      "en": {"hint": "Search the settings, e.g. startup, temperature, data",
             "none": "No such setting. Try a single word."}}

# words people use for what the page calls otherwise
ALSO = {"jezyk": "language english angielski polski", "language": "jezyk polish english",
        "uruchamiaj": "autostart start wlaczanie", "start": "autostart boot login",
        "powiadomien": "toast dymki alerty", "notification": "toast popup alerts",
        "internet": "siec network online offline telemetria wysylanie", "network": "internet online offline",
        "administrator": "uprawnienia uac", "fahrenheit": "celsjusz stopnie temperatura"}


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower().replace(chr(0x142), "l"))
    return "".join(c for c in s if not unicodedata.combining(c))


def collect(page: tk.Misc) -> list:
    """[{"title", "desc", "section", "row"}] in the order of the page."""
    out, section = [], [""]

    def walk(w):
        for c in w.winfo_children():
            if getattr(c, "find_section", None):
                section[0] = c.find_section
            if getattr(c, "find", None):
                out.append({"title": c.find[0], "desc": c.find[1] or "", "section": section[0], "row": c})
            else:
                walk(c)
    walk(page)
    return out


def match(items: list, query: str, most: int = MOST) -> list:
    """Every word of the query has to be somewhere in the row; a word in the
    title counts most, the start of a word more than its middle."""
    words = [w for w in fold(query).split() if w]
    if not words or (len(words) == 1 and len(words[0]) < 2):
        return []
    found = []
    for n, it in enumerate(items):
        title, desc, sec = fold(it["title"]), fold(it["desc"]), fold(it["section"])
        also = " ".join(v for k, v in ALSO.items() if " " + k in f" {title} {desc}")
        score = 0
        for w in words:
            best = 0
            for text, worth in ((title, 8), (also, 4), (desc, 3), (sec, 2)):
                if (" " + text).find(" " + w) >= 0:
                    best = max(best, worth + 1)
                elif len(w) > 2 and w in text:
                    best = max(best, worth)
                elif len(w) > 4 and " " + w[:-2 if len(w) > 6 else -1] in " " + text:
                    best = max(best, worth - 1)              # "konsola" finds "konsolę"
            if not best:
                break
            score += best
        else:
            found.append((-score, n, it))
    return [it for _, _, it in sorted(found, key=lambda x: x[:2])[:most]]


class SearchBox:
    def __init__(self, parent, page, canvas, lang: str = "pl"):
        self.page, self.canvas, self.tx = page, canvas, TX["pl" if lang == "pl" else "en"]
        self.items, self.hits, self._mark = None, [], None
        self.box = tk.Frame(parent, bg=BG)
        self.box.pack(fill="x", padx=12, pady=(8, 0))
        edge = tk.Frame(self.box, bg=LINE)
        edge.pack(fill="x")
        line = tk.Frame(edge, bg=PANEL)
        line.pack(fill="x", padx=1, pady=1)
        tk.Label(line, text="⌕", font=(_BODY, 12), bg=PANEL, fg=MUTED).pack(side="left", padx=(8, 2))
        self.var = tk.StringVar(self.box)
        self.entry = tk.Entry(line, textvariable=self.var, font=(_BODY, 10), bg=PANEL, fg=TEXT,
                              insertbackground=TEXT, relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(2, 8))
        self.hint = tk.Label(line, text=self.tx["hint"], font=(_BODY, 9), bg=PANEL, fg="#64748b", cursor="xterm")
        self.hint.place(in_=self.entry, x=2, rely=.5, anchor="w")
        self.hint.bind("<Button-1>", lambda e=None: self.entry.focus_set())
        self.list = tk.Frame(self.box, bg=PANEL)
        self.entry.bind("<KeyRelease>", lambda e=None: self.show())
        self.entry.bind("<Return>", lambda e=None: self.go(0))
        self.entry.bind("<Escape>", lambda e=None: self.clear())

    def clear(self):
        self.var.set("")
        self.show()

    def show(self):
        q = self.var.get()
        if q:
            self.hint.place_forget()
        else:
            self.hint.place(in_=self.entry, x=2, rely=.5, anchor="w")
        if self.items is None:
            self.items = collect(self.page)
        self.hits = match(self.items, q)
        for w in self.list.winfo_children():
            w.destroy()
        if not self.hits and len(q.strip()) < 2:
            self.list.pack_forget()
            return
        self.list.pack(fill="x")
        if not self.hits:
            tk.Label(self.list, text=self.tx["none"], font=(_BODY, 9), bg=PANEL, fg=MUTED,
                     anchor="w").pack(fill="x", padx=12, pady=5)
        for i, it in enumerate(self.hits):
            f = tk.Frame(self.list, bg=PANEL, cursor="hand2")
            f.pack(fill="x")
            parts = (tk.Label(f, text=it["title"], font=(_BODY, 9, "bold"), bg=PANEL, fg=TEXT, cursor="hand2"),
                     tk.Label(f, text=it["section"], font=(_BODY, 8), bg=PANEL, fg=MUTED, cursor="hand2"))
            parts[1].pack(side="right", padx=12)
            parts[0].pack(side="left", padx=12, pady=3)
            for w in (f,) + parts:
                w.bind("<Button-1>", lambda e=None, n=i: self.go(n))
                w.bind("<Enter>", lambda e=None, ws=(f,) + parts: [x.config(bg="#1f2737") for x in ws])
                w.bind("<Leave>", lambda e=None, ws=(f,) + parts: [x.config(bg=PANEL) for x in ws])

    def go(self, n: int):
        if n >= len(self.hits):
            return
        row = self.hits[n]["row"]
        self.clear()
        if not row.winfo_exists():
            return
        from ui.components.fold import reveal
        reveal(row)                  # it may stand in a closed group
        self.page.update_idletasks()
        top = row.winfo_rooty() - self.page.winfo_rooty()
        whole = max(1, self.page.winfo_height())
        self.canvas.yview_moveto(max(0.0, (top - self.canvas.winfo_height() / 3) / whole))
        if self._mark is not None and self._mark.winfo_exists():
            self._mark.destroy()
        mark = self._mark = tk.Frame(row.master, bg=ACCENT, width=4)
        mark.place(in_=row, x=-8, y=0, relheight=1.0)
        mark.lift()
        mark.after(3500, lambda: mark.winfo_exists() and mark.destroy())
