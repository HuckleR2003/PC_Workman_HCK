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

History (fix 25.12.2026): 5 s samples for 12 h in memory, as before, and a
2-minute average of every fan on disk for 30 days (data/cache/fan_history.db,
at most 12 fans, older rows removed by itself), so the Usage page survives a
restart. Measured values only, like the rest.
"""
import os
import sqlite3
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

# on disk: one average per fan every BUCKET_S, kept KEEP_DAYS
BUCKET_S = 120
KEEP_DAYS = 30
MAX_FANS = 12
_bucket: dict = {}                    # name -> [sum, n]
_bucket_start: float = 0.0
_last_prune: float = 0.0
_disk_cache: dict = {"key": None, "ts": 0.0, "rows": []}


def _db_path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "fan_history.db")


def _connect():
    path = _db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, timeout=2)
    con.execute("CREATE TABLE IF NOT EXISTS fan (ts INTEGER, name TEXT, rpm INTEGER, PRIMARY KEY (ts, name))")
    return con


def _store(rows, now: float) -> None:
    """Write one bucket of averages; once in 6 h drop rows past KEEP_DAYS."""
    global _last_prune
    if not rows:
        return
    try:
        con = _connect()
        try:
            con.executemany("INSERT OR REPLACE INTO fan (ts, name, rpm) VALUES (?, ?, ?)", rows)
            if now - _last_prune > 6 * 3600:
                _last_prune = now
                con.execute("DELETE FROM fan WHERE ts < ?", (int(now - KEEP_DAYS * 86400),))
            con.commit()
        finally:
            con.close()
        _disk_cache["key"] = None
    except Exception:
        pass


def _flush_bucket(now: float) -> None:
    """Called with _lock held: the bucket becomes rows on disk."""
    global _bucket, _bucket_start
    rows = [(int(_bucket_start), name, int(round(sm / n)))
            for name, (sm, n) in list(_bucket.items())[:MAX_FANS] if n]
    _bucket, _bucket_start = {}, now
    if rows:
        threading.Thread(target=_store, args=(rows, now), daemon=True, name="fan-history").start()


def _disk_rows(seconds: int, now: float) -> list:
    """[(ts, name, rpm)] from disk for the last *seconds*, cached a minute."""
    key = int(seconds)
    if _disk_cache["key"] == key and now - _disk_cache["ts"] < 60:
        return _disk_cache["rows"]
    rows = []
    try:
        if os.path.exists(_db_path()):
            con = sqlite3.connect(_db_path(), timeout=1)
            try:
                rows = con.execute("SELECT ts, name, rpm FROM fan WHERE ts >= ? ORDER BY ts",
                                   (int(now - seconds),)).fetchall()
            finally:
                con.close()
    except Exception:
        rows = []
    _disk_cache.update(key=key, ts=now, rows=rows)
    return rows


def _merged(seconds: int, now: float) -> dict:
    """name -> [(ts, rpm)]: disk averages before the first sample in memory,
    then the memory samples."""
    cutoff = now - seconds
    with _lock:
        mem = {name: [(ts, rpm) for ts, rpm in dq if ts >= cutoff] for name, dq in _history.items()}
    out = {}
    for ts, name, rpm in _disk_rows(seconds, now):
        first = mem.get(name)
        if first and ts >= first[0][0] - BUCKET_S:
            continue
        out.setdefault(name, []).append((float(ts), int(rpm)))
    for name, pts in mem.items():
        out.setdefault(name, []).extend(pts)
    return out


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
    global _current, _current_ts, _source, _last_sample, _bucket_start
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
        if fans:
            if not _bucket_start:
                _bucket_start = now
            for f in fans:
                b = _bucket.setdefault(f["name"], [0, 0])
                b[0] += f["rpm"]
                b[1] += 1
            if now - _bucket_start >= BUCKET_S:
                _flush_bucket(now)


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
            "lhm": "LibreHardwareMonitor",
            "hwinfo": "HWiNFO"}.get(source(), "")


def history(seconds: int) -> dict:
    """name -> [rpm, ...] for the last *seconds*, oldest first. Measured
    samples only (memory, then the averages on disk before them); a fan with
    fewer than two samples is left out."""
    return {name: [rpm for _ts, rpm in pts]
            for name, pts in _merged(seconds, time.time()).items() if len(pts) >= 2}


def history_xy(seconds: int) -> dict:
    """Like history(), with time: name -> [(seconds_ago, rpm), ...]. Fans
    that appeared at different moments stay aligned on one time axis."""
    now = time.time()
    return {name: [(now - ts, rpm) for ts, rpm in pts]
            for name, pts in _merged(seconds, now).items() if len(pts) >= 2}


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
    global _current, _current_ts, _source, _last_sample, _bucket, _bucket_start
    with _lock:
        _current, _current_ts, _source, _last_sample = [], 0.0, "", 0.0
        _history.clear()
        _bucket, _bucket_start = {}, 0.0
        _disk_cache.update(key=None, ts=0.0, rows=[])
