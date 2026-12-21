"""
core/hw_events.py - what a hardware error in the Windows log was about (2026-12-18)
===================================================================================
Windows writes a WHEA-Logger event with a block of numbers (a CPER record from
the UEFI specification) and no readable word. Three things in that block are
worth telling the user:

    fatal   the PC could not go on, or the error was corrected on the spot
    area    "memory" | "cpu" | "pcie" | "board" | "": which part reported it
    boot    True when the mainboard had kept the record from the session before
            and handed it over at this start: it belongs to the shutdown just
            before, it is not a second fault

    details(days) -> [{"ts", "id", "fatal", "area", "boot"}], newest first;
                     None when the log cannot be read

Only reads the log. No Tk here.
"""
from __future__ import annotations

import re
import struct
import time

# section types of the record (UEFI specification, "Common Platform Error Record")
_SECTIONS = {
    "a5bc1114-6f64-4ede-b863-3e83ed7c83b1": "memory",
    "dc3ea0b0-a144-4797-b95b-53fa242b6e1d": "cpu",
    "9876ccad-47b4-4bdb-b65e-16f193c4f3db": "cpu",
    "d995e954-bbc1-430f-ad91-b44dcb3c6f35": "pcie",
    "81212a96-09ed-4996-9471-8d729c8e69ed": "board",
}
# the record was kept over a restart
_BOOT = "3d61a466-ab40-409a-a698-f362d464b38f"
# events that name the part by their number alone
_BY_ID = {16: "pcie", 17: "pcie", 18: "cpu", 19: "cpu", 46: "memory", 47: "memory", 48: "memory"}
_TTL = 600.0
_cache = {"ts": 0.0, "days": 0, "items": None}
_QUERY = ("*[System[Provider[@Name='Microsoft-Windows-WHEA-Logger'] and "
          "TimeCreated[timediff(@SystemTime) <= {ms}]]]")


def _guid(b: bytes) -> str:
    a, c, d = struct.unpack("<IHH", b[:8])
    return f"{a:08x}-{c:04x}-{d:04x}-{b[8:10].hex()}-{b[10:16].hex()}"


def parse_record(raw: bytes) -> dict:
    """{"severity": 0-3 or None, "area", "boot"} from one CPER record."""
    out = {"severity": None, "area": "", "boot": False}
    if len(raw) < 128 or raw[:4] != b"CPER":
        return out
    count, severity = struct.unpack("<HI", raw[10:16])
    out["severity"] = severity if severity <= 3 else None
    out["boot"] = _guid(raw[80:96]) == _BOOT
    for i in range(min(count, 16)):
        at = 128 + i * 72 + 16
        area = _SECTIONS.get(_guid(raw[at:at + 16])) if len(raw) >= at + 16 else None
        # a named part says more than "the mainboard kept a record"
        if area and (not out["area"] or out["area"] == "board"):
            out["area"] = area
    return out


def parse(xml: str) -> dict | None:
    from core.power_timeline import _iso
    i = re.search(r"<EventID[^>]*>(\d+)</EventID>", xml or "")
    t = re.search(r"<TimeCreated SystemTime=['\"]([^'\"]+)", xml or "")
    ts = _iso(t.group(1)) if t else None
    if not i or ts is None:
        return None
    level = re.search(r"<Level>(\d)</Level>", xml)
    data = re.search(r"<Data Name=['\"]RawData['\"]>([0-9A-Fa-f]+)</Data>", xml)
    try:
        rec = parse_record(bytes.fromhex(data.group(1)) if data else b"")
    except (ValueError, struct.error):
        rec = parse_record(b"")
    eid = int(i.group(1))
    fatal = rec["severity"] == 1 if rec["severity"] is not None else bool(level and level.group(1) in "12")
    return {"ts": ts, "id": eid, "fatal": fatal, "area": rec["area"] or _BY_ID.get(eid, ""), "boot": rec["boot"]}


def details(days: int = 30):
    if _cache["items"] is not None and _cache["days"] == days and time.time() - _cache["ts"] < _TTL:
        return _cache["items"]
    try:
        import win32evtlog as w
        q = w.EvtQuery("System", w.EvtQueryChannelPath | w.EvtQueryReverseDirection,
                       _QUERY.format(ms=int(days * 86400000)))
        out = []
        while len(out) < 200:
            batch = w.EvtNext(q, 50)
            if not batch:
                break
            out += [e for e in (parse(w.EvtRender(x, w.EvtRenderEventXml)) for x in batch) if e]
    except Exception:
        return None
    _cache.update(ts=time.time(), days=days, items=out)
    return out
