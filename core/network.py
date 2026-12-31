"""
Network gate  -  one switch for every outbound connection.
===========================================================
Network Access and anonymous telemetry are ON by default: at most
one small hardware-only report a day, described on pcworkman.dev/privacy.
Telemetry goes through `post_json()` / `get_json()`, which do nothing once the user
turns Network Access OFF in Settings. The few other outbound requests check the same
switch first: the update check (core/update_check.py), the internet test and speed
test (core/net_check.py) and the Driver Center (core/driver_updates.network_on).
Local readers on 127.0.0.1 (LibreHardwareMonitor, Ollama) never leave the PC.
When the master switch is OFF the program makes ZERO network connections - the
user can verify that with a firewall or Wireshark.

State lives in settings/network.json (human-readable, easy to inspect):
    network_allowed   master switch (default True; False = full offline)
    telemetry_enabled anonymous telemetry, on by default, off in Settings (only meaningful if allowed)
    install_id        random number, generated once; only its one-way hash is sent
    last_report_at    when the last telemetry report went out (at most one a day)
    consent_at        when the user first turned access on

No usernames, machine names, IPs or any personal data are stored here.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid

_lock = threading.Lock()

_DEFAULTS = {
    "network_allowed":   True,    # 1.8.0: telemetry on by default (INFO + TURN in Settings)
    "telemetry_enabled": True,
    "telemetry_touched": False,   # has the user flipped the switch at least once
    "install_id":        "",
    "consent_at":        "",
    "last_report_at":    0,       # 2.0.0: epoch of the last telemetry report (max one a day)
}


def _path() -> str:
    try:
        from utils.paths import APP_DIR
        base = APP_DIR
    except Exception:
        base = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(base, "settings", "network.json")


def _load() -> dict:
    from utils.prefs_io import load_json
    d = load_json(_path(), {})
    return {**_DEFAULTS, **d} if isinstance(d, dict) else dict(_DEFAULTS)


def _save(d: dict) -> None:
    from utils.prefs_io import save_json
    save_json(_path(), d)


# ── Public state ──────────────────────────────────────────────────────────────

def network_allowed() -> bool:
    """True only if the user turned the master Network Access switch ON."""
    return bool(_load().get("network_allowed", False))


def telemetry_enabled() -> bool:
    """True only if BOTH network access and telemetry are on."""
    d = _load()
    return bool(d.get("network_allowed") and d.get("telemetry_enabled"))


def get_state() -> dict:
    return _load()


def set_network(allowed: bool, telemetry: bool | None = None) -> None:
    """Set the master switch (and optionally telemetry). Turning access off also
    forces telemetry off."""
    with _lock:
        d = _load()
        d["network_allowed"] = bool(allowed)
        if telemetry is not None:
            d["telemetry_enabled"] = bool(telemetry)
        if not allowed:
            d["telemetry_enabled"] = False
        if allowed and not d.get("consent_at"):
            d["consent_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _save(d)


def telemetry_touched() -> bool:
    """True once the user has flipped the telemetry switch at least once."""
    return bool(_load().get("telemetry_touched", False))


def set_touched() -> None:
    with _lock:
        d = _load()
        d["telemetry_touched"] = True
        _save(d)


def get_install_id() -> str:
    """Random per-install id (created once). Stays the same for this install;
    only its one-way hash is ever sent (core/telemetry.anonymous_id)."""
    with _lock:
        d = _load()
        if not d.get("install_id"):
            d["install_id"] = uuid.uuid4().hex
            _save(d)
        return d["install_id"]


def last_report_at() -> float:
    """Epoch seconds of the last telemetry report (0 = never)."""
    try:
        return float(_load().get("last_report_at", 0) or 0)
    except Exception:
        return 0.0


def mark_reported() -> None:
    with _lock:
        d = _load()
        d["last_report_at"] = int(time.time())
        _save(d)


# ── The single outbound gate ────────────────────────────────────────────────

def post_json(url: str, payload: dict, timeout: float = 6.0) -> bool:
    """POST `payload` as JSON. NO-OP (returns False) unless network is allowed.
    Every outbound call checks the same switch; the full list of places that
    can reach the internet is pinned by tests/test_outbound_gate.py."""
    if not network_allowed():
        return False
    try:
        import urllib.request
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url, data=data, method="POST",
            headers={"Content-Type": "application/json", "User-Agent": "PCWorkman"},
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= getattr(resp, "status", 200) < 300
    except Exception:
        return False


def get_json(url: str, timeout: float = 6.0, headers: dict | None = None):
    """GET `url` and parse JSON. NO-OP (returns None) unless network is allowed.
    Only for things the user asked for by a click (2.0.0: "Check online" for a
    new version). Raises on a network or parse error, so the caller can tell
    "offline by choice" (None) from "could not reach"."""
    if not network_allowed():
        return None
    import urllib.request
    h = {"User-Agent": "PCWorkman"}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, method="GET")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))
