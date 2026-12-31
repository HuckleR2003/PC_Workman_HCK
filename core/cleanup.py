"""core.cleanup - what can be cleaned, and cleaning it safely (2026-11-20).

The rules are in this module, not only on the page:
  * only known folders, listed below; nothing outside them is ever touched;
  * a scan first; nothing is deleted without the user choosing it on the
    page (a preview of the files is one click away);
  * temporary files and caches are deleted for good, like Windows' own Disk
    Cleanup does: Windows and the programs rebuild them, and moving 9 GB of
    temp files to the Recycle Bin would free nothing until it is emptied.
    Big files from Downloads (the user's own) go to the Recycle Bin. The page
    names the amount and asks before anything happens;
  * files younger than MIN_AGE_S, or in use, are skipped;
  * links to other places (junctions, symbolic links) are never entered, and
    right before deleting, each file must still be in the same real folder,
    with the size and date it had in the scan (2026-12-12);
  * a scan older than SCAN_MAX_AGE_S is not cleaned from, it is made again;
  * a browser's or a program's cache only while it is closed;
  * a "*" in a folder only stands for profile folders (Default, Profile 1);
  * big files in Downloads are never chosen automatically;
  * no registry.

    scan() -> [Category]        category: key, path(s), files, size, note
    clean(categories) -> {"freed", "files", "skipped", "per": {key: bytes}}
                         or {"stale": True, ...} when the scan is too old
"""
from __future__ import annotations

import os
import stat
import time

from utils import safe_paths
from utils.win_tools import win_tool

MIN_AGE_S = 24 * 3600
SCAN_MAX_AGE_S = 30 * 60
BIG_FILE = 100 * 1024 ** 2
OLD_DOWNLOAD_S = 90 * 86400
PREVIEW = 30


def _env(name, default=""):
    return os.environ.get(name, default)


def _local():
    return _env("LOCALAPPDATA", os.path.expanduser(r"~\AppData\Local"))


GROUPS = ("windows", "browsers", "games", "apps", "dev", "files")


def _items():
    """Every place Cleanup knows, as (key, group, [folders], options).

    A folder may hold one "*" (profiles: Chrome's Default, Profile 1, ...).
    Options:
      exe       programs that must be closed, or the item is skipped
      admin     needs PC Workman run as administrator
      pattern   only files matching it (fnmatch), e.g. thumbcache_*.db
      top_only  only the folder itself, not below it
      min_age   seconds a file must be untouched (default MIN_AGE_S)
      manual    never selected by default (the user's own files)
      recycle   to the Recycle Bin instead of deleted for good
      per_folder  the page lists the size of every folder (per Steam game)
    Nothing outside these folders is ever touched.
    """
    l = _local()
    a = _env("APPDATA", os.path.expanduser(r"~\AppData\Roaming"))
    win = _env("WINDIR", r"C:\Windows")
    pd = _env("PROGRAMDATA", r"C:\ProgramData")
    sysd = _env("SystemDrive", "C:") + os.sep
    home = os.path.expanduser("~")
    j = os.path.join

    def chromium(base):
        return [j(base, "*", "Cache"), j(base, "*", "Code Cache"), j(base, "*", "GPUCache")]

    return [
        # Windows
        ("user_temp", "windows", [_env("TEMP", j(l, "Temp"))], {}),
        ("windows_temp", "windows", [j(win, "Temp")], {"admin": True}),
        ("thumb_cache", "windows", [j(l, r"Microsoft\Windows\Explorer")],
         {"pattern": "thumbcache_*.db", "top_only": True, "min_age": 0}),
        ("error_reports", "windows", [j(l, r"Microsoft\Windows\WER"), j(l, "CrashDumps")], {}),
        ("system_reports", "windows", [j(pd, r"Microsoft\Windows\WER\ReportArchive"),
                                       j(pd, r"Microsoft\Windows\WER\ReportQueue"),
                                       j(win, "Minidump")], {"admin": True}),
        ("shader_cache", "windows", [j(l, r"NVIDIA\DXCache"), j(l, r"NVIDIA\GLCache"),
                                     j(l, "D3DSCache"), j(l, r"AMD\DxCache"),
                                     j(l, r"AMD\GLCache")], {}),
        ("update_cache", "windows", [j(win, r"SoftwareDistribution\Download")], {"admin": True}),
        ("delivery_opt", "windows", [j(win, r"ServiceProfiles\NetworkService\AppData\Local"
                                            r"\Microsoft\Windows\DeliveryOptimization\Cache")],
         {"admin": True}),
        # unpacked driver installers: NVIDIA and AMD leave them on C: after
        # every driver update; the installed driver does not use them
        ("driver_installers", "windows", [j(sysd, r"NVIDIA\DisplayDriver"), j(sysd, "AMD")],
         {"admin": True}),
        # Browsers: only the page cache, never passwords, history or cookies
        ("br_chrome", "browsers", chromium(j(l, r"Google\Chrome\User Data")), {"exe": ["chrome.exe"]}),
        ("br_edge", "browsers", chromium(j(l, r"Microsoft\Edge\User Data")), {"exe": ["msedge.exe"]}),
        ("br_brave", "browsers", chromium(j(l, r"BraveSoftware\Brave-Browser\User Data")),
         {"exe": ["brave.exe"]}),
        ("br_opera", "browsers", [j(a, r"Opera Software\Opera Stable\Cache"),
                                  j(l, r"Opera Software\Opera Stable\Cache"),
                                  j(a, r"Opera Software\Opera Stable\Code Cache"),
                                  j(a, r"Opera Software\Opera Stable\GPUCache")], {"exe": ["opera.exe"]}),
        ("br_operagx", "browsers", [j(l, r"Opera Software\Opera GX Stable\Cache"),
                                    j(a, r"Opera Software\Opera GX Stable\Cache"),
                                    j(a, r"Opera Software\Opera GX Stable\Code Cache"),
                                    j(a, r"Opera Software\Opera GX Stable\GPUCache")], {"exe": ["opera.exe"]}),
        ("br_firefox", "browsers", [j(l, r"Mozilla\Firefox\Profiles\*\cache2")], {"exe": ["firefox.exe"]}),
        ("br_vivaldi", "browsers", chromium(j(l, r"Vivaldi\User Data")), {"exe": ["vivaldi.exe"]}),
        # Games: shaders Steam keeps per game (built or downloaded again on the
        # game's next start; files in use and from the last day are skipped
        # as everywhere) and the launchers' page caches
        ("steam_shaders", "games", [j(lib, "steamapps", "shadercache", "*") for lib in steam_libraries()],
         {"per_folder": True}),
        ("game_epic", "games", [j(l, r"EpicGamesLauncher\Saved\webcache*")],
         {"exe": ["EpicGamesLauncher.exe"]}),
        ("game_battlenet", "games", [j(l, r"Battle.net\Cache"), j(l, r"Battle.net\BrowserCache"),
                                     j(pd, r"Blizzard Entertainment\Battle.net\Cache")],
         {"exe": ["Battle.net.exe"]}),
        # Apps
        ("app_discord", "apps", [j(a, r"discord\Cache"), j(a, r"discord\Code Cache"),
                                 j(a, r"discord\GPUCache")], {"exe": ["discord.exe"]}),
        ("app_steam", "apps", [j(l, r"Steam\htmlcache")], {"exe": ["steam.exe", "steamwebhelper.exe"]}),
        ("app_spotify", "apps", [j(l, r"Spotify\Data"), j(l, r"Spotify\Browser\Cache")],
         {"exe": ["spotify.exe"]}),
        # For developers: package caches, downloaded again when a project
        # needs them. Never ticked by default: an offline rebuild would fail
        ("dev_npm", "dev", [j(l, r"npm-cache\_cacache")], {"manual": True, "exe": ["node.exe"]}),
        ("dev_pip", "dev", [j(l, r"pip\cache")], {"manual": True}),
        ("dev_nuget", "dev", [j(l, r"NuGet\v3-cache")], {"manual": True}),
        ("dev_gradle", "dev", [j(home, r".gradle\caches")], {"manual": True, "exe": ["java.exe"]}),
        # Your files
        ("big_downloads", "files", [j(home, "Downloads")],
         {"big_only": True, "manual": True, "top_only": True, "recycle": True}),
    ]


def steam_libraries() -> list:
    """Steam library folders: Steam's own folder plus every library listed in
    steamapps/libraryfolders.vdf. Empty when Steam is not installed."""
    import re
    libs = []
    root = None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            root = winreg.QueryValueEx(k, "SteamPath")[0]
    except Exception:
        pass
    root = os.path.normpath(root or os.path.join(_env("ProgramFiles(x86)", r"C:\Program Files (x86)"),
                                                  "Steam"))
    if os.path.isdir(root):
        libs.append(root)
    try:
        with open(os.path.join(root, "steamapps", "libraryfolders.vdf"), encoding="utf-8",
                  errors="replace") as f:
            for m in re.finditer(r'"path"\s+"([^"]+)"', f.read()):
                p = os.path.normpath(m.group(1).replace("\\\\", "\\"))
                if os.path.isdir(p) and p.lower() not in {x.lower() for x in libs}:
                    libs.append(p)
    except Exception:
        pass
    return libs


def steam_game_name(shader_folder: str) -> str:
    """"Counter-Strike 2" for ...\\steamapps\\shadercache\\730, from the
    appmanifest in the same library; "Steam app <id>" when there is none."""
    import re
    folder = shader_folder.rstrip("\\/")
    appid = os.path.basename(folder)
    try:
        steamapps = os.path.dirname(os.path.dirname(folder))
        with open(os.path.join(steamapps, f"appmanifest_{appid}.acf"), encoding="utf-8",
                  errors="replace") as f:
            m = re.search(r'"name"\s+"([^"]+)"', f.read())
            if m:
                return m.group(1)
    except Exception:
        pass
    if appid.isdigit() and int(appid) > 2_000_000_000:
        return NON_STEAM          # a shortcut added to Steam, the page names it
    return f"Steam app {appid}"


NON_STEAM = "non-steam"


def folder_label(key: str, folder: str) -> str:
    if key == "steam_shaders":
        return steam_game_name(folder)
    return os.path.basename(folder.rstrip("\\/")) or folder


def _is_own_folder(path, pattern, allow_link=False) -> bool:
    """The folder is really there, not a link to somewhere else. For a "*"
    pattern that includes every folder below the fixed part."""
    if safe_paths.holds_user_or_system(path):
        return False
    if allow_link:
        return True
    fixed = pattern.split("*", 1)[0]
    stop = safe_paths.norm(os.path.dirname(fixed)) if "*" in pattern else None
    p = os.path.normpath(path)
    while True:
        if safe_paths.is_link(p):
            return False
        up = os.path.dirname(p)
        if stop is None or up == p or safe_paths.norm(up) == stop:
            return True
        p = up


def _expand(folders, allow_link=False):
    """Folders with a "*" become every match; missing folders, links to other
    places and places too wide to clean are dropped. allow_link: the user's
    own Downloads, often moved to another drive, and never cleaned by itself."""
    import glob
    out = []
    for f in folders or []:
        if not f:
            continue
        for p in (glob.glob(f) if "*" in f else [f]):
            if os.path.isdir(p) and p not in out and _is_own_folder(p, f, allow_link):
                out.append(p)
    return out


def categories_spec():
    """(key, [folders], options), group and programs inside the options."""
    return [(key, folders, {**opts, "group": group}) for key, group, folders, opts in _items()]


class Category:
    def __init__(self, key, folders, opts):
        self.key = key
        self.group = opts.get("group", "windows")
        self.folders = _expand(folders, allow_link=bool(opts.get("recycle")))
        self.real = {f: safe_paths.real(f) for f in self.folders}
        self.scanned = time.time()
        self.opts = opts
        self.files = []          # (path, size)
        self.seen = {}           # path -> (size, mtime_ns) at the scan
        self.size = 0
        self.note = ""
        self.blocked = False     # e.g. browser running, no admin rights
        self.detail = []         # (label, size) per folder, e.g. per Steam game
        self.selected = not opts.get("manual", False)

    def preview(self, n=PREVIEW):
        return sorted(self.files, key=lambda f: -f[1])[:n]


def _running(names) -> set:
    try:
        import psutil
        want = {n.lower() for n in names}
        return {(p.info.get("name") or "").lower() for p in psutil.process_iter(["name"])} & want
    except Exception:
        return set()


def _walk(folder, now, opts, cap=200000, seen=None):
    """[(path, size)]; seen, when given, gets path -> (size, mtime_ns)."""
    import fnmatch
    out = []
    pattern = (opts.get("pattern") or "").lower()
    min_age = opts.get("min_age", MIN_AGE_S)
    try:
        if opts.get("top_only"):
            entries = ((folder, os.listdir(folder)),)
        else:
            entries = safe_paths.walk(folder)
        for root, names in entries:
            for n in names:
                p = os.path.join(root, n)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if not stat.S_ISREG(st.st_mode) or safe_paths.stat_is_link(st):
                    continue
                if pattern and not fnmatch.fnmatch(n.lower(), pattern):
                    continue
                if opts.get("big_only"):
                    if st.st_size < BIG_FILE or now - st.st_mtime < OLD_DOWNLOAD_S:
                        continue
                elif now - st.st_mtime < min_age:
                    continue
                out.append((p, st.st_size))
                if seen is not None:
                    seen[p] = (st.st_size, st.st_mtime_ns)
                if len(out) >= cap:
                    return out
    except OSError:
        pass
    return out


def _report(progress, done, total, key) -> None:
    if progress is not None:
        try:
            progress(done, total, key)
        except Exception:
            pass


def scan(now: float | None = None, spec=None, progress=None, remember: bool = True) -> list:
    """progress(done, total, key) after each place (2026-11-28): the Cleanup
    page draws a real progress from it instead of a still "Scanning…"."""
    now = now or time.time()
    spec = spec or categories_spec()
    running = _running({e for _k, _f, o in spec for e in o.get("exe", [])})
    admin = is_admin()
    cats = []
    total = len(spec) + 1                      # + the Recycle Bin
    for done, (key, folders, opts) in enumerate(spec):
        _report(progress, done, total, key)
        c = Category(key, folders, opts)
        open_now = sorted(e for e in opts.get("exe", []) if e.lower() in running)
        if open_now:
            # a program writes to its cache while it runs: skip it whole
            c.blocked = True
            c.note = "running:" + ", ".join(open_now)
        elif opts.get("admin") and not admin:
            # os.access() on Windows only reads the read-only flag; these
            # folders need administrator rights to delete anything
            c.blocked = True
            c.note = "admin"
        if not c.blocked:
            for f in c.folders:
                got = _walk(f, now, opts, seen=c.seen)
                c.files += got
                if opts.get("per_folder"):
                    c.detail.append((folder_label(key, f), sum(sz for _p, sz in got)))
            c.detail = sorted([d for d in c.detail if d[1]], key=lambda d: -d[1])
        c.size = sum(s for _p, s in c.files)
        if c.blocked:
            c.selected = False
        cats.append(c)
    _report(progress, total - 1, total, "recycle_bin")
    try:
        cats.append(_recycle_bin())
    except Exception:
        pass
    _report(progress, total, total, "")
    if remember:                               # the automatic cleanup (2.1.0) leaves the page's scan alone
        _remember_scan(cats)
    return cats


def summary(cats) -> dict:
    """What a scan found, for hck_GPT and the tips (no file names)."""
    return {"ts": time.time(),
            "total": sum(c.size for c in cats if not c.blocked),
            "items": {c.key: {"size": c.size, "files": len(c.files), "group": c.group,
                              "blocked": c.note if c.blocked else ""} for c in cats}}


def _scan_path():
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "cleanup_scan.json")


def _remember_scan(cats) -> None:
    try:
        from utils.prefs_io import save_json
        save_json(_scan_path(), summary(cats), indent=0)
    except Exception:
        pass


def last_scan():
    try:
        import json
        from utils.prefs_io import load_json
        return load_json(_scan_path(), None) or None
    except Exception:
        return None


def flush_dns() -> bool:
    """ipconfig /flushdns, only when the user clicks it. Harmless: Windows
    asks the DNS server again on the next visit."""
    try:
        import subprocess
        r = subprocess.run([win_tool("ipconfig"), "/flushdns"], capture_output=True, timeout=15,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode == 0
    except Exception:
        return False


COMPONENTS_CMD = [win_tool("dism"), "/Online", "/Cleanup-Image", "/StartComponentCleanup"]


def clean_components(timeout: int = 3600) -> dict:
    """Old versions of Windows components (WinSxS), the same thing Disk
    Cleanup calls "Windows Update Cleanup". Only when the user clicks it,
    only as administrator. Never /ResetBase (the stronger variant that
    removes every superseded version at once). Takes from a minute to a
    quarter of an hour.
    -> {"ok", "code", "before", "after", "freed", "seconds"}"""
    out = {"ok": False, "code": None, "before": None, "after": None, "freed": 0, "seconds": 0}
    if not is_admin():
        out["code"] = "admin"
        return out
    import shutil
    import subprocess
    drive = (os.environ.get("SystemDrive") or "C:") + "\\"
    t0 = time.time()
    try:
        out["before"] = shutil.disk_usage(drive).free
        r = subprocess.run(COMPONENTS_CMD, capture_output=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out["code"] = r.returncode
        out["ok"] = r.returncode == 0
        out["after"] = shutil.disk_usage(drive).free
        out["freed"] = max(0, out["after"] - out["before"])
        if out["freed"] > 1024 ** 2:
            from core import disk_history
            disk_history.mark(drive.rstrip("\\"), out["before"], out["after"], out["freed"])
    except Exception as e:
        out["code"] = str(e)
    out["seconds"] = round(time.time() - t0)
    _log({"freed": out["freed"], "files": 0, "skipped": 0, "per": {"components": out["freed"]}})
    return out


def is_admin() -> bool:
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def _recycle_bin():
    """The Recycle Bin's size (SHQueryRecycleBinW). Emptying it is permanent,
    so it is never selected by default."""
    import ctypes
    from ctypes import wintypes

    class _Info(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("i64Size", ctypes.c_longlong),
                    ("i64NumItems", ctypes.c_longlong)]
    info = _Info()
    info.cbSize = ctypes.sizeof(_Info)
    c = Category("recycle_bin", [], {"manual": True, "permanent": True, "group": "files"})
    if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) == 0:
        c.size = int(info.i64Size)
        c.files = [("(Recycle Bin)", c.size)] if c.size else []
    c.selected = False
    return c


def to_recycle_bin(paths, undo: bool = True) -> int:
    """Move files to the Recycle Bin. Returns how many are gone afterwards.
    undo=False deletes for good (only the tests use it, on their own files,
    so checking the shell call never fills the user's Recycle Bin)."""
    paths = [p for p in paths if p and os.path.isfile(p)]
    if not paths:
        return 0
    if not undo:
        # for good: one call per file, a file in use is simply skipped
        done = 0
        for p in paths:
            try:
                os.remove(p)
                done += 1
            except OSError:
                pass
        return done
    import ctypes
    from ctypes import wintypes

    class _Op(ctypes.Structure):
        _fields_ = [("hwnd", wintypes.HWND), ("wFunc", wintypes.UINT),
                    ("pFrom", wintypes.LPCWSTR), ("pTo", wintypes.LPCWSTR),
                    ("fFlags", ctypes.c_uint16), ("fAnyOperationsAborted", wintypes.BOOL),
                    ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
    FO_DELETE = 3
    FOF = 0x0010 | 0x0004 | 0x0400            # no confirmation, silent, no error UI
    if undo:
        FOF |= 0x0040                          # allow undo = the Recycle Bin
        # a file the bin cannot hold (too big, a drive without a bin) would
        # silently go for good: Windows asks about that one instead
        FOF |= 0x4000                          # FOF_WANTNUKEWARNING
    done = 0
    for i in range(0, len(paths), 200):       # the shell takes a double-NUL list
        chunk = paths[i:i + 200]
        op = _Op(None, FO_DELETE, "\0".join(chunk) + "\0\0", None, FOF, False, None, None)
        if ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0:
            done += sum(1 for p in chunk if not os.path.exists(p))
    return done


def empty_recycle_bin() -> bool:
    import ctypes
    SHERB = 0x1 | 0x2 | 0x4          # no confirmation, no progress, no sound
    return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, SHERB) in (0, -2147418113)


def _still_safe(c, paths) -> list:
    """The paths that may go right now: in the same real folder as at the
    scan, not turned into a link, and not changed since."""
    out, folders = [], {}
    for p in paths:
        d = os.path.dirname(p)
        if d not in folders:
            folders[d] = False
            for f in c.folders:
                want = c.real.get(f)
                if want and safe_paths.inside(safe_paths.norm(d), safe_paths.norm(f)):
                    rel = os.path.relpath(d, f)
                    folders[d] = safe_paths.real(d) == safe_paths.norm(os.path.join(want, rel))
                    break
        if not folders[d]:
            continue
        try:
            st = os.lstat(p)
        except OSError:
            continue
        if safe_paths.stat_is_link(st) or not stat.S_ISREG(st.st_mode):
            continue
        if p in c.seen and c.seen[p] != (st.st_size, st.st_mtime_ns):
            continue
        out.append(p)
    return out


def clean(categories) -> dict:
    """Clean the chosen categories. The caller (the page, after the user
    confirmed) decides which; blocked ones are left alone."""
    out = {"freed": 0, "files": 0, "skipped": 0, "per": {}}
    if any(not 0 <= time.time() - c.scanned <= SCAN_MAX_AGE_S
           for c in categories if c.selected and not c.blocked):
        out["stale"] = True
        return out
    try:
        from core import disk_history
        before = disk_history.fixed_drives()
    except Exception:
        before = {}
    for c in categories:
        if not c.selected or c.blocked:
            continue
        if c.opts.get("permanent"):
            if c.key == "recycle_bin" and c.size and empty_recycle_bin():
                out["per"][c.key] = c.size
                out["freed"] += c.size
            continue
        gone_before = {p: s for p, s in c.files}
        paths, moved = list(gone_before), 0
        for i in range(0, len(paths), 200):       # checked right before each batch
            ready = _still_safe(c, paths[i:i + 200])
            if ready:
                moved += to_recycle_bin(ready, undo=bool(c.opts.get("recycle")))
        gone = sum(s for p, s in gone_before.items() if not os.path.exists(p))
        out["per"][c.key] = gone
        out["freed"] += gone
        out["files"] += moved
        out["skipped"] += len(gone_before) - moved
    _receipt(out, before)
    _log(out)
    try:
        from core import guides
        guides.drop("disk.clean", "disk.space")
    except Exception:
        pass
    return out


def _receipt(out, before) -> None:
    """Free space before and after, per drive that changed (the receipt on
    the page and the cleanup marks on the disk history chart)."""
    try:
        from core import disk_history
        after = disk_history.fixed_drives()
        out["drives"] = {}
        for drv, (f0, _t) in before.items():
            f1 = after.get(drv, (f0, 0))[0]
            if f1 - f0 > 1024 ** 2:
                out["drives"][drv] = [f0, f1]
                disk_history.mark(drv, f0, f1, f1 - f0)
    except Exception:
        pass


def _log(result) -> None:
    """The last cleanups, for the page's receipt (data/cache/cleanup_log.json)."""
    try:
        import json
        from utils.paths import APP_DIR
        p = os.path.join(APP_DIR, "data", "cache", "cleanup_log.json")
        from utils.prefs_io import load_json, save_json
        items = load_json(p, [])
        if not isinstance(items, list):
            items = []
        items.append({"ts": time.time(), **result})
        save_json(p, items[-20:], indent=0)
    except Exception:
        pass


def last_cleanup():
    try:
        import json
        from utils.paths import APP_DIR
        p = os.path.join(APP_DIR, "data", "cache", "cleanup_log.json")
        with open(p, encoding="utf-8") as f:
            items = json.load(f)
        return items[-1] if items else None
    except Exception:
        return None


def fmt_size(n: float, lang: str = "pl") -> str:
    for unit, div in (("GB", 1024 ** 3), ("MB", 1024 ** 2), ("KB", 1024)):
        if n >= div:
            s = f"{n / div:.1f}"
            return (s.replace(".", ",") if lang == "pl" else s) + " " + unit
    return f"{int(n)} B"
