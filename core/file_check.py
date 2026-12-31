"""
core/file_check.py - a quick check of one file or folder (2.1.0, Marcin 24.12)
==============================================================================
What "Ask hck_GPT" in the Explorer menu shows under the answer:

    quick(path, lang)  at once (well under a second): what it is, dates, size,
                       the file's own description and company, whether the
                       program library knows it, odd places
    slow(path)         a few seconds, on a thread: the digital signature,
                       whether it runs now, whether it starts with Windows

A quick check, not an antivirus, and the popup says so. A file can call itself
anything: the description and the company are told as "according to the file";
only a valid signature says who really made it. Reading never changes the file
and nothing here goes online (the signature check is Windows' own, offline
first).
"""
from __future__ import annotations

import os
import re
import time

PE = {".exe", ".dll", ".sys", ".msi", ".scr", ".cpl", ".ocx", ".com"}
SCRIPTS = {".bat", ".cmd", ".ps1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".hta", ".reg", ".lnk", ".scr", ".pif"}
_DOCS = {".pdf", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt", ".jpg", ".jpeg", ".png", ".gif", ".mp3",
         ".mp4", ".zip", ".rar", ".7z"}

# what a file type is, in one line (the extension only: the content is never opened)
_TYPES = {
    ".pdf": ("Dokument PDF.", "A PDF document."),
    ".doc": ("Dokument Worda.", "A Word document."), ".docx": ("Dokument Worda.", "A Word document."),
    ".xls": ("Arkusz Excela.", "An Excel sheet."), ".xlsx": ("Arkusz Excela.", "An Excel sheet."),
    ".csv": ("Tabela w tekście (CSV).", "A table as text (CSV)."),
    ".ppt": ("Prezentacja PowerPointa.", "A PowerPoint presentation."), ".pptx": ("Prezentacja PowerPointa.", "A PowerPoint presentation."),
    ".txt": ("Zwykły tekst.", "Plain text."), ".log": ("Dziennik programu (tekst).", "A program's log (text)."),
    ".md": ("Tekst z formatowaniem (Markdown).", "Formatted text (Markdown)."),
    ".json": ("Dane albo ustawienia programu (JSON).", "A program's data or settings (JSON)."),
    ".ini": ("Ustawienia programu.", "A program's settings."), ".cfg": ("Ustawienia programu.", "A program's settings."),
    ".jpg": ("Zdjęcie.", "A photo."), ".jpeg": ("Zdjęcie.", "A photo."), ".png": ("Obraz.", "An image."),
    ".gif": ("Obraz albo animacja.", "An image or an animation."), ".webp": ("Obraz.", "An image."),
    ".mp4": ("Film.", "A video."), ".mkv": ("Film.", "A video."), ".mov": ("Film.", "A video."), ".avi": ("Film.", "A video."),
    ".mp3": ("Muzyka.", "Music."), ".wav": ("Dźwięk.", "Sound."), ".flac": ("Muzyka.", "Music."),
    ".zip": ("Archiwum ZIP: kilka plików w jednym.", "A ZIP archive: several files in one."),
    ".rar": ("Archiwum RAR.", "A RAR archive."), ".7z": ("Archiwum 7-Zip.", "A 7-Zip archive."),
    ".iso": ("Obraz płyty.", "A disc image."),
    ".msi": ("Instalator programu.", "A program installer."),
    ".dll": ("Biblioteka: kawałek programu, sama się nie uruchamia.", "A library: a piece of a program, it does not run on its own."),
    ".sys": ("Sterownik.", "A driver."),
    ".lnk": ("Skrót.", "A shortcut."),
    ".py": ("Skrypt w Pythonie.", "A Python script."),
    ".bat": ("Skrypt poleceń Windows.", "A Windows command script."), ".cmd": ("Skrypt poleceń Windows.", "A Windows command script."),
    ".ps1": ("Skrypt PowerShella.", "A PowerShell script."),
    ".vbs": ("Skrypt VBScript.", "A VBScript script."), ".js": ("Skrypt JavaScript.", "A JavaScript script."),
    ".reg": ("Zmiany do rejestru Windows.", "Changes for the Windows registry."),
    ".torrent": ("Plik do pobrania przez torrent.", "A file for a torrent download."),
    ".html": ("Strona internetowa zapisana na dysku.", "A web page saved on the disk."),
    ".ttf": ("Czcionka.", "A font."), ".otf": ("Czcionka.", "A font."),
    ".db": ("Baza danych programu.", "A program's database."), ".sqlite": ("Baza danych programu.", "A program's database."),
    ".tmp": ("Plik tymczasowy.", "A temporary file."),
}

# well-known folders, by name (lower case)
_FOLDERS = {
    "windows": ("Folder Windows: sam system. Niczego tu nie usuwaj ręcznie.", "The Windows folder: the system itself. Do not delete anything here by hand."),
    "system32": ("Serce Windows: programy i biblioteki systemu.", "The heart of Windows: the system's programs and libraries."),
    "syswow64": ("Część Windows dla programów 32-bitowych.", "The part of Windows for 32-bit programs."),
    "winsxs": ("Magazyn składników Windows. Wygląda na ogromny, ale wiele plików liczy się podwójnie. Czyści go tylko Windows.",
               "The Windows component store. It looks huge, but many files are counted twice. Only Windows cleans it."),
    "program files": ("Tu instalują się programy 64-bitowe.", "Where 64-bit programs install."),
    "program files (x86)": ("Tu instalują się programy 32-bitowe.", "Where 32-bit programs install."),
    "programdata": ("Wspólne dane programów, dla wszystkich kont.", "Programs' shared data, for every account."),
    "appdata": ("Ustawienia i dane programów dla Twojego konta (folder ukryty).", "Programs' settings and data for your account (a hidden folder)."),
    "roaming": ("Ustawienia programów, które mogą wędrować z kontem.", "Program settings that can travel with your account."),
    "local": ("Dane programów tylko na tym komputerze: pamięć podręczna, aktualizacje.", "Program data for this PC only: caches, updates."),
    "locallow": ("Dane programów o niskich uprawnieniach, często gier i przeglądarek.", "Data of low-permission programs, often games and browsers."),
    "temp": ("Pliki tymczasowe. Większość można bezpiecznie usunąć (Centrum zdrowia to zrobi).", "Temporary files. Most can go safely (the Health Center does it)."),
    "downloads": ("Pobrane pliki. Często rośnie latami: warto przejrzeć.", "Downloaded files. It often grows for years: worth a look."),
    "pobrane": ("Pobrane pliki. Często rośnie latami: warto przejrzeć.", "Downloaded files. It often grows for years: worth a look."),
    "documents": ("Twoje dokumenty.", "Your documents."), "dokumenty": ("Twoje dokumenty.", "Your documents."),
    "desktop": ("Pulpit.", "The desktop."), "pulpit": ("Pulpit.", "The desktop."),
    "pictures": ("Twoje obrazy i zdjęcia.", "Your pictures and photos."), "obrazy": ("Twoje obrazy i zdjęcia.", "Your pictures and photos."),
    "music": ("Twoja muzyka.", "Your music."), "muzyka": ("Twoja muzyka.", "Your music."),
    "videos": ("Twoje filmy.", "Your videos."), "wideo": ("Twoje filmy.", "Your videos."),
    "onedrive": ("Folder OneDrive: pliki zsynchronizowane z chmurą Microsoftu.", "The OneDrive folder: files synced with Microsoft's cloud."),
    "prefetch": ("Windows zapamiętuje tu, jak szybciej uruchamiać programy. Nie trzeba czyścić.", "Windows remembers how to start programs faster. No need to clean it."),
    "softwaredistribution": ("Pobrane aktualizacje Windows.", "Downloaded Windows updates."),
    "driverstore": ("Magazyn sterowników Windows.", "The Windows driver store."),
    "$recycle.bin": ("Kosz.", "The Recycle Bin."),
    "system volume information": ("Punkty przywracania i dane systemu. Dostęp ma tylko Windows.", "Restore points and system data. Only Windows has access."),
    "node_modules": ("Biblioteki projektu w JavaScripcie. Da się je pobrać od nowa (npm install).", "A JavaScript project's libraries. They can be downloaded again (npm install)."),
    ".git": ("Historia projektu w Gicie. Usunięcie kasuje całą historię zmian.", "A project's Git history. Deleting it erases the whole history."),
    "__pycache__": ("Pamięć podręczna Pythona. Można usunąć, wróci sama.", "Python's cache. It can go, it comes back by itself."),
    ".venv": ("Środowisko Pythona dla projektu. Da się odtworzyć.", "A project's Python environment. It can be made again."),
    "venv": ("Środowisko Pythona dla projektu. Da się odtworzyć.", "A project's Python environment. It can be made again."),
    "steamapps": ("Gry ze Steama.", "Steam games."),
    "steamlibrary": ("Biblioteka gier Steama.", "A Steam game library."),
    "packages": ("Aplikacje ze Sklepu albo paczki programów.", "Store apps or program packages."),
}
_RESERVED = re.compile(r"^(con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(\..*)?$", re.I)


def _t(lang, pl, en):
    return en if lang == "en" else pl


def _lang(lang):
    if lang in ("pl", "en"):
        return lang
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def long_path(path: str) -> str:
    """The \\\\?\\ form: Windows then takes the name as it is, however long
    and however odd (a trailing dot, CON, NUL)."""
    p = path.replace("/", "\\")
    if p.startswith("\\\\?\\"):
        return p
    if p.startswith("\\\\"):
        return "\\\\?\\UNC\\" + p[2:]
    if not re.match(r"^[A-Za-z]:\\", p):
        p = os.path.join(os.getcwd(), p)
    # normpath would drop a trailing dot or space of the name: only the folders go through it
    head, tail = os.path.split(p)
    return "\\\\?\\" + (os.path.join(os.path.normpath(head), tail) if tail else os.path.normpath(p))


def shortcut_target(path: str) -> str:
    try:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()
        return str(win32com.client.Dispatch("WScript.Shell").CreateShortcut(path).TargetPath or "")
    except Exception:
        return ""


def version_info(path: str) -> dict:
    """The file's own words: description, company, product, version."""
    out = {}
    try:
        import win32api
        lp = long_path(path)
        lang, cp = win32api.GetFileVersionInfo(lp, r"\VarFileInfo\Translation")[0]
        for k, name in (("description", "FileDescription"), ("company", "CompanyName"),
                        ("product", "ProductName"), ("version", "ProductVersion")):
            try:
                v = str(win32api.GetFileVersionInfo(lp, rf"\StringFileInfo\{lang:04x}{cp:04x}" + "\\" + name) or "").strip()
                if v:
                    out[k] = v
            except Exception:
                continue
    except Exception:
        pass
    return out


def _stat(path):
    try:
        return os.stat(long_path(path))
    except OSError:
        try:
            return os.lstat(long_path(path))
        except OSError:
            return None


def _env_dirs():
    e = os.environ.get
    home = os.path.expanduser("~")
    return {
        "temp": [x for x in (e("TEMP"), e("TMP"), os.path.join(e("WINDIR") or r"C:\Windows", "Temp")) if x],
        "windows": e("WINDIR") or r"C:\Windows",
        "roaming": e("APPDATA") or os.path.join(home, "AppData", "Roaming"),
        "local": e("LOCALAPPDATA") or os.path.join(home, "AppData", "Local"),
        "public": os.path.join(os.path.dirname(home), "Public"),
        "programdata": e("PROGRAMDATA") or r"C:\ProgramData",
        "program_files": [x for x in (e("ProgramFiles"), e("ProgramFiles(x86)"), e("ProgramW6432")) if x],
    }


def _under(path: str, folder: str) -> bool:
    if not folder:
        return False
    p, f = os.path.normcase(os.path.abspath(path)), os.path.normcase(os.path.abspath(folder)).rstrip("\\")
    return p == f or p.startswith(f + "\\")


def odd_places(path: str, kind: str, lang: str) -> list:
    """Warnings worth a second look. Not a verdict: an installer in Temp is
    normal while it installs."""
    if kind != "file":
        return []
    name = os.path.basename(path)
    low, ext = name.lower(), os.path.splitext(name)[1].lower()
    runs = ext in PE or ext in SCRIPTS
    out = []
    d = _env_dirs()
    if runs and any(_under(path, t) for t in d["temp"]):
        out.append(_t(lang, "Program albo skrypt w folderze tymczasowym. Instalatory robią tak na chwilę, ale tak samo działa część szkodliwych programów.",
                      "A program or a script in a temporary folder. Installers do this for a moment, and so does some malware."))
    elif runs and ext in PE and (os.path.normcase(os.path.dirname(path)) in (os.path.normcase(d["roaming"]), os.path.normcase(d["local"]),
                                                                            os.path.normcase(d["programdata"]), os.path.normcase(d["public"]))):
        out.append(_t(lang, "Program leży luzem w folderze danych, a nie we własnym. Zwykłe programy tak nie robią.",
                      "A program lies loose in a data folder instead of its own. Ordinary programs do not do that."))
    parts = low.split(".")
    if len(parts) >= 3 and "." + parts[-1] in PE | SCRIPTS and "." + parts[-2] in _DOCS:
        out.append(_t(lang, f"Podwójne rozszerzenie: wygląda jak .{parts[-2]}, a naprawdę to .{parts[-1]}. Klasyczny sposób na podszycie się pod dokument.",
                      f"A double extension: it looks like .{parts[-2]}, but it really is .{parts[-1]}. The classic way to pass for a document."))
    if "\u202e" in name:
        out.append(_t(lang, "Nazwa zawiera znak odwracający tekst: prawdziwe rozszerzenie jest ukryte.",
                      "The name hides its real extension with a right-to-left character."))
    return out


def _odd_name(name: str) -> list:
    out = []
    if _RESERVED.match(name):
        out.append("reserved")
    if name.endswith((".", " ")):
        out.append("trailing")
    return out


def _folder_answer(path: str, lang: str) -> tuple:
    """(title, what) for a folder."""
    name = os.path.basename(path.rstrip("\\/")) or path
    low = name.lower()
    known = _FOLDERS.get(low)
    if known:
        return name, _t(lang, *known)
    try:
        with os.scandir(long_path(path)) as it:
            items = list(it)
    except OSError:
        return name, _t(lang, "Folder, do którego nie mam dostępu.", "A folder I cannot open.")
    exes = [e.name for e in items if e.name.lower().endswith(".exe")]
    for exe in exes[:12]:
        try:
            from core.what_is import look
            c = look(exe, os.path.join(path, exe), lang)
            if c.get("known") or c.get("vendor"):
                title = c["title"]
                return name, _t(lang, f"Folder programu {title}.", f"The folder of {title}.") + (" " + c["what"] if c.get("what") and c.get("known") else "")
        except Exception:
            break
    dirs = sum(1 for e in items if e.is_dir(follow_symlinks=False))
    files = len(items) - dirs
    d = _env_dirs()
    if any(_under(path, p) for p in d["program_files"]):
        return name, _t(lang, "Folder w Program Files: tu instalują się programy.", "A folder in Program Files: where programs install.")
    if _under(path, d["roaming"]) or _under(path, d["local"]):
        return name, _t(lang, "Folder z danymi albo ustawieniami programu.", "A folder with a program's data or settings.")
    return name, _t(lang, f"Zwykły folder: {files} plików i {dirs} folderów w środku.", f"An ordinary folder: {files} files and {dirs} folders inside.")


def quick(path: str, lang: str | None = None) -> dict:
    """Everything that is fast. kind: file | folder | shortcut | missing | place."""
    lang = _lang(lang)
    path = (path or "").strip().strip('"')
    out = {"path": path, "name": os.path.basename(path.rstrip("\\/")) or path, "kind": "missing", "lang": lang,
           "title": "", "what": "", "verdict": "", "level": "unknown", "known": False, "odd": [], "names": [],
           "created": None, "modified": None, "size": None, "info": {}, "target": ""}
    if not path:
        out["kind"] = "place"
        return out
    st = _stat(path)
    if st is None:
        out["what"] = _t(lang, "Tego pliku już nie ma albo nie mam do niego dostępu.", "This file is gone, or I cannot open it.")
        return out
    import stat as _s
    is_dir = _s.S_ISDIR(st.st_mode)
    out["created"] = getattr(st, "st_birthtime", None) or st.st_ctime
    out["modified"] = st.st_mtime
    out["names"] = _odd_name(out["name"])
    if is_dir:
        out["kind"] = "folder"
        out["title"], out["what"] = _folder_answer(path, lang)
        out["question"] = _t(lang, f"Co to za folder: {out['title']}?", f"What is this folder: {out['title']}?")
        return out
    out["size"] = st.st_size
    ext = os.path.splitext(out["name"])[1].lower()
    real = path
    if ext == ".lnk":
        out["kind"] = "shortcut"
        out["target"] = shortcut_target(path)
        real = out["target"] or path
        ext = os.path.splitext(real)[1].lower()
    else:
        out["kind"] = "file"
    if ext in PE and os.path.isfile(long_path(real)):
        out["info"] = version_info(real)
    if ext in (".exe", ".dll", ".sys", ".scr", ".com"):
        try:
            from core.what_is import look
            c = look(os.path.basename(real), real, lang)
            out.update(title=c["title"], what=c["what"], verdict=c["verdict"], level=c["level"], known=c["known"])
            if not out["known"] and out["info"].get("product"):
                out["title"] = out["info"]["product"]
        except Exception:
            out["title"] = os.path.basename(real)
    else:
        typ = _TYPES.get(ext)
        out["title"] = os.path.basename(real) if out["kind"] == "shortcut" and real != path else out["name"]
        out["what"] = _t(lang, *typ) if typ else _t(lang, "Plik, którego rodzaju nie rozpoznaję po rozszerzeniu.",
                                                    "A file whose kind I do not know from its extension.")
        if ext in SCRIPTS and ext != ".lnk":
            out.update(level="off", verdict=_t(lang, "Otwarcie go wykonuje polecenia. Uruchamiaj tylko, jeśli wiesz, skąd pochodzi.",
                                                     "Opening it runs commands. Run it only if you know where it came from."))
    if out["kind"] == "shortcut":
        out["what"] = (_t(lang, f"Skrót do: {out['target']}.", f"A shortcut to: {out['target']}.") if out["target"] else
                       _t(lang, "Skrót, który nigdzie nie prowadzi.", "A shortcut that leads nowhere.")) + (" " + out["what"] if out["what"] else "")
    out["odd"] = odd_places(real, "file", lang)
    if out["odd"] and out["level"] != "warn":
        out["level"] = "warn"
    title = out["title"] or out["name"]
    if out["kind"] == "shortcut" or ext in PE:
        out["question"] = _t(lang, f"Co to jest {title}?", f"What is {title}?")
    else:
        out["question"] = _t(lang, f"Co to za plik: {out['name']}?", f"What is this file: {out['name']}?")
    return out


def _running(exe_path: str):
    try:
        import psutil
        want = os.path.normcase(os.path.abspath(exe_path))
        name = os.path.basename(want)
        for p in psutil.process_iter(["name"]):
            try:
                if (p.info["name"] or "").lower() != name:
                    continue
                if os.path.normcase(p.exe()) == want:
                    return True
            except Exception:
                continue
        return False
    except Exception:
        return None


def _in_startup(exe_path: str):
    try:
        from core import startup_state
        ents = startup_state.read()
        if ents is None:
            return None
        want = os.path.normcase(exe_path)
        name = os.path.basename(want)
        for e in ents:
            exe = os.path.normcase(str(e.get("exe") or ""))
            if exe and (exe == want or (os.path.basename(exe) == name and "\\" not in exe)):
                return bool(startup_state.is_on(e))
        return False
    except Exception:
        return None


def signature(path: str) -> tuple:
    """(status, publisher): Valid | NotSigned | NotTrusted | HashMismatch | Unknown | Error.
    The same PowerShell check as Process Guard, without touching its cache file."""
    try:
        from core.process_guard import ProcessGuard
        return ProcessGuard._powershell_authenticode(path)
    except Exception:
        return "Unknown", ""


def slow(q: dict) -> dict:
    """The answers that take seconds. Asked only for programs and scripts."""
    real = q.get("target") or q.get("path") or ""
    ext = os.path.splitext(real)[1].lower()
    out = {"signature": None, "running": None, "startup": None}
    if q.get("kind") not in ("file", "shortcut") or not real:
        return out
    if ext in PE or ext in (".ps1",):
        out["signature"] = signature(real)
    if ext == ".exe":
        out["running"] = _running(real)
        out["startup"] = _in_startup(real)
    return out


def when(ts, lang) -> str:
    if not ts:
        return "-"
    return time.strftime("%d.%m.%Y %H:%M" if lang == "pl" else "%Y-%m-%d %H:%M", time.localtime(ts))


def size_text(n, lang) -> str:
    if n is None:
        return ""
    for unit, k in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
        if n >= k:
            v = f"{n / k:.1f}"
            return (v.replace(".", ",") if lang == "pl" else v) + " " + unit
    return f"{n} B"
