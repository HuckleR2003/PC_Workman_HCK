"""core/oc_unlock.py - can this processor be overclocked? (2.0.0, 2026-12-18)

Two things decide: the processor (is its multiplier open) and the board (does
the chipset allow changing it). Both are read from names, nothing is written.

Processor
    Intel desktop   the letter K (K, KF, KS), the X/XE chips of the big
                    sockets, and two old exceptions (5775C, G3258) are open;
                    every other one (F, T, S, no letter) is locked
    AMD desktop     Ryzen and Threadripper are open, except the PRO models and
                    the X3D chips of the 5000 and 7000 series; X3D is open
                    again from the 9000 series
    laptops         the maker decides, so no verdict from the name
Board
    Intel Z / X chipsets; AMD X and B chipsets except A320, A520, A620, B840
    (memory only). Memory is a separate answer.

    check(name, chipset, laptop)  -> {"state", "badge", "why", "board", "memory", "chipset", "name"}
    current()                     -> check() for this PC, {} when unknown
    lines(d, lang)                -> plain sentences for the card and hck_GPT
"""
from __future__ import annotations

import re

# Intel: the multiplier follows the chipset letter
_INTEL_OC = re.compile(r"^(Z\d{2,3}|P67|P55|X58|X79|X99|X299)$")
# Intel chipsets where memory stays at the speed the processor allows
INTEL_NO_MEM = frozenset({"H610", "H510", "H410", "H470", "B460", "H310", "B360", "B365", "H370",
                           "H270", "B250", "H170", "B150", "H110", "H810", "Q470", "Q570", "Q670", "Q870"})
_AMD_CPU_OC = frozenset({"X370", "X470", "X570", "B350", "B450", "B550", "X300", "B650", "B650E", "X670", "X670E",
                         "B850", "X870", "X870E", "X399", "TRX40", "TRX50"})
_AMD_MEM_ONLY = frozenset({"A320", "A520", "A620", "A620A", "B840"})


def _clean(name: str) -> str:
    return re.sub(r"\((?:R|TM|C)\)", "", name or "", flags=re.I).upper().strip()


def _processor(name: str) -> tuple:
    """(state, badge, why): state 'open' | 'locked' | 'laptop' | ''."""
    n = _clean(name)
    if not n:
        return "", "", ""
    if "THREADRIPPER" in n:
        return ("locked", "PRO", "pro") if re.search(r"\bPRO\b", n) else ("open", "X", "amd")
    m = re.search(r"RYZEN(?: AI)?(?: \d)?(?: PRO)? (?:MAX\S* )?(?:PRO )?(\d{3,4})([A-Z0-9]*)", n)
    if "RYZEN" in n:
        if not m:                           # "Ryzen AI 9 HX 370", handhelds
            return ("laptop", "AI", "laptop") if "RYZEN AI" in n else ("", "", "")
        num, tail = m.group(1), m.group(2)
        if re.match(r"(HX|HS|H|U)", tail) or len(num) == 3:
            return "laptop", tail or "AI", "laptop"
        if re.search(r"\bPRO\b", n):
            return "locked", "PRO", "pro"
        if "X3D" in tail:
            return ("locked", "X3D", "x3d") if num[0] in "57" else ("open", "X3D", "x3d_open")
        return "open", tail or "RYZEN", "amd"
    m = re.search(r"\bI[3579]-?\s?(\d{3,5})([A-Z]{0,3}\d?)", n) or re.search(r"\bULTRA [3579] (\d{3})([A-Z]{0,3})", n)
    if not m:
        if "G3258" in n:
            return "open", "K", "intel_k"
        return ("locked", "", "intel") if re.search(r"PENTIUM|CELERON|\bN\d{2,3}\b", n) else ("", "", "")
    num, tail = m.group(1), m.group(2)
    if re.match(r"(HX|HK|HQ|H|U|P|Y|V|G\d|MQ|MX|QM|XM|M)", tail):
        return "laptop", tail, "laptop"
    if "K" in tail:
        return "open", tail, "intel_k"
    if tail.startswith("X") or (num in ("5775", "5675") and tail == "C"):
        return "open", tail, "intel_x"
    return "locked", tail, "intel"


def check(name: str, chipset: str = "", laptop: bool | None = None) -> dict:
    state, badge, why = _processor(name)
    if laptop and state:
        state, why = "laptop", "laptop"
    chip = (chipset or "").upper()
    amd = "RYZEN" in _clean(name) or "THREADRIPPER" in _clean(name)
    board = memory = None
    if chip and state != "laptop":
        if amd:
            if chip in _AMD_CPU_OC:
                board = memory = True
            elif chip in _AMD_MEM_ONLY:
                board, memory = False, True
        else:
            board = bool(_INTEL_OC.match(chip))
            memory = chip not in INTEL_NO_MEM if re.search(r"\d{3}$", chip) else None
    return {"state": state, "badge": badge, "why": why, "board": board, "memory": memory, "chipset": chip,
            "name": name or ""}


def current() -> dict:
    """This PC. Reads the registry and the board table: not for the UI thread."""
    from core.pc_insight import cpu_profile
    name = cpu_profile().get("name") or ""
    chip, laptop = "", None
    try:
        from core.driver_updates import board_info
        from core.hardware_compat import board_record, chipset_from_board
        product = (board_info() or {}).get("product") or ""
        chip = chipset_from_board(product) or (board_record(product) or {}).get("chipset") or ""
    except Exception:
        pass
    try:
        from core.machine_type import get
        laptop = get() == "laptop"
    except Exception:
        pass
    return check(name, chip, laptop)


def full(d: dict) -> bool:
    """Open processor on a board that lets you use it."""
    return d.get("state") == "open" and d.get("board") is not False


_HEAD = {
    "open": ("ODBLOKOWANY", "UNLOCKED"),
    "locked": ("ZABLOKOWANY", "LOCKED"),
    "laptop": ("ZALEŻY OD LAPTOPA", "UP TO THE LAPTOP"),
    "": ("NIE WIEM", "UNKNOWN"),
}
_WHY = {
    "intel_k": ("Litera K w nazwie to odblokowany mnożnik: zegar procesora można podnosić w BIOS-ie.",
                "The letter K means an unlocked multiplier: the clock can be raised in the BIOS."),
    "intel_x": ("Ten procesor ma odblokowany mnożnik: zegar można podnosić w BIOS-ie.",
                "This processor has an unlocked multiplier: the clock can be raised in the BIOS."),
    "intel": ("W procesorach Intela mnożnik odblokowuje litera K. Ten jej nie ma, więc fabryczny zegar jest najwyższy. Nic nie jest zepsute.",
              "On Intel processors the letter K unlocks the multiplier. This one does not have it, so the factory clock is the highest. Nothing is broken."),
    "amd": ("Procesory Ryzen do komputerów stacjonarnych mają odblokowany mnożnik. Najprościej zacząć od PBO i Curve Optimizer w BIOS-ie.",
            "Desktop Ryzen processors have an unlocked multiplier. PBO and Curve Optimizer in the BIOS are the simplest start."),
    "x3d": ("X3D z serii 5000 i 7000 ma zablokowany mnożnik, bo pamięć na wierzchu źle znosi napięcie. Na wielu płytach działa za to Curve Optimizer, czyli niższe napięcie.",
            "X3D chips of the 5000 and 7000 series have a locked multiplier: the cache on top does not like voltage. Many boards still offer Curve Optimizer, a lower voltage."),
    "x3d_open": ("Od serii 9000 procesory X3D są odblokowane.", "From the 9000 series on, X3D processors are unlocked."),
    "pro": ("Wersje PRO mają zablokowany mnożnik.", "PRO models have a locked multiplier."),
    "laptop": ("W laptopie o zegarach i mocy decyduje producent: to, czy da się coś zmienić, zależy od modelu.",
               "In a laptop the maker decides about clocks and power: what can be changed depends on the model."),
    "": ("Nie rozpoznaję tego procesora po nazwie.", "I do not recognise this processor by its name."),
}


def head(d: dict, lang: str = "pl") -> str:
    return _HEAD.get(d.get("state") or "", _HEAD[""])[0 if lang == "pl" else 1]


def lines(d: dict, lang: str = "pl") -> list:
    i = 0 if lang == "pl" else 1
    out = [_WHY.get(d.get("why") or "", _WHY[""])[i]]
    chip = d.get("chipset")
    if chip and d.get("board") is not None:
        if d["state"] == "open":
            out.append(((f"Płyta z chipsetem {chip} na to pozwala.", f"Your board's {chip} chipset allows it.") if d["board"] else
                        (f"Płyta z chipsetem {chip} tego nie udostępnia: do podkręcania procesora trzeba innej płyty.",
                         f"Your board's {chip} chipset does not offer it: overclocking the processor needs another board."))[i])
        if d.get("memory"):
            out.append((f"Pamięć RAM możesz przyspieszyć: chipset {chip} obsługuje XMP / EXPO.",
                        f"You can speed up the RAM: the {chip} chipset supports XMP / EXPO.")[i])
        elif d.get("memory") is False:
            out.append((f"Chipset {chip} trzyma pamięć na prędkości dozwolonej przez procesor.",
                        f"The {chip} chipset keeps the memory at the speed the processor allows.")[i])
    return out


# ── what is worth doing on this PC ────────────────────────────────────────────
ASK_CPU = ("czy mogę podkręcić procesor", "can i overclock my cpu")             # what the page asks hck_GPT
ASK_GPU = ("jak podkręcić kartę graficzną", "how to overclock my graphics card")


def best_moves(d: dict, gpu: dict, ram: dict, held: dict, lang: str = "pl") -> list:
    """[{"key", "icon", "title", "text", "go"}], the easiest gain first, at
    most three. d = current(), gpu = gpu_limits.read(), ram = ram_facts(),
    held = {"gpu": facts of its clock map, "cpu": ...}.
    go: ("guide", guide, step) | ("ask", (pl, en)) | ("record",)"""
    i = 0 if lang == "pl" else 1
    out = []

    def put(key, icon, title, text, go):
        out.append({"key": key, "icon": icon, "title": title[i], "text": text[i], "go": go})
    if ram.get("xmp_off") and d.get("memory") is not False and d.get("state") != "laptop":
        a, b = ram["running"], ram["rated"]
        put("xmp", "ram", (f"Włącz XMP: {a} → {b} MHz", f"Turn on XMP: {a} → {b} MHz"),
            ("Najprostsze podkręcenie na tym PC: pamięć jest zrobiona na więcej, niż teraz pracuje.",
             "The easiest overclock on this PC: the memory was built for more than it runs at."), ("guide", "xmp", None))
    g = held.get("gpu") or {}
    share = round(100 * g.get("limited", 0))
    now, top = gpu.get("power"), gpu.get("power_max")
    if now and top and top > now + 1:
        put("plimit", "up", (f"Podnieś limit mocy: {now:.0f} → {top:.0f} W", f"Raise the power limit: {now:.0f} → {top:.0f} W"),
            ("Suwak Power Limit w MSI Afterburnerze nie stoi na końcu. Producent karty dopuszcza więcej.",
             "The Power Limit slider in MSI Afterburner is not at its end. The card's maker allows more."),
            ("ask", ASK_GPU))
    if share >= 30 and g.get("why") == "power":
        put("uv", "gpu", ("Undervolt karty", "Undervolt the card"),
            (f"Przez {share}% czasu pod obciążeniem kartę trzyma limit mocy. Niższe napięcie zostawia jej więcej watów na zegar.",
             f"For {share}% of the time under load the power limit holds the card. A lower voltage leaves more watts for the clock."),
            ("ask", ("jak zrobić undervolt karty", "how to undervolt my graphics card")))
    elif share >= 10 and g.get("why") in ("thermal", "hw"):
        put("heat", "fan", ("Najpierw chłodzenie karty", "Cool the card first"),
            (f"Przez {share}% czasu pod obciążeniem kartę zwalnia temperatura. Chłodniejsza karta sama utrzyma wyższy zegar.",
             f"For {share}% of the time under load the heat slows the card down. A cooler card holds a higher clock by itself."),
            ("guide", "gpu", "gpu.heat"))
    c = held.get("cpu") or {}
    if full(d):
        amd = d["why"] in ("amd", "x3d_open")
        put("cpu", "bolt", ("PBO i Curve Optimizer", "PBO and Curve Optimizer") if amd else ("Mnożnik w BIOS-ie", "The multiplier in the BIOS"),
            ("Ten Ryzen jest odblokowany, a płyta to obsługuje. Niższe napięcie rdzeni daje wyższy zegar bez dodatkowego ciepła.",
             "This Ryzen is unlocked and the board supports it. A lower core voltage gives a higher clock without more heat.") if amd else
            ("Procesor i płyta na to pozwalają. Zacznij od jednego kroku w górę i sprawdź temperatury.",
             "The processor and the board allow it. Start one step up and watch the temperatures."),
            ("ask", ASK_CPU))
    elif round(100 * c.get("limited", 0)) >= 15 and c.get("why") == "thermal":
        put("cpu_heat", "thermo", ("Chłodzenie procesora", "Processor cooling"),
            ("Temperatura zabiera mu zegar. Tu zyskasz więcej niż jakimkolwiek podkręcaniem.",
             "The heat takes its clock away. There is more to win here than with any overclocking."), ("guide", "cpu", "cpu.throttle"))
    if len(out) < 3:
        put("record", "clock", ("Sprawdź to na liczbach", "Check it with numbers"),
            ("Nagraj minutę gry przed zmianą i minutę po niej. PC Workman powie, czy było warto.",
             "Record a minute of a game before the change and a minute after. PC Workman says if it was worth it."), ("record",))
    return out[:3]
