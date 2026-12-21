"""utils.app_icon - the PC Workman icon on every window and the taskbar
(2026-12-07).

Found 07.12: every build since the splash screen showed Tk's feather on the
taskbar and in the title bar (ZIP and Store). The splash is the process's
first tk.Tk(); once it is destroyed, the main window's `iconphoto` no longer
reaches Windows (the window class keeps the icon of the first interpreter).
Tested: iconphoto alone -> feather; iconbitmap on the main root -> feather;
the icon set on the FIRST root -> logo.

    apply(root)   call right after every tk.Tk() (splash first):
                  1. wm iconbitmap -default <PCWorkman.ico>  (class icon, all toplevels)
                  2. wm iconphoto -default <app_icon.png>    (crisp large icon)
                  3. WM_SETICON on the window itself through Windows, once it
                     is mapped: works whatever Tk's interpreters did.
Never raises.
"""
from __future__ import annotations

import os
import sys

_keep: list = []   # icon handles (plain ints) must outlive the call


def paths() -> tuple[str, str]:
    """(PCWorkman.ico, app_icon.png) inside the bundle (or the source tree)."""
    try:
        from utils.paths import BUNDLE_DIR as base
    except Exception:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    d = os.path.join(base, "data", "icons")
    return os.path.join(d, "PCWorkman.ico"), os.path.join(d, "app_icon.png")


def _win32_seticon(root, ico: str) -> bool:
    if sys.platform != "win32" or not os.path.exists(ico):
        return False
    try:
        import ctypes
        import ctypes.wintypes as wt
        u = ctypes.windll.user32
        u.GetParent.restype = wt.HWND
        u.GetParent.argtypes = [wt.HWND]
        u.LoadImageW.restype = wt.HANDLE
        u.LoadImageW.argtypes = [wt.HINSTANCE, wt.LPCWSTR, wt.UINT, ctypes.c_int, ctypes.c_int, wt.UINT]
        u.SendMessageW.restype = ctypes.c_void_p
        u.SendMessageW.argtypes = [wt.HWND, wt.UINT, ctypes.c_void_p, ctypes.c_void_p]
        hwnd = u.GetParent(root.winfo_id()) or root.winfo_id()
        ok = False
        for which, metric in ((1, 11), (0, 49)):        # ICON_BIG / SM_CXICON, ICON_SMALL / SM_CXSMICON
            size = u.GetSystemMetrics(metric) or (32 if which else 16)
            h = u.LoadImageW(None, ico, 1, size, size, 0x10)  # IMAGE_ICON, LR_LOADFROMFILE
            if h:
                _keep.append(h)
                u.SendMessageW(hwnd, 0x80, which, h)          # WM_SETICON
                ok = True
        return ok
    except Exception:
        return False


def apply(root) -> None:
    ico, png = paths()
    try:
        if os.path.exists(ico):
            root.iconbitmap(default=ico)
    except Exception:
        pass
    try:
        if os.path.exists(png):
            from PIL import Image, ImageTk
            img = ImageTk.PhotoImage(Image.open(png), master=root)
            # kept on the root, so it dies with its own interpreter (a Tk image
            # freed later from another thread aborts the process)
            root._pcw_icon_img = img
            root.iconphoto(True, img)
    except Exception:
        pass

    def _on_map(e=None):
        if e is not None and getattr(e, "widget", root) is not root:
            return
        _win32_seticon(root, ico)

    try:
        root.bind("<Map>", _on_map, add="+")
        if root.winfo_ismapped():
            _on_map()
    except Exception:
        pass
