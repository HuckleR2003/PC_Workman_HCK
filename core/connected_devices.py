"""core.connected_devices - what is plugged into this PC right now (2026-12-18).

Windows' own list of present devices, through one short PowerShell call;
worker thread only. Returns [((pl, en), [names])]: keyboards, mice, screens,
sound, cameras, printers, drives, phones, controllers. Hubs, adapters and
virtual entries are left out: a person asks about things with a cable or a
radio, not about parts of the driver stack.
"""
from __future__ import annotations

import json
import re
import subprocess

GROUPS = (
    ("Keyboard", ("Klawiatury", "Keyboards")), ("Mouse", ("Myszki", "Mice")), ("Monitor", ("Monitory", "Monitors")),
    ("AudioEndpoint", ("Dźwięk", "Sound")), ("Camera", ("Kamery", "Cameras")), ("Image", ("Kamery", "Cameras")),
    ("Printer", ("Drukarki", "Printers")), ("DiskDrive", ("Dyski", "Drives")), ("WPD", ("Telefony i pendrive'y", "Phones and USB sticks")),
    ("XnaComposite", ("Pady", "Controllers")), ("Bluetooth", ("Bluetooth", "Bluetooth")),
)
_SKIP = re.compile(r"microsoft (print|xps)|onenote|\bfax\b|enumerator|rfcomm|root print|volume shadow|generic attribute|generic access|"
                   r"device information|service|adapter|radio|virtual|avrcp|wireless bluetooth|personal area|hands-?free ag|wyliczaj", re.I)
_GENERIC = re.compile(r"^(hid[- ]|urządzenie klawiatury|klawiatura (hid|standard)|mysz zgodna|standard|generic)", re.I)


def group(rows: list) -> list:
    """rows: [{"Class", "FriendlyName"}] -> [((pl, en), [names])] in the order of GROUPS."""
    out: dict = {}
    for r in rows:
        name = re.sub(r"\s+", " ", str(r.get("FriendlyName") or "")).strip()
        label = next((lab for cls, lab in GROUPS if cls.lower() == str(r.get("Class") or "").lower()), None)
        if not label or not name or _SKIP.search(name):
            continue
        m = re.match(r"Generic Monitor \((.+)\)$", name)      # the model is in the brackets
        name = m.group(1) if m else name
        names = out.setdefault(label, [])
        if name not in names:
            names.append(name)
    for label, names in out.items():        # "HID Keyboard Device" next to a real name says nothing
        real = [n for n in names if not _GENERIC.search(n)]
        if real:
            out[label] = real
    order = list(dict.fromkeys(lab for _c, lab in GROUPS))
    return [(lab, out[lab]) for lab in order if lab in out]


def devices(timeout: float = 12.0) -> list:
    from utils.win_tools import win_tool
    cmd = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-PnpDevice -PresentOnly -Status OK -Class "
           + ",".join(c for c, _l in GROUPS) + " -ErrorAction SilentlyContinue | Select-Object Class,FriendlyName | ConvertTo-Json -Compress")
    try:
        res = subprocess.run([win_tool("powershell"), "-NoProfile", "-Command", cmd], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=timeout, creationflags=0x08000000)
        rows = json.loads(res.stdout or "[]")
    except Exception:
        return []
    return group(rows if isinstance(rows, list) else [rows])
