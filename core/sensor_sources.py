"""core/sensor_sources.py - measured sensors from a monitor the user already runs.

Windows gives programs no CPU temperature, no voltages and no fan speeds.
PC Workman never computes them from load (fix, 25.12.2026: every estimate
is gone). It reads them, measured, from a sensor program on this PC:

  1. LibreHardwareMonitor / OpenHardwareMonitor web server, ports 8085/8086
     (core/live_collector, unchanged)
  2. LibreHardwareMonitor's WMI namespace root\\LibreHardwareMonitor (and
     OpenHardwareMonitor's root\\OpenHardwareMonitor): LHM fills it while it
     runs, so no web server has to be switched on
  3. HWiNFO's shared memory (Global\\HWiNFO_SENS_SM2), when "Shared Memory
     Support" is on in HWiNFO's settings

Every answer becomes nodes in the shape of LHM's data.json, so the one
walker in core/live_collector reads them all (CPU temperature, power,
board temperatures, voltages, fans, GPU temperature).

Reads only: the WMI query reads, the shared memory is opened with
FILE_MAP_READ and never created. Nothing is installed or started, nothing
needs an administrator here, nothing leaves the PC. LibreHardwareMonitor
0.9.5+ loads the PawnIO driver; older LHM and OHM loaded WinRing0, which
core/fan_sensors.old_driver() warns about.
"""
from __future__ import annotations

import struct

HWINFO_MAP = "Global\\HWiNFO_SENS_SM2"
_HWINFO_HEAD = struct.Struct("<4sIIqIIIIII")      # 44 bytes, #pragma pack(1)
_HWINFO_READING = struct.Struct("<III128s128s16sdddd")

# HWiNFO reading types we use -> unit as LHM writes it
_HW_UNIT = {1: "°C", 2: "V", 3: "RPM", 5: "W"}
_WMI_UNIT = {"temperature": "°C", "voltage": "V", "fan": "RPM", "power": "W"}
_BOARD_CHIPS = ("nuvoton", "nct6", "ite ", "it86", "it87", "fintek", "f718",
                "winbond", "w836", "smsc", "lpc")


def _num_text(value: float, unit: str) -> str:
    return f"{value:.1f} {unit}" if unit != "RPM" else f"{int(value)} RPM"


def _cstr(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("latin-1", "replace").strip()


# ── LibreHardwareMonitor / OpenHardwareMonitor over WMI ──────────────────────
def _wmi_rows(namespace: str) -> list:
    """[(name, value, type, identifier)] from root\\<namespace>, [] without it."""
    import pythoncom
    import win32com.client
    pythoncom.CoInitialize()
    try:
        svc = win32com.client.GetObject(f"winmgmts:{{impersonationLevel=impersonate}}!\\\\.\\root\\{namespace}")
        rows = svc.ExecQuery("SELECT Name, Value, SensorType, Identifier FROM Sensor")
        return [(str(r.Name), float(r.Value), str(r.SensorType), str(r.Identifier))
                for r in rows if r.Value is not None]
    finally:
        pythoncom.CoUninitialize()


def wmi_nodes(rows) -> list:
    """WMI sensor rows -> data.json-like nodes (temperatures, volts, fans, power)."""
    out = []
    for name, value, kind, ident in rows or ():
        unit = _WMI_UNIT.get(str(kind).lower())
        if not unit:
            continue
        out.append({"Text": name, "Value": _num_text(float(value), unit),
                    "Type": str(kind), "SensorId": ident})
    return out


# ── HWiNFO shared memory ─────────────────────────────────────────────────────
def _hwinfo_bytes() -> bytes | None:
    """The whole HWiNFO sensor block, or None when HWiNFO does not share it.
    OpenFileMappingW only opens an existing block (never creates one)."""
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenFileMappingW.restype = wintypes.HANDLE
    k.OpenFileMappingW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
    k.MapViewOfFile.restype = ctypes.c_void_p
    k.MapViewOfFile.argtypes = (wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD,
                                wintypes.DWORD, ctypes.c_size_t)
    k.UnmapViewOfFile.argtypes = (ctypes.c_void_p,)
    k.CloseHandle.argtypes = (wintypes.HANDLE,)
    FILE_MAP_READ = 0x0004
    h = k.OpenFileMappingW(FILE_MAP_READ, False, HWINFO_MAP)
    if not h:
        return None
    try:
        view = k.MapViewOfFile(h, FILE_MAP_READ, 0, 0, 0)
        if not view:
            return None
        try:
            head = ctypes.string_at(view, _HWINFO_HEAD.size)
            sig, _v, _r, _t, so, ss, ns, ro, rs, nr = _HWINFO_HEAD.unpack(head)
            if sig != b"HWiS" or nr > 20000 or ns > 2000:
                return None
            total = max(so + ss * ns, ro + rs * nr)
            return ctypes.string_at(view, total)
        finally:
            k.UnmapViewOfFile(view)
    finally:
        k.CloseHandle(h)


def _hw_sensor_id(sensor: str, idx: int, kind: int) -> str:
    s = sensor.lower()
    if s.startswith("cpu ["):
        base = f"/hwinfo-cpu/{idx}"
    elif s.startswith("gpu ["):
        base = f"/hwinfo-gpu/{idx}"
    elif any(c in s for c in _BOARD_CHIPS):
        base = f"/lpc/hwinfo/{idx}"
    else:
        base = f"/hwinfo/{idx}"
    return f"{base}/{_HW_UNIT.get(kind, 'x')}"


def hwinfo_nodes(buf: bytes | None) -> list:
    """HWiNFO's shared block -> data.json-like nodes. [] when it is not valid
    (HWiNFO closed writes "DEAD" as the signature)."""
    if not buf or len(buf) < _HWINFO_HEAD.size:
        return []
    sig, _v, _r, _t, so, ss, ns, ro, rs, nr = _HWINFO_HEAD.unpack_from(buf, 0)
    if sig != b"HWiS" or rs < _HWINFO_READING.size or ss < 264:
        return []
    sensors = []
    for i in range(ns):
        off = so + i * ss
        if off + 264 > len(buf):
            break
        user = _cstr(buf[off + 136:off + 264])
        sensors.append(user or _cstr(buf[off + 8:off + 136]))
    out = []
    for j in range(nr):
        off = ro + j * rs
        if off + _HWINFO_READING.size > len(buf):
            break
        kind, sidx, _rid, lo, lu, unit_raw, val, _mn, _mx, _avg = _HWINFO_READING.unpack_from(buf, off)
        unit = _HW_UNIT.get(kind)
        if not unit:
            continue
        if kind == 1 and "F" in _cstr(unit_raw).upper():
            val = (val - 32.0) / 1.8
        label = _cstr(lu) or _cstr(lo)
        sensor = sensors[sidx] if sidx < len(sensors) else ""
        out.append({"Text": label, "Value": _num_text(val, unit),
                    "Type": {1: "Temperature", 2: "Voltage", 3: "Fan", 5: "Power"}[kind],
                    "SensorId": _hw_sensor_id(sensor, sidx, kind)})
    return out


# ── the one entry point ──────────────────────────────────────────────────────
def probe(wmi=None, hwinfo=None) -> tuple:
    """(nodes, source) from the first program that answers: LHM over WMI
    ("lhm"), OHM over WMI ("ohm"), HWiNFO ("hwinfo"); ([], "") when none.
    wmi(namespace) and hwinfo() are seams for tests."""
    wmi = wmi or _wmi_rows
    hwinfo = hwinfo or _hwinfo_bytes
    for ns, src in (("LibreHardwareMonitor", "lhm"), ("OpenHardwareMonitor", "ohm")):
        try:
            nodes = wmi_nodes(wmi(ns))
        except Exception:
            nodes = []
        if nodes:
            return nodes, src
    try:
        nodes = hwinfo_nodes(hwinfo())
    except Exception:
        nodes = []
    if nodes:
        return nodes, "hwinfo"
    return [], ""


SOURCE_NAMES = {"lhm": "LibreHardwareMonitor", "ohm": "OpenHardwareMonitor",
                "hwinfo": "HWiNFO", "pawnio": "PawnIO"}


def source_name(src: str) -> str:
    return SOURCE_NAMES.get(src or "", "")
