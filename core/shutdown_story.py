"""
core/shutdown_story.py - why did the PC turn off (2026-12-12)
=============================================================
Windows writes down every start that had no clean shutdown before it, but in
three separate events full of codes. This module puts them next to what PC
Workman recorded in the last minutes and what changed on the PC in the week
before, and says it in one sentence, with how sure that sentence is.

    stories(days)      every sudden shutdown, newest first
    cut_while_closing() how many of them were only a power strip switched off early
    last_normal()      who asked for the last ordinary shutdown or restart
    tell(story, lang)  {"head", "sure", "facts", "changes", "todo"} in words
    pattern(stories)   what most of them have in common
    fresh(now)         the one this Windows start follows, not told yet

Facts and the conclusion stay apart. From the event log (a fact):
    Kernel-Power 41    BugcheckCode (a blue screen), PowerButtonTimestamp,
                       SleepInProgress, WHEABootErrorCount
    EventLog 6008      the last time Windows noted that it was alive. Windows
                       notes it rarely, so it can be half an hour early; PC
                       Workman's own last minute is exact
    WHEA-Logger        a hardware error found by the mainboard at the start
SleepInProgress is not described by Microsoft. Its values match the kernel's
SYSTEM_POWER_STATE (2-5 asleep or hibernating, 6 shutting down), so what is
built on it is always said as "most likely".

Reading the log changes nothing and nothing is sent anywhere.
"""
from __future__ import annotations

import re
import struct
import threading
import time
from datetime import datetime, timezone

WEEK = 7 * 86400
HOT_CPU, HOT_GPU, BUSY_GPU, BUSY_CPU = 95, 90, 60, 70
TTL_S = 600
_CACHE = {"t": 0.0, "days": 0, "events": None}
_LOCK = threading.Lock()

# ── the Windows log ───────────────────────────────────────────────────────────
_QUERY = ("*[System[(((Provider[@Name='Microsoft-Windows-Kernel-Power']) and EventID=41) or EventID=6008 or "
          "EventID=1074 or ((Provider[@Name='Microsoft-Windows-WER-SystemErrorReporting']) and EventID=1001) or "
          "((Provider[@Name='Microsoft-Windows-WHEA-Logger']) and (Level=1 or Level=2)) or "
          "((Provider[@Name='Microsoft-Windows-WindowsUpdateClient']) and EventID=19)) and "
          "TimeCreated[timediff(@SystemTime) <= {ms}]]]")
_RX = {"id": re.compile(r"<EventID[^>]*>(\d+)</EventID>"), "prov": re.compile(r"<Provider Name=['\"]([^'\"]+)"),
       "time": re.compile(r"<TimeCreated SystemTime=['\"]([^'\"]+)"),
       "named": re.compile(r"<Data Name=['\"](\w+)['\"]>([^<]*)</Data>"),
       "plain": re.compile(r"<Data>([^<]*)</Data>"), "bin": re.compile(r"<Binary>([0-9A-Fa-f]+)</Binary>")}


def parse(xml: str) -> dict | None:
    from core.power_timeline import _iso
    i, p, t = (_RX[k].search(xml or "") for k in ("id", "prov", "time"))
    ts = _iso(t.group(1)) if t else None
    if not (i and p) or ts is None:
        return None
    b = _RX["bin"].search(xml)
    return {"id": int(i.group(1)), "prov": p.group(1).replace("Microsoft-Windows-", ""), "ts": ts,
            "data": dict(_RX["named"].findall(xml)), "plain": _RX["plain"].findall(xml),
            "bin": b.group(1) if b else ""}


def _read(days: int):
    """None when the log cannot be read: that is not "no shutdowns"."""
    try:
        import win32evtlog
        q = win32evtlog.EvtQuery("System", win32evtlog.EvtQueryChannelPath, _QUERY.format(ms=int(days * 86400000)))
        out = []
        while True:
            batch = win32evtlog.EvtNext(q, 100)
            if not batch:
                return out
            out += [e for e in (parse(win32evtlog.EvtRender(x, win32evtlog.EvtRenderEventXml)) for x in batch) if e]
    except Exception:
        return None


def _events(days: int):
    with _LOCK:
        if _CACHE["events"] is None or _CACHE["days"] < days or time.time() - _CACHE["t"] > TTL_S:
            _CACHE.update(events=_read(days), t=time.time(), days=days)
        return _CACHE["events"]


def _int(v) -> int:
    try:
        return int(str(v), 0)
    except (TypeError, ValueError):
        return 0


def _last_alive(ev: dict) -> float | None:
    """6008 carries the time twice: as text in the PC's own format and as a
    SYSTEMTIME in local time. The text differs per language, this one not."""
    try:
        y, mo, _dow, d, h, mi, s, _ms = struct.unpack("<8H", bytes.fromhex(ev["bin"])[:16])
        return datetime(y, mo, d, h, mi, s).timestamp()
    except Exception:
        return None


def _filetime(v) -> float | None:
    n = _int(v)
    return n / 1e7 - 11644473600 if n > 116444736000000000 else None


# ── what PC Workman knows ─────────────────────────────────────────────────────
def _minutes(a: float, b: float) -> list:
    """[(ts, cpu, gpu, ram, cpu temp, gpu temp)] recorded in that time."""
    try:
        from hck_stats_engine.db_manager import db_manager
        return db_manager.get_connection().execute(
            "SELECT timestamp, cpu_avg, gpu_avg, ram_avg, cpu_temp, gpu_temp FROM minute_stats "
            "WHERE timestamp BETWEEN ? AND ? ORDER BY timestamp", (a, b)).fetchall()
    except Exception:
        return []


# daily virus definitions, the monthly malware tool and Store apps: always
# there, never the answer
_NOISE = re.compile(r"KB2267602|KB890830|5007651|^9[A-Z0-9]{11}-")


def _changes(events: list, until: float) -> list:
    """What changed in the 7 days before: [(ts, text_pl, text_en)], newest first."""
    out, since = [], until - WEEK
    for e in events:
        if e["id"] == 19 and "WindowsUpdateClient" in e["prov"] and since <= e["ts"] <= until:
            title = e["data"].get("updateTitle", "").strip()
            if title and not _NOISE.search(title):
                out.append((e["ts"], title, title))
    try:
        from core.system_changes import describe, history
        for c in history():
            if c["what"] != "windows" and since <= c["ts"] <= until:      # Windows itself: in the list above
                a = (c["what"], c["before"], c["after"])
                out.append((c["ts"], describe(*a, lang="pl"), describe(*a, lang="en")))
    except Exception:
        pass
    fresh_ones = sorted((n, ts) for ts, n in _installed() if since <= ts <= until)
    for i, (name, ts) in enumerate(fresh_ones):
        # "Game", "Game - Map Pack", "Game - Editor": one line is enough
        if not any(name.lower().startswith(o.lower() + " ") for o, _ in fresh_ones[:i]):
            out.append((ts, f"Zainstalowano: {name}", f"Installed: {name}"))
    try:
        from core.gpt_actions import history as ours
        for h in ours():
            ts = float(h.get("ts") or 0)
            if since <= ts <= until:
                out.append((ts, f"PC Workman: {h.get('label')}", f"PC Workman: {h.get('label')}"))
    except Exception:
        pass
    seen, uniq = set(), []
    for c in sorted(out, reverse=True):
        if c[1] not in seen:
            seen.add(c[1])
            uniq.append(c)
    return uniq


def _installed() -> list:
    """[(midday of the install date, name)]: Windows keeps the day only."""
    out = []
    try:
        import winreg
        key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
        for root, path, view in ((winreg.HKEY_LOCAL_MACHINE, key, winreg.KEY_WOW64_64KEY),
                                 (winreg.HKEY_LOCAL_MACHINE, key, winreg.KEY_WOW64_32KEY),
                                 (winreg.HKEY_CURRENT_USER, key, 0)):
            try:
                with winreg.OpenKey(root, path, 0, winreg.KEY_READ | view) as k:
                    for i in range(winreg.QueryInfoKey(k)[0]):
                        try:
                            with winreg.OpenKey(k, winreg.EnumKey(k, i)) as s:
                                name = str(winreg.QueryValueEx(s, "DisplayName")[0]).strip()
                                day = str(winreg.QueryValueEx(s, "InstallDate")[0])
                                try:
                                    if winreg.QueryValueEx(s, "SystemComponent")[0]:
                                        continue
                                except OSError:
                                    pass
                            out.append((datetime.strptime(day, "%Y%m%d").timestamp() + 43200, name))
                        except (OSError, ValueError):
                            continue
            except OSError:
                continue
    except Exception:
        pass
    return out


# ── putting it together ───────────────────────────────────────────────────────
def build(events: list, minutes=_minutes, changes=_changes) -> list:
    """Events -> stories, newest first. One per start that followed no clean
    shutdown."""
    ev = sorted(events or [], key=lambda e: e["ts"])
    starts = [e for e in ev if e["id"] == 41]
    # a start can lack the 41 (a damaged log): 6008 alone still counts
    starts += [e for e in ev if e["id"] == 6008 and not any(abs(s["ts"] - e["ts"]) < 900 for s in starts)]
    out = []
    for s in sorted(starts, key=lambda e: e["ts"], reverse=True):
        boot, d = s["ts"], s["data"]
        near = [e for e in ev if -120 <= e["ts"] - boot <= 900]
        alive = next((a for a in (_last_alive(e) for e in near if e["id"] == 6008) if a and a < boot), None)
        code = _int(d.get("BugcheckCode"))
        if not code:
            report = next((e for e in near if e["id"] == 1001), None)
            m = re.search(r"0x([0-9a-fA-F]+)", " ".join(list(report["data"].values()) + report["plain"])) if report else None
            code = int(m.group(1), 16) if m else 0
        button = _filetime(d.get("PowerButtonTimestamp"))
        if button and not (boot - 2 * 86400 < button < boot):
            button = None                                    # the press that started it, or an old one
        rows = [r for r in minutes((alive or boot) - 900, boot - 5)] if alive or boot else []
        # minutes recorded after the start belong to the new session
        signs = [x for x in (alive, button, rows[-1][0] + 60 if rows else None) if x]
        last = min(max(signs), boot) if signs else None
        tail = [r for r in rows if last and r[0] >= last - 360][-5:]
        before = None
        if tail:
            def _avg(i):
                v = [r[i] for r in tail if r[i] is not None and r[i] > 0]
                return sum(v) / len(v) if v else None

            def _top(i):
                v = [r[i] for r in tail if r[i] is not None and r[i] > 0]
                return max(v) if v else None
            before = {"cpu": _avg(1), "gpu": _avg(2), "ram": _avg(3), "cpu_temp": _top(4), "gpu_temp": _top(5)}
        going = _int(d.get("SleepInProgress"))
        story = {"boot": boot, "last": last, "exact": bool(rows), "code": code, "button": button,
                 "going": going, "before": before,
                 "whea": _int(d.get("WHEABootErrorCount")) > 0 or any("WHEA" in e["prov"] for e in near),
                 "changes": changes(ev, last or boot)}
        story["kind"] = _kind(story, d)
        out.append(story)
    return out


def _kind(s: dict, d: dict) -> str:
    b = s["before"] or {}
    if s["code"]:
        return "bluescreen"
    if s["whea"]:
        return "hardware"
    if s["going"] == 6:
        return "closing"
    if 2 <= s["going"] <= 5 or str(d.get("ConnectedStandbyInProgress", "")).lower() == "true":
        return "asleep"
    if s["button"]:
        return "button"
    if (b.get("cpu_temp") or 0) >= HOT_CPU or (b.get("gpu_temp") or 0) >= HOT_GPU:
        return "heat"
    if (b.get("gpu") or 0) >= BUSY_GPU or (b.get("cpu") or 0) >= BUSY_CPU:
        return "load"
    return "quiet" if b else "unknown"


def stories(days: int = 60):
    """None when the Windows log cannot be read."""
    ev = _events(days)
    # the cached log may reach further back than this question
    since = time.time() - days * 86400
    return None if ev is None else [s for s in build(ev) if s["boot"] >= since]


def cut_while_closing(days: int = 30) -> int | None:
    """How many of them happened while Windows was already shutting down: the
    power strip, not a fault, so the health score leaves them out."""
    return None if _events(days) is None else len(closing_times(days))


def closing_times(days: int = 30) -> list:
    """The starts after those: which events to leave out, not only how many."""
    since = time.time() - days * 86400
    return [s["boot"] for s in build(_events(days) or [], changes=lambda e, t: [])
            if s["kind"] == "closing" and s["boot"] >= since]


_UPDATERS = {"trustedinstaller.exe", "mousocoreworker.exe", "usoclient.exe", "wuauclt.exe", "musnotification.exe",
             "musnotificationux.exe", "updateorchestrator.exe"}
_BY_HAND = {"winlogon.exe", "startmenuexperiencehost.exe", "explorer.exe", "runtimebroker.exe", "logonui.exe",
            "shutdown.exe", "shellexperiencehost.exe"}


def last_normal(events: list | None = None) -> dict | None:
    """{"ts", "by": "update" | "user" | "app", "name"}: the last shutdown or
    restart somebody asked for (User32 1074)."""
    ev = _events(60) if events is None else events
    e = max((x for x in ev or [] if x["id"] == 1074), key=lambda x: x["ts"], default=None)
    if e is None:
        return None
    name = re.sub(r"\s*\([^()]*\)\s*$", "", e["data"].get("param1", "")).rsplit("\\", 1)[-1]   # "(THIS-PC)" goes
    low, reason = name.lower(), _int(e["data"].get("param4")) & 0x00FF00FF
    if low in _UPDATERS or reason in (0x00020003, 0x00020010, 0x00020011, 0x00020012):
        by = "update"                                    # operating system: upgrade, service pack, hotfix
    else:
        by = "user" if low in _BY_HAND else "app"
    return {"ts": e["ts"], "by": by, "name": name}


# ── in words ──────────────────────────────────────────────────────────────────
# code: (name, what it usually is, pl, en)
_CODES = {
    0x0A: ("IRQL_NOT_LESS_OR_EQUAL", "driver"), 0x1A: ("MEMORY_MANAGEMENT", "memory"),
    0x1E: ("KMODE_EXCEPTION_NOT_HANDLED", "driver"), 0x24: ("NTFS_FILE_SYSTEM", "disk"),
    0x3B: ("SYSTEM_SERVICE_EXCEPTION", "driver"), 0x50: ("PAGE_FAULT_IN_NONPAGED_AREA", "memory"),
    0x7A: ("KERNEL_DATA_INPAGE_ERROR", "disk"), 0x7B: ("INACCESSIBLE_BOOT_DEVICE", "disk"),
    0x7E: ("SYSTEM_THREAD_EXCEPTION_NOT_HANDLED", "driver"), 0x9F: ("DRIVER_POWER_STATE_FAILURE", "sleep"),
    0xA0: ("INTERNAL_POWER_ERROR", "sleep"), 0xC2: ("BAD_POOL_CALLER", "driver"),
    0xC5: ("DRIVER_CORRUPTED_EXPOOL", "driver"), 0xD1: ("DRIVER_IRQL_NOT_LESS_OR_EQUAL", "driver"),
    0xEF: ("CRITICAL_PROCESS_DIED", "system"), 0xF4: ("CRITICAL_OBJECT_TERMINATION", "disk"),
    0x101: ("CLOCK_WATCHDOG_TIMEOUT", "cpu"), 0x113: ("VIDEO_DXGKRNL_FATAL_ERROR", "gpu"),
    0x116: ("VIDEO_TDR_FAILURE", "gpu"), 0x117: ("VIDEO_TDR_TIMEOUT_DETECTED", "gpu"),
    0x119: ("VIDEO_SCHEDULER_INTERNAL_ERROR", "gpu"), 0x124: ("WHEA_UNCORRECTABLE_ERROR", "cpu"),
    0x133: ("DPC_WATCHDOG_VIOLATION", "driver"), 0x139: ("KERNEL_SECURITY_CHECK_FAILURE", "driver"),
    0x154: ("UNEXPECTED_STORE_EXCEPTION", "disk"), 0x1CA: ("SYNTHETIC_WATCHDOG_TIMEOUT", "cpu"),
}
_AREA = {
    "driver": ("najczęściej sterownik", "usually a driver",
               "Zaktualizuj sterowniki, zaczynając od karty graficznej. Jeśli pojawiło się po aktualizacji, cofnij ją.",
               "Update the drivers, graphics first. If it began after an update, roll that one back."),
    "memory": ("najczęściej pamięć RAM albo sterownik", "usually the RAM or a driver",
               "Wyłącz XMP/EXPO w BIOS-ie i sprawdź pamięć testem na stronie Benchmark.",
               "Turn XMP/EXPO off in the BIOS and run the memory test on the Benchmark page."),
    "disk": ("najczęściej dysk albo jego kabel", "usually the drive or its cable",
             "Zrób kopię ważnych plików, potem sprawdź stan dysku.",
             "Back up what matters, then check the drive's health."),
    "sleep": ("sterownik, który nie obudził się z uśpienia", "a driver that did not wake from sleep",
              "Zaktualizuj sterowniki sieci i karty graficznej. Na próbę nie usypiaj komputera przez kilka dni.",
              "Update the network and graphics drivers. As a trial, do not let the PC sleep for a few days."),
    "cpu": ("procesor, napięcia albo przegrzanie", "the processor, voltages or heat",
            "Wyłącz podkręcanie i XMP/EXPO, sprawdź temperatury pod obciążeniem.",
            "Turn off overclocking and XMP/EXPO, then check the temperatures under load."),
    "gpu": ("karta graficzna albo jej sterownik", "the graphics card or its driver",
            "Zainstaluj sterownik karty od nowa. Jeśli karta jest podkręcona, wróć do ustawień fabrycznych.",
            "Reinstall the graphics driver. If the card is overclocked, go back to stock."),
    "system": ("uszkodzone pliki Windows albo dysk", "damaged Windows files or the drive",
               "Sprawdź pliki systemowe poleceniem sfc /scannow, potem stan dysku.",
               "Check the system files with sfc /scannow, then the drive's health."),
}


def code_name(code: int) -> str:
    return _CODES.get(code, ("", ""))[0] or f"0x{code:X}"


def _when(ts: float, lang: str) -> str:
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y, %H:%M" if lang != "en" else "%Y-%m-%d, %H:%M")


def tell(s: dict, lang: str = "pl") -> dict:
    """One story in words. sure: "known" (Windows says so), "likely", "open"."""
    en = lang == "en"
    t = lambda pl, e: e if en else pl  # noqa: E731
    k, area = s["kind"], _AREA[_CODES.get(s["code"], ("", "driver"))[1]]
    head, sure, todo = {
        "bluescreen": (t(f"Niebieski ekran: {area[0]}", f"A blue screen: {area[1]}"), "known", t(area[2], area[3])),
        "hardware": (t("Płyta główna zgłosiła błąd sprzętu", "The mainboard reported a hardware error"), "known",
                     t("Wyłącz podkręcanie i XMP/EXPO, sprawdź temperatury. Jeśli wróci, sprawdź kartę i pamięć testami.",
                       "Turn off overclocking and XMP/EXPO and check the temperatures. If it comes back, test the card and the memory.")),
        "closing": (t("Prąd zniknął, zanim Windows skończył się zamykać",
                      "The power went before Windows had finished shutting down"), "likely",
                    t("Po wyłączeniu poczekaj, aż zgasną diody i wentylatory, dopiero potem wyłącz listwę. "
                      "Jeśli zamykanie trwa kilka minut, sprawdź, który program je wstrzymuje.",
                      "After shutting down, wait for the lights and fans to stop before you switch the power strip off. "
                      "If shutting down takes minutes, see which program holds it up.")),
        "asleep": (t("Prąd zniknął w czasie uśpienia albo komputer się z niego nie obudził",
                     "The power went during sleep, or the PC did not wake from it"), "likely",
                   t("Nie wyłączaj listwy, gdy komputer śpi. Jeśli się nie budzi, zaktualizuj sterowniki karty i sieci.",
                     "Do not switch the power strip off while the PC sleeps. If it does not wake, update the graphics and network drivers.")),
        "button": (t("Wyłączony przyciskiem zasilania", "Turned off with the power button"), "known",
                   t("Jeśli komputer był zawieszony, sprawdź niżej, co działo się przed i co się zmieniło.",
                     "If the PC was frozen, see below what went on before and what had changed.")),
        "heat": (t("Najpewniej przegrzanie", "Most likely heat"), "likely",
                 t("Wyczyść wentylatory i filtry z kurzu, sprawdź, czy wszystkie się kręcą.",
                   "Clean the dust from the fans and filters and check that all of them spin.")),
        "load": (t("Zgasł pod obciążeniem: najczęściej zasilanie", "It went out under load: usually the power"), "likely",
                 t("Podłącz komputer wprost do gniazdka. Jeśli dzieje się to tylko w grach, zasilacz może nie nadążać.",
                   "Plug the PC straight into the wall. If it only happens in games, the power supply may not keep up.")),
        "quiet": (t("Zgasł nagle, bez obciążenia i bez błędu", "It went out suddenly, with no load and no error"), "open",
                  t("Pasuje do zaniku prądu w gniazdku albo na listwie. Jeśli się powtarza, sprawdź kable i zasilacz.",
                    "It fits a power cut at the wall or the strip. If it repeats, check the cables and the power supply.")),
        "unknown": (t("Windows nie zapisał powodu", "Windows recorded no reason"), "open",
                    t("PC Workman wtedy nie działał. Z autostartem następnym razem będzie wiadomo, co działo się przed.",
                      "PC Workman was not running. With autostart on, next time it will know what went on before.")),
    }[k]
    facts = []
    if s["code"]:
        facts.append(t(f"Kod błędu: {code_name(s['code'])}", f"Error code: {code_name(s['code'])}"))
    if s["button"]:
        facts.append(t(f"Przycisk zasilania wciśnięty o {datetime.fromtimestamp(s['button']):%H:%M:%S}",
                       f"Power button pressed at {datetime.fromtimestamp(s['button']):%H:%M:%S}"))
    if k in ("closing", "asleep"):
        facts.append(t("Zapis Windows wskazuje na trwające zamykanie" if k == "closing" else "Zapis Windows wskazuje na uśpienie",
                       "The Windows record points to a shutdown in progress" if k == "closing"
                       else "The Windows record points to sleep"))
    if not s["code"]:
        facts.append(t("Windows nie zapisał niebieskiego ekranu", "Windows recorded no blue screen"))
    if s["whea"] and k != "hardware":
        facts.append(t("Przy starcie płyta główna zgłosiła błąd sprzętu", "At the start the mainboard reported a hardware error"))
    b = s["before"]
    if b:
        parts = [t(f"procesor {b['cpu']:.0f}%", f"CPU {b['cpu']:.0f}%") if b["cpu"] is not None else "",
                 t(f"karta {b['gpu']:.0f}%", f"graphics {b['gpu']:.0f}%") if b["gpu"] is not None else "",
                 f"RAM {b['ram']:.0f}%" if b["ram"] is not None else "",
                 f"CPU {b['cpu_temp']:.0f}°C" if b["cpu_temp"] else "", f"GPU {b['gpu_temp']:.0f}°C" if b["gpu_temp"] else ""]
        facts.append(t("Ostatnie minuty: ", "The last minutes: ") + ", ".join(p for p in parts if p))
    return {"head": head, "sure": sure, "facts": facts, "todo": todo,
            "when": _when(s["last"] or s["boot"], lang),
            "about": bool(s["last"]) and not s["exact"] and not s["button"],
            "changes": [(ts, en_ if en else pl) for ts, pl, en_ in s["changes"]]}


def pattern(items: list, lang: str = "pl") -> str:
    """One sentence when most of them went the same way, else ''."""
    if len(items or []) < 3:
        return ""
    count: dict = {}
    for s in items:
        count[s["kind"]] = count.get(s["kind"], 0) + 1
    kind, n = max(count.items(), key=lambda x: x[1])
    if n < 3 or n / len(items) < 0.6 or kind in ("unknown", "quiet"):
        return ""
    what = {"closing": ("najpewniej w trakcie zamykania Windows, a nie w czasie pracy", "most likely while Windows was shutting down, not during use"),
            "asleep": ("w czasie uśpienia", "during sleep"), "button": ("od przycisku zasilania", "from the power button"),
            "heat": ("przy wysokiej temperaturze", "at a high temperature"), "load": ("pod obciążeniem", "under load"),
            "bluescreen": ("z niebieskim ekranem", "with a blue screen"),
            "hardware": ("z błędem sprzętu", "with a hardware error")}[kind]
    return f"{n} of {len(items)} happened {what[1]}." if lang == "en" else f"{n} z {len(items)}: {what[0]}."


def normal_text(n: dict | None, lang: str = "pl") -> str:
    if not n:
        return ""
    when = _when(n["ts"], lang)
    if lang == "en":
        who = {"update": "Windows Update asked for it", "user": "asked for by hand", "app": f"{n['name']} asked for it"}[n["by"]]
        return f"Last ordinary shutdown or restart: {when}, {who}."
    who = {"update": "na prośbę Windows Update", "user": "na Twoje polecenie", "app": f"na prośbę {n['name']}"}[n["by"]]
    return f"Ostatnie zwykłe wyłączenie albo restart: {when}, {who}."


# ── told once, at the next start ──────────────────────────────────────────────
def fresh(now: float | None = None, items: list | None = None) -> dict | None:
    """The sudden shutdown this Windows start follows, when it is worth a
    word and was not told yet. A cut during an ordinary shutdown is not."""
    now = time.time() if now is None else now
    if items is None:
        items = stories(3)
    s = items[0] if items else None
    if not s or now - s["boot"] > 86400 or s["kind"] in ("closing", "button"):
        return None
    try:
        from utils.prefs_io import load_json
        if abs(float(load_json(_told_path(), {}).get("boot") or 0) - s["boot"]) < 60:
            return None
    except Exception:
        return None
    return s


def told(s: dict) -> None:
    from utils.prefs_io import save_json
    save_json(_told_path(), {"boot": s["boot"]})


def _told_path() -> str:
    import os
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "shutdown_told.json")
