"""ui.components.review_line - the quiet line that asks for a review
(core/review_ask.py holds the rules)."""
from __future__ import annotations

import tkinter as tk

from core import review_ask
from utils.fonts import UI as _BODY


def add(parent, bg="#0f1117", **pack) -> tk.Frame | None:
    """Packs the line into parent, or does nothing when it is not the time."""
    if not review_ask.may_ask():
        return None
    from utils.i18n import get_lang
    t = review_ask.TEXT["pl" if get_lang() == "pl" else "en"]
    box = tk.Frame(parent, bg=bg)
    box.pack(**(pack or {"fill": "x", "pady": (6, 0)}))
    tk.Label(box, text="♥", font=(_BODY, 9), bg=bg, fg="#f472b6").pack(side="left")
    tk.Label(box, text=t["ask"], font=(_BODY, 9), bg=bg, fg="#94a3b8").pack(side="left", padx=(6, 10))

    def end(action):
        action()
        box.destroy()
    for key, colour, action in (("go", "#5eead4", review_ask.open_page), ("no", "#64748b", review_ask.stop)):
        b = tk.Label(box, text=t[key], font=(_BODY, 9, "underline"), bg=bg, fg=colour, cursor="hand2")
        b.pack(side="left", padx=(0, 12))
        b.bind("<Button-1>", lambda e=None, a=action: end(a))
    review_ask.asked()
    return box
