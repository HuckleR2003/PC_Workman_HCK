"""
core/unused_programs.py - what can I uninstall: size and last use (2026-12-12)
=============================================================================
Installed programs with the space they take and the last day they were used,
the longest unused and biggest first. PC Workman removes nothing here: the
window opens Windows' own list of installed apps.

The last use is the newest day known from three records, all read on this PC:

  Steam      LastPlayed in the game's manifest
  Windows    the UserAssist list: what the user opened from the desktop, the
             Start menu or the taskbar, with the date
  PC Workman which processes ran on which day

None of them sees everything, so a program in none of them is "not seen since
<the day the records begin>", never "never used". Programs that are used from
a command line or by other programs (Git, Java) get no such verdict at all,
and drivers, runtimes and parts of Windows are not on the list.
"""
from __future__ import annotations

import datetime as dt
import os
import re
import struct
import time

STALE_DAYS = 90            # not used for this long: worth a look
FRESH_DAYS = 30            # installed less than this ago: too early to say
_MB = 1024 * 1024

_NOT_A_PROGRAM = re.compile(
    r"redistribut|\bruntime\b|\bdriver(?! booster)|sterownik|\bsdk\b|\.net\b|framework|physx|openal\b|vulkan|webview|microsoft edge|update health|"
    r"^update for|xbox service|gameinput|clr types|compatibility|host service|meeting add-in|coreeditorfonts|visual c\+\+|prerequisit|"
    r"\bpawnio\b|windows kits|\bdirectx|microsoft update|codec|chipset|bluetooth|touchpad|firmware|realtek|security|antivirus|defender", re.I)
_BY_OTHERS = re.compile(r"^(git|node\.js|python|java|openjdk|ffmpeg|perl|ruby|go programming|cmake|mingw|msys2|docker|postgresql|mysql|"
                        r"wsl|windows subsystem|powershell|apache|php|rust|android studio platform|"
                        r"(microsoft )?visual studio (community|professional|enterprise|build tools|installer)|build tools)\b", re.I)
_UNINSTALLER = re.compile(r"unins|uninst|setup|install|crash|report|update|helper|redist|vc_?redist|dxsetup", re.I)
_INNER = {"bin", "64bit", "32bit", "x64", "x86", "win64", "binaries", "app", "application", "program", "ide", "common7", "current"}


# ── the records ───────────────────────────────────────────────────────────────
def windows_record() -> tuple:
    """({full path or shortcut name, lower: date}, first date) from UserAssist."""
    import codecs
    seen, first = {}, None
    try:
        import winreg
        base = r"Software\Microsoft\Windows\CurrentVersion\Explorer\UserAssist"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base) as root:
            guids = [winreg.EnumKey(root, i) for i in range(winreg.QueryInfoKey(root)[0])]
        for g in guids:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, base + "\\" + g + r"\Count") as k:
                for i in range(winreg.QueryInfoKey(k)[1]):
                    name, data, _t = winreg.EnumValue(k, i)
                    day = _filetime_day(data[60:68]) if isinstance(data, bytes) and len(data) >= 68 else None
                    if not day:
                        continue
                    first = min(first or day, day)
                    key = _known_folder(codecs.decode(name, "rot13")).lower()
                    key = os.path.basename(key)[:-4] if key.endswith(".lnk") else key
                    seen[key] = max(seen.get(key, day), day)
    except Exception:
        pass
    return seen, first


def _filetime_day(raw: bytes):
    n = struct.unpack("<Q", raw)[0]
    try:
        d = (dt.datetime(1601, 1, 1) + dt.timedelta(microseconds=n // 10)).date()
    except (OverflowError, ValueError):
        return None
    return d if dt.date(2010, 1, 1) <= d <= dt.date.today() + dt.timedelta(days=1) else None


def _known_folder(path: str) -> str:
    env = os.environ.get
    for guid, folder in (("{6D809377-6AF0-444B-8957-A3773F02200E}", env("ProgramW6432") or r"C:\Program Files"),
                         ("{7C5A40EF-A0FB-4BFC-874A-C0F2E0B9FA8E}", env("ProgramFiles(x86)") or r"C:\Program Files (x86)"),
                         ("{F38BF404-1D43-42F2-9305-67DE0B28FC23}", env("SystemRoot") or r"C:\Windows")):
        if path.upper().startswith(guid):
            return folder + path[len(guid):]
    return path


def our_record() -> tuple:
    """({exe, lower: date}, first date) from PC Workman's own history."""
    try:
        from core.process_history import _conn
        conn = _conn()
        if conn is None:
            return {}, None
        seen = {r[0]: dt.date.fromisoformat(r[1]) for r in conn.execute(
            "SELECT lower(process_name), MAX(date_str) FROM process_daily_stats GROUP BY lower(process_name)") if r[0] and r[1]}
        first = conn.execute("SELECT MIN(date_str) FROM process_daily_stats").fetchone()[0]
        start = dt.datetime.combine(dt.date.today(), dt.time()).timestamp()
        for (name,) in conn.execute("SELECT DISTINCT lower(process_name) FROM process_hourly_stats WHERE timestamp >= ?", (start,)):
            seen[name] = dt.date.today()
        return seen, dt.date.fromisoformat(first) if first else None
    except Exception:
        return {}, None


def steam_games() -> dict:
    """{app id: {"bytes", "last", "folder"}} from Steam's manifests."""
    out = {}
    try:
        from core.cleanup import steam_libraries
        for lib in steam_libraries():
            apps = os.path.join(lib, "steamapps")
            for f in os.listdir(apps) if os.path.isdir(apps) else []:
                if not (f.startswith("appmanifest_") and f.endswith(".acf")):
                    continue
                with open(os.path.join(apps, f), encoding="utf-8", errors="replace") as fh:
                    v = dict(re.findall(r'"(\w+)"\s+"([^"]*)"', fh.read()))
                last = int(v.get("LastPlayed") or 0)
                out[f[12:-4]] = {"bytes": int(v.get("SizeOnDisk") or 0), "last": dt.date.fromtimestamp(last) if last > 1e9 else None,
                                 "folder": os.path.join(apps, "common", v.get("installdir") or "?")}
    except Exception:
        pass
    return out


# ── the programs ──────────────────────────────────────────────────────────────
def _clean(path: str) -> str:
    path = os.path.expandvars((path or "").strip()).strip('"').split('"')[0]
    return os.path.normpath(re.sub(r",-?\d+$", "", path).replace("/", "\\")) if path else ""


def folder_of(p: dict) -> tuple:
    """(the program's own folder or "", gone). Gone: the entry names a folder
    or a file and it is not there any more, so the program was deleted without
    its uninstaller, or its drive is unplugged. A shared folder is not used."""
    tries, named = [_clean(p.get("folder"))], False
    for raw in (p.get("icon"), p.get("uninstall")):
        f = _clean(raw)
        cut = f.lower().find(".exe")
        f = f[:cut + 4] if cut > 0 else f
        # an .ico may sit in a folder of the launcher, so it counts only when
        # the entry names no folder of its own
        if os.path.splitext(f)[1] and (cut > 0 or not tries[0]) and "msiexec" not in f.lower():
            tries.append(os.path.dirname(f))
    for folder in tries:
        while folder and os.path.basename(folder).lower() in _INNER:
            folder = os.path.dirname(folder)
        if folder and _own(folder):
            named = True
            if os.path.isdir(folder):
                return folder, False
    return "", named


def _own(folder: str) -> bool:
    """False for a drive, Windows, Program Files, a profile folder: a size or
    a process from there would say nothing about one program."""
    low = os.path.normcase(folder).rstrip("\\")
    if len(low) <= 3 or "\\package cache" in low or "\\installer" in low or "steam\\games" in low or low.startswith("\\\\"):
        return False
    env = [os.environ.get(k) for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PUBLIC")]
    shared = {os.path.normcase(e).rstrip("\\") for e in env if e}
    shared |= {s + t for s in list(shared) for t in ("\\programs", "\\common files", "\\desktop", "\\microsoft")}
    win = os.path.normcase(os.environ.get("SystemRoot") or r"C:\Windows")
    return low not in shared and not low.startswith(win + "\\") and os.path.dirname(low) != os.path.normcase(os.path.dirname(os.environ.get("USERPROFILE") or r"C:\Users\x"))


def exes_in(folder: str, depth: int = 4, limit: int = 4000) -> set:
    out, todo, n = set(), [(folder, 0)], 0
    while todo and n < limit:
        d, lvl = todo.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    n += 1
                    if e.is_dir(follow_symlinks=False):
                        if lvl < depth and e.name.lower() != "steamapps" and not e.is_junction():
                            todo.append((e.path, lvl + 1))
                    elif e.name.lower().endswith(".exe") and not _UNINSTALLER.search(e.name):
                        out.add(e.name.lower())
        except OSError:
            continue
    return out


def programs(installed=None, steam=None, windows=None, ours=None, today=None) -> dict:
    """{"rows": [...], "since": first recorded day, "gone": [names whose files
    are not there any more]}. Sizes as Windows and Steam
    know them; measure() fills in the rest."""
    if installed is None:
        from core.system_footprint import installed_programs
        installed = installed_programs()
    steam = steam_games() if steam is None else steam
    (win, win_first), (own, own_first) = windows or windows_record(), ours or our_record()
    today = today or dt.date.today()
    since = min([d for d in (win_first, own_first) if d], default=None)
    rows, by_folder, gone = [], {}, []
    for p in installed:
        name = re.sub(r"\s+", " ", p["name"]).strip()
        if _NOT_A_PROGRAM.search(name) or name.lower().startswith("pc workman"):
            continue
        of_steam = p.get("key", "").startswith("Steam App ")
        app = steam.get(p["key"][10:]) if of_steam else None
        folder, is_gone = (app["folder"], False) if app else ("", True) if of_steam else folder_of(p)
        if is_gone:
            gone.append(name)
            continue
        if not folder and not app and not int(p.get("kb") or 0):
            continue                            # nothing is known but a name: a leftover entry
        row = {"name": name, "publisher": p.get("publisher", ""), "folder": folder, "steam": bool(app), "addons": 0,
               "bytes": app["bytes"] if app else int(p.get("kb") or 0) * 1024 or None, "exact": bool(app),
               "installed": _install_day(p.get("date"), folder), "by_others": bool(_BY_OTHERS.search(name)), "exes": []}
        twin = by_folder.get(os.path.normcase(folder)) if folder else None
        if twin is not None:                    # GOG lists every add-on as a program of its own
            twin["addons"] += 1
            if len(name) < len(twin["name"]):
                twin["name"] = name
            continue
        if folder:
            by_folder[os.path.normcase(folder)] = row
        exes = exes_in(folder) if folder else set()
        row["exes"] = sorted(exes)
        day, who = _last_use(row, exes, app, win, own)
        row.update(last=day, seen_by=who)
        rows.append(row)
    for r in rows:
        r["stale"] = is_stale(r, since, today)
    return {"rows": order(rows), "since": since, "gone": gone}


def _last_use(row, exes, app, win, own) -> tuple:
    found = [(app["last"], "steam")] if app and app["last"] else []
    root = os.path.normcase(row["folder"]) + "\\" if row["folder"] else None
    plain = re.sub(r"(\s+\(.*\)|\s+v?\d[\d.\-]*|\s+stable)+$", "", row["name"].lower()).strip()
    for k, d in win.items():
        if (root and os.path.normcase(k).startswith(root) and not _UNINSTALLER.search(os.path.basename(k))) or \
                (len(plain) > 3 and "\\" not in k and (k == plain or k.startswith(plain + " ") or k.endswith(" " + plain))):
            found.append((d, "windows"))
    # unity.exe, launcher.exe or game.exe may belong to another program too, but
    # then this one only looks used more recently: the safe side
    found += [(own[e], "pcw") for e in exes if e in own]
    return max(found) if found else (None, "")


def _install_day(raw: str, folder: str):
    try:
        return dt.datetime.strptime(str(raw), "%Y%m%d").date()
    except ValueError:
        pass
    try:
        return dt.date.fromtimestamp(os.path.getctime(folder)) if folder else None
    except OSError:
        return None


def is_stale(r: dict, since, today) -> bool:
    if r["by_others"] or (r["installed"] and (today - r["installed"]).days < FRESH_DAYS):
        return False
    if r["last"]:
        return (today - r["last"]).days >= STALE_DAYS
    # no record at all: only as old as the records, or as the program itself
    return bool(since and (today - max(since, r["installed"] or since)).days >= STALE_DAYS)


def order(rows: list) -> list:
    return sorted(rows, key=lambda r: (not r["stale"], -(r["bytes"] or 0), r["name"].lower()))


def measure(rows: list, on_row=None, stop=None, limit_s: float = 25.0) -> None:
    """The real size of every known folder: the number in the registry is
    written once, at installation, and many games write 2 MB or nothing."""
    folders = {os.path.normcase(r["folder"]) for r in rows if r["folder"]}
    for r in rows:
        if stop is not None and stop():
            return
        if r["folder"] and not r["exact"]:
            size, whole = folder_bytes(r["folder"], folders, limit_s)
            if size and (whole or size > (r["bytes"] or 0)):
                r.update(bytes=size, exact=whole)
            if on_row:
                on_row(r)


def folder_bytes(folder: str, others=frozenset(), limit_s: float = 25.0) -> tuple:
    """(bytes, finished). Other programs inside this folder (games in Steam's
    own) are not counted, links are not followed."""
    total, todo, end = 0, [folder], time.monotonic() + limit_s
    while todo:
        if time.monotonic() > end:
            return total, False
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            if not e.is_junction() and e.name.lower() != "steamapps" and os.path.normcase(e.path) not in others:
                                todo.append(e.path)
                        else:
                            total += e.stat(follow_symlinks=False).st_size
                    except OSError:
                        continue
        except OSError:
            continue
    return total, True


# ── words ─────────────────────────────────────────────────────────────────────
def size_text(n, lang="pl") -> str:
    if not n:
        return "?"
    s = f"{n / 1024 ** 3:.1f} GB" if n >= 1024 ** 3 else f"{max(1, round(n / _MB))} MB"
    return s if lang == "en" else s.replace(".", ",")


def ago(day, lang="pl", today=None) -> str:
    n = ((today or dt.date.today()) - day).days
    if n <= 0:
        return "today" if lang == "en" else "dziś"
    if n == 1:
        return "yesterday" if lang == "en" else "wczoraj"
    if n < 60:
        return f"{n} days ago" if lang == "en" else f"{n} dni temu"
    m = round(n / 30.4)
    if m < 24:
        return f"{m} months ago" if lang == "en" else f"{m} {_many(m, 'miesiąc', 'miesiące', 'miesięcy')} temu"
    y = n // 365
    return f"{y} years ago" if lang == "en" else f"{y} {_many(y, 'rok', 'lata', 'lat')} temu"


def _many(n, one, few, many) -> str:
    return one if n == 1 else few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def last_text(r: dict, since, lang="pl", today=None) -> str:
    en = lang == "en"
    if r["last"]:
        return ago(r["last"], lang, today)
    if r["by_others"]:
        return "used by other programs" if en else "używają go inne programy"
    if not since:
        return "no data yet" if en else "jeszcze brak danych"
    day = max(since, r["installed"] or since).strftime("%d.%m.%Y")
    return f"not seen since {day}" if en else f"nie widziany od {day}"


def summary(data: dict) -> dict:
    from core import kept_programs
    names = kept_programs.names()
    old = [r for r in data["rows"] if r["stale"]]
    kept = [r for r in old if kept_programs.is_kept(r["name"], names)]
    stale = [r for r in old if r not in kept]
    return {"stale": stale, "kept": kept, "bytes": sum(r["bytes"] or 0 for r in stale), "count": len(data["rows"]), "since": data["since"], "gone": data.get("gone") or []}


_LAST = {"at": 0.0, "data": None}


def quick(max_age_s: float = 600) -> dict:
    """For the chat: the window's last result, or a fresh list where only the
    unused programs are measured, for a few seconds at most."""
    if _LAST["data"] and time.time() - _LAST["at"] < max_age_s:
        return _LAST["data"]
    data = programs()
    end = time.monotonic() + 5
    measure([r for r in data["rows"] if r["stale"]], stop=lambda: time.monotonic() > end, limit_s=2)
    data["rows"] = order(data["rows"])
    keep(data)
    return data


def keep(data: dict) -> None:
    _LAST.update(at=time.time(), data=data)


def forget() -> None:
    """The next question reads the list again."""
    _LAST.update(at=0.0, data=None)
