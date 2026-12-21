"""
What woke the PC, and how worn the battery is  (2.0.0, 2026-12-08)
==================================================================
Two questions hck_GPT could not answer before:

  "co obudziło komputer w nocy" / "why does my PC wake up at night"
      The System event log keeps every wake from sleep
      (Microsoft-Windows-Power-Troubleshooter, id 1): when it slept, when it
      woke and the wake source ("Power Button", a device, a wake timer and
      its owner). Readable without admin. Plus the devices Windows allows to
      wake the PC (powercfg /devicequery wake_armed).

  "jaka kondycja baterii" / "battery health"
      powercfg /batteryreport /xml writes the design capacity, the full charge
      capacity now and the cycle count. The report goes to a temp folder, is
      read here and deleted at once (it also holds the computer name; nothing
      of it leaves the PC).

Both run PowerShell or powercfg, so call them off the UI thread (hck_GPT
answers on its own worker thread). Never raise.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from utils.win_tools import win_tool

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
TIMEOUT_S = 20


def _run(args, timeout=TIMEOUT_S, encoding="utf-8") -> tuple[bool, str]:
    """powercfg prints in the console code page ("oem"), the PowerShell
    script switches its output to UTF-8."""
    try:
        r = subprocess.run(args, capture_output=True, text=True, encoding=encoding,
                           errors="replace", timeout=timeout, creationflags=_NO_WINDOW)
        return r.returncode == 0, (r.stdout or "")
    except Exception as e:
        return False, str(e)[:200]


# ── wakes ────────────────────────────────────────────────────────────────────

_WAKE_PS = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ErrorActionPreference = 'SilentlyContinue'
$ev = Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Power-Troubleshooter'; Id=1} -MaxEvents %d
$out = @()
foreach ($x in $ev) {
  $d = @{}
  foreach ($n in ([xml]$x.ToXml()).Event.EventData.Data) { $d[$n.Name] = $n.'#text' }
  $src = ''
  $last = ($x.Message -split "`n" | Where-Object { $_.Trim() } | Select-Object -Last 1)
  if ($last -match ':\s*(.+)$') { $src = $Matches[1].Trim() }
  $out += [pscustomobject]@{ sleep = $d['SleepTime']; wake = $d['WakeTime']; source = $src;
                             text = $d['WakeSourceText']; timer = $d['WakeTimerOwner'] }
}
ConvertTo-Json -Compress -InputObject @($out)
"""


def _local(iso: str) -> str:
    """'2026-12-07T21:07:53.76Z' -> '07.12 22:07' in local time."""
    try:
        import datetime as dt
        s = (iso or "").strip().replace("‎", "")
        s = s.rstrip("Z")
        if "." in s:
            s = s.split(".")[0]
        t = dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).astimezone()
        return t.strftime("%d.%m %H:%M")
    except Exception:
        return ""


def _hour_local(iso: str):
    try:
        import datetime as dt
        s = (iso or "").strip().replace("‎", "").rstrip("Z").split(".")[0]
        return dt.datetime.fromisoformat(s).replace(tzinfo=dt.timezone.utc).astimezone().hour
    except Exception:
        return None


def classify_source(source: str, text: str = "", timer: str = "") -> str:
    """'button' | 'device' | 'timer' | 'network' | 'unknown'."""
    s = f"{source} {text}".lower()
    if timer or "timer" in s:
        return "timer"
    if "power button" in s or "przycisk" in s or "lid" in s:
        return "button"
    if any(k in s for k in ("ethernet", "wi-fi", "wifi", "wireless", "network", "lan", "sieci")):
        return "network"
    if any(k in s for k in ("device", "usb", "hid", "keyboard", "mouse", "urządzen", "klawiatur", "mysz")):
        return "device"
    return "unknown"


def wake_history(n: int = 10, runner=None) -> list[dict]:
    """The last n wakes from sleep/hibernation, newest first."""
    ok, out = (runner or _run)([win_tool("powershell"), "-NoProfile", "-NonInteractive",
                                "-ExecutionPolicy", "Bypass", "-Command", _WAKE_PS % int(n)])
    rows = []
    try:
        data = json.loads((out or "").strip().splitlines()[-1]) if (out or "").strip() else []
        if isinstance(data, dict):
            data = [data]
    except Exception:
        data = []
    for d in data or []:
        if not isinstance(d, dict):
            continue
        src = str(d.get("source") or "").strip()
        txt = str(d.get("text") or "").strip()
        timer = str(d.get("timer") or "").strip()
        rows.append({
            "sleep": _local(d.get("sleep", "")),
            "wake": _local(d.get("wake", "")),
            "wake_hour": _hour_local(d.get("wake", "")),
            "source": txt or src or "Unknown",
            "timer": timer,
            "kind": classify_source(src, txt, timer),
        })
    return rows


def wake_armed_devices(runner=None) -> list[str]:
    run = runner or (lambda a: _run(a, encoding="oem"))
    ok, out = run([win_tool("powercfg"), "/devicequery", "wake_armed"])
    if not ok:
        return []
    names = [ln.strip() for ln in (out or "").splitlines() if ln.strip()]
    return [n for n in names if n.upper() not in ("NONE", "BRAK")]


# ── battery ──────────────────────────────────────────────────────────────────

def parse_battery_xml(xml_text: str) -> dict:
    """{'present': bool, 'batteries': [{name, design_mwh, full_mwh, cycles,
    health_pct}], 'platform': 'Desktop'|'Mobile'|...}"""
    out = {"present": False, "batteries": [], "platform": ""}
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        return out

    def _tag(el):
        return el.tag.split("}", 1)[-1]

    def _find(el, name):
        for c in el.iter():
            if _tag(c) == name:
                return c
        return None

    role = _find(root, "PlatformRole")
    out["platform"] = (role.text or "").strip() if role is not None else ""
    bats = _find(root, "Batteries")
    if bats is None:
        return out
    for b in list(bats):
        if _tag(b) != "Battery":
            continue
        vals = {_tag(c): (c.text or "").strip() for c in list(b)}

        def _num(k):
            try:
                return int(float(vals.get(k) or 0))
            except ValueError:
                return 0
        design, full = _num("DesignCapacity"), _num("FullChargeCapacity")
        cycles = _num("CycleCount")
        name = " ".join(x for x in (vals.get("Manufacturer", ""), vals.get("Id", "")) if x).strip()
        health = round(100.0 * full / design) if design > 0 and full > 0 else None
        out["batteries"].append({"name": name, "design_mwh": design, "full_mwh": full,
                                 "cycles": cycles if cycles > 0 else None,
                                 "health_pct": health})
    out["present"] = bool(out["batteries"])
    return out


def battery_report(runner=None) -> dict:
    tmp = tempfile.mkdtemp(prefix="pcw_batt_")
    path = os.path.join(tmp, "battery.xml")
    try:
        ok, _ = (runner or _run)([win_tool("powercfg"), "/batteryreport", "/xml", "/output", path])
        if not os.path.exists(path):
            return {"present": False, "batteries": [], "platform": "", "error": "no_report"}
        with open(path, encoding="utf-8", errors="replace") as f:
            return parse_battery_xml(f.read())
    except Exception as e:
        return {"present": False, "batteries": [], "platform": "", "error": str(e)[:120]}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def health_verdict(pct) -> str:
    """'good' (>= 80 %), 'worn' (60-79 %), 'replace' (< 60 %), '' unknown."""
    if pct is None:
        return ""
    if pct >= 80:
        return "good"
    if pct >= 60:
        return "worn"
    return "replace"
