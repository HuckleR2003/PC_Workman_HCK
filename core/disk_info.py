"""core/disk_info.py - what a drive says about itself (2.1.0, Marcin 28.12)
=========================================================================
CrystalDiskInfo shows a drive's model, firmware, standard, features, working
time and how much was written. Tested on the author's PC (28.12): Windows
gives all of that WITHOUT administrator rights, through the same read-only
query the temperature already uses (IOCTL_STORAGE_QUERY_PROPERTY, a handle
opened with no access rights):

    NVMe   Identify Controller (CNS 01h)      model, firmware, serial, the
                                               NVMe version, TRIM, write cache,
                                               APST, self-test, warning and
                                               critical temperature
    SATA   ATA IDENTIFY DEVICE                model, firmware, serial, SATA
                                               generation now and at most, ACS
                                               version, S.M.A.R.T., TRIM, NCQ,
                                               48-bit LBA, APM, DevSleep, rpm
           Device Statistics log (04h)        page 1: power-on hours, power
                                               cycles, sectors written / read;
                                               4: errors reported to the host;
                                               5: temperature now, highest,
                                               lowest, specified maximum;
                                               6: interface CRC errors;
                                               7: endurance used (%)

A page the drive does not keep is simply missing: nothing here invents a
value. Reallocated / pending / uncorrectable sectors (SMART 05, C5, C6) stay
administrator-only (core.disk_center.ata_smart).

Nothing here writes to a drive. Never raises.

    read(num, bus)                  -> dict (keys below; missing = unknown)
    parse_nvme_identify(buf)        -> dict
    parse_ata_identify(buf)         -> dict
    parse_devstats(page, buf)       -> dict
"""
from __future__ import annotations

import struct

_PROP_DEVICE_PROTOCOL = 50            # StorageDeviceProtocolSpecificProperty
_PROTO_ATA, _PROTO_NVME = 2, 3
_ATA_IDENTIFY, _ATA_LOG = 1, 2        # AtaDataTypeIdentify, AtaDataTypeLogPage
_NVME_IDENTIFY = 1                    # NVMeDataTypeIdentify
_LOG_DEVSTATS = 0x04


def _query(num: int, ptype: int, dtype: int, value: int, sub: int, length: int):
    """The protocol data the drive returned, or None."""
    try:
        from core.disk_health import _ioctl, _drive_path, _IOCTL_STORAGE_QUERY_PROPERTY
        psd = struct.pack("<IIIIIIIIII", ptype, dtype, value, sub, 40, length, 0, 0, 0, 0)
        q = struct.pack("<II", _PROP_DEVICE_PROTOCOL, 0) + psd + b"\0" * length
        raw = _ioctl(_drive_path(num), _IOCTL_STORAGE_QUERY_PROPERTY, q, len(q) + 64)
        if not raw or len(raw) < 48:
            return None
        off = struct.unpack_from("<I", raw, 8 + 16)[0]
        size = struct.unpack_from("<I", raw, 8 + 20)[0]
        data = raw[8 + off: 8 + off + size]
        return data if len(data) >= min(length, 512) else None
    except Exception:
        return None


def _ascii(b: bytes) -> str:
    return b.decode("ascii", "replace").replace("\x00", " ").strip()


# ── NVMe ────────────────────────────────────────────────────────────────────
def parse_nvme_identify(buf: bytes) -> dict:
    """Identify Controller data structure (4096 bytes)."""
    if not buf or len(buf) < 1024:
        return {}
    u16 = lambda o: struct.unpack_from("<H", buf, o)[0]   # noqa: E731
    ver = struct.unpack_from("<I", buf, 80)[0]
    mj, mn, ter = ver >> 16, (ver >> 8) & 0xFF, ver & 0xFF
    k = lambda v: (v - 273) if 273 < v < 273 + 150 else None   # noqa: E731
    oncs, oacs = u16(520), u16(256)
    out = {
        "model": _ascii(buf[24:64]), "firmware": _ascii(buf[64:72]), "serial": _ascii(buf[4:24]),
        "standard": (f"NVM Express {mj}.{mn}" + (f".{ter}" if ter else "")) if ver else "NVM Express",
        "temp_warn_spec": k(u16(266)), "temp_crit_spec": k(u16(268)),
        "features": [("S.M.A.R.T.", True), ("TRIM", bool(oncs & 0x4)),
                     ("VolatileWriteCache", bool(buf[525] & 0x1)), ("APST", bool(buf[265] & 0x1)),
                     ("Self-test", bool(oacs & 0x10))],
    }
    return out


# ── SATA ────────────────────────────────────────────────────────────────────
_SATA_GEN = {1: "1.5", 2: "3.0", 3: "6.0"}
_SATA_MODE = {1: "SATA/150", 2: "SATA/300", 3: "SATA/600"}
_ACS = {11: "ACS-4", 10: "ACS-3", 9: "ACS-2", 8: "ATA8-ACS", 7: "ATA/ATAPI-7", 6: "ATA/ATAPI-6"}


def parse_ata_identify(buf: bytes) -> dict:
    """IDENTIFY DEVICE data (256 words). Strings are byte-swapped per word."""
    if not buf or len(buf) < 512:
        return {}
    w = lambda i: struct.unpack_from("<H", buf, i * 2)[0]   # noqa: E731

    def s(a, b):
        return _ascii(b"".join(buf[i * 2:i * 2 + 2][::-1] for i in range(a, b)))
    sata, cur, major = w(76), (w(77) >> 1) & 0x7, w(80)
    gens = [g for g in (3, 2, 1) if sata not in (0, 0xFFFF) and sata & (1 << g)]
    top = gens[0] if gens else None
    acs = next((_ACS[b] for b in sorted(_ACS, reverse=True) if major not in (0, 0xFFFF) and major & (1 << b)), "")
    rpm = w(217)
    out = {
        "model": s(27, 47), "firmware": s(23, 27), "serial": s(10, 20),
        "standard": " · ".join(x for x in ((f"SATA {_SATA_GEN[top]} Gb/s" if top else ""), acs) if x),
        "link": _SATA_MODE.get(cur, ""), "link_max": _SATA_MODE.get(top, "") if top else "",
        "rpm": rpm if 0x0401 <= rpm <= 0xFFFE else (1 if rpm == 1 else None),
        "features": [("S.M.A.R.T.", bool(w(82) & 0x1)), ("TRIM", bool(w(169) & 0x1)),
                     ("NCQ", bool(sata & 0x100) if sata not in (0, 0xFFFF) else False),
                     ("48-bit LBA", bool(w(83) & 0x400)), ("APM", bool(w(83) & 0x8)),
                     ("DevSleep", bool(w(78) & 0x100) if w(78) not in (0, 0xFFFF) else False),
                     ("VolatileWriteCache", bool(w(82) & 0x20))],
    }
    sector = 512
    if (w(106) & 0xC000) == 0x4000 and w(106) & 0x1000:          # logical sector longer than 256 words
        sector = (w(117) | (w(118) << 16)) * 2 or 512
    out["sector"] = sector
    return out


def _stat(buf: bytes, i: int, signed_byte: bool = False):
    """One Device Statistics entry: None unless 'supported' and 'valid'."""
    if len(buf) < (i + 1) * 8:
        return None
    v = int.from_bytes(buf[i * 8:i * 8 + 8], "little")
    if not (v >> 63) & 1 or not (v >> 62) & 1:
        return None
    if signed_byte:
        b = v & 0xFF
        return b - 256 if b & 0x80 else b
    return v & 0xFFFFFFFFFFFF


def parse_devstats(page: int, buf: bytes) -> dict:
    if not buf or len(buf) < 512:
        return {}
    if page == 0:
        n = buf[8]
        return {"pages": list(buf[9:9 + n])}
    if page == 1:
        return {k: v for k, v in (("power_cycles", _stat(buf, 1)), ("power_on_h", _stat(buf, 2)),
                                  ("sectors_written", _stat(buf, 3)), ("sectors_read", _stat(buf, 5)))
                if v is not None}
    if page == 4:
        return {k: v for k, v in (("reported_unc", _stat(buf, 1)), ("cmd_resets", _stat(buf, 2))) if v is not None}
    if page == 5:
        out = {k: _stat(buf, i, True) for k, i in (("temp_now", 1), ("temp_high", 4), ("temp_low", 5),
                                                    ("temp_max_spec", 11))}
        return {k: float(v) for k, v in out.items() if v is not None and -40 < v < 150}
    if page == 6:
        return {k: v for k, v in (("hw_resets", _stat(buf, 1)), ("crc", _stat(buf, 3))) if v is not None}
    if page == 7:
        v = _stat(buf, 1)
        return {"endurance_used": v & 0xFF} if v is not None else {}
    return {}


# ── one drive ───────────────────────────────────────────────────────────────
def read(num, bus: str = "") -> dict:
    """Everything above that this drive gives. {} when it answers nothing
    (USB bridges, RAID, virtual disks)."""
    try:
        num = int(num)
    except (TypeError, ValueError):
        return {}
    if num < 0:
        return {}
    try:
        if str(bus or "").lower() == "nvme":
            return parse_nvme_identify(_query(num, _PROTO_NVME, _NVME_IDENTIFY, 1, 0, 4096) or b"")
        out = parse_ata_identify(_query(num, _PROTO_ATA, _ATA_IDENTIFY, 0, 0, 512) or b"")
        if not out:
            return {}
        pages = parse_devstats(0, _query(num, _PROTO_ATA, _ATA_LOG, _LOG_DEVSTATS, 0, 512) or b"").get("pages", [])
        stats = {}
        for p in (1, 4, 5, 6, 7):
            if p in pages:
                stats.update(parse_devstats(p, _query(num, _PROTO_ATA, _ATA_LOG, _LOG_DEVSTATS, p, 512) or b""))
        sector = out.get("sector") or 512
        for k in ("sectors_written", "sectors_read"):
            if k in stats:
                stats[k.replace("sectors_", "bytes_")] = stats.pop(k) * sector
        out["stats"] = stats
        return out
    except Exception:
        return {}
