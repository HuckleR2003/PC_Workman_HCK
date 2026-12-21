import json
import platform
import subprocess
import threading
from import_core import register_component, update_status, STATUS_OK, STATUS_STARTING
from utils.win_tools import win_tool

# Hide the transient console window when shelling out to wmic / PowerShell.
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)

try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    psutil = None
    HAS_PSUTIL = False

try:
    import GPUtil
    HAS_GPUTIL = True
except ImportError:
    HAS_GPUTIL = False


# Legacy wmic aliases -> modern CIM class names (wmic.exe is removed on Windows
# 11 24H2+ builds, so we fall back to PowerShell Get-CimInstance there).
_WMIC_TO_CIM = {
    "cpu":         "Win32_Processor",
    "memorychip":  "Win32_PhysicalMemory",
    "baseboard":   "Win32_BaseBoard",
    "diskdrive":   "Win32_DiskDrive",
    "os":          "Win32_OperatingSystem",
}


def _run_wmic(wmi_path: str, get_fields: list, timeout: int = 8) -> list:
    """Query via the legacy wmic.exe. Returns [] if wmic is missing/failed."""
    try:
        cmd = [win_tool("wmic"), wmi_path, "get", ",".join(get_fields), "/format:csv"]
        result = subprocess.run(cmd, capture_output=True, text=True,
                                errors="replace",
                                timeout=timeout, creationflags=_NO_WINDOW)
        if result.returncode != 0:
            return []
        lines = [l.strip() for l in result.stdout.splitlines() if l.strip()]
        header = None
        items = []
        for line in lines:
            parts = line.split(",")
            if header is None:
                header = [p.strip().lower() for p in parts]
                continue
            if len(parts) < len(header):
                continue
            items.append({header[i]: parts[i].strip() for i in range(len(header))})
        return items
    except Exception:
        return []


def _run_cim(wmi_path: str, get_fields: list, timeout: int = 12) -> list:
    """Modern fallback using PowerShell Get-CimInstance (works on every supported
    Windows, including 24H2+ where wmic.exe no longer ships)."""
    cls = wmi_path.strip()
    if cls.lower().startswith("path "):
        cls = cls[5:].strip()
    cls = _WMIC_TO_CIM.get(cls.lower(), cls)
    sel = ", ".join(get_fields)
    # Force UTF-8 out of PowerShell so hardware names with accents decode correctly
    # (default console codepage is cp1250/OEM on many systems and would crash the
    # subprocess reader thread on stray bytes).
    ps = ("[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; "
          f"Get-CimInstance -ClassName {cls} -ErrorAction Stop | "
          f"Select-Object {sel} | ConvertTo-Json -Compress")
    try:
        result = subprocess.run(
            [win_tool("powershell"), "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, creationflags=_NO_WINDOW)
        out = (result.stdout or "").strip()
        if not out:
            return []
        data = json.loads(out)
        if isinstance(data, dict):
            data = [data]
        items = []
        for obj in data:
            if isinstance(obj, dict):
                items.append({str(k).lower(): ("" if v is None else str(v).strip())
                              for k, v in obj.items()})
        return items
    except Exception:
        return []


def _wmic(wmi_path: str, get_fields: list, timeout: int = 8) -> list:
    """Hardware query with the legacy wmic first, CIM (PowerShell) as fallback."""
    rows = _run_wmic(wmi_path, get_fields, timeout)
    if rows:
        return rows
    return _run_cim(wmi_path, get_fields)


def parse_cim_date(raw):
    """
    A CIM/WMI date as a datetime, or None.

    Two shapes reach us. wmic gives "20260722000000.000000-000". PowerShell's
    ConvertTo-Json (the path used on Windows 11, where wmic is gone) gives
    "/Date(1784678400000)/", milliseconds since 1970. Only the first was
    handled, so My PC showed the raw "/Date(...)/" text as the GPU driver
    date and hck_GPT could not tell how old any driver was.
    """
    import datetime as _dt
    import re as _re
    raw = str(raw or "").strip()
    m = _re.search(r"Date\((-?\d+)", raw)
    try:
        if m:
            return (_dt.datetime(1970, 1, 1)
                    + _dt.timedelta(milliseconds=int(m.group(1))))
        if len(raw) >= 8 and raw[:8].isdigit():
            return _dt.datetime.strptime(raw[:8], "%Y%m%d")
    except Exception:
        return None
    return None


_NOT_A_GPU = ("basic display", "basic render", "remote display", "virtual", "parsec",
              "idd", "displaylink", "citrix", "vmware", "hyper-v")
_INTEGRATED = ("uhd graphics", "hd graphics", "iris", "radeon(tm) graphics",
               "radeon graphics", "vega 8", "vega 7", "vega 6", "vega 3",
               "intel(r) graphics", "arc(tm) graphics", "780m", "760m", "680m", "660m", "890m", "880m")


def pick_gpu_row(rows: list, name: str = "") -> dict:
    """The Win32_VideoController row of the card that matters (2026-11-28).

    rows[0] was taken. On a laptop with Intel UHD + RTX, or a desktop with
    a Radeon card next to the CPU's graphics, the first row is often the
    integrated one: the name read "Intel(R) UHD Graphics" with an RX 6600
    in the PC, and the driver age (part of the health score) was the
    Intel driver's. The row named like the NVIDIA card nvidia-smi found
    wins; else a dedicated card; else the integrated one; virtual and
    remote-desktop adapters last."""
    rows = [r for r in rows if isinstance(r, dict)]
    if not rows:
        return {}
    want = (name or "").strip().lower()
    if want and want != "not detected":
        for r in rows:
            n = (r.get("name") or "").strip().lower()
            if n and (n == want or want in n or n in want):
                return r

    def rank(r):
        n = (r.get("name") or "").lower()
        if not n or any(w in n for w in _NOT_A_GPU):
            kind = 0
        elif any(w in n for w in _INTEGRATED):
            kind = 1
        else:
            kind = 2
        try:
            ram = int(r.get("adapterram", 0) or 0)
        except (TypeError, ValueError):
            ram = 0
        return (kind, ram)
    return max(rows, key=rank)


def _fmt_driver_date(raw: str) -> str:
    dt = parse_cim_date(raw)
    if dt is not None:
        return dt.strftime("%Y-%m-%d")
    return "Unknown"


class HardwareDetector:
    def __init__(self):
        self._data: dict = {}
        self._ready = False
        self._lock = threading.Lock()
        register_component('core.hardware_detector', self, STATUS_STARTING)

    @property
    def is_ready(self) -> bool:
        return self._ready

    def scan_async(self, on_done=None):
        def _work():
            data = self._do_scan()
            with self._lock:
                self._data = data
                self._ready = True
            update_status('core.hardware_detector', STATUS_OK, "scan complete")
            if on_done:
                on_done(data)
        threading.Thread(target=_work, daemon=True).start()

    def get_data(self) -> dict:
        with self._lock:
            return dict(self._data)

    def ensure_data(self) -> dict:
        """Return scanned hardware, running a SYNCHRONOUS scan first if it hasn't
        been done yet. For background consumers (telemetry) that can't assume the
        user ever opened the My PC -> Components tab. Safe to call off the UI
        thread only - the scan shells out to wmic/PowerShell and can take seconds.
        Result is cached on the singleton, so later get_data() calls are instant."""
        with self._lock:
            if self._ready and self._data:
                return dict(self._data)
        data = self._do_scan()
        with self._lock:
            self._data = data
            self._ready = True
        try:
            update_status('core.hardware_detector', STATUS_OK, "scan complete")
        except Exception:
            pass
        return dict(data)

    def _do_scan(self) -> dict:
        return {
            "cpu": self._scan_cpu(),
            "gpu": self._scan_gpu(),
            "ram": self._scan_ram(),
            "storage": self._scan_storage(),
            "motherboard": self._scan_motherboard(),
        }

    def _scan_cpu(self) -> dict:
        info = {
            "name": "Unknown CPU",
            "cores_physical": 0,
            "cores_logical": 0,
            "freq_current_mhz": 0,
            "freq_max_mhz": 0,
            "manufacturer": "",
            "architecture": platform.machine(),
        }
        rows = _wmic("cpu", ["name", "numberofcores", "numberoflogicalprocessors",
                              "maxclockspeed", "currentclockspeed", "manufacturer"])
        if rows:
            r = rows[0]
            info["name"] = r.get("name", "Unknown CPU") or "Unknown CPU"
            info["cores_physical"] = int(r.get("numberofcores", 0) or 0)
            info["cores_logical"] = int(r.get("numberoflogicalprocessors", 0) or 0)
            info["freq_current_mhz"] = int(r.get("currentclockspeed", 0) or 0)
            info["freq_max_mhz"] = int(r.get("maxclockspeed", 0) or 0)
            info["manufacturer"] = r.get("manufacturer", "").strip()

        if HAS_PSUTIL:
            if not info["cores_physical"]:
                info["cores_physical"] = psutil.cpu_count(logical=False) or 0
            if not info["cores_logical"]:
                info["cores_logical"] = psutil.cpu_count(logical=True) or 0
            try:
                freq = psutil.cpu_freq()
                if freq:
                    if not info["freq_current_mhz"]:
                        info["freq_current_mhz"] = int(freq.current)
                    if not info["freq_max_mhz"] and freq.max:
                        info["freq_max_mhz"] = int(freq.max)
            except Exception:
                pass
        # Windows reports the BASE clock as "max" (an i5-12400F reads 2500/2500
        # while it boosts to 4400). The boost comes from the CPU table, the same
        # source hck_GPT uses (2026-12-06, audit 2.0 K7). 0 = not in the table.
        info["freq_base_mhz"] = info["freq_max_mhz"]
        info["freq_boost_mhz"] = 0
        try:
            from core.pc_insight import cpu_profile
            prof = cpu_profile()
            if prof.get("boost"):
                info["freq_boost_mhz"] = int(prof["boost"])
            if prof.get("base") and not info["freq_base_mhz"]:
                info["freq_base_mhz"] = int(prof["base"])
        except Exception:
            pass
        return info

    def _scan_gpu(self) -> dict:
        info = {
            "name": "Not detected",
            "vram_mb": 0,
            "driver_version": "",
            "driver_date": "",
            "usage_pct": 0,
            "temp_c": 0,
        }
        if HAS_GPUTIL:
            try:
                gpus = GPUtil.getGPUs()
                if gpus:
                    g = gpus[0]
                    info["name"] = g.name
                    info["vram_mb"] = int(g.memoryTotal)
                    info["usage_pct"] = int(g.load * 100)
                    info["temp_c"] = int(g.temperature)
            except Exception:
                pass

        rows = _wmic("path Win32_VideoController",
                     ["name", "adapterram", "driverversion", "driverdate"])
        if rows:
            r = pick_gpu_row(rows, info["name"])
            if info["name"] == "Not detected":
                info["name"] = r.get("name", "Unknown GPU") or "Unknown GPU"
            ram_b = int(r.get("adapterram", 0) or 0)
            if ram_b > 0 and not info["vram_mb"]:
                info["vram_mb"] = ram_b // (1024 * 1024)
            info["driver_version"] = r.get("driverversion", "").strip()
            info["driver_date"] = _fmt_driver_date(r.get("driverdate", ""))
        return info

    def _scan_ram(self) -> dict:
        info = {
            "total_gb": 0.0,
            "used_gb": 0.0,
            "free_gb": 0.0,
            "percent": 0.0,
            "speed_mhz": 0,
            "form_factor": "",
            "slots_used": 0,
            "modules": [],
        }
        if HAS_PSUTIL:
            try:
                mem = psutil.virtual_memory()
                info["total_gb"] = round(mem.total / (1024 ** 3), 1)
                info["used_gb"] = round(mem.used / (1024 ** 3), 1)
                info["free_gb"] = round(mem.available / (1024 ** 3), 1)
                info["percent"] = mem.percent
            except Exception:
                pass

        # partnumber + configuredclockspeed (2026-11-28): what the stick was
        # built for and what it runs at, so "XMP is off" is a fact
        rows = _wmic("memorychip", ["capacity", "speed", "formfactor", "manufacturer",
                                    "partnumber", "configuredclockspeed"])
        info["slots_used"] = len(rows)
        _ff_map = {8: "DIMM", 12: "SO-DIMM", 13: "SO-DIMM"}
        for r in rows:
            cap_gb = round(int(r.get("capacity", 0) or 0) / (1024 ** 3), 1)
            speed = int(r.get("speed", 0) or 0)
            ff_code = int(r.get("formfactor", 0) or 0)
            ff = _ff_map.get(ff_code, "DIMM")
            if speed > info["speed_mhz"]:
                info["speed_mhz"] = speed
            info["form_factor"] = ff
            info["modules"].append({
                "capacity_gb": cap_gb,
                "speed_mhz": speed,
                "form_factor": ff,
                "manufacturer": r.get("manufacturer", "").strip(),
                "part_number": str(r.get("partnumber", "") or "").strip(),
                "configured_mhz": int(r.get("configuredclockspeed", 0) or 0),
            })
        return info

    def _scan_storage(self) -> dict:
        drives = []
        rows = _wmic("diskdrive", ["model", "size", "mediatype"])
        for r in rows:
            size_b = int(r.get("size", 0) or 0)
            drives.append({
                "model": r.get("model", "Unknown Drive").strip(),
                "size_gb": round(size_b / (1024 ** 3), 0),
                "media_type": r.get("mediatype", "").strip(),
            })

        partitions = []
        if HAS_PSUTIL:
            try:
                for p in psutil.disk_partitions():
                    try:
                        u = psutil.disk_usage(p.mountpoint)
                        partitions.append({
                            "device": p.device,
                            "mountpoint": p.mountpoint,
                            "fstype": p.fstype,
                            "total_gb": round(u.total / (1024 ** 3), 1),
                            "used_gb": round(u.used / (1024 ** 3), 1),
                            "free_gb": round(u.free / (1024 ** 3), 1),
                            "percent": u.percent,
                        })
                    except Exception:
                        pass
            except Exception:
                pass
        return {"drives": drives, "partitions": partitions}

    def _scan_motherboard(self) -> dict:
        info = {"manufacturer": "", "product": "", "version": ""}
        rows = _wmic("baseboard", ["manufacturer", "product", "version"])
        if rows:
            r = rows[0]
            info["manufacturer"] = r.get("manufacturer", "").strip()
            info["product"] = r.get("product", "").strip()
            info["version"] = r.get("version", "").strip()
        return info


_detector_instance: HardwareDetector | None = None


def get_hardware_detector() -> HardwareDetector:
    global _detector_instance
    if _detector_instance is None:
        _detector_instance = HardwareDetector()
    return _detector_instance
