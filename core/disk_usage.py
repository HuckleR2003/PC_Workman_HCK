"""core.disk_usage - what takes the space on a drive, explained (2026-11-21).

Read only. Nothing here deletes, moves or opens a file for writing.

Other tools show sizes. This one also says what a folder is and what to do
about it: "hiberfil.sys: the hibernation file; powercfg /h off removes it,
but you lose hibernation", "WinSxS: never by hand, use the component
cleanup". The explanations are rules on the path, below in RULES.

    analyze(root="C:\\", progress=None, stop=None) -> result dict
        tree       {folder: size} for folders up to KEEP_DEPTH below root
        big_files  [(path, size)] the BIG_FILES largest files anywhere
        files, dirs, denied, seconds, used (bytes used on the drive)
    children(result, folder) -> [(path, size, is_dir)] biggest first
    explain(path) -> {"kind", "what": {pl, en}, "act": {pl, en}, "action"} or None
    save(result) / last() -> data/cache/disk_usage.json (stays on this PC)

Sizes are file sizes as Explorer counts them. Windows keeps one copy of a
system file in WinSxS and in System32 (hard links), so C:\\Windows looks
bigger than the space it takes; explain() says so.
"""
from __future__ import annotations

import heapq
import os
import re
import time

KEEP_DEPTH = 4
BIG_FILES = 60
PROGRESS_EVERY = 2000


class Progress:
    """Plain counters a worker thread updates and the page reads."""
    def __init__(self):
        self.files = 0
        self.dirs = 0
        self.bytes = 0
        self.stop = False


def _depth(path: str, root: str) -> int:
    rel = os.path.relpath(path, root)
    return 0 if rel == "." else rel.count(os.sep) + 1


def analyze(root: str = None, progress: Progress | None = None) -> dict:
    root = os.path.normpath(root or ((os.environ.get("SystemDrive") or "C:") + "\\"))
    if not root.endswith(os.sep):
        root += os.sep
    pr = progress or Progress()
    t0 = time.time()
    tree = {}
    big = []                     # min-heap of (size, path)
    denied = 0
    # stack of (folder, depth, ancestors kept in tree)
    stack = [(root, 0, ())]
    while stack:
        if pr.stop:
            break
        folder, depth, anc = stack.pop()
        keep = anc + ((folder,) if 0 < depth <= KEEP_DEPTH else ())
        for k in keep[-1:]:
            tree.setdefault(k, 0)
        try:
            it = os.scandir(folder)
        except OSError:
            denied += 1
            continue
        with it:
            for e in it:
                try:
                    if e.is_symlink() or (hasattr(e, "is_junction") and e.is_junction()):
                        continue
                    if e.is_dir(follow_symlinks=False):
                        pr.dirs += 1
                        stack.append((e.path, depth + 1, keep))
                        continue
                    size = e.stat(follow_symlinks=False).st_size
                except OSError:
                    continue
                pr.files += 1
                pr.bytes += size
                for k in keep:
                    tree[k] += size
                if len(big) < BIG_FILES:
                    heapq.heappush(big, (size, e.path))
                elif size > big[0][0]:
                    heapq.heapreplace(big, (size, e.path))
    used = None
    try:
        import shutil
        u = shutil.disk_usage(root)
        used = u.total - u.free
    except Exception:
        pass
    return {"root": root, "ts": time.time(), "seconds": round(time.time() - t0, 1),
            "files": pr.files, "dirs": pr.dirs, "bytes": pr.bytes, "denied": denied,
            "used": used, "complete": not pr.stop,
            "tree": tree, "big_files": sorted(((p, s) for s, p in big), key=lambda x: -x[1])}


def children(result: dict, folder: str | None = None, min_share: float = 0.0) -> list:
    """Direct sub-folders (from the tree) and big files of `folder`
    (the root when None), biggest first."""
    root = result.get("root", "")
    folder = os.path.normpath(folder or root)
    out = []
    for p, s in (result.get("tree") or {}).items():
        if os.path.dirname(os.path.normpath(p)) == folder and p != folder:
            out.append((p, s, True))
    for p, s in result.get("big_files") or []:
        if os.path.dirname(os.path.normpath(p)) == folder:
            out.append((p, s, False))
    out.sort(key=lambda x: -x[1])
    if min_share:
        top = sum(x[1] for x in out) or 1
        out = [x for x in out if x[1] / top >= min_share]
    return out


def can_open(folder: str, result: dict) -> bool:
    """True when the tree holds this folder's sub-folders (depth < KEEP_DEPTH)."""
    return _depth(os.path.normpath(folder), result.get("root", "C:\\")) < KEEP_DEPTH


# ── explanations ─────────────────────────────────────────────────────────
# kind: system (leave it), tool (a Windows tool frees it), cleanup (Cleanup
# does it), app (programs: uninstall them), yours (your files: review)
# action: a page id or an action the Cleanup page knows ("components")

def _r(pattern, kind, what_pl, what_en, act_pl, act_en, action=None):
    return (re.compile(pattern), kind, {"pl": what_pl, "en": what_en}, {"pl": act_pl, "en": act_en}, action)


RULES = [
    _r(r"^[a-z]:/hiberfil\.sys$", "tool",
       "Plik hibernacji. Windows zapisuje w nim pamięć RAM przy hibernacji i szybkim uruchamianiu.",
       "The hibernation file. Windows writes the RAM into it for hibernation and Fast Startup.",
       "Polecenie „powercfg /h off” (jako administrator) usuwa go, ale wyłącza hibernację i szybkie uruchamianie.",
       "\"powercfg /h off\" (as administrator) removes it, but turns off hibernation and Fast Startup."),
    _r(r"^[a-z]:/pagefile\.sys$", "system",
       "Plik stronicowania: przedłużenie pamięci RAM na dysku.",
       "The page file: an extension of the RAM on the disk.",
       "Zostaw. Windows ustawia jego rozmiar sam; ręczne zmniejszanie kończy się błędami, gdy zabraknie pamięci.",
       "Leave it. Windows sizes it; shrinking it by hand ends in errors when memory runs out."),
    _r(r"^[a-z]:/swapfile\.sys$", "system",
       "Plik wymiany aplikacji ze Sklepu Microsoft.", "The swap file of Microsoft Store apps.",
       "Zostaw, Windows zarządza nim sam.", "Leave it, Windows manages it."),
    _r(r"^[a-z]:/windows/winsxs$", "tool",
       "Magazyn składników Windows: wersje plików systemowych do aktualizacji i naprawy. Te same pliki są też w System32, więc liczony osobno wygląda na większy, niż zajmuje.",
       "The Windows component store: versions of system files for updates and repair. The same files are also in System32, so counted alone it looks bigger than the space it takes.",
       "Nigdy nie usuwaj ręcznie. Stare wersje zwolni „Wyczyść składniki Windows” (DISM).",
       "Never delete by hand. \"Clean Windows components\" (DISM) frees the old versions.", "components"),
    _r(r"^[a-z]:/windows/installer$", "system",
       "Kopie instalatorów programów. Windows potrzebuje ich do naprawy i odinstalowania.",
       "Copies of program installers. Windows needs them to repair and uninstall programs.",
       "Nie usuwaj: programy przestaną się odinstalowywać i aktualizować.",
       "Do not delete: programs would stop uninstalling and updating."),
    _r(r"^[a-z]:/windows/softwaredistribution$", "cleanup",
       "Pobrane aktualizacje Windows i ich baza.", "Downloaded Windows updates and their database.",
       "Pobrane pliki czyści Oczyszczanie (PC Workman jako administrator).",
       "Cleanup removes the downloaded files (PC Workman as administrator).", "cleanup"),
    _r(r"^[a-z]:/windows/temp$", "cleanup",
       "Pliki tymczasowe Windows.", "Windows temporary files.",
       "Czyści je Oczyszczanie (jako administrator).", "Cleanup removes them (as administrator).", "cleanup"),
    _r(r"^[a-z]:/windows$", "system",
       "Sam Windows. Część plików jest liczona dwa razy (WinSxS i System32), więc rozmiar jest zawyżony.",
       "Windows itself. Some files are counted twice (WinSxS and System32), so the size is overstated.",
       "Nic tu nie usuwaj ręcznie. Bezpieczne części czyszczą Oczyszczanie i „Składniki Windows”.",
       "Delete nothing here by hand. Cleanup and \"Windows components\" handle the safe parts."),
    _r(r"^[a-z]:/windows\.old$", "tool",
       "Poprzednia instalacja Windows, zostawiona po dużej aktualizacji. Windows usuwa ją sam po około 10 dniach.",
       "The previous Windows installation, kept after a big update. Windows removes it by itself after about 10 days.",
       "Wcześniej usuniesz ją w Ustawienia > System > Magazyn > Pliki tymczasowe > Poprzednie instalacje Windows. Potem nie wrócisz do poprzedniej wersji.",
       "To remove it sooner: Settings > System > Storage > Temporary files > Previous Windows installation(s). After that you cannot go back to the old version."),
    _r(r"^[a-z]:/\$(windows\.~bt|windows\.~ws|winreagent)$", "system",
       "Pliki robocze aktualizacji Windows.", "Working files of a Windows update.",
       "Windows usuwa je sam po aktualizacji. Nie ruszaj w trakcie.",
       "Windows removes them after the update. Do not touch them during one."),
    _r(r"^[a-z]:/system volume information$", "tool",
       "Punkty przywracania systemu i dane usług dysku.", "System Restore points and disk service data.",
       "Ile miejsca mogą zająć, ustawisz w Ochronie systemu (sysdm.cpl > Ochrona systemu > Konfiguruj).",
       "Set how much they may use in System Protection (sysdm.cpl > System Protection > Configure)."),
    _r(r"^[a-z]:/\$recycle\.bin$", "cleanup",
       "Kosz.", "The Recycle Bin.",
       "Opróżnisz go w Oczyszczaniu. Tego nie da się cofnąć.", "Empty it in Cleanup. It cannot be undone.", "cleanup"),
    _r(r"/steamapps/common$", "app",
       "Zainstalowane gry ze Steama.", "Games installed from Steam.",
       "Gry odinstalujesz w Steamie (prawy przycisk > Zarządzaj > Odinstaluj). Samo usunięcie folderu zostawi grę w bibliotece.",
       "Uninstall games in Steam (right-click > Manage > Uninstall). Deleting the folder leaves the game in the library."),
    _r(r"/steamapps/shadercache$", "cleanup",
       "Shadery gier zapisane przez Steam.", "Game shaders Steam keeps.",
       "Czyści je Oczyszczanie, w grupie Gry, z podziałem na gry.", "Cleanup clears them, in the Games group, per game.", "cleanup"),
    _r(r"/steamapps/(downloading|temp)$", "cleanup",
       "Niedokończone pobrania Steama.", "Unfinished Steam downloads.",
       "Steam usuwa je po zakończeniu pobierania. Jeśli pobierania nie ma, wyczyść pamięć pobierania w Ustawieniach Steama.",
       "Steam removes them when a download finishes. If none is running, clear the download cache in Steam's settings."),
    _r(r"^[a-z]:/program files( \(x86\))?$", "app",
       "Zainstalowane programy.", "Installed programs.",
       "Programy odinstalujesz w Ustawienia > Aplikacje. Samo usunięcie folderu zostawia resztki w systemie.",
       "Uninstall programs in Settings > Apps. Deleting a folder leaves the rest behind."),
    _r(r"^[a-z]:/programdata$", "system",
       "Wspólne dane programów: licencje, bazy i ustawienia dla wszystkich kont.",
       "Shared program data: licences, databases and settings for all accounts.",
       "Nie usuwaj całych folderów. Sprawdź, który program zajmuje najwięcej, i uporządkuj go w nim samym.",
       "Do not delete whole folders. See which program uses the most and tidy it from inside that program."),
    _r(r"^[a-z]:/users$", "yours",
       "Konta użytkowników i ich pliki.", "User accounts and their files.",
       "Otwórz swoje konto, żeby zobaczyć, co zajmuje najwięcej.", "Open your account to see what takes the most."),
    _r(r"^[a-z]:/users/[^/]+/appdata$", "app",
       "Dane i pamięć podręczna programów Twojego konta.", "Program data and caches of your account.",
       "Bezpieczne części czyści Oczyszczanie. Folder odinstalowanego programu możesz usunąć sam.",
       "Cleanup handles the safe parts. A folder of an uninstalled program you may delete yourself.", "cleanup"),
    _r(r"/appdata/local/temp$", "cleanup",
       "Twój folder TEMP: resztki instalatorów i programów.", "Your TEMP folder: leftovers of installers and programs.",
       "Czyści go Oczyszczanie.", "Cleanup clears it.", "cleanup"),
    _r(r"/appdata/local/packages$", "app",
       "Dane aplikacji ze Sklepu Microsoft.", "Data of Microsoft Store apps.",
       "Zmniejszysz je, odinstalowując nieużywane aplikacje albo resetując aplikację w Ustawienia > Aplikacje.",
       "Shrink it by uninstalling unused apps or resetting an app in Settings > Apps."),
    _r(r"\.vhdx$", "tool",
       "Dysk wirtualny (WSL, Docker albo maszyna wirtualna). Rośnie i sam się nie zmniejsza.",
       "A virtual disk (WSL, Docker or a virtual machine). It grows and never shrinks by itself.",
       "Po usunięciu danych w środku trzeba go skompaktować: „wsl --shutdown”, potem w diskpart „compact vdisk”.",
       "After deleting data inside, compact it: \"wsl --shutdown\", then \"compact vdisk\" in diskpart."),
    _r(r"^[a-z]:/users/[^/]+$", "yours",
       "Twoje konto: dokumenty, pulpit, pobrane i dane programów (AppData).",
       "Your account: documents, desktop, downloads and program data (AppData).",
       "Otwórz, żeby zobaczyć, który folder rośnie.", "Open it to see which folder grows."),
    _r(r"/downloads$", "yours",
       "Pobrane pliki.", "Downloaded files.",
       "Duże i stare pliki z Pobranych Oczyszczanie przeniesie do Kosza, gdy je zaznaczysz.",
       "Cleanup moves big, old downloads to the Recycle Bin when you tick them.", "cleanup"),
    _r(r"/onedrive[^/]*$", "yours",
       "Pliki synchronizowane z OneDrive.", "Files synced with OneDrive.",
       "Prawy przycisk > „Zwolnij miejsce” zostawia plik w chmurze i zwalnia dysk.",
       "Right-click > \"Free up space\" keeps the file in the cloud and frees the disk."),
    _r(r"/(documents|pictures|videos|music|desktop|dokumenty|obrazy|wideo|muzyka|pulpit)$", "yours",
       "Twoje pliki.", "Your files.",
       "Nic tu nie usuwam. Przejrzyj największe pliki niżej.", "I delete nothing here. Look at the biggest files below."),
    _r(r"/node_modules$", "app",
       "Zależności projektu JavaScript.", "Dependencies of a JavaScript project.",
       "Odtworzy je „npm install”. W starych projektach możesz je usunąć.",
       "\"npm install\" brings them back. In old projects you can delete them."),
    _r(r"/(npm-cache|\.gradle|pip/cache|nuget/v3-cache)$", "cleanup",
       "Pamięć podręczna narzędzi programisty.", "A developer tool cache.",
       "Czyści ją Oczyszczanie, w grupie Dla programistów (nie jest zaznaczana sama).",
       "Cleanup clears it, in the For developers group (never ticked by itself).", "cleanup"),
    _r(r"^[a-z]:/nvidia$|^[a-z]:/amd$", "cleanup",
       "Rozpakowane instalatory sterowników karty. Sterownik działa bez nich.",
       "Unpacked graphics driver installers. The driver works without them.",
       "Czyści je Oczyszczanie (jako administrator).", "Cleanup removes them (as administrator).", "cleanup"),
    _r(r"/\$recycle\.bin/", "cleanup",
       "Plik w Koszu.", "A file in the Recycle Bin.",
       "Zniknie po opróżnieniu Kosza w Oczyszczaniu.", "It goes when you empty the Recycle Bin in Cleanup.", "cleanup"),
    _r(r"/\.git$|/\.git/objects/pack/[^/]+$", "app",
       "Historia repozytorium Git.", "The history of a Git repository.",
       "„git gc” ją zagęści. Usuwaj tylko razem z projektem, którego już nie potrzebujesz.",
       "\"git gc\" packs it. Delete it only with a project you no longer need."),
    _r(r"\.(zip|rar|7z|msi|exe)$", "yours",
       "Archiwum albo instalator.", "An archive or an installer.",
       "Po rozpakowaniu albo instalacji zwykle nie jest już potrzebny.",
       "Once unpacked or installed, it is usually no longer needed."),
    _r(r"\.(iso|img)$", "yours",
       "Obraz płyty lub dysku.", "A disc or disk image.",
       "Jeśli system albo program z obrazu już masz, plik nie jest potrzebny.",
       "If you already installed what it holds, the file is not needed."),
]


def _norm(path: str) -> str:
    return path.replace("\\", "/").rstrip("/").lower()


_STEAM_LIB = _r(r"$^", "app",
                "Biblioteka gier Steam (gry, ich pobrania i shadery).",
                "A Steam game library (games, their downloads and shaders).",
                "Gry odinstalujesz w Steamie. Bibliotekę przeniesiesz na inny dysk w Ustawienia > Magazyn w Steamie.",
                "Uninstall games in Steam. Move the library to another drive in Steam > Settings > Storage.")


def explain(path: str) -> dict | None:
    p = _norm(path)
    for rx, kind, what, act, action in RULES:
        if rx.search(p):
            return {"kind": kind, "what": what, "act": act, "action": action}
    # a folder holding "steamapps" is a Steam library, whatever its name
    try:
        if os.path.isdir(os.path.join(path, "steamapps")):
            _rx, kind, what, act, action = _STEAM_LIB
            return {"kind": kind, "what": what, "act": act, "action": action}
    except Exception:
        pass
    return None


# ── memory ───────────────────────────────────────────────────────────────
def _path():
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "disk_usage.json")


def save(result: dict) -> None:
    try:
        from utils.prefs_io import save_json
        save_json(_path(), result, indent=0)
    except Exception:
        pass


def last() -> dict | None:
    try:
        from utils.prefs_io import load_json
        r = load_json(_path(), None)
        if isinstance(r, dict) and r.get("tree"):
            r["big_files"] = [tuple(x) for x in r.get("big_files") or []]
            return r
    except Exception:
        pass
    return None


def top_summary(result: dict, n: int = 3) -> list:
    """[(name, size, kind)] of the biggest top-level entries, for hck_GPT
    (folder names under the root only, no deeper paths)."""
    out = []
    for p, s, _d in children(result)[:n]:
        e = explain(p)
        out.append((os.path.basename(p.rstrip("\\/")) or p, s, e["kind"] if e else None))
    return out
