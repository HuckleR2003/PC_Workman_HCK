"""
core/what_is.py - what is this program, and do I need it (2026-12-12)
=====================================================================
One answer for every place that shows a process or a startup entry:

    look("searchhost.exe", lang="pl") -> {
        "title":   "Windows Search",      the name a person would use
        "exe":     "searchhost.exe",
        "vendor":  "Microsoft Corporation",
        "what":    "Wyszukiwanie w Windows 11. ...",
        "level":   keep | fine | off | warn | unknown
        "verdict": "Zostaw: to część Windows.",
        "known":   True,                   in the process library
    }

The library (data/process_library.json) answers first. For a program it does
not know, the file says who made it: its own description and company name.
A file can claim any name, so that is told as "according to the file" and
never as "safe"; hck_GPT checks the signature on request.

A system name running from a folder outside Windows is the classic disguise.
core/process_guard.py knows it, and its warning wins over everything else.
"""
from __future__ import annotations

import os
import re
import time

_HARDWARE = ("nvidia", "advanced micro devices", "amd", "intel", "realtek", "asus", "micro-star", "msi", "corsair",
             "logitech", "razer", "steelseries", "nzxt", "mediatek", "gigabyte", "synaptics", "elan")
_NOT_IN = ("Nie ma go w bazie programów.", "Not in the program library.")
_OURS = {"pc workman hck.exe", "pc_workman_hck.exe", "pcworkman.exe", "pc_workman.exe", "pc workman hck"}
_PYTHON = {"python.exe", "pythonw.exe", "py.exe", "startup.py"}
_PART = re.compile(r"service|svc|server|helper|agent|updater?\b|host|handler|broker")
# a Microsoft Store app gives the Startup Manager a package name, not a file
_STORE = {"msicenter": "msi.centralserver.exe", "pcworkman": "pc workman hck.exe", "gamingapp": "xboxpcappft.exe",
          "yourphone": "phoneexperiencehost.exe", "crossdevice": "crossdeviceservice.exe", "msteams": "teams.exe"}
_STORE_TITLE = {"msicenter": "MSI Center", "gamingapp": "Xbox", "yourphone": "Phone Link", "msteams": "Microsoft Teams", "crossdevice": "Cross Device",
                "linkedinforwindows": "LinkedIn", "unityhub": "Unity Hub"}
_CACHE: dict = {}
TTL_S = 60


def look(name: str, path: str = "", lang: str = "pl", label: str = "") -> dict:
    """label: what a startup entry is called, when the card is for one."""
    key = (name, path, lang, label)
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < TTL_S:
        return dict(hit[1])
    out = _look(name, path, lang, label)
    if len(_CACHE) > 300:
        _CACHE.clear()
    _CACHE[key] = (time.time(), out)
    return dict(out)


def paths_of(exe: str) -> list:
    """Where the running copies of this program live. Names come from the
    system table; only these processes are asked, and a game or an anti-cheat
    never is."""
    out = []
    try:
        import psutil
        from core.game_detect import is_game
        from core.protected_processes import PROTECTED_KEYWORDS
        from utils.process_table import read
        low = exe.lower()
        if is_game(low) or any(k in low for k in PROTECTED_KEYWORDS):
            return []
        for pid, row in read().items():
            if pid > 4 and row[0].lower() == low:
                try:
                    p = psutil.Process(pid).exe()
                except Exception:
                    continue
                if p and p not in out:
                    out.append(p)
    except Exception:
        pass
    return out


def file_says(path: str) -> tuple:
    """(description, company) from the file itself, "" when it has none."""
    try:
        import win32api
        lang, cp = win32api.GetFileVersionInfo(path, r"\VarFileInfo\Translation")[0]

        def v(k):
            return str(win32api.GetFileVersionInfo(path, rf"\StringFileInfo\{lang:04x}{cp:04x}" + "\\" + k) or "").strip()
        return v("FileDescription"), v("CompanyName")
    except Exception:
        return "", ""


def _in_windows(path: str) -> bool:
    root = os.path.normcase(os.environ.get("SystemRoot") or r"C:\Windows") + os.sep
    return os.path.normcase(path or "").startswith(root)


_RUNNERS = {"mshta.exe", "wscript.exe", "cscript.exe", "regsvr32.exe", "certutil.exe", "bitsadmin.exe"}


def _look(name, path, lang, label):
    en = lang == "en"
    t = lambda pl, e: e if en else pl  # noqa: E731
    exe = (name or "").strip().strip('"').replace("/", "\\").rsplit("\\", 1)[-1]
    low = exe.lower()
    info = None
    startup = bool(label)
    label = re.sub(r"_?\{[0-9A-Fa-f-]{8,}.*|[ -]+S-1-5-.*", "", label or "").strip()    # "NvNodeLauncher_{B2FE1952-..."
    if not low and label.lower() in _STORE:
        exe = low = _STORE[label.lower()]
    try:
        from hck_gpt.process_library import process_library
        info = process_library.get_process_info(low) or (process_library.get_process_info(label) if label else None)
    except Exception:
        pass
    if not info and low:
        try:
            from core.game_library import known
            g = known(low)
            if g:
                info = {"name": g["name"], "category": "gaming", "safety": "safe", "description": "A game.", "description_pl": "Gra."}
        except Exception:
            pass
    info = info or {}
    out = {"title": info.get("name") or label or exe or "?", "exe": exe, "vendor": info.get("vendor") or "",
           "what": (info.get("description") if en else info.get("description_pl") or info.get("description")) or "",
           "level": "unknown", "verdict": "", "known": bool(info)}

    if startup and label.lower() in _STORE_TITLE:
        out["title"] = _STORE_TITLE[label.lower()]

    # a disguise first: it changes every other answer
    warn = _warning(low, path, t)
    if warn:
        out.update(level="warn", verdict=warn)
        return out
    if not info:
        _from_file(out, low, path, t)

    from core.recommendations import recommend, startup_entry_advice, why_text
    rec = recommend(low, label)
    action, why = rec["action"], rec["why"]
    if startup and action != "protected":
        _impact, what_to_do, why = startup_entry_advice(low, label)
        action = {"disable": "startup_off", "delay": "delay"}.get(what_to_do, "keep")
    said = why_text(why, lang) if why else ""
    vendor = out["vendor"].lower()
    if low in _OURS:
        out.update(level="keep", verdict=t("To ten program.", "This is the program you are looking at."))
    elif low in _PYTHON:
        out.update(level="fine", verdict=t("Zależy, jaki program w nim działa. PC Workman go nie zamyka.",
                                           "It depends on the program running in it. PC Workman does not close it."))
    elif info.get("safety") == "suspicious":
        out.update(level="warn", verdict=t("Uwaga: jeśli nie instalowałeś tego sam, sprawdź komputer antywirusem.",
                                           "Careful: if you did not install it yourself, scan the PC with an antivirus."))
    elif action == "protected":
        out.update(level="keep", verdict=t("Zostaw: gra tego wymaga.", "Leave it: the game needs it.") if _anticheat(low) else
                   t("Zostaw: to część Windows.", "Leave it: it is part of Windows."))
    elif action in ("startup_off", "delay"):
        out.update(level="off", verdict=t("Nie musi startować z Windows.", "It does not have to start with Windows.") + (" " + said if said else ""))
    elif action == "close_ok":
        out.update(level="off", verdict=said or t("Możesz go zamknąć.", "You can close it."))
    elif said:
        out.update(level="keep", verdict=said)
    elif info.get("category") == "security":
        out.update(level="keep", verdict=t("Zostaw: chroni komputer.", "Leave it: it protects the PC."))
    elif low in _RUNNERS:
        # part of Windows, and the way many infections start (2026-12-13)
        out.update(level="fine", verdict=t("To część Windows. Ważne jest to, co go uruchomiło: jeśli nie wiesz, sprawdź komputer antywirusem.",
                                           "It is part of Windows. What started it is what matters: if you do not know, scan the PC."))
    elif info.get("category") == "remote" and info.get("safety") == "caution":
        out.update(level="off", verdict=t("Zostaw tylko, jeśli sam z niego korzystasz albo ustawił go Twój dział IT.",
                                          "Keep it only if you use it yourself or your IT department set it up."))
    elif info.get("category") == "system" and "microsoft" in (vendor or "microsoft"):
        out.update(level="keep", verdict=t("Zostaw: to część systemu.", "Leave it: it is part of the system."))
    elif info.get("category") == "system":
        out.update(level="keep", verdict=t("Od producenta sprzętu. Zostaw, jeśli korzystasz z jego funkcji.",
                                           "From the maker of your hardware. Leave it if you use its functions."))
    elif info and any(h in vendor.split() or (len(h) > 4 and h in vendor) for h in _HARDWARE) and info.get("category") != "gaming":
        out.update(level="keep", verdict=t("Od producenta sprzętu. Zostaw, jeśli korzystasz z jego funkcji.",
                                           "From the maker of your hardware. Leave it if you use its functions."))
    elif info.get("description_pl") == "Gra.":
        out.update(level="fine", what="" if not en else out["what"],
                   verdict=t("To gra. Zamknij ją, gdy skończysz grać.", "A game. Close it when you finish playing."))
    elif info and _PART.search(f"{low} {out['title'].lower()}"):
        out.update(level="fine", verdict=t("Część większego programu. Zostaw, jeśli go używasz.",
                                           "Part of a bigger program. Leave it if you use that program."))
    elif info and startup:
        out.update(level="fine", verdict=t("Zwykły program: może zostać w autostarcie, jeśli używasz go codziennie.",
                                           "An ordinary program: it can stay in startup if you use it every day."))
    elif info:
        out.update(level="fine", verdict=t("Zwykły program: zamknij go, gdy go nie używasz.",
                                           "An ordinary program: close it when you are not using it."))
    if not info and out["level"] in ("off", "keep") and out["what"] == t(*_NOT_IN):
        out["what"] = ""                        # the verdict already says what it is
    return out


def _anticheat(low: str) -> bool:
    from core.protected_processes import PROTECTED_KEYWORDS, SYSTEM_CRITICAL
    return low not in SYSTEM_CRITICAL and (any(k in low for k in PROTECTED_KEYWORDS) or low not in _system_names())


def _system_names() -> set:
    try:
        from hck_gpt.process_library import process_library
        return {k for k, v in process_library.processes.items() if v.get("category") == "system"}
    except Exception:
        return set()


def _warning(low: str, path: str, t) -> str:
    try:
        from core.process_guard import _CRITICAL_SYSTEM, process_guard
        for p in ([path] if path else paths_of(low) if low in _CRITICAL_SYSTEM else [""]):
            f = process_guard.analyze(low, exe=p)
            if f.verdict not in ("danger", "suspicious"):
                continue
            if low in _CRITICAL_SYSTEM:
                return t(f"Uwaga: tak nazywa się część Windows, ale ten plik działa z innego folderu: {p}. Sprawdź komputer antywirusem.",
                         f"Careful: this is the name of a Windows part, but the file runs from another folder: {p}. Scan the PC with an antivirus.")
            return t("Uwaga: nazwa albo folder tego programu wygląda podejrzanie. Zapytaj hck_GPT, sprawdzi podpis.",
                     "Careful: the name or the folder of this program looks suspicious. Ask hck_GPT, it checks the signature.")
    except Exception:
        pass
    return ""


def _from_file(out, low, path, t):
    found = [path] if path and os.path.isfile(path) else paths_of(low)
    what, who = file_says(found[0]) if found else ("", "")
    if what and what.lower() not in (low, low[:-4]):
        out["title"] = what if out["title"].lower() in (low, low[:-4]) else out["title"]
    out["vendor"] = who
    if found and _in_windows(found[0]) and "microsoft" in who.lower():
        out.update(what=t("Część Windows albo jego sterowników.", "Part of Windows or its drivers.") + (f" {what}." if what else ""),
                   level="keep", verdict=t("Zostaw, jeśli nie wiesz, do czego służy.", "Leave it if you do not know what it is for."))
        return
    if what or who:
        says = ", ".join(x for x in (what, who) if x)
        out["what"] = t(f"Nie ma go w bazie programów. Według pliku: {says}.", f"Not in the program library. According to the file: {says}.")
    else:
        out["what"] = t("Nie ma go w bazie programów, a plik nic o sobie nie mówi.", "Not in the program library, and the file says nothing about itself.") if found else \
            t(*_NOT_IN)
    out["verdict"] = t("Nie wiem, czy jest potrzebny. hck_GPT sprawdzi jego podpis.", "I do not know whether you need it. hck_GPT can check its signature.")
