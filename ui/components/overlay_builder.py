"""ui/components/overlay_builder.py - the in-game overlay builder (2.0.0, 2026-12-07).

From Marcin's 2.0.0 list: build the overlay out of sections that you switch
on and drag into order, with a live preview beside them.

  - four ready sets on top: Minimal, Gamer, Overclock, Full;
  - one row per section (CPU, GPU, RAM, power, disk, network) with a drag
    handle (and arrows), an ON/OFF switch and a chip per reading in it;
    FPS (with the 1% low) sits on its own row, as it is the tall box on
    the right of the overlay;
  - the preview on the right is drawn by render_preview(), the same rows,
    colours, sizes and theme the overlay itself uses (ingame_overlay);
  - size, theme and opacity under the preview.

The order of the sections IS the order of the overlay's rows: the metric
list is saved section by section (ingame_overlay.section_order reads it
back). Nothing here starts the overlay; "Use this overlay" saves and returns.
"""
from __future__ import annotations

import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR

try:
    from utils.fonts import MONO as _MONO
except Exception:                                   # pragma: no cover
    _MONO = "Consolas"

BG = "#0a0e14"
CARD = "#11131c"
CARD_OFF = "#0d1017"
LINE = "#1f2333"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"
DIM = "#4b5563"
VIOLET = "#7c3aed"
VIOLET_L = "#c4b5fd"


def _L(pl: str, en: str) -> str:
    """Polish or English by the interface language."""
    try:
        from utils.i18n import get_lang
        return en if get_lang() == "en" else pl
    except Exception:
        return pl


def _ov():
    import ui.components.ingame_overlay as ov
    return ov


def section_name(sec: str) -> str:
    names = {"CPU": _L("Procesor", "CPU"), "GPU": _L("Karta graficzna", "Graphics card"),
             "RAM": _L("Pamięć RAM", "Memory"), "Voltage": _L("Zasilanie (V)", "Power (V)"),
             "Disk": _L("Dysk", "Disk"), "Net": _L("Sieć", "Network"),
             "FPS": _L("Klatki (FPS)", "Frames (FPS)")}
    return names.get(sec, sec)


def preset_name(key: str) -> str:
    return {"minimal": _L("Minimalny", "Minimal"), "gamer": _L("Gracz", "Gamer"),
            "overclock": _L("Overclock", "Overclock"), "full": _L("Pełny", "Full")}.get(key, key)


def metric_name(mid: str) -> str:
    names = {
        "cpu_pct": _L("Obciążenie", "Load"), "cpu_temp": _L("Temperatura", "Temperature"),
        "cpu_mhz": _L("Taktowanie", "Clock"), "cpu_power": _L("Pobór mocy", "Power"),
        "gpu_pct": _L("Obciążenie", "Load"), "gpu_temp": _L("Temperatura", "Temperature"),
        "gpu_vram": _L("VRAM", "VRAM"), "gpu_power": _L("Pobór mocy", "Power"),
        "ram_pct": _L("Zajętość %", "Used %"), "ram_gb": _L("Zajęte GB", "Used GB"),
        "vcore": _L("Vcore", "Vcore"), "v12": _L("Linia 12V", "12V rail"),
        "disk_read": _L("Odczyt", "Read"), "disk_write": _L("Zapis", "Write"),
        "disk_temp": _L("Temperatura", "Temperature"),
        "ping": _L("Ping", "Ping"), "net_down": _L("Pobieranie", "Download"),
        "net_up": _L("Wysyłanie", "Upload"), "fps": _L("FPS + 1% low", "FPS + 1% low"),
    }
    return names.get(mid, mid)


def section_of(mid: str) -> str:
    m = _ov().METRICS.get(mid)
    return m[0] if m else ""


def fields(sec: str) -> list:
    return [mid for mid, m in _ov().METRICS.items() if m[0] == sec]


def normalize(metrics, order) -> list:
    """The metric list section by section in `order`, each section's
    readings in catalogue order, FPS last. Unknown ids are dropped."""
    chosen = set(metrics)
    out = []
    for sec in order:
        out += [m for m in fields(sec) if m in chosen]
    if "fps" in chosen:
        out.append("fps")
    return out


def initial_order(metrics) -> list:
    ov = _ov()
    order = ov.section_order(metrics)
    return order + [s for s in ov.SECTIONS if s not in order]


def render_preview(par, metrics, style=None):
    """Mini render of the overlay 1:1 with the live one: section rows on the
    left, FPS as a tall box on the right; samples instead of live values."""
    ov = _ov()
    rows = ov.group_rows(metrics)
    lp, vp, fp, panel, value, sep, _a = ov.resolve_style(style)
    pv = tk.Frame(par, bg=panel, padx=8, pady=5, highlightthickness=1, highlightbackground=sep)
    has_fps = "fps" in metrics
    if not rows and not has_fps:
        tk.Label(pv, text=_L("(pusto: włącz sekcję)", "(empty: switch a section on)"),
                 font=(_MONO, 8), bg=panel, fg="#82909f").pack(anchor="w")
        return pv
    left = tk.Frame(pv, bg=panel)
    left.pack(side="left")
    for r, (label, color, mids) in enumerate(rows):
        tk.Label(left, text=label, font=(_BODY, lp, "bold"), bg=panel, fg=color,
                 anchor="w").grid(row=r, column=0, sticky="w", padx=(0, 10), pady=1)
        for c, mid in enumerate(mids):
            sample = ov.METRICS.get(mid, ("", "--"))[1]
            tk.Label(left, text=sample, font=(_MONO, vp, "bold"), bg=panel, fg=value,
                     anchor="e").grid(row=r, column=c + 1, sticky="e", padx=(0, 8), pady=1)
    if has_fps:
        tk.Frame(pv, bg=sep, width=1).pack(side="left", fill="y", padx=8)
        fb = tk.Frame(pv, bg=panel)
        fb.pack(side="left", fill="y")
        tk.Label(fb, text="FPS", font=(_BODY, lp, "bold"), bg=panel, fg="#a78bfa").pack(expand=True)
        tk.Label(fb, text="60", font=(_MONO, fp, "bold"), bg=panel, fg=value).pack(expand=True)
        tk.Label(fb, text="1% 48", font=(_MONO, max(7, lp - 1)), bg=panel, fg="#a78bfa").pack()
    return pv


def build_overlay_builder(parent, state, save, on_done):
    """state: {"custom": [metric ids], "style": {...}}; save(preset_key)
    persists state; on_done() leaves the builder. Returns the root frame;
    root.builder exposes the actions for tests."""
    ov = _ov()
    root = tk.Frame(parent, bg=BG)
    root.pack(fill="both", expand=True)
    st = {"order": initial_order(state["custom"]), "drag": None, "preset": None}
    cards: dict = {}

    # ── top: title + ready sets ──────────────────────────────────────────────
    top = tk.Frame(root, bg=BG)
    top.pack(fill="x", pady=(4, 8))
    tk.Label(top, text=_L("Kreator nakładki", "Overlay builder"), font=(_HDR, 12),
             bg=BG, fg=TEXT).pack(side="left")
    pres_box = tk.Frame(top, bg=BG)
    pres_box.pack(side="right")
    tk.Label(pres_box, text=_L("Gotowe zestawy:", "Ready sets:"), font=(_BODY, 8),
             bg=BG, fg=MUTED).pack(side="left", padx=(0, 6))
    pres_chips = {}
    for key in ov.PRESETS:
        ch = tk.Label(pres_box, text=preset_name(key), font=(_BODY, 8, "bold"), padx=10, pady=3,
                      bg="#161922", fg=MUTED, cursor="hand2")
        ch.pack(side="left", padx=2)
        ch.bind("<Button-1>", lambda e=None, k=key: apply_preset(k))
        pres_chips[key] = ch

    cols = tk.Frame(root, bg=BG)
    cols.pack(fill="both", expand=True)
    right = tk.Frame(cols, bg=BG)
    right.pack(side="right", fill="y", padx=(12, 0))
    left = tk.Frame(cols, bg=BG)
    left.pack(side="left", fill="both", expand=True)
    tk.Label(left, text=_L("Sekcje: włącz, wybierz odczyty, przeciągnij za ⠿, by zmienić kolejność",
                           "Sections: switch on, pick readings, drag by ⠿ to reorder"),
             font=(_BODY, 7), bg=BG, fg=MUTED, anchor="w").pack(fill="x", pady=(0, 3))
    list_f = tk.Frame(left, bg=BG)
    list_f.pack(fill="x")
    fps_f = tk.Frame(left, bg=BG)
    fps_f.pack(fill="x", pady=(4, 0))

    tk.Label(right, text=_L("Podgląd na żywo", "Live preview"), font=(_BODY, 7, "bold"),
             bg=BG, fg=MUTED).pack(anchor="w")
    prev_holder = tk.Frame(right, bg=BG)
    prev_holder.pack(anchor="w", pady=(3, 10))
    style_f = tk.Frame(right, bg=BG)
    style_f.pack(fill="x")

    # ── state changes ────────────────────────────────────────────────────────
    def commit(preset=None):
        state["custom"] = normalize(state["custom"], st["order"])
        st["preset"] = preset
        save(preset or "custom")
        redraw()

    def apply_preset(key):
        state["custom"] = list(ov.PRESETS[key])
        st["order"] = initial_order(state["custom"])
        commit(key)

    def toggle_metric(mid):
        if mid in state["custom"]:
            state["custom"].remove(mid)
        else:
            state["custom"].append(mid)
        commit()

    def toggle_section(sec):
        fs = fields(sec) if sec != "FPS" else ["fps"]
        if any(m in state["custom"] for m in fs):
            state["custom"] = [m for m in state["custom"] if m not in fs]
        else:
            state["custom"].append(fs[0])
        commit()

    def move(sec, delta):
        o = st["order"]
        i = o.index(sec)
        j = max(0, min(len(o) - 1, i + delta))
        if i != j:
            o.insert(j, o.pop(i))
            commit()

    # ── drawing ──────────────────────────────────────────────────────────────
    def chip(par, text, on, cmd, color):
        c = tk.Label(par, text=text, font=(_BODY, 8, "bold" if on else "normal"), padx=8, pady=2,
                     bg="#1d1736" if on else "#161922", fg=color if on else MUTED, cursor="hand2")
        c.pack(side="left", padx=2)
        c.bind("<Button-1>", lambda e=None: cmd())
        return c

    def section_card(par, sec, color, ids):
        on = any(m in state["custom"] for m in ids)
        card = tk.Frame(par, bg=CARD if on else CARD_OFF, highlightthickness=1,
                        highlightbackground=LINE)
        card.pack(fill="x", pady=2)
        bg = CARD if on else CARD_OFF
        tk.Frame(card, bg=color if on else DIM, width=3).pack(side="left", fill="y")
        row = tk.Frame(card, bg=bg)
        row.pack(side="left", fill="x", expand=True, padx=(6, 6), pady=4)
        handle = None
        if sec != "FPS":
            handle = tk.Label(row, text="⠿", font=(_BODY, 11, "bold"), bg=bg, fg=MUTED, cursor="fleur")
            handle.pack(side="left")
        tk.Label(row, text=section_name(sec), font=(_BODY, 9, "bold"), bg=bg,
                 fg=TEXT if on else MUTED, width=15, anchor="w").pack(side="left", padx=(4, 0))
        sw = tk.Label(row, text="ON" if on else "OFF", font=(_BODY, 7, "bold"), padx=6, pady=1,
                      bg="#166534" if on else "#2a2d35", fg="#86efac" if on else MUTED, cursor="hand2")
        sw.pack(side="left", padx=(0, 8))
        sw.bind("<Button-1>", lambda e=None, s=sec: toggle_section(s))
        for mid in ids:
            chip(row, metric_name(mid), mid in state["custom"], lambda m=mid: toggle_metric(m), color)
        if sec != "FPS":
            arrows = tk.Frame(row, bg=bg)
            arrows.pack(side="right")
            for txt, d in (("▲", -1), ("▼", 1)):
                a = tk.Label(arrows, text=txt, font=(_BODY, 7), bg=bg, fg=MUTED, cursor="hand2", padx=3)
                a.pack(side="left")
                a.bind("<Button-1>", lambda e=None, s=sec, dd=d: move(s, dd))
            handle.bind("<ButtonPress-1>", lambda e=None, s=sec: st.update(drag=s))
            handle.bind("<B1-Motion>", lambda e=None, s=sec: drag_to(s, e.y_root) if e is not None else None)
            handle.bind("<ButtonRelease-1>", lambda e=None: end_drag())
        cards[sec] = card
        return card

    def drag_to(sec, y_root):
        """While dragging: move the section to the slot under the pointer
        (repacked only, no rebuild, so the drag keeps going)."""
        o = st["order"]
        i = o.index(sec)
        others = [s for s in o if s != sec and cards.get(s) is not None]
        target = sum(1 for s in others
                     if cards[s].winfo_rooty() + cards[s].winfo_height() / 2 < y_root)
        if target != i:
            o.insert(target, o.pop(i))
            for s in o:
                cards[s].pack_forget()
            for s in o:
                cards[s].pack(in_=list_f, fill="x", pady=2)

    def end_drag():
        if st["drag"]:
            st["drag"] = None
            commit()

    def draw_style():
        for w in style_f.winfo_children():
            w.destroy()
        cur = {**ov.DEFAULT_STYLE, **(state.get("style") or {})}

        def set_style(k, v):
            state.setdefault("style", {})[k] = v
            save(st["preset"] or "custom")
            redraw()
        for title, key, opts in ((_L("Rozmiar", "Size"), "size", [("S", "S"), ("M", "M"), ("L", "L")]),
                                 (_L("Motyw", "Theme"), "theme",
                                  [("dark", _L("Ciemny", "Dark")), ("slate", "Slate"),
                                   ("contrast", _L("Kontrast", "Contrast"))])):
            r = tk.Frame(style_f, bg=BG)
            r.pack(fill="x", pady=2)
            tk.Label(r, text=title, font=(_BODY, 7, "bold"), bg=BG, fg=MUTED, width=9,
                     anchor="w").pack(side="left")
            for v, lbl in opts:
                chip(r, lbl, cur.get(key) == v, lambda k=key, vv=v: set_style(k, vv), VIOLET_L)
        r = tk.Frame(style_f, bg=BG)
        r.pack(fill="x", pady=2)
        tk.Label(r, text=_L("Krycie", "Opacity"), font=(_BODY, 7, "bold"), bg=BG, fg=MUTED, width=9,
                 anchor="w").pack(side="left")
        op = int(cur.get("opacity") or 80)
        for txt, d in (("−", -5), ("＋", 5)):
            chip(r, txt, False, lambda dd=d: set_style("opacity", max(40, min(95, op + dd))), VIOLET_L)
        tk.Label(r, text=f"{op}%", font=(_MONO, 8, "bold"), bg=BG, fg=VIOLET_L).pack(side="left", padx=6)
        done = tk.Label(style_f, text=_L("Użyj tej nakładki  →", "Use this overlay  →"),
                        font=(_BODY, 9, "bold"), bg=VIOLET, fg="#ffffff", padx=16, pady=8, cursor="hand2")
        done.pack(anchor="e", pady=(14, 0))
        done.bind("<Button-1>", lambda e=None: on_done())
        tk.Label(style_f, text=_L("W grze: klik lewym lub prawym na nakładce przenosi ją do kolejnego rogu.",
                                  "In game: a left or right click on the overlay moves it to the next corner."),
                 font=(_BODY, 7), bg=BG, fg=MUTED, wraplength=300, justify="left",
                 anchor="w").pack(fill="x", pady=(10, 0))
        if "ping" in state["custom"]:
            from core.net_ping import TARGET
            tk.Label(style_f, text=_L(f"Ping: małe echo co 2 s do {TARGET}, tylko gdy nakładka jest włączona.",
                                      f"Ping: a small echo every 2 s to {TARGET}, only while the overlay is on."),
                     font=(_BODY, 7), bg=BG, fg=MUTED, wraplength=300, justify="left",
                     anchor="w").pack(fill="x", pady=(4, 0))

    def redraw():
        for w in list_f.winfo_children() + fps_f.winfo_children():
            w.destroy()
        cards.clear()
        for sec in st["order"]:
            section_card(list_f, sec, ov.ROW_COLOR[sec], fields(sec))
        section_card(fps_f, "FPS", "#a78bfa", ["fps"])
        for k, ch in pres_chips.items():
            on = state["custom"] == normalize(ov.PRESETS[k], initial_order(ov.PRESETS[k]))
            ch.config(bg="#2a1f4a" if on else "#161922", fg=VIOLET_L if on else MUTED)
        for w in prev_holder.winfo_children():
            w.destroy()
        render_preview(prev_holder, state["custom"], state.get("style")).pack(anchor="w")
        draw_style()

    state["custom"] = normalize(state["custom"], st["order"])
    redraw()
    root.builder = {"preset": apply_preset, "metric": toggle_metric, "section": toggle_section,
                    "move": move, "drag_to": drag_to, "end_drag": end_drag, "state": st,
                    "cards": cards, "preview": prev_holder, "chips": pres_chips}
    return root
