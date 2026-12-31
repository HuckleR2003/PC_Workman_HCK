"""
core/finding_info.py - one finding in full: what it is, why, what to do (2026-12-18)
====================================================================================
A finding is one sentence ("RAM 8 GB is usually 78% full"). Marcin: every line
like that should light up and open, with what it means, how to prevent it and
the best steps. The window that draws it is ui/components/finding_window.py.

    info(finding, lang, hw=None, off=None) -> {
        "title", "what", "why": [..], "todo": [(text, action or None)],
        "events": [(ts, text)], "guide": (guide, step) or None,
        "ask": the question for hck_GPT}

An action is (kind, target) from a closed set, see ACTIONS:
    page      a page of the program        win      a Windows screen (core/guides OPENS)
    guide     a guide with ticking         window   one of our own small windows

Every sentence about this PC uses a number the finding carries. What a thing
"usually" means is said as usual, never as a verdict on this PC. No Tk here.
"""
from __future__ import annotations

import time

ACTIONS = {
    "page": {"process", "startup", "cleanup", "programs", "upgrade", "drivers", "games", "disk_center"},
    "guide": {"ram", "cpu", "gpu", "disk", "xmp"},
    "window": {"shutdowns", "forum"},
}
_KIND = {"whea": ("błąd sprzętu", "hardware error"), "bsod": ("niebieski ekran", "blue screen"),
         "disk": ("błąd dysku", "disk error"), "ntfs": ("uszkodzenie systemu plików", "file system damage"),
         "restart": ("start bez czystego zamknięcia", "start without a clean shutdown")}
_AREA = {"memory": ("zgłosiła go pamięć", "reported by the memory"),
         "cpu": ("zgłosił go procesor", "reported by the processor"),
         "pcie": ("na złączu PCI Express", "on PCI Express"),
         "board": ("zapisała go płyta główna", "recorded by the mainboard")}
CODES = ("ram_small", "ram_ok", "xmp_off", "c_full", "no_pagefile", "gpu_driver", "old_sensor_driver", "gpu_hot",
         "cpu_limited", "hw_errors", "disk_errors", "restarts", "no_errors", "disk_health", "system_hdd",
         "process_up", "usage_up", "startup_heavy", "guide_step", "device_problem", "devices_ok")


def when(ts: float, lang: str) -> str:
    return time.strftime("%Y-%m-%d %H:%M" if lang == "en" else "%d.%m.%Y %H:%M", time.localtime(ts))


def _num(x: float, t, digits: int = 1) -> str:
    s = f"{x:.{digits}f}"
    return t(s.replace(".", ","), s)


def _events(d: dict, kinds, lang: str, hw=None) -> list:
    i = 1 if lang == "en" else 0
    out = []
    for e in sorted(d.get("events") or [], key=lambda e: -e["ts"]):
        if e["kind"] not in kinds:
            continue
        text = _KIND[e["kind"]][i]
        x = _detail(e["ts"], hw) if e["kind"] == "whea" else None
        if x:
            text += ", " + (("krytyczny", "critical") if x["fatal"] else ("naprawiony od razu", "corrected at once"))[i]
            if x["area"]:
                text += ", " + _AREA[x["area"]][i]
        out.append((e["ts"], text))
    return out


def _detail(ts: float, hw) -> dict | None:
    return next((x for x in hw or [] if abs(x["ts"] - ts) <= 2), None)


def info(f: dict, lang: str = "pl", hw=None, off=None) -> dict:
    """hw: core.hw_events.details(); off: the starts after sudden shutdowns.
    Both make the hardware answer exact and may be missing."""
    fn = globals().get("_i_" + f["code"])
    t = lambda pl, en: en if lang == "en" else pl  # noqa: E731
    out = {"title": "", "what": "", "why": [], "todo": [], "events": [], "guide": None, "ask": ""}
    if fn:
        out.update(fn(f.get("data") or {}, t, lang, hw, off))
    return out


# ── memory ────────────────────────────────────────────────────────────────────
def _i_ram_small(d, t, lang, hw, off):
    gb, avg = d.get("gb") or 0, d.get("avg") or 0
    free = _num(max(0.0, gb * (100 - avg) / 100), t)
    return {
        "title": t("Mało wolnej pamięci", "Little free memory"),
        "what": t(f"Średnio z 7 dni zajęte jest {avg:.0f}% z {gb:.0f} GB, więc na nowe programy zostaje około {free} GB.",
                  f"Over 7 days {avg:.0f}% of {gb:.0f} GB is in use on average, so about {free} GB is left for new programs."),
        "why": [t("Gdy pamięć się kończy, Windows odkłada jej część na dysk. Dysk jest wielokrotnie wolniejszy, stąd krótkie zacięcia.",
                  "When memory runs out, Windows moves a part of it to the drive. A drive is many times slower, hence the short freezes."),
                t("Wysoki procent sam nie jest usterką: Windows celowo używa wolnej pamięci. Liczy się to, ile zostaje w najgorszych chwilach.",
                  "A high percentage is not a fault by itself: Windows uses free memory on purpose. What counts is how much is left at the worst moments.")],
        "todo": [(t("Zobacz, co bierze najwięcej, i zamknij to, czego teraz nie używasz.", "See what takes the most and close what you are not using."), ("page", "process")),
                 (t("Zdejmij z autostartu programy, które siedzą w tle.", "Take programs that sit in the background out of startup."), ("page", "startup")),
                 (t("Przejdź pełny poradnik: 20 kroków, część program sprawdza sam.", "Go through the full guide: 20 steps, some checked by the program."), ("guide", "ram")),
                 (t("Dopiero potem dołóż pamięć. Program powie, jaka pasuje do Twojej płyty.", "Only then add memory. The program says what fits your board."), ("page", "upgrade"))],
        "guide": ("ram", None),
        "ask": t("Jak zwolnić RAM na tym komputerze?", "How do I free up RAM on this PC?")}


def _i_ram_ok(d, t, lang, hw, off):
    return {
        "title": t("Pamięci wystarcza", "Enough memory"),
        "what": t(f"Średnio z 7 dni zajęte jest {d.get('avg') or 0:.0f}% z {d.get('gb') or 0:.0f} GB.",
                  f"Over 7 days {d.get('avg') or 0:.0f}% of {d.get('gb') or 0:.0f} GB is in use on average."),
        "why": [t("Zostaje zapas na nowe programy i na szybkie wczytywanie tego, co już było otwarte.",
                  "There is room for new programs and for quickly loading what was open before.")],
        "todo": [(t("Nic nie trzeba robić. Jeśli komputer mimo to zwalnia, przyczyna jest gdzie indziej.",
                    "Nothing to do. If the PC still slows down, the cause is elsewhere."), None)],
        "guide": ("ram", None), "ask": t("Co spowalnia mój komputer?", "What slows my PC down?")}


def _i_xmp_off(d, t, lang, hw, off):
    rated, mhz = int(d.get("rated") or 0), d.get("mhz")
    head = (t(f"Kości zrobiono na {rated} MHz, a pracują na {mhz}. ", f"The sticks were made for {rated} MHz and run at {mhz}. ")
            if rated else t(f"Pamięć pracuje na {mhz} MHz, czyli na prędkości startowej. ", f"The memory runs at {mhz} MHz, the starting speed. "))
    return {
        "title": t("Pamięć chodzi wolniej, niż może", "The memory runs slower than it can"),
        "what": head + t("Szybszą prędkość włącza się raz, w BIOS-ie. Nazywa się to XMP (Intel) albo EXPO (AMD).",
                         "The faster speed is switched on once, in the BIOS. It is called XMP (Intel) or EXPO (AMD)."),
        "why": [t("Kości zawsze startują z bezpieczną, wolną prędkością. Szybsza jest w nich zapisana, ale sama się nie włącza.",
                  "Sticks always start at a safe, slow speed. The faster one is stored in them but does not switch on by itself."),
                t("Reset BIOS-u albo jego aktualizacja potrafi ją z powrotem wyłączyć.", "Resetting or updating the BIOS can switch it off again.")],
        "todo": [(t("Przejdź poradnik XMP: 9 kroków prostymi słowami, około 10 minut.", "Follow the XMP guide: 9 steps in plain words, about 10 minutes."), ("guide", "xmp")),
                 (t("Jeśli po włączeniu komputer się zawiesza, wyłącz profil. Wraca wtedy do obecnej prędkości.",
                    "If the PC hangs with it on, switch the profile off. It then goes back to today's speed."), None)],
        "guide": ("xmp", None), "ask": t("Jak włączyć XMP?", "How do I turn on XMP?")}


def _i_no_pagefile(d, t, lang, hw, off):
    return {
        "title": t("Pamięć wirtualna jest wyłączona", "Virtual memory is off"),
        "what": t("To plik na dysku, do którego Windows odkłada to, co nie mieści się w RAM. Bez niego pełny RAM kończy się zamknięciem programu.",
                  "It is a file on the drive where Windows puts what does not fit in RAM. Without it a full RAM ends with a program closing."),
        "why": [t("Zwykle wyłączył ją ktoś ręcznie albo program „przyspieszający”. Wyłączenie zabiera zapas, a szybkości nie dodaje.",
                  "Usually someone switched it off by hand, or a \"booster\" did. Switching it off takes the reserve away and adds no speed.")],
        "todo": [(t("Otwórz ustawienia: Zaawansowane, Pamięć wirtualna, Zmień. Zaznacz automatyczne zarządzanie i uruchom komputer ponownie.",
                    "Open the settings: Advanced, Virtual memory, Change. Tick automatic management and restart the PC."),
                  ("win", "SystemPropertiesPerformance.exe"))],
        "guide": ("ram", "ram.pagefile"), "ask": t("Po co jest pamięć wirtualna?", "What is virtual memory for?")}


# ── drives ────────────────────────────────────────────────────────────────────
def _i_c_full(d, t, lang, hw, off):
    free = d.get("free_gb") or 0
    return {
        "title": t("Kończy się miejsce na C:", "C: is running out of room"),
        "what": t(f"Zostało {free:.0f} GB. Windows potrzebuje wolnego miejsca na aktualizacje, pliki tymczasowe i pamięć wirtualną.",
                  f"{free:.0f} GB is left. Windows needs free room for updates, temporary files and virtual memory."),
        "why": [t("Najczęściej zbierają się tu pliki tymczasowe, stare instalatory, gry i folder Pobrane.",
                  "Temporary files, old installers, games and the Downloads folder usually pile up here.")],
        "todo": [(t("Usuń pliki tymczasowe i pamięć podręczną. Program pokaże, ile to miejsca.",
                    "Remove temporary files and caches. The program shows how much that is."), ("page", "cleanup")),
                 (t("Odinstaluj to, czego dawno nie używasz.", "Uninstall what you have not used for long."), ("page", "programs")),
                 (t("Włącz Czujnik pamięci: Windows będzie sprzątać sam.", "Turn on Storage Sense: Windows will clean up by itself."),
                  ("win", "ms-settings:storagesense"))],
        "guide": ("disk", "disk.space"), "ask": t("Co zajmuje miejsce na dysku C?", "What takes up space on drive C?")}


def _i_disk_health(d, t, lang, hw, off):
    if d.get("own"):                    # 2.1.0: the drive's own log, while Windows says Healthy
        try:
            from core.disk_center import maker_tool
            tool = maker_tool(d.get("name") or "")
        except Exception:
            tool = ""
        n, name = d["own"], d.get("name") or t("Dysk", "The drive")
        return {
            "title": t("Dysk sam liczy błędy, których nie naprawił", "A drive counts errors it could not fix"),
            "what": t(f"{name}: Windows mówi „Healthy”, ale własny dziennik dysku pokazuje {n} błędów odczytu, "
                      "których dysk nie umiał naprawić.",
                      f"{name}: Windows says Healthy, but the drive's own log shows {n} read errors it could not fix."),
            "why": [t("Windows patrzy tylko na ogólną ocenę dysku. Licznik błędów jest dokładniejszy: nie znaczy, że "
                      "dysk zaraz przestanie działać, ale część danych mogła się nie odczytać.",
                      "Windows looks only at the drive's overall verdict. The error count is more precise: it does "
                      "not mean the drive is about to stop, but some data may have failed to read.")],
            "todo": [(t("Najpierw skopiuj ważne pliki na inny dysk albo do chmury.",
                        "First copy what matters to another drive or the cloud."), None),
                     (t(f"Potem sprawdź dysk narzędziem producenta ({tool})." if tool else
                        "Potem sprawdź dysk narzędziem producenta.",
                        f"Then check the drive with the maker's tool ({tool})." if tool else
                        "Then check the drive with the maker's tool."), None),
                     (t("Zobacz szczegóły w Dyskach.", "See the details in Drives."), ("page", "disk_center"))],
            "guide": ("disk", "disk.health"), "ask": t("Jaki jest stan moich dysków?", "How healthy are my drives?")}
    return {
        "title": t("Dysk zgłasza zły stan", "A drive reports a bad state"),
        "what": t(f"{d.get('name') or 'Dysk'} podaje Windows stan: {d.get('health')}. To własna ocena dysku, nie zgadywanie.",
                  f"{d.get('name') or 'The drive'} tells Windows: {d.get('health')}. It is the drive's own judgement, not a guess."),
        "why": [t("Dysk może jeszcze długo działać albo przestać jutro. Tego nie da się przewidzieć.",
                  "The drive may work for long or stop tomorrow. That cannot be predicted.")],
        "todo": [(t("Skopiuj ważne pliki na inny dysk, zanim zrobisz cokolwiek innego.", "Copy what matters to another drive before anything else."), None),
                 (t("Potem sprawdź kabel, jeśli to dysk SATA, i zaplanuj wymianę.", "Then check the cable if it is a SATA drive, and plan a replacement."), None),
                 (t("Przejdź poradnik dysku.", "Go through the drive guide."), ("guide", "disk"))],
        "guide": ("disk", "disk.health"), "ask": t("Jaki jest stan moich dysków?", "How healthy are my drives?")}


def _i_disk_errors(d, t, lang, hw, off):
    n = int(d.get("disk") or 0) + int(d.get("ntfs") or 0)
    return {
        "title": t("Błędy dysku w dzienniku Windows", "Disk errors in the Windows log"),
        "what": t(f"W 30 dni Windows zapisał takich zdarzeń: {n}. Dysk nie odpowiedział na czas albo system plików jest uszkodzony.",
                  f"Windows recorded {n} in 30 days. The drive did not answer in time, or the file system is damaged."),
        "why": [t("Częste przyczyny: luźny lub słaby kabel SATA, odłączony w trakcie dysk USB, nagłe wyłączenie, zużyty dysk.",
                  "Common causes: a loose or poor SATA cable, a USB drive unplugged in use, a sudden shutdown, a worn drive.")],
        "todo": [(t("Skopiuj ważne pliki na inny dysk.", "Copy what matters to another drive."), None),
                 (t("Sprawdź stan dysku i pozostałe kroki w poradniku.", "Check the drive's state and the other steps in the guide."), ("guide", "disk")),
                 (t("W wierszu polecenia jako administrator: chkdsk C: /scan. Samo skanowanie niczego nie usuwa.",
                    "In a command prompt as administrator: chkdsk C: /scan. The scan itself removes nothing."), None)],
        "events": _events(d, ("disk", "ntfs"), lang),
        "guide": ("disk", "disk.health"), "ask": t("Jaki jest stan moich dysków?", "How healthy are my drives?")}


def _i_system_hdd(d, t, lang, hw, off):
    return {
        "title": t("Windows jest na dysku talerzowym", "Windows is on a hard disk"),
        "what": t("Dysk talerzowy szuka każdego pliku głowicą. Start Windows i otwieranie programów trwa wtedy wielokrotnie dłużej niż na SSD.",
                  "A hard disk looks for every file with a moving head. Starting Windows and opening programs takes many times longer than on an SSD."),
        "why": [t("To nie usterka, tylko rodzaj dysku. Żadne ustawienie tego nie nadrobi.", "Not a fault, just the kind of drive. No setting makes up for it.")],
        "todo": [(t("Przenieś Windows na SSD. Zwykły SSD SATA pasuje prawie do każdego komputera.",
                    "Move Windows to an SSD. A plain SATA SSD fits almost every PC."), ("page", "upgrade")),
                 (t("Do tego czasu zdejmij z autostartu, co się da.", "Until then take out of startup what you can."), ("page", "startup"))],
        "guide": ("disk", None), "ask": t("Czy warto wymienić dysk na SSD?", "Is it worth moving to an SSD?")}


# ── devices (B8, 2.1.0) ───────────────────────────────────────────────────────
def _i_device_problem(d, t, lang, hw, off):
    from core.device_problems import explain
    items = list(d.get("items") or [])
    first = items[0] if items else {"name": t("Urządzenie", "A device"), "code": 0}
    what_first, step_first = explain(first.get("code"), "pl" if lang == "pl" else "en")
    n = len(items) or 1
    what = t(f"{first['name']}: {what_first}" + (f" I jeszcze {n - 1} innych." if n > 1 else ""),
             f"{first['name']}: {what_first}" + (f" And {n - 1} more." if n > 1 else ""))
    why = []
    for it in items[:6]:
        w, s = explain(it["code"], "pl" if lang == "pl" else "en")
        why.append(t(f"{it['name']} (kod {it['code']}): {w} Krok: {s}", f"{it['name']} (code {it['code']}): {w} Step: {s}"))
    if not why:
        why = [t("Menedżer urządzeń oznacza takie urządzenie żółtym trójkątem.", "Device Manager marks such a device with a yellow triangle.")]
    return {"title": t("Urządzenie nie działa", "A device does not work"), "what": what, "why": why,
            "todo": [(step_first, None),
                     (t("Otwórz Menedżer urządzeń: urządzenie ma żółty trójkąt.", "Open Device Manager: the device has a yellow triangle."), ("win", "devmgmt.msc")),
                     (t("Zobacz sterowniki w Centrum sterowników.", "See the drivers in the driver centre."), ("page", "drivers"))],
            "guide": None, "ask": t("Które urządzenie nie działa i co zrobić?", "Which device does not work and what do I do?")}


def _i_devices_ok(d, t, lang, hw, off):
    n, offc = int(d.get("total") or 0), int(d.get("off") or 0)
    what = t(f"Wszystkie urządzenia działają ({n} sprawdzonych w Menedżerze urządzeń).",
             f"All devices work ({n} checked in Device Manager).")
    if offc:
        what += t(f" {offc} wyłączone celowo w Menedżerze urządzeń.", f" {offc} turned off on purpose in Device Manager.")
    return {"title": t("Urządzenia działają", "Devices work"), "what": what,
            "why": [t("Windows podaje kod błędu każdego urządzenia. Żadne nie zgłasza problemu.",
                      "Windows gives an error code for every device. None reports a problem.")],
            "todo": [(t("Nic nie trzeba robić.", "Nothing to do."), None)],
            "guide": None, "ask": t("Czy wszystkie urządzenia działają?", "Do all my devices work?")}


# ── graphics, processor ───────────────────────────────────────────────────────
def _i_gpu_driver(d, t, lang, hw, off):
    m = int(d.get("months") or 0)
    name = d.get("name") or t("karty", "the card")
    what = t(f"Sterownik {name} ma {m} mies.", f"The driver of {name} is {m} months old.")
    if m >= 12:
        what += t(" Nowsze wersje naprawiają błędy i dodają obsługę nowych gier.", " Newer ones fix bugs and add support for new games.")
        why = [t("Windows Update często podaje starszy sterownik niż producent karty.",
                 "Windows Update often offers an older driver than the maker of the card."),
               t("Jeśli wszystko działa i nie grasz w nowe gry, pośpiechu nie ma. Można go też celowo zostawić.",
                 "If everything works and you play no new games, there is no hurry. Keeping it on purpose is fine too.")]
    else:
        what += t(" To w porządku.", " That is fine.")
        why = [t("Sterownika nie trzeba zmieniać co miesiąc.", "A driver does not need changing every month.")]
    return {"title": t("Wiek sterownika grafiki", "Age of the graphics driver"), "what": what, "why": why,
            "todo": [(t("Zobacz wersję i stronę producenta w Centrum sterowników.", "See the version and the maker's page in the driver centre."), ("page", "drivers"))],
            "guide": ("gpu", "gpu.driver"), "ask": t("Czy mam aktualny sterownik karty graficznej?", "Is my graphics driver up to date?")}


def _i_gpu_hot(d, t, lang, hw, off):
    hot = d.get("gpu_temp_max") or 0
    return {
        "title": t("Karta graficzna mocno się grzeje", "The graphics card gets hot"),
        "what": t(f"W grach dochodzi do {hot:.0f}°C. Karta sama się chroni i zwalnia, gdy zbliża się do swojej granicy.",
                  f"It reaches {hot:.0f}°C in games. The card protects itself and slows down near its limit."),
        "why": [t("Najczęściej kurz w radiatorze, obudowa bez przewiewu albo brak limitu klatek.",
                  "Mostly dust in the cooler, a case without airflow, or no frame limit.")],
        "todo": [(t("Włącz limit klatek równy odświeżaniu ekranu. To darmowe i działa od razu.",
                    "Set a frame limit equal to the refresh rate. Free, and it works at once."), ("guide", "gpu")),
                 (t("Wyczyść wentylatory i filtry z kurzu przy wyłączonym komputerze.", "Clean the dust off the fans and filters with the PC off."), None),
                 (t("Porównaj temperatury z ostatnich gier.", "Compare the temperatures of your last games."), ("page", "games"))],
        "guide": ("gpu", "gpu.heat"), "ask": t("Jak obniżyć temperaturę karty?", "How do I lower the graphics card temperature?")}


def _i_cpu_limited(d, t, lang, hw, off):
    lim = d.get("limit_pct") or 0
    return {
        "title": t("Procesor jest przyhamowany", "The processor is held back"),
        "what": t(f"W chwili sprawdzania pracował z {lim:.0f}% swojej mocy.", f"When it was checked it ran at {lim:.0f}% of its power."),
        "why": [t("Zwykle temperatura albo limit mocy ustawiony przez płytę. W laptopie także praca na baterii.",
                  "Usually the temperature, or a power limit set by the board. On a laptop also running on battery.")],
        "todo": [(t("Sprawdź tryb zasilania: najlepszy na co dzień jest zrównoważony.", "Check the power mode: balanced is best for every day."), ("win", "ms-settings:powersleep")),
                 (t("Zobacz, co teraz obciąża procesor.", "See what loads the processor now."), ("page", "process")),
                 (t("Przejdź poradnik procesora: chłodzenie i limity krok po kroku.", "Go through the processor guide: cooling and limits step by step."), ("guide", "cpu"))],
        "guide": ("cpu", "cpu.throttle"), "ask": t("Czy mój procesor zwalnia przez temperaturę?", "Is my processor slowing down because of heat?")}


# ── the Windows log ───────────────────────────────────────────────────────────
_WHO = {"memory": ("Błąd zgłosiła pamięć. Przy włączonym XMP/EXPO to częsty powód niestabilności.",
                   "The memory reported it. With XMP/EXPO on that is a common cause of instability."),
        "cpu": ("Błąd zgłosił procesor. Najczęściej winne jest podkręcanie, zbyt niskie napięcie albo temperatura.",
                "The processor reported it. Overclocking, too low a voltage or heat is the usual cause."),
        "pcie": ("Błąd był na złączu PCI Express, czyli na drodze do karty graficznej, dysku NVMe albo sieci.",
                 "The error was on PCI Express, the path to the graphics card, an NVMe drive or the network."),
        "board": ("Zapisała go płyta główna i nie podała, która część zawiniła.",
                  "The mainboard recorded it and did not say which part was to blame.")}


def _i_hw_errors(d, t, lang, hw, off):
    n_w, n_b = int(d.get("whea") or 0), int(d.get("bsod") or 0)
    times = [e["ts"] for e in d.get("events") or [] if e["kind"] == "whea"]
    x = _detail(max(times), hw) if times else None
    one, why = n_w + n_b == 1, []
    what = t(f"W 30 dni Windows zapisał błędów sprzętu: {n_w}, niebieskich ekranów: {n_b}.",
             f"In 30 days Windows recorded hardware errors: {n_w}, blue screens: {n_b}.")
    after_off = x and any(-60 <= x["ts"] - b <= 900 for b in off or [])
    if one and after_off:
        what = t("To jeden wpis, zapisany przy starcie zaraz po nagłym wyłączeniu komputera.",
                 "It is one record, made at the start right after the PC had gone out suddenly.")
        why.append(t("Najpewniej nie jest to osobna usterka, tylko ślad po tamtym wyłączeniu: zaniku prądu, zawieszeniu albo przycisku zasilania.",
                     "Most likely it is not a separate fault but the trace of that shutdown: a power cut, a freeze or the power button."))
    if x and x["area"]:
        why.append(t(*_WHO[x["area"]]))
    if x and not x["fatal"]:
        why.append(t("Sprzęt naprawił go od razu, komputer działał dalej.", "The hardware corrected it at once and the PC went on."))
    if n_b:
        why.append(t("Niebieski ekran najczęściej powoduje sterownik, rzadziej pamięć albo dysk. Kod z niego mówi, gdzie szukać.",
                     "A blue screen is mostly caused by a driver, less often by memory or a drive. Its code says where to look."))
    why.append(t("Jeden wpis, który się nie powtarza, rzadko oznacza usterkę. Kilka w miesiącu to powód, żeby szukać przyczyny.",
                 "One record that does not return is seldom a fault. Several a month are a reason to look for the cause."))
    todo = [(t("Zobacz, co działo się wtedy z komputerem i co zmieniło się w tygodniu przed.",
               "See what the PC was doing then and what changed in the week before."), ("window", "shutdowns"))]
    if not one:
        todo += [(t("Wyłącz podkręcanie i XMP/EXPO na kilka dni. Jeśli błędy znikną, masz przyczynę.",
                    "Switch off overclocking and XMP/EXPO for a few days. If the errors stop, you have the cause."), None),
                 (t("Sprawdź pamięć testem Windows. Komputer uruchomi się ponownie, więc najpierw zapisz pracę.",
                    "Test the memory with the Windows tool. The PC will restart, so save your work first."), ("win", "mdsched.exe"))]
    todo += [(t("Sprawdź, czy są nowsze sterowniki i BIOS od producenta.", "See whether the maker has newer drivers and a newer BIOS."), ("page", "drivers")),
             (t("Jeśli się powtórzy, skopiuj gotowy raport i pokaż go na forum.", "If it comes back, copy the ready report and show it on a forum."), ("window", "forum"))]
    return {"title": t("Błąd sprzętu w dzienniku Windows", "A hardware error in the Windows log") if one else
            t("Błędy sprzętu w dzienniku Windows", "Hardware errors in the Windows log"),
            "what": what, "why": why, "todo": todo, "events": _events(d, ("whea", "bsod"), lang, hw),
            "ask": t("Czy mój komputer jest stabilny?", "Is my PC stable?")}


def _i_restarts(d, t, lang, hw, off):
    n, c = int(d.get("restart") or 0), int(d.get("closing") or 0)
    what = t(f"Starty bez czystego zamknięcia w 30 dni: {n}.", f"Starts without a clean shutdown in 30 days: {n}.")
    if c:
        what += t(f" Kolejnych {c} nie liczę: prąd zniknął, gdy Windows już się zamykał.",
                  f" Another {c} are left out: the power went while Windows was already closing.")
    return {
        "title": t("Nagłe wyłączenia", "Sudden shutdowns"), "what": what,
        "why": [t("Zanik prądu, wyłączona listwa, przytrzymany przycisk zasilania, zawieszenie albo zasilacz, który nie nadąża.",
                  "A power cut, a switched off strip, a held power button, a freeze, or a power supply that cannot keep up.")],
        "todo": [(t("Zobacz każde wyłączenie osobno: co działo się przed nim i co zmieniło się w tygodniu.",
                    "See each shutdown on its own: what went on before it and what changed that week."), ("window", "shutdowns")),
                 (t("Podłącz komputer wprost do gniazdka, bez listwy, i obserwuj kilka dni.",
                    "Plug the PC straight into the wall, without a strip, and watch for a few days."), None),
                 (t("Jeśli gaśnie tylko w grach, sprawdź temperatury i zasilacz.", "If it only goes out in games, check the temperatures and the power supply."), ("page", "games"))],
        "events": _events(d, ("restart",), lang),
        "ask": t("Dlaczego komputer się wyłączył?", "Why did my PC turn off?")}


def _i_no_errors(d, t, lang, hw, off):
    c = int(d.get("closing") or 0)
    why = [t("Program czyta dziennik, niczego w nim nie zmienia.", "The program reads the log and changes nothing in it.")]
    if c:
        why.insert(0, t(f"Nie liczę zaników prądu w trakcie zamykania Windows ({c}). To nie usterka.",
                        f"Power cuts while Windows was closing are left out ({c}). Not a fault."))
    return {
        "title": t("Dziennik Windows bez błędów", "A Windows log without errors"),
        "what": t("Przez 30 dni Windows nie zapisał błędów sprzętu, niebieskich ekranów ani serii nagłych wyłączeń."
                  + (" Było jedno nagłe wyłączenie: pojedyncze to jeszcze nie usterka." if int(d.get("restart") or 0) == 1 else ""),
                  "For 30 days Windows recorded no hardware errors, blue screens or series of sudden shutdowns."
                  + (" There was one sudden shutdown: a single one is not a fault yet." if int(d.get("restart") or 0) == 1 else "")),
        "why": why, "todo": [(t("Nic nie trzeba robić.", "Nothing to do."), None)],
        "ask": t("Czy mój komputer jest stabilny?", "Is my PC stable?")}


# ── programs ──────────────────────────────────────────────────────────────────
def _i_process_up(d, t, lang, hw, off):
    cpu = d.get("comp") == "cpu"
    unit, part = ("%", t("procesora", "of the processor")) if cpu else (" MB", t("pamięci", "of memory"))
    now, usual, name = d.get("now") or 0, d.get("usual") or 0, d.get("name")
    return {
        "title": t(f"{name} bierze więcej niż zwykle", f"{name} uses more than usual"),
        "what": t(f"W ostatniej dobie średnio {now:.0f}{unit} {part}, a w 6 dni przed nią {usual:.0f}{unit}.",
                  f"In the last day {now:.0f}{unit} {part} on average, in the 6 days before it {usual:.0f}{unit}."),
        "why": [t("Często zwyczajny powód: więcej otwartych kart, dłuższa praca, aktualizacja programu.",
                  "Often an ordinary reason: more open tabs, longer work, an update of the program."),
                t("Jeśli rośnie z dnia na dzień przy tym samym użyciu, program może nie oddawać pamięci.",
                  "If it grows day by day with the same use, the program may not be giving memory back.")],
        "todo": [(t("Zobacz go w Centrum procesów: co to jest i ile bierze teraz.", "See it in the Process Center: what it is and how much it takes now."), ("page", "process")),
                 (t("Zamknij go i otwórz ponownie. Jeśli to pomaga za każdym razem, poszukaj aktualizacji.",
                    "Close it and open it again. If that helps every time, look for an update."), None)],
        "guide": ("cpu", "cpu.unknown") if cpu else ("ram", "ram.leak"),
        "ask": t(f"Co to jest {name}?", f"What is {name}?")}


def _i_usage_up(d, t, lang, hw, off):
    c = str(d.get("comp") or "").upper()
    a, b = d.get("recent_avg") or 0, d.get("usual_avg") or 0
    return {
        "title": t(f"{c} pracuje ciężej niż zwykle", f"{c} works harder than usual"),
        "what": t(f"Ostatnie 2 dni średnio {a:.0f}%, wcześniej {b:.0f}%.", f"{a:.0f}% on average over 2 days, {b:.0f}% before."),
        "why": [t("Nowa gra, inna praca albo program, który doszedł niedawno.", "A new game, different work, or a program that arrived lately.")],
        "todo": [(t("Zobacz, co teraz bierze najwięcej.", "See what takes the most now."), ("page", "process"))],
        "guide": ({"RAM": "ram", "GPU": "gpu"}.get(c, "cpu"), None),
        "ask": t("Czy komputer działa gorzej niż zwykle?", "Is my PC working worse than usual?")}


def _i_startup_heavy(d, t, lang, hw, off):
    return {
        "title": t("Ciężkie programy w autostarcie", "Heavy programs at startup"),
        "what": t(f"Programów ruszających z Windows: {d.get('total') or 0}, z tego ciężkich: {d.get('n') or 0}.",
                  f"Programs starting with Windows: {d.get('total') or 0}, heavy ones: {d.get('n') or 0}."),
        "why": [t("Instalatory lubią dopisać program do startu. Zostaje on wtedy w tle i zajmuje pamięć, choć go nie otwierasz.",
                  "Installers like to add a program to startup. It then stays in the background and takes memory although you never open it.")],
        "todo": [(t("Przejrzyj listę i wyłącz to, czego nie potrzebujesz od razu. Zmianę możesz cofnąć.",
                    "Go through the list and switch off what you do not need at once. The change can be undone."), ("page", "startup")),
                 (t("Zostaw antywirusa oraz sterowniki dźwięku i grafiki.", "Leave the antivirus and the sound and graphics drivers."), None)],
        "guide": ("ram", "ram.startup"), "ask": t("Co mogę wyłączyć z autostartu?", "What can I turn off at startup?")}


def _i_old_sensor_driver(d, t, lang, hw, off):
    from ui.components.fan_rpm_guide import old_text, update_steps
    k = "en" if lang == "en" else "pl"
    return {
        "title": t("Stary sterownik czujników", "An old sensor driver"), "what": old_text(d, k),
        "why": [t("Przez taką lukę złośliwy program może dostać się do jądra Windows. Dlatego Windows i antywirusy potrafią ten sterownik blokować.",
                  "Through a hole like that a malicious program can reach the Windows kernel. That is why Windows and antivirus programs may block this driver.")],
        "todo": [(s, None) for s in update_steps(k)], "guide": ("cpu", "cpu.fans"),
        "ask": t("Jak odczytać obroty wentylatorów?", "How do I read the fan speeds?")}


# ── a step of a guide that this PC does not have yet ──────────────────────────
def _i_guide_step(d, t, lang, hw, off):
    from core.guides import guide_of, load
    sid, k = d["step"], "en" if lang == "en" else "pl"
    g = guide_of(sid)
    st = next((s for s in (load().get(g) or {}).get("steps", []) if s["id"] == sid), None)
    if st is None:
        return {"title": d.get(k) or sid, "what": d.get(k) or ""}
    return {"title": st["title"][k], "what": d.get(k) or "", "why": [st["more"][k]] if st.get("more") else [],
            "todo": [(st["text"][k], ("win", st["open"]) if st.get("open") else ("guide", g))], "guide": (g, sid),
            "ask": st["title"][k] + ": " + t("jak to zrobić?", "how do I do it?")}
