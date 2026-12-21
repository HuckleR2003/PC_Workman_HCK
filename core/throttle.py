"""core/throttle.py - WHY the clock dropped (2.0.0, 2026-12-07).

HWiNFO and GPU-Z show the reason a clock is held back; PC Workman showed
only that it dropped. Two honest sources, no driver needed:

    GPU  nvidia-smi "clocks_throttle_reasons.active": NVML's bitmask
         (power cap, thermal slowdown, hardware slowdown, power brake).
    CPU  Windows counter "\\Processor Information(_Total)\\% Performance Limit"
         (already read by core.pc_insight.cpu_clock every 2 s): 100 means
         nothing holds the CPU back; lower means firmware limits it. Windows
         does not say which limit, so: a real sensor at 90 C or more ->
         temperature, otherwise power limit (TDP / PL1 / PL2 or the power
         plan); on battery that is said too.

A reason counts only under load (CPU 25 %+, GPU 30 %+): an idle chip
lowering its clock is saving power, not throttling.

    gpu_reasons(mask, load)                      -> ["power", "thermal", ...]
    cpu_reasons(limit_pct, load, temp, src, on_battery) -> [...]
    label(part, reason, lang), now_text(reasons, lang), advice(part, reasons, lang)
    duration_text(seconds, lang)
"""
from __future__ import annotations

# NVML clocks event reasons (nvmlClocksEventReason*)
GPU_IDLE = 0x1
GPU_BITS = (
    (0x4, "power"),      # SW power cap: the card's power limit
    (0x20, "thermal"),   # SW thermal slowdown
    (0x40, "thermal"),   # HW thermal slowdown
    (0x8, "hw"),         # HW slowdown (overheat or power brake signal)
    (0x80, "brake"),     # HW power brake: the PSU / board asked it to slow down
)

CPU_LOAD_MIN = 25.0
GPU_LOAD_MIN = 30.0
CPU_LIMITED_BELOW = 95.0   # % Performance Limit under this = held back
CPU_HOT = 90.0

REASONS = ("thermal", "power", "hw", "brake", "battery")


def gpu_reasons(mask, load=None) -> list:
    """Reasons from the NVML bitmask; [] when idle, unknown or under light load."""
    try:
        m = int(mask)
    except (TypeError, ValueError):
        return []
    if m <= 0 or m & GPU_IDLE:
        return []
    if load is not None and load >= 0 and load < GPU_LOAD_MIN:
        return []
    out = []
    for bit, name in GPU_BITS:
        if m & bit and name not in out:
            out.append(name)
    return out


def cpu_reasons(limit_pct, load=None, temp=None, temp_src="", on_battery=False) -> list:
    try:
        lim = float(limit_pct)
    except (TypeError, ValueError):
        return []
    if lim < 0 or lim >= CPU_LIMITED_BELOW:
        return []
    if load is not None and 0 <= load < CPU_LOAD_MIN:
        return []
    hot = temp_src == "sensor" and temp is not None and temp >= CPU_HOT
    out = ["thermal" if hot else "power"]
    if on_battery:
        out.append("battery")
    return out


_NAMES = {
    "thermal": ("temperatura", "temperature"),
    "power":   ("limit mocy", "power limit"),
    "hw":      ("spowolnienie sprzętowe", "hardware slowdown"),
    "brake":   ("hamulec zasilania", "power brake"),
    "battery": ("bateria", "battery"),
}


def label(reason: str, lang: str = "pl") -> str:
    pl, en = _NAMES.get(reason, (reason, reason))
    return pl if lang == "pl" else en


def now_text(reasons, lang: str = "pl") -> str:
    if not reasons:
        return "brak" if lang == "pl" else "none"
    return ", ".join(label(r, lang) for r in reasons)


def advice(part: str, reasons, lang: str = "pl") -> str:
    """One plain sentence about what to do; '' when nothing is limited."""
    pl = lang == "pl"
    if not reasons:
        return ""
    if "thermal" in reasons or "hw" in reasons:
        return ("Za gorąco: sprawdź kurz, wentylatory i przepływ powietrza w obudowie."
                if pl else "Too hot: check the dust, the fans and the airflow in the case.")
    if "brake" in reasons:
        return ("Karta dostaje sygnał z zasilania: sprawdź wtyczki PCIe i zasilacz."
                if pl else "The card gets a signal from the power side: check the PCIe plugs and the PSU.")
    if "battery" in reasons:
        return ("Laptop na baterii: Windows celowo zwalnia procesor. Podłącz ładowarkę."
                if pl else "Laptop on battery: Windows slows the CPU on purpose. Plug in the charger.")
    if part == "gpu":
        return ("Karta doszła do swojego limitu mocy. To normalne w grach i nie szkodzi."
                if pl else "The card reached its power limit. Normal in games and harmless.")
    return ("Procesor doszedł do limitu mocy (TDP) albo trzyma go plan zasilania. Nie chodzi o chłodzenie."
            if pl else "The CPU reached its power limit (TDP) or the power plan holds it. Not the cooling.")


def duration_text(seconds, lang: str = "pl") -> str:
    s = int(round(float(seconds or 0)))
    if s < 60:
        return f"{s} s"
    m = s // 60
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    return f"{h} h {m} min" if m else f"{h} h"
