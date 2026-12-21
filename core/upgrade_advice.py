"""core/upgrade_advice.py - what would give the most on this PC (2.0.0, 2026-12-19).

Read from two things the program already knows: the parts (hardware_compat)
and how loaded they have been for the last two weeks (the stats database).
Free things come first. Every line carries the numbers it rests on, and a
PC that asks for nothing is told so. No prices, no shops, no network.
"""
from __future__ import annotations

FREE, WORTH = "free", "worth"


def advise(plat: dict, stats: dict, facts: dict | None = None, lang: str = "pl") -> list:
    """[{"kind", "title", "why", "check"}], the most useful first, 3 at most.
    "check" is a question for the compatibility search, or "xmp" for the guide."""
    L = (lambda pl, en: en) if lang == "en" else (lambda pl, en: pl)
    plat, stats, facts = plat or {}, stats or {}, facts or {}
    out = []
    running, rated = plat.get("ram_speed") or 0, facts.get("rated") or 0
    if facts.get("xmp_off") and rated > running > 0:
        out.append({"kind": FREE, "check": "xmp", "title": L("Włącz XMP w BIOS-ie", "Turn XMP on in the BIOS"),
                    "why": L(f"Pamięć chodzi na {running} MHz, a jest kupiona na {rated}. Nic nie kosztuje.",
                             f"The memory runs at {running} MHz and was bought for {rated}. It costs nothing.")})

    sticks = plat.get("sticks") or []
    total = sum(float(s.get("gb") or 0) for s in sticks)
    slots = (plat.get("board_rec") or {}).get("slots") or 0
    ddr = plat.get("ram_actual") or ""
    days = int(stats.get("days_with_data") or 0)
    ram = float(stats.get("ram_avg") or 0)
    full = days > 0 and ram >= 75 and 0 < total <= 16
    if len(sticks) == 1 and slots >= 2 and total:
        gb = int(total)
        why = L("Dziś pamięć ma jeden kanał, druga kość daje drugi: zyskują głównie gry i grafika.",
                "Today the memory has one channel, a second stick opens the other: games and graphics gain the most.")
        if full:
            why = L(f"RAM jest średnio zajęty w {ram:.0f}%. ", f"RAM is {ram:.0f}% full on average. ") + why
        out.append({"kind": WORTH, "check": f"{ddr} {rated or running}".strip(),
                    "title": L(f"Dołóż drugą taką samą kość: razem {gb * 2} GB",
                               f"Add a second stick like this one: {gb * 2} GB together"), "why": why})
    elif full:
        out.append({"kind": WORTH, "check": f"{ddr} {rated or running}".strip(),
                    "title": L("Więcej pamięci RAM", "More RAM"),
                    "why": L(f"{total:.0f} GB jest średnio zajęte w {ram:.0f}% (ostatnie {days} dni).",
                             f"{total:.0f} GB is {ram:.0f}% full on average (the last {days} days).")})

    cpu, gpu = float(stats.get("cpu_avg") or 0), float(stats.get("gpu_avg") or 0)
    if days > 0 and gpu > 0:
        # averages hold the idle hours too, so a high one is a strong sign
        if cpu >= 70 and gpu < 55:
            out.append({"kind": WORTH, "check": "cpu", "title": L("Mocniejszy procesor", "A stronger CPU"),
                        "why": L(f"Procesor średnio {cpu:.0f}%, karta {gpu:.0f}%: to on czeka na wymianę pierwszy.",
                                 f"The CPU averages {cpu:.0f}% and the card {gpu:.0f}%: it is the first to replace.")})
        elif gpu >= 70 and cpu < 50:
            out.append({"kind": WORTH, "check": "gpu", "title": L("Mocniejsza karta graficzna", "A stronger graphics card"),
                        "why": L(f"Karta średnio {gpu:.0f}%, procesor {cpu:.0f}%: procesor ma jeszcze zapas.",
                                 f"The card averages {gpu:.0f}% and the CPU {cpu:.0f}%: the CPU still has room.")})
    return out[:3]


def gather() -> tuple:
    """(platform, stats, ram facts) for advise(). Reads the disk: not for the UI thread."""
    plat, stats, facts = {}, {}, {}
    try:
        from core import hardware_compat as hc
        plat = hc.current_platform()
        facts = hc.ram_facts(plat)
    except Exception:
        pass
    try:
        from hck_stats_engine.query_api import query_api
        stats = query_api.get_summary_stats(days=14) or {}
    except Exception:
        pass
    return plat, stats, facts
