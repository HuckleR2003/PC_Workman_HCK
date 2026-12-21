"""core.protected_services - the one list of Windows services PC Workman never
stops or disables (2026-12-12). The twin of core/protected_processes.py.

Three places can change a service: TURBO's profiles, the Services page and
hck_GPT. Each had its own idea of what is off limits. Now all of them ask
here, right at the call that would change Windows, so no list, saved profile
or chat answer can get around it.

Only weakening is refused: stop, pause, delete, start type "disabled".
Starting a service and putting its start type back is always allowed, so
anything an earlier version changed can still be undone.

Windows does not care about upper and lower case in service names, so neither
does this module. When in doubt the answer is no.
"""
from __future__ import annotations

import re

WINDOWS_CORE = frozenset({
    "rpcss", "rpceptmapper", "dcomlaunch", "lsm", "samss", "keyiso", "power", "plugplay",
    "profsvc", "usermanager", "gpsvc", "eventlog", "eventsystem", "systemeventsbroker",
    "brokerinfrastructure", "coremessagingregistrar", "timebrokersvc", "staterepository",
    "schedule", "winmgmt", "cryptsvc", "netlogon", "appxsvc", "clipsvc",
    # names of processes, kept because saved profiles may carry them
    "lsass", "services", "wininit", "winlogon", "smss",
})
SECURITY = frozenset({
    "windefend", "wdnissvc", "wdfilter", "mdcoresvc", "sense", "webthreatdefsvc",
    "mpssvc", "bfe", "securityhealthservice", "wscsvc", "sgrmbroker",
})
UPDATES = frozenset({
    "wuauserv", "usosvc", "waasmedicsvc", "trustedinstaller", "bits", "dosvc", "msiserver",
})
SOUND_AND_SCREEN = frozenset({
    "audiosrv", "audioendpointbuilder", "graphicsperfsvc", "nvlddmkm", "amdkmdag",
    "nvdisplay.containerlocalsystem",
})
NETWORK = frozenset({
    "dhcp", "dnscache", "nlasvc", "netprofm", "netman", "nsi", "wlansvc", "wcmsvc",
    "lanmanworkstation", "lanmanserver",
})
ANTI_CHEAT = frozenset({
    "vgc", "vgk", "easyanticheat", "easyanticheat_eos", "beservice", "bedaisy",
    "faceit", "faceitservice", "pnkbstra", "pnkbstrb", "xhunter1", "mhyprot2", "mhyprot3",
})

PROTECTED_SERVICES = (WINDOWS_CORE | SECURITY | UPDATES | SOUND_AND_SCREEN | NETWORK | ANTI_CHEAT)

_WEAKENS = ("stop", "pause", "delete")


def is_protected_service(name) -> bool:
    """True when *name* must never be stopped or disabled by us."""
    try:
        n = name.strip().lower()
    except Exception:
        return True
    if not n:
        return True
    # per-user copies: "cbdhsvc_3f2a1" belongs to "cbdhsvc"
    base = re.sub(r"_[0-9a-f]{4,8}$", "", n)
    if n in PROTECTED_SERVICES or base in PROTECTED_SERVICES:
        return True
    try:
        from core.protected_processes import PROTECTED_KEYWORDS
        return any(kw in n for kw in PROTECTED_KEYWORDS)
    except Exception:
        return True


def allowed(args) -> bool:
    """May this `sc` command run? args without the "sc" itself, for example
    ["stop", "Spooler"] or ["config", "Fax", "start=", "disabled"]."""
    try:
        a = [str(x).strip() for x in args]
        verb = a[0].lower()
        if verb in _WEAKENS:
            return not is_protected_service(a[1])
        if verb == "config" and "disabled" in (x.lower() for x in a[2:]):
            return not is_protected_service(a[1])
        return True
    except Exception:
        return False
