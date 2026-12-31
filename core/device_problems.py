"""core.device_problems - devices that do not work, in plain words (2.1.0, B8).

Device Manager marks a device with a yellow triangle and a code ("Code 43").
No driver tool shows that list, and it is the most concrete thing to fix.
Windows reports the code of every present device to any program through WMI
(Win32_PnPEntity.ConfigManagerErrorCode), no administrator needed. Read only:
nothing is changed, enabled, reinstalled or downloaded here.

    scan()          -> {"ok": bool, "total": n, "items": [{name, cls, code}]}
    explain(code)   -> (plain words, one next step) in pl / en
    broken(scan)    -> the items that are faults (a device the person turned
                       off, code 22, is a choice, not a fault)
    summary(scan)   -> "All 172 devices work." / "1 device does not work."
"""
from __future__ import annotations

import json
import subprocess
import threading
import time

CACHE_S = 1800
_cache = {"at": float("-inf"), "data": None}
_lock = threading.Lock()

# code: (pl what, en what, pl step, en step). Microsoft's list of Device
# Manager error codes, said the way a person understands them.
DM = "Otwórz Menedżer urządzeń, kliknij to urządzenie dwa razy i przeczytaj „Stan urządzenia”."
DM_EN = "Open Device Manager, double-click this device and read \"Device status\"."
CODES = {
    1: ("Windows nie ma dla niego poprawnego sterownika.", "Windows has no proper driver for it.",
        "Zaktualizuj sterownik w Menedżerze urządzeń albo pobierz go od producenta.",
        "Update the driver in Device Manager or get it from the maker."),
    3: ("Sterownik jest uszkodzony albo brakuje pamięci.", "The driver is damaged or memory ran short.",
        "Zamknij część programów i uruchom komputer ponownie. Jeśli zostanie, zainstaluj sterownik na nowo.",
        "Close some programs and restart. If it stays, reinstall the driver."),
    10: ("Urządzenie nie może się uruchomić.", "The device cannot start.",
         "Zaktualizuj sterownik. Przy urządzeniu USB podłącz je do innego gniazda.",
         "Update the driver. For a USB device, plug it into another port."),
    12: ("Brakuje wolnych zasobów dla tego urządzenia.", "There are not enough free resources for it.",
         "Odłącz urządzenie, którego nie używasz, i uruchom komputer ponownie.",
         "Unplug a device you do not use and restart."),
    14: ("Urządzenie zadziała po ponownym uruchomieniu.", "The device works after a restart.",
         "Uruchom komputer ponownie.", "Restart the PC."),
    18: ("Sterownik trzeba zainstalować na nowo.", "The driver needs reinstalling.",
         "W Menedżerze urządzeń: Odinstaluj urządzenie, potem Akcja > Skanuj w poszukiwaniu zmian.",
         "In Device Manager: Uninstall device, then Action > Scan for hardware changes."),
    19: ("Zapis tego urządzenia w rejestrze jest uszkodzony.", "Its record in the registry is damaged.",
         "W Menedżerze urządzeń: Odinstaluj urządzenie i uruchom komputer ponownie.",
         "In Device Manager: Uninstall device and restart."),
    21: ("Windows właśnie usuwa to urządzenie.", "Windows is removing this device.",
         "Poczekaj chwilę i uruchom komputer ponownie.", "Wait a moment and restart."),
    22: ("Urządzenie jest wyłączone w Menedżerze urządzeń.", "The device is turned off in Device Manager.",
         "Jeśli to nie Ty je wyłączyłeś: Menedżer urządzeń > prawy przycisk > Włącz urządzenie.",
         "If you did not turn it off: Device Manager > right-click > Enable device."),
    24: ("Urządzenia nie ma albo nie działa poprawnie.", "The device is missing or not working.",
         "Sprawdź, czy jest podłączone. Potem zaktualizuj sterownik.", "Check that it is connected, then update the driver."),
    28: ("Brak sterownika.", "No driver is installed.",
         "Windows Update > Opcje zaawansowane > Aktualizacje opcjonalne często ma ten sterownik. Albo strona producenta.",
         "Windows Update > Advanced options > Optional updates often has this driver. Or the maker's site."),
    29: ("Urządzenie jest wyłączone w BIOS-ie albo nie dostało zasobów.", "It is turned off in the BIOS or got no resources.",
         "Sprawdź w BIOS-ie, czy to urządzenie jest włączone.", "Check in the BIOS that this device is on."),
    31: ("Windows nie może wczytać sterowników.", "Windows cannot load its drivers.",
         "Zaktualizuj sterownik albo zainstaluj go na nowo.", "Update or reinstall the driver."),
    32: ("Usługa sterownika jest wyłączona.", "The driver's service is turned off.",
         "Zainstaluj sterownik na nowo. Nie włączaj usług na ślepo.", "Reinstall the driver. Do not switch services on blindly."),
    37: ("Sterownik zwrócił błąd przy starcie.", "The driver returned an error at start.",
         "Zainstaluj sterownik na nowo.", "Reinstall the driver."),
    38: ("Poprzednia kopia sterownika wciąż jest w pamięci.", "An earlier copy of the driver is still in memory.",
         "Uruchom komputer ponownie.", "Restart the PC."),
    39: ("Sterownik jest uszkodzony albo go brakuje.", "The driver is damaged or missing.",
         "Zainstaluj sterownik na nowo.", "Reinstall the driver."),
    40: ("Wpis usługi sterownika w rejestrze jest uszkodzony.", "The driver's service entry in the registry is damaged.",
         "Zainstaluj sterownik na nowo.", "Reinstall the driver."),
    41: ("Sterownik się wczytał, ale nie znalazł urządzenia.", "The driver loaded but found no device.",
         "Sprawdź podłączenie i zainstaluj sterownik na nowo.", "Check the connection and reinstall the driver."),
    43: ("Sterownik zgłosił awarię urządzenia i Windows je zatrzymał.", "The driver reported a failure and Windows stopped the device.",
         "W Menedżerze urządzeń: Odinstaluj urządzenie i uruchom komputer ponownie. Przy karcie graficznej najpierw sterownik od producenta.",
         "In Device Manager: Uninstall device and restart. For a graphics card, first the maker's driver."),
    44: ("Program albo usługa wyłączyła to urządzenie.", "A program or service turned this device off.",
         "Uruchom komputer ponownie.", "Restart the PC."),
    45: ("Urządzenie nie jest teraz podłączone.", "The device is not connected now.",
         "Nic nie trzeba robić, jeśli je odłączyłeś.", "Nothing to do if you unplugged it."),
    47: ("Urządzenie przygotowano do bezpiecznego odłączenia.", "The device was prepared for safe removal.",
         "Odłącz je i podłącz ponownie.", "Unplug it and plug it in again."),
    48: ("Windows zablokował sterownik, bo znane są z nim problemy.", "Windows blocked the driver because of known problems.",
         "Pobierz nowszy sterownik od producenta.", "Get a newer driver from the maker."),
    52: ("Windows nie może sprawdzić podpisu sterownika.", "Windows cannot verify the driver's signature.",
         "Pobierz podpisany sterownik od producenta.", "Get a signed driver from the maker."),
}
NOT_FAULT = frozenset({22, 45})       # a choice or an unplugged device


def explain(code: int, lang: str = "en") -> tuple:
    c = CODES.get(int(code or 0))
    if not c:
        return ((f"Menedżer urządzeń zgłasza kod {code}.", DM) if lang == "pl"
                else (f"Device Manager reports code {code}.", DM_EN))
    return (c[0], c[2]) if lang == "pl" else (c[1], c[3])


def parse(text: str) -> dict:
    """The JSON the WMI query prints -> the scan result."""
    try:
        d = json.loads(text or "{}")
    except Exception:
        return {"ok": False, "total": 0, "items": []}
    raw = d.get("p") or []
    if isinstance(raw, dict):
        raw = [raw]
    items = []
    for r in raw:
        try:
            code = int(r.get("ConfigManagerErrorCode") or 0)
        except Exception:
            continue
        if code:
            items.append({"name": (r.get("Name") or "?").strip(), "cls": (r.get("PNPClass") or "").strip(),
                          "code": code})
    return {"ok": True, "total": int(d.get("n") or 0), "items": items}


QUERY = ("$a=@(Get-CimInstance Win32_PnPEntity); "
         "$p=@($a | Where-Object { $_.ConfigManagerErrorCode -ne 0 } | "
         "Select-Object Name,PNPClass,ConfigManagerErrorCode); "
         "@{n=$a.Count; p=$p} | ConvertTo-Json -Depth 3 -Compress")


def _read() -> dict:
    try:
        from utils.win_tools import win_tool
        out = subprocess.run([win_tool("powershell"), "-NoProfile", "-NonInteractive", "-Command", QUERY],
                             capture_output=True, timeout=25,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        return parse(out.decode("utf-8", errors="replace").strip().splitlines()[-1] if out else "")
    except Exception:
        return {"ok": False, "total": 0, "items": []}


def scan(max_age: float = CACHE_S) -> dict:
    """Off the window's thread: it starts PowerShell (1-3 s)."""
    with _lock:
        if _cache["data"] is not None and time.monotonic() - _cache["at"] < max_age:
            return _cache["data"]
    data = _read()
    with _lock:
        if data.get("ok"):
            _cache.update(at=time.monotonic(), data=data)
    return data


def broken(data: dict) -> list:
    return [i for i in (data or {}).get("items") or [] if i["code"] not in NOT_FAULT]


def off_by_choice(data: dict) -> list:
    return [i for i in (data or {}).get("items") or [] if i["code"] == 22]


def summary(data: dict, lang: str = "en") -> str:
    if not (data or {}).get("ok"):
        return ("Nie udało się odczytać listy urządzeń z Windows." if lang == "pl"
                else "Could not read the device list from Windows.")
    b, n = broken(data), data.get("total") or 0
    if not b:
        return (f"Wszystkie urządzenia działają ({n} sprawdzonych w Menedżerze urządzeń)." if lang == "pl"
                else f"All devices work ({n} checked in Device Manager).")
    if lang == "pl":
        word = "urządzenie nie działa" if len(b) == 1 else ("urządzenia nie działają" if 2 <= len(b) % 10 <= 4
                                                             and not 12 <= len(b) % 100 <= 14 else "urządzeń nie działa")
        return f"{len(b)} {word}."
    return "1 device does not work." if len(b) == 1 else f"{len(b)} devices do not work."
