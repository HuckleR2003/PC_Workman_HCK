"""core.why_empty - an empty field always says why (2.1.0, B5).

A bare "--" or "N/A" cannot tell "no sensor" from "not yet" from "broken".
Every empty value in the main places of the program now comes from here and
says which of the four it is, in a few words, with the longer reason behind
a click:

    not measured on this PC   + why (Windows gives none, the driver gives none)
    learning · 2 of 5 h       + how much is still needed
    waiting for the first reading
    Windows does not report it (hardware details)

Nothing here estimates a value. A temperature is measured or it is not shown.
"""
from __future__ import annotations


def _lang(lang):
    if lang:
        return "pl" if lang == "pl" else "en"
    try:
        from utils.i18n import get_lang
        return "pl" if get_lang() == "pl" else "en"
    except Exception:
        return "en"


def _L(lang, pl, en):
    return pl if _lang(lang) == "pl" else en


# ---- the four kinds ---------------------------------------------------------

def not_measured(lang=None) -> str:
    return _L(lang, "nie mierzone", "not measured")


def waiting(lang=None) -> str:
    return _L(lang, "Czekam na pierwszy odczyt", "Waiting for the first reading")


def learning(have_h: int, need_h: int, lang=None) -> str:
    return _L(lang, f"Poznaję normę · {have_h} z {need_h} h", f"Learning normal · {have_h} of {need_h} h")


def not_reported(lang=None) -> str:
    return _L(lang, "Windows tego nie podaje", "Windows does not report it")


# ---- the reasons behind a click ---------------------------------------------

def reason(part: str, sensors: dict | None = None, lang=None) -> dict:
    """{title, why, how: [steps]} for an empty reading of `part`
    ('cpu_temp', 'gpu_temp', 'chart', 'hardware'). Plain words, no blame."""
    s = sensors or {}
    if part == "cpu_temp":
        try:
            from ui.components import temp_source_help as h
            return {"title": _L(lang, "Temperatura procesora: nie mierzona", "CPU temperature: not measured"),
                    "why": h.why(), "how": list(h.steps())}
        except Exception:
            pass
        return {"title": _L(lang, "Temperatura procesora: nie mierzona", "CPU temperature: not measured"),
                "why": _L(lang, "Windows nie podaje programom temperatury procesora, a PC Workman jej nie zgaduje.",
                          "Windows gives programs no CPU temperature, and PC Workman does not guess it."),
                "how": []}
    if part == "gpu_temp":
        if not s.get("gpu_ok"):
            why = _L(lang, "Sterownik tej karty nie podaje programom jej temperatury (często tak jest z kartą "
                           "zintegrowaną w procesorze). PC Workman jej nie zgaduje z obciążenia.",
                     "This card's driver gives programs no temperature (common for graphics built into "
                     "the processor). PC Workman does not guess it from the load.")
        else:
            why = _L(lang, "Karta odpowiada, ale bez temperatury w tej chwili.",
                     "The card answers, but without a temperature right now.")
        return {"title": _L(lang, "Temperatura karty graficznej: nie mierzona", "GPU temperature: not measured"),
                "why": why,
                "how": [_L(lang, "Karta NVIDIA: temperatura przychodzi ze sterownika, zaktualizuj go w Sterownikach.",
                           "NVIDIA card: the temperature comes from the driver; update it in Drivers."),
                        _L(lang, "Inna karta: uruchomiony LibreHardwareMonitor albo HWiNFO z udostępnianiem czujników "
                                 "daje PC Workmanowi ten odczyt.",
                           "Other cards: LibreHardwareMonitor or HWiNFO running with sensor sharing gives "
                           "PC Workman this reading.")]}
    if part == "chart":
        return {"title": _L(lang, "Wykres się wypełnia", "The chart is filling in"),
                "why": _L(lang, "Jeden punkt na sekundę od startu PC Workmana. Dłuższe zakresy (1 h, 1 dzień) "
                                "rosną, kiedy program działa.",
                          "One point a second since PC Workman started. Longer spans (1 h, 1 day) grow "
                          "while the program runs."),
                "how": []}
    return {"title": not_reported(lang),
            "why": _L(lang, "Windows nie zwrócił tej informacji o sprzęcie. Nic nie jest wpisane na zgadywanie.",
                      "Windows returned nothing for this detail. Nothing is filled in by guessing."),
            "how": []}


def chart_empty(span: str = "LIVE", lang=None) -> str:
    """The line on an empty chart: what it waits for, per span."""
    if (span or "LIVE").upper() == "LIVE":
        return _L(lang, "Czekam na pierwsze odczyty: jeden słupek co 2 sekundy.",
                  "Waiting for the first readings: one bar every 2 seconds.")
    return _L(lang, f"Brak historii dla {span}: PC Workman zapisuje minuty, kiedy działa. "
                    "Zakres wypełni się z czasem.",
              f"No history for {span} yet: PC Workman records minutes while it runs. "
              "The span fills in with time.")


def empty_value(v) -> bool:
    """True for the old placeholders a field used to show."""
    return v is None or (isinstance(v, str) and v.strip() in ("", "-", "--", "N/A", "n/a", "—"))


def spec(value, lang=None) -> tuple:
    """(text, is_empty) for a hardware detail row."""
    if empty_value(value):
        return not_reported(lang), True
    return str(value), False
