"""hck_gpt.optimize_menu - "Optimization" in the chat: a choice (2026-12-19).

The button used to start the six step guide at once. Now it shows the methods,
the most common cause of a slow PC first, each with what this PC says about it
right now. A click opens the place. The complete guide and "tell me more" are
one button each.

methods() reads the PC, so it is called where the answer is made (a worker
thread); the panel draws last(), where the line §METHODS stands.
"""
from __future__ import annotations

MARK = "§METHODS"
ALL_STEPS = ("Kompletne kroki optymalizacyjne", "Complete optimization steps")
MORE = ("Powiedz mi więcej", "Tell me more")
CENTER = ("Centrum kroków optymalizacyjnych", "Optimization steps center")
ADVANCED = ("Dla zaawansowanych: w pełni dokładne poradniki z pomiarami i źródłami.",
            "For advanced users: complete, precise guides with measurements and sources.")
STRONGEST = ("RAM guide", "CPU guide", "GPU guide")

# id, icon, colours, drawing, link (hck_gpt/panel_view.LINK_NAMES), title, quiet line
_ROWS = (
    ("ram", "ram", ("#a16207", "#b45309", "#7c2d12"), "bars", "RAM guide", ("Pamięć RAM", "Memory (RAM)"), ("Najczęściej to ona zwalnia", "The most common brake")),
    ("startup", "up", ("#12326e", "#1d4ed8", "#3b82f6"), "bars", "Startup Manager", ("Autostart", "Startup"), ("Co rusza z Windows", "What starts with Windows")),
    ("disk", "disk", ("#0c4a6e", "#0369a1", "#0ea5e9"), "traces", "Disk guide", ("Dysk i miejsce", "Disk and space"), ("Zbędne pliki i stan dysku", "Unneeded files and disk health")),
    ("gpu", "gpu", ("#064535", "#0b7a56", "#10b981"), "hex", "GPU guide", ("Karta graficzna", "Graphics card"), ("Więcej klatek, mniej ciepła", "More frames, less heat")),
    ("cpu", "drivers", ("#3b1d7a", "#6d28d9", "#8b5cf6"), "traces", "CPU guide", ("Procesor", "Processor"), ("Temperatura, zasilanie, tło", "Temperature, power, background")),
    ("services", "stack", ("#7f1239", "#a61b45", "#c2416b"), "rings", "Services Manager", ("Usługi Windows", "Windows services"), ("Które są zbędne", "Which are not needed")),
)
_LAST: dict = {}


def _t(lang, pair):
    return pair[1 if lang == "en" else 0]


def _live(lang: str) -> dict:
    """{id: a true line about this PC}. What cannot be read is left out."""
    out, en = {}, lang == "en"
    try:
        import psutil
        p = psutil.virtual_memory().percent
        out["ram"] = f"{p:.0f}% in use right now" if en else f"Teraz zajęte {p:.0f}%"
    except Exception:
        pass
    try:
        import os
        import psutil
        root = os.environ.get("SystemDrive", "C:") + "\\"
        gb = psutil.disk_usage(root).free / 1024 ** 3
        out["disk"] = f"{gb:.0f} GB free on {root[:2]}" if en else f"Wolne {gb:.0f} GB na {root[:2]}"
    except Exception:
        pass
    try:
        from core.startup_state import on
        n = len(on())
        out["startup"] = f"{n} start with Windows" if en else f"Z Windows startuje: {n}"
    except Exception:
        pass
    try:
        from core.guides import counts
        for g in ("gpu", "cpu"):
            c = counts(g)
            if c:
                out[g] = f"{c['done']} of {c['total']} steps done" if en else f"Gotowe {c['done']} z {c['total']} kroków"
    except Exception:
        pass
    return out


def methods(lang: str = "pl", live: bool = True) -> list:
    """[(id, icon, colours, drawing, link, title, line)]"""
    said = _live(lang) if live else {}
    rows = [(i, icon, c, art, go, _t(lang, name), said.get(i) or _t(lang, quiet)) for i, icon, c, art, go, name, quiet in _ROWS]
    _LAST[lang] = rows
    return rows


def last(lang: str = "pl") -> list:
    return _LAST.get(lang) or methods(lang, live=False)


def about(lang: str = "pl") -> tuple:
    """Two sentences about the guides: the chat, the Optimization page, the site."""
    if lang == "en":
        return ("PC Workman has guides to do step by step, prepared with thorough research and tests.",
                "The program checks this PC, tracks your progress and shows before and after. "
                "They are made for concrete problems, so we hope you will find something for yours.")
    return ("W PC Workmanie przygotowaliśmy poradniki do wykonania krok po kroku, wraz z pełnym researchem i testami.",
            "Program sprawdza komputer, śledzi postępy i pokazuje wynik przed i po. "
            "Są pod konkretne problemy, więc mamy nadzieję, że na pewno znajdziesz coś dla siebie.")


def menu_lines(lang: str = "pl") -> list:
    rows = methods(lang)
    if lang == "en":
        return ["hck_GPT: What shall we speed up? Memory is the most common brake, so it comes first. A click opens the method.", MARK] if rows else []
    return ["hck_GPT: Co przyspieszamy? Najczęściej zwalnia pamięć, więc jest pierwsza. Kliknięcie otwiera metodę.", MARK] if rows else []


def more_lines(lang: str = "pl") -> list:
    a, b = about(lang)
    three = _t(lang, ("  Albo od razu do trzech najmocniejszych:", "  Or go straight to the three strongest:"))
    return [f"hck_GPT: {a}", f"  {b}", "  [-> Step guides]", three, *(f"    [-> {g}]" for g in STRONGEST)]
