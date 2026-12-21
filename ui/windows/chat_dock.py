"""ui.windows.chat_dock - the chat on the right, the page beside it (2026-12-19).

"Maximize" made the chat cover nearly the whole page, so a question about
something on the page hid that something. Now the chat stands on the right
and the page keeps its full size: a normal window grows by the width of the
chat when the screen has room, a maximized one gives the chat its right part.
Only when neither fits the chat lies over the edge of the page.

    dock(win) -> width      undock(win)      grown(win) -> pixels added
    paused(win)             a with-block for code that sets the window's size
"""
from __future__ import annotations

import os
from contextlib import contextmanager

from utils import ui_scale as _uis

WIDTH = 440


def width() -> int:
    return int(WIDTH * max(1.0, _uis.SCALE))


def grown(win) -> int:
    return int((getattr(win, "_chat_dock", None) or {}).get("grown", 0))


def _work_area(root) -> tuple:
    """(left, right) of the monitor the window is on, without the taskbar."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            class INFO(ctypes.Structure):
                _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                            ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
            u = ctypes.windll.user32
            u.MonitorFromWindow.restype = ctypes.c_void_p
            u.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
            u.GetMonitorInfoW.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
            i = INFO()
            i.cbSize = ctypes.sizeof(INFO)
            if u.GetMonitorInfoW(u.MonitorFromWindow(root.winfo_id(), 2), ctypes.byref(i)):
                return i.rcWork.left, i.rcWork.right
        except Exception:
            pass
    return 0, root.winfo_screenwidth()


def plan(win_w: int, left: int, right: int, x: int, chat: int, page_least: int, page_now: int,
         fixed: bool) -> dict:
    """What to do, as numbers: how much the window grows, where its left edge
    goes and whether the page gives up the chat's width. No window needed."""
    grow = 0 if fixed else max(0, min(chat, (right - left) - win_w))
    new_x = x if not grow else max(left, min(x, right - win_w - grow))
    return {"grown": grow, "x": new_x, "beside": bool(grow and grow >= chat) or page_now + grow - chat >= page_least}


def _page_least() -> int:
    return int(_uis.compact_w() * 0.76)


def dock(win) -> int:
    root, chat = win.root, width()
    root.update_idletasks()
    if getattr(win, "_chat_dock", None):
        undock(win)
    left, right = _work_area(root)
    fixed = bool(win._is_maximized)
    try:
        fixed = fixed or root.state() != "normal"
    except Exception:
        pass
    w, h, x, y = root.winfo_width(), root.winfo_height(), root.winfo_x(), root.winfo_y()
    p = plan(w, left, right, x, chat, _page_least(), win.content_area.winfo_width(), fixed)
    win._chat_dock = p
    if p["grown"]:
        root.minsize(_uis.compact_w() + p["grown"], _uis.compact_h())
        root.geometry(f"{w + p['grown']}x{h}+{p['x']}+{y}")
    win.content_area.pack_configure(padx=(0, chat if p["beside"] else 0))
    root.update_idletasks()
    return chat


def undock(win) -> None:
    root, p = win.root, getattr(win, "_chat_dock", None)
    win._chat_dock = None
    win.content_area.pack_configure(padx=0)
    if p and p["grown"]:
        root.minsize(_uis.compact_w(), _uis.compact_h())
        try:
            if root.state() == "normal":
                root.geometry(f"{max(_uis.compact_w(), root.winfo_width() - p['grown'])}x{root.winfo_height()}")
        except Exception:
            pass
    root.update_idletasks()


@contextmanager
def paused(win):
    """The window changes its size inside: the chat steps aside first and
    comes back with the new measurements."""
    panel = getattr(win, "gpt_panel", None)
    on = panel is not None and getattr(panel, "docked", False)
    if on:
        undock(win)
    try:
        yield
    finally:
        if on:
            win.root.update_idletasks()
            panel._dock_now(True)
