"""
Game profiles section  -  My PC › Gaming (2026-11-21)
The games PC Workman has seen, each with two switches: show the overlay
with the current layout when it starts, and TURBO when it starts.
Logic in core/game_profiles.py.
"""
from __future__ import annotations

import tkinter as tk

from utils.fonts import UI as _BODY

PANEL = "#0f1117"
ROW = "#141821"
TEXT = "#e5e7eb"
MUTED = "#8a97ab"
ON_BG, ON_FG = "#4c1d95", "#ede9fe"
OFF_BG, OFF_FG = "#1f2937", "#8a97ab"
SHOW = 8


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def build_game_profiles_section(parent, current_layout):
    """`current_layout()` -> (metrics, style) of the overlay as configured now."""
    from core import game_profiles as gp
    L = _lang()

    def _t(pl, en):
        return en if L == "en" else pl

    box = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground="#1f2937")
    box.pack(fill="x", pady=(10, 0))
    tk.Label(box, text=_t("PROFILE GIER", "GAME PROFILES"), font=(_BODY, 9, "bold"), bg=PANEL,
             fg="#a78bfa", anchor="w").pack(fill="x", padx=10, pady=(8, 0))
    try:
        from utils.admin import is_admin
        admin = bool(is_admin())
    except Exception:
        admin = False
    tk.Label(box, text=_t(
        "Gdy gra startuje: nakładka z układem zapisanym dla niej i TURBO usług. Po wyjściu z gry "
        "wszystko wraca. Nic nie dzieje się dla gry bez włączonego przełącznika."
        + ("" if admin else " TURBO wymaga uruchomienia jako administrator."),
        "When the game starts: the overlay with the layout saved for it, and TURBO services. When "
        "you quit, everything goes back. Nothing happens for a game with both switches off."
        + ("" if admin else " TURBO needs PC Workman running as administrator.")),
        font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w", justify="left", wraplength=620).pack(
        fill="x", padx=10, pady=(2, 6))
    lst = tk.Frame(box, bg=PANEL)
    lst.pack(fill="x", padx=10, pady=(0, 8))

    def _draw():
        for w in lst.winfo_children():
            w.destroy()
        games = gp.seen()[:SHOW]
        profs = gp.profiles()
        if not games:
            tk.Label(lst, text=_t("Uruchom grę, a pojawi się tutaj.", "Start a game and it shows up here."),
                     font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w").pack(fill="x")
            return
        for g in games:
            fam, name = g["family"], g.get("name") or g["family"]
            pr = profs.get(fam) or {}
            row = tk.Frame(lst, bg=ROW)
            row.pack(fill="x", pady=1)
            tk.Label(row, text=name[:40], font=(_BODY, 9), bg=ROW, fg=TEXT, anchor="w").pack(
                side="left", padx=8, pady=3)
            for key, label in (("turbo", "TURBO"), ("overlay", _t("Nakładka", "Overlay"))):
                on = bool(pr.get(key))
                b = tk.Label(row, text=("✓ " if on else "") + label, font=(_BODY, 8, "bold"),
                             bg=ON_BG if on else OFF_BG, fg=ON_FG if on else OFF_FG,
                             padx=8, pady=2, cursor="hand2")
                b.pack(side="right", padx=(0, 6), pady=3)
                b.bind("<Button-1>", lambda e=None, f=fam, n=name, k=key: _flip(f, n, k))

    def _flip(fam, name, key):
        pr = gp.profiles().get(fam) or {}
        overlay, turbo = bool(pr.get("overlay")), bool(pr.get("turbo"))
        if key == "overlay":
            overlay = not overlay
        else:
            turbo = not turbo
        metrics, style = pr.get("metrics"), pr.get("style")
        if key == "overlay" and overlay:
            try:
                metrics, style = current_layout()     # the layout as configured right now
            except Exception:
                pass
        gp.put(fam, name, overlay, turbo, metrics, style)
        _draw()

    _draw()
    return box
