"""core/driver_updates.py - Driver Center (2.0.0, 2026-12-06).

Three layers, from safest to most manual:

1. Windows Update drivers. Microsoft's catalog, signed, matched to this PC's
   hardware IDs, searched and installed through the Windows Update Agent
   (the same API the Settings app uses). One click, free, needs admin.
2. Graphics card. The vendor's official download page (NVIDIA, AMD, Intel):
   their installer does a GPU driver better and safer than we can. For
   NVIDIA (2026-12-07) the installed version is compared with the newest
   one NVIDIA lists for this card (their public driver lookup, the one their
   own download page uses). AMD and Intel publish no such list; their own
   tools (AMD Software, Intel DSA) do the comparison.
3. Motherboard (audio, LAN, chipset, BIOS). The support page for this exact
   board, the audio/network drivers older than 2 years and the BIOS version
   and age (2026-12-07). Board makers' sites refuse automated queries (MSI
   answered "Access Denied" on 07.12), so the newest BIOS is not looked up:
   the link opens the board's page.

Measured on Marcin's PC (06.12): Windows Update offered 0 drivers in 16 s
while the age scan found audio from 2017 and LAN from 2021. That is why
layers 2 and 3 exist.

What this module never does: a driver database of its own, downloads from
mirror sites, silent updates. Going online needs the user's consent
(`online_allowed`), asked once on the first scan, and the master Network
Access switch in Settings (`network_on`), which wins over that consent.

Every function here is safe to call from a background thread. Nothing raises:
results carry "ok" and "error".
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from urllib.parse import quote_plus
from utils.win_tools import win_tool

try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:  # pragma: no cover
    _APP_DIR = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))

PREFS_PATH = os.path.join(_APP_DIR, "settings", "user_prefs.json")
LOG_PATH = os.path.join(_APP_DIR, "data", "logs", "driver_updates.jsonl")
CONSENT_KEY = "driver_center_online_ok"

SEARCH_TIMEOUT = 180      # Windows Update search took 16 s here; slow links more
INSTALL_TIMEOUT = 1800    # download + install of a few drivers

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

# Hosts the Driver Center may contact, shown to the user before consent.
ONLINE_HOSTS = (
    "Windows Update (Microsoft)",
    "nvidia.com: the newest GeForce driver for your card model (NVIDIA cards only)",
    "nvidia.com, amd.com, intel.com (when you click a link)",
    "the motherboard maker's site (when you click a link)",
)


# ── consent ──────────────────────────────────────────────────────────────────

def online_allowed() -> bool:
    try:
        from utils.prefs_io import load_json
        return bool((load_json(PREFS_PATH, {}) or {}).get(CONSENT_KEY, False))
    except Exception:
        return False


def network_on() -> bool:
    """The master Network Access switch (core/network.py). It wins over the
    Driver Center's own consent: while it is off nothing here goes online."""
    try:
        from core import network
        return network.network_allowed()
    except Exception:
        return False


def set_online_allowed(value: bool) -> bool:
    try:
        from utils.prefs_io import update_json
        update_json(PREFS_PATH, {}, **{CONSENT_KEY: bool(value)})
        return True
    except Exception:
        return False


# ── PowerShell runner ────────────────────────────────────────────────────────

def _ps(script: str, timeout: int) -> tuple[bool, str]:
    """Run a PowerShell script, return (ok, stdout). Never raises."""
    try:
        r = subprocess.run(
            [win_tool("powershell"), "-NoProfile", "-NonInteractive",
             "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, creationflags=_NO_WINDOW)
        out = (r.stdout or "").strip()
        if r.returncode != 0 and not out:
            return False, (r.stderr or "").strip()[:400]
        return True, out
    except subprocess.TimeoutExpired:
        return False, "timeout"
    except Exception as e:
        return False, str(e)[:400]


def _last_json(text: str):
    """The JSON line a script printed last (PowerShell may print noise first)."""
    for line in reversed((text or "").splitlines()):
        line = line.strip()
        if line.startswith("{") or line.startswith("["):
            try:
                return json.loads(line)
            except ValueError:
                continue
    return None


_PS_PRELUDE = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
function Find-Drivers {
  $s = New-Object -ComObject Microsoft.Update.Session
  $s.ClientApplicationID = 'PC Workman Driver Center'
  $q = $s.CreateUpdateSearcher()
  $q.ServerSelection = 2
  $q.Online = $true
  return @($s, $q.Search("IsInstalled=0 and Type='Driver' and IsHidden=0").Updates)
}
"""

_PS_SEARCH = _PS_PRELUDE + r"""
try {
  $t0 = Get-Date
  $res = Find-Drivers
  $list = @()
  foreach ($u in $res[1]) {
    $d = $null; try { $d = $u.DriverVerDate.ToString('yyyy-MM-dd') } catch {}
    $list += [ordered]@{
      id = $u.Identity.UpdateID; title = $u.Title; cls = $u.DriverClass;
      maker = $u.DriverManufacturer; model = $u.DriverModel;
      provider = $u.DriverProvider; date = $d; hwid = $u.DriverHardwareID;
      mb = [math]::Round($u.MaxDownloadSize / 1MB, 1)
    }
  }
  $sec = [int]((Get-Date) - $t0).TotalSeconds
  [ordered]@{ ok = $true; seconds = $sec; updates = $list } | ConvertTo-Json -Depth 4 -Compress
} catch {
  [ordered]@{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
"""

_PS_INSTALL = _PS_PRELUDE + r"""
try {
  $want = @(__IDS__)
  $res = Find-Drivers
  $s = $res[0]
  $coll = New-Object -ComObject Microsoft.Update.UpdateColl
  foreach ($u in $res[1]) {
    if ($want -contains $u.Identity.UpdateID) {
      if (-not $u.EulaAccepted) { $u.AcceptEula() }
      [void]$coll.Add($u)
    }
  }
  if ($coll.Count -eq 0) {
    [ordered]@{ ok = $false; error = 'not_offered' } | ConvertTo-Json -Compress; exit
  }
  $dl = $s.CreateUpdateDownloader(); $dl.Updates = $coll; [void]$dl.Download()
  $ins = $s.CreateUpdateInstaller(); $ins.Updates = $coll
  $r = $ins.Install()
  $items = @()
  for ($i = 0; $i -lt $coll.Count; $i++) {
    $ur = $r.GetUpdateResult($i)
    $items += [ordered]@{ id = $coll.Item($i).Identity.UpdateID; title = $coll.Item($i).Title;
                          code = $ur.ResultCode; hresult = $ur.HResult }
  }
  [ordered]@{ ok = $true; code = $r.ResultCode; reboot = $r.RebootRequired; items = $items } |
    ConvertTo-Json -Depth 4 -Compress
} catch {
  [ordered]@{ ok = $false; error = $_.Exception.Message } | ConvertTo-Json -Compress
}
"""

# Checkpoint-Computer does not fail when Windows makes no new point because one
# was made in the last 24 hours: it prints a warning and ends well. So the list
# is read before and after, and only a new number counts (2026-12-12).
_PS_RESTORE = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
function Get-Newest {
  try {
    $p = Get-ComputerRestorePoint -ErrorAction Stop | Sort-Object SequenceNumber | Select-Object -Last 1
    if ($p) { return @{ n = [int]$p.SequenceNumber;
      d = [Management.ManagementDateTimeConverter]::ToDateTime($p.CreationTime).ToString('yyyy-MM-dd HH:mm') } }
  } catch {}
  return @{ n = 0; d = '' }
}
$before = Get-Newest
$err = ''
try {
  Checkpoint-Computer -Description 'PC Workman: before driver update' -RestorePointType MODIFY_SETTINGS -ErrorAction Stop -WarningAction SilentlyContinue
} catch { $err = $_.Exception.Message }
$after = Get-Newest
@{ before = $before.n; after = $after.n; date = $after.d; error = $err } | ConvertTo-Json -Compress
"""

# IUpdateInstaller result codes
RESULT_NAMES = {0: "not_started", 1: "in_progress", 2: "succeeded",
                3: "succeeded_with_errors", 4: "failed", 5: "aborted"}


# ── layer 1: Windows Update ──────────────────────────────────────────────────

def search_windows_update() -> dict:
    """Drivers Windows Update offers this PC. Read only: nothing is downloaded.
    {"ok", "seconds", "updates": [{id, title, cls, maker, model, provider,
    date, hwid, mb}], "error"}"""
    if not online_allowed():
        return {"ok": False, "error": "no_consent", "updates": []}
    if not network_on():
        return {"ok": False, "error": "network_off", "updates": []}
    ok, out = _ps(_PS_SEARCH, SEARCH_TIMEOUT)
    data = _last_json(out) if ok else None
    if not isinstance(data, dict):
        return {"ok": False, "error": out or "no_output", "updates": []}
    ups = data.get("updates") or []
    if isinstance(ups, dict):            # ConvertTo-Json drops a 1-item array
        ups = [ups]
    data["updates"] = ups
    data.setdefault("error", "")
    _log({"event": "search", "ok": data.get("ok"), "count": len(ups),
          "seconds": data.get("seconds"), "error": data.get("error", "")})
    return data


def restore_verdict(d: dict, now: float | None = None) -> dict:
    """What the restore point list says, not what the command said.
    ok: there is a point to go back to, made now or in the last 24 hours."""
    try:
        before, after = int(d.get("before") or 0), int(d.get("after") or 0)
    except (TypeError, ValueError):
        before = after = 0
    date, recent = str(d.get("date") or ""), False
    try:
        age = (now or time.time()) - time.mktime(time.strptime(date, "%Y-%m-%d %H:%M"))
        recent = -3600 < age < 25 * 3600
    except ValueError:
        pass
    created = after > before
    return {"ok": created or (after > 0 and recent), "created": created, "date": date,
            "error": str(d.get("error") or "")}


def create_restore_point() -> dict:
    """A System Restore point before installing. Windows makes one per 24 h
    by default and none when System Protection is off: "ok" is only said after
    finding a fresh one on Windows' own list."""
    ok, out = _ps(_PS_RESTORE, 240)
    raw = _last_json(out) if ok else None
    data = restore_verdict(raw) if isinstance(raw, dict) else {
        "ok": False, "created": False, "date": "", "error": out or "no_output"}
    _log({"event": "restore_point", **data})
    return data


def install_windows_update(update_ids: list[str]) -> dict:
    """Download and install the chosen Windows Update drivers. Needs admin.
    {"ok", "code", "reboot", "items": [{id, title, code, hresult}], "error"}"""
    ids = [i for i in (update_ids or []) if _safe_id(i)]
    if not ids:
        return {"ok": False, "error": "nothing_chosen", "items": []}
    if not online_allowed():
        return {"ok": False, "error": "no_consent", "items": []}
    if not network_on():
        return {"ok": False, "error": "network_off", "items": []}
    try:
        from utils.admin import is_admin
        if not is_admin():
            return {"ok": False, "error": "needs_admin", "items": []}
    except Exception:
        pass
    script = _PS_INSTALL.replace("__IDS__", ",".join(f"'{i}'" for i in ids))
    ok, out = _ps(script, INSTALL_TIMEOUT)
    data = _last_json(out) if ok else None
    if not isinstance(data, dict):
        data = {"ok": False, "error": out or "no_output"}
    items = data.get("items") or []
    if isinstance(items, dict):
        items = [items]
    data["items"] = items
    data.setdefault("error", "")
    _log({"event": "install", "ids": ids, **{k: data.get(k) for k in
          ("ok", "code", "reboot", "error")},
          "items": [{"title": it.get("title"), "result": RESULT_NAMES.get(it.get("code"), it.get("code"))}
                    for it in items]})
    return data


def _safe_id(update_id: str) -> bool:
    """Windows Update IDs are GUIDs: nothing else reaches the script."""
    s = str(update_id or "")
    return len(s) == 36 and all(c in "0123456789abcdefABCDEF-" for c in s)


# ── layers 2 and 3: official pages ──────────────────────────────────────────

GPU_PAGES = {
    "nvidia": ("NVIDIA", "https://www.nvidia.com/en-us/drivers/"),
    "amd":    ("AMD", "https://www.amd.com/en/support/download/drivers.html"),
    "intel":  ("Intel", "https://www.intel.com/content/www/us/en/support/detect.html"),
}

# Board makers: their own search, which lands on the support page of the model.
_BOARD_SEARCH = (
    (("micro-star", "msi"), "MSI", "https://www.msi.com/search/{q}"),
    (("asustek", "asus"), "ASUS", "https://www.asus.com/searchresult?searchType=support&searchKey={q}"),
    (("gigabyte",), "GIGABYTE", "https://www.gigabyte.com/Search?kw={q}"),
    (("asrock",), "ASRock", "https://www.asrock.com/support/index.asp?cat=Drivers"),
)


def gpu_vendor(name: str, provider: str = "") -> str:
    s = f"{name} {provider}".lower()
    if any(k in s for k in ("nvidia", "geforce", "rtx", "gtx", "quadro")):
        return "nvidia"
    if any(k in s for k in ("amd", "radeon", "advanced micro")):
        return "amd"
    if any(k in s for k in ("intel", "arc ", "iris", "uhd graphics")):
        return "intel"
    return ""


def gpu_link(name: str, provider: str = "") -> dict | None:
    v = gpu_vendor(name, provider)
    if not v:
        return None
    maker, url = GPU_PAGES[v]
    return {"maker": maker, "url": url}


def board_link(manufacturer: str, product: str) -> dict | None:
    m = (manufacturer or "").lower()
    p = (product or "").strip()
    if not p:
        return None
    # "PRO B760M-E DDR4 (MS-7D48)" -> "PRO B760M-E DDR4": the part in brackets
    # is MSI's board code and spoils both the support URL and a search.
    model = p.split("(")[0].strip() or p
    if "micro-star" in m or m.startswith("msi"):
        # Checked 06.12 in a browser: /Motherboard/<slug>/support opens the
        # board's "Drivers & Downloads" page.
        slug = "-".join(model.split())
        return {"maker": "MSI", "model": model,
                "url": f"https://www.msi.com/Motherboard/{slug}/support"}
    for keys, maker, pattern in _BOARD_SEARCH:
        if any(k in m for k in keys):
            return {"maker": maker, "model": model, "url": pattern.format(q=quote_plus(model))}
    p = model
    q = quote_plus(f"{manufacturer} {p} drivers".strip())
    return {"maker": manufacturer or "?", "model": p,
            "url": f"https://duckduckgo.com/?q={q}"}


# ── layer 2: the newest NVIDIA driver (2026-12-07) ───────────────────────────
# NVIDIA's own download page asks these two public endpoints: the list of
# products (name -> series id "psid", product id "pfid") and the driver lookup
# for one product. Checked 07.12: RTX 3050 -> psid 120, pfid 975 -> 621.47
# (01.12.2026). The query carries the card model and Windows 10/11 64-bit,
# nothing about the user. The product list is cached for a week.

NV_PRODUCTS_URL = "https://www.nvidia.com/Download/API/lookupValueSearch.aspx?TypeID=3"
NV_LOOKUP_URL = ("https://gfwsl.geforce.com/services_toolkit/services/com/nvidia/services/"
                 "AjaxDriverService.php?func=DriverManualLookup&psid={psid}&pfid={pfid}"
                 "&osID=57&languageCode=1033&isWHQL=1&dch=1&sort1=0&numberOfResults=1")
NV_CACHE = os.path.join(_APP_DIR, "data", "cache", "nvidia_products.xml")
NV_CACHE_DAYS = 7
HTTP_TIMEOUT = 20


def _http_get(url: str, timeout: int = HTTP_TIMEOUT) -> bytes:
    if not network_on():                 # last guard: the master switch wins
        raise ConnectionRefusedError("network_off")
    from urllib.request import Request, urlopen
    req = Request(url, headers={"User-Agent": "PC-Workman driver check"})
    with urlopen(req, timeout=timeout) as r:
        return r.read()


def nvidia_display_version(win_version: str) -> str:
    """Windows' driver version -> NVIDIA's: 32.0.16.1088 -> 610.88."""
    try:
        parts = str(win_version).split(".")
        digits = (parts[-2] + parts[-1].zfill(4))[-5:]
        return f"{int(digits[:3])}.{digits[3:]}"
    except Exception:
        return ""


def version_tuple(v: str) -> tuple:
    """The leading dotted number: "572.16 WHQL" -> (572, 16); nothing -> ()."""
    m = re.match(r"\s*v?(\d+(?:\.\d+)*)", str(v or ""))
    return tuple(int(x) for x in m.group(1).split(".")) if m else ()


def is_newer(latest: str, installed: str) -> bool:
    """Newer only when both versions read as numbers: a version that cannot
    be read never makes an older driver look newer (24.12)."""
    a, b = version_tuple(latest), version_tuple(installed)
    return bool(a and b) and a > b


def nvidia_products(xml_bytes: bytes) -> list:
    """[(name, psid, pfid)] from the product list."""
    import xml.etree.ElementTree as ET
    out = []
    for v in ET.fromstring(xml_bytes).iter("LookupValue"):
        name, val = v.find("Name"), v.find("Value")
        if name is not None and val is not None and name.text and val.text:
            out.append((name.text.strip(), v.get("ParentID", ""), val.text.strip()))
    return out


def nvidia_match(products: list, gpu_name: str, laptop: bool = False):
    """(psid, pfid) of this card or None. Exact name only, laptop variant
    when the PC runs on a battery: never a guess between two cards."""
    want = " ".join(str(gpu_name).replace("NVIDIA", "").split()).lower()
    if not want:
        return None
    names = [want + " laptop gpu", want] if laptop else [want]
    for n in names:
        for name, psid, pfid in products:
            if name.lower() == n:
                return psid, pfid
    return None


def _nvidia_product_list() -> list:
    try:
        if time.time() - os.path.getmtime(NV_CACHE) < NV_CACHE_DAYS * 86400:
            with open(NV_CACHE, "rb") as f:
                return nvidia_products(f.read())
    except Exception:
        pass
    raw = _http_get(NV_PRODUCTS_URL)
    prods = nvidia_products(raw)
    if prods:
        try:
            os.makedirs(os.path.dirname(NV_CACHE), exist_ok=True)
            with open(NV_CACHE, "wb") as f:
                f.write(raw)
        except Exception:
            pass
    return prods


def parse_nvidia_lookup(raw: bytes) -> dict:
    from urllib.parse import unquote
    d = json.loads(raw.decode("utf-8", "replace"))
    info = ((d.get("IDS") or [{}])[0] or {}).get("downloadInfo") or {}
    if not info.get("Version"):
        return {"ok": False, "error": "no_driver"}
    return {"ok": True, "version": info["Version"], "date": info.get("ReleaseDateTime", ""),
            "name": unquote(info.get("Name", "")), "url": info.get("DetailsURL", "")}


def battery_low(minimum: int = 40) -> int | None:
    """The charge in % when the PC runs on a battery below *minimum*, else
    None. A laptop that goes dark halfway through a driver is a bad evening."""
    try:
        import psutil
        b = psutil.sensors_battery()
    except Exception:
        return None
    if b is None or b.power_plugged is not False or b.percent is None or b.percent >= minimum:
        return None
    return int(b.percent)


def _is_laptop() -> bool:
    try:
        import psutil
        return psutil.sensors_battery() is not None
    except Exception:
        return False


def nvidia_latest(gpu_name: str, installed_win_version: str = "") -> dict:
    """{"ok", "version", "date", "url", "installed", "newer", "error"}.
    Goes online only with the user's consent (online_allowed) and while
    Network Access is on (network_on). Never raises."""
    installed = nvidia_display_version(installed_win_version) if installed_win_version else ""
    if not online_allowed():
        return {"ok": False, "error": "no_consent", "installed": installed}
    if not network_on():
        return {"ok": False, "error": "network_off", "installed": installed}
    try:
        ids = nvidia_match(_nvidia_product_list(), gpu_name, _is_laptop())
        if not ids:
            return {"ok": False, "error": "unknown_model", "installed": installed}
        res = parse_nvidia_lookup(_http_get(NV_LOOKUP_URL.format(psid=ids[0], pfid=ids[1])))
    except Exception as exc:
        return {"ok": False, "error": f"network: {type(exc).__name__}", "installed": installed}
    res["installed"] = installed
    if res.get("ok") and installed:
        res["newer"] = is_newer(res["version"], installed)
    _log({"event": "nvidia_check", "gpu": gpu_name, "installed": installed,
          "latest": res.get("version"), "error": res.get("error")})
    return res


# ── layer 3: BIOS (2026-12-07) ─────────────────────────────────────────────────

def bios_info() -> dict:
    """{"version", "date"} from the registry (what Windows read at boot)."""
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS")
        out = {}
        for key, name in (("version", "BIOSVersion"), ("date", "BIOSReleaseDate")):
            try:
                out[key] = str(winreg.QueryValueEx(k, name)[0]).strip()
            except OSError:
                out[key] = ""
        return out
    except Exception:
        return {}


_BOARD: dict = {}


def board_info() -> dict:
    """{"manufacturer", "product"}. From the registry, next to the BIOS: asking
    PowerShell held the window for 0.3 s on a fast PC each time the page opened
    (2026-12-13). PowerShell only where the registry is empty, and once."""
    if not _BOARD:
        _BOARD.update(_board_from_registry() or _board_from_wmi())
    return dict(_BOARD)


def _board_from_registry() -> dict:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as k:
            maker, product = (str(winreg.QueryValueEx(k, n)[0]).strip()
                              for n in ("BaseBoardManufacturer", "BaseBoardProduct"))
        return {"manufacturer": maker, "product": product} if maker and product else {}
    except OSError:
        return {}


def _board_from_wmi() -> dict:
    try:
        from core.hardware_detector import get_hardware_detector
        hd = get_hardware_detector()
        return hd._scan_motherboard() or {}
    except Exception:
        return {}


# ── log ──────────────────────────────────────────────────────────────────────

def _log(entry: dict) -> None:
    try:
        os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
        entry = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), **entry}
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except Exception:
        pass


def history(limit: int = 20) -> list[dict]:
    try:
        with open(LOG_PATH, encoding="utf-8") as f:
            rows = [json.loads(x) for x in f if x.strip()]
        return [r for r in rows if r.get("event") == "install"][-limit:]
    except Exception:
        return []
