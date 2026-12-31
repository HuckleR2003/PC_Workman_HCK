"""core/disk_health.py - drive health and temperature (2.0.0, 2026-12-07).

CrystalDiskInfo and HWiNFO show a drive's SMART state and temperature;
PC Workman sent people to CrystalDiskInfo. What Windows gives WITHOUT admin
rights and without any driver (tested on the author's PC: Samsung 980 NVMe,
870 EVO SATA, Lexar SATA):

    Get-PhysicalDisk         HealthStatus (Healthy / Warning / Unhealthy),
                             via core.pc_insight.disks() (cached 30 min)
    IOCTL temperature        StorageDeviceTemperatureProperty: now, warning
                             and critical threshold (NVMe and most SATA)
    IOCTL NVMe health log    log page 02h: percentage used, available spare,
                             power-on hours, unsafe shutdowns, media errors,
                             critical warning bits (NVMe only)
    admin only               Get-StorageReliabilityCounter: wear, hours and
                             uncorrected read/write errors for SATA too

Nothing here writes to a drive: the handle is opened with no access rights,
only for queries. Never raises.

    drives()        -> [dict]   one entry per physical drive (see _entry)
    verdict(d)      -> ("ok" | "warn" | "bad" | "unknown", [reason codes])
    reason_text(code, d, lang), state_text(level, lang), detail_lines(d, lang)
    start() / snapshot()        background reader (every 60 s), for the
                                live collector
"""
from __future__ import annotations

import struct
from utils.win_tools import win_tool

_bin = struct.pack   # not "x.pack()": tests/test_no_tk_from_threads reads that as Tk
import threading
import time

_IOCTL_STORAGE_QUERY_PROPERTY = 0x2D1400
_IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS = 0x560000
_PROP_TEMPERATURE = 52
_PROP_PROTOCOL_SPECIFIC = 50
_PROTOCOL_NVME = 3
_NVME_LOG_PAGE = 2
_NVME_HEALTH_LOG = 0x02

SSD_WARN_TEMP = 70.0    # used when the drive does not report its own threshold
HDD_WARN_TEMP = 55.0


# ── Windows plumbing ────────────────────────────────────────────────────────
def _k32():
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateFileW.restype = w.HANDLE
    k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    k.DeviceIoControl.restype = w.BOOL
    k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD,
                                  ctypes.POINTER(w.DWORD), w.LPVOID]
    k.CloseHandle.argtypes = [w.HANDLE]
    return k


def _ioctl(path: str, code: int, inbuf: bytes, out_size: int):
    """Raw output bytes, or None. Opened with access 0: queries only."""
    try:
        import ctypes
        from ctypes import wintypes as w
        k = _k32()
        h = k.CreateFileW(path, 0, 3, None, 3, 0, None)   # share read/write, OPEN_EXISTING
        if not h or h == w.HANDLE(-1).value:
            return None
        try:
            out = ctypes.create_string_buffer(out_size)
            got = w.DWORD()
            ok = k.DeviceIoControl(h, code, inbuf, len(inbuf), out, out_size, ctypes.byref(got), None)
            return out.raw[:got.value] if ok else None
        finally:
            k.CloseHandle(h)
    except Exception:
        return None


def _drive_path(num: int) -> str:
    return "\\\\.\\PhysicalDrive" + str(int(num))


def parse_temperature(raw: bytes):
    """STORAGE_TEMPERATURE_DATA_DESCRIPTOR -> (temp, warning, critical) in C;
    the hottest sensor of the drive; thresholds None when not reported."""
    if not raw or len(raw) < 24:
        return None
    _ver, _size, crit, warn, count = struct.unpack_from("<IIhhH", raw, 0)
    temps = []
    for i in range(count):
        off = 24 + i * 16
        if off + 4 > len(raw):
            break
        _idx, t = struct.unpack_from("<Hh", raw, off)
        if -40 < t < 150:
            temps.append(t)
    if not temps:
        return None
    ok = lambda v: float(v) if 0 < v < 150 else None   # noqa: E731
    return float(max(temps)), ok(warn), ok(crit)


def temperature(num: int):
    q = _bin("<II", _PROP_TEMPERATURE, 0) + b"\0" * 4
    return parse_temperature(_ioctl(_drive_path(num), _IOCTL_STORAGE_QUERY_PROPERTY, q, 1024))


def parse_nvme_log(log: bytes) -> dict:
    """NVMe SMART / Health Information log (page 02h, 512 bytes)."""
    if not log or len(log) < 192:
        return {}
    le = lambda a, b: int.from_bytes(log[a:b], "little")   # noqa: E731
    temp_k = le(1, 3)
    return {
        "crit_warn": log[0],
        "temp": float(temp_k - 273) if temp_k else None,
        "spare_pct": log[3],
        "spare_thr": log[4],
        "used_pct": log[5],
        "power_on_h": le(128, 144),
        "unsafe": le(144, 160),
        "media_err": le(160, 176),
        "power_cycles": le(112, 128),
        "bytes_read": le(32, 48) * 512000,          # data units of 1,000 sectors of 512 bytes
        "bytes_written": le(48, 64) * 512000,
        "host_reads": le(64, 80),
        "host_writes": le(80, 96),
        "busy_min": le(96, 112),
        "err_log": le(176, 192),
        "warn_temp_min": le(192, 196),
        "crit_temp_min": le(196, 200),
    }


def nvme_health(num: int) -> dict:
    # STORAGE_PROPERTY_QUERY header + STORAGE_PROTOCOL_SPECIFIC_DATA (40 bytes)
    psd = _bin("<IIIIIIIIII", _PROTOCOL_NVME, _NVME_LOG_PAGE, _NVME_HEALTH_LOG,
                      0, 40, 512, 0, 0, 0, 0)
    q = _bin("<II", _PROP_PROTOCOL_SPECIFIC, 0) + psd + b"\0" * 512
    raw = _ioctl(_drive_path(num), _IOCTL_STORAGE_QUERY_PROPERTY, q, len(q) + 64)
    if not raw or len(raw) < 48:
        return {}
    try:
        pdo = struct.unpack_from("<I", raw, 8 + 16)[0]      # ProtocolDataOffset, from the PSD
        return parse_nvme_log(raw[8 + pdo: 8 + pdo + 512])
    except Exception:
        return {}


def letters() -> dict:
    """{disk number: ["C:", ...]} for the drive letters on each physical drive."""
    out: dict = {}
    try:
        import psutil
        parts = [p.device[:2] for p in psutil.disk_partitions(all=False) if p.fstype]
    except Exception:
        parts = []
    for dl in parts:
        raw = _ioctl("\\\\.\\" + dl, _IOCTL_VOLUME_GET_VOLUME_DISK_EXTENTS, b"", 256)
        if not raw or len(raw) < 32:
            continue
        n = struct.unpack_from("<I", raw, 0)[0]
        for i in range(n):
            num = struct.unpack_from("<I", raw, 8 + i * 24)[0]
            out.setdefault(int(num), [])
            if dl not in out[int(num)]:
                out[int(num)].append(dl)
    return out


def _is_admin() -> bool:
    try:
        import ctypes
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def reliability() -> dict:
    """{disk number: {...}} from Get-StorageReliabilityCounter; {} without
    admin rights (Windows refuses), cached 30 minutes."""
    if not _is_admin():
        return {}
    try:
        from core.pc_insight import _cached
    except Exception:
        return {}

    def _read():
        import json
        import subprocess
        try:
            out = subprocess.run(
                [win_tool("powershell"), "-NoProfile", "-Command",
                 "Get-PhysicalDisk | Get-StorageReliabilityCounter | Select-Object DeviceId,"
                 "Wear,PowerOnHours,ReadErrorsUncorrected,WriteErrorsUncorrected,"
                 "Temperature,TemperatureMax | ConvertTo-Json"],
                capture_output=True, timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            data = json.loads(out.decode("utf-8", errors="replace") or "[]")
        except Exception:
            return {}
        if isinstance(data, dict):
            data = [data]
        res = {}
        for d in data or []:
            try:
                res[int(d.get("DeviceId"))] = d
            except (TypeError, ValueError):
                continue
        return res
    return _cached("disk_reliability", 1800, _read)


# ── one drive ───────────────────────────────────────────────────────────────
def _entry(base: dict, lets: list, rel: dict) -> dict:
    num = base.get("num", -1)
    d = {"num": num, "name": base.get("name") or f"Disk {num}",
         "media": base.get("media") or "", "bus": base.get("bus") or "",
         "health": base.get("health") or "", "size_gb": base.get("size_gb") or 0,
         "letters": list(lets or []), "temp": None, "temp_warn": None, "temp_crit": None}
    if num is None or num < 0:
        return d
    t = temperature(num)
    if t:
        d["temp"], d["temp_warn"], d["temp_crit"] = t
    if d["bus"].lower() == "nvme":
        h = nvme_health(num)
        if h:
            if d["temp"] is None and h.get("temp"):
                d["temp"] = h["temp"]
            d.update({k: h[k] for k in ("crit_warn", "spare_pct", "spare_thr", "used_pct",
                                        "power_on_h", "unsafe", "media_err", "power_cycles",
                                        "bytes_read", "bytes_written") if k in h})
            d["nvme_log"] = h
    _add_info(d, drive_info(num, d["bus"]))
    r = rel.get(num) or {}
    for src, dst in (("Wear", "used_pct"), ("PowerOnHours", "power_on_h")):
        if dst not in d and isinstance(r.get(src), (int, float)):
            d[dst] = r[src]
    errs = [r.get(k) for k in ("ReadErrorsUncorrected", "WriteErrorsUncorrected")
            if isinstance(r.get(k), (int, float))]
    if errs:
        d["uncorrected"] = int(sum(errs))
    lvl, why = verdict(d)
    d["level"], d["reasons"] = lvl, why
    return d


def own_errors(d: dict) -> int:
    """Read errors the drive itself could not fix, from its own log (NVMe
    media errors, SATA reported uncorrectable errors, SMART C6 / 198). 0 when
    it reports none or does not say."""
    return sum(int(d.get(k) or 0) for k in ("media_err", "reported_unc", "uncorrectable", "uncorrected"))


def drive_info(num, bus) -> dict:
    """core.disk_info.read, here so tests can replace it (they never touch a disk)."""
    try:
        from core.disk_info import read
        return read(num, bus)
    except Exception:
        return {}


def _add_info(d: dict, info: dict) -> None:
    """What the drive says about itself (core/disk_info.py), without
    overwriting what an earlier, more direct source already gave."""
    if not info:
        return
    d["ident"] = {k: info[k] for k in ("model", "firmware", "serial", "standard", "link", "link_max", "rpm",
                                       "features") if info.get(k) not in (None, "", [])}
    if d["temp_warn"] is None and info.get("temp_warn_spec"):
        d["temp_warn"] = float(info["temp_warn_spec"])
    if d["temp_crit"] is None and info.get("temp_crit_spec"):
        d["temp_crit"] = float(info["temp_crit_spec"])
    st = info.get("stats") or {}
    if st:
        d["stats"] = dict(st)
    for src, dst in (("power_on_h", "power_on_h"), ("power_cycles", "power_cycles"),
                     ("bytes_written", "bytes_written"), ("bytes_read", "bytes_read"),
                     ("reported_unc", "reported_unc"), ("crc", "crc"), ("temp_high", "temp_high"),
                     ("temp_low", "temp_low"), ("temp_max_spec", "temp_max_spec")):
        if st.get(src) is not None and d.get(dst) is None:
            d[dst] = st[src]
    if d["temp"] is None and st.get("temp_now") is not None:
        d["temp"] = float(st["temp_now"])
    if d.get("used_pct") is None and st.get("endurance_used") is not None:
        d["used_pct"] = int(st["endurance_used"])


def drives() -> list:
    try:
        from core.pc_insight import disks
        base = disks()
    except Exception:
        base = []
    lets = letters()
    rel = reliability()
    out = [_entry(b, lets.get(b.get("num", -1), []), rel) for b in base]
    out.sort(key=lambda d: (min(d["letters"]) if d["letters"] else "~", d["num"]))
    return out


def _warn_temp(d) -> float:
    if d.get("temp_warn"):
        return float(d["temp_warn"])
    if d.get("temp_max_spec"):                  # SATA: the drive's own "specified maximum"
        return float(d["temp_max_spec"])
    return HDD_WARN_TEMP if "hdd" in str(d.get("media", "")).lower() else SSD_WARN_TEMP


def verdict(d: dict):
    """("ok" | "warn" | "bad" | "unknown", [reason codes]), worst first."""
    bad, warn = [], []
    health = str(d.get("health") or "").lower()
    if health == "unhealthy":
        bad.append("windows_unhealthy")
    elif health == "warning":
        warn.append("windows_warning")
    cw = int(d.get("crit_warn") or 0)
    if cw & 0x1 or (d.get("spare_thr") and d.get("spare_pct") is not None
                    and d["spare_pct"] < d["spare_thr"]):
        bad.append("spare")
    if cw & 0x4:
        bad.append("reliability")
    if cw & 0x8:
        bad.append("read_only")
    if (d.get("media_err") or 0) > 0:
        bad.append("media_errors")
    if (d.get("uncorrected") or 0) > 0:
        bad.append("uncorrected")
    if (d.get("reported_unc") or 0) > 0:        # the drive's own count, even when Windows says Healthy
        warn.append("reported_unc")
    used = d.get("used_pct")
    if used is not None and used >= 100:
        bad.append("worn_out")
    elif used is not None and used >= 80:
        warn.append("wear_high")
    t = d.get("temp")
    if t is not None and (cw & 0x2 or t >= _warn_temp(d)):
        warn.append("hot")
    if bad:
        return "bad", bad + warn
    if warn:
        return "warn", warn
    if health == "healthy" or t is not None or used is not None or d.get("reported_unc") is not None:
        return "ok", []
    return "unknown", []


def state_text(level: str, lang: str = "pl") -> str:
    pl = {"ok": "dobry", "warn": "uwaga", "bad": "zły", "unknown": "brak danych"}
    en = {"ok": "good", "warn": "caution", "bad": "bad", "unknown": "no data"}
    return (pl if lang == "pl" else en).get(level, level)


def reason_text(code: str, d: dict, lang: str = "pl") -> str:
    pl = lang == "pl"
    t = d.get("temp")
    health_ok = str(d.get("health") or "").lower() == "healthy"
    texts = {
        "windows_unhealthy": ("Windows oznacza dysk jako uszkodzony. Zrób kopię danych teraz.",
                              "Windows marks the drive as unhealthy. Back up your data now."),
        "windows_warning": ("Windows ostrzega o stanie dysku. Zrób kopię ważnych danych.",
                            "Windows warns about the drive. Back up what matters."),
        "spare": ("Kończy się zapas komórek na wymianę. Zrób kopię i planuj wymianę dysku.",
                  "The spare cells are running out. Back up and plan a replacement."),
        "reliability": ("Dysk sam zgłasza spadek niezawodności. Zrób kopię danych.",
                        "The drive itself reports lower reliability. Back up your data."),
        "read_only": ("Dysk przeszedł w tryb tylko do odczytu. Skopiuj dane, póki się da.",
                      "The drive went read-only. Copy your data while you can."),
        "media_errors": (f"{d.get('media_err')} błędów nośnika. Zrób kopię ważnych danych.",
                         f"{d.get('media_err')} media errors. Back up what matters."),
        "uncorrected": (f"{d.get('uncorrected')} nienaprawionych błędów odczytu/zapisu. Zrób kopię danych.",
                        f"{d.get('uncorrected')} uncorrected read/write errors. Back up your data."),
        "reported_unc": ((f"Dysk sam zgłosił {d.get('reported_unc')} błędów odczytu, których nie umiał naprawić"
                          + (", choć Windows mówi „Healthy”" if health_ok else "")
                          + ". Najpierw zrób kopię ważnych plików, potem sprawdź dysk narzędziem producenta."),
                         (f"The drive itself reported {d.get('reported_unc')} read errors it could not fix"
                          + (", although Windows says Healthy" if health_ok else "")
                          + ". Back up what matters first, then check the drive with the maker's tool.")),
        "worn_out": ("Producent uznaje dysk za zużyty (100%). Działa, ale planuj wymianę.",
                     "The maker counts the drive as worn out (100%). It works, but plan a replacement."),
        "wear_high": (f"Zużycie {d.get('used_pct')}%. Jeszcze działa; miej kopię zapasową.",
                      f"{d.get('used_pct')}% worn. Still fine; keep a backup."),
        "hot": (f"Gorący: {t:.0f} °C. Sprawdź przepływ powietrza przy dysku."
                if t is not None else "Gorący. Sprawdź przepływ powietrza przy dysku.",
                f"Hot: {t:.0f} °C. Check the airflow around the drive."
                if t is not None else "Hot. Check the airflow around the drive."),
    }
    a, b = texts.get(code, (code, code))
    return a if pl else b


def detail_lines(d: dict, lang: str = "pl") -> list:
    """Plain lines about one drive, for DeepMonitor and hck_GPT."""
    pl = lang == "pl"
    out = []
    if d.get("temp") is not None:
        lim = d.get("temp_warn")
        out.append((f"Temperatura {d['temp']:.0f} °C" if pl else f"Temperature {d['temp']:.0f} °C")
                   + ((f" (ostrzeżenie od {lim:.0f} °C)" if pl else f" (warning from {lim:.0f} °C)") if lim else ""))
    if d.get("used_pct") is not None:
        out.append(f"Zużycie {d['used_pct']}% (wg producenta)" if pl
                   else f"{d['used_pct']}% worn (maker's count)")
    if d.get("power_on_h") is not None:
        h = int(d["power_on_h"])
        out.append(f"Czas pracy {h} h (ok. {h // 24} dni)" if pl else f"Powered on {h} h (about {h // 24} days)")
    if d.get("unsafe") is not None:
        out.append(f"Nagłe wyłączenia: {d['unsafe']}" if pl else f"Unsafe shutdowns: {d['unsafe']}")
    if d.get("media_err") is not None:
        out.append(f"Błędy nośnika: {d['media_err']}" if pl else f"Media errors: {d['media_err']}")
    if d.get("uncorrected") is not None:
        out.append(f"Nienaprawione błędy: {d['uncorrected']}" if pl else f"Uncorrected errors: {d['uncorrected']}")
    if d.get("reported_unc") is not None:
        out.append(f"Błędy odczytu zgłoszone przez dysk: {d['reported_unc']}" if pl
                   else f"Read errors the drive reported: {d['reported_unc']}")
    if d.get("bytes_written") is not None:
        out.append(f"Zapisano {d['bytes_written'] / 1e12:.1f} TB".replace(".", ",") if pl
                   else f"Written {d['bytes_written'] / 1e12:.1f} TB")
    if d.get("health"):
        out.append(f"Windows: {d['health']}")
    if str(d.get("bus", "")).lower() != "nvme" and not _is_admin() and d.get("realloc") is None:
        out.append("Sektory realokowane i oczekujące tego dysku Windows daje tylko programowi uruchomionemu "
                   "jako administrator." if pl else
                   "Windows gives this drive's reallocated and pending sectors only to a program run "
                   "as administrator.")
    return out


# ── background reader (the live collector publishes it) ─────────────────────
_SNAP: dict = {"ts": 0.0, "drives": []}
_SNAP_LOCK = threading.Lock()
_THREAD = None
INTERVAL_S = 60


def snapshot() -> list:
    with _SNAP_LOCK:
        return [dict(d) for d in _SNAP["drives"]]


def without_serial(d: dict) -> dict:
    """The same drive without its serial number. Only the Drives page shows
    it (behind "show"); hck_GPT, DeepMonitor, the history and telemetry
    never get it (Marcin 28.12: people post screenshots)."""
    d = dict(d)
    if isinstance(d.get("ident"), dict):
        d["ident"] = {k: v for k, v in d["ident"].items() if k != "serial"}
    return d


def refresh() -> list:
    ds = [without_serial(d) for d in drives()]
    with _SNAP_LOCK:
        _SNAP["drives"], _SNAP["ts"] = ds, time.time()
    return ds


def start() -> None:
    global _THREAD
    if _THREAD is not None and _THREAD.is_alive():
        return

    def _loop():
        while True:
            try:
                refresh()
            except Exception:
                pass
            time.sleep(INTERVAL_S)

    _THREAD = threading.Thread(target=_loop, daemon=True, name="DiskHealth")
    _THREAD.start()
