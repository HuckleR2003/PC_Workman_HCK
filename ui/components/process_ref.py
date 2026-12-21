"""ui.components.process_ref - one way to point at a process (2026-11-20).

There were three process tooltips and Activity Memory had none. Every list of
processes, and since 2026-12-12 every startup entry, uses this:

    process_ref.bind([row, name_label, value_label], "opera.exe", win)

  hover         the row turns a dark lime-to-violet tint and, after a short
                pause, a card says what the program is, whether you need it
                (core/what_is.py, the same words everywhere) and how it
                lives here (recorded history: N of the last 7 days)
  click         opens the Process Center on that process (one click since
                2026-11-28; it used to take two within 2 s, with a note
                "Click twice to open the Process Center", and Marcin found
                the second click a needless step: the hover card already
                says what the process is)

Without a Process Center (until phase 2) a click does nothing extra.
"""
from __future__ import annotations

import tkinter as tk

from utils.fonts import UI as _BODY, MONO as _MONO

HOVER_BG = "#31265a"        # the row under the cursor (50% stronger, Marcin 2026-11-20)
ACCENT_FROM = "#3f6212"     # dark lime  (card edge, left)
ACCENT_TO = "#4c1d95"       # dark violet (card edge, right)
CARD_BG = "#0f1219"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"
HINT_ACCENT = "#a3e635"

SHOW_DELAY_MS = 350

LEVEL_COL = {"keep": "#93c5fd", "fine": "#34d399", "off": "#fbbf24", "warn": "#f87171", "unknown": MUTED}

_TXT = {
    "here": {"pl": "Na tym komputerze: ", "en": "On this PC: "},
    "click": {"pl": "Kliknij, by otworzyć Centrum procesów", "en": "Click to open the Process Center"},
}


def _lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _tx(key: str) -> str:
    return _TXT[key][_lang()]


def _blend(c1: str, c2: str, k: float) -> str:
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def card_lines(process_name: str, extra: str = "", **about) -> tuple[str, list[tuple[str, str]]]:
    """(title, [(text, color)]) for the card: who made it, what it is, whether
    you need it, how it lives here. Kept apart from Tk for tests. `about` goes
    to core.what_is.look (path, label)."""
    from core.what_is import look
    c = look(process_name, lang=_lang(), **about)
    lines = [(c["vendor"], MUTED), (c["what"], TEXT), (c["verdict"], LEVEL_COL[c["level"]])]
    try:
        from core.process_history import presence, describe
        seen = presence(process_name)
        if seen.get("first_seen"):
            lines.append((_tx("here") + describe(seen, _lang()), MUTED))
    except Exception:
        pass
    lines.append((extra, MUTED))
    return c["title"], [(t, col) for t, col in lines if t]


class _Card:
    """One shared hover card for the whole program."""

    win = None

    @classmethod
    def show(cls, anchor, process_name, x_root, y_root, extra="", **about):
        cls.hide()
        title, lines = card_lines(process_name, extra, **about)
        top = tk.Toplevel(anchor)
        top.wm_overrideredirect(True)
        try:
            top.wm_attributes("-topmost", True)
        except Exception:
            pass
        edge = tk.Canvas(top, height=3, highlightthickness=0, bg=CARD_BG)
        edge.pack(fill="x")
        body = tk.Frame(top, bg=CARD_BG, padx=12, pady=8)
        body.pack(fill="both")
        tk.Label(body, text=title, font=(_BODY, 10, "bold"), bg=CARD_BG, fg=TEXT,
                 anchor="w", justify="left", wraplength=320).pack(fill="x")
        if process_name and process_name.lower() != title.lower():
            tk.Label(body, text=process_name[:60], font=(_MONO, 7), bg=CARD_BG, fg=MUTED,
                     anchor="w").pack(fill="x", pady=(0, 4))
        for text, col in lines:
            tk.Label(body, text=text, font=(_BODY, 8), bg=CARD_BG, fg=col, anchor="w",
                     justify="left", wraplength=320).pack(fill="x", pady=(2, 0))
        top.update_idletasks()
        w, h = top.winfo_reqwidth(), top.winfo_reqheight()
        for i in range(0, w, 4):
            edge.create_rectangle(i, 0, i + 4, 3, outline="",
                                  fill=_blend(ACCENT_FROM, ACCENT_TO, i / max(w, 1)))
        x, y = place(x_root, y_root, w, h, top.winfo_vrootx(), top.winfo_vrooty(),
                     top.winfo_vrootwidth() or top.winfo_screenwidth(), top.winfo_vrootheight() or top.winfo_screenheight())
        top.wm_geometry(f"+{x}+{y}")
        cls.win = top

    @classmethod
    def hide(cls):
        if cls.win is not None:
            try:
                cls.win.destroy()
            except Exception:
                pass
            cls.win = None


def place(x_root, y_root, w, h, left, top, width, height) -> tuple[int, int]:
    """Right and below the pointer, or on the other side where it would leave
    the screen. The pointer is never under the card (it would flicker)."""
    x = x_root + 18 if x_root + 18 + w <= left + width - 8 else x_root - w - 12
    y = y_root + 14 if y_root + 14 + h <= top + height - 8 else y_root - h - 10
    return max(x, left + 4), max(y, top + 4)


def tip(widgets, process_name, extra="", **about) -> None:
    """Only the card, for rows with a hover and a click of their own (Startup
    Manager, the mini monitor, names in the chat). process_name may be a
    function."""
    name_of = process_name if callable(process_name) else (lambda: process_name)
    widgets = [w for w in widgets if w is not None]
    if not widgets:
        return
    row, state = widgets[0], {"after": None}

    def _stop(e=None):
        if state["after"]:
            try:
                row.after_cancel(state["after"])
            except Exception:
                pass
            state["after"] = None
        _Card.hide()

    def _enter(e=None):
        _stop()
        name = name_of()
        if not name and not about.get("label"):
            return
        x, y = (e.x_root, e.y_root) if e is not None else (row.winfo_rootx(), row.winfo_rooty())
        state["after"] = row.after(SHOW_DELAY_MS, lambda: _Card.show(row, name, x, y, extra, **about))
    for w in widgets:
        w.bind("<Enter>", _enter, add="+")
        w.bind("<Leave>", _stop, add="+")
        w.bind("<ButtonPress>", _stop, add="+")
    row.bind("<Destroy>", lambda e=None: _stop() if e is None or e.widget is row else None, add="+")


def _center(win):
    fn = getattr(win, "open_process_center", None)
    return fn if callable(fn) else None


def bind(widgets, process_name, win=None) -> None:
    """Make a row of widgets point at one process. The first widget is the
    row: its background and every child's change together on hover.
    process_name may be a function returning the current name, for rows
    that show a different process on every refresh (Dashboard TOP 5)."""
    if not widgets or not process_name:
        return
    name_of = process_name if callable(process_name) else (lambda: process_name)
    widgets = [w for w in widgets if w is not None]
    row = widgets[0]
    state = {"bg": {}, "after": None}

    def _paint(on):
        for w in widgets:
            try:
                if on:
                    state["bg"].setdefault(w, w.cget("bg"))
                    w.config(bg=HOVER_BG)
                elif w in state["bg"]:
                    w.config(bg=state["bg"][w])
            except Exception:
                pass

    def _enter(e=None):
        _paint(True)
        if state["after"]:
            try:
                row.after_cancel(state["after"])
            except Exception:
                pass
        name = name_of()
        if not name:
            return
        x, y = (e.x_root, e.y_root) if e is not None else (row.winfo_rootx(), row.winfo_rooty())
        hint = _tx("click") if _center(win) else ""
        state["after"] = row.after(SHOW_DELAY_MS, lambda: _Card.show(row, name, x, y, hint))

    def _leave(e=None):
        # leaving a child into its own row is not leaving the row
        try:
            under = row.winfo_containing(row.winfo_pointerx(), row.winfo_pointery())
        except Exception:
            under = None
        if under is not None and (under is row or str(under).startswith(str(row) + ".")):
            return
        _paint(False)
        if state["after"]:
            try:
                row.after_cancel(state["after"])
            except Exception:
                pass
            state["after"] = None
        _Card.hide()

    def _click(e=None):
        open_fn = _center(win)
        name = name_of()
        if open_fn is None or not name:
            return
        _Card.hide()
        open_fn(name)

    for w in widgets:
        try:
            w.bind("<Enter>", _enter, add="+")
            w.bind("<Leave>", _leave, add="+")
            w.bind("<Button-1>", _click, add="+")
            if _center(win):
                w.config(cursor="hand2")
        except Exception:
            pass
