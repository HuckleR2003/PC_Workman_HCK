"""ui.components.ask_gpt - "Ask hck_GPT" from anywhere in the program
(2026-11-28).

Pages called gpt_panel.ask() each in their own way (Cleanup, Process Center,
Fan Dashboard). One helper now:

    ask(app, "pytanie po polsku", "the question in English")
    ask_label(parent, app, q_pl, q_en, bg)      a small "Ask hck_GPT ›" link
    choice_menu(event, [(label, fn), ...])       a small menu under the mouse

The question goes to the chat in the interface language, as if typed, so it
lands in the chat history and the answer can be followed up.
"""
from __future__ import annotations

import tkinter as tk

from utils.fonts import UI as _BODY

LINK = "#a78bfa"
LINK_HOVER = "#c4b5fd"
MENU_BG = "#11151d"
MENU_ACTIVE = "#2b2150"
TEXT = "#e5e7eb"


def lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def ask(app, q_pl: str, q_en: str | None = None) -> bool:
    """Send the question to hck_GPT. False when the chat is not there."""
    panel = getattr(app, "gpt_panel", None)
    if panel is None or not hasattr(panel, "ask"):
        return False
    try:
        panel.ask(q_en if (lang() == "en" and q_en) else q_pl)
        return True
    except Exception:
        return False


def label_text() -> str:
    return "Ask hck_GPT ›" if lang() == "en" else "Zapytaj hck_GPT ›"


def ask_label(parent, app, q_pl: str, q_en: str, bg: str, font_size: int = 8) -> tk.Label:
    """A quiet link that asks hck_GPT the question on click."""
    w = tk.Label(parent, text=label_text(), font=(_BODY, font_size, "bold"), bg=bg,
                 fg=LINK, cursor="hand2")
    w.bind("<Button-1>", lambda e=None: ask(app, q_pl, q_en))
    w.bind("<Enter>", lambda e=None: w.config(fg=LINK_HOVER))
    w.bind("<Leave>", lambda e=None: w.config(fg=LINK))
    return w


def choice_menu(event, items) -> tk.Menu | None:
    """Pop a small menu at the mouse: items = [(label, callback), ...]."""
    if event is None:
        return None
    try:
        m = tk.Menu(event.widget, tearoff=0, bg=MENU_BG, fg=TEXT,
                    activebackground=MENU_ACTIVE, activeforeground=TEXT,
                    font=(_BODY, 9), bd=0, relief="flat")
        for text, fn in items:
            m.add_command(label="  " + text + "  ", command=fn)
        m.tk_popup(event.x_root, event.y_root)
        return m
    except Exception:
        return None
    finally:
        try:
            m.grab_release()
        except Exception:
            pass
