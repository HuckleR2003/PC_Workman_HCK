"""
hck_gpt.knowledge - general questions about a PC and Windows (2026-12-13)
=========================================================================
Questions that need no measurement ("is coil whine dangerous", "does an 8 GB
card make sense", "what does 0x80070643 mean", "how do I take a screenshot of
part of the screen"). The texts live in data/knowledge_cards.txt, four kinds:

    @ cards            a topic, several ways of asking, a ready answer
    E error codes      what the code means + what to do
    K shortcuts        the keys + what they do
    S settings         where a setting is + a link that opens it

route(text) -> "knowledge", an existing intent the card points to, or None.
find(text)  -> the matched entry. Both take text folded by semantic_rules.
"""
from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import List, Optional

FILE = "knowledge_cards.txt"

# what to do, by the family of the error code
STEPS = {
    "update": ("Uruchom komputer ponownie i spróbuj jeszcze raz w Windows Update. Wraca: Ustawienia > System > Rozwiązywanie problemów > Inne > Windows Update.",
               "Restart the PC and try again in Windows Update. It comes back: Settings > System > Troubleshoot > Other > Windows Update."),
    "update643": ("Zainstaluj pozostałe poprawki i uruchom ponownie. Gdy ta jedna dalej nie wchodzi, a reszta działa, możesz ją pominąć i poczekać na następną. Nie zmieniaj partycji ręcznie bez kopii plików.",
                  "Install the other updates and restart. If only this one keeps failing, you can skip it and wait for the next. Do not resize partitions by hand without a backup."),
    "update922": ("Wyłącz VPN i uruchom ponownie. Dalej to samo: sprawdź, czy na dysku C jest co najmniej 20 GB wolnego.",
                  "Turn the VPN off and restart. Still the same: check that drive C has at least 20 GB free."),
    "dism": ("Wiersz polecenia jako administrator, po kolei: DISM /Online /Cleanup-Image /RestoreHealth, potem sfc /scannow. Na koniec uruchom ponownie i spróbuj jeszcze raz.",
             "A command prompt as administrator, in order: DISM /Online /Cleanup-Image /RestoreHealth, then sfc /scannow. Then restart and try again."),
    "net": ("Wyłącz VPN i proxy (Ustawienia > Sieć i internet > Serwer proxy), uruchom router ponownie i spróbuj jeszcze raz.",
            "Turn off the VPN and proxy (Settings > Network & internet > Proxy), restart the router and try again."),
    "disk": ("Najpierw skopiuj ważne pliki. Potem wiersz polecenia jako administrator: chkdsk C: /scan (podaj literę tego dysku). Przy instalacji z pendrive'a: nagraj go od nowa, najlepiej inny.",
             "Copy important files first. Then a command prompt as administrator: chkdsk C: /scan (with that drive's letter). When installing from a USB stick: write it again, ideally another one."),
    "restart": ("Włącz komputer, poczekaj kilka minut i powtórz to, co robiłeś.", "Start the PC, wait a few minutes and repeat what you were doing."),
    "upgrade": ("Odłącz zbędne urządzenia USB, zaktualizuj sterowniki karty i sieci, odinstaluj obcego antywirusa i zwolnij 64 GB na dysku C. Potem spróbuj jeszcze raz.",
                "Unplug spare USB devices, update the graphics and network drivers, uninstall a third-party antivirus and free 64 GB on drive C. Then try again."),
    "general": ("Sam kod nie wystarczy. Napisz, przy czym się pojawia (aktualizacja, gra, kopiowanie, instalacja), a powiem, co sprawdzić.",
                "The code alone is not enough. Tell me what you were doing (update, game, copying, installing) and I will say what to check."),
    "share": ("Sprawdź, czy drugi komputer jest włączony i w tej samej sieci. Na obu: Ustawienia > Sieć i internet > Zaawansowane ustawienia sieci > Zaawansowane ustawienia udostępniania, odnajdowanie sieci włączone.",
              "Check that the other PC is on and in the same network. On both: Settings > Network & internet > Advanced network settings > Advanced sharing settings, network discovery on."),
    "boot": ("Po trzech nieudanych startach Windows otworzy naprawę: Rozwiąż problemy > Opcje zaawansowane > Naprawa podczas uruchamiania. Nie pomaga: pendrive z Windows i „Napraw komputer”.",
             "After three failed starts Windows opens repair: Troubleshoot > Advanced options > Startup Repair. No help: a USB stick with Windows and \"Repair your computer\"."),
    "appcrash": ("Zdarza się jednemu programowi: zainstaluj go od nowa, a w grze sprawdź pliki. Różnym programom: wyłącz XMP/EXPO na próbę i przetestuj pamięć (MemTest86).",
                 "One program only: reinstall it, or verify the files of a game. Different programs: turn XMP/EXPO off as a test and check the memory (MemTest86)."),
    "vcredist": ("Zainstaluj ze strony Microsoft oba pakiety Visual C++ 2015-2022: x64 i x86. Potem uruchom ponownie i zainstaluj program jeszcze raz.",
                 "Install both Visual C++ 2015-2022 packages from Microsoft: x64 and x86. Then restart and install the program again."),
    "store": ("Win+R, wpisz wsreset i poczekaj, aż Sklep sam się otworzy. Sprawdź też datę i godzinę w Windows i zaktualizuj aplikacje w Sklepie > Biblioteka.",
              "Win+R, type wsreset and wait until the Store opens by itself. Check the Windows date and time too and update apps in Store > Library."),
    "activation": ("Ustawienia > System > Aktywacja > Rozwiąż problemy. Po wymianie płyty wybierz „Ostatnio zmieniono sprzęt na tym urządzeniu” i zaloguj się kontem z licencją.",
                   "Settings > System > Activation > Troubleshoot. After a new motherboard choose \"I changed hardware on this device recently\" and sign in with the account that holds the licence."),
    "gpu": ("Cofnij podkręcenie karty, ustaw limit FPS i zainstaluj sterownik od nowa. Wraca w różnych grach: sprawdź temperaturę karty i kable zasilania.",
            "Undo the card's overclock, set an FPS limit and reinstall the driver. It returns in different games: check the card's temperature and its power cables."),
}

# links used by the cards that windows_texts does not have yet
PAGES = {
    "Advanced display": "ms-settings:display-advanced", "Startup apps": "ms-settings:startupapps",
    "Accounts": "ms-settings:yourinfo", "Sign-in options": "ms-settings:signinoptions", "Family": "ms-settings:family-group",
    "Activation": "ms-settings:activation", "Recovery": "ms-settings:recovery", "Device encryption": "ms-settings:deviceencryption",
    "Core isolation": "windowsdefender://coreisolation", "Power": "ms-settings:powersleep", "Graphics": "ms-settings:display-advancedgraphics",
    "HDR": "ms-settings:display-hdr", "Projecting": "ms-settings:project", "Language": "ms-settings:regionlanguage",
    "Recall": "ms-settings:privacy", "Text input": "ms-settings:personalization-textinput", "Start": "ms-settings:personalization-start",
    "Notifications": "ms-settings:notifications", "Lock screen": "ms-settings:lockscreen", "Taskbar": "ms-settings:taskbar",
    "Default apps": "ms-settings:defaultapps", "Touchpad": "ms-settings:devices-touchpad",
    "Volume mixer": "ms-settings:apps-volume", "Mobile hotspot": "ms-settings:network-mobilehotspot",
    "About": "ms-settings:about", "Other users": "ms-settings:otherusers", "Themes": "ms-settings:themes",
    "Installed apps": "ms-settings:appsfeatures", "Date & time": "ms-settings:dateandtime",
}

# questions about this very PC: its own answer goes first
LIVE_FIRST = frozenset({"win_64", "ram_slots_free", "cpu_generation", "trim_check", "ram_or_gpu", "secure_boot_mismatch", "mbr_gpt"})


def _path() -> str:
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", FILE)


def _expand(expr: str, names: dict) -> str:
    ask, mark, no = expr.partition("!!")
    for name in sorted(names, key=len, reverse=True):
        ask = ask.replace("$" + name, names[name])
    return ask + mark + no


@lru_cache(maxsize=None)
def _compile(expr: str) -> tuple:
    """"a|b & c|d !! x" -> ([regex, regex], not-regex). Done when the first
    question comes, not when the file is read: the chat window reads it too."""
    ask, _, no = expr.partition("!!")
    parts = []
    for part in ask.split(" & "):
        part = part.strip()
        if part:
            parts.append(re.compile(r"(?<!\w)(?:" + part + r")(?!\w)"))
    no = no.strip()
    # an excluded word counts from its beginning, so a stem is enough
    return parts, (re.compile(r"(?<!\w)(?:" + no.strip("()").strip() + ")") if no else None)


def parse(text: str) -> dict:
    names, cards, errors, keys, places = {}, [], {}, [], []
    card = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if not line or line.startswith("# ") or line == "#":
            continue
        head, rest = line[0], line[1:].strip()
        if head == "$":
            k, _, v = rest.partition("=")
            names[k.strip()] = v.strip()
        elif head == "@":
            bits = [b.strip() for b in rest.split("|")]
            card = {"kind": "card", "id": bits[0], "ask": [], "pl": [], "en": [], "live": "", "page": "", "intent": "", "soft": "", "first": ""}
            card.update(dict(b.split("=", 1) for b in bits[1:]))
            cards.append(card)
        elif head == "?":
            card["ask"].append(_expand(rest, names))
        elif line.startswith("E "):
            code, pl, en, step = (b.strip() for b in rest.split(" | "))
            errors[code] = {"kind": "error", "id": "0x" + code.upper(), "pl": pl, "en": en, "step": step}
        elif line.startswith("K "):
            k, ask, pl, en = (b.strip() for b in rest.split(" | "))
            keys.append({"kind": "keys", "id": k, "ask": [_expand(ask, names)], "pl": pl, "en": en})
        elif line.startswith("S "):
            page, uri, ask, ppl, pen, pl, en = (b.strip() for b in rest.split(" | "))
            places.append({"kind": "place", "id": page.lstrip("~"), "soft": page[:1] == "~", "uri": uri, "ask": [_expand(ask, names)],
                           "path": (ppl, pen), "pl": pl, "en": en})
        else:
            field, _, value = line.partition(":")
            if field in ("pl", "en"):
                card[field].append(value.strip())
            else:                                       # live: / page:
                card[field] = value.strip()
    return {"cards": cards, "errors": errors, "keys": keys, "places": places}


@lru_cache(maxsize=1)
def data() -> dict:
    try:
        with open(_path(), encoding="utf-8") as f:
            return parse(f.read())
    except Exception as e:
        print(f"[knowledge] {e}")
        return {"cards": [], "errors": {}, "keys": [], "places": []}


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[._\-/]+", " ", text or "")).strip()


def _score(entry: dict, text: str) -> int:
    best = 0
    for expr in entry["ask"]:
        parts, no = _compile(expr)
        if no and no.search(text):
            continue
        if all(p.search(text) for p in parts):
            best = max(best, len(parts))
    return best


_CODE = re.compile(r"(?<!\w)(?:0 ?x ?)?([0-9a-f]{8})(?!\w)")


def find(text: str, soft: bool = True) -> Optional[dict]:
    """The entry that fits best: an error code, then the most specific
    question (more parts matched wins, the order in the file breaks ties).
    soft=False leaves out the cards that wait for the older rules."""
    t, d = flat(text), data()
    for m in _CODE.finditer(t):
        e = d["errors"].get(m.group(1))
        if e:
            return e
    named = route_first(t)
    if named:
        return named
    best, top = None, 0
    for entry in d["keys"] + d["places"] + d["cards"]:
        if not soft and entry.get("soft"):
            continue
        s = _score(entry, t)
        if s > top:
            best, top = entry, s
    return best


def route_first(text: str) -> Optional[dict]:
    """A card marked first=1: "co to jest tdp" names the thing itself, so it is
    answered before any older rule (2026-12-19)."""
    t, best, top = flat(text), None, 0
    if names_two_parts(t):                              # "4070 ti super vs 4080"
        return None
    for entry in data()["cards"]:
        s = _score(entry, t) if entry.get("first") else 0
        if s > top:
            best, top = entry, s
    return best


_VERSUS = re.compile(r"(?<!\w)(vs|versus|czy|albo|or|niz|than|which|ktor\w*|lepsz\w*|better|porownaj|compare|faster|szybsz\w*)(?!\w)")


def names_two_parts(text: str) -> bool:
    """"3070 vs 5060": two cards or two processors and a word that compares."""
    if not _VERSUS.search(text) or len(re.findall(r"\d{3,5}", text)) < 2:
        return False
    try:
        from core.hardware_compat import named_cpus, named_gpus
        return len(named_gpus(text)) >= 2 or len(named_cpus(text)) >= 2
    except Exception:
        return False


def route(text: str) -> Optional[str]:
    if names_two_parts(text or ""):
        return "part_compare"
    e = find(text, soft=False)
    return None if e is None else (e.get("intent") or "knowledge")


def route_late(text: str) -> Optional[str]:
    """After every older rule stayed silent: the waiting cards."""
    e = find(text)
    return None if e is None else (e.get("intent") or "knowledge")


def open_pages() -> dict:
    """link name -> what Windows opens, for the chat panel."""
    out = dict(PAGES)
    for p in data()["places"]:
        out.setdefault(p["id"], p["uri"])
    return out


# ── what this PC says about it ────────────────────────────────────────────
def _reg(path: str, name: str, hive: str = "HKEY_LOCAL_MACHINE"):
    try:
        import winreg
        with winreg.OpenKey(getattr(winreg, hive), path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return winreg.QueryValueEx(k, name)[0]
    except Exception:
        return None


def _windows_version() -> tuple:
    """("11", "25H2", "Professional") or ("", "", "")"""
    base = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    build = str(_reg(base, "CurrentBuildNumber") or "")
    ver = str(_reg(base, "DisplayVersion") or "")
    ed = str(_reg(base, "EditionID") or "")
    if not build.isdigit():
        return "", "", ""
    return ("11" if int(build) >= 22000 else "10"), ver, ed


def live_windows_version(pl: bool) -> str:
    win, ver, ed = _windows_version()
    if not win:
        return ""
    ed = {"Core": "Home", "Professional": "Pro"}.get(ed, ed)
    return f"U Ciebie: Windows {win} {ed} {ver}." if pl else f"This PC: Windows {win} {ed} {ver}."


def live_windows_bits(pl: bool) -> str:
    import platform
    m = platform.machine().lower()
    bits = "64" if "64" in m else "32"
    arm = " (ARM)" if "arm" in m else ""
    return f"Ten Windows jest {bits}-bitowy{arm}." if pl else f"This Windows is {bits}-bit{arm}."


def live_secure_boot(pl: bool) -> str:
    v = _reg(r"SYSTEM\CurrentControlSet\Control\SecureBoot\State", "UEFISecureBootEnabled")
    if v is None:
        return ""
    if v:
        return "U Ciebie Secure Boot jest włączony." if pl else "On this PC Secure Boot is on."
    return "U Ciebie Secure Boot jest teraz wyłączony." if pl else "On this PC Secure Boot is off now."


def live_firmware(pl: bool) -> str:
    import ctypes
    kind = ctypes.c_int(0)
    ctypes.windll.kernel32.GetFirmwareType(ctypes.byref(kind))
    v = kind.value
    if v == 2:
        return ("Ten komputer startuje w trybie UEFI, więc dysk systemowy jest już w stylu GPT." if pl
                else "This PC starts in UEFI mode, so its system drive is GPT already.")
    if v == 1:
        return ("Ten komputer startuje w starym trybie BIOS, więc dysk systemowy jest w stylu MBR." if pl
                else "This PC starts in the old BIOS mode, so its system drive is MBR.")
    return ""


def live_bitlocker(pl: bool) -> str:
    v = _reg(r"SYSTEM\CurrentControlSet\Control\BitLockerStatus", "BootStatus")
    if v is None:
        return ""
    if v:
        return "U Ciebie dysk systemowy jest zaszyfrowany." if pl else "On this PC the system drive is encrypted."
    return ("U Ciebie dysk systemowy nie jest zaszyfrowany." if pl else "On this PC the system drive is not encrypted.")


def live_battery(pl: bool) -> str:
    import psutil
    b = psutil.sensors_battery()
    if b is None:
        return "Ten komputer nie ma baterii." if pl else "This PC has no battery."
    if pl:
        return f"Teraz: {b.percent:.0f}%, " + ("podłączony do prądu." if b.power_plugged else "na baterii.")
    return f"Now: {b.percent:.0f}%, " + ("plugged in." if b.power_plugged else "on battery.")


def _platform() -> dict:
    from core.hardware_compat import current_platform
    return current_platform() or {}


def live_ram_now(pl: bool) -> str:
    import psutil
    p = _platform()
    gb = round(psutil.virtual_memory().total / 1024 ** 3)
    used = len(p.get("sticks") or [])
    kind = p.get("ram_actual") or ""
    if not used:
        return f"U Ciebie: {gb} GB {kind}".rstrip() + "." if pl else f"This PC: {gb} GB {kind}".rstrip() + "."
    return (f"U Ciebie: {gb} GB {kind}, kości: {used}." if pl else f"This PC: {gb} GB {kind}, sticks: {used}.")


def live_ram_slots(pl: bool) -> str:
    from core.hardware_compat import ram_facts
    f = ram_facts(_platform())
    if not f.get("used"):
        return ""
    if f.get("slots"):
        return (f"Gniazd na pamięć: {f['slots']}, zajęte: {f['used']}, wolne: {f['free']}." if pl
                else f"Memory slots: {f['slots']}, used: {f['used']}, free: {f['free']}.")
    return (f"Widzę zajęte gniazda: {f['used']}. Ile ma ich płyta, nie wiem, bo nie znam tego modelu." if pl
            else f"I see {f['used']} used slots. I do not know how many the board has, its model is not in my list.")


def live_ram_or_gpu(pl: bool) -> str:
    import psutil
    gb = round(psutil.virtual_memory().total / 1024 ** 3)
    if gb < 15:
        return (f"U Ciebie jest {gb} GB, więc zacznij od pamięci: do 16 GB." if pl
                else f"This PC has {gb} GB, so start with memory: go to 16 GB.")
    return (f"U Ciebie jest {gb} GB, do większości gier tyle wystarcza. Wtedy wygrywa karta." if pl
            else f"This PC has {gb} GB, enough for most games. Then the card wins.")


def live_igpu(pl: bool) -> str:
    cpu = str(_platform().get("cpu_name") or "")
    m = re.search(r"i[3579]-?\d{4,5}([A-Z]*)", cpu)
    if not m:
        return ""
    if "F" in m.group(1):
        return (f"Twój {m.group(0)} nie ma własnej grafiki (litera F)." if pl
                else f"Your {m.group(0)} has no graphics of its own (the F).")
    return (f"Twój {m.group(0)} ma własną grafikę." if pl else f"Your {m.group(0)} has its own graphics.")


def live_cpu_gen(pl: bool) -> str:
    from core.pc_insight import _cpu_year
    cpu = str(_platform().get("cpu_name") or "")
    year = _cpu_year(cpu) if cpu else 0
    short = re.sub(r"\(R\)|\(TM\)|CPU|\d+-Core Processor|@.*", "", cpu)
    short = re.sub(r"\s+", " ", short).strip()
    m = re.search(r"i[3579]-(\d{4,5})", cpu)
    gen = ""
    if m:
        n = m.group(1)
        g = n[:2] if len(n) == 5 else n[0]
        gen = f", {g}. generacja" if pl else f", generation {g}"
    if not short:
        return ""
    if year:
        return (f"U Ciebie: {short}{gen}, na rynku od {year} roku." if pl
                else f"This PC: {short}{gen}, on the market since {year}.")
    return f"U Ciebie: {short}{gen}." if pl else f"This PC: {short}{gen}."


def live_serial(pl: bool) -> str:
    base = r"HARDWARE\DESCRIPTION\System\BIOS"
    maker, model = _reg(base, "SystemManufacturer"), _reg(base, "SystemProductName")
    who = " ".join(str(x) for x in (maker, model) if x and "o.e.m" not in str(x).lower()
                   and "system" not in str(x).lower())
    head = (f"Model: {who}. " if who else "")
    return head + ("Numer pokaże PowerShell po wpisaniu: (Get-CimInstance Win32_BIOS).SerialNumber" if pl
                   else "PowerShell shows the number when you type: (Get-CimInstance Win32_BIOS).SerialNumber")


def live_link_speed(pl: bool) -> str:
    import psutil
    best = None
    for name, s in psutil.net_if_stats().items():
        low = name.lower()
        if s.isup and s.speed and not any(w in low for w in ("loopback", "vethernet", "vmware", "virtual", "tap", "tun")):
            if best is None or s.speed > best[1]:
                best = (name, s.speed)
    if not best:
        return ""
    return (f"U Ciebie połączenie „{best[0]}” działa teraz z prędkością {best[1]} Mb/s." if pl
            else f"On this PC \"{best[0]}\" runs at {best[1]} Mbps now.")


def live_ssd_life(pl: bool) -> str:
    from core.disk_health import snapshot
    for d in snapshot() or []:
        wear = d.get("used_pct")
        if wear is not None and "C" in "".join(str(x) for x in d.get("letters") or []):
            return (f"Twój dysk systemowy ({d.get('name')}) zużył dotąd {wear}% swojego limitu." if pl
                    else f"Your system drive ({d.get('name')}) has used {wear}% of its limit so far.")
    return ""


def live_trim(pl: bool) -> str:
    v = _reg(r"SYSTEM\CurrentControlSet\Control\FileSystem", "DisableDeleteNotification")
    if v is None:
        return ""
    return (("U Ciebie TRIM jest włączony." if pl else "On this PC TRIM is on.") if int(v) == 0
            else ("U Ciebie TRIM jest wyłączony." if pl else "On this PC TRIM is off."))


def live_bios(pl: bool) -> str:
    base = r"HARDWARE\DESCRIPTION\System\BIOS"
    board = " ".join(str(x) for x in (_reg(base, "BaseBoardManufacturer"), _reg(base, "BaseBoardProduct")) if x)
    ver, date_ = _reg(base, "BIOSVersion"), _reg(base, "BIOSReleaseDate")
    if not board or not ver:
        return ""
    return (f"U Ciebie: {board}, BIOS {ver} z {date_}." if pl else f"This PC: {board}, BIOS {ver} from {date_}.")


def live(check: str, pl: bool) -> str:
    fn = globals().get("live_" + check)
    if not fn:
        return ""
    try:
        return fn(pl) or ""
    except Exception:
        return ""


def answer(entry: dict, lang: str) -> List[str]:
    """Lines without the hck_GPT prefix."""
    pl = lang != "en"
    if entry["kind"] == "error":
        step = STEPS[entry["step"]][0 if pl else 1]
        return [f"{entry['id']}: {entry['pl' if pl else 'en']}.", step]
    if entry["kind"] == "keys":
        return [f"{entry['id']}: {entry['pl' if pl else 'en']}."]
    if entry["kind"] == "place":
        path = entry["path"][0 if pl else 1]
        if entry["uri"].startswith("ms-settings") and not path.startswith("Win+"):
            path = ("Ustawienia > " if pl else "Settings > ") + path
        return [path + ".", entry["pl" if pl else "en"],
                ("Otwórz: " if pl else "Open it: ") + f"[-> {entry['id']}]"]
    lines = list(entry["pl" if pl else "en"])
    if entry["live"]:
        here = live(entry["live"], pl)
        if here:
            lines.insert(0 if entry["id"] in LIVE_FIRST else 1, here)
    if entry["page"]:
        lines.append(("Otwórz w Windows: " if pl else "Open in Windows: ") + f"[-> {entry['page']}]")
    return lines
