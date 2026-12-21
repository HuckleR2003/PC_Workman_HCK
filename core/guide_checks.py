"""
core/guide_checks.py - what this PC says about the steps of a guide (2026-12-18)
================================================================================
One small function per step of core/guides.py. Each returns
    {"state": "ok" | "todo" | "info" | "na", "pl": sentence, "en": sentence}
or None when the program cannot see it. Read only: registry, history, the
Windows log, the display settings. Some take seconds (drives, updates), so the
caller runs them on a worker thread.
"""
from __future__ import annotations

import logging
import os
import re
import threading
import time

_log = logging.getLogger(__name__)

DAY = 86400.0
MIN_MINUTES = 120            # minutes of history a verdict about habits needs
GAMING_GPU = 60.0            # % of the graphics card: those minutes are a game


# ── helpers ───────────────────────────────────────────────────────────────────
def R(state, pl: str, en: str, bad: bool = False) -> dict:
    """bad: the step was only to look, it is done, and what it shows is not good."""
    return {"state": state, "pl": pl, "en": en, "bad": bad}


def num(x: float, digits: int = 1) -> tuple:
    """(Polish, English) number: "3,5" and "3.5", without a trailing ",0"."""
    s = f"{x:.{digits}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s.replace(".", ","), s


def size(b: float) -> tuple:
    if b >= 1024 ** 3:
        pl, en = num(b / 1024 ** 3)
        return pl + " GB", en + " GB"
    return (f"{b / 1024 ** 2:.0f} MB",) * 2


def pl_n(n: int, one: str, few: str, many: str) -> str:
    """The Polish form for a number: 1 program, 2 programy, 5 programów."""
    if n == 1:
        return one
    return few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


def _s(n: int) -> str:
    return "" if n == 1 else "s"


def _con():
    from hck_stats_engine.db_manager import db_manager
    return db_manager.get_connection() if db_manager.is_ready else None


_COLUMNS = ("ram_avg", "cpu_avg", "gpu_temp")


def minutes(col: str, since: float, until: float | None = None, gaming: bool | None = None) -> list:
    """Recorded minutes of one column. gaming: True only in games, False only outside."""
    con = _con()
    if con is None or col not in _COLUMNS:
        return []
    sql = f"SELECT {col} FROM minute_stats WHERE timestamp >= ? AND timestamp < ? AND {col} IS NOT NULL"
    if gaming is not None:
        sql += f" AND gpu_avg {'>=' if gaming else '<'} {GAMING_GPU}"
    return [r[0] for r in con.execute(sql, (since, until or time.time() + 60))]


def _reg(path: str, name: str, machine: bool = False):
    try:
        import winreg
        root = winreg.HKEY_LOCAL_MACHINE if machine else winreg.HKEY_CURRENT_USER
        with winreg.OpenKey(root, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return None


def _laptop():
    from core.machine_type import get
    kind = get()
    return None if kind is None else kind == "laptop"


def _total_gb() -> float:
    import psutil
    return psutil.virtual_memory().total / 1024 ** 3


_lock = threading.RLock()
_shared: dict = {}


def _once(key: str, fn, ttl: float = 120.0):
    """One slow reading used by several steps."""
    with _lock:
        at, val = _shared.get(key, (0.0, None))
    if val is None or time.time() - at > ttl:
        val = fn()
        with _lock:
            _shared[key] = (time.time(), val)
    return val


def forget() -> None:
    with _lock:
        _shared.clear()


def ram_facts() -> dict:
    def _read():
        from core import hardware_compat as hc
        p = hc.current_platform()
        return {**hc.ram_facts(p), "chipset": p.get("chipset") or ""}
    return _once("ram_facts", _read)


def _cpu_name() -> str:
    return str(_reg(r"HARDWARE\DESCRIPTION\System\CentralProcessor\0", "ProcessorNameString", True) or "").strip()


def _drive() -> str:
    return os.environ.get("SystemDrive", "C:")


def free_gb() -> float:
    import shutil
    return round(shutil.disk_usage(_drive() + "\\").free / 1024 ** 3, 1)


def _display(exe: str) -> str:
    try:
        from core.game_detect import display_name, is_game
        if is_game(exe):
            return display_name(exe)
        from hck_gpt.process_library import process_library
        info = process_library.get_process_info(exe.lower())
        if info and info.get("name"):
            return re.sub(r"\s*\(.*\)$", "", info["name"])
    except Exception:
        pass
    return re.sub(r"\.exe$", "", exe, flags=re.I)


# ── the same question in more than one guide ──────────────────────────────────
def startup():
    from core import startup_state as ss
    ents = ss.read()
    if ents is None:
        return None
    off, n = ss.worth_off(ents), len(ss.on(ents))
    if not off:
        return R("ok", f"Z Windows {pl_n(n, 'startuje', 'startują', 'startuje')} {n} "
                       f"{pl_n(n, 'program', 'programy', 'programów')}, żadnego nie warto wyłączać.",
                 f"{n} program{_s(n)} start{'s' if n == 1 else ''} with Windows, none worth switching off.")
    names = ", ".join(ss.clean(e["name"]) for e in off[:3])
    return R("todo", f"Warto wyłączyć albo opóźnić {len(off)} z {n}: {names}.",
             f"Worth switching off or delaying, {len(off)} of {n}: {names}.")


def _listed(r: dict, rows: list, s: dict) -> dict:
    """The programs behind the sentence, so the step can offer "Keep" for each."""
    from core import unused_programs as u
    r["items"] = [{"name": x["name"], "bytes": x["bytes"], "pl": u.last_text(x, s["since"], "pl"),
                   "en": u.last_text(x, s["since"], "en")} for x in rows]
    r["kept"] = len(s["kept"])
    return r


def _none_unused(s: dict) -> dict:
    n = len(s["kept"])
    if n:
        return _listed(R("ok", f"Nieużywane od miesięcy zostawiasz świadomie: {n}.",
                         f"Not used for months and kept on purpose: {n}."), [], s)
    return R("ok", "Nie widzę programów nieużywanych od miesięcy.", "No programs left unused for months.")


def unused():
    from core import unused_programs as u
    s = u.summary(u.quick())
    rows = s["stale"]
    if not s.get("since"):
        return None
    if not rows:
        return _none_unused(s)
    names, n = ", ".join(r["name"] for r in rows[:2]), len(rows)
    return _listed(R("todo", f"{n} {pl_n(n, 'program nieużywany', 'programy nieużywane', 'programów nieużywanych')} od dawna, "
                             f"razem {u.size_text(s['bytes'], 'pl')}. Największe: {names}.",
                     f"{n} program{_s(n)} not used for a long time, {u.size_text(s['bytes'], 'en')} together. Biggest: {names}."), rows, s)


def ram_unused():
    """The same list without games: a game that is closed takes no memory."""
    from core import unused_programs as u
    from core.game_detect import is_game
    from core.game_library import by_title, same_series
    s = u.summary(u.quick())
    if not s.get("since"):
        return None

    def _game(r):
        return r.get("steam") or by_title(r["name"]) or same_series(r["name"]) or any(is_game(e) for e in r.get("exes") or [])
    rows = [r for r in s["stale"] if not _game(r)]
    s = {**s, "kept": [r for r in s["kept"] if not _game(r)]}
    if not rows:
        return _none_unused(s)
    names, n = ", ".join(r["name"] for r in rows[:3]), len(rows)
    return _listed(R("todo", f"Poza grami: {n} {pl_n(n, 'program nieużywany', 'programy nieużywane', 'programów nieużywanych')} od dawna, na przykład {names}.",
                     f"Not counting games: {n} program{_s(n)} not used for a long time, such as {names}."), rows, s)


def updates():
    from core import windows_care
    u = windows_care.updates()
    if u.get("restart"):
        return R("todo", "Windows czeka na ponowne uruchomienie, żeby dokończyć aktualizację.",
                 "Windows waits for a restart to finish an update.")
    waiting = u.get("waiting") or []
    if waiting:
        return R("todo", f"Czekające aktualizacje: {len(waiting)}. Pierwsza: {waiting[0][:70]}",
                 f"Updates waiting: {len(waiting)}. The first: {waiting[0][:70]}")
    if u.get("state") == "ok":
        return R("ok", "Żadna aktualizacja Windows nie czeka.", "No Windows update is waiting.")
    return None


def protection():
    from core.windows_state import security
    av = (security() or {}).get("antivirus")
    if av == "off":
        return R("todo", "Windows zgłasza, że ochrona antywirusowa jest wyłączona.",
                 "Windows reports that antivirus protection is off.")
    if av == "on":
        return R("info", "Antywirus działa. Skanowanie uruchom przyciskiem, kiedy Ci wygodnie.",
                 "The antivirus is on. Start the scan with the button when it suits you.")
    return None


def _warmer(part: str):
    """Hotter than weeks ago at the same load."""
    from core.monitor_facts import norm_shift
    s = _once("norm_shift", norm_shift)
    if s.get("part") != part or s.get("delta") is None:
        return None
    d = s["delta"]
    pl, en = num(abs(d))
    if d >= 4:
        return R("todo", f"Przy tym samym obciążeniu jest o {pl}°C cieplej niż w poprzednich tygodniach.",
                 f"At the same load it runs {en}°C warmer than in the weeks before.")
    word = ("bez zmian", "no change") if abs(d) < 1 else \
        (f"o {pl}°C {'cieplej' if d > 0 else 'chłodniej'} niż wcześniej", f"{en}°C {'warmer' if d > 0 else 'cooler'} than before")
    return R("info", f"Ostatni tydzień przy tym samym obciążeniu: {word[0]}.",
             f"The last week at the same load: {word[1]}.")


def cpu_warmer():
    return _warmer("cpu")


def gpu_warmer():
    return _warmer("gpu")


def memory_speed():
    f = ram_facts()
    run, rated = f.get("running"), f.get("rated")
    if not run:
        return None
    one = f.get("used") == 1 and (f.get("free") or 0) >= 1
    if f.get("xmp_off"):
        extra = (" Do tego działa tylko jedna kość, a drugie gniazdo jest wolne.",
                 " On top of that one stick works alone and the second slot is free.") if one else ("", "")
        return R("todo", f"Twoja pamięć potrafi {rated} MHz, a pracuje na {run}.{extra[0]}",
                 f"Your memory can do {rated} MHz and runs at {run}.{extra[1]}")
    if one:
        return R("todo", f"Prędkość: {run} MHz. Działa tylko jedna kość, a drugie gniazdo jest wolne.",
                 f"Speed: {run} MHz. One stick works alone and the second slot is free.")
    if rated:
        return R("ok", f"Pamięć pracuje na {run} MHz, czyli tak szybko, jak potrafi.",
                 f"The memory runs at {run} MHz, as fast as it was built for.")
    return R("info", f"Pamięć pracuje na {run} MHz. Nie znam tej kości, więc porównaj z naklejką.",
             f"The memory runs at {run} MHz. I do not know this stick, so compare it with the sticker.")


def only_laptop():
    return R("na", "To krok dla laptopów.", "This step is for laptops.") if _laptop() is False else None


_HELD = {"ram": ("pamięć RAM", "the memory"), "gpu": ("karta graficzna", "the graphics card"),
         "cpu": ("procesor", "the processor"), "vram": ("pamięć karty", "the card's memory"),
         "heat": ("ciepło", "heat"), "cap": ("limit klatek", "the frame limit")}


def held_back():
    def _read():
        from core.learned_profile import games
        con = _con()
        return games(con) if con is not None else []
    rows = [g for g in _once("games", _read) if g["minutes"] >= 20 and g.get("held_back") in _HELD][:3]
    if not rows:
        return None
    from core.game_detect import display_name

    def _t(i):
        return ", ".join(f"{display_name(g['name'])}: {_HELD[g['held_back']][i]}" for g in rows)
    return R("info", f"Co wyznaczało tempo: {_t(0)}.", f"What set the pace: {_t(1)}.")


# ── RAM ───────────────────────────────────────────────────────────────────────
def ram_restart():
    import psutil
    days = (time.time() - psutil.boot_time()) / DAY
    n = int(days)
    if n < 1:
        return R("ok", "Ostatnie pełne uruchomienie: w ciągu doby.", "Last full start: within a day.")
    return R("ok" if days < 7 else "todo", f"Ostatnie pełne uruchomienie: {n} {pl_n(n, 'dzień', 'dni', 'dni')} temu.",
             f"Last full start: {n} day{_s(n)} ago.")


def ram_who():
    import psutil
    from core.protected_processes import is_protected
    groups: dict = {}
    for p in psutil.process_iter(["name", "memory_info"]):
        name, mem = p.info.get("name"), p.info.get("memory_info")
        if name and mem and p.pid not in (0, 4):
            # never more than the private part: pages shared by ten processes
            # of one browser would be counted ten times
            groups[name] = groups.get(name, 0) + min(mem.rss, getattr(mem, "private", mem.rss) or mem.rss)
    skip = ("memcompression", "registry", "memory compression")
    rows = sorted(((v, k) for k, v in groups.items() if v >= 100 * 1024 ** 2 and k.lower() not in skip and not is_protected(k)), reverse=True)[:3]
    if not rows:
        return None

    def _t(i):
        return ", ".join(f"{_display(k)} {size(v)[i]}" for v, k in rows)
    return R("info", f"Teraz najwięcej biorą: {_t(0)}.", f"Taking the most right now: {_t(1)}.")


def ram_available():
    v = minutes("ram_avg", time.time() - 7 * DAY)
    if len(v) < MIN_MINUTES:
        return None
    left = _total_gb() * (1 - sorted(v)[int(len(v) * 0.95)] / 100)
    pl, en = num(left)
    gb = round(_total_gb())
    tpl, ten = f"W najgorszych chwilach tygodnia zostawało {pl} GB z {gb}.", \
        f"In the worst moments of the week {en} GB of {gb} was left."
    if left >= 2:
        return R("ok", tpl + " Pamięci nie brakuje.", ten + " You are not short of memory.")
    return R("ok", tpl + " Naprawdę jej brakuje." if left < 1.5 else tpl, ten + " You really are short of it." if left < 1.5 else ten, bad=True)


def ram_widgets():
    v = _reg(r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced", "TaskbarDa")
    if v == 0:
        return R("ok", "Widżety są wyłączone na pasku zadań.", "Widgets are off on the taskbar.")
    if v == 1:
        return R("todo" if _total_gb() < 9 else "info", "Widżety są włączone na pasku zadań.",
                 "Widgets are on the taskbar.")
    return None


def ram_effects():
    if _reg(r"Software\Microsoft\Windows\CurrentVersion\Explorer\VisualEffects", "VisualFXSetting") == 2:
        return R("ok", "Windows ma ustawioną najlepszą wydajność.", "Windows is set to best performance.")
    return None


def ram_pagefile():
    from core import pagefile
    d = pagefile.info()
    mode, gb = d.get("mode"), d.get("size_gb") or 0
    pl, en = num(gb)
    if mode == "none" or (mode != "unknown" and not gb):
        return R("todo", "Pliku stronicowania nie ma. Gdy zabraknie pamięci, programy mogą się zamykać.",
                 "There is no paging file. When memory runs out, programs can close.")
    if mode == "auto":
        return R("ok", f"Zarządza nim Windows, teraz ma {pl} GB.", f"Windows manages it, {en} GB now.")
    auto = [x["drive"] for x in d.get("drives") or [] if x["kind"] == "system"]
    if auto:
        return R("ok", f"Na {', '.join(auto)} rozmiarem zarządza Windows, razem jest {pl} GB.",
                 f"On {', '.join(auto)} Windows manages the size, {en} GB in total.")
    if mode == "custom":
        hi = sum(x["max_mb"] for x in d["drives"]) / 1024
        hp, he = num(hi)
        return R("todo" if hi < _total_gb() / 2 else "info", f"Rozmiar jest ustawiony ręcznie, najwyżej {hp} GB.",
                 f"The size is set by hand, {he} GB at most.")
    return None


def nonpaged_pool():
    """Bytes of memory held by drivers that can never go to the disk, or None."""
    import ctypes

    class INFO(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_ulong)] + [(n, ctypes.c_size_t) for n in (
            "CommitTotal", "CommitLimit", "CommitPeak", "PhysicalTotal", "PhysicalAvailable", "SystemCache",
            "KernelTotal", "KernelPaged", "KernelNonpaged", "PageSize")] + [
            (n, ctypes.c_ulong) for n in ("HandleCount", "ProcessCount", "ThreadCount")]
    i = INFO()
    i.cb = ctypes.sizeof(i)
    if not ctypes.windll.psapi.GetPerformanceInfo(ctypes.byref(i), i.cb):
        return None
    return float(i.KernelNonpaged * i.PageSize)


def ram_pool(read=nonpaged_pool):
    b = read()
    if not b:
        return None
    (pl, en), gb = size(b), b / 1024 ** 3
    if gb < 1:
        return R("ok", f"Pula niestronicowana: {pl}. To zwyczajna wartość.", f"Non-paged pool: {en}. That is an ordinary value.")
    return R("todo" if gb >= 2.5 else "info", f"Pula niestronicowana: {pl}. Sprawdź jutro, czy urosła.",
             f"Non-paged pool: {en}. Look again tomorrow to see if it grew.")


def ram_usable():
    import ctypes
    kb = ctypes.c_ulonglong(0)
    if not ctypes.windll.kernel32.GetPhysicallyInstalledSystemMemory(ctypes.byref(kb)) or not kb.value:
        return None
    have, use = kb.value / 1024 ** 2, _total_gb()
    pl, en = num(use)
    tpl, ten = f"W komputerze jest {have:.0f} GB, Windows używa {pl} GB.", f"{have:.0f} GB installed, Windows uses {en} GB."
    if use >= have * 0.85:
        return R("ok", tpl, ten)
    return R("todo" if use <= have * 0.6 else "info", tpl, ten)


_TEST = "Microsoft-Windows-MemoryDiagnostics-Results"


def memory_test():
    """The newest result of the Windows Memory Diagnostic: (date, "ok" | "errors") or ()."""
    from core.pc_insight import system_events
    for date, eid, _src in system_events(f"*[System[Provider[@Name='{_TEST}']]]", 5, 8) or []:
        if eid in (1101, 1201):
            return date, "ok"
        if eid in (1102, 1202):
            return date, "errors"
    return ()


def ram_test(read=memory_test):
    t = read()
    if not t:
        return None
    d = t[0].strftime("%d.%m.%Y")
    if t[1] == "errors":
        return R("todo", f"Test pamięci z {d} znalazł błędy. Wyłącz profil XMP albo sprawdź kości po jednej.",
                 f"The memory test of {d} found errors. Switch the XMP profile off or check the sticks one by one.")
    return R("ok", f"Ostatni test pamięci ({d}) nie znalazł błędów.", f"The last memory test ({d}) found no errors.")


def ram_buy():
    v = minutes("ram_avg", time.time() - 7 * DAY)
    if len(v) < MIN_MINUTES:
        return None
    p90, p75 = (round(100 * sum(1 for x in v if x >= lim) / len(v)) for lim in (90, 75))
    if p75 < 20:
        return R("na", f"Powyżej 75% tylko przez {p75}% czasu. Zostaw pieniądze w kieszeni.",
                 f"Above 75% only {p75}% of the time. Keep the money.")
    return R("info", f"Ostatnie 7 dni: powyżej 75% przez {p75}% czasu, powyżej 90% przez {p90}%.",
             f"Last 7 days: above 75% for {p75}% of the time, above 90% for {p90}%.")


# ── processor ─────────────────────────────────────────────────────────────────
def _norms() -> dict:
    def _read():
        from core.learned_profile import workload_norms
        con = _con()
        return workload_norms(con) if con is not None else {}
    return _once("norms", _read)


def cpu_idle():
    n = _norms().get("idle") or {}
    if (n.get("minutes") or 0) < 60 or n.get("cpu") is None:
        return None
    c = n["cpu"]
    return R("ok" if c <= 10 else "todo" if c >= 20 else "info", f"W spoczynku pracuje zwykle na {c:.0f}%.",
             f"At rest it usually works at {c:.0f}%.")


def cpu_load():
    v = [x["cpu_temp"] for x in _norms().values() if x.get("cpu_temp")]
    if not v:
        return R("info", "Ten komputer nie podaje temperatury procesora, więc jej nie zgaduję.",
                 "This PC does not report the processor's temperature, so I do not guess it.")
    return R("info", f"Pod obciążeniem zwykle {max(v):.0f}°C.", f"Usually {max(v):.0f}°C under load.")


def cpu_throttle(limits=None):
    from core import throttle
    if limits is None:
        from core.time_travel import stats
        limits = (stats(since=time.time() - 7 * DAY) or {}).get("limits") or {}
    secs = {str(k).split(":")[-1]: v["secs"] for k, v in limits.items() if str(k).startswith("cpu")}
    hot, power = secs.get("thermal", 0), secs.get("power", 0)
    if hot >= 60:
        return R("todo", f"W ostatnim tygodniu ciepło spowalniało procesor przez {throttle.duration_text(hot, 'pl')}.",
                 f"Last week heat slowed the processor for {throttle.duration_text(hot, 'en')}.")
    if power >= 60:
        return R("info", f"W ostatnim tygodniu trzymał go limit mocy ({throttle.duration_text(power, 'pl')}), nie ciepło.",
                 f"Last week the power limit held it ({throttle.duration_text(power, 'en')}), not heat.")
    return None


_PLANS = {"381b4222-f694-41f0-9685-ff5bb260df2e": ("ok", "Zrównoważony", "Balanced"),
          "a1841308-3541-4fab-bc81-f71556f20b4a": ("info", "Oszczędzanie energii", "Power saver"),
          "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c": ("todo", "Wysoka wydajność", "High performance"),
          "e9a42b02-d5df-448d-aa00-03f14749eb61": ("todo", "Najwyższa wydajność", "Ultimate Performance")}


def cpu_power():
    guid = str(_reg(r"SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes", "ActivePowerScheme", True) or "").lower()
    if not guid:
        return None
    if guid not in _PLANS:
        return R("info", "Działa własny plan zasilania.", "A custom power plan is active.")
    state, pl, en = _PLANS[guid]
    return R(state, f"Plan zasilania teraz: {pl}.", f"Power plan now: {en}.")


def cpu_fans():
    from core import fan_sensors
    fans = fan_sensors.measured()
    if not fans:
        return None
    still = [f["name"] for f in fans if not f.get("rpm")]
    if still:
        return R("info", f"Stoją teraz: {', '.join(still[:3])}. Część wentylatorów rusza dopiero, gdy robi się ciepło.",
                 f"Standing still now: {', '.join(still[:3])}. Some fans start only when it gets warm.")
    n = len(fans)
    return R("info", f"{pl_n(n, 'Kręci się', 'Kręcą się', 'Kręci się')} {n} {pl_n(n, 'wentylator', 'wentylatory', 'wentylatorów')}. "
                     "Kierunek sprawdź ręką.",
             f"{n} fan{_s(n)} spinning. Check the direction by hand.")


# the desktop 13th and 14th generation with the defect: 65 W and up, so i5-13600
# and above; a laptop chip ends in H, HX, P or U
_WORN = re.compile(r"\bi([579])-1([34])(\d)\d0(K|KF|KS|F|T)?\b")


def cpu_bios(name=None, info=None):
    if info is None:
        from core.driver_updates import bios_info
        info = bios_info() or {}
    m = re.match(r"(\d\d)/(\d\d)/(\d{4})$", info.get("date") or "")
    if not m:
        return None
    shown = f"{m.group(2)}.{m.group(1)}.{m.group(3)}"
    c = _WORN.search(_cpu_name() if name is None else name)
    if c and int(c.group(3)) >= 6:
        if (m.group(3), m.group(1)) < ("2024", "10"):
            return R("todo", f"Masz {c.group(0)} i BIOS z {shown}, sprzed poprawki.",
                     f"You have an {c.group(0)} and a BIOS of {shown}, from before the fix.")
        return R("ok", f"BIOS z {shown}, nowszy niż poprawka.", f"The BIOS is of {shown}, newer than the fix.")
    return R("info", f"BIOS z {shown}. Aktualizuj go tylko wtedy, gdy masz powód.",
             f"The BIOS is of {shown}. Update it only when you have a reason.")


def cpu_eco(name=None):
    name = (_cpu_name() if name is None else name).lower()
    if name and "ryzen" not in name:
        return R("na", "To krok dla procesorów AMD Ryzen.", "This step is for AMD Ryzen processors.")
    return R("na", "To krok dla komputerów stacjonarnych.", "This step is for desktops.") if _laptop() else None


# ── graphics card ─────────────────────────────────────────────────────────────
def displays() -> list:
    """[{"primary", "adapter", "w", "h", "hz", "best"}] of the active screens.
    best: the highest refresh rate Windows offers at the same resolution."""
    import ctypes
    from ctypes import wintypes as w

    class DD(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("DeviceName", w.WCHAR * 32), ("DeviceString", w.WCHAR * 128),
                    ("StateFlags", w.DWORD), ("DeviceID", w.WCHAR * 128), ("DeviceKey", w.WCHAR * 128)]

    class DM(ctypes.Structure):
        _fields_ = [("name", w.WCHAR * 32), ("ver", w.WORD * 2), ("dmSize", w.WORD), ("extra", w.WORD),
                    ("fields", w.DWORD), ("pos", w.LONG * 2), ("orient", w.DWORD * 2), ("shorts", w.SHORT * 5),
                    ("form", w.WCHAR * 32), ("log", w.WORD), ("bpp", w.DWORD), ("width", w.DWORD),
                    ("height", w.DWORD), ("flags", w.DWORD), ("hz", w.DWORD), ("rest", w.DWORD * 8)]
    u, out, i = ctypes.windll.user32, [], 0
    while True:
        d = DD()
        d.cb = ctypes.sizeof(d)
        if not u.EnumDisplayDevicesW(None, i, ctypes.byref(d), 0):
            return out
        i += 1
        if not d.StateFlags & 1:
            continue
        m = DM()
        m.dmSize = ctypes.sizeof(m)
        # -2: what is set in Windows; -1 would be the mode a full-screen game
        # switched to for itself
        if not (u.EnumDisplaySettingsW(d.DeviceName, ctypes.c_ulong(-2), ctypes.byref(m)) and m.hz > 1) and \
                not u.EnumDisplaySettingsW(d.DeviceName, ctypes.c_ulong(-1), ctypes.byref(m)):
            continue
        now = {"primary": bool(d.StateFlags & 4), "adapter": d.DeviceString, "w": m.width, "h": m.height,
               "hz": m.hz, "best": m.hz}
        k = 0
        while u.EnumDisplaySettingsW(d.DeviceName, k, ctypes.byref(m)):
            if (m.width, m.height) == (now["w"], now["h"]):
                now["best"] = max(now["best"], m.hz)
            k += 1
        out.append(now)


_BUILT_IN = re.compile(r"\b(uhd|hd|iris|iris\(r\)).*graphics|radeon(\(tm\))?( vega \d+)? graphics|intel\S* graphics", re.I)


def gpu_cable(screens=None, card=None, laptop=None):
    d = next((x for x in (displays() if screens is None else screens) if x["primary"]), None)
    if d is None:
        return None
    if _laptop() if laptop is None else laptop:
        return R("na", "To krok dla komputerów stacjonarnych.", "This step is for desktops.")
    if not _BUILT_IN.search(d["adapter"]):
        return R("ok", f"Główny ekran jest podłączony do {d['adapter']}.", f"The main screen is connected to {d['adapter']}.")
    if card is None:
        from core.hardware_compat import current_platform
        card = current_platform().get("gpu_name") or ""
    if card and not _BUILT_IN.search(card):
        return R("todo", f"Główny ekran jest podłączony do {d['adapter']}, a nie do {card}.",
                 f"The main screen is connected to {d['adapter']}, not to {card}.")
    return R("info", f"Główny ekran obsługuje {d['adapter']}.", f"The main screen runs on {d['adapter']}.")


def gpu_hz(screens=None):
    ds = displays() if screens is None else screens
    if not ds:
        return None
    # the main screen first; an old second one at 60 of 75 Hz is no problem
    d = next((x for x in sorted(ds, key=lambda x: not x["primary"])
              if x["best"] - x["hz"] >= 10 and (x["primary"] or x["best"] >= 100)), None)
    if d:
        return R("todo", f"Ekran {d['w']}x{d['h']} działa z {d['hz']} Hz, a może z {d['best']} Hz.",
                 f"The {d['w']}x{d['h']} screen runs at {d['hz']} Hz and can do {d['best']} Hz.")
    d = next((x for x in ds if x["primary"]), ds[0])
    return R("ok", f"Ekran działa z {d['hz']} Hz. To najwięcej, ile podaje Windows.",
             f"The screen runs at {d['hz']} Hz. That is the most Windows offers.")


def gpu_driver():
    from core.pc_insight import findings
    f = next((x for x in findings(deep=False) if x["code"] == "gpu_driver"), None)
    m = ((f or {}).get("data") or {}).get("months")
    if m is None:
        return None
    if m < 1:
        return R("ok", "Sterownik karty jest z ostatniego miesiąca.", "The graphics driver is from the last month.")
    return R("ok" if m < 6 else "todo" if m >= 12 else "info",
             f"Sterownik karty ma {m} {pl_n(m, 'miesiąc', 'miesiące', 'miesięcy')}.",
             f"The graphics driver is {m} month{_s(m)} old.")


def gpu_vram():
    from core.pc_insight import vram_peak
    p = vram_peak().get("peak_pct")
    if not p:
        return None
    return R("ok" if p <= 85 else "todo" if p >= 95 else "info", f"Najwięcej w ostatnim tygodniu: {p:.0f}% pamięci karty.",
             f"The most in the last week: {p:.0f}% of the card's memory.")


def gpu_heat():
    n = _norms().get("gaming") or {}
    t, usual = n.get("gpu_temp_max"), n.get("gpu_temp")
    if not t or not usual or (n.get("minutes") or 0) < 30:
        return None
    return R("ok" if t <= 80 else "todo" if t >= 88 else "info", f"W grach najwyżej {t:.0f}°C, zwykle {usual:.0f}°C.",
             f"In games {t:.0f}°C at most, usually {usual:.0f}°C.")


def gpu_paste():
    h = gpu_heat()
    if h and h["state"] == "ok":
        return R("na", h["pl"] + " Serwis niepotrzebny.", h["en"] + " No service needed.")
    return gpu_warmer()


def gpu_power():
    from core.shutdown_story import stories
    s = stories(30)
    if s is None:
        return None
    n = sum(1 for x in s if x["kind"] == "load")
    if n:
        return R("todo", f"W ciągu 30 dni komputer {n} {pl_n(n, 'raz', 'razy', 'razy')} zgasł nagle pod obciążeniem.",
                 f"In 30 days the PC went dark under load {n} time{_s(n)}.")
    return R("ok", "Przez 30 dni ani jednego nagłego wyłączenia pod obciążeniem.", "Not one sudden shutdown under load in 30 days.")


def gpu_resets():
    from core.pc_insight import system_events
    ev = system_events("*[System[Provider[@Name='Display'] and (EventID=4101) and "
                       f"TimeCreated[timediff(@SystemTime) <= {int(30 * DAY * 1000)}]]]", 50, 8)
    if ev is None:
        return None
    n = len(ev)
    if n:
        return R("todo", f"W ciągu 30 dni Windows {n} {pl_n(n, 'raz', 'razy', 'razy')} przywracał sterownik karty.",
                 f"In 30 days Windows had to bring the graphics driver back {n} time{_s(n)}.")
    return R("ok", "Przez 30 dni Windows ani razu nie musiał przywracać sterownika karty.",
             "In 30 days Windows never had to bring the graphics driver back.")


def parse_bar1(text: str):
    """(BAR1 MB, card memory MB) from "nvidia-smi -q -d MEMORY", or None."""
    vals, part = {}, ""
    for line in (text or "").splitlines():
        if "Memory Usage" in line:
            part = "fb" if "FB" in line else "bar" if "BAR1" in line else ""
        m = re.match(r"\s+Total\s*:\s*(\d+) MiB", line)
        if m and part and part not in vals:
            vals[part] = int(m.group(1))
    return (vals["bar"], vals["fb"]) if len(vals) == 2 else None


def bar1():
    import subprocess
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvidia-smi.exe")
    if not os.path.exists(exe):
        return None
    try:
        return parse_bar1(subprocess.run([exe, "-q", "-d", "MEMORY"], capture_output=True, text=True, timeout=8,
                                         creationflags=0x08000000).stdout)
    except (OSError, subprocess.SubprocessError):
        return None


def gpu_rebar(read=bar1):
    v = read()
    if not v:
        return None
    if v[0] >= v[1] * 0.9:
        return R("ok", "Resizable BAR działa: procesor widzi całą pamięć karty.",
                 "Resizable BAR is on: the processor sees all of the card's memory.")
    return R("info", f"Resizable BAR jest wyłączony: procesor widzi naraz {v[0]} MB z {v[1]} MB pamięci karty.",
             f"Resizable BAR is off: the processor sees {v[0]} MB of the card's {v[1]} MB at a time.")


# ── disk ──────────────────────────────────────────────────────────────────────
def disk_health():
    from core import disk_health as dh
    marks = [(dh.verdict(d), d) for d in dh.drives()]
    if not marks:
        return None
    bad = next(((v, d) for v, d in marks if v[0] in ("bad", "warn")), None)
    if bad:
        (_lvl, why), d = bad
        return R("todo", f"{d['name']}: {dh.reason_text(why[0], d, 'pl')}", f"{d['name']}: {dh.reason_text(why[0], d, 'en')}")
    if all(v[0] == "ok" for v, _d in marks):
        n = len(marks)
        return R("ok", "Dysk zgłasza dobry stan." if n == 1 else f"Wszystkie dyski ({n}) zgłaszają dobry stan.",
                 "The drive reports a good state." if n == 1 else f"All {n} drives report a good state.")
    return None


def disk_space():
    import shutil
    u = shutil.disk_usage(_drive() + "\\")
    pct, gb = 100 * u.free / u.total, u.free / 1024 ** 3
    return R("ok" if pct >= 15 else "todo" if pct < 10 else "info", f"Na {_drive()} jest {gb:.0f} GB wolnego, to {pct:.0f}%.",
             f"{_drive()} has {gb:.0f} GB free, that is {pct:.0f}%.")


def disk_clean():
    from core import cleanup
    total = sum(c.size for c in cleanup.scan() if c.selected and not c.blocked)
    pl, en = size(total)
    if total < 1024 ** 3:
        return R("ok", f"Do odzyskania jest tylko {pl}.", f"Only {en} to win back.")
    return R("todo", f"Bezpiecznie odzyskasz około {pl}.", f"About {en} can be won back safely.")


def _com(fn):
    """Run one question to a Windows COM object on this thread; None when refused."""
    import pythoncom
    pythoncom.CoInitialize()
    try:
        return fn()
    except Exception as ex:
        _log.info("guides: %r", ex)
        return None
    finally:
        pythoncom.CoUninitialize()


def defrag_task():
    """(on, "11.12.2026" or "") of Windows' own scheduled optimisation, or None."""
    def _ask():
        import win32com.client
        s = win32com.client.Dispatch("Schedule.Service")
        s.Connect()
        task = s.GetFolder(r"\Microsoft\Windows\Defrag").GetTask("ScheduledDefrag")
        last = task.LastRunTime
        return bool(task.Enabled), last.strftime("%d.%m.%Y") if getattr(last, "year", 1999) > 2000 else ""
    return _com(_ask)


def disk_trim(read=defrag_task):
    if _reg(r"SYSTEM\CurrentControlSet\Control\FileSystem", "DisableDeleteNotification", True) == 1:
        return R("todo", "TRIM jest wyłączony w Windows.", "TRIM is switched off in Windows.")
    t = read()
    if t is None:
        return None
    if not t[0]:
        return R("todo", "Zaplanowana optymalizacja dysków jest wyłączona.", "Scheduled drive optimisation is off.")
    return R("ok", "Zaplanowana optymalizacja jest włączona" + (f", ostatnio pracowała {t[1]}." if t[1] else "."),
             "Scheduled optimisation is on" + (f", last run {t[1]}." if t[1] else "."))


# ── XMP ───────────────────────────────────────────────────────────────────────
def xmp_now():
    f = ram_facts()
    run, rated = f.get("running"), f.get("rated")
    if not run:
        return None
    if f.get("xmp_off"):
        k = f.get("kit") or {}
        name = " ".join(x for x in (k.get("brand"), k.get("series")) if x)
        return R("ok", f"{name or 'Twoja pamięć'}: zrobiona na {rated} MHz, pracuje na {run}. Jest co odzyskać.",
                 f"{name or 'Your memory'}: built for {rated} MHz, runs at {run}. There is speed to win back.", bad=True)
    if rated:
        return R("ok", f"Pracuje na {run} MHz, czyli tak szybko, jak potrafi.", f"Runs at {run} MHz, as fast as it was built for.")
    return R("info", f"Pracuje na {run} MHz. Nie znam tej kości, porównaj z naklejką.",
             f"Runs at {run} MHz. I do not know this stick, compare it with the sticker.")


# chipsets where the memory stays at the speed the processor allows
from core.oc_unlock import INTEL_NO_MEM as _NO_XMP  # noqa: E402


def xmp_board():
    if _laptop():
        return R("info", "To laptop. Większość laptopów nie ma tego przełącznika.",
                 "This is a laptop. Most laptops do not have this switch.")
    from core.driver_updates import board_info
    name = ((board_info() or {}).get("product") or "").split("(")[0].strip()
    chip = str(ram_facts().get("chipset") or "").upper()
    if not chip or not name:
        return None
    if chip in _NO_XMP:
        return R("info", f"{name}: chipset {chip} trzyma pamięć na prędkości dozwolonej przez procesor, więc pełny profil może nie zadziałać.",
                 f"{name}: the {chip} chipset keeps the memory at the speed the processor allows, so the full profile may not work.")
    return R("ok", f"{name}: chipset {chip} pozwala przyspieszyć pamięć.", f"{name}: the {chip} chipset lets the memory run faster.")


def bitlocker():
    """1 on, 2 off, other: in between; None when Windows does not say. No administrator needed."""
    def _ask():
        import win32com.client
        ns = win32com.client.Dispatch("Shell.Application").NameSpace(_drive())
        return ns.Self.ExtendedProperty("System.Volume.BitLockerProtection")
    return _com(_ask)


def xmp_key(read=bitlocker):
    v = read()
    if not v:
        return None
    if v == 2:
        return R("ok", "Dysk z Windows nie jest zaszyfrowany, więc klucz nie będzie potrzebny.",
                 "The Windows disk is not encrypted, so no key will be needed.")
    return R("info", "Dysk z Windows jest zaszyfrowany. Znajdź klucz, zanim wejdziesz do BIOS-u.",
             "The Windows disk is encrypted. Find the key before you open the BIOS.")


# words in the maker's name, the maker, the key at the start, what the switch is called
_MAKERS = (
    (("micro-star", "msi"), "MSI", "Delete", "XMP albo A-XMP", "XMP or A-XMP"),
    (("asus",), "ASUS", "Delete / F2", "XMP, D.O.C.P. albo EXPO", "XMP, D.O.C.P. or EXPO"),
    (("gigabyte",), "Gigabyte", "Delete", "X.M.P. albo EXPO", "X.M.P. or EXPO"),
    (("asrock",), "ASRock", "F2 / Delete", "XMP albo EXPO", "XMP or EXPO"),
)


def _maker():
    if _laptop():
        return None
    from core.driver_updates import board_info
    m = ((board_info() or {}).get("manufacturer") or "").lower()
    return next((x for x in _MAKERS if any(k in m for k in x[0])), None)


def xmp_enter():
    m = _maker()
    return R("info", f"Masz płytę {m[1]}. Klawisz to zwykle {m[2]}.",
             f"Your board is made by {m[1]}. The key is usually {m[2]}.") if m else None


def xmp_profile():
    m = _maker()
    return R("info", f"Na płytach {m[1]} przełącznik nazywa się zwykle {m[3]}.",
             f"On {m[1]} boards the switch is usually called {m[4]}.") if m else None


def xmp_confirm():
    f = ram_facts()
    run, rated = f.get("running"), f.get("rated")
    if not run or not rated:
        return None
    if f.get("xmp_off"):
        return R("todo", f"Na razie {run} MHz. Czekam na {rated}.", f"Still {run} MHz. Waiting for {rated}.")
    return R("ok", f"Działa: {run} MHz.", f"It works: {run} MHz.")


CHECKS = {
    "ram.restart": ram_restart, "ram.who": ram_who, "ram.available": ram_available, "ram.startup": startup,
    "ram.updates": updates, "ram.uninstall": ram_unused, "ram.scan": protection, "ram.widgets": ram_widgets,
    "ram.effects": ram_effects, "ram.pagefile": ram_pagefile, "ram.pool": ram_pool, "ram.usable": ram_usable,
    "ram.speed": memory_speed, "ram.test": ram_test, "ram.buy": ram_buy,
    "cpu.idle": cpu_idle, "cpu.load": cpu_load, "cpu.throttle": cpu_throttle, "cpu.update": updates,
    "cpu.startup": startup, "cpu.scan": protection, "cpu.power": cpu_power, "cpu.dust": cpu_warmer,
    "cpu.fans": cpu_fans, "cpu.maker": only_laptop, "cpu.bios": cpu_bios, "cpu.eco": cpu_eco,
    "cpu.boost": only_laptop, "cpu.paste": cpu_warmer, "cpu.memory": memory_speed, "cpu.buy": held_back,
    "gpu.cable": gpu_cable, "gpu.hz": gpu_hz, "gpu.right": only_laptop, "gpu.limit": held_back,
    "gpu.driver": gpu_driver, "gpu.vram": gpu_vram, "gpu.heat": gpu_heat, "gpu.dust": gpu_warmer,
    "gpu.power": gpu_power, "gpu.ddu": gpu_resets, "gpu.rebar": gpu_rebar, "gpu.paste": gpu_paste,
    "gpu.buy": held_back,
    "disk.health": disk_health, "disk.space": disk_space, "disk.clean": disk_clean, "disk.apps": unused,
    "disk.trim": disk_trim,
    "xmp.now": xmp_now, "xmp.board": xmp_board, "xmp.key": xmp_key, "xmp.enter": xmp_enter,
    "xmp.profile": xmp_profile, "xmp.confirm": xmp_confirm, "xmp.test": ram_test,
}
