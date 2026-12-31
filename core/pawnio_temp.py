"""core/pawnio_temp.py - CPU temperature through PawnIO, when it is already installed (2026-12-25).

PawnIO (pawnio.eu, by namazso) is a small signed driver that runs read-only
scripts ("modules") against the hardware. LibreHardwareMonitor 0.9.5+ and
others use it. PC Workman uses it only when the user already has it:

  * never installs the driver, never starts it, never asks Windows to;
  * reads only: IntelMSR's ioctl_read_msr (IA32_TEMPERATURE_TARGET 0x1A2 and
    IA32_PACKAGE_THERM_STATUS 0x1B1) or AMDFamily17's ioctl_read_smn
    (THM_TCON_CUR_TMP 0x59800); the write ioctls are never called;
  * opening the driver needs administrator (PawnIO's default), so in an
    ordinary session state() says "need_admin" and the temperature help
    window offers "Allow as administrator", the same way Disk Center does.

The modules are the signed builds from github.com/namazso/PawnIO.Modules
(LGPL-2.1-or-later), shipped in resources/pawnio/ with their licence and a
link to their source. Without them state() is "no_module" and nothing runs.
The order for the CPU temperature: PawnIO, then LibreHardwareMonitor /
HWiNFO (core/sensor_sources), then "not measured". Nothing is estimated.

    state()      "absent" | "need_admin" | "no_module" | "unsupported" | "ready" | "failed"
    cpu_temp()   °C as float, or None
"""
from __future__ import annotations

import ctypes
import os
import sys
import threading

_UNINSTALL = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO"
MSR_TEMPERATURE_TARGET = 0x1A2
MSR_PACKAGE_THERM_STATUS = 0x1B1
SMN_THM_TCON_CUR_TMP = 0x00059800

# Zen 1 / Zen+ chips report Tctl above the real die temperature
# (AMD's published offsets, the same table LibreHardwareMonitor uses)
_AMD_TCTL_OFFSET = (("threadripper 19", 27.0), ("threadripper 29", 27.0),
                    ("1600x", 20.0), ("1700x", 20.0), ("1800x", 20.0), ("2700x", 10.0))

_LOCK = threading.Lock()
_S: dict = {"lib": None, "handle": None, "kind": "", "tjmax": None, "offset": 0.0, "state": "", "fails": 0}


# ── where things are ─────────────────────────────────────────────────────────
def install_dir() -> str | None:
    """PawnIO's folder, from its uninstall entry, else Program Files. Only a
    folder under Program Files counts: an ordinary account cannot change it."""
    pf = os.environ.get("ProgramFiles") or r"C:\Program Files"
    found = None
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _UNINSTALL) as k:
            found = str(winreg.QueryValueEx(k, "InstallLocation")[0] or "")
    except Exception:
        found = None
    for d in (found, os.path.join(pf, "PawnIO")):
        if not d:
            continue
        d = os.path.normpath(d.strip('"'))
        if os.path.normcase(d).startswith(os.path.normcase(os.path.normpath(pf)) + os.sep) \
                and os.path.isfile(os.path.join(d, "PawnIOLib.dll")):
            return d
    return None


def installed() -> bool:
    return install_dir() is not None


def module_dir() -> str:
    from utils.paths import BUNDLE_DIR
    return os.path.join(BUNDLE_DIR, "resources", "pawnio")


def vendor() -> str:
    """"intel" | "amd" | "" from the processor's name in the registry."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as k:
            v = str(winreg.QueryValueEx(k, "VendorIdentifier")[0] or "")
            name = str(winreg.QueryValueEx(k, "ProcessorNameString")[0] or "")
    except Exception:
        return ""
    _S["cpu_name"] = name
    return "intel" if "Intel" in v else "amd" if "AMD" in v else ""


def _module_for(kind: str) -> str | None:
    name = {"intel": "IntelMSR.bin", "amd": "AMDFamily17.bin"}.get(kind)
    p = os.path.join(module_dir(), name) if name else None
    return p if p and os.path.isfile(p) else None


def _is_admin() -> bool:
    try:
        from utils.admin import is_admin
        return is_admin()
    except Exception:
        return False


def state() -> str:
    """What stands between PC Workman and the reading, for the help window."""
    if sys.platform != "win32" or not installed():
        return "absent"
    kind = vendor()
    if not kind:
        return "unsupported"
    if not _module_for(kind):
        return "no_module"
    if not _is_admin():
        return "need_admin"
    return _S["state"] or "ready"


# ── the reading ──────────────────────────────────────────────────────────────
def _hr_ok(hr) -> bool:
    return int(hr) >= 0


def _open(kind: str) -> bool:
    """Load PawnIOLib, open the driver, load the module. Called with _LOCK."""
    d = install_dir()
    blob_path = _module_for(kind)
    if not d or not blob_path:
        return False
    lib = ctypes.WinDLL(os.path.join(d, "PawnIOLib.dll"))
    lib.pawnio_open.argtypes = [ctypes.POINTER(ctypes.c_void_p)]
    lib.pawnio_open.restype = ctypes.c_long
    lib.pawnio_load.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_size_t]
    lib.pawnio_load.restype = ctypes.c_long
    lib.pawnio_execute.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t,
                                   ctypes.POINTER(ctypes.c_uint64), ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    lib.pawnio_execute.restype = ctypes.c_long
    lib.pawnio_close.argtypes = [ctypes.c_void_p]
    lib.pawnio_close.restype = ctypes.c_long
    h = ctypes.c_void_p()
    if not _hr_ok(lib.pawnio_open(ctypes.byref(h))) or not h.value:
        return False
    with open(blob_path, "rb") as f:
        blob = f.read()
    if not _hr_ok(lib.pawnio_load(h, blob, len(blob))):
        lib.pawnio_close(h)
        return False
    _S.update(lib=lib, handle=h, kind=kind)
    if kind == "intel":
        v = _call("ioctl_read_msr", MSR_TEMPERATURE_TARGET)
        tj = (v >> 16) & 0xFF if v is not None else 0
        _S["tjmax"] = float(tj) if 70 <= tj <= 130 else None
        if _S["tjmax"] is None:
            close()
            return False
    else:
        name = (_S.get("cpu_name") or "").lower()
        _S["offset"] = next((o for key, o in _AMD_TCTL_OFFSET if key in name), 0.0)
    return True


def _call(fn: str, arg: int):
    lib, h = _S["lib"], _S["handle"]
    if lib is None or h is None:
        return None
    inp = (ctypes.c_uint64 * 1)(arg)
    out = (ctypes.c_uint64 * 1)()
    got = ctypes.c_size_t(0)
    if not _hr_ok(lib.pawnio_execute(h, fn.encode("ascii"), inp, 1, out, 1, ctypes.byref(got))) or got.value < 1:
        return None
    return int(out[0])


def _pci_mutex():
    """AMDFamily17 asks callers to hold the "Access_PCI" mutant around SMN reads
    (shared with LHM and others, so two programs do not interleave)."""
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateMutexW.restype = ctypes.c_void_p
    k32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    k32.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    k32.ReleaseMutex.argtypes = [ctypes.c_void_p]
    k32.CloseHandle.argtypes = [ctypes.c_void_p]
    m = k32.CreateMutexW(None, False, "Global\\Access_PCI")
    return k32, m


def intel_temp(target: int | None, status: int | None) -> float | None:
    """TjMax minus the digital readout. Pure, for tests."""
    if target is None or status is None or not (status >> 31) & 1:     # bit 31: reading valid
        return None
    tj = (target >> 16) & 0xFF
    t = float(tj - ((status >> 16) & 0x7F))
    return t if 0 < t < 125 and 70 <= tj <= 130 else None


def amd_temp(raw: int | None, offset: float = 0.0) -> float | None:
    """Tctl from THM_TCON_CUR_TMP: bits 31:21 in 1/8 °C, bit 19 shifts the
    range by 49 °C; Zen 1 offsets brought back to the die. Pure, for tests."""
    if raw is None:
        return None
    t = ((raw >> 21) & 0x7FF) * 0.125
    if (raw >> 19) & 1:
        t -= 49.0
    t -= offset
    return round(t, 1) if 0 < t < 125 else None


def cpu_temp() -> float | None:
    """The package temperature, or None. Never raises, never waits on the UI."""
    if state() not in ("ready",):
        return None
    with _LOCK:
        try:
            if _S["handle"] is None and not _open(vendor()):
                _fail()
                return None
            if _S["kind"] == "intel":
                st = _call("ioctl_read_msr", MSR_PACKAGE_THERM_STATUS)
                t = intel_temp(int(_S["tjmax"]) << 16, st)
            else:
                k32, m = _pci_mutex()
                if not m or k32.WaitForSingleObject(m, 100) not in (0, 0x80):
                    if m:
                        k32.CloseHandle(m)
                    return None
                try:
                    raw = _call("ioctl_read_smn", SMN_THM_TCON_CUR_TMP)
                finally:
                    k32.ReleaseMutex(m)
                    k32.CloseHandle(m)
                t = amd_temp(raw, _S["offset"])
            if t is None:
                _fail()
            else:
                _S["fails"] = 0
            return t
        except Exception:
            _fail()
            return None


def _fail() -> None:
    _S["fails"] += 1
    if _S["fails"] >= 3:        # three misses in a row: stop trying this session
        _S["state"] = "failed"
        close()


def close() -> None:
    lib, h = _S.get("lib"), _S.get("handle")
    if lib is not None and h is not None:
        try:
            lib.pawnio_close(h)
        except Exception:
            pass
    _S.update(lib=None, handle=None)
