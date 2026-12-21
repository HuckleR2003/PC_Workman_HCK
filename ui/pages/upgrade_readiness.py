# ui/pages/upgrade_readiness.py
"""
Upgrade Readiness page - "will that part fit this PC?"

Reached from My PC > Components (per-part buttons), First Setup & Drivers and
Monitoring & Alerts, via ExpandedMainWindow.open_upgrade_readiness(). All the
intelligence lives in core/hardware_compat.py - this file only renders:

  YOUR PLATFORM card  - live machine identity (socket / chipset / GPU / RAM)
  search row          - type the planned purchase ('i5 11400F', 'RTX 4070',
                        'DDR5 6000'), Enter or CHECK
  quick-pick chips    - suggest_upgrades() picks that make sense HERE
  verdict card        - green / amber / red with reasons and notes
"""
from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import threading
import tkinter as tk

from ui.components.fit import wrap_to_width

try:
    from utils.i18n import t as _t_i18n
except Exception:
    def _t_i18n(key, default=None, **kw):
        return default if default is not None else key


def _L(pl: str, en: str) -> str:
    """Polish or English by the interface language (2026-12-06, audit 2.0 K10:
    the whole page was English in the Polish interface)."""
    try:
        from utils.i18n import get_lang
        return en if get_lang() == "en" else pl
    except Exception:
        return en

try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR = _FONT_HDR
_BODY = _UIF
_MONO = _UIF                # one family since 2.0.0

BG = "#0a0e14"
CARD = "#10141d"
LINE = "#1e2535"

# verdict -> accent colour (green = go, amber = go with homework, red = stop)
_VERDICT_COLOR = {
    "compatible": "#10b981", "info": "#10b981",
    "bios_update": "#f59e0b", "vendor_dependent": "#f59e0b",
    "check_support_list": "#f59e0b", "downgrade": "#f59e0b",
    "chipset_blocked": "#ef4444", "needs_new_board": "#ef4444",
    "incompatible": "#ef4444",
    "unknown_part": "#64748b", "unknown_current": "#64748b",
}


# verdict -> loud status badge on the verdict card (one-glance answer)
_VERDICT_BADGE = {
    "compatible": "FITS", "info": "OK",
    "bios_update": "BIOS UPDATE", "vendor_dependent": "CHECK VENDOR",
    "check_support_list": "VERIFY", "downgrade": "DOWNGRADE",
    "chipset_blocked": "BLOCKED", "needs_new_board": "NEW BOARD",
    "incompatible": "NOT COMPATIBLE",
    "unknown_part": "UNKNOWN", "unknown_current": "NO DATA",
}


def build_upgrade_readiness_page(win, parent, focus=None):
    """Build the page into *parent*. `focus` preselects a chip row
    ('cpu' | 'gpu' | 'ram') when the user arrived from a specific part."""
    from core import hardware_compat as hc

    page = tk.Frame(parent, bg=BG)
    page.pack(fill="both", expand=True, padx=14, pady=(8, 6))

    # ── YOUR PLATFORM ────────────────────────────────────────────────────
    plat_card = tk.Frame(page, bg=CARD, highlightbackground=LINE,
                         highlightthickness=1)
    plat_card.pack(fill="x")
    plat_head = tk.Frame(plat_card, bg=CARD)
    plat_head.pack(fill="x", padx=12, pady=(8, 2))
    tk.Label(plat_head, text=_L("TWOJA PLATFORMA", "YOUR PLATFORM"), font=(_MONO, 8, "bold"),
             bg=CARD, fg="#8a97ab").pack(side="left")
    plat_line = tk.Label(plat_head, text="", font=(_MONO, 8, "bold"),
                         bg=CARD, fg="#10b981")
    plat_line.pack(side="right")
    plat_body = tk.Frame(plat_card, bg=CARD)
    plat_body.pack(fill="x", padx=12, pady=(0, 8))
    loading = tk.Label(plat_body, text=_L("Odczytuję Twój sprzęt...", "Reading your hardware..."),
                       font=(_BODY, 9), bg=CARD, fg="#8d97a8")
    loading.pack(anchor="w")

    state = {"plat": None}

    def _plat_cell(row, label, value):
        cell = tk.Frame(row, bg=CARD)
        cell.pack(side="left", fill="x", expand=True)
        tk.Label(cell, text=label, font=(_BODY, 7), bg=CARD,
                 fg="#8d97a8", anchor="w").pack(fill="x")
        tk.Label(cell, text=value or "not detected", font=(_BODY, 9, "bold"),
                 bg=CARD, fg="#e2e8f0" if value else "#4b5563",
                 anchor="w").pack(fill="x")

    def _render_platform():
        try:
            if not plat_body.winfo_exists():
                return
        except Exception:
            return
        plat = state["plat"] or {}
        try:
            loading.destroy()
        except Exception:
            pass
        plat_line.config(text=hc.platform_label(plat))
        row = tk.Frame(plat_body, bg=CARD)
        row.pack(fill="x")
        cpu = plat.get("cpu")
        gpu = plat.get("gpu")
        _plat_cell(row, "CPU", cpu["label"] if cpu
                   else (plat.get("cpu_name") or "").strip()[:34])
        # the board and its RAM from the library when the model is known
        # (2026-11-28: it read "B760 / LGA1700" and "DDR4/DDR5 2133 MHz"
        # on a DDR4-only board with a 3200 kit running at 2133)
        brec = plat.get("board_rec")
        board_bits = " / ".join(filter(None, [plat.get("chipset"), plat.get("socket")]))
        if brec:
            name = (plat.get("board") or "").split("(")[0].strip()[:30]
            board_bits = f"{name or brec['chipset']} · {brec['form']}, {brec['slots']} " + _L("sloty RAM", "RAM slots")
        _plat_cell(row, _L("PŁYTA GŁÓWNA", "MOTHERBOARD"), board_bits)
        _plat_cell(row, "GPU", gpu["label"] if gpu
                   else (plat.get("gpu_name") or "").strip()[:30])
        ram_bits = [plat.get("ram_actual") or plat.get("ram_type") or ""]
        if plat.get("ram_speed"):
            ram_bits.append(f"{plat['ram_speed']} MHz")
        try:
            f = hc.ram_facts(plat)
            if f.get("xmp_off") and f.get("rated"):
                ram_bits.append(_L(f"(znamionowo {f['rated']})", f"(rated {f['rated']})"))
        except Exception:
            pass
        _plat_cell(row, "RAM", " ".join(b for b in ram_bits if b).strip())
        _render_chips()

    def _load_platform():
        # Worker thread: only compute; the page renders it (ui/bg.py)
        try:
            return hc.current_platform()
        except Exception:
            return {}

    def _platform_ready(plat):
        state["plat"] = plat
        _render_platform()

    # ── Search row ───────────────────────────────────────────────────────
    search = tk.Frame(page, bg=BG)
    search.pack(fill="x", pady=(10, 0))
    box = tk.Frame(search, bg="#12161f", highlightbackground="#2a3348",
                   highlightthickness=1)
    box.pack(side="left", fill="x", expand=True)
    entry = tk.Entry(box, font=(_MONO, 11), bg="#12161f", fg="#e8edf6",
                     insertbackground="#10b981", relief="flat", bd=0)
    entry.pack(fill="x", padx=10, ipady=7)

    btn = tk.Label(search, text=_L("SPRAWDŹ", "CHECK"), font=(_MONO, 10, "bold"),
                   bg="#10b981", fg="#04110b", padx=18, pady=8,
                   cursor="hand2")
    btn.pack(side="left", padx=(8, 0))
    btn.bind("<Enter>", lambda e=None: btn.config(bg="#34d399"))
    btn.bind("<Leave>", lambda e=None: btn.config(bg="#10b981"))

    # ── Live autocomplete list (fills as you type; invisible when empty) ──
    suggest_box = tk.Frame(page, bg=BG)
    suggest_box.pack(fill="x")

    tk.Label(page, text=_L(
                 "Wpisz część, którą chcesz kupić: procesor (i5 11400F, Ryzen 7 5800X3D), "
                 "kartę graficzną (RTX 4070, RX 7800 XT) albo RAM (DDR5 6000). "
                 "Zacznij pisać model i wybierz go z listy.",
                 "Type the part you plan to buy - a CPU "
                 "(i5 11400F, Ryzen 7 5800X3D), a GPU (RTX 4070, "
                 "RX 7800 XT) or RAM (DDR5 6000). Start typing a model "
                 "and pick it from the list."),
             font=(_BODY, 8), bg=BG, fg="#8d97a8", anchor="w",
             wraplength=820, justify="left").pack(fill="x", pady=(4, 0))

    # ── Quick-pick chips ─────────────────────────────────────────────────
    chips_row = tk.Frame(page, bg=BG)
    chips_row.pack(fill="x", pady=(6, 0))

    def _chip(parent_row, text, query):
        c = tk.Label(parent_row, text=text, font=(_MONO, 8), bg="#161b28",
                     fg="#94a3b8", padx=9, pady=3, cursor="hand2")
        c.pack(side="left", padx=(0, 6), pady=2)
        c.bind("<Enter>", lambda e=None: c.config(bg="#1f2739", fg="#e2e8f0"))
        c.bind("<Leave>", lambda e=None: c.config(bg="#161b28", fg="#94a3b8"))
        c.bind("<Button-1>", lambda e=None: _run_check(query))

    def _render_chips():
        try:
            if not chips_row.winfo_exists():
                return
        except Exception:
            return
        for w in chips_row.winfo_children():
            w.destroy()
        try:
            sug = hc.suggest_upgrades(state["plat"])
        except Exception:
            return
        order = ["cpu", "gpu", "ram"]
        if focus in order:                      # arrived from a specific part
            order.remove(focus)
            order.insert(0, focus)
        tk.Label(chips_row, text=_L("NA PRZYKŁAD:", "TRY:"), font=(_MONO, 8, "bold"),
                 bg=BG, fg="#7b8597").pack(side="left", padx=(0, 8))
        shown = 0
        for kind in order:
            for rec in sug.get(kind, []):
                if shown >= 6:
                    break
                if isinstance(rec, str):        # RAM entries are plain text
                    _chip(chips_row, rec, rec)
                else:
                    short = rec["label"].replace("Intel Core ", "") \
                                        .replace("NVIDIA GeForce ", "") \
                                        .replace("AMD Radeon ", "") \
                                        .replace("AMD ", "").replace("Intel ", "")
                    _chip(chips_row, short, short)
                shown += 1

    # ── Verdict area ─────────────────────────────────────────────────────
    result = tk.Frame(page, bg=BG)
    result.pack(fill="both", expand=True, pady=(10, 0))

    def _show_legend():
        """Placeholder shown before the first search: what the colors mean
        and what the check actually looks at."""
        for w in result.winfo_children():
            w.destroy()
        both = tk.Frame(result, bg=BG)
        both.pack(fill="x")
        for c in (0, 1):
            both.grid_columnconfigure(c, weight=1, uniform="ur")
        _advice_card(both).grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        card = tk.Frame(both, bg=CARD, highlightbackground=LINE,
                        highlightthickness=1)
        card.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        inner = tk.Frame(card, bg=CARD)
        inner.pack(fill="x", padx=14, pady=12)
        tk.Label(inner, text=_L("CO SPRAWDZAM", "WHAT THE CHECK LOOKS AT"), font=(_MONO, 8, "bold"),
                 bg=CARD, fg="#8a97ab", anchor="w").pack(fill="x")
        for dot, name, desc in (
                ("#10b981", _L("Pasuje", "Fits"),
                 _L("to samo gniazdo, Twój chipset go obsłuży, wkładasz i działa",
                    "same socket, your chipset runs it, drops straight in")),
                ("#f59e0b", _L("Jeden krok", "One step"),
                 _L("to samo gniazdo, ale potrzebna aktualizacja BIOS-u albo sprawdzenie listy producenta",
                    "same socket but needs a BIOS update, or verify the vendor list")),
                ("#ef4444", _L("Nie pasuje", "Won't fit"),
                 _L("inne gniazdo albo chipset blokuje: potrzebna nowa płyta",
                    "different socket or chipset-blocked - plan a new board"))):
            row = tk.Frame(inner, bg=CARD)
            row.pack(fill="x", pady=(6, 0))
            tk.Label(row, text=" ", bg=dot, width=2).pack(side="left")
            tk.Label(row, text=f"  {name}", font=(_HDR, 9, "bold"), bg=CARD,
                     fg=dot, anchor="w", width=10).pack(side="left")
            d = tk.Label(row, text=desc, font=(_BODY, 8), bg=CARD, fg="#8593a8", anchor="w", justify="left", width=1)
            d.pack(side="left", fill="x", expand=True)
            wrap_to_width(d, d, 4)
        more = tk.Label(inner, text=_L(
                 "Przy procesorze sprawdzam gniazdo, chipset, czy RAM zostaje i mocowanie chłodzenia. "
                 "Przy karcie graficznej: różnicę klasy, VRAM i zalecany zasilacz. Wszystko offline.",
                 "A CPU check reads socket, chipset, RAM carry-over "
                 "and cooler mount. A GPU check reads the class "
                 "delta, VRAM, and recommended PSU. All offline."),
                 font=(_BODY, 8), bg=CARD, fg="#8d97a8", anchor="w",
                 justify="left", width=1)
        more.pack(fill="x", pady=(10, 0))
        wrap_to_width(more, inner, 4)

    def _advice_card(parent_):
        """What would give the most here, with the numbers (core/upgrade_advice.py)."""
        card = tk.Frame(parent_, bg=CARD, highlightbackground="#14532d", highlightthickness=1)
        box = tk.Frame(card, bg=CARD)
        box.pack(fill="x", padx=14, pady=12)
        tk.Label(box, text=_L("CO DA NAJWIĘCEJ NA TYM PC", "WHAT GIVES THE MOST ON THIS PC"), font=(_BODY, 8, "bold"),
                 bg=CARD, fg="#34d399", anchor="w").pack(fill="x")
        wait = tk.Label(box, text=_L("Czytam Twoje 14 dni…", "Reading your 14 days…"), font=(_BODY, 9), bg=CARD, fg="#8593a8", anchor="w")
        wait.pack(fill="x", pady=(8, 0))

        def _draw(got):
            from core.upgrade_advice import advise
            from utils.i18n import get_lang
            wait.destroy()
            rows = advise(*got, lang=get_lang())
            if not rows:
                enough = int((got[1] or {}).get("days_with_data") or 0) >= 3
                _said(box, _L("Nic nie prosi się o wymianę", "Nothing asks to be replaced") if enough else
                      _L("Za mało historii", "Not enough history yet"),
                      _L("Żadna część nie stoi pod ścianą w ostatnich dwóch tygodniach.",
                         "No part was against the wall in the last two weeks.") if enough else
                      _L("Wróć po kilku dniach zwykłej pracy przy komputerze.", "Come back after a few days of normal use."),
                      "#34d399", None)
            for r in rows:
                free = r["kind"] == "free"
                _said(box, r["title"], r["why"], "#34d399" if free else "#fbbf24",
                      r["check"], _L("za darmo", "free") if free else "")
        from ui import bg as _bg
        from core.upgrade_advice import gather
        _bg.run(card, gather, _draw, name="upgrade-advice")
        return card

    def _said(box, head, why, col, check, tag=""):
        f = tk.Frame(box, bg=CARD)
        f.pack(fill="x", pady=(8, 0))
        tk.Frame(f, bg=col, width=3).pack(side="left", fill="y", padx=(0, 9))
        w = tk.Frame(f, bg=CARD)
        w.pack(side="left", fill="x", expand=True)
        top = tk.Frame(w, bg=CARD)
        top.pack(fill="x")
        if check:
            go = tk.Label(top, text=_L("Pokaż jak ›", "Show how ›") if check == "xmp" else _L("Sprawdź ›", "Check ›"),
                          font=(_BODY, 8, "bold"), bg=CARD, fg="#93c5fd", cursor="hand2")
            go.pack(side="right")
            go.bind("<Button-1>", lambda e=None: win.open_step_guide("xmp") if check == "xmp" else
                    entry.focus_set() if check in ("cpu", "gpu") else _run_check(check))
        tk.Label(top, text=head + (f"  ·  {tag}" if tag else ""), font=(_HDR, 10, "bold"), bg=CARD, fg="#e8edf6", anchor="w").pack(side="left")
        y = tk.Label(w, text=why, font=(_BODY, 8), bg=CARD, fg="#a9b7ca", anchor="w", justify="left", width=1)
        y.pack(fill="x")
        wrap_to_width(y, w, 4)

    def _render_verdict(v):
        for w in result.winfo_children():
            w.destroy()
        color = _VERDICT_COLOR.get(v.get("verdict"), "#64748b")
        card = tk.Frame(result, bg=CARD, highlightbackground=LINE,
                        highlightthickness=1)
        card.pack(fill="x")
        bar = tk.Frame(card, bg=color, width=4)
        bar.pack(side="left", fill="y")
        body = tk.Frame(card, bg=CARD)
        body.pack(side="left", fill="both", expand=True, padx=14, pady=10)

        tgt = v.get("target")
        title = tgt["label"] if tgt else (v.get("target_text") or "").strip()
        top = tk.Frame(body, bg=CARD)
        top.pack(fill="x")
        tk.Label(top, text=title, font=(_HDR, 11, "bold"), bg=CARD,
                 fg="#e8edf6", anchor="w").pack(side="left")
        if tgt and tgt.get("kind") == "cpu":
            tk.Label(top, text=f"{tgt['socket']} · {tgt['cores']}C/"
                               f"{tgt['threads']}T · {tgt['tdp']} W",
                     font=(_MONO, 8), bg=CARD, fg="#7b8597").pack(
                side="right")
        elif tgt and tgt.get("kind") == "gpu":
            tk.Label(top, text=f"{tgt['vram_gb']} GB · {tgt['tdp']} W · "
                               f"PSU {tgt['rec_psu']} W",
                     font=(_MONO, 8), bg=CARD, fg="#7b8597").pack(
                side="right")

        # Headline + loud status badge: the answer readable from across the
        # room - colour bar (left), coloured headline AND a filled pill.
        head_row = tk.Frame(body, bg=CARD)
        head_row.pack(fill="x", pady=(4, 6))
        tk.Label(head_row, text=v.get("headline", ""), font=(_HDR, 13, "bold"),
                 bg=CARD, fg=color, anchor="w").pack(side="left")
        _vk = v.get("verdict")
        badge_txt = _t_i18n(f"upgrade_readiness.badge_{_vk}",
                            _VERDICT_BADGE.get(_vk, "RESULT")) if _vk in _VERDICT_BADGE             else _L("WYNIK", "RESULT")
        badge_fg = "#ffffff" if color == "#ef4444" else "#081018"
        tk.Label(head_row, text=f" {badge_txt} ", font=(_MONO, 9, "bold"),
                 bg=color, fg=badge_fg, padx=8, pady=3).pack(side="right")
        for r in v.get("reasons", []):
            tk.Label(body, text="-  " + r, font=(_BODY, 9), bg=CARD,
                     fg="#cbd5e1", anchor="w", justify="left",
                     wraplength=820).pack(fill="x", pady=1)
        for n in v.get("notes", []):
            tk.Label(body, text="*  " + n, font=(_BODY, 8), bg=CARD,
                     fg="#8593a8", anchor="w", justify="left",
                     wraplength=820).pack(fill="x", pady=1)

    def _run_check(prefill=None):
        if prefill is not None:
            entry.delete(0, "end")
            entry.insert(0, prefill)
        text = entry.get().strip()
        if not text:
            return
        try:
            v = hc.check_upgrade(text, state["plat"])
        except Exception as ex:
            v = {"verdict": "unknown_part", "headline": "Check failed",
                 "reasons": [f"Internal error: {ex}"], "notes": [],
                 "target": None, "target_text": text}
        _render_verdict(v)

    # ── Autocomplete behaviour ───────────────────────────────────────────
    _KIND_TAG = {"cpu": ("CPU", "#3b82f6"), "gpu": ("GPU", "#8b5cf6")}

    def _clear_suggestions():
        for w in suggest_box.winfo_children():
            w.destroy()

    def _pick(label):
        _clear_suggestions()
        _run_check(label)

    def _update_suggestions(_e=None):
        # arrows/enter/escape do not re-query
        if _e is not None and _e.keysym in (
                "Return", "Up", "Down", "Escape", "Tab"):
            return
        _clear_suggestions()
        try:
            matches = hc.search_parts(entry.get(), limit=10)
        except Exception:
            matches = []
        if not matches:
            return
        panel = tk.Frame(suggest_box, bg="#0d111b",
                         highlightbackground="#2a3348", highlightthickness=1)
        panel.pack(fill="x", pady=(3, 0))
        for m in matches:
            row = tk.Frame(panel, bg="#0d111b", cursor="hand2")
            row.pack(fill="x")
            tag, tcol = _KIND_TAG.get(m["kind"], ("", "#64748b"))
            tk.Label(row, text=f" {tag} ", font=(_MONO, 7, "bold"),
                     bg=tcol, fg="#0b0e14").pack(side="left", padx=(6, 8),
                                                 pady=3)
            tk.Label(row, text=m["label"], font=(_MONO, 9), bg="#0d111b",
                     fg="#e2e8f0", anchor="w").pack(side="left")
            tk.Label(row, text=m.get("meta", ""), font=(_MONO, 7),
                     bg="#0d111b", fg="#8291a9", anchor="e").pack(
                side="right", padx=8)
            for w in (row,) + tuple(row.winfo_children()):
                w.bind("<Button-1>", lambda e=None, lbl=m["label"]: _pick(lbl))
                w.bind("<Enter>", lambda e=None, r=row: _hl(r, True))
                w.bind("<Leave>", lambda e=None, r=row: _hl(r, False))

    def _hl(row, on):
        try:
            bg = "#182034" if on else "#0d111b"
            row.config(bg=bg)
            for c in row.winfo_children():
                if c.cget("bg") in ("#0d111b", "#182034"):
                    c.config(bg=bg)
        except Exception:
            pass

    btn.bind("<Button-1>", lambda e=None: (_clear_suggestions(), _run_check()))
    entry.bind("<Return>", lambda e=None: (_clear_suggestions(), _run_check()))
    entry.bind("<KeyRelease>", _update_suggestions)
    entry.bind("<Escape>", lambda e=None: _clear_suggestions())

    # ── Footer ───────────────────────────────────────────────────────────
    try:
        s = hc.db_stats()
        foot = _L(
            f"Biblioteka offline v{s['version']}: {s['cpus']} procesorów · "
            f"{s['gpus']} kart · {s['chipsets']} chipsetów · {s.get('boards', 0)} płyt · "
            f"{s.get('ram_kits', 0)} zestawów RAM. To wskazówka: zawsze sprawdź listę "
            "procesorów obsługiwanych przez producenta płyty.",
            f"Offline library v{s['version']}: {s['cpus']} CPUs · "
            f"{s['gpus']} GPUs · {s['chipsets']} chipsets · {s.get('boards', 0)} boards · "
            f"{s.get('ram_kits', 0)} RAM kits. Guidance only - "
            "always cross-check the board vendor's CPU support list.")
    except Exception:
        foot = _L("Biblioteka offline. Sprawdź listę producenta płyty.",
                  "Offline library. Cross-check the board vendor's support list.")
    tk.Label(page, text=foot, font=(_BODY, 7), bg=BG,
             fg="#7b8597", anchor="w").pack(fill="x", side="bottom",
                                            pady=(6, 0))

    _show_legend()    # explain the colors before the first search

    from ui import bg as _bg_ui
    _bg_ui.run(page, _load_platform, _platform_ready, name="UpgradeReadinessScan")
    try:
        entry.focus_set()
    except Exception:
        pass
