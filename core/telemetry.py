"""
Anonymous hardware telemetry  -  PC Workman
===========================================
One small report about the HARDWARE the app runs on, so a fault that only
shows up on one CPU, GPU or board (say, one AMD model) can be found, and so
upgrade and compatibility suggestions can be checked against real machines.
Everything goes through core.network's single gate: with the switch in
Settings off, this module sends nothing at all.

What it sends (2.0.0, schema 2), and nothing else:
    install_id   a one-way SHA-256 hash of a random number made on this PC.
                 The raw number never leaves the PC and the hash cannot be
                 turned back into it. It stays the same for this install, so
                 reports from the same PC can be counted once; it is not your
                 name, your account or a hardware serial number.
    app_version  e.g. 2.0.0
    os           Windows version and build
    country      two letters from the Windows region setting (never from an IP)
    cpu / cpu_cores / gpu / ram_gb / ram_mhz / disks / motherboard
                 hardware MODELS and sizes
    screens      up to 4 monitors: resolution, refresh rate, Windows scaling

What it never sends: load, usage, temperatures, averages, how long or how
often you use the app, process or program names, file names or paths, user or
machine names, IP addresses, serial numbers, or anything you type.

When: at most one report a day, shortly after the app starts. No hourly
reports and no report on exit (both existed up to 1.9.x and were removed in
2.0.0 to send less). `build_payload()` returns the exact dict that is sent, so
the Settings dialog shows the user the literal payload.
"""
from __future__ import annotations

import hashlib
import locale
import platform
import threading
import time

# Deployed Cloudflare Worker endpoint (cloudflare/telemetry-worker.js).
ENDPOINT = "https://pcworkmantelemetry.firmuga-marcin-s.workers.dev"

SCHEMA = 2
# At most one report per this many seconds (a little under a day, so a PC
# started at 8:00 one day and 7:30 the next still reports both days).
MIN_GAP_S = 20 * 60 * 60
_ID_SALT = "pcworkman-telemetry-v2:"

_reporter = {"thread": None, "stop": threading.Event()}

# 2.0.0 (11.12): while the welcome window is open the first report waits, so
# the snapshot switch shown there decides before anything is sent.
_free = threading.Event()
_free.set()


def hold_for_welcome() -> None:
    """Called by startup when the welcome window is about to open."""
    _free.clear()


def welcome_closed() -> None:
    """Called when the welcome window closes, or fails to open."""
    _free.set()


def _os_info() -> str:
    try:
        return f"{platform.system()} {platform.release()} (build {platform.version()})"
    except Exception:
        return ""


def _country() -> str:
    """Two-letter region from the OS locale - never from an IP address."""
    try:
        loc = (locale.getdefaultlocale()[0] or "")
        return loc.split("_")[-1] if "_" in loc else ""
    except Exception:
        return ""


def anonymous_id() -> str:
    """One-way hash of the random per-install number in settings/network.json.
    Only this hash is sent, never the number itself."""
    from core import network
    raw = network.get_install_id()
    return hashlib.sha256((_ID_SALT + raw).encode("utf-8")).hexdigest()[:32]


MAX_SCREENS = 4


def _screens() -> list:
    """Every monitor: physical resolution, refresh rate, Windows scaling and
    which one is primary. Sizes only - never monitor names, serials or EDID.

    Added 2026-11-16 so layout work (the 125% Services loop, small laptop
    screens, ultrawides) can be judged by what users actually run.

    Resolution and refresh come from EnumDisplaySettings, which reports the
    real mode whatever the process DPI awareness is. Scaling comes from
    GetDpiForMonitor; startup.py makes the app per-monitor DPI aware, so it is
    correct in the app (a DPI-unaware test process reads 100%)."""
    out = []
    try:
        import ctypes
        from ctypes import wintypes

        # Private DLL handles: setting argtypes here must not change how the
        # rest of the app calls ctypes.windll.user32.
        user32 = ctypes.WinDLL("user32")
        try:
            shcore = ctypes.WinDLL("shcore")
        except OSError:
            shcore = None

        class MONITORINFOEXW(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                        ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD),
                        ("szDevice", wintypes.WCHAR * 32)]

        class DEVMODEW(ctypes.Structure):
            _fields_ = [("dmDeviceName", wintypes.WCHAR * 32),
                        ("dmSpecVersion", wintypes.WORD), ("dmDriverVersion", wintypes.WORD),
                        ("dmSize", wintypes.WORD), ("dmDriverExtra", wintypes.WORD),
                        ("dmFields", wintypes.DWORD),
                        ("dmPositionX", wintypes.LONG), ("dmPositionY", wintypes.LONG),
                        ("dmDisplayOrientation", wintypes.DWORD),
                        ("dmDisplayFixedOutput", wintypes.DWORD),
                        ("dmColor", ctypes.c_short), ("dmDuplex", ctypes.c_short),
                        ("dmYResolution", ctypes.c_short), ("dmTTOption", ctypes.c_short),
                        ("dmCollate", ctypes.c_short), ("dmFormName", wintypes.WCHAR * 32),
                        ("dmLogPixels", wintypes.WORD), ("dmBitsPerPel", wintypes.DWORD),
                        ("dmPelsWidth", wintypes.DWORD), ("dmPelsHeight", wintypes.DWORD),
                        ("dmDisplayFlags", wintypes.DWORD),
                        ("dmDisplayFrequency", wintypes.DWORD),
                        ("dmICMMethod", wintypes.DWORD), ("dmICMIntent", wintypes.DWORD),
                        ("dmMediaType", wintypes.DWORD), ("dmDitherType", wintypes.DWORD),
                        ("dmReserved1", wintypes.DWORD), ("dmReserved2", wintypes.DWORD),
                        ("dmPanningWidth", wintypes.DWORD), ("dmPanningHeight", wintypes.DWORD)]

        ENUM_CURRENT_SETTINGS = -1
        MONITORINFOF_PRIMARY = 1
        MDT_EFFECTIVE_DPI = 0

        MonitorEnumProc = ctypes.WINFUNCTYPE(
            wintypes.BOOL, wintypes.HMONITOR, wintypes.HDC,
            ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
        user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.c_void_p,
                                               MonitorEnumProc, wintypes.LPARAM]
        user32.GetMonitorInfoW.argtypes = [wintypes.HMONITOR,
                                           ctypes.POINTER(MONITORINFOEXW)]
        user32.EnumDisplaySettingsW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD,
                                                ctypes.POINTER(DEVMODEW)]

        def _one(hmon, _hdc, _rect, _data):
            try:
                mi = MONITORINFOEXW()
                mi.cbSize = ctypes.sizeof(MONITORINFOEXW)
                if not user32.GetMonitorInfoW(hmon, ctypes.byref(mi)):
                    return True
                r = mi.rcMonitor
                w, h, hz = r.right - r.left, r.bottom - r.top, 0
                dm = DEVMODEW()
                dm.dmSize = ctypes.sizeof(DEVMODEW)
                if user32.EnumDisplaySettingsW(mi.szDevice, ENUM_CURRENT_SETTINGS & 0xFFFFFFFF,
                                               ctypes.byref(dm)):
                    w, h, hz = int(dm.dmPelsWidth), int(dm.dmPelsHeight), int(dm.dmDisplayFrequency)
                scale = 100
                if shcore is not None:
                    dx, dy = wintypes.UINT(), wintypes.UINT()
                    if shcore.GetDpiForMonitor(hmon, MDT_EFFECTIVE_DPI,
                                               ctypes.byref(dx), ctypes.byref(dy)) == 0 and dx.value:
                        scale = round(dx.value * 100 / 96)
                out.append({"w": w, "h": h, "hz": hz if hz > 1 else 0, "scale": scale,
                            "primary": bool(mi.dwFlags & MONITORINFOF_PRIMARY)})
            except Exception:
                pass
            return True

        user32.EnumDisplayMonitors(None, None, MonitorEnumProc(_one), 0)
    except Exception:
        return []
    out.sort(key=lambda s: not s["primary"])          # primary first
    return out[:MAX_SCREENS]


def _resolve_version(app_version: str = "") -> str:
    """Use the caller's version, else the ONE version source
    (utils/app_version.py). The old approach read startup.py as a FILE, which
    does not exist inside a frozen dist - the Settings 'send on enable' path
    silently reported the stale fallback there."""
    if app_version:
        return app_version
    try:
        from utils.app_version import APP_VERSION
        return APP_VERSION
    except Exception:
        return "unknown"


def build_payload(app_version: str = "") -> dict:
    """The exact anonymous snapshot we would send. Safe to show the user verbatim."""
    payload = {
        "schema":      SCHEMA,
        "install_id":  anonymous_id(),
        "app_version": _resolve_version(app_version),
        "os":          _os_info(),
        "country":     _country(),
        "cpu":         "",
        "cpu_cores":   0,
        "gpu":         "",
        "ram_gb":      0,
        "ram_mhz":     0,
        "disks":       [],
        "motherboard": "",
        "screens":     _screens(),
    }
    try:
        from core.hardware_detector import get_hardware_detector
        hw  = get_hardware_detector().get_data()
        cpu = hw.get("cpu") or {}
        gpu = hw.get("gpu") or {}
        ram = hw.get("ram") or {}
        mb  = hw.get("motherboard") or {}
        payload["cpu"]       = cpu.get("name", "") or ""
        payload["cpu_cores"] = int(cpu.get("cores_physical", 0) or 0)
        payload["gpu"]       = gpu.get("name", "") or ""
        payload["ram_gb"]    = round(ram.get("total_gb", 0) or 0)
        payload["ram_mhz"]   = int(ram.get("speed_mhz", 0) or 0)
        payload["motherboard"] = " ".join(
            x for x in (mb.get("manufacturer", ""), mb.get("product", "")) if x
        ).strip()
        for d in (hw.get("storage") or {}).get("drives", [])[:4]:
            payload["disks"].append({
                "model": d.get("model", ""),
                "size_gb": d.get("size_gb", 0),
                "type": d.get("media_type", ""),
            })
    except Exception:
        pass
    return payload


def send(app_version: str = "", timeout: float = 6.0) -> bool:
    """Send the snapshot if (and only if) telemetry is on. Returns success.

    Runs a synchronous hardware scan first so the payload carries real specs even
    when the user never opened the My PC -> Components tab. Call off the UI thread."""
    from core import network
    if not network.telemetry_enabled() or not ENDPOINT:
        return False
    try:
        from core.hardware_detector import get_hardware_detector
        get_hardware_detector().ensure_data()   # blocks until specs are known
    except Exception:
        pass
    payload = build_payload(app_version)
    # The scan above can take seconds. A switch flipped meanwhile (welcome
    # window, Settings) wins: nothing goes out after the click.
    if not network.telemetry_enabled():
        return False
    return network.post_json(ENDPOINT, payload, timeout=timeout)


def report_if_due(app_version: str = "", timeout: float = 6.0) -> bool:
    """Send one report unless one already went out in the last MIN_GAP_S."""
    from core import network
    if not network.telemetry_enabled():
        return False
    if time.time() - network.last_report_at() < MIN_GAP_S:
        return False
    ok = send(app_version, timeout=timeout)
    if ok:
        network.mark_reported()
    return ok


def start_reporting(app_version: str = "", first_delay_s: float = 2.0) -> None:
    """One report shortly after start, at most once a day. Nothing while the
    app runs and nothing on exit. Safe to call more than once."""
    if _reporter["thread"] is not None:
        return
    stop = _reporter["stop"]

    def _once():
        if stop.wait(first_delay_s):
            return
        while not _free.wait(1.0):           # the welcome window is still open
            if stop.is_set():
                return
        try:
            report_if_due(app_version)
        except Exception:
            pass

    t = threading.Thread(target=_once, daemon=True, name="telemetry")
    _reporter["thread"] = t
    t.start()
