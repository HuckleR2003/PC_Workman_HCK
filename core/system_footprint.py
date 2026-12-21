"""
System footprint  -  PC Workman
===============================
How much has piled up in this Windows (2026-11-22): installed programs,
folders in AppData (and how many look like leftovers of programs that are
gone), the age of the Windows install, the size of the registry's SOFTWARE
hive. Read only. Feeds hck_GPT's "should I reinstall Windows?" answer and
the Health Report.

Leftovers are an estimate, said as one: a folder in AppData whose name
matches no installed program, no running process and no Windows/vendor
folder. Software that keeps its data under its company name, or portable
programs, can look like leftovers; the number is a hint, never a reason to
delete anything automatically.
"""
from __future__ import annotations

import os
import re
import time

_UNINSTALL = (
    ("HKLM", r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
    ("HKLM", r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
    ("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
)
# folders Windows and common runtimes keep: never counted as leftovers
_SYSTEM_DIRS = {
    "microsoft", "packages", "temp", "connecteddevicesplatform", "comms", "d3dscache", "crashdumps",
    "microsoft_corporation", "programs", "publishers", "virtualstore", "history", "fontcache",
    "peripherals", "placeholdertilelogofolder", "squirreltemp", "backup", "cache", "logs",
    "nvidia", "nvidia corporation", "intel", "amd", "realtek", "windows", "package cache",
    "pip", "npm", "npm-cache", "node-gyp", "python", "java", ".net", "dotnet", "mozilla",
    "google", "adobe", "apple", "apple computer", "sun", "oracle", "mozilla firefox",
    "elevateddiagnostics", "identityservice", "steam", "low", "assembly", "deliveryoptimization",
    "cef", "nuget", "symbols", "symbolsourcesymbols", "speech", "diagnostics", "peerdistrepub",
    "dbg", "sigstore", "defaultcompany", "unknown vendor", "gse saves",
}
# GIMP/GTK runtime folders like "babl-0.1", "gegl-0.4", "gtk-2.0"
_RUNTIME = re.compile(r"^(babl|gegl|gtk|gimp|fontconfig)-?\d")
_GB = 1024 ** 3


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def installed_programs() -> list:
    """[{"name", "publisher", "key", "kb", "date", "folder", "icon",
    "uninstall"}] from the Uninstall keys, without Windows components and
    updates. [] when the registry cannot be read."""
    try:
        import winreg
    except ImportError:
        return []
    hives = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}
    seen, out = set(), []
    for hive, path in _UNINSTALL:
        try:
            root = winreg.OpenKey(hives[hive], path)
        except OSError:
            continue
        with root:
            for i in range(winreg.QueryInfoKey(root)[0]):
                try:
                    sub = winreg.EnumKey(root, i)
                    with winreg.OpenKey(root, sub) as k:
                        def _v(n, d=""):
                            try:
                                return winreg.QueryValueEx(k, n)[0]
                            except OSError:
                                return d
                        name = str(_v("DisplayName") or "").strip()
                        if not name or _v("SystemComponent", 0) == 1 or _v("ParentKeyName") \
                                or str(_v("ReleaseType") or "").lower() in ("update", "hotfix", "security update"):
                            continue
                        key = _norm(name)
                        if key in seen:
                            continue
                        seen.add(key)
                        out.append({"name": name, "publisher": str(_v("Publisher") or ""), "key": sub,
                                    "kb": _v("EstimatedSize", 0), "date": str(_v("InstallDate") or ""),
                                    "folder": str(_v("InstallLocation") or ""), "icon": str(_v("DisplayIcon") or ""),
                                    "uninstall": str(_v("UninstallString") or "")})
                except OSError:
                    continue
    return out


def _appdata_roots() -> list:
    out = []
    for env, sub in (("APPDATA", ""), ("LOCALAPPDATA", ""), ("LOCALAPPDATA", r"..\LocalLow")):
        base = os.environ.get(env)
        if base:
            p = os.path.normpath(os.path.join(base, sub)) if sub else base
            if os.path.isdir(p):
                out.append(p)
    return out


def appdata_folders(roots=None) -> list:
    """[(root, folder name)] of the folders directly in Roaming, Local, LocalLow."""
    out = []
    for root in (roots if roots is not None else _appdata_roots()):
        try:
            for e in os.scandir(root):
                if not e.is_dir(follow_symlinks=False):
                    continue
                # junctions Windows keeps for old programs ("Dane aplikacji",
                # "Historia") and hidden/system folders are not programs
                try:
                    if getattr(e, "is_junction", lambda: False)():
                        continue
                    attrs = getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0)
                    if attrs & (0x2 | 0x4 | 0x400):
                        continue
                except OSError:
                    continue
                out.append((root, e.name))
        except OSError:
            continue
    return out


def leftovers(folders, programs, process_names=()) -> list:
    """Folder names that match no installed program, publisher or process."""
    keys = set()
    for p in programs:
        for field in (p.get("name", ""), p.get("publisher", "")):
            n = _norm(field)
            if len(n) >= 3:
                keys.add(n)
            for w in re.findall(r"[a-z0-9]{4,}", field.lower()):
                keys.add(w)
    for pn in process_names:
        n = _norm(os.path.splitext(pn)[0])
        if len(n) >= 3:
            keys.add(n)
    out = []
    for _root, name in folders:
        low = name.lower()
        n = _norm(name)
        if (low in _SYSTEM_DIRS or low.startswith((".", "microsoft", "windows", "com.")) or len(n) < 3
                or _RUNTIME.match(low)):
            continue
        if n in keys or any(k in n or n in k for k in keys if len(k) >= 5):
            continue
        if any(w in keys for w in re.findall(r"[a-z0-9]{4,}", low)):
            continue
        out.append(name)
    return sorted(set(out), key=str.lower)


def windows_info() -> dict:
    """{"product", "display", "build", "installed_ts", "age_days"}."""
    info = {"product": "", "display": "", "build": 0, "installed_ts": 0, "age_days": None}
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
            def _v(n, d=""):
                try:
                    return winreg.QueryValueEx(k, n)[0]
                except OSError:
                    return d
            info["build"] = int(_v("CurrentBuildNumber", 0) or 0)
            prod = str(_v("ProductName") or "")
            if info["build"] >= 22000:
                prod = prod.replace("Windows 10", "Windows 11")
            info["product"] = prod
            info["display"] = str(_v("DisplayVersion") or "")
            info["installed_ts"] = int(_v("InstallDate", 0) or 0)
    except Exception:
        pass
    if info["installed_ts"]:
        info["age_days"] = int((time.time() - info["installed_ts"]) / 86400)
    return info


def registry_software_mb() -> float | None:
    p = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "config", "SOFTWARE")
    try:
        return round(os.stat(p).st_size / 1024 ** 2, 1)
    except OSError:
        return None


def secure_boot() -> bool | None:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"SYSTEM\CurrentControlSet\Control\SecureBoot\State") as k:
            return bool(winreg.QueryValueEx(k, "UEFISecureBootEnabled")[0])
    except Exception:
        return None


def tpm_present() -> bool | None:
    try:
        import winreg
        winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\TPM").Close()
        return True
    except FileNotFoundError:
        return False
    except Exception:
        return None


def _cpu_name() -> str:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                            r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            return str(winreg.QueryValueEx(k, "ProcessorNameString")[0]).strip()
    except Exception:
        return ""


def cpu_win11_ok(name: str) -> bool | None:
    """Intel 8th gen and newer, Ryzen 2000 and newer (Microsoft's list,
    by name). None when the name says too little."""
    n = (name or "").lower()
    m = re.search(r"i[3579]-(\d{4,5})", n)
    if m:
        num = m.group(1)
        gen = int(num[:2]) if len(num) == 5 else int(num[0])
        return gen >= 8
    if re.search(r"(\d+)th gen intel|core\(tm\) ultra|core ultra", n):
        g = re.search(r"(\d+)th gen", n)
        return True if not g else int(g.group(1)) >= 8
    m = re.search(r"ryzen \d+ (\d)(\d{3})", n)
    if m:
        return int(m.group(1)) >= 2
    if "ryzen ai" in n or "snapdragon" in n:
        return True
    return None


def has_npu(name: str) -> bool:
    """CPUs sold with an NPU for Copilot+ class AI (by name)."""
    n = (name or "").lower()
    return bool(re.search(r"core\(tm\) ultra|core ultra|ryzen ai|snapdragon x", n))


def footprint(fast_process_names=None) -> dict:
    progs = installed_programs()
    folders = appdata_folders()
    if fast_process_names is None:
        try:
            import psutil
            fast_process_names = {p.info["name"] for p in psutil.process_iter(["name"]) if p.info.get("name")}
        except Exception:
            fast_process_names = set()
    left = leftovers(folders, progs, fast_process_names)
    win = windows_info()
    ram_gb = None
    try:
        import psutil
        ram_gb = round(psutil.virtual_memory().total / _GB)
        du = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
        free_pct, free_gb = round(du.free / du.total * 100), round(du.free / _GB, 1)
    except Exception:
        free_pct = free_gb = None
    cpu = _cpu_name()
    return {"programs": len(progs), "appdata": len(folders), "leftovers": left,
            "windows": win, "registry_mb": registry_software_mb(), "ram_gb": ram_gb,
            "free_pct": free_pct, "free_gb": free_gb, "cpu": cpu,
            "win11_cpu": cpu_win11_ok(cpu), "secure_boot": secure_boot(), "tpm": tpm_present(),
            "npu": has_npu(cpu)}


def reinstall_score(fp: dict) -> tuple:
    """(level, reasons): level 'no' | 'maybe' | 'yes'; reasons are keys."""
    reasons = []
    age = (fp.get("windows") or {}).get("age_days")
    if age is not None and age >= 3 * 365:
        reasons.append("old_install")
    if fp.get("programs", 0) >= 150:
        reasons.append("many_programs")
    if len(fp.get("leftovers") or []) >= 60:
        reasons.append("many_leftovers")
    if (fp.get("registry_mb") or 0) >= 200:
        reasons.append("big_registry")
    if fp.get("free_pct") is not None and fp["free_pct"] < 10:
        reasons.append("low_space")
    level = "yes" if len(reasons) >= 3 else "maybe" if reasons else "no"
    return level, reasons
