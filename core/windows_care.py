"""core.windows_care - Windows Update and the firewall, read and never changed (2026-12-18).

For the Stability view of Monitoring & Learning. Both answers come from this
PC alone: the update agent is asked with Online = False, so it looks at what
Windows itself found last time and nothing leaves the PC.

    updates()    when Windows last checked, what it last installed, what waits
    firewall()   on or off for each kind of network, and which one this is now

Worker threads only: the update agent takes a few seconds the first time.
"""
from __future__ import annotations

import re
import threading
import time

_FW = r"SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy"
_FW_POLICY = r"SOFTWARE\Policies\Microsoft\WindowsFirewall"
PROFILES = (("private", "StandardProfile"), ("public", "PublicProfile"), ("domain", "DomainProfile"))
_CATEGORY = {0: "public", 1: "private", 2: "domain"}      # NLM_NETWORK_CATEGORY
_cache: dict = {"updates": None, "ts": 0.0}
_lock = threading.Lock()


class _Com:
    """COM on this thread, released again."""

    def __enter__(self):
        import pythoncom
        pythoncom.CoInitialize()
        return self

    def __exit__(self, *a):
        import pythoncom
        pythoncom.CoUninitialize()


def _utc(d) -> float | None:
    """A COM date (UTC without saying so) as a timestamp."""
    try:
        from datetime import datetime, timezone
        if d is None or d.year < 2000:
            return None
        return datetime(d.year, d.month, d.day, d.hour, d.minute, d.second, tzinfo=timezone.utc).timestamp()
    except Exception:
        return None


def is_windows_update(title: str) -> bool:
    """A change of Windows itself: not the several-a-day antivirus definitions,
    not a Store package ("9NRZT3Q9R3DL-Microsoft...")."""
    low = (title or "").lower()
    if not low or "kb2267602" in low or "defender" in low or re.match(r"^9[a-z0-9]{11}-", low):
        return False
    return "kb" in low or "windows 1" in low


def _read_agent(search: bool) -> dict:
    import win32com.client as wc
    out = {"checked": None, "installed": None, "waiting": [], "last": None, "last_ts": None}
    res = wc.Dispatch("Microsoft.Update.AutoUpdate").Results
    out["checked"], out["installed"] = _utc(res.LastSearchSuccessDate), _utc(res.LastInstallationSuccessDate)
    s = wc.Dispatch("Microsoft.Update.Session").CreateUpdateSearcher()
    s.Online = False                # what Windows already knows; no network
    if search:
        found = s.Search("IsInstalled=0 and IsHidden=0").Updates
        out["waiting"] = [str(found.Item(i).Title) for i in range(min(found.Count, 12))]
    n = min(s.GetTotalHistoryCount(), 120)
    hist = s.QueryHistory(0, n) if n else None
    for i in range(n):
        h = hist.Item(i)
        if h.ResultCode == 2 and h.Operation == 1 and is_windows_update(h.Title):
            out["last"], out["last_ts"] = str(h.Title), _utc(h.Date)
            break
    return out


def _ask_agent(search: bool = True) -> dict:
    """search=False leaves out the slow part, what waits to be installed: on
    a busy PC Windows can take half a minute to answer that. A function of its
    own does the reading, so its objects are gone before COM is released."""
    with _Com():
        return _read_agent(search)


def known_updates() -> dict | None:
    """The quick half of updates(): when Windows checked and what it last
    installed. None when the full answer is already at hand or nothing came."""
    with _lock:
        if _cache["updates"]:
            return None
    try:
        return dict(_ask_agent(search=False), state="asking")
    except Exception:
        return None


def forget() -> None:
    with _lock:
        _cache["updates"], _cache["ts"] = None, 0.0


def updates(max_age: float = 900.0, ask=_ask_agent, waiting=None, now: float | None = None) -> dict:
    """{"state", "checked", "installed", "last", "last_ts", "waiting": [titles],
    "restart"}. state: ok, waiting, restart, old (not checked for two weeks),
    unknown (the agent did not answer)."""
    now = time.time() if now is None else now
    with _lock:
        if ask is _ask_agent and _cache["updates"] and now - _cache["ts"] < max_age:
            return _cache["updates"]
    try:
        out = dict(ask())
    except Exception as e:
        out = {"checked": None, "installed": None, "waiting": [], "last": None, "last_ts": None, "error": str(e)}
    if waiting is None:
        from core.windows_state import restart_waiting as waiting
    out["restart"] = bool(waiting())
    # a definitions update a few hours old is not "your Windows is behind"
    real = [t for t in out["waiting"] if "kb2267602" not in t.lower()]
    out["waiting"] = real
    out["state"] = ("restart" if out["restart"] else "waiting" if real else "unknown" if out.get("error") else
                    "old" if not out["checked"] or now - out["checked"] > 14 * 86400 else "ok")
    if ask is _ask_agent and not out.get("error"):
        with _lock:
            _cache["updates"], _cache["ts"] = out, now
    return out


def _dword(path: str, name: str):
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path, 0, winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as k:
            return int(winreg.QueryValueEx(k, name)[0])
    except (OSError, ValueError, TypeError):
        return None


def network_now() -> str | None:
    """The kind of network this PC is on: private, public, domain, None = no
    network or Windows would not say. Domain beats public beats private."""
    try:
        import win32com.client as wc
        with _Com():
            nets = wc.Dispatch("{DCB00C01-570F-4A9B-8D69-199FDBA5723B}").GetNetworks(1)      # connected ones
            kinds = {_CATEGORY.get(n.GetCategory()) for n in nets}
            del nets
        return next((k for k in ("domain", "public", "private") if k in kinds), None)
    except Exception:
        return None


def firewall(read=_dword, net=network_now, center=None) -> dict:
    """{"profiles": {kind: True/False/None}, "blocks": {kind: bool}, "tells":
    {kind: bool}, "now": kind, "other": another firewall looks after this PC,
    "state": on / part / off / other / unknown}.

    part: on somewhere, but off on the network in use or on public ones. With
    another vendor's firewall the Windows one is off on purpose: no alarm."""
    prof, blocks, tells = {}, {}, {}
    for kind, key in PROFILES:
        v = read(f"{_FW_POLICY}\\{key}", "EnableFirewall")          # an administrator's rule goes first
        if v is None:
            v = read(f"{_FW}\\{key}", "EnableFirewall")
        prof[kind] = None if v is None else bool(v)
        # missing means Windows' own default: block what was not asked for
        blocks[kind] = read(f"{_FW}\\{key}", "DefaultInboundAction") != 0
        tells[kind] = read(f"{_FW}\\{key}", "DisableNotifications") != 1
    if center is None:
        from core.windows_state import security
        center = security().get("firewall")
    now = net()
    known = [v for v in prof.values() if v is not None]
    home = [prof["private"], prof["public"]]
    if not known:
        state = "unknown"
    elif all(v is not False for v in home):
        state = "on"
    elif center == "on" and not any(home):
        state = "other"
    elif any(home):
        state = "part"
    else:
        state = "off"
    return {"profiles": prof, "blocks": blocks, "tells": tells, "now": now, "state": state, "center": center}


def facts() -> dict:
    return {"updates": updates(), "firewall": firewall()}
