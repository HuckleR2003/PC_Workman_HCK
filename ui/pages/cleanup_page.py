"""ui.pages.cleanup_page - Cleanup (2026-11-20).

My PC's "Cleanup" button had no page behind it. Two columns, like the
cleaners people know:
  * left: what to clean, in groups (Windows, Browsers, Apps, Your files),
    a box per item and per group; the choice is remembered, except for the
    user's own files and the Recycle Bin, which always start unticked;
  * right: what the scan found, biggest first, with a bar and the files one
    click away; below it, tips from hck_GPT that follow from this scan.
core/cleanup.py has the rules (which folders, what is skipped, what goes to
the Recycle Bin). Nothing is removed before a confirmation with the amount.
"""
from __future__ import annotations

import threading
import time
import tkinter as tk
from tkinter import messagebox

from utils.fonts import UI as _BODY, HDR as _HDR, MONO as _MONO
from utils.win_tools import win_tool

BG = "#0a0e14"
PANEL = "#0f141c"
PANEL2 = "#131a24"
LINE = "#1f2937"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"
DIM = "#64748b"
GREEN = "#34d399"
AMBER = "#fbbf24"
VIOLET = "#a78bfa"
BAR_BG = "#1b2330"

LEFT_W = 300

_TX = {
    "title": {"pl": "Oczyszczanie", "en": "Cleanup"},
    "sub": {"pl": "Pliki tymczasowe i pamięć podręczną Windows i programy odtwarzają same. Twoje pliki idą najwyżej do Kosza.",
            "en": "Windows and the programs rebuild their temporary files and caches. Your own files go to the Recycle Bin at most."},
    "clean": {"pl": "Wyczyść zaznaczone", "en": "Clean the selected"},
    "opt": {"pl": "Centrum optymalizacji", "en": "Optimization Center"},
    "rescan": {"pl": "Skanuj ponownie", "en": "Scan again"},
    "scanning": {"pl": "Skanuję foldery…", "en": "Scanning the folders…"},
    "wait": {"pl": "Chwila, sprawdzam, co da się bezpiecznie usunąć…",
             "en": "One moment, checking what can be removed safely…"},
    "wait_n": {"pl": "{d} z {n} miejsc", "en": "{d} of {n} places"},
    "what": {"pl": "CO WYCZYŚCIĆ", "en": "WHAT TO CLEAN"},
    "found": {"pl": "WYNIK ANALIZY", "en": "WHAT THE SCAN FOUND"},
    "can": {"pl": "MOŻESZ ODZYSKAĆ", "en": "YOU CAN FREE"},
    "sel": {"pl": "ZAZNACZONE", "en": "SELECTED"},
    "sel_v": {"pl": "{n} pozycji", "en": "{n} items"},
    "last": {"pl": "OSTATNIE CZYSZCZENIE", "en": "LAST CLEANUP"},
    "last_v": {"pl": "{n} plików", "en": "{n} files"},
    "never": {"pl": "jeszcze nie było", "en": "none yet"},
    "show": {"pl": "Pokaż pliki", "en": "Show files"},
    "hide": {"pl": "Ukryj pliki", "en": "Hide files"},
    "files": {"pl": "{n} plików", "en": "{n} files"},
    "admin": {"pl": "Wymaga uruchomienia jako administrator.", "en": "Needs run as administrator."},
    "running": {"pl": "Pominięte, program jest otwarty: {b}.", "en": "Skipped, the program is open: {b}."},
    "nothing": {"pl": "Skan nie znalazł nic do usunięcia.", "en": "The scan found nothing to remove."},
    "quick": {"pl": "SZYBKIE AKCJE", "en": "QUICK ACTIONS"},
    "dns": {"pl": "Wyczyść pamięć DNS", "en": "Flush the DNS cache"},
    "dns_d": {"pl": "Pomaga, gdy strona nie chce się otworzyć po zmianie sieci. Nic nie usuwa z dysku.",
              "en": "Helps when a site will not open after a network change. Removes nothing from the disk."},
    "dns_ok": {"pl": "✓ Pamięć DNS wyczyszczona.", "en": "✓ DNS cache flushed."},
    "dns_err": {"pl": "Nie udało się wyczyścić pamięci DNS.", "en": "Could not flush the DNS cache."},
    "confirm_t": {"pl": "Wyczyścić?", "en": "Clean up?"},
    "confirm": {"pl": "Usunę {s} z: {c}.\n\nPliki tymczasowe i pamięć podręczna znikną na stałe (Windows i programy odtworzą je, gdy będą potrzebne).{bin}{dl}\n\nKontynuować?",
                "en": "I will remove {s} from: {c}.\n\nTemporary files and caches are deleted for good (Windows and the programs rebuild them when needed).{bin}{dl}\n\nContinue?"},
    "confirm_bin": {"pl": "\nOpróżnienia Kosza nie da się cofnąć.", "en": "\nEmptying the Recycle Bin cannot be undone."},
    "confirm_dl": {"pl": "\nDuże pliki z Pobranych trafią do Kosza.", "en": "\nBig files from Downloads go to the Recycle Bin."},
    "working": {"pl": "Czyszczę…", "en": "Cleaning…"},
    "done": {"pl": "✓ Zwolniono {s}: {n} plików. Pominięte (w użyciu albo zmienione od skanu): {k}.",
             "en": "✓ Freed {s}: {n} files. Skipped (in use or changed since the scan): {k}."},
    "stale": {"pl": "Skan był sprzed ponad pół godziny, więc nic nie skasowałem. Skanuję jeszcze raz.",
              "en": "The scan was over half an hour old, so nothing was deleted. Scanning again."},
    "tips": {"pl": "hck_GPT: CO JESZCZE PRZYSPIESZY KOMPUTER", "en": "hck_GPT: WHAT ELSE SPEEDS THE PC UP"},
    "ask": {"pl": "Zapytaj hck_GPT", "en": "Ask hck_GPT"},
    "ask_q": {"pl": "jak przyspieszyć komputer", "en": "how to speed up my pc"},
    # receipt
    "receipt": {"pl": "{d}: {a} → {b} wolnego", "en": "{d}: {a} → {b} free"},
    "done_rcpt": {"pl": "Wolne miejsce: {r}.", "en": "Free space: {r}."},
    "done_bin": {"pl": "Pliki przeniesione do Kosza zwolnią miejsce dopiero po jego opróżnieniu.",
                 "en": "Files moved to the Recycle Bin free the space only once it is emptied."},
    # Windows components (DISM)
    "comp": {"pl": "Wyczyść składniki Windows", "en": "Clean Windows components"},
    "comp_d": {"pl": "Stare wersje składników Windows (WinSxS), zastąpione przez nowsze aktualizacje. To samo robi „Oczyszczanie po aktualizacji” w Oczyszczaniu dysku. Trwa od minuty do kwadransa.",
               "en": "Old versions of Windows components (WinSxS), replaced by newer updates. Disk Cleanup calls it \"Windows Update Cleanup\". Takes from a minute to a quarter of an hour."},
    "comp_admin": {"pl": "Wymaga uruchomienia PC Workman jako administrator.",
                   "en": "Needs PC Workman run as administrator."},
    "comp_q": {"pl": "Windows usunie stare wersje swoich składników, zastąpione przez nowsze aktualizacje (DISM /StartComponentCleanup). Może to potrwać do kwadransa; komputer działa normalnie.\n\nKontynuować?",
               "en": "Windows will remove old versions of its components, replaced by newer updates (DISM /StartComponentCleanup). It may take up to a quarter of an hour; the PC works normally meanwhile.\n\nContinue?"},
    "comp_run": {"pl": "Windows czyści składniki… ({s} s)", "en": "Windows is cleaning its components… ({s} s)"},
    "comp_ok": {"pl": "✓ Składniki Windows wyczyszczone: zwolniono {s} w {t} s.",
                "en": "✓ Windows components cleaned: freed {s} in {t} s."},
    "comp_err": {"pl": "DISM zakończył się kodem {c}. Nic nie zostało zepsute; spróbuj po ponownym uruchomieniu komputera.",
                 "en": "DISM ended with code {c}. Nothing was broken; try again after a restart."},
    # Steam per game
    "per_game": {"pl": "Najwięcej: {g}", "en": "Most: {g}"},
    "non_steam": {"pl": "gra spoza Steama", "en": "non-Steam game"},
    # free space over time
    "hist": {"pl": "WOLNE MIEJSCE NA {d} W CZASIE", "en": "FREE SPACE ON {d} OVER TIME"},
    "r30": {"pl": "30 dni", "en": "30 days"},
    "r365": {"pl": "Rok", "en": "Year"},
    "rall": {"pl": "Wszystko", "en": "All"},
    "h_unknown": {"pl": "Zbieram dane: zapisuję wolne miejsce raz dziennie, trend pokażę po 5 dniach. Nic nie wychodzi z komputera.",
                  "en": "Collecting: I note the free space once a day and show a trend after 5 days. Nothing leaves the PC."},
    "h_shrinks": {"pl": "Od {n} dni ubywa średnio {s} dziennie. W tym tempie dysk zapełni się za około {f} dni.",
                  "en": "For {n} days about {s} a day has gone. At this pace the drive is full in about {f} days."},
    "h_steady": {"pl": "Od {n} dni wolne miejsce stoi w miejscu (zmiana poniżej 200 MB dziennie).",
                 "en": "For {n} days the free space has held steady (under 200 MB a day)."},
    "h_grows": {"pl": "Od {n} dni wolnego miejsca przybywa, średnio {s} dziennie.",
                "en": "For {n} days the free space has grown, about {s} a day."},
    "h_now": {"pl": "Teraz: {f} wolnego z {t}.", "en": "Now: {f} free of {t}."},
    "h_marks": {"pl": "Zielone kropki: czyszczenia.", "en": "Green dots: cleanups."},
    # what takes the space
    "du": {"pl": "CO ZAJMUJE MIEJSCE NA {d}", "en": "WHAT TAKES THE SPACE ON {d}"},
    "du_d": {"pl": "Przeszukam cały dysk i powiem, co to za foldery i czy wolno je ruszyć. Tylko czytam, niczego nie usuwam. Trwa około minuty.",
             "en": "I go through the whole drive and say what the folders are and whether they can go. Read only, nothing is deleted. Takes about a minute."},
    "du_go": {"pl": "Analizuj dysk {d}", "en": "Analyze drive {d}"},
    "du_again": {"pl": "Analizuj ponownie", "en": "Analyze again"},
    "programs": {"pl": "Nieużywane programy", "en": "Unused programs"},
    "dup": {"pl": "Duplikaty…", "en": "Duplicates…"},
    "du_run": {"pl": "Przeszukano {n} plików ({s})…", "en": "Went through {n} files ({s})…"},
    "du_cov": {"pl": "{dt}: {n} plików w {t} s. Policzone {s} z {u} zajętych; resztę trzymają foldery bez dostępu ({x}).",
               "en": "{dt}: {n} files in {t} s. Counted {s} of {u} used; the rest is in folders I cannot read ({x})."},
    "du_back": {"pl": "← Wyżej", "en": "← Up"},
    "du_open": {"pl": "Otwórz", "en": "Open"},
    "du_show": {"pl": "Pokaż w Eksploratorze", "en": "Show in Explorer"},
    "du_big": {"pl": "NAJWIĘKSZE PLIKI NA DYSKU", "en": "THE BIGGEST FILES ON THE DRIVE"},
    "du_unknown": {"pl": "Nie znam tego folderu. Otwórz go, żeby zobaczyć, co rośnie w środku.",
                   "en": "I do not know this folder. Open it to see what grows inside."},
    "k_system": {"pl": "ZOSTAW", "en": "LEAVE IT"},
    "k_tool": {"pl": "NARZĘDZIE WINDOWS", "en": "WINDOWS TOOL"},
    "k_cleanup": {"pl": "OCZYSZCZANIE", "en": "CLEANUP"},
    "k_app": {"pl": "PROGRAMY", "en": "PROGRAMS"},
    "k_yours": {"pl": "TWOJE PLIKI", "en": "YOUR FILES"},
    "trend_tip": {"pl": "Na dysku {d} ubywa średnio {s} dziennie od {n} dni. Analiza niżej pokaże, który folder rośnie.",
                  "en": "Drive {d} loses about {s} a day for {n} days. The analysis below shows which folder grows."},
}

_GROUP = {
    "windows": {"pl": "Windows", "en": "Windows"},
    "browsers": {"pl": "Przeglądarki", "en": "Browsers"},
    "games": {"pl": "Gry", "en": "Games"},
    "apps": {"pl": "Aplikacje", "en": "Apps"},
    "dev": {"pl": "Dla programistów", "en": "For developers"},
    "files": {"pl": "Twoje pliki", "en": "Your files"},
}

_KIND_COLOR = {"system": "#64748b", "tool": "#38bdf8", "cleanup": "#34d399", "app": "#fbbf24",
               "yours": "#a78bfa"}

# key: (name, one line of what it is)
_CAT = {
    "user_temp": ({"pl": "Pliki tymczasowe", "en": "Temporary files"},
                  {"pl": "Folder TEMP Twojego konta: resztki instalatorów i programów. Bez plików z ostatniej doby.",
                   "en": "Your account's TEMP folder: leftovers of installers and programs. Not the last day's files."}),
    "windows_temp": ({"pl": "Pliki tymczasowe Windows", "en": "Windows temporary files"},
                     {"pl": "Folder Windows\\Temp.", "en": "The Windows\\Temp folder."}),
    "thumb_cache": ({"pl": "Miniatury Eksploratora", "en": "Explorer thumbnails"},
                    {"pl": "Podglądy zdjęć i filmów w folderach. Eksplorator zrobi je od nowa; te w użyciu pominę.",
                     "en": "Previews of photos and videos in folders. Explorer makes them again; those in use are skipped."}),
    "error_reports": ({"pl": "Raporty błędów i zrzuty awarii", "en": "Error reports and crash dumps"},
                      {"pl": "Raporty, które Windows zebrał po awariach programów, i ich zrzuty pamięci.",
                       "en": "Reports Windows collected after programs crashed, and their memory dumps."}),
    "system_reports": ({"pl": "Raporty systemowe i minidumpy", "en": "System reports and minidumps"},
                       {"pl": "Raporty błędów całego systemu i zrzuty po niebieskich ekranach.",
                        "en": "System-wide error reports and dumps after blue screens."}),
    "shader_cache": ({"pl": "Pamięć podręczna shaderów", "en": "Shader cache"},
                     {"pl": "Skompilowane shadery NVIDIA, AMD i DirectX. Gra odbuduje je przy pierwszym starcie.",
                      "en": "Compiled NVIDIA, AMD and DirectX shaders. A game rebuilds them on its first start."}),
    "update_cache": ({"pl": "Pobrane aktualizacje Windows", "en": "Downloaded Windows updates"},
                     {"pl": "Pliki instalacyjne aktualizacji, które już są zainstalowane.",
                      "en": "Setup files of updates already installed."}),
    "delivery_opt": ({"pl": "Optymalizacja dostarczania", "en": "Delivery Optimization"},
                     {"pl": "Kopie aktualizacji, które Windows trzyma dla innych komputerów.",
                      "en": "Copies of updates Windows keeps to share with other PCs."}),
    "br_chrome": ({"pl": "Chrome", "en": "Chrome"},
                  {"pl": "Pamięć podręczna stron. Bez haseł, historii i ciasteczek.",
                   "en": "The page cache. No passwords, history or cookies."}),
    "br_edge": ({"pl": "Edge", "en": "Edge"},
                {"pl": "Pamięć podręczna stron. Bez haseł, historii i ciasteczek.",
                 "en": "The page cache. No passwords, history or cookies."}),
    "br_brave": ({"pl": "Brave", "en": "Brave"},
                 {"pl": "Pamięć podręczna stron. Bez haseł, historii i ciasteczek.",
                  "en": "The page cache. No passwords, history or cookies."}),
    "br_opera": ({"pl": "Opera", "en": "Opera"},
                 {"pl": "Pamięć podręczna stron. Bez haseł, historii i ciasteczek.",
                  "en": "The page cache. No passwords, history or cookies."}),
    "br_operagx": ({"pl": "Opera GX", "en": "Opera GX"},
                   {"pl": "Pamięć podręczna stron. Bez haseł, historii i ciasteczek.",
                    "en": "The page cache. No passwords, history or cookies."}),
    "br_firefox": ({"pl": "Firefox", "en": "Firefox"},
                   {"pl": "Pamięć podręczna stron. Bez haseł, historii i ciasteczek.",
                    "en": "The page cache. No passwords, history or cookies."}),
    "app_discord": ({"pl": "Discord", "en": "Discord"},
                    {"pl": "Obrazki, filmy i kod, które Discord trzyma, żeby nie pobierać ich drugi raz.",
                     "en": "Images, videos and code Discord keeps so it does not download them again."}),
    "app_steam": ({"pl": "Steam (przeglądarka sklepu)", "en": "Steam (store browser)"},
                  {"pl": "Pamięć podręczna stron sklepu i biblioteki. Gry i zapisy zostają.",
                   "en": "The cache of the store and library pages. Games and saves stay."}),
    "app_spotify": ({"pl": "Spotify", "en": "Spotify"},
                    {"pl": "Utwory odtworzone online. Pobrane do słuchania offline zostają.",
                     "en": "Songs streamed online. Those downloaded for offline stay."}),
    "driver_installers": ({"pl": "Instalatory sterowników karty", "en": "Graphics driver installers"},
                          {"pl": "Rozpakowane instalatory NVIDIA i AMD (C:\\NVIDIA, C:\\AMD). Zainstalowany sterownik ich nie używa.",
                           "en": "Unpacked NVIDIA and AMD installers (C:\\NVIDIA, C:\\AMD). The installed driver does not use them."}),
    "br_vivaldi": ({"pl": "Vivaldi", "en": "Vivaldi"},
                   {"pl": "Pamięć podręczna stron. Bez haseł, historii i ciasteczek.",
                    "en": "The page cache. No passwords, history or cookies."}),
    "steam_shaders": ({"pl": "Shadery gier Steam", "en": "Steam game shaders"},
                      {"pl": "Shadery zapisane przez Steam dla każdej gry. Gra zbuduje je albo pobierze przy następnym starcie.",
                       "en": "Shaders Steam keeps per game. The game builds or downloads them on its next start."}),
    "game_epic": ({"pl": "Epic Games Launcher", "en": "Epic Games Launcher"},
                  {"pl": "Pamięć stron sklepu w launcherze. Gry i zapisy zostają.",
                   "en": "The launcher's store page cache. Games and saves stay."}),
    "game_battlenet": ({"pl": "Battle.net", "en": "Battle.net"},
                       {"pl": "Pamięć podręczna aplikacji Battle.net. Gry i zapisy zostają.",
                        "en": "The Battle.net app cache. Games and saves stay."}),
    "dev_npm": ({"pl": "npm", "en": "npm"},
                {"pl": "Pobrane paczki npm. Projekt pobierze je znowu przy instalacji (potrzebny internet).",
                 "en": "Downloaded npm packages. A project downloads them again on install (needs internet)."}),
    "dev_pip": ({"pl": "pip", "en": "pip"},
                {"pl": "Pobrane paczki Pythona. pip pobierze je znowu, gdy będą potrzebne.",
                 "en": "Downloaded Python packages. pip downloads them again when needed."}),
    "dev_nuget": ({"pl": "NuGet", "en": "NuGet"},
                  {"pl": "Pamięć pobierania NuGet. Same paczki projektów zostają.",
                   "en": "NuGet's download cache. The projects' packages stay."}),
    "dev_gradle": ({"pl": "Gradle", "en": "Gradle"},
                   {"pl": "Pamięć Gradle: zależności i zbudowane skrypty. Następny build pobierze je znowu.",
                    "en": "Gradle's cache: dependencies and compiled scripts. The next build downloads them again."}),
    "big_downloads": ({"pl": "Duże pliki w Pobranych", "en": "Big files in Downloads"},
                      {"pl": "Ponad 100 MB i starsze niż 90 dni. Twoje pliki: nie zaznaczam ich sam, trafią do Kosza.",
                       "en": "Over 100 MB, older than 90 days. Your files: never ticked by me, they go to the Recycle Bin."}),
    "recycle_bin": ({"pl": "Kosz", "en": "Recycle Bin"},
                    {"pl": "Opróżnienia nie da się cofnąć, dlatego nie zaznaczam go sam.",
                     "en": "Emptying it cannot be undone, so I never tick it myself."}),
}

# never remembered as ticked: the user's own files and the permanent one
_ALWAYS_MANUAL = ("big_downloads", "recycle_bin")

_TIP = {
    "temp": {"pl": "Pliki tymczasowe zajmują {s}. To miejsce na dysku, nie szybkość: komputer nie przyspieszy od samego usunięcia, ale aktualizacje i instalatory przestaną się dusić.",
             "en": "Temporary files take {s}. That is disk space, not speed: the PC will not get faster from this alone, but updates and installers stop running short."},
    "disk": {"pl": "Na dysku {d} zostało {p}% wolnego. Poniżej około 10% Windows zwalnia przy aktualizacjach i pliku stronicowania, więc tu czyszczenie naprawdę pomaga.",
             "en": "Drive {d} has {p}% free. Below about 10% Windows slows down on updates and the page file, so here cleaning really helps."},
    "shader": {"pl": "Pamięć shaderów ({s}) czyść raczej po zmianie sterownika karty albo gdy gra ma błędy grafiki. Na co dzień przyspiesza ładowanie gier.",
               "en": "Clear the shader cache ({s}) after a graphics driver change or when a game shows glitches. Day to day it makes games load faster."},
    "running": {"pl": "Zamknij {b}, a przy następnym skanie wyczyszczę też ich pamięć podręczną.",
                "en": "Close {b} and the next scan will clear their cache too."},
    "admin": {"pl": "Część pozycji (raporty systemowe, pobrane aktualizacje) wymaga uruchomienia PC Workman jako administrator.",
              "en": "Some items (system reports, downloaded updates) need PC Workman run as administrator."},
    "startup": {"pl": "Największą różnicę przy starcie robi Autostart: programy, które ruszają z Windows, a których nie używasz.",
                "en": "The biggest difference at boot is Startup: programs that start with Windows that you do not use."},
    "services": {"pl": "Usługi pokażą, co działa w tle bez Twojej wiedzy; wyłączysz tylko to, co jest bezpieczne.",
                 "en": "Services show what runs in the background; you turn off only what is safe."},
    "opt": {"pl": "Centrum optymalizacji: plan zasilania, RAM Flush i reszta narzędzi w jednym miejscu.",
            "en": "Optimization Center: the power plan, RAM Flush and the other tools in one place."},
    "guide": {"pl": "Poradnik dysku: 7 kroków, część sprawdza za Ciebie program.",
              "en": "The disk guide: 7 steps, some of them checked for you."},
    "go_guide": {"pl": "Poradnik", "en": "Guide"},
    "go_startup": {"pl": "Autostart", "en": "Startup"},
    "go_services": {"pl": "Usługi", "en": "Services"},
    "go_opt": {"pl": "Otwórz", "en": "Open"},
}


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _tx(k, **kw):
    s = _TX[k][_lang()]
    return s.format(**kw) if kw else s


def _size(n):
    from core.cleanup import fmt_size
    return fmt_size(n, _lang())


def _name(key, lang):
    return _CAT.get(key, ({"pl": key, "en": key},))[0][lang]


def visible(c) -> bool:
    """Items whose folders do not exist on this PC are not shown at all."""
    return bool(c.folders) or c.key == "recycle_bin"


def _drive_free():
    try:
        import os
        import shutil
        d = (os.environ.get("SystemDrive") or "C:") + "\\"
        u = shutil.disk_usage(d)
        return d.rstrip("\\"), round(100 * u.free / u.total)
    except Exception:
        return None, None


def speed_tips(cats, lang="pl", drive=None, free_pct=None, trend=None):
    """[(text, (button text, action) or None)] from this scan; action is a
    page id. Pure: no Tk, the free space and the trend come in from the
    caller (trend = core.disk_history.trend() of the system drive)."""
    lang = "en" if lang == "en" else "pl"
    by = {c.key: c for c in cats}

    def t(k, **kw):
        return _TIP[k][lang].format(**kw) if kw else _TIP[k][lang]
    from core.cleanup import fmt_size
    out = []
    if free_pct is not None and free_pct < 15:
        out.append((t("disk", d=drive or "C:", p=free_pct), None))
    if trend and trend.get("per_day") is not None and trend["per_day"] < -1024 ** 3:
        out.append((_TX["trend_tip"][lang].format(d=drive or "C:", s=fmt_size(-trend["per_day"], lang),
                                                   n=trend.get("days", 0)), None))
    tmp = by.get("user_temp")
    if tmp and tmp.size >= 1024 ** 3:
        out.append((t("temp", s=fmt_size(tmp.size, lang)), None))
    sh = by.get("shader_cache")
    if sh and sh.size >= 500 * 1024 ** 2:
        out.append((t("shader", s=fmt_size(sh.size, lang)), None))
    running = sorted({_name(c.key, lang) for c in cats
                      if c.note.startswith("running:") and visible(c)})
    if running:
        out.append((t("running", b=", ".join(running)), None))
    if any(c.note == "admin" and visible(c) for c in cats):
        out.append((t("admin"), None))
    out.append((t("guide"), (t("go_guide"), "step_guides")))
    out.append((t("startup"), (t("go_startup"), "startup_manager")))
    out.append((t("services"), (t("go_services"), "services_manager")))
    out.append((t("opt"), (t("go_opt"), "optimization")))
    return out


class _Shared:
    """Plain data for the worker threads (no Tk objects)."""
    def __init__(self):
        self.cats = None
        self.result = None
        self.dns = None
        self.comp = None
        self.hist = None
        self.du = None
        self.du_pr = None
        self.progress = (0, 0)       # (places scanned, all places)


def _hist_worker(sh):
    """Today's point first, so a fresh install has one; then read."""
    try:
        from core import disk_history
        disk_history.record()
        sh.hist = {"drives": disk_history.drives()}
    except Exception as e:
        print(f"[Cleanup] disk history: {e}")
        sh.hist = {"drives": []}


def _du_worker(sh, root):
    try:
        from core import disk_usage
        r = disk_usage.analyze(root, sh.du_pr)
        if r.get("complete"):
            disk_usage.save(r)
        sh.du = r
    except Exception as e:
        print(f"[Cleanup] disk usage: {e}")
        sh.du = {}


def _comp_worker(sh):
    from core.cleanup import clean_components
    sh.comp = clean_components()


def _sys_drive():
    import os
    return (os.environ.get("SystemDrive") or "C:").upper()


def history_text(t, lang="pl"):
    """One sentence about the trend of core.disk_history.trend()."""
    from core import disk_history
    from core.cleanup import fmt_size
    lang = "en" if lang == "en" else "pl"
    v = disk_history.verdict(t)
    if v == "unknown":
        return _TX["h_unknown"][lang]
    s = fmt_size(abs(t["per_day"]), lang)
    key = {"shrinks": "h_shrinks", "steady": "h_steady", "grows": "h_grows"}[v]
    return _TX[key][lang].format(n=t["days"], s=s, f=t.get("full_in") or "?")


def _scan_worker(sh):
    try:
        from core.cleanup import scan

        def _progress(done, total, key):
            sh.progress = (done, total)    # read by the UI thread (a tuple swap)
        sh.cats = scan(progress=_progress)
    except Exception as e:
        print(f"[Cleanup] scan: {e}")
        sh.cats = []


def _clean_worker(sh, cats):
    try:
        from core.cleanup import clean
        sh.result = clean(cats)
    except Exception as e:
        sh.result = {"freed": 0, "files": 0, "skipped": 0, "per": {}, "error": str(e)}


def _dns_worker(sh):
    from core.cleanup import flush_dns
    sh.dns = flush_dns()


class CleanupPage:

    def __init__(self, app, parent):
        self.app = app
        self.sh = _Shared()
        self.cats = []
        self.open_preview = set()
        self.saved = self._load_choice()
        self.root = tk.Frame(parent, bg=BG)
        self.root.pack(fill="both", expand=True)
        from ui.components.hero_banner import hero_banner, nav_crumbs
        crumbs = nav_crumbs(app, _tx("title"), [(_tx("opt"), "optimization")])
        hero_banner(self.root, _tx("title"), _tx("sub"), stops=["#0ea5e9", "#22c55e", "#84cc16"],
                    height=112, crumbs=crumbs,
                    buttons=[(_tx("clean"), self._clean, True), (_tx("rescan"), self._scan, False)])

        outer = tk.Frame(self.root, bg=BG)
        outer.pack(fill="both", expand=True, padx=16, pady=(10, 12))
        cv = tk.Canvas(outer, bg=BG, highlightthickness=0)
        from ui.components.slim_scroll import SlimScroll
        sb = SlimScroll(outer, cv.yview, bg=cv.cget("bg"))
        body = tk.Frame(cv, bg=BG)
        win = cv.create_window((0, 0), window=body, anchor="nw")
        cv.bind("<Configure>", lambda e=None: cv.itemconfigure(win, width=e.width))
        body.bind("<Configure>", lambda e=None: cv.configure(scrollregion=cv.bbox("all")))
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        cv.bind_all("<MouseWheel>", lambda e=None: cv.yview_scroll(int(-e.delta / 120), "units")
                    if e is not None and cv.winfo_exists() else None)

        self.left = tk.Frame(body, bg=PANEL, width=LEFT_W, highlightthickness=1, highlightbackground=LINE)
        self.left.pack(side="left", fill="y", anchor="n")
        right = tk.Frame(body, bg=BG)
        right.pack(side="left", fill="both", expand=True, padx=(12, 0), anchor="n")

        tiles = tk.Frame(right, bg=BG)
        tiles.pack(fill="x")
        self.t_can = self._tile(tiles, _tx("can"), GREEN)
        self.t_sel = self._tile(tiles, _tx("sel"), TEXT)
        self.t_last = self._tile(tiles, _tx("last"), TEXT, last=True)
        self.status = tk.Label(right, text="", font=(_BODY, 9, "bold"), bg=BG, fg=GREEN, anchor="w",
                               justify="left", wraplength=640)
        self.status.pack(fill="x", pady=(6, 0))
        self.found = tk.Frame(right, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.found.pack(fill="x", pady=(6, 0))
        self.hist = tk.Frame(right, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.hist.pack(fill="x", pady=(10, 0))
        self.space = tk.Frame(right, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        self.space.pack(fill="x", pady=(10, 0))
        self.tips = tk.Frame(right, bg=PANEL, highlightthickness=1, highlightbackground="#3b2f63")
        self.tips.pack(fill="x", pady=(10, 0))
        self.h_range = 30
        self.h_drive = _sys_drive()
        try:
            from core import disk_usage
            self.du = disk_usage.last()
        except Exception:
            self.du = None
        self.du_dir = None
        self.du_big = False
        # leaving the page stops a running analysis
        self.root.bind("<Destroy>", lambda e=None: setattr(self.sh.du_pr, "stop", True)
                       if self.sh.du_pr is not None else None, add="+")
        self._show_last()
        self._scan()
        self._load_history()
        self._draw_space()

    # ── pieces ───────────────────────────────────────────────────────────
    def _tile(self, parent, cap, col, last=False):
        f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
        f.pack(side="left", fill="x", expand=True, padx=(0, 0 if last else 8))
        tk.Label(f, text=cap, font=(_BODY, 7, "bold"), bg=PANEL, fg=MUTED, anchor="w").pack(fill="x", padx=12, pady=(6, 0))
        v = tk.Label(f, text="…", font=(_HDR, 15, "bold"), bg=PANEL, fg=col, anchor="w")
        v.pack(fill="x", padx=12)
        s = tk.Label(f, text="", font=(_BODY, 7), bg=PANEL, fg=DIM, anchor="w")
        s.pack(fill="x", padx=12, pady=(0, 6))
        return v, s

    def _caption(self, parent, text, bg=PANEL, fg=MUTED):
        tk.Label(parent, text=text, font=(_BODY, 8, "bold"), bg=bg, fg=fg, anchor="w").pack(
            fill="x", padx=12, pady=(10, 4))

    def _alive(self):
        try:
            return bool(self.root.winfo_exists())
        except Exception:
            return False

    def _show_last(self):
        from core.cleanup import last_cleanup
        last = last_cleanup()
        v, s = self.t_last
        if last:
            v.config(text=_size(last.get("freed", 0)))
            sub = time.strftime("%d.%m.%Y %H:%M", time.localtime(last["ts"])) + "  ·  " \
                + _tx("last_v", n=last.get("files", 0))
            rc = self._receipt(last)
            s.config(text=sub + ("\n" + rc if rc else ""), justify="left")
        else:
            v.config(text="--")
            s.config(text=_tx("never"))

    @staticmethod
    def _receipt(result):
        """"C: 41.2 GB → 52.3 GB free" for every drive the cleanup changed."""
        parts = []
        for drv, (a, b) in sorted((result.get("drives") or {}).items()):
            parts.append(_tx("receipt", d=drv, a=_size(a), b=_size(b)))
        return ", ".join(parts)

    # ── the remembered choice ────────────────────────────────────────────
    def _settings_file(self):
        try:
            return self.app._app_settings_file()
        except Exception:
            return None

    def _load_choice(self):
        try:
            from utils.prefs_io import load_json
            p = self._settings_file()
            return dict((load_json(p, {}) or {}).get("cleanup_selection", {})) if p else {}
        except Exception:
            return {}

    def _save_choice(self):
        try:
            from utils.prefs_io import update_json
            p = self._settings_file()
            if p:
                self.saved.update({c.key: bool(c.selected) for c in self.cats
                                   if not c.blocked and c.key not in _ALWAYS_MANUAL})
                update_json(p, cleanup_selection=self.saved)
        except Exception:
            pass

    # ── scan ─────────────────────────────────────────────────────────────
    def _scan(self):
        self.sh.cats = None
        self.sh.progress = (0, 0)
        for fr in (self.left, self.found, self.tips):
            for w in fr.winfo_children():
                w.destroy()
        # a square filling from the centre with the real progress of the
        # scan, and a line to wait (2026-11-28, Marcin's list)
        from ui.components.fill_square import FillSquare
        self._fill = FillSquare(self.found, PANEL, size=96, text=_tx("wait"))
        self._fill.pack(anchor="w", padx=14, pady=14)
        # the left column too: a scan of a big TEMP takes 10+ s, and an empty
        # box looked broken in the test build (2026-11-21)
        self._caption(self.left, _tx("what"))
        tk.Label(self.left, text=_tx("scanning"), font=(_BODY, 9), bg=PANEL, fg=MUTED,
                 width=34, anchor="w").pack(anchor="w", padx=12, pady=(0, 12))
        self.t_can[0].config(text="…")
        self.t_sel[0].config(text="…")
        threading.Thread(target=_scan_worker, args=(self.sh,), daemon=True, name="cleanup-scan").start()
        self._wait_scan()

    def _wait_scan(self):
        if not self._alive():
            return
        fill = getattr(self, "_fill", None)
        if self.sh.cats is None:
            if fill is not None:
                d, n = self.sh.progress
                fill.set(d, n, sub=_tx("wait_n", d=d, n=n) if n else "")
            self.root.after(150, self._wait_scan)
            return
        if fill is not None:
            fill.stop()
            self._fill = None
        self.cats = [c for c in self.sh.cats if visible(c)]
        for c in self.cats:
            if c.blocked or not c.size:
                c.selected = False
            elif c.key in _ALWAYS_MANUAL:
                c.selected = False
            elif c.key in self.saved:
                c.selected = bool(self.saved[c.key])
        self._draw()

    def _chosen(self):
        return [c for c in self.cats if c.selected and not c.blocked and c.size]

    def _draw(self):
        self._draw_left()
        self._draw_found()
        self._draw_tips()

    def _box(self, parent, state, bg, enabled=True):
        txt = {True: "☑", False: "☐", None: "▣"}[state]
        return tk.Label(parent, text=txt, font=(_BODY, 12), bg=bg,
                        fg=(GREEN if state is not False else MUTED) if enabled else "#374151",
                        cursor="hand2" if enabled else "arrow")

    def _draw_left(self):
        for w in self.left.winfo_children():
            w.destroy()
        lang = _lang()
        self._caption(self.left, _tx("what"))
        from core.cleanup import GROUPS
        for g in GROUPS:
            items = [c for c in self.cats if c.group == g]
            if not items:
                continue
            usable = [c for c in items if not c.blocked and c.size]
            sel = [c for c in usable if c.selected]
            state = (True if usable and len(sel) == len(usable) else (False if not sel else None))
            head = tk.Frame(self.left, bg=PANEL2)
            head.pack(fill="x", padx=8, pady=(6, 2))
            b = self._box(head, state, PANEL2, enabled=bool(usable))
            b.pack(side="left", padx=(4, 0))
            tk.Label(head, text=_GROUP[g][lang], font=(_BODY, 9, "bold"), bg=PANEL2, fg=TEXT).pack(
                side="left", padx=(4, 0), pady=3)
            tk.Label(head, text=_size(sum(c.size for c in items if not c.blocked)), font=(_BODY, 8),
                     bg=PANEL2, fg=MUTED).pack(side="right", padx=8)
            if usable:
                b.bind("<Button-1>", lambda e=None, u=usable, s=state: self._toggle_group(u, s))
            for c in items:
                row = tk.Frame(self.left, bg=PANEL)
                row.pack(fill="x", padx=(20, 8))
                ok = not c.blocked and bool(c.size)
                cb = self._box(row, bool(c.selected), PANEL, enabled=ok)
                cb.pack(side="left")
                tk.Label(row, text=_name(c.key, lang), font=(_BODY, 9), bg=PANEL,
                         fg=TEXT if ok else DIM, anchor="w").pack(side="left", padx=(4, 0))
                if c.blocked:
                    side = "⚠"
                    fg = AMBER
                else:
                    side = _size(c.size) if c.size else "0"
                    fg = AMBER if c.size >= 1024 ** 3 else (MUTED if c.size else DIM)
                tk.Label(row, text=side, font=(_BODY, 8), bg=PANEL, fg=fg).pack(side="right")
                if ok:
                    cb.bind("<Button-1>", lambda e=None, cat=c: self._toggle(cat))

        self._caption(self.left, _tx("quick"))
        q = tk.Frame(self.left, bg=PANEL)
        q.pack(fill="x", padx=12, pady=(0, 12))
        btn = tk.Label(q, text=_tx("dns"), font=(_BODY, 9, "bold"), bg="#1e293b", fg=TEXT,
                       padx=10, pady=4, cursor="hand2")
        btn.pack(anchor="w")
        btn.bind("<Button-1>", lambda e=None: self._dns())
        tk.Label(q, text=_tx("dns_d"), font=(_BODY, 7), bg=PANEL, fg=DIM, anchor="w", justify="left",
                 wraplength=LEFT_W - 30).pack(fill="x", pady=(4, 0))
        from core.cleanup import is_admin
        admin = is_admin()
        cb = tk.Label(q, text=_tx("comp"), font=(_BODY, 9, "bold"), bg="#1e293b" if admin else "#161c26",
                      fg=TEXT if admin else DIM, padx=10, pady=4, cursor="hand2" if admin else "arrow")
        cb.pack(anchor="w", pady=(10, 0))
        if admin:
            cb.bind("<Button-1>", lambda e=None: self._components())
        tk.Label(q, text=_tx("comp_d") + ("" if admin else "\n" + _tx("comp_admin")), font=(_BODY, 7),
                 bg=PANEL, fg=DIM if admin else AMBER, anchor="w", justify="left",
                 wraplength=LEFT_W - 30).pack(fill="x", pady=(4, 0))
        if not admin:
            from ui.components import admin_button
            ab = admin_button.add(q, "cleanup")
            if ab is not None:
                ab.pack(anchor="w", pady=(6, 0))

    def _draw_found(self):
        for w in self.found.winfo_children():
            w.destroy()
        lang = _lang()
        total = sum(c.size for c in self.cats if not c.blocked)
        chosen = self._chosen()
        v, s = self.t_can
        v.config(text=_size(total))
        s.config(text="")
        v, s = self.t_sel
        v.config(text=_size(sum(c.size for c in chosen)))
        s.config(text=_tx("sel_v", n=len(chosen)))

        self._caption(self.found, _tx("found"))
        rows = sorted([c for c in self.cats if c.size or c.blocked],
                      key=lambda c: (c.blocked, -c.size))
        if not any(c.size for c in rows):
            tk.Label(self.found, text=_tx("nothing"), font=(_BODY, 9), bg=PANEL, fg=MUTED).pack(
                anchor="w", padx=12, pady=(0, 12))
        top = max([c.size for c in rows] + [1])
        for c in rows:
            r = tk.Frame(self.found, bg=PANEL)
            r.pack(fill="x", padx=12, pady=(4, 0))
            line = tk.Frame(r, bg=PANEL)
            line.pack(fill="x")
            tk.Label(line, text=_name(c.key, lang), font=(_BODY, 9, "bold"), bg=PANEL,
                     fg=TEXT if c.selected else MUTED, anchor="w").pack(side="left")
            tk.Label(line, text=_size(c.size) if not c.blocked else "", font=(_HDR, 10, "bold"),
                     bg=PANEL, fg=AMBER if c.size >= 1024 ** 3 else TEXT).pack(side="right")
            if c.blocked:
                note = _tx("admin") if c.note == "admin" else _tx("running", b=c.note.split(":", 1)[1])
                tk.Label(r, text=note, font=(_BODY, 8), bg=PANEL, fg=AMBER, anchor="w").pack(fill="x")
                continue
            bar = tk.Canvas(r, height=6, bg=BAR_BG, highlightthickness=0)
            bar.pack(fill="x", pady=(2, 0))
            frac = c.size / top
            col = GREEN if c.selected else "#475569"
            bar.bind("<Configure>", lambda e=None, f=frac, k=col, b=bar: (
                b.delete("all"),
                b.create_rectangle(0, 0, max(2, int(b.winfo_width() * f)), 6, fill=k, width=0)))
            info = tk.Frame(r, bg=PANEL)
            info.pack(fill="x", pady=(1, 0))
            tk.Label(info, text=_CAT.get(c.key, (None, {lang: ""}))[1][lang], font=(_BODY, 7), bg=PANEL,
                     fg=DIM, anchor="w").pack(side="left")
            if c.detail:
                from core.cleanup import NON_STEAM
                games = ", ".join(
                    f"{_tx('non_steam') if n == NON_STEAM else n} {_size(sz)}" for n, sz in c.detail[:4])
                tk.Label(r, text=_tx("per_game", g=games), font=(_BODY, 7), bg=PANEL, fg=MUTED,
                         anchor="w", justify="left", wraplength=600).pack(fill="x")
            if c.key != "recycle_bin" and c.files:
                lnk = tk.Label(info, text=(_tx("hide") if c.key in self.open_preview else _tx("show"))
                               + "  ·  " + _tx("files", n=len(c.files)),
                               font=(_BODY, 7, "bold"), bg=PANEL, fg=VIOLET, cursor="hand2")
                lnk.pack(side="right")
                lnk.bind("<Button-1>", lambda e=None, k=c.key: self._toggle_preview(k))
            if c.key in self.open_preview:
                pv = tk.Frame(r, bg=PANEL2)
                pv.pack(fill="x", pady=(2, 2))
                for path, size in c.preview():
                    pr = tk.Frame(pv, bg=PANEL2)
                    pr.pack(fill="x", padx=6)
                    tk.Label(pr, text=_size(size), font=(_MONO, 7), bg=PANEL2, fg=TEXT, width=9,
                             anchor="e").pack(side="right")
                    tk.Label(pr, text=path, font=(_MONO, 7), bg=PANEL2, fg=MUTED, anchor="w").pack(
                        side="left", fill="x", expand=True)
        tk.Frame(self.found, bg=PANEL, height=10).pack(fill="x")

    def _draw_tips(self):
        for w in self.tips.winfo_children():
            w.destroy()
        lang = _lang()
        self._caption(self.tips, _tx("tips"), fg=VIOLET)
        d, p = _drive_free()
        try:
            from core import disk_history
            tr = disk_history.trend(d or _sys_drive())
        except Exception:
            tr = None
        for text, act in speed_tips(self.cats, lang, d, p, tr):
            row = tk.Frame(self.tips, bg=PANEL)
            row.pack(fill="x", padx=12, pady=2)
            tk.Label(row, text="•", font=(_BODY, 9), bg=PANEL, fg=VIOLET).pack(side="left", anchor="n")
            if act:
                b = tk.Label(row, text=act[0] + " →", font=(_BODY, 8, "bold"), bg="#2a2244", fg="#ffffff",
                             padx=8, pady=2, cursor="hand2")
                b.pack(side="right", anchor="n", padx=(8, 0))
                b.bind("<Button-1>", lambda e=None, pg=act[1]: self._go(pg))
            tk.Label(row, text=text, font=(_BODY, 8), bg=PANEL, fg=TEXT, anchor="w", justify="left",
                     wraplength=520).pack(side="left", fill="x", expand=True, padx=(4, 0))
        ask = tk.Label(self.tips, text="💬 " + _tx("ask"), font=(_BODY, 9, "bold"), bg="#6d28d9", fg="#ffffff",
                       padx=12, pady=4, cursor="hand2")
        ask.pack(anchor="w", padx=12, pady=(8, 12))
        ask.bind("<Button-1>", lambda e=None: self._ask())

    # ── actions ──────────────────────────────────────────────────────────
    def _toggle(self, c):
        c.selected = not c.selected
        self._save_choice()
        self._draw()

    def _toggle_group(self, usable, state):
        on = state is not True
        for c in usable:
            c.selected = on
        self._save_choice()
        self._draw()

    def _toggle_preview(self, key):
        self.open_preview ^= {key}
        self._draw_found()

    def _go(self, page_id):
        try:
            if page_id == "step_guides":
                self.app._guides_open = "disk"
            self.app.current_view = None
            self.app._switch_to_page(page_id)
        except Exception:
            pass

    def _ask(self):
        panel = getattr(self.app, "gpt_panel", None)
        if panel is not None and hasattr(panel, "ask"):
            panel.ask(_tx("ask_q"))

    def _dns(self):
        self.sh.dns = None
        threading.Thread(target=_dns_worker, args=(self.sh,), daemon=True, name="cleanup-dns").start()
        self._wait_dns()

    def _wait_dns(self):
        if not self._alive():
            return
        if self.sh.dns is None:
            self.root.after(150, self._wait_dns)
            return
        self.status.config(text=_tx("dns_ok") if self.sh.dns else _tx("dns_err"),
                           fg=GREEN if self.sh.dns else AMBER)

    def _clean(self):
        chosen = self._chosen()
        if not chosen:
            return
        lang = _lang()
        names = ", ".join(_name(c.key, lang) for c in chosen)
        msg = _tx("confirm", s=_size(sum(c.size for c in chosen)), c=names,
                  bin=_tx("confirm_bin") if any(c.key == "recycle_bin" for c in chosen) else "",
                  dl=_tx("confirm_dl") if any(c.key == "big_downloads" for c in chosen) else "")
        if not messagebox.askyesno(_tx("confirm_t"), msg, parent=self.root):
            return
        self.status.config(text=_tx("working"), fg=MUTED)
        self.sh.result = None
        threading.Thread(target=_clean_worker, args=(self.sh, chosen), daemon=True,
                         name="cleanup-run").start()
        self._wait_clean()

    def _wait_clean(self):
        if not self._alive():
            return
        if self.sh.result is None:
            self.root.after(200, self._wait_clean)
            return
        r = self.sh.result
        if r.get("stale"):
            self.status.config(text=_tx("stale"), fg=AMBER)
            self._scan()
            return
        msg = _tx("done", s=_size(r.get("freed", 0)), n=r.get("files", 0), k=r.get("skipped", 0))
        rc = self._receipt(r)
        if rc:
            msg += "  " + _tx("done_rcpt", r=rc)
        if r.get("per", {}).get("big_downloads"):
            msg += "  " + _tx("done_bin")
        self.status.config(text=msg, fg=GREEN)
        if r.get("freed", 0) >= 1024 ** 3:
            from ui.components import review_line
            review_line.add(self.status.master, BG, fill="x", pady=(2, 0), after=self.status)
        self._show_last()
        self._scan()
        self._load_history()

    # ── Windows components (DISM) ────────────────────────────────────────
    def _components(self):
        if self.sh.comp is False:          # already running
            return
        if not messagebox.askyesno(_tx("comp"), _tx("comp_q"), parent=self.root):
            return
        self.sh.comp = False
        self._comp_t0 = time.time()
        threading.Thread(target=_comp_worker, args=(self.sh,), daemon=True, name="cleanup-dism").start()
        self._wait_comp()

    def _wait_comp(self):
        if not self._alive():
            return
        if self.sh.comp is False:
            self.status.config(text=_tx("comp_run", s=int(time.time() - self._comp_t0)), fg=MUTED)
            self.root.after(1000, self._wait_comp)
            return
        r = self.sh.comp or {}
        if r.get("ok"):
            self.status.config(text=_tx("comp_ok", s=_size(r.get("freed", 0)), t=r.get("seconds", 0)),
                               fg=GREEN)
        else:
            self.status.config(text=_tx("comp_err", c=r.get("code")), fg=AMBER)
        self._show_last()
        self._load_history()

    # ── free space over time ─────────────────────────────────────────────
    def _load_history(self):
        self.sh.hist = None
        threading.Thread(target=_hist_worker, args=(self.sh,), daemon=True, name="cleanup-hist").start()
        self._wait_hist()

    def _wait_hist(self):
        if not self._alive():
            return
        if self.sh.hist is None:
            self.root.after(200, self._wait_hist)
            return
        self._draw_hist()

    def _set_range(self, days):
        self.h_range = days
        self._draw_hist()

    def _set_drive(self, drv):
        self.h_drive = drv
        self._draw_hist()

    def _draw_hist(self):
        for w in self.hist.winfo_children():
            w.destroy()
        from core import disk_history
        drives = (self.sh.hist or {}).get("drives") or [self.h_drive]
        if self.h_drive not in drives:
            self.h_drive = drives[0]
        head = tk.Frame(self.hist, bg=PANEL)
        head.pack(fill="x", padx=12, pady=(10, 4))
        tk.Label(head, text=_tx("hist", d=self.h_drive), font=(_BODY, 8, "bold"), bg=PANEL, fg=MUTED).pack(
            side="left")
        for days, key in ((None, "rall"), (365, "r365"), (30, "r30")):
            on = self.h_range == days
            b = tk.Label(head, text=_tx(key), font=(_BODY, 8, "bold" if on else "normal"),
                         bg="#2a2244" if on else PANEL2, fg="#ffffff" if on else MUTED, padx=8, pady=1,
                         cursor="hand2")
            b.pack(side="right", padx=(4, 0))
            b.bind("<Button-1>", lambda e=None, d=days: self._set_range(d))
        if len(drives) > 1:
            for drv in reversed(drives):
                on = drv == self.h_drive
                b = tk.Label(head, text=drv, font=(_BODY, 8, "bold" if on else "normal"),
                             bg="#1e293b" if on else PANEL2, fg=TEXT if on else MUTED, padx=6, pady=1,
                             cursor="hand2")
                b.pack(side="right", padx=(4, 0))
                b.bind("<Button-1>", lambda e=None, d=drv: self._set_drive(d))
        pts = disk_history.series(self.h_drive, self.h_range)
        marks = {x["date"] for x in disk_history.cleanups(self.h_drive)}
        cv = tk.Canvas(self.hist, height=110, bg=PANEL2, highlightthickness=0)
        cv.pack(fill="x", padx=12)
        cv.bind("<Configure>", lambda e=None, c=cv, p=pts, m=marks: self._plot(c, p, m))
        t = disk_history.trend(self.h_drive)
        lines = [history_text(t, _lang())]
        if pts:
            lines.append(_tx("h_now", f=_size(pts[-1][1]), t=_size(pts[-1][2])))
        if any(p[0] in marks for p in pts):
            lines.append(_tx("h_marks"))
        tk.Label(self.hist, text="  ".join(lines), font=(_BODY, 8), bg=PANEL, fg=TEXT, anchor="w",
                 justify="left", wraplength=640).pack(fill="x", padx=12, pady=(6, 12))

    @staticmethod
    def _plot(cv, pts, marks):
        cv.delete("all")
        w, h = cv.winfo_width(), cv.winfo_height()
        if w < 50:
            return
        if not pts:
            return
        gb = [p[1] / 1024 ** 3 for p in pts]
        lo, hi = min(gb), max(gb)
        pad = max(1.0, (hi - lo) * 0.15)
        lo, hi = max(0.0, lo - pad), hi + pad
        x0, x1, y0, y1 = 44, w - 10, 10, h - 20

        def xy(i, v):
            x = x0 + (x1 - x0) * (i / max(1, len(gb) - 1))
            y = y1 - (y1 - y0) * ((v - lo) / max(0.001, hi - lo))
            return x, y
        for v in (lo, (lo + hi) / 2, hi):
            _x, y = xy(0, v)
            cv.create_line(x0, y, x1, y, fill="#1f2937")
            cv.create_text(x0 - 6, y, text=f"{v:.0f} GB", fill=DIM, font=(_BODY, 7), anchor="e")
        if len(gb) == 1:
            x, y = xy(0, gb[0])
            cv.create_oval(x - 3, y - 3, x + 3, y + 3, fill="#38bdf8", width=0)
        else:
            coords = []
            for i, v in enumerate(gb):
                coords += xy(i, v)
            cv.create_line(*coords, fill="#38bdf8", width=2)
        for i, p in enumerate(pts):
            if p[0] in marks:
                x, y = xy(i, gb[i])
                cv.create_oval(x - 4, y - 4, x + 4, y + 4, fill=GREEN, width=0)
        cv.create_text(x0, h - 8, text=pts[0][0], fill=DIM, font=(_BODY, 7), anchor="w")
        cv.create_text(x1, h - 8, text=pts[-1][0], fill=DIM, font=(_BODY, 7), anchor="e")

    # ── what takes the space ─────────────────────────────────────────────
    def _analyze(self):
        from core import disk_usage
        if self.sh.du_pr is not None and not self.sh.du_pr.stop and self.sh.du is None:
            return                                   # already running
        self.sh.du = None
        self.sh.du_pr = disk_usage.Progress()
        threading.Thread(target=_du_worker, args=(self.sh, self.h_root()), daemon=True,
                         name="cleanup-du").start()
        self._wait_du()

    @staticmethod
    def h_root():
        return _sys_drive() + "\\"

    def _wait_du(self):
        if not self._alive():
            return
        if self.sh.du is None:
            pr = self.sh.du_pr
            self._draw_space(running=_tx("du_run", n=f"{pr.files:,}".replace(",", " "), s=_size(pr.bytes)))
            self.root.after(300, self._wait_du)
            return
        if self.sh.du:
            self.du = self.sh.du
            self.du_dir = None
        self.sh.du_pr = None
        self._draw_space()

    def _duplicates(self):
        from ui.pages.duplicates_window import open_duplicates
        open_duplicates(self.root)

    def _programs(self):
        from ui.components.programs_window import open_programs
        open_programs(self.root)

    def _du_go(self, folder):
        self.du_dir = folder
        self._draw_space()

    def _explorer(self, path, is_dir):
        import os
        import subprocess
        try:
            if is_dir:
                os.startfile(path)
            else:
                subprocess.Popen([win_tool("explorer"), "/select,", path])
        except Exception as e:
            print(f"[Cleanup] explorer: {e}")

    def _draw_space(self, running=None):
        import os
        for w in self.space.winfo_children():
            w.destroy()
        lang = _lang()
        drv = _sys_drive()
        self._caption(self.space, _tx("du", d=drv))
        top = tk.Frame(self.space, bg=PANEL)
        top.pack(fill="x", padx=12)
        if running:
            tk.Label(top, text=running, font=(_BODY, 9), bg=PANEL, fg=MUTED, anchor="w").pack(fill="x", pady=(0, 12))
            return
        go = tk.Label(top, text=_tx("du_again") if self.du else _tx("du_go", d=drv), font=(_BODY, 9, "bold"),
                      bg="#1e293b", fg=TEXT, padx=10, pady=4, cursor="hand2")
        go.pack(side="right", anchor="n")
        go.bind("<Button-1>", lambda e=None: self._analyze())
        # duplicates in the user's folders, in their own window (2026-11-21)
        dup = tk.Label(top, text=_tx("dup"), font=(_BODY, 9, "bold"), bg="#1e293b", fg=TEXT,
                       padx=10, pady=4, cursor="hand2")
        dup.pack(side="right", anchor="n", padx=(0, 6))
        dup.bind("<Button-1>", lambda e=None: self._duplicates())
        # installed programs by size and last use (2026-12-12)
        prog = tk.Label(top, text=_tx("programs"), font=(_BODY, 9, "bold"), bg="#1e293b", fg=TEXT,
                        padx=10, pady=4, cursor="hand2")
        prog.pack(side="right", anchor="n", padx=(0, 6))
        prog.bind("<Button-1>", lambda e=None: self._programs())
        r = self.du
        if not r:
            tk.Label(top, text=_tx("du_d"), font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w", justify="left",
                     wraplength=380).pack(side="left", fill="x", expand=True)
            tk.Frame(self.space, bg=PANEL, height=12).pack(fill="x")
            return
        from core import disk_usage
        cov = _tx("du_cov", dt=time.strftime("%d.%m.%Y %H:%M", time.localtime(r.get("ts", 0))),
                  n=f"{r.get('files', 0):,}".replace(",", " "), t=int(round(r.get("seconds", 0) or 0)),
                  s=_size(r.get("bytes", 0)), u=_size(r.get("used") or 0), x=r.get("denied", 0))
        tk.Label(top, text=cov, font=(_BODY, 7), bg=PANEL, fg=DIM, anchor="w", justify="left",
                 wraplength=380).pack(side="left", fill="x", expand=True)
        folder = self.du_dir or r.get("root")
        if self.du_dir:
            nav = tk.Frame(self.space, bg=PANEL)
            nav.pack(fill="x", padx=12, pady=(6, 0))
            up = os.path.dirname(os.path.normpath(self.du_dir))
            parent = None if os.path.normpath(up) == os.path.normpath(r.get("root")) else up
            b = tk.Label(nav, text=_tx("du_back"), font=(_BODY, 8, "bold"), bg=PANEL2, fg=TEXT, padx=8,
                         pady=1, cursor="hand2")
            b.pack(side="left")
            b.bind("<Button-1>", lambda e=None, p=parent: self._du_go(p))
            tk.Label(nav, text=self.du_dir, font=(_MONO, 8), bg=PANEL, fg=MUTED, anchor="w").pack(
                side="left", padx=8)
        rows = disk_usage.children(r, folder)[:12]
        biggest = max([s for _p, s, _d in rows] + [1])
        for path, size, is_dir in rows:
            self._du_row(path, size, is_dir, biggest, lang, r)
        if not self.du_dir:
            b = tk.Label(self.space, text=("▾ " if self.du_big else "▸ ") + _tx("du_big"), font=(_BODY, 8, "bold"),
                         bg=PANEL, fg=VIOLET, cursor="hand2", anchor="w")
            b.pack(fill="x", padx=12, pady=(10, 2))
            b.bind("<Button-1>", lambda e=None: (setattr(self, "du_big", not self.du_big), self._draw_space()))
            if self.du_big:
                for path, size in (r.get("big_files") or [])[:10]:
                    self._du_row(path, size, False, biggest, lang, r, full=True)
        tk.Frame(self.space, bg=PANEL, height=12).pack(fill="x")

    def _du_row(self, path, size, is_dir, biggest, lang, r, full=False):
        import os
        from core import disk_usage
        e = disk_usage.explain(path)
        row = tk.Frame(self.space, bg=PANEL)
        row.pack(fill="x", padx=12, pady=(6, 0))
        line = tk.Frame(row, bg=PANEL)
        line.pack(fill="x")
        name = path if full else (os.path.basename(path.rstrip("\\/")) or path)
        openable = is_dir and disk_usage.can_open(path, r) and disk_usage.children(r, path)
        nm = tk.Label(line, text=("📁 " if is_dir else "📄 ") + name, font=(_BODY, 9, "bold"), bg=PANEL,
                      fg=TEXT, anchor="w", cursor="hand2" if openable else "arrow")
        nm.pack(side="left")
        if openable:
            nm.bind("<Button-1>", lambda ev=None, p=path: self._du_go(p))
        if e:
            k = e["kind"]
            tk.Label(line, text=_tx("k_" + k), font=(_BODY, 7, "bold"), bg=PANEL2, fg=_KIND_COLOR.get(k, MUTED),
                     padx=5).pack(side="left", padx=(8, 0))
        tk.Label(line, text=_size(size), font=(_HDR, 10, "bold"), bg=PANEL,
                 fg=AMBER if size >= 10 * 1024 ** 3 else TEXT).pack(side="right")
        ex = tk.Label(line, text=_tx("du_show"), font=(_BODY, 7), bg=PANEL, fg=DIM, cursor="hand2")
        ex.pack(side="right", padx=(0, 10))
        ex.bind("<Button-1>", lambda ev=None, p=path, d=is_dir: self._explorer(p, d))
        if openable:
            op = tk.Label(line, text=_tx("du_open") + " →", font=(_BODY, 7, "bold"), bg=PANEL, fg=VIOLET,
                          cursor="hand2")
            op.pack(side="right", padx=(0, 10))
            op.bind("<Button-1>", lambda ev=None, p=path: self._du_go(p))
        bar = tk.Canvas(row, height=5, bg=BAR_BG, highlightthickness=0)
        bar.pack(fill="x", pady=(2, 0))
        frac = size / biggest
        col = _KIND_COLOR.get(e["kind"], "#475569") if e else "#475569"
        bar.bind("<Configure>", lambda ev=None, f=frac, k=col, b=bar: (
            b.delete("all"), b.create_rectangle(0, 0, max(2, int(b.winfo_width() * f)), 5, fill=k, width=0)))
        if e:
            tk.Label(row, text=e["what"][lang], font=(_BODY, 7), bg=PANEL, fg=MUTED, anchor="w",
                     justify="left", wraplength=640).pack(fill="x")
            tk.Label(row, text="→ " + e["act"][lang], font=(_BODY, 7), bg=PANEL, fg=TEXT, anchor="w",
                     justify="left", wraplength=640).pack(fill="x")
        elif is_dir and not full:
            tk.Label(row, text=_tx("du_unknown"), font=(_BODY, 7), bg=PANEL, fg=DIM, anchor="w").pack(fill="x")


def build_cleanup_page(app, parent) -> CleanupPage:
    return CleanupPage(app, parent)
