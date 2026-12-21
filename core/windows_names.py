"""core.windows_names - the names Windows throws at people (2026-12-13).

"What is SysMain", "can I delete windows.old", "IRQL_NOT_LESS_OR_EQUAL": the
answers do not change from PC to PC, so they are written down here once, and
hck_gpt/responses/r_windows.py adds what is true on this PC (is the service
running, how big is the file, what the Windows log says).

Each entry: kind (service, file, stop), what it is, and what to do about it.
A file that must not be touched says so first.
"""
from __future__ import annotations

import os
import re

_SVC = "service"
_FILE = "file"
_STOP = "stop"

# name, kind, words (on folded text), pl (what, do), en (what, do), extra
_N = [
    # services -----------------------------------------------------------------
    ("SysMain", _SVC, r"sys ?main|super ?fetch",
     ("SysMain (dawniej Superfetch) trzyma w pamięci programy, których często używasz, żeby szybciej się otwierały.",
      "Zostaw włączony. Wyłączenie ma sens tylko wtedy, gdy zajmuje dysk talerzowy na 100%; na SSD nie zyskasz nic, co da się zauważyć."),
     ("SysMain (formerly Superfetch) keeps programs you often use in memory so they open faster.",
      "Leave it on. Turning it off makes sense only when it holds a hard drive at 100%; on an SSD the gain is not noticeable."),
     "SysMain"),
    ("DiagTrack", _SVC, r"diag ?track|telemetri\w* (w |od )?(windows\w*|microsoft\w*)|windows telemetry|connected user experiences|polaczonego uzytkownika",
     ("DiagTrack wysyła do Microsoftu dane diagnostyczne o używaniu Windows (telemetria).",
      "Można wyłączyć: gry, programy i aktualizacje działają dalej."),
     ("DiagTrack sends Microsoft diagnostic data about how Windows is used (telemetry).",
      "It can be turned off: games, programs and updates keep working."), "DiagTrack"),
    ("Print Spooler", _SVC, r"(print )?spool\w*|buf\w* wydruku|spoolsv",
     ("Bufor wydruku (Spooler) ustawia wydruki w kolejce i rozmawia z drukarką.",
      "Nie masz drukarki: można wyłączyć. Zniknie wtedy też „Drukuj do PDF”. Masz drukarkę: zostaw."),
     ("The Print Spooler queues print jobs and talks to the printer.",
      "No printer: it can be turned off, but \"Print to PDF\" goes with it. With a printer: leave it."), "Spooler"),
    ("Windows Search", _SVC, r"\bw ?search\b|searchindexer|(uslug\w*|service) (windows )?(search|wyszukiw\w*)|indeksowani\w* (windows|plikow|dysku)|search index\w*",
     ("Windows Search buduje spis plików, żeby wyszukiwanie w Start i Eksploratorze było szybkie.",
      "Zostaw, jeśli szukasz plików. Duże obciążenie po instalacji albo dużej zmianie plików mija samo po kilku godzinach."),
     ("Windows Search builds an index of files so searching in Start and Explorer is fast.",
      "Leave it if you search for files. High load after an install or many file changes passes by itself within hours."), "WSearch"),
    ("Windows Error Reporting", _SVC, r"\bwer ?svc\b|raportowani\w* bledow|error reporting",
     ("Zbiera raporty o programach, które się zawiesiły, i wysyła je do Microsoftu.",
      "Można wyłączyć. Stracisz tylko propozycje rozwiązań po awarii programu."),
     ("Collects reports about programs that crashed and sends them to Microsoft.",
      "It can be turned off. Only the suggested solutions after a crash go away."), "WerSvc"),
    ("Maps Broker", _SVC, r"maps ?broker|pobranych map",
     ("Pobiera mapy offline dla aplikacji Mapy.", "Można wyłączyć, jeśli nie używasz map offline."),
     ("Downloads offline maps for the Maps app.", "It can be turned off if you do not use offline maps."), "MapsBroker"),
    ("BITS", _SVC, r"\bbits\b.{0,20}(uslug|service|co to|what)|(uslug\w*|service|co to|what is) (jest )?bits\b|inteligentn\w* transfer|background intelligent",
     ("BITS pobiera w tle aktualizacje Windows i pliki innych programów, gdy łącze jest wolne.", "Zostaw: bez niego aktualizacje Windows przestają się pobierać."),
     ("BITS downloads Windows updates and other programs' files when the line is idle.", "Leave it: without it Windows updates stop downloading."), "BITS"),
    ("Windows Update", _SVC, r"\bwuauserv\b",
     ("wuauserv to usługa Windows Update.", "Zostaw: przez nią przychodzą poprawki bezpieczeństwa."),
     ("wuauserv is the Windows Update service.", "Leave it: security fixes come through it."), "wuauserv"),
    ("Memory Compression", "process", r"memory compression|kompresj\w* pamieci|skompresowan\w* pamiec",
     ("Memory Compression to część Windows: ściska w RAM to, czego programy dawno nie używały, zamiast odkładać to na dysk.",
      "Zostaw. Duża wartość znaczy, że RAM jest prawie pełny, a to pomaga temu właśnie zaradzić."),
     ("Memory Compression is part of Windows: it squeezes what programs have not used for a while inside RAM instead of writing it to the disk.",
      "Leave it. A big number means RAM is nearly full, and this is what softens it."), ""),
    # files and folders ----------------------------------------------------------
    ("Windows.old", _FILE, r"windows ?old",
     ("Windows.old to poprzednia wersja Windows, zostawiona po dużej aktualizacji, żeby można było do niej wrócić.",
      "Można usunąć, gdy nowa wersja działa dobrze; potem nie da się już do starej wrócić. Windows sam kasuje ten folder po ok. 10 dniach. Nie usuwaj go ręcznie: Ustawienia > System > Pamięć > Pliki tymczasowe > „Poprzednie instalacje systemu Windows”."),
     ("Windows.old is the previous version of Windows, kept after a big update so you can go back.",
      "It can go once the new version works well; after that there is no way back to the old one. Windows removes it by itself after about 10 days. Do not delete it by hand: Settings > System > Storage > Temporary files > \"Previous Windows installation(s)\"."),
     r"Windows.old"),
    ("hiberfil.sys", _FILE, r"hiber ?fil\w*",
     ("hiberfil.sys to miejsce, w którym Windows zapisuje pamięć RAM przy hibernacji i przy szybkim uruchamianiu. Dlatego rośnie razem z ilością RAM.",
      "Ręcznie go nie skasujesz. Zniknie po wyłączeniu hibernacji poleceniem powercfg /hibernate off (jako administrator), ale razem z nim hibernacja i szybkie uruchamianie. Powrót: powercfg /hibernate on."),
     ("hiberfil.sys is where Windows stores RAM for hibernation and for Fast Startup. That is why it grows with the amount of RAM.",
      "It cannot be deleted by hand. It goes away after turning hibernation off with powercfg /hibernate off (as administrator), and hibernation and Fast Startup go with it. Back: powercfg /hibernate on."),
     "hiberfil.sys"),
    ("swapfile.sys", _FILE, r"swapfile( sys)?",
     ("swapfile.sys to mały plik wymiany dla aplikacji ze Sklepu: Windows odkłada tam te, których chwilowo nie używasz.",
      "Zostaw. Windows sam pilnuje jego rozmiaru; duży plik wymiany dla reszty programów nazywa się pagefile.sys."),
     ("swapfile.sys is a small swap file for Store apps: Windows parks the ones you are not using there.",
      "Leave it. Windows manages its size; the big one for all other programs is pagefile.sys."), "swapfile.sys"),
    ("WinSxS", _FILE, r"win ?sxs",
     ("WinSxS to magazyn części Windows: z niego system się naprawia i włącza dodatkowe funkcje.",
      "Nigdy nie usuwaj go ręcznie, Windows może przestać startować. Eksplorator pokazuje go większym, niż jest, bo te same pliki liczy dwa razy. Bezpieczne sprzątanie (jako administrator): Dism /Online /Cleanup-Image /StartComponentCleanup"),
     ("WinSxS is the store of Windows' own parts: the system repairs itself from it and turns features on.",
      "Never delete it by hand, Windows may stop starting. Explorer shows it bigger than it is, because it counts the same files twice. The safe cleanup (as administrator): Dism /Online /Cleanup-Image /StartComponentCleanup"), r"Windows\WinSxS"),
    ("SoftwareDistribution", _FILE, r"software ?distribution",
     ("SoftwareDistribution to pobrane pliki Windows Update.",
      "Zawartość podfolderu Download można usunąć, Windows pobierze ją znowu, gdy będzie potrzebna. Robi to Oczyszczanie: [-> Cleanup]. Całego folderu nie kasuj."),
     ("SoftwareDistribution holds the files Windows Update downloaded.",
      "The contents of its Download subfolder can go, Windows fetches them again when needed. Cleanup does that: [-> Cleanup]. Do not delete the whole folder."), r"Windows\SoftwareDistribution"),
    ("Temp", _FILE, r"(folder\w*|katalog\w*|plik\w*|files?) \w{0,3} ?(temp|tmp)\b|(temp|tmp) (folder|files|katalog)|^temp$|%temp%|plik\w* tymczasow\w*|temporary files",
     ("Temp to pliki robocze programów. Wiele z nich zostaje po instalatorach i awariach.",
      "Można usuwać. Pliki właśnie używane Windows zablokuje i nic im się nie stanie. Oczyszczanie pokaże, ile zajmują, i pominie świeże: [-> Cleanup]."),
     ("Temp holds programs' working files. Many are left over from installers and crashes.",
      "It can be cleaned. Files in use are locked by Windows and stay safe. Cleanup shows how much there is and skips the fresh ones: [-> Cleanup]."), ""),
    ("Prefetch", _FILE, r"\bprefetch\b",
     ("Prefetch to małe notatki Windows o tym, co wczytać przy starcie programów.", "Zostaw. Zajmuje kilkanaście MB, a po usunięciu programy przez jakiś czas otwierają się wolniej."),
     ("Prefetch holds Windows' small notes on what to load when programs start.", "Leave it. It takes a few MB, and after deleting it programs open slower for a while."), ""),
    (r"Windows\Installer", _FILE, r"windows installer (folder|katalog)|(folder|katalog)\w* (windows )?installer",
     ("To kopie instalatorów potrzebne do aktualizacji i odinstalowania programów.", "Nie usuwaj: programów nie da się potem odinstalować ani naprawić."),
     ("These are copies of installers needed to update and uninstall programs.", "Do not delete it: programs can no longer be uninstalled or repaired."), r"Windows\Installer"),
    ("System Volume Information", _FILE, r"system volume information",
     ("To punkty przywracania systemu.", "Nie usuwaj ręcznie. Ilość miejsca ustawisz w: Utwórz punkt przywracania > Konfiguruj."),
     ("These are system restore points.", "Do not delete it by hand. Set the space it may use in: Create a restore point > Configure."), ""),
    ("MEMORY.DMP", _FILE, r"memory ?dmp|minidump\w*|zrzut\w* pamieci",
     ("To zapis pamięci z chwili niebieskiego ekranu, do szukania przyczyny.", "Można usunąć, jeśli nie badasz awarii."),
     ("This is the memory saved at a blue screen, for finding the cause.", "It can go if you are not looking into a crash."), r"Windows\MEMORY.DMP"),
    # stop codes -----------------------------------------------------------------
    ("IRQL_NOT_LESS_OR_EQUAL", _STOP, r"irql",
     ("Sterownik sięgnął do pamięci, do której nie powinien.", "Najczęściej winny jest świeżo zmieniony sterownik (sieć, dźwięk, grafika) albo niestabilny RAM. Cofnij ostatni sterownik, a przy włączonym XMP/EXPO sprawdź bez niego."),
     ("A driver reached into memory it should not touch.", "Usually a recently changed driver (network, audio, graphics) or unstable RAM. Roll back the last driver, and with XMP/EXPO on, try without it."), ""),
    ("WHEA_UNCORRECTABLE_ERROR", _STOP, r"\bwhea\w*",
     ("Sprzęt sam zgłosił błąd, którego nie dało się naprawić (procesor, pamięć, magistrala).", "Zacznij od ustawień fabrycznych: bez podkręcania, undervoltu i XMP/EXPO. Potem temperatury pod obciążeniem, aktualny BIOS i zasilacz. Wpisy WHEA-Logger 17 i 19 w dzienniku to błędy już naprawione w locie: pojedyncze nie są groźne."),
     ("The hardware itself reported an error it could not correct (processor, memory, bus).", "Start from factory settings: no overclock, undervolt or XMP/EXPO. Then temperatures under load, a current BIOS and the power supply. WHEA-Logger 17 and 19 in the log are errors already corrected: single ones are harmless."), ""),
    ("CRITICAL_PROCESS_DIED", _STOP, r"critical process died",
     ("Przestał działać proces, bez którego Windows nie może pracować.", "Sprawdź pliki systemu (jako administrator): sfc /scannow, potem Dism /Online /Cleanup-Image /RestoreHealth. Sprawdź też zdrowie dysku: napisz „zdrowie dysku”."),
     ("A process Windows cannot run without stopped.", "Check the system files (as administrator): sfc /scannow, then Dism /Online /Cleanup-Image /RestoreHealth. Check the drive too: type \"disk health\"."), ""),
    ("DPC_WATCHDOG_VIOLATION", _STOP, r"dpc watchdog",
     ("Sterownik zbyt długo nie oddawał procesora i Windows przerwał pracę.", "Najczęściej: sterownik dysku albo stary firmware SSD, sterownik karty graficznej lub sieci. Zaktualizuj je, odłącz też nowe urządzenia USB."),
     ("A driver held the processor for too long and Windows stopped.", "Usually the storage driver or old SSD firmware, the graphics or network driver. Update them, and unplug new USB devices."), ""),
    ("MEMORY_MANAGEMENT", _STOP, r"memory management (error|bsod|blue)|(blad|error|bsod|kod|code) memory management|^memory management$",
     ("Windows znalazł niespójność w pamięci.", "Sprawdź RAM: uruchom mdsched.exe (Diagnostyka pamięci systemu Windows), potem test bez XMP/EXPO i po jednej kości."),
     ("Windows found inconsistent memory.", "Check the RAM: run mdsched.exe (Windows Memory Diagnostic), then test without XMP/EXPO and one stick at a time."), ""),
    ("PAGE_FAULT_IN_NONPAGED_AREA", _STOP, r"page fault in",
     ("Coś sięgnęło do pamięci, której tam nie było.", "RAM albo sterownik (często antywirusa lub karty). Sprawdź pamięć przez mdsched.exe i cofnij ostatnie sterowniki."),
     ("Something asked for memory that was not there.", "RAM or a driver (often an antivirus or graphics one). Check memory with mdsched.exe and roll back recent drivers."), ""),
    ("SYSTEM_SERVICE_EXCEPTION", _STOP, r"system service exception",
     ("Błąd w sterowniku podczas pracy systemu.", "Najczęściej karta graficzna: czysta instalacja sterownika od producenta karty."),
     ("An error in a driver while the system was working.", "Usually graphics: a clean install of the driver from the card's maker."), ""),
    ("VIDEO_TDR_FAILURE", _STOP, r"video tdr|nvlddmkm|amdkmdag",
     ("Karta graficzna przestała odpowiadać i sterownik się nie podniósł.", "Czysta instalacja sterownika, cofnięcie podkręcenia karty, temperatura karty i wtyczki zasilania."),
     ("The graphics card stopped answering and its driver did not recover.", "A clean driver install, undoing a GPU overclock, the card's temperature and its power plugs."), ""),
    ("KERNEL_SECURITY_CHECK_FAILURE", _STOP, r"kernel security check",
     ("Windows wykrył uszkodzone dane w jądrze systemu.", "Sterowniki, RAM (mdsched.exe) i pliki systemu (sfc /scannow)."),
     ("Windows found damaged data in its kernel.", "Drivers, RAM (mdsched.exe) and system files (sfc /scannow)."), ""),
    ("SYSTEM_THREAD_EXCEPTION_NOT_HANDLED", _STOP, r"system thread exception",
     ("Sterownik zgłosił błąd, którego nikt nie obsłużył.", "Nazwa pliku .sys na niebieskim ekranie mówi, który. Najczęściej grafika; pomaga tryb awaryjny i cofnięcie sterownika."),
     ("A driver raised an error nobody handled.", "The .sys file name on the blue screen tells which one. Usually graphics; safe mode and rolling the driver back help."), ""),
    ("KMODE_EXCEPTION_NOT_HANDLED", _STOP, r"kmode exception",
     ("Program w jądrze systemu (zwykle sterownik) zgłosił nieobsłużony błąd.", "Cofnij ostatnio instalowany sterownik i sprawdź RAM."),
     ("Code in the kernel (usually a driver) raised an unhandled error.", "Roll back the last installed driver and check the RAM."), ""),
    ("INACCESSIBLE_BOOT_DEVICE", _STOP, r"inaccessible boot",
     ("Windows nie widzi dysku, z którego startuje.", "Sprawdź w BIOS-ie, czy dysk jest widoczny i czy nie zmienił się tryb kontrolera (AHCI/RAID/VMD). Potem naprawa systemu podczas uruchamiania."),
     ("Windows cannot reach the drive it starts from.", "Check in the BIOS that the drive is there and the controller mode did not change (AHCI/RAID/VMD). Then Startup Repair."), ""),
    ("CLOCK_WATCHDOG_TIMEOUT", _STOP, r"clock watchdog",
     ("Jeden z rdzeni procesora przestał odpowiadać.", "Ustawienia fabryczne w BIOS-ie (bez podkręcania i undervoltu), aktualny BIOS, temperatura procesora."),
     ("One of the processor's cores stopped answering.", "Factory BIOS settings (no overclock or undervolt), a current BIOS, the CPU temperature."), ""),
]
NAMES = [{"name": n, "kind": k, "rx": re.compile(rx), "pl": pl, "en": en, "at": at} for n, k, rx, pl, en, at in _N]
WORDS = re.compile("|".join(f"(?:{rx})" for _n, _k, rx, *_ in _N))


def find(folded: str) -> dict | None:
    for e in NAMES:
        if e["rx"].search(folded or ""):
            return e
    return None


def service_state(name: str) -> str:
    """running / stopped / disabled / missing"""
    try:
        import psutil
        s = psutil.win_service_get(name)
        if s.start_type() == "disabled":
            return "disabled"
        return "running" if s.status() == "running" else "stopped"
    except Exception:
        return "missing"


def file_size(rel: str):
    """Bytes of a file in the root of the system drive (the directory listing
    knows it even for files nobody may open), -1 for a folder, None = absent."""
    root = os.environ.get("SystemDrive", "C:") + "\\"
    full = os.path.join(root, rel)
    try:
        with os.scandir(os.path.dirname(full)) as it:
            for e in it:
                if e.name.lower() == os.path.basename(full).lower():
                    return -1 if e.is_dir(follow_symlinks=False) else e.stat(follow_symlinks=False).st_size
    except OSError:
        pass
    return None
