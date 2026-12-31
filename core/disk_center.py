"""
core/disk_center.py - the Disk Center (2.1.0, Marcin 24.12)
============================================================
Every drive on one strip, its state in plain words, what to do about it, and
for a hard disk an optional read-only surface scan.

What Windows gives, and what this module does with it:

    core.disk_health.drives()   one entry per PHYSICAL drive: Windows' own
                                health, temperature, and for NVMe the drive's
                                own log (wear, spare, media errors, hours).
                                No administrator needed.
    volumes()                   the drive letters (psutil): size, used, free,
                                which physical drive each one lives on.
    ata_smart()                 SATA SMART attributes (reallocated, pending,
                                uncorrectable, CRC, hours) from Windows' WMI
                                (MSStorageDriver_FailurePredictData). Windows
                                gives it to an administrator only. Read-only:
                                no handle to the drive is opened at all.
    ScanJob                     the surface scan: reads every block (or a
                                sample of each tile) and times it, like HD Tune
                                or Victoria. ONLY reads: the drive is opened
                                with GENERIC_READ and nothing else, and this
                                module has no write call. Hard disks only: on an
                                SSD the controller moves blocks around, so a map
                                of "where" means nothing there.

Honest about the map: neither Windows nor SMART says which AREA of a disk is
healthy. Without a scan the page shows the drive's own counts, never a made-up
picture. Never raises.
"""
from __future__ import annotations

import os
import threading
import time

# ── the drives and their letters ─────────────────────────────────────────────
LOW_PCT, LOW_GB = 10.0, 10.0              # red bar: under 10 % or under 10 GB free
CRIT_PCT, CRIT_GB = 5.0, 3.0
SMALL_GB = 4.0                            # recovery partitions etc.: never red


def _label(root: str) -> str:
    try:
        import win32api
        return win32api.GetVolumeInformation(root)[0] or ""
    except Exception:
        return ""


def volumes() -> list:
    """[{letter, root, label, fs, total, used, free, removable}] for every
    mounted volume with a file system."""
    out = []
    try:
        import psutil
        parts = psutil.disk_partitions(all=False)
    except Exception:
        return out
    for p in parts:
        if not p.fstype or "cdrom" in (p.opts or ""):
            continue
        try:
            import psutil
            u = psutil.disk_usage(p.mountpoint)
        except Exception:
            continue
        out.append({"letter": p.device[:2].upper(), "root": p.mountpoint, "label": _label(p.mountpoint),
                    "fs": p.fstype, "total": u.total, "used": u.used, "free": u.free,
                    "removable": "removable" in (p.opts or "")})
    return out


def kind(d: dict) -> str:
    """nvme | ssd | hdd | usb | disk"""
    bus = str(d.get("bus") or "").lower()
    media = str(d.get("media") or "").lower()
    if bus == "usb":
        return "usb"
    if bus == "nvme":
        return "nvme"
    if media == "ssd":
        return "ssd"
    if media == "hdd":
        return "hdd"
    return "disk"


def is_ssd(d: dict) -> bool:
    return kind(d) in ("nvme", "ssd") or str(d.get("media") or "").lower() == "ssd"


def is_hdd(d: dict) -> bool:
    return str(d.get("media") or "").lower() == "hdd"


def space_state(v: dict) -> str:
    """ok | low | critical, for one volume."""
    total = float(v.get("total") or 0)
    free = float(v.get("free") or 0)
    if total < SMALL_GB * 1e9:
        return "ok"
    pct, gb = 100.0 * free / total if total else 100.0, free / 1e9
    if pct < CRIT_PCT or gb < CRIT_GB:
        return "critical"
    if pct < LOW_PCT or gb < LOW_GB:
        return "low"
    return "ok"


def layout(drives=None, vols=None, smart=None) -> list:
    """The physical drives, each with its volumes, the SATA counts when
    Windows gives them, and its level and reasons. Volumes on no known drive
    come last, in one group of their own (kind "other")."""
    if drives is None:
        try:
            from core.disk_health import drives as _drives
            drives = _drives()
        except Exception:
            drives = []
    vols = volumes() if vols is None else vols
    smart = ata_smart() if smart is None else smart
    by_letter = {v["letter"].upper(): v for v in vols}
    out, seen = [], set()
    for d in drives:
        e = dict(d)
        e["kind"] = kind(d)
        e["volumes"] = [by_letter[l.upper()] for l in (d.get("letters") or []) if l.upper() in by_letter]
        seen.update(v["letter"].upper() for v in e["volumes"])
        a = smart.get(d.get("num")) if isinstance(smart, dict) else None
        if a:
            a = dict(a)
            table = a.pop("table", None)
            e.update(a)
            if table:
                e["smart_table"] = table
            if e.get("power_on_h") is None and a.get("hours") is not None:
                e["power_on_h"] = a["hours"]
        e["level"], e["reasons"] = level(e)
        out.append(e)
    rest = [v for v in vols if v["letter"].upper() not in seen]
    if rest:
        out.append({"num": None, "name": "", "kind": "other", "media": "", "bus": "", "volumes": rest,
                    "level": "unknown", "reasons": [], "letters": [v["letter"] for v in rest]})
    return out


def level(d: dict):
    """disk_health's verdict, plus what the SATA counts say (CrystalDiskInfo's
    three: reallocated, pending, uncorrectable; and the cable's CRC count)."""
    try:
        from core.disk_health import verdict
        lvl, why = verdict(d)
    except Exception:
        lvl, why = "unknown", []
    why = list(why)
    extra = []
    for key, code in (("pending", "pending"), ("uncorrectable", "uncorrectable"), ("realloc", "realloc")):
        if (d.get(key) or 0) > 0:
            extra.append(code)
    if (d.get("crc") or 0) > 0:
        extra.append("crc")
    if extra:
        why += [c for c in extra if c not in why]
        if lvl in ("ok", "unknown"):
            lvl = "warn"
    if lvl == "unknown" and (d.get("realloc") is not None or d.get("pending") is not None):
        lvl = "ok"
    return lvl, why


# ── SATA SMART, as Windows keeps it (administrator only) ─────────────────────
ATTRS = {5: "realloc", 9: "hours", 194: "temp_smart", 197: "pending", 198: "uncorrectable", 199: "crc"}


def parse_ata_table(data: bytes, thresholds: bytes = b"") -> list:
    """Every attribute of the 512-byte SMART block, for the S.M.A.R.T. view:
    [{id, current, worst, threshold, raw}]. The thresholds block has the same
    layout (id, then the threshold byte). raw is the full 6-byte number."""
    out = []
    if not data or len(data) < 362:
        return out
    thr = {}
    if thresholds and len(thresholds) >= 362:
        for i in range(30):
            o = 2 + i * 12
            if thresholds[o]:
                thr[thresholds[o]] = thresholds[o + 1]
    for i in range(30):
        o = 2 + i * 12
        aid = data[o]
        if aid == 0:
            continue
        out.append({"id": aid, "current": data[o + 3], "worst": data[o + 4], "threshold": thr.get(aid),
                    "raw": int.from_bytes(bytes(data[o + 5:o + 11]), "little")})
    return out


def parse_ata_attributes(data: bytes) -> dict:
    """The 512-byte SMART data block: 2 bytes of version, then 30 entries of
    12 bytes (id, flags x2, current, worst, raw x6, reserved)."""
    out = {}
    if not data or len(data) < 362:
        return out
    for i in range(30):
        o = 2 + i * 12
        aid = data[o]
        if aid == 0:
            continue
        raw = int.from_bytes(bytes(data[o + 5:o + 11]), "little")
        if aid == 194:
            raw &= 0xFF                          # the low byte is the temperature
        elif aid == 9:
            raw &= 0xFFFFFFFF                    # some makers put minutes in the high bytes
        if aid in ATTRS:
            out[ATTRS[aid]] = raw
    return out


def _is_admin() -> bool:
    try:
        from utils.admin import is_admin
        return bool(is_admin())
    except Exception:
        return False


def ata_smart() -> dict:
    """{disk number: {realloc, pending, uncorrectable, crc, hours}} for SATA
    drives; {} for an ordinary user (Windows refuses) and on any error.
    Cached 30 minutes."""
    if not _is_admin():
        return {}
    try:
        from core.pc_insight import _cached
    except Exception:
        return {}

    def _read():
        import json
        import subprocess
        from utils.win_tools import win_tool
        ps = ("$d = Get-CimInstance Win32_DiskDrive | Select-Object Index,PNPDeviceID; "
              "$s = Get-CimInstance -Namespace root\\wmi -ClassName MSStorageDriver_FailurePredictData "
              "-ErrorAction SilentlyContinue | Select-Object InstanceName,VendorSpecific; "
              "$t = Get-CimInstance -Namespace root\\wmi -ClassName MSStorageDriver_FailurePredictThresholds "
              "-ErrorAction SilentlyContinue | Select-Object InstanceName,VendorSpecific; "
              "@{d=$d; s=$s; t=$t} | ConvertTo-Json -Depth 4 -Compress")
        try:
            out = subprocess.run([win_tool("powershell"), "-NoProfile", "-Command", ps],
                                 capture_output=True, timeout=20,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            data = json.loads(out.decode("utf-8", errors="replace") or "{}")
        except Exception:
            return {}
        return match_smart(data.get("d"), data.get("s"), data.get("t"))
    return _cached("disk_ata_smart", 1800, _read)


def _bytes(raw) -> bytes:
    try:
        return bytes(int(x) & 0xFF for x in raw or [])
    except Exception:
        return b""


def match_smart(disks, smart, thresholds=None) -> dict:
    """WMI names a SMART block by the drive's PNP id (+ "_0"); Win32_DiskDrive
    gives that id and the disk number. With the thresholds block, "table"
    holds every attribute for the S.M.A.R.T. view."""
    if isinstance(disks, dict):
        disks = [disks]
    if isinstance(smart, dict):
        smart = [smart]
    if isinstance(thresholds, dict):
        thresholds = [thresholds]
    thr = {str(t.get("InstanceName") or "").upper(): _bytes(t.get("VendorSpecific"))
           for t in thresholds or [] if isinstance(t, dict)}
    res = {}
    for s in smart or []:
        inst = str(s.get("InstanceName") or "").upper()
        raw = s.get("VendorSpecific") or []
        try:
            data = bytes(int(x) & 0xFF for x in raw)
        except Exception:
            continue
        for d in disks or []:
            pnp = str(d.get("PNPDeviceID") or "").upper()
            if pnp and inst.startswith(pnp):
                attrs = parse_ata_attributes(data)
                if attrs:
                    attrs["table"] = parse_ata_table(data, thr.get(inst, b""))
                    try:
                        res[int(d.get("Index"))] = attrs
                    except (TypeError, ValueError):
                        pass
                break
    return res


# ── words ────────────────────────────────────────────────────────────────────
def _t(lang, pl, en):
    return pl if lang == "pl" else en


def kind_text(d: dict, lang: str = "pl") -> str:
    k = d.get("kind") or kind(d)
    if k == "usb":
        sub = {"ssd": " SSD", "hdd": " HDD"}.get(str(d.get("media") or "").lower(), "")
        return "USB" + sub
    return {"nvme": "NVMe SSD", "ssd": "SSD SATA", "hdd": "HDD", "other": _t(lang, "Inne", "Other")}.get(
        k, _t(lang, "Dysk", "Drive"))


def age_text(hours, lang: str = "pl") -> str:
    """Power-on hours as people say it. Hours switched on, not the age since
    the shop: a drive that sleeps a lot is older than this."""
    if hours is None:
        return ""
    h = int(hours)
    days = h / 24.0
    if days < 60:
        span = _t(lang, f"{int(days)} dni", f"{int(days)} days")
    elif days < 730:
        m = int(round(days / 30.4))
        span = _t(lang, f"{m} mies.", f"{m} months")
    else:
        y = days / 365.0
        span = _t(lang, f"{y:.1f} roku".replace(".", ","), f"{y:.1f} years")
    hs = f"{h:,}"
    nb = "\u00a0"                                # numbers do not break at the end of a line
    return _t(lang, f"{span} pracy ({hs.replace(',', nb)}{nb}h)", f"{span} switched on ({hs}{nb}h)")


def reason_text(code: str, d: dict, lang: str = "pl") -> str:
    texts = {
        "pending": (f"{d.get('pending')} sektorów czeka na ocenę: dysk nie umie ich teraz pewnie odczytać. "
                    "Zrób kopię danych.",
                    f"{d.get('pending')} sectors wait for a verdict: the drive cannot read them reliably now. "
                    "Back up your data."),
        "uncorrectable": (f"{d.get('uncorrectable')} sektorów nie dało się odczytać nawet po poprawkach. "
                          "Zrób kopię danych.",
                          f"{d.get('uncorrectable')} sectors could not be read even after correction. "
                          "Back up your data."),
        "realloc": (f"{d.get('realloc')} sektorów dysk już zastąpił zapasowymi. Działa, ale obserwuj, "
                    "czy liczba rośnie.",
                    f"The drive has already replaced {d.get('realloc')} sectors with spare ones. It works, "
                    "but watch whether the number grows."),
        "crc": (f"{d.get('crc')} błędów przesyłu po kablu. To zwykle kabel SATA albo gniazdo, nie sam dysk.",
                f"{d.get('crc')} transfer errors over the cable. Usually the SATA cable or the port, "
                "not the drive itself."),
    }
    if code in texts:
        return _t(lang, *texts[code])
    try:
        from core.disk_health import reason_text as _rt
        return _rt(code, d, lang)
    except Exception:
        return code


def state_text(lvl: str, lang: str = "pl") -> str:
    return {"ok": _t(lang, "Zdrowy", "Healthy"), "warn": _t(lang, "Do obserwacji", "Watch it"),
            "bad": _t(lang, "Zły stan", "Bad"), "unknown": _t(lang, "Brak danych", "No data")}.get(lvl, lvl)


# ── condition and working time, rated apart (Marcin 28.12) ───────────────────
# Working time = power-on hours, in years of running nonstop (8,760 h a year).
# Backblaze Drive Stats 2024: failure rates climb noticeably past five years;
# Seagate counts an ordinary desktop drive at 2,400 power-on hours a year
# (BarraCuda 3.5 datasheet). Working time never lowers the condition.
YEAR_H = 8760
HOME_H_PER_YEAR = 2400
TIME_LIMITS = ((YEAR_H, "short"), (3 * YEAR_H, "mid"), (5 * YEAR_H, "long"))


def work_time(hours) -> str | None:
    """short | mid | long | vlong, or None when the drive does not say."""
    if hours is None:
        return None
    try:
        h = float(hours)
    except (TypeError, ValueError):
        return None
    for limit, name in TIME_LIMITS:
        if h < limit:
            return name
    return "vlong"


def own_counts(d: dict) -> bool:
    """Does the drive give its own error or wear counts (not only Windows'
    word)? NVMe always does; SATA through its statistics or admin SMART."""
    return any(d.get(k) is not None for k in ("media_err", "reported_unc", "realloc", "pending", "uncorrectable",
                                              "used_pct", "spare_pct"))


def condition(d: dict) -> str:
    """vgood | good | watch | bad | windows | unknown. From errors, wear and
    spare only, never from the working time."""
    lv = d.get("level")
    if lv is None:
        lv, _why = level(d)
    if lv == "bad":
        return "bad"
    if lv == "warn":
        return "watch"
    if lv != "ok":
        return "unknown"
    if not own_counts(d):
        return "windows" if str(d.get("health") or "").lower() == "healthy" else "unknown"
    errs = sum(int(d.get(k) or 0) for k in ("media_err", "reported_unc", "realloc", "pending", "uncorrectable"))
    used = d.get("used_pct")
    if errs == 0 and (used is None or used < 10):
        return "vgood"
    return "good"


COND_ORDER = {"bad": 0, "watch": 1, "unknown": 2, "windows": 3, "good": 4, "vgood": 5}


def condition_text(c: str, lang: str = "pl") -> str:
    return {"vgood": _t(lang, "bardzo dobra", "very good"), "good": _t(lang, "dobra", "good"),
            "watch": _t(lang, "do obserwacji", "keep an eye on it"), "bad": _t(lang, "zła", "bad"),
            "windows": _t(lang, "dobra wg Windows", "good, says Windows"),
            "unknown": _t(lang, "nieznana", "unknown")}.get(c, c)


def work_time_text(w: str | None, lang: str = "pl") -> str:
    return {"short": _t(lang, "krótki", "short"), "mid": _t(lang, "średni", "medium"),
            "long": _t(lang, "długi", "long"), "vlong": _t(lang, "bardzo długi", "very long")}.get(
        w or "", _t(lang, "dysk nie podaje", "not reported"))


def work_time_range(w: str | None, lang: str = "pl") -> str:
    return {"short": _t(lang, "krótki = poniżej roku pracy bez przerwy (do 8 760 h)",
                        "short = under a year of nonstop running (up to 8,760 h)"),
            "mid": _t(lang, "średni = 1-3 lata pracy bez przerwy (8 760-26 279 h)",
                      "medium = 1-3 years of nonstop running (8,760-26,279 h)"),
            "long": _t(lang, "długi = 3-5 lat pracy bez przerwy (26 280-43 799 h)",
                       "long = 3-5 years of nonstop running (26,280-43,799 h)"),
            "vlong": _t(lang, "bardzo długi = ponad 5 lat pracy bez przerwy (od 43 800 h)",
                        "very long = over 5 years of nonstop running (from 43,800 h)")}.get(w or "", "")


def nonstop_text(hours, lang: str = "pl") -> str:
    """10,085 h -> "1 rok 2 mies. bez przerwy" / "1 yr 2 mo nonstop"."""
    if hours is None:
        return ""
    months = int(round(float(hours) / (YEAR_H / 12)))
    y, m = divmod(months, 12)
    if lang == "pl":
        if y == 1:
            ys = "1 rok"
        elif y and 2 <= y % 10 <= 4 and not 12 <= y % 100 <= 14:
            ys = f"{y} lata"
        elif y:
            ys = f"{y} lat"
        else:
            ys = ""
        span = " ".join(x for x in (ys, f"{m} mies." if m or not y else "") if x)
        return f"{span} bez przerwy"
    span = " ".join(x for x in (f"{y} yr" if y else "", f"{m} mo" if m or not y else "") if x)
    return f"{span} nonstop"


def home_years(hours) -> float | None:
    """The same hours at an ordinary home pace (2,400 h a year)."""
    return None if hours is None else float(hours) / HOME_H_PER_YEAR


# ── what to do ───────────────────────────────────────────────────────────────
GUIDE_HEALTH = "is-my-ssd-dying-drive-health"
GUIDE_BUSY = "why-is-my-disk-at-100-percent"
MAKER_TOOLS = (("samsung", "Samsung Magician"), ("wdc", "WD Dashboard"), ("wd ", "WD Dashboard"),
               ("western digital", "WD Dashboard"), ("sandisk", "WD Dashboard"),
               ("crucial", "Crucial Storage Executive"), ("ct", "Crucial Storage Executive"),
               ("kingston", "Kingston SSD Manager"), ("seagate", "SeaTools"), ("st", "SeaTools"),
               ("intel", "Intel Memory and Storage Tool"), ("sk hynix", "SK hynix Drive Manager"),
               ("hfm", "SK hynix Drive Manager"), ("toshiba", "SSD Utility"), ("kioxia", "SSD Utility"))
DATA_REASONS = {"windows_unhealthy", "windows_warning", "spare", "reliability", "read_only", "media_errors",
                "uncorrected", "pending", "uncorrectable", "realloc", "worn_out", "reported_unc"}


def maker_tool(name: str) -> str:
    n = (name or "").lower()
    for key, tool in MAKER_TOOLS:
        if len(key) <= 3:
            if n.startswith(key):
                return tool
        elif key in n:
            return tool
    return ""


def steps(d: dict, lang: str = "pl", system_letter: str | None = None) -> list:
    """[{code, title, text, guide, open, ask}] for one drive, most urgent
    first. open: a place in PC Workman or a Windows tool ("cleanup",
    "optimize", "guide_disk", "admin"); guide: a slug on pcworkman.dev;
    ask: (pl, en) for hck_GPT."""
    out = []
    reasons = set(d.get("reasons") or [])
    sysl = (system_letter or os.environ.get("SystemDrive") or "C:").upper()[:2]
    letters = [v["letter"].upper() for v in d.get("volumes") or []]
    ssd = is_ssd(d)

    def add(code, title, text, guide=None, open_=None, ask=None):
        out.append({"code": code, "title": title, "text": text, "guide": guide, "open": open_, "ask": ask})

    if reasons & DATA_REASONS - {"realloc", "worn_out"}:
        add("backup", _t(lang, "Zrób kopię zapasową teraz", "Back up now"),
            _t(lang, "Skopiuj to, czego nie chcesz stracić, na inny dysk albo do chmury. Dopiero potem "
                     "cokolwiek naprawiaj: każde kolejne uruchomienie obciąża słaby dysk.",
               "Copy what you do not want to lose to another drive or the cloud. Fix things only after "
                     "that: every start puts a weak drive under load."),
            GUIDE_HEALTH, None, ("Czy mój dysk jest zdrowy?", "Is my drive healthy?"))
    if reasons & {"spare", "worn_out", "media_errors", "read_only", "windows_unhealthy", "uncorrectable"}:
        add("replace", _t(lang, "Zaplanuj wymianę dysku", "Plan a replacement"),
            _t(lang, "Ten dysk sam mówi, że kończy mu się zapas albo ma błędy, których nie poprawi. "
                     "Nowy dysk i przeniesienie systemu to dziś godzina pracy.",
               "The drive itself says its spare is running out or it has errors it cannot fix. "
                     "A new drive and moving the system take about an hour today."),
            GUIDE_HEALTH)
    if "crc" in reasons:
        add("cable", _t(lang, "Sprawdź kabel SATA", "Check the SATA cable"),
            _t(lang, "Wyłącz komputer, dociśnij albo wymień kabel danych i spróbuj innego gniazda na płycie. "
                     "Jeśli licznik przestanie rosnąć, dysk był w porządku.",
               "Switch the PC off, reseat or replace the data cable and try another port on the board. "
                     "If the count stops growing, the drive was fine."))
    for v in d.get("volumes") or []:
        st = space_state(v)
        if st != "ok":
            free_gb = v["free"] / 1e9
            add("space_" + v["letter"][0].lower(),
                _t(lang, f"Zwolnij miejsce na {v['letter']}", f"Free up space on {v['letter']}"),
                _t(lang, f"Zostało {free_gb:.1f} GB. Windows i programy potrzebują wolnego miejsca na "
                         "aktualizacje i pliki tymczasowe; poniżej 10% robi się ciasno."
                         .replace(".", ",", 1),
                   f"{free_gb:.1f} GB left. Windows and programs need free space for updates and "
                         "temporary files; under 10% it gets tight."),
                GUIDE_BUSY, "cleanup",
                ("Ile wolnego miejsca powinien mieć dysk C:?", "How much free space should drive C: have?"))
    if "hot" in reasons:
        add("hot", _t(lang, "Przewiew przy dysku", "Airflow around the drive"),
            _t(lang, "Dysk jest gorący. Sprawdź, czy coś go nie zasłania i czy wentylatory obudowy działają; "
                     "dysk NVMe pod kartą graficzną lubi radiator.",
               "The drive is hot. Check nothing blocks it and the case fans run; an NVMe drive under "
                     "the graphics card likes a heatsink."))
    if (reasons & DATA_REASONS) and ssd:
        tool = maker_tool(d.get("name") or "")
        if tool:
            add("firmware", _t(lang, f"Firmware: {tool}", f"Firmware: {tool}"),
                _t(lang, f"Producent wydaje poprawki oprogramowania dysku. Sprawdź je w programie {tool} "
                         "(PC Workman niczego nie pobiera sam). Najpierw kopia zapasowa.",
                   f"The maker ships fixes for the drive's firmware. Check them in {tool} (PC Workman "
                         "downloads nothing itself). Back up first."))
    if is_hdd(d) and sysl in letters:
        add("ssd", _t(lang, "System na SSD", "Move the system to an SSD"),
            _t(lang, "Windows startuje z dysku talerzowego. Przeniesienie systemu na SSD to największa "
                     "pojedyncza różnica w szybkości, jaką da się kupić.",
               "Windows starts from a spinning disk. Moving the system to an SSD is the biggest single "
                     "speed difference money can buy."),
            None, "guide_disk")
    no_counts = all(d.get(k) is None for k in ("realloc", "pending", "uncorrectable"))
    if kind(d) in ("ssd", "hdd", "disk") and no_counts and not _is_admin() and d.get("num") is not None:
        add("admin", _t(lang, "Pełny SMART: uruchom jako administrator", "Full SMART: run as administrator"),
            _t(lang, "Sektory realokowane i oczekujące dysku SATA Windows pokazuje tylko administratorowi. "
                     "Bez tego widać tylko ogólny stan.",
               "Windows shows a SATA drive's reallocated and pending sectors to an administrator only. "
                     "Without it there is only the overall state."),
            None, "admin")
    if d.get("num") is not None and kind(d) != "usb":
        add("optimize", _t(lang, "Optymalizacja w Windows", "Windows' optimisation"),
            _t(lang, "SSD: Windows raz w tygodniu wysyła TRIM, defragmentacja nie jest potrzebna. "
                     "HDD: defragmentacja raz w miesiącu wystarczy. Sprawdź, czy harmonogram jest włączony.",
               "SSD: Windows sends TRIM once a week, no defragmenting needed. HDD: defragmenting once a "
                     "month is enough. Check that the schedule is on."),
            None, "optimize")
    return out


def biggest(letter: str, n: int = 4) -> list:
    """[(name, bytes)] of the biggest folders on this letter, from the last
    disk space analysis (Cleanup); [] when there is none for it."""
    try:
        from core import disk_usage as du
        r = du.last()
        if not r or not str(r.get("root") or "").upper().startswith(letter.upper()[:2]):
            return []
        return [(name, size) for name, size, _k in du.top_summary(r, n)]
    except Exception:
        return []


# ── the read map (every drive, read only) ────────────────────────────────────
# A map of READ behaviour per region of the drive's logical address space,
# measured by our own read-only scan. On a hard disk a region is a stretch of
# platter; on an SSD it is a range of logical addresses, not physical cells
# (the controller maps those as it likes), so a slow region there means "data
# here reads slowly now" (old data, a busy or hot drive), not "a worn place".
GRADES = ("good", "ok", "avg", "slow", "error")     # shown: fast, fine, slow, very slow, read problem
BAD = ("avg", "slow", "error")
CODE = {"todo": "-", "good": "g", "ok": "o", "avg": "a", "slow": "s", "error": "e"}
FROM_CODE = {v: k for k, v in CODE.items()}
BLOCK = 128 * 1024                         # one read, as Victoria counts it
# ms for one 128 KiB read: fast <= a, fine <= b, slow <= c, very slow above.
# A hard disk: seek plus rotation, 5-15 ms healthy (Victoria-style bands).
# An SSD: a healthy 128 KiB read takes well under a millisecond (500 MB/s SATA
# is 0.26 ms of transfer, NVMe less); old data on a drive with aggressive read
# retries fell to about 30 MB/s (Samsung 840 EVO, 2014), 4 ms a block: slow.
LIMITS = {"nvme": (1.0, 3.0, 10.0), "ssd": (1.5, 4.0, 12.0), "hdd": (20.0, 50.0, 150.0)}
LIMITS_MS = LIMITS["hdd"]
TILES = 1200
MAP_COLS, MAP_ROWS = 50, 24                # TILES = MAP_COLS * MAP_ROWS
SAMPLE_BLOCKS = 9                          # quick: 9 reads, about 1 MB a region; the first pays the seek
PER_REGION_S = {"nvme": 0.004, "ssd": 0.008, "hdd": 0.035}
FULL_MB_S = {"nvme": 900.0, "ssd": 380.0, "hdd": 120.0}
HDD_MB_S = FULL_MB_S["hdd"]


def scan_kind(d: dict) -> str:
    """Which thresholds a drive gets: nvme, ssd, or hdd (also when Windows does
    not say: the lenient bands never call a healthy unknown drive slow)."""
    if kind(d) == "nvme":
        return "nvme"
    return "ssd" if is_ssd(d) else "hdd"


def grade(ms: float, ok: bool = True, limits=LIMITS_MS) -> str:
    if not ok:
        return "error"
    a, b, c = limits
    return "good" if ms <= a else "ok" if ms <= b else "avg" if ms <= c else "slow"


def worst(gs) -> str:
    rank = {g: i for i, g in enumerate(GRADES)}
    gs = [g for g in gs if g in rank]
    return max(gs, key=lambda g: rank[g]) if gs else "good"


def region_ms(times) -> float | None:
    """The time a region is graded by: the second slowest read. One stray
    hiccup (Windows touching the disk at that moment) does not colour a
    region; two slow reads do."""
    t = sorted(times)
    if not t:
        return None
    return t[-2] if len(t) >= 2 else t[-1]


def estimate_s(size_bytes: int, mode: str, kind_: str = "hdd") -> float:
    if mode == "quick":
        return TILES * PER_REGION_S.get(kind_, PER_REGION_S["hdd"]) + 3
    return size_bytes / (FULL_MB_S.get(kind_, HDD_MB_S) * 1e6)


def span_of(size: int, tiles: int, i: int):
    """Region i of a drive of `size` bytes cut into `tiles`: (first byte, end)."""
    step = (int(size) // tiles) // BLOCK * BLOCK
    a = i * step
    b = int(size) // BLOCK * BLOCK if i == tiles - 1 else a + step
    return a, max(a, b)


def mb_s(ms) -> float | None:
    """The read speed of one block in MB/s."""
    return None if not ms else BLOCK / 1e6 / (ms / 1000.0)


class _Device:
    """Reads a disk (or, in tests, a file) without the cache, read access only."""

    GENERIC_READ = 0x80000000
    FILE_SHARE_RW = 0x1 | 0x2
    OPEN_EXISTING = 3
    NO_BUFFERING = 0x20000000

    def __init__(self, path: str):
        import ctypes
        from ctypes import wintypes as w
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateFileW.restype = w.HANDLE
        k.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
        k.ReadFile.argtypes = [w.HANDLE, w.LPVOID, w.DWORD, ctypes.POINTER(w.DWORD), w.LPVOID]
        k.SetFilePointerEx.argtypes = [w.HANDLE, ctypes.c_longlong, ctypes.POINTER(ctypes.c_longlong), w.DWORD]
        k.VirtualAlloc.restype = w.LPVOID
        k.VirtualAlloc.argtypes = [w.LPVOID, ctypes.c_size_t, w.DWORD, w.DWORD]
        k.VirtualFree.argtypes = [w.LPVOID, ctypes.c_size_t, w.DWORD]
        k.CloseHandle.argtypes = [w.HANDLE]
        self.k, self.ct, self.w = k, ctypes, w
        self.h = k.CreateFileW(path, self.GENERIC_READ, self.FILE_SHARE_RW, None, self.OPEN_EXISTING,
                               self.NO_BUFFERING, None)
        if not self.h or self.h == w.HANDLE(-1).value:
            raise OSError(ctypes.get_last_error(), "open")
        self.buf = k.VirtualAlloc(None, BLOCK, 0x3000, 0x04)      # page-aligned, as NO_BUFFERING needs

    def read(self, offset: int, size: int = BLOCK):
        """(ms, ok) for one read at offset."""
        ct, w = self.ct, self.w
        got = w.DWORD(0)
        t0 = time.perf_counter()
        ok = bool(self.k.SetFilePointerEx(self.h, ct.c_longlong(offset), None, 0)) and \
            bool(self.k.ReadFile(self.h, self.buf, min(size, BLOCK), ct.byref(got), None))
        ms = (time.perf_counter() - t0) * 1000.0
        return ms, ok and got.value > 0

    def length(self) -> int:
        """The exact size in bytes (IOCTL_DISK_GET_LENGTH_INFO, a read-only
        query); for a plain file, its size. 0 when unknown."""
        ct, w = self.ct, self.w
        out = ct.c_longlong(0)
        got = w.DWORD(0)
        try:
            self.k.DeviceIoControl.argtypes = [w.HANDLE, w.DWORD, w.LPVOID, w.DWORD, w.LPVOID, w.DWORD,
                                               ct.POINTER(w.DWORD), w.LPVOID]
            if self.k.DeviceIoControl(self.h, 0x7405C, None, 0, ct.byref(out), 8, ct.byref(got), None):
                return int(out.value)
            size = ct.c_longlong(0)
            self.k.GetFileSizeEx.argtypes = [w.HANDLE, ct.POINTER(ct.c_longlong)]
            if self.k.GetFileSizeEx(self.h, ct.byref(size)):
                return int(size.value)
        except Exception:
            pass
        return 0

    def close(self):
        try:
            self.k.VirtualFree(self.buf, 0, 0x8000)
            self.k.CloseHandle(self.h)
        except Exception:
            pass


class ScanJob:
    """One read scan. start() runs it in a thread (run_here() in this one); the
    page reads .grades, .ms, .done_tiles, .eta(); cancel() stops it after the
    current read.

    mode "quick": a sample of 9 reads (about 1 MB) from each region; the first
    read pays the seek and is not counted. A bad spot between samples can be
    missed, and the page says so.
    mode "full": every block of the drive, in order. Hours on a big disk."""

    def __init__(self, num, size_bytes: int, mode: str = "quick", tiles: int = TILES, path: str | None = None,
                 opener=None, name: str = "", kind_: str = "hdd", key: str = "", stop=None):
        self.num, self.size, self.mode = num, int(size_bytes), mode
        self.tiles = max(1, int(tiles))
        self.path = path or f"\\\\.\\PhysicalDrive{num}"
        self.opener = opener or _Device
        self.name = name
        self.kind = kind_ if kind_ in LIMITS else "hdd"
        self.limits = LIMITS[self.kind]
        self.key = key
        self.grades = ["todo"] * self.tiles
        self.ms = [None] * self.tiles           # the graded time of each region
        self.mx = [None] * self.tiles           # its slowest read
        self.counts = {g: 0 for g in GRADES}
        self.done_tiles = 0
        self.done_bytes = 0                     # where the scan is, inside the current tile too
        self.started = 0.0
        self.finished = 0.0
        self.error = ""
        self.stopped = False
        self._cancel = threading.Event()
        self._stop = stop                       # the Health Center's Stop button, when it runs us
        self.thread = None
        self.saved = None

    @property
    def running(self) -> bool:
        return self.thread is not None and self.thread.is_alive()

    def start(self) -> "ScanJob":
        self.started = time.time()
        self.thread = threading.Thread(target=self._run, daemon=True, name="disk-surface-scan")
        self.thread.start()
        return self

    def run_here(self) -> "ScanJob":
        self.started = time.time()
        self._run()
        return self

    def cancel(self) -> None:
        self._cancel.set()

    def _cancelled(self) -> bool:
        if self._stop is not None and self._stop.is_set():
            self._cancel.set()
        return self._cancel.is_set()

    def fraction(self) -> float:
        by_tiles = self.done_tiles / float(self.tiles)
        if self.mode == "full" and self.size > 0:     # a full tile of a big disk takes seconds
            return max(by_tiles, min(1.0, self.done_bytes / float(self.size)))
        return by_tiles

    def eta(self) -> float | None:
        f = self.fraction()
        if f <= 0 or not self.started:
            return None
        return (time.time() - self.started) * (1 - f) / f

    def span(self, i: int):
        """Region i: (first byte, end byte)."""
        return span_of(self.size, self.tiles, i)

    _span = span

    def _run(self):
        try:
            dev = self.opener(self.path)
        except Exception as ex:
            self.error = "admin" if getattr(ex, "errno", None) == 5 else "open_failed"
            self.finished = time.time()         # nothing was read: nothing for the activity log
            return
        try:
            exact = dev.length() if hasattr(dev, "length") else 0
            if exact > 0:
                self.size = exact               # the real end: never a read past it
            for i in range(self.tiles):
                if self._cancelled():
                    self.stopped = True
                    break
                a, b = self.span(i)
                times, bad = [], False
                if b - a < BLOCK:               # too small to read a block: no verdict
                    g = "todo"
                else:
                    if self.mode == "quick":
                        mid = a + ((b - a) // 2) // BLOCK * BLOCK
                        offs = [o for o in (mid + k * BLOCK for k in range(SAMPLE_BLOCKS)) if o + BLOCK <= b]
                        first = True
                    else:
                        offs = range(a, b, BLOCK)
                        first = i == 0
                    for o in offs:
                        if self._cancelled():
                            break
                        ms, ok = dev.read(o)
                        self.done_bytes = o + BLOCK
                        if first and ok:            # the seek, not the surface
                            first = False
                            continue
                        first = False
                        self.counts[grade(ms, ok, self.limits)] += 1
                        if not ok:                  # a bad spot: do not hammer it, go on
                            bad = True
                            break
                        times.append(ms)
                    if bad:
                        g = "error"
                    elif times:
                        self.ms[i] = round(region_ms(times), 3)
                        self.mx[i] = round(max(times), 3)
                        g = grade(self.ms[i], True, self.limits)
                    else:
                        g = "good" if not self._cancel.is_set() else "todo"
                if self._cancel.is_set() and not times and not bad:
                    self.stopped = True
                    break
                self.grades[i] = g
                self.done_tiles = i + 1
        finally:
            dev.close()
            self.finished = time.time()
            self._story()
            if self.key and self.done_tiles:
                self.saved = remember(self)

    def summary(self) -> dict:
        tiles = {g: self.grades.count(g) for g in GRADES}
        return {"tiles": tiles, "reads": dict(self.counts), "done": self.done_tiles, "of": self.tiles,
                "stopped": self.stopped, "error": self.error, "mode": self.mode, "kind": self.kind,
                "seconds": round((self.finished or time.time()) - self.started, 1)}

    def _story(self):
        try:
            from core import activity_log
            s = self.summary()
            activity_log.event("disk_center", self.name or f"Disk {self.num}",
                               "scan_stopped" if self.stopped else "scanned", why=self.mode,
                               errors=s["tiles"]["error"], slow=s["tiles"]["slow"], done=s["done"], of=s["of"])
        except Exception:
            pass


def verdict(tiles: dict, done: int) -> str:
    """One word for the summary line: errors, very_slow, slow, good, none."""
    if not done:
        return "none"
    if tiles.get("error"):
        return "errors"
    if tiles.get("slow", 0) > max(2, done * 0.01):
        return "very_slow"
    if tiles.get("avg", 0) + tiles.get("slow", 0) > max(5, done * 0.05):
        return "slow"
    return "good"


# ── the last scans, per drive ────────────────────────────────────────────────
def drive_key(d: dict) -> str:
    """Who a drive is between runs (its number can change when a USB disk comes
    and goes): its name and size."""
    return f"{d.get('name') or ''}|{d.get('size_gb') or ''}".strip()


def _scans_path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "disk_scans.json")


def history() -> dict:
    try:
        from utils.prefs_io import load_json
        h = load_json(_scans_path(), {})
        return h if isinstance(h, dict) else {}
    except Exception:
        return {}


def record(job: "ScanJob") -> dict:
    """What is kept of a scan: no names of files, nothing but timings."""
    return {"ts": round(job.finished or time.time()), "mode": job.mode, "kind": job.kind, "of": job.tiles,
            "done": job.done_tiles, "stopped": job.stopped, "size": job.size,
            "grades": "".join(CODE.get(g, "-") for g in job.grades),
            "ms": [None if x is None else round(x, 2) for x in job.ms],
            "tiles": job.summary()["tiles"]}


def remember(job: "ScanJob") -> dict | None:
    """The newest scan becomes "last", the one before "prev" (for Compare)."""
    rec = record(job)
    try:
        from utils.prefs_io import edit_json

        def put(h):
            h = h if isinstance(h, dict) else {}
            old = h.get(job.key) or {}
            h[job.key] = {"last": rec, "prev": old.get("last")}
            return h
        edit_json(_scans_path(), put, {})
        return rec
    except Exception:
        return None


def last_scans(d: dict) -> tuple:
    """(last, prev) for this drive; either can be None."""
    e = history().get(drive_key(d)) or {}
    return e.get("last"), e.get("prev")


def grades_of(rec: dict | None, n: int = TILES) -> list:
    if not rec or rec.get("of") != n:
        return ["todo"] * n
    g = [FROM_CODE.get(c, "todo") for c in str(rec.get("grades") or "")]
    return (g + ["todo"] * n)[:n]


def compare(last: dict | None, prev: dict | None) -> dict | None:
    """Region by region: what got worse, what better, new read problems. None
    when the two cannot be compared (another size or map). Moving between
    fast and fine is the drive's normal jitter, not a change: only a region
    that became slow, very slow or unreadable is worse, and only one that
    stopped being so is better."""
    if not last or not prev or last.get("of") != prev.get("of") or last.get("size") != prev.get("size"):
        return None
    rank = {g: i for i, g in enumerate(GRADES)}
    a, b = grades_of(prev, prev["of"]), grades_of(last, last["of"])
    worse, better, new_err = [], [], 0
    for i, (x, y) in enumerate(zip(a, b)):
        if x == "todo" or y == "todo":
            continue
        if rank[y] > rank[x] and y in BAD:
            worse.append(i)
            new_err += y == "error"
        elif rank[y] < rank[x] and x in BAD:
            better.append(i)
    return {"worse": worse, "better": better, "new_errors": new_err, "since": prev.get("ts")}


_JOB = {"job": None}


def current() -> ScanJob | None:
    return _JOB["job"]


def job_for(d: dict, mode: str = "quick", **kw) -> ScanJob:
    size = int(d.get("size_bytes") or (d.get("size_gb") or 0) * 1e9)
    kw.setdefault("kind_", scan_kind(d))
    kw.setdefault("key", drive_key(d))
    return ScanJob(d.get("num"), size, mode, name=d.get("name") or "", **kw)


def start_scan(d: dict, mode: str = "quick", **kw) -> ScanJob | None:
    """Any physical drive, one at a time; None when this one cannot be scanned."""
    if not can_scan(d) or (_JOB["job"] is not None and _JOB["job"].running):
        return None
    job = job_for(d, mode, **kw)
    _JOB["job"] = job
    return job.start()


def can_scan(d: dict) -> bool:
    """A physical drive Windows numbers: a hard disk, an SSD, NVMe, USB."""
    return d.get("num") is not None


def media_known(d: dict) -> bool:
    return str(d.get("media") or "").lower() in ("hdd", "ssd")


def scan_all_quick(stop=None, drives=None, opener=None) -> dict:
    """The Health Center's optional step: a quick scan of every drive, one
    after another, in this thread. Needs administrator rights (Windows opens a
    drive for reading only to an administrator)."""
    if _JOB["job"] is not None and _JOB["job"].running:
        return {"state": "busy", "drives": []}
    if opener is None and not _is_admin():
        return {"state": "admin", "drives": []}
    L = layout() if drives is None else drives
    out = []
    for d in L:
        if not can_scan(d) or (stop is not None and stop.is_set()):
            continue
        kw = {"stop": stop}
        if opener is not None:
            kw["opener"] = opener
        j = job_for(d, "quick", **kw).run_here()
        s = j.summary()
        out.append({"name": d.get("name") or "", "kind": j.kind, "done": s["done"], "of": s["of"],
                    "tiles": s["tiles"], "error": j.error, "verdict": verdict(s["tiles"], s["done"])})
    worst_v = [x["verdict"] for x in out]
    state = "bad" if "errors" in worst_v else "warn" if ("very_slow" in worst_v or "slow" in worst_v) else "ok"
    if out and all(x["error"] for x in out):
        state = "admin" if all(x["error"] == "admin" for x in out) else "skipped"
    return {"state": state if out else "skipped", "drives": out}
