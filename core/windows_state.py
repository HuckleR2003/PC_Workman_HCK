"""core.windows_state - three things Windows knows about itself, read without
administrator rights and without PowerShell (2026-12-13):

    security()         is an antivirus on, is the firewall on (Security Center,
                       so another vendor's antivirus counts too)
    restart_waiting()  does Windows wait for a restart to finish an update
    allowed(what)      may desktop programs use the camera / the microphone
"""
from __future__ import annotations

_FIREWALL, _ANTIVIRUS = 1, 4          # WSC_SECURITY_PROVIDER_*
_HEALTH = {0: "on", 1: "unknown", 2: "off", 3: "snoozed"}


def security() -> dict:
    """{"antivirus": on/off/snoozed/unknown, "firewall": ...}"""
    out = {}
    for key, provider in (("antivirus", _ANTIVIRUS), ("firewall", _FIREWALL)):
        try:
            import ctypes
            health = ctypes.c_int(-1)
            hr = ctypes.windll.wscapi.WscGetSecurityProviderHealth(provider, ctypes.byref(health))
            out[key] = _HEALTH.get(health.value, "unknown") if hr == 0 else "unknown"
        except Exception:
            out[key] = "unknown"
    return out


def _has_key(path: str) -> bool:
    try:
        import winreg
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0,
                                       winreg.KEY_READ | winreg.KEY_WOW64_64KEY))
        return True
    except Exception:
        return False


def restart_waiting() -> bool:
    base = r"SOFTWARE\Microsoft\Windows\CurrentVersion"
    return (_has_key(base + r"\WindowsUpdate\Auto Update\RebootRequired")
            or _has_key(base + r"\Component Based Servicing\RebootPending"))


def allowed(what: str):
    """what: "webcam" or "microphone". True / False / None = cannot tell."""
    try:
        import winreg
        base = r"Software\Microsoft\Windows\CurrentVersion\CapabilityAccessManager\ConsentStore" + "\\" + what
        for hive, path in ((winreg.HKEY_LOCAL_MACHINE, base), (winreg.HKEY_CURRENT_USER, base),
                           (winreg.HKEY_CURRENT_USER, base + r"\NonPackaged")):
            try:
                with winreg.OpenKey(hive, path) as k:
                    if str(winreg.QueryValueEx(k, "Value")[0]).lower() == "deny":
                        return False
            except OSError:
                continue
        return True
    except Exception:
        return None
