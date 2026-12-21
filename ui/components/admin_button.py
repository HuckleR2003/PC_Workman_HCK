"""
ui/components/admin_button.py - "Allow as administrator", for this session (2026-12-12)
=======================================================================================
PC Workman runs as an ordinary user; a few places need more. There, next to
the sentence that says so, stands this button:

    click -> Windows asks (UAC) -> yes: PC Workman starts again as
    administrator on the same page, and a note says what works now
                                -> no:  nothing happens, everything stays

Only until it is closed: the next start is an ordinary one again. The setting
"Run as administrator" is something else, it asks at every start.

    add(parent, page, bg=...)   the button, or None when there is nothing to
                                ask for (already administrator, Store version)
    set_close(fn)               startup.py: how this copy closes
    page_from(argv)             startup.py: the page to open, from PAGES only
"""
from __future__ import annotations

import sys
import tkinter as tk

from utils.fonts import UI as _BODY
from utils.i18n import t as _t

FLAG = "--open"
# page id -> what works there only as administrator (locales: admin.<page id>)
PAGES = {
    "startup_manager": "startup entries shared by all users and the exact Windows start time",
    "services_manager": "stopping and starting services",
    "cleanup": "Windows' temporary files, downloaded updates, system reports and old Windows components",
    "driver_center": "installing drivers from Windows Update and the restore point",
    "turbo_boost": "the power plan and services in TURBO",
    "optimization": "stopping services and the power plan in TURBO",
}
_close = None


def set_close(fn) -> None:
    global _close
    _close = fn


def available() -> bool:
    """Is there anything to ask Windows for? Not in the Store version: its
    program file cannot be started that way."""
    from utils.admin import is_admin
    return sys.platform == "win32" and not is_admin() and "windowsapps" not in sys.executable.lower()


def ask(page: str) -> bool:
    """Windows' question. True: the new copy is starting, this one closes."""
    from utils.win_tools import restart
    if not restart(admin=True, extra=[FLAG, page] if page in PAGES else []):
        return False
    if _close is not None:
        _close()
    return True


def add(parent, page: str, bg: str | None = None):
    if not available():
        return None
    b = tk.Label(parent, text="🛡  " + _t("admin.button", "Allow as administrator"),
                 font=(_BODY, 8, "bold"), bg=bg or "#78350f", fg="#fffbeb", padx=10, pady=3, cursor="hand2")
    b.bind("<Button-1>", lambda e=None: ask(page))
    b.bind("<Enter>", lambda e=None: b.config(bg="#92400e"))
    b.bind("<Leave>", lambda e=None: b.config(bg=bg or "#78350f"))
    return b


# ── the other side: the copy that Windows started ─────────────────────────────
def page_from(argv: list) -> str:
    try:
        page = argv[argv.index(FLAG) + 1]
    except (ValueError, IndexError):
        return ""
    return page if page in PAGES else ""


def note(page: str) -> str:
    return _t("admin.note", "PC Workman runs as administrator now, until you close it. Unlocked:") \
        + " " + _t(f"admin.{page}", PAGES[page]) + "."


def arrive(root, navigate, argv: list) -> bool:
    """Open the page the user came from and say what works now."""
    from utils.admin import is_admin
    page = page_from(argv)
    if not page:
        return False
    root.after(600, lambda: navigate(page))
    if is_admin():
        from ui.components.system_toast import show_note_toast
        show_note_toast(root, "Administrator", note(page), delay_ms=1500)
    return True
