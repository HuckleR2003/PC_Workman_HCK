# core/fan_sensors.py
"""
The one source of fan readings (2026-11-14).

Until now the fan pages had no source at all. "FANS - Hardware Info" drew
random numbers under the title "Real-time fan monitoring" and listed cooler
models nobody owns; the usage charts were random walks; My PC printed two
hard-coded RPM values. Windows does not report fan speed to applications, so
the only honest reading is one a sensor driver gives us.

The rule this module exists to enforce:

    A fan speed on screen is a measurement, or it is not there.

`core.live_collector` reads fan RPM from the OpenHardwareMonitor /
LibreHardwareMonitor web server (the same request that already brings the
voltages) and hands every tick to `record()`. UI pages call `measured()` and
`history()`. When no sensor answers, both return nothing and the pages show
an empty state that says so.
"""
import threading
import time
from collections import deque

SAMPLE_INTERVAL_S = 5                 # history resolution
_HISTORY_SECONDS = 12 * 3600          # longest range the usage page offers
_MAXLEN = _HISTORY_SECONDS // SAMPLE_INTERVAL_S

_lock = threading.Lock()
_current: list = []                   # [{"name": str, "rpm": int}, ...]
_current_ts: float = 0.0
_source: str = ""                     # "" | "ohm" | "lhm"
_history: dict = {}                   # name -> deque[(ts, rpm)]
_last_sample: float = 0.0


def clean(raw) -> list:
    """Normalise a list of fan dicts: named, numeric, non-negative."""
    out = []
    for f in raw or []:
        try:
            name = str(f.get("name", "")).strip()
            rpm = int(float(f.get("rpm", -1)))
        except Exception:
            continue
        if name and rpm >= 0:
            out.append({"name": name, "rpm": rpm})
    return out


def record(fans, source: str = "", now: float = None) -> None:
    """Store one reading. Called by the live collector on every tick."""
    global _current, _current_ts, _source, _last_sample
    now = time.time() if now is None else now
    fans = clean(fans)
    with _lock:
        _current = fans
        _current_ts = now
        _source = source if fans else ""
        if fans and now - _last_sample >= SAMPLE_INTERVAL_S:
            _last_sample = now
            for f in fans:
                _history.setdefault(
                    f["name"], deque(maxlen=_MAXLEN)).append((now, f["rpm"]))


def measured(max_age: float = 15.0) -> list:
    """Fans measured right now. Empty when no sensor is answering, or when
    the last reading is older than *max_age* seconds (sensor went away)."""
    with _lock:
        if not _current or time.time() - _current_ts > max_age:
            return []
        return [dict(f) for f in _current]


def source() -> str:
    """Which daemon the readings come from: '', 'ohm' or 'lhm'."""
    with _lock:
        return _source


def source_label() -> str:
    return {"ohm": "OpenHardwareMonitor",
            "lhm": "LibreHardwareMonitor"}.get(source(), "")


def history(seconds: int) -> dict:
    """name -> [rpm, ...] for the last *seconds*, oldest first. Measured
    samples only; a fan with fewer than two samples is left out."""
    cutoff = time.time() - seconds
    with _lock:
        out = {}
        for name, dq in _history.items():
            pts = [rpm for ts, rpm in dq if ts >= cutoff]
            if len(pts) >= 2:
                out[name] = pts
        return out


def history_xy(seconds: int) -> dict:
    """Like history(), with time: name -> [(seconds_ago, rpm), ...]. Fans
    that appeared at different moments stay aligned on one time axis."""
    now = time.time()
    cutoff = now - seconds
    with _lock:
        out = {}
        for name, dq in _history.items():
            pts = [(now - ts, rpm) for ts, rpm in dq if ts >= cutoff]
            if len(pts) >= 2:
                out[name] = pts
        return out


_SENSOR_APPS = ("librehardwaremonitor.exe", "openhardwaremonitor.exe")


# LibreHardwareMonitor 0.9.5 (2026-01-07) replaced the WinRing0 driver with
# PawnIO; OpenHardwareMonitor never did
SAFE_LHM = (0, 9, 5)


def _running_sensor_apps() -> list:
    """[(name, path)]. Names come from the process table; only a sensor app's
    own process is opened, for its path."""
    import psutil
    from utils.process_table import read
    out = []
    for pid, row in read().items():
        name = (row[0] if isinstance(row, tuple) else row.get("name", "")) or ""
        if name.lower() in _SENSOR_APPS:
            try:
                out.append((name, psutil.Process(pid).exe()))
            except Exception:
                out.append((name, ""))
    return out


def _file_version(path: str) -> tuple:
    import win32api
    v = win32api.GetFileVersionInfo(path, "\\")
    return (v["FileVersionMS"] >> 16, v["FileVersionMS"] & 0xFFFF, v["FileVersionLS"] >> 16)


def _driver_service() -> str:
    """The sensor app whose WinRing0 service Windows still lists, or ""."""
    import winreg
    for svc, app in (("R0LibreHardwareMonitor", "LibreHardwareMonitor"), ("R0OpenHardwareMonitor", "OpenHardwareMonitor")):
        try:
            winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, rf"SYSTEM\CurrentControlSet\Services\{svc}"))
            return app
        except OSError:
            continue
    return ""


def old_driver(apps=None, version=_file_version, service=_driver_service) -> dict | None:
    """{"app", "version"} when a sensor app with the WinRing0 driver is here
    (2026-12-12). The driver has a known hole (CVE-2020-14979) and Windows
    Defender reports it. Only told, with the way to a newer one."""
    try:
        for name, path in _running_sensor_apps() if apps is None else apps:
            app = "OpenHardwareMonitor" if name.lower().startswith("open") else "LibreHardwareMonitor"
            try:
                v = version(path)
            except Exception:
                v = ()
            if app == "OpenHardwareMonitor" or (v and v < SAFE_LHM):
                return {"app": app, "version": ".".join(map(str, v)) if v else ""}
        left = service()
        return {"app": left, "version": ""} if left else None
    except Exception:
        return None


def diagnose(probe=None, process_names=None) -> dict:
    """_state() plus "old" when the sensor app should be updated."""
    res = _state(probe, process_names)
    old = old_driver()
    if old:
        res["old"] = old
    return res


def _state(probe=None, process_names=None) -> dict:
    """Why fan speeds are (or are not) on screen (2.0.0, FAN stage B,
    2026-12-07). Slow (a localhost request, up to ~2 s): call it off the UI
    thread. Reads only; nothing is installed, started or changed.

    state:
      "measuring"      - a sensor app reports fans right now
      "server_no_fans" - its web server answers, but lists no fan
      "app_no_server"  - LibreHardwareMonitor runs, its web server is off
      "absent"         - no sensor app at all
    """
    fans = measured()
    if fans:
        return {"state": "measuring", "fans": len(fans), "source": source_label()}
    if probe is None:
        try:
            from core.live_collector import fetch_mb_sensors as probe
        except Exception:
            probe = None
    data = {}
    try:
        data = probe() if probe else {}
    except Exception:
        data = {}
    raw_fans = clean((data or {}).get("fans"))
    if raw_fans:
        record(raw_fans, (data or {}).get("source", ""))
        return {"state": "measuring", "fans": len(raw_fans), "source": source_label()}
    if (data or {}).get("answered"):
        return {"state": "server_no_fans", "port": data["answered"]}
    if process_names is None:
        try:
            import psutil
            process_names = {(p.info.get("name") or "").lower()
                             for p in psutil.process_iter(["name"])}
        except Exception:
            process_names = set()
    running = next((n for n in _SENSOR_APPS if n in process_names), "")
    if running:
        return {"state": "app_no_server", "app": running}
    return {"state": "absent"}


def _reset_for_tests() -> None:
    global _current, _current_ts, _source, _last_sample
    with _lock:
        _current, _current_ts, _source, _last_sample = [], 0.0, "", 0.0
        _history.clear()
