"""
core/safe_mode.py - after three failed starts, start with less (2026-12-12)
===========================================================================
A program that starts with Windows and fails every time is a bad way to meet
someone in the morning. Browsers and Windows count failed starts and come
back with less; so does PC Workman.

    begin()      first thing after the one-copy check: counts this start
    healthy()    the window has lived for HEALTHY_S, or was closed normally
    active       True: no TURBO, no overlay, no automatic actions; nothing is
                 paused, slowed down or stopped (core/change_journal.py
                 takes no new entries, and no record means no change)
    leave()      "Start normally": forget the failed starts and start again

A start counts as failed when neither healthy() happened. A new version
starts counting from zero: it may be the fix. In safe mode everything changed
for a while is put back (core/undo_all.py) and the history file is checked.
"""
from __future__ import annotations

import os
import time

LIMIT = 3
HEALTHY_S = 30
active = False


def _path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "recovery", "starts.json")


def _version() -> str:
    try:
        from utils.app_version import APP_VERSION
        return APP_VERSION
    except Exception:
        return ""


def begin() -> bool:
    """Count this start. True = safe mode."""
    global active
    from utils.prefs_io import load_json, save_json
    d = load_json(_path(), {})
    failed = 0
    if isinstance(d, dict) and d.get("version") == _version():
        try:
            failed = max(0, int(d.get("failed", 0)))
        except (TypeError, ValueError):
            failed = 0
    active = failed >= LIMIT
    save_json(_path(), {"version": _version(), "failed": failed + 1, "ts": time.time()})
    return active


def healthy() -> None:
    """This start was fine. In safe mode the count stays until the user
    starts normally: the next start would otherwise fail again."""
    if active:
        return
    from utils.prefs_io import remove_json
    remove_json(_path())


def leave() -> bool:
    """Start normally: count from zero and start again. The caller closes
    this copy when True."""
    from utils.prefs_io import remove_json
    from utils.win_tools import restart
    remove_json(_path())
    return restart()


def settle() -> None:
    """On a worker, in safe mode only: put back what is still changed."""
    if not active:
        return
    try:
        from core import undo_all
        undo_all.run()
    except Exception:
        pass


def banner(root, close) -> None:
    """A strip at the bottom of the window: what this is, and the way out."""
    import tkinter as tk
    from utils.fonts import UI as _BODY
    try:
        from utils.i18n import get_lang
        pl = get_lang() != "en"
    except Exception:
        pl = True
    bar = tk.Frame(root, bg="#422006", highlightthickness=1, highlightbackground="#92400e")
    bar.place(relx=0, rely=1.0, anchor="sw", relwidth=1.0)
    tk.Label(bar, text=("Tryb bezpieczny po trzech nieudanych startach: bez TURBO, nakładki i automatów."
                        if pl else
                        "Safe mode after three failed starts: no TURBO, no overlay, no automatic actions."),
             font=(_BODY, 9), bg="#422006", fg="#fde68a").pack(side="left", padx=12, pady=6)
    b = tk.Label(bar, text="Uruchom normalnie" if pl else "Start normally", font=(_BODY, 9, "bold"),
                 bg="#f59e0b", fg="#1c1917", padx=12, pady=3, cursor="hand2")
    b.pack(side="right", padx=12, pady=4)
    b.bind("<Button-1>", lambda e=None: close() if leave() else None)
    bar.lift()
    return bar
