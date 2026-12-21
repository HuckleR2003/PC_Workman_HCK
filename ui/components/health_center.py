"""ui.components.health_center - My PC → Health, the health centre
(2026-11-20).

A score 0-100 from core.health_score (the event log, drives, temperatures
in games, memory, the graphics driver, startup) as a ring, and one bar per
part with its reason. A click on a bar opens the place where that part is
looked after. Computed once, in a background thread (the event log and the
drives take a few seconds); bars grow when the result arrives.
"""
from __future__ import annotations

import threading
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR

BG = "#0b0f16"
PANEL = "#0f141c"
PANEL2 = "#131a24"
LINE = "#1f2937"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"
HOVER = "#1b2333"


def _col(s):
    return "#34d399" if s >= 80 else "#fbbf24" if s >= 55 else "#f87171"


_TX = {
    "title": {"pl": "Centrum zdrowia", "en": "Health centre"},
    "checking": {"pl": "Sprawdzam dziennik Windows, dyski i historię…",
                 "en": "Checking the Windows log, the drives and the history…"},
    "none": {"pl": "Za mało danych na wynik: wróć za godzinę.", "en": "Not enough data for a score yet: back in an hour."},
    "word": {"pl": "zdrowie", "en": "health"},
    "parts": {
        "stability": {"pl": "Stabilność", "en": "Stability"},
        "drives": {"pl": "Dyski", "en": "Drives"},
        "temps": {"pl": "Temperatury w grach", "en": "Temperatures in games"},
        "memory": {"pl": "Pamięć", "en": "Memory"},
        "drivers": {"pl": "Sterownik grafiki", "en": "Graphics driver"},
        "startup": {"pl": "Autostart", "en": "Startup"},
        "software": {"pl": "Oprogramowanie", "en": "Software"},
    },
    "why": {
        "hw_errors": {"pl": "błędy sprzętu albo niebieskie ekrany w 30 dni", "en": "hardware errors or blue screens in 30 days"},
        "disk_errors": {"pl": "błędy dysku w dzienniku Windows", "en": "disk errors in the Windows log"},
        "restarts": {"pl": "restarty bez czystego zamknięcia", "en": "restarts without a clean shutdown"},
        "no_errors": {"pl": "bez błędów i nagłych restartów w 30 dni", "en": "no errors or sudden restarts in 30 days"},
        "disk_health": {"pl": "dysk zgłasza zły stan: zrób kopię", "en": "a drive reports a bad state: back up"},
        "c_full": {"pl": "mało miejsca na C:", "en": "little room on C:"},
        "system_hdd": {"pl": "Windows na dysku talerzowym", "en": "Windows on a hard disk"},
        "drives_ok": {"pl": "stan dobry, miejsca wystarczy", "en": "healthy, enough room"},
        "gpu_temp": {"pl": "GPU w grach do {v:.0f}°C", "en": "GPU up to {v:.0f}°C in games"},
        "ram_small": {"pl": "RAM zwykle prawie pełny", "en": "RAM usually almost full"},
        "ram_ok": {"pl": "RAM wystarcza", "en": "RAM is enough"},
        "xmp_off": {"pl": "RAM bez XMP", "en": "RAM without XMP"},
        "no_pagefile": {"pl": "pamięć wirtualna wyłączona", "en": "virtual memory off"},
        "gpu_driver": {"pl": "ma {v} mies.", "en": "{v} months old"},
        "startup_heavy": {"pl": "{v} programów spowalnia start", "en": "{v} programs slow the boot"},
        "startup_ok": {"pl": "start bez zbędnych programów", "en": "no needless programs at boot"},
        "software_heavy": {"pl": "dużo programów albo ok. {v} pozostałości w AppData", "en": "many programs or about {v} leftovers in AppData"},
        "software_ok": {"pl": "programy w porządku, ok. {v} pozostałości w AppData", "en": "programs in order, about {v} leftovers in AppData"},
        "ignored": {"pl": "zignorowane przez Ciebie, nie liczy się w pełni", "en": "ignored by you, does not count in full"},
        "ram_pressure": {"pl": "RAM powyżej 75% przez {v}% czasu (7 dni)", "en": "RAM above 75% for {v}% of the time (7 days)"},
    },
    # what moved a part's score (core.health_score factors, 2026-11-28)
    "factors": {
        "hw_errors": {"pl": "Błędy sprzętu i niebieskie ekrany", "en": "Hardware errors and blue screens", "v": "{v}"},
        "disk_errors": {"pl": "Błędy dysku w dzienniku", "en": "Disk errors in the log", "v": "{v}"},
        "restarts": {"pl": "Restarty bez zamknięcia", "en": "Restarts without shutdown", "v": "{v}"},
        "disk_health": {"pl": "Stan dysków (SMART)", "en": "Drive health (SMART)", "v": "bool"},
        "c_free": {"pl": "Wolne miejsce na C:", "en": "Free room on C:", "v": "gb"},
        "system_ssd": {"pl": "Windows na SSD", "en": "Windows on an SSD", "v": "bool"},
        "gpu_game_max": {"pl": "Maks. temperatura GPU w grach", "en": "Max GPU temperature in games", "v": "{v:.0f}°C"},
        "ram_75": {"pl": "Czas z RAM powyżej 75%", "en": "Time with RAM above 75%", "v": "pct"},
        "ram_90": {"pl": "Czas z RAM powyżej 90%", "en": "Time with RAM above 90%", "v": "pct"},
        "ram_size": {"pl": "Ilość RAM", "en": "Amount of RAM", "v": "{v} GB"},
        "xmp": {"pl": "RAM z XMP/EXPO", "en": "RAM with XMP/EXPO", "v": "bool"},
        "pagefile": {"pl": "Pamięć wirtualna", "en": "Virtual memory", "v": "bool"},
        "driver_age": {"pl": "Wiek sterownika grafiki", "en": "Graphics driver age", "v": "months"},
        "startup_n": {"pl": "Programy spowalniające start", "en": "Programs slowing the boot", "v": "{v}"},
        "programs": {"pl": "Zainstalowane programy", "en": "Installed programs", "v": "{v}"},
        "leftovers": {"pl": "Pozostałości w AppData", "en": "Leftovers in AppData", "v": "{v}"},
        "win_age": {"pl": "Wiek instalacji Windows", "en": "Age of the Windows install", "v": "years"},
    },
}


def factor_text(fc, lang):
    """(label, value) of one health_score factor, ready to draw."""
    d = _TX["factors"].get(fc["key"], {"pl": fc["key"], "en": fc["key"], "v": "{v}"})
    v, fmt = fc.get("value"), d.get("v", "{v}")
    try:
        if fmt == "bool":
            val = ("tak" if v else "nie") if lang == "pl" else ("yes" if v else "no")
        elif fmt == "pct":
            val = f"{round(float(v) * 100)}%"
        elif fmt == "gb":
            val = "--" if v is None else f"{float(v):.0f} GB"
        elif fmt == "months":
            val = f"{v} mies." if lang == "pl" else f"{v} mo."
        elif fmt == "years":
            val = f"{v} l." if lang == "pl" else f"{v} y"
        else:
            val = fmt.format(v=v)
    except Exception:
        val = str(v)
    if fc.get("ignored"):
        val += " · zignorowane" if lang == "pl" else " · ignored"
    return d[lang], val


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def part_text(p, lang):
    name = _TX["parts"][p["key"]][lang]
    why = _TX["why"].get(p["why"], {}).get(lang, "")
    if "{v" in why:
        why = why.format(v=p.get("value", 0))
    return name, why


class _Box:
    def __init__(self):
        self.data = None


def _work(box):
    try:
        from core.health_score import collect, score
        box.data = score(collect())
    except Exception:
        box.data = {"total": None, "parts": []}


def build_health_center(parent, win=None) -> tk.Frame:
    lang = _lang()
    root = tk.Frame(parent, bg=BG)
    root.pack(fill="x", padx=8, pady=(6, 4))
    head = tk.Frame(root, bg=BG)
    head.pack(fill="x")
    tk.Frame(head, bg="#34d399", width=3, height=18).pack(side="left", padx=(0, 8))
    tk.Label(head, text=_TX["title"][lang], font=(_HDR, 12, "bold"), bg=BG, fg=TEXT).pack(side="left")
    body = tk.Frame(root, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
    body.pack(fill="x", pady=(6, 0))
    ring = tk.Canvas(body, width=130, height=130, bg=PANEL, highlightthickness=0)
    ring.pack(side="left", padx=14, pady=10)
    bars = tk.Frame(body, bg=PANEL)
    bars.pack(side="left", fill="both", expand=True, padx=(0, 14), pady=10)
    tk.Label(bars, text=_TX["checking"][lang], font=(_BODY, 9), bg=PANEL, fg=MUTED).pack(anchor="w")
    _ring(ring, None, lang)

    box = _Box()
    threading.Thread(target=_work, args=(box,), daemon=True, name="health-center").start()

    def _poll():
        try:
            if not root.winfo_exists():
                return
        except Exception:
            return
        if box.data is None:
            root.after(150, _poll)
            return
        _ring(ring, box.data.get("total"), lang)
        _bars(bars, box.data.get("parts") or [], lang, win)
        n = len(box.data.get("ignored") or [])
        if n:                               # never a silent improvement (2026-12-18)
            from ui.components.finding_window import count_text, IGNORED
            ring.config(height=148)
            ring.create_text(65, 137, text=count_text(n, lang), font=(_BODY, 7, "bold"), fill=IGNORED)
    _poll()
    return root


def _ring(cv, total, lang):
    cv.delete("all")
    cv.create_oval(12, 12, 118, 118, outline=PANEL2, width=10)
    if total is not None:
        c = _col(total)
        if total >= 100:
            cv.create_oval(12, 12, 118, 118, outline=c, width=10)
        elif total > 0:
            cv.create_arc(12, 12, 118, 118, start=90, extent=-3.6 * total, style="arc",
                          outline=c, width=10)
    cv.create_text(65, 58, text="--" if total is None else str(total), font=(_HDR, 24, "bold"), fill=TEXT)
    cv.create_text(65, 84, text=_TX["word"][lang], font=(_BODY, 8), fill=MUTED)


def _go(win, page):
    if win is None:
        return
    try:
        if page == "stability":
            # sudden shutdowns and hardware errors: their own view (2.0.0)
            from ui.pages import monitoring_learn
            monitoring_learn._STATE["view"] = "stability"
            win.current_view = None
            win._switch_to_page("monitoring_alerts")
        elif page == "activity_hardware":
            win.open_activity_memory("hardware")
        elif page == "process_center":
            win.open_process_center()
        else:
            win.current_view = None
            win._switch_to_page(page)
    except Exception:
        pass


def _bars(frame, parts, lang, win):
    for w in frame.winfo_children():
        w.destroy()
    if not parts:
        tk.Label(frame, text=_TX["none"][lang], font=(_BODY, 9), bg=PANEL, fg=MUTED).pack(anchor="w")
        return
    for p in parts:
        name, why = part_text(p, lang)
        row = tk.Frame(frame, bg=PANEL, cursor="hand2")
        row.pack(fill="x", pady=2)
        top = tk.Frame(row, bg=PANEL)
        top.pack(fill="x")
        a = tk.Label(top, text=name, font=(_BODY, 9, "bold"), bg=PANEL, fg=TEXT, anchor="w")
        a.pack(side="left")
        b = tk.Label(top, text=why, font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w")
        b.pack(side="left", padx=(8, 0))
        c = tk.Label(top, text=f"{p['score']}  ›", font=(_HDR, 9, "bold"), bg=PANEL, fg=_col(p["score"]))
        c.pack(side="right")
        track = tk.Frame(row, bg=PANEL2, height=6)
        track.pack(fill="x", pady=(2, 0))
        tk.Frame(track, bg=_col(p["score"]), height=6).place(relwidth=max(0.02, p["score"] / 100), relheight=1)
        widgets = [row, top, a, b, c]
        # the factors that cost this part points, one quiet line (2026-11-28)
        weak = [fc for fc in p.get("factors") or [] if fc.get("state") != "ok"]
        if weak:
            txt = "   ·   ".join("{}: {}".format(*factor_text(fc, lang)) for fc in weak)
            fl = tk.Label(row, text=txt, font=(_BODY, 7), bg=PANEL, fg=MUTED, anchor="w")
            fl.pack(fill="x", pady=(1, 0))
            widgets.append(fl)

        def _hover(on, ws=widgets):
            for w in ws:
                try:
                    w.config(bg=HOVER if on else PANEL)
                except Exception:
                    pass
        for w in widgets + [track]:
            w.bind("<Enter>", lambda e=None, h=_hover: h(True))
            w.bind("<Leave>", lambda e=None, h=_hover: h(False))
            w.bind("<Button-1>", lambda e=None, g=p["go"]: _go(win, g))
