"""hck_gpt.responses.r_everyday8 - answers for intents/everyday8_rules.py (2026-12-25).

Chatty and curious questions: shutting down and sleeping, noise at night, this
PC in numbers (hours, records, birthday, busiest programs), the assistant
itself, and things nobody can know from inside a PC. Each answer uses what
this PC measured or says plainly that the data is missing. Nothing is
fetched and nothing is changed from here.
"""
from __future__ import annotations

import os
import re
import time

from hck_gpt.responses.common import List, ParseResult, _t


# ── small helpers ────────────────────────────────────────────────────────────
def _raw(r) -> str:
    from hck_gpt.intents.semantic_rules import _fold
    return _fold(r.raw_text or "")


def _reg(root: str, path: str, name: str):
    try:
        from hck_gpt.responses.r_everyday4 import _reg as reg
        return reg(root, path, name)
    except Exception:
        return None


def _con():
    try:
        from hck_stats_engine.db_manager import db_manager
        if not db_manager.is_ready:
            return None
        return db_manager.get_connection()
    except Exception:
        return None


def _rows(sql: str, args=()) -> list:
    con = _con()
    if con is None:
        return []
    try:
        return [tuple(x) for x in con.execute(sql, args).fetchall()]
    except Exception:
        return []


def _num(v: float, lang: str, digits: int = 1) -> str:
    s = f"{v:.{digits}f}"
    return s if lang == "en" else s.replace(".", ",")


def _date(ts: float, lang: str) -> str:
    return time.strftime("%Y-%m-%d" if lang == "en" else "%d.%m.%Y", time.localtime(ts))


def _day_str(date_str: str, lang: str) -> str:
    """'2026-12-05' as the language writes it."""
    return date_str if lang == "en" else ".".join(reversed(date_str.split("-")))


def _dur(minutes: float, lang: str) -> str:
    m = max(0, int(minutes))
    d, h, mm = m // 1440, m % 1440 // 60, m % 60
    if lang == "en":
        parts = [f"{d} day{'s' if d != 1 else ''}" if d else "", f"{h} h" if h else "", f"{mm} min" if not d and mm else ""]
    else:
        parts = [f"{d} {'dzień' if d == 1 else 'dni'}" if d else "", f"{h} h" if h else "", f"{mm} min" if not d and mm else ""]
    return " ".join(p for p in parts if p) or ("0 min")


def _pl(n: int, one: str, few: str, many: str) -> str:
    if n == 1:
        return f"1 {one}"
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return f"{n} {few}"
    return f"{n} {many}"


def _boot() -> float:
    try:
        import psutil
        return float(psutil.boot_time())
    except Exception:
        return 0.0


def _fast_startup():
    return _reg("HKEY_LOCAL_MACHINE", r"SYSTEM\CurrentControlSet\Control\Session Manager\Power", "HiberbootEnabled")


def _hibernation():
    return _reg("HKEY_LOCAL_MACHINE", r"SYSTEM\CurrentControlSet\Control\Power", "HibernateEnabled")


def _is_laptop() -> bool:
    try:
        import psutil
        return psutil.sensors_battery() is not None
    except Exception:
        return False


def _now_load() -> dict:
    """CPU and RAM right now, the busiest process, the card's temperature
    when the live collector has a reading."""
    out: dict = {}
    try:
        import psutil
        procs = []
        for p in psutil.process_iter(["name"]):
            try:
                p.cpu_percent(None)
                procs.append(p)
            except Exception:
                pass
        out["cpu"] = psutil.cpu_percent(interval=0.3)
        out["ram"] = psutil.virtual_memory().percent
        cores = psutil.cpu_count() or 1
        best = None
        for p in procs:
            try:
                name = p.info.get("name") or ""
                if not name or name.lower() in ("system idle process", "idle"):
                    continue
                v = p.cpu_percent(None) / cores
                if best is None or v > best[1]:
                    best = (name, v)
            except Exception:
                pass
        if best and best[1] >= 1:
            out["top"] = best
    except Exception:
        pass
    try:
        from hck_gpt.data.live_sensors import snapshot
        s = snapshot() or {}
        if s.get("gpu_ok") and (s.get("gpu_temp") or -1) > 0:
            out["gpu_temp"] = float(s["gpu_temp"])
        if (s.get("gpu_load") or -1) >= 0:
            out["gpu"] = float(s["gpu_load"])
    except Exception:
        pass
    return out


def _score() -> dict:
    try:
        from core.health_score import cached_score
        return cached_score() or {}
    except Exception:
        return {}


_PARTS = {"stability": ("stabilność", "stability"), "drives": ("dyski", "drives"),
          "temps": ("temperatury w grach", "temperatures in games"), "memory": ("pamięć", "memory"),
          "drivers": ("sterownik grafiki", "graphics driver"), "startup": ("autostart", "startup"),
          "software": ("oprogramowanie", "software")}


def _facts() -> dict:
    try:
        from hck_gpt import talk
        return talk.facts()
    except Exception:
        return {}


class MoreEverydayResponses8:

    def _say8(self, lang, pl, en, *more) -> List[str]:
        return [f"{self.PREFIX} " + _t(lang, pl, en)] + [x for x in more if x]

    # ── shutting down, restarting, sleeping ──────────────────────────────────
    def _resp_shutdown_restart(self, r: ParseResult, lang: str = "pl") -> List[str]:
        v, boot = _fast_startup(), _boot()
        days = (time.time() - boot) / 86400 if boot else 0
        if v == 1:
            state = _t(lang, "  Na tym komputerze szybkie uruchamianie jest WŁĄCZONE.", "  On this PC Fast Startup is ON.")
            if days >= 1:
                state += _t(lang, f" Dlatego Windows liczy czas pracy od {_date(boot, lang)}, mimo wyłączeń: {_dur((time.time() - boot) / 60, lang)}.",
                            f" That is why Windows counts its uptime from {_date(boot, lang)}, shutdowns or not: {_dur((time.time() - boot) / 60, lang)}.")
        elif v == 0:
            state = _t(lang, "  Na tym komputerze jest wyłączone, więc tu „Zamknij” też zaczyna od zera.",
                       "  On this PC it is off, so here \"Shut down\" starts from scratch too.")
        else:
            state = _t(lang, "  Nie odczytałem, czy jest tu włączone.", "  I could not read whether it is on here.")
        return self._say8(lang,
            "Bo przy włączonym szybkim uruchamianiu „Zamknij” nie zamyka Windows do końca: zapisuje jądro i sterowniki na dysk, a przy starcie je wczytuje. „Uruchom ponownie” zawsze zaczyna od zera.",
            "Because with Fast Startup on, \"Shut down\" does not close Windows completely: it saves the kernel and drivers to disk and loads them at the next start. \"Restart\" always starts from scratch.",
            state,
            _t(lang, "  Po aktualizacji sterownika albo gdy coś dziwnie działa, wybierz „Uruchom ponownie”. Wyłączysz je w: Panel sterowania > Opcje zasilania > Wybierz działanie przycisków zasilania.",
               "  After a driver update, or when something acts strange, choose \"Restart\". You turn it off in: Control Panel > Power Options > Choose what the power buttons do."))

    def _resp_update_shutdown(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core.windows_state import restart_waiting
            waiting = restart_waiting()
        except Exception:
            waiting = None
        state = {True: _t(lang, "  Teraz Windows czeka na restart, żeby dokończyć aktualizację.", "  Right now Windows is waiting for a restart to finish an update."),
                 False: _t(lang, "  Teraz Windows nie czeka na restart.", "  Right now Windows is not waiting for a restart.")}.get(waiting, "")
        return self._say8(lang,
            "„Aktualizuj i zamknij” instaluje aktualizacje, które Windows już pobrał, a potem wyłącza komputer. Część pracy kończy przy następnym starcie, dlatego ten start bywa dłuższy.",
            "\"Update and shut down\" installs the updates Windows has already downloaded, then turns the PC off. Some of the work finishes at the next start, which is why that start can take longer.",
            _t(lang, "  Nie odcinaj prądu w trakcie, nawet gdy pasek długo stoi. Chcesz mieć to od razu za sobą: wybierz „Aktualizuj i uruchom ponownie”.",
               "  Do not cut the power meanwhile, even when the bar stands still for a while. To have it over with at once, choose \"Update and restart\"."),
            state)

    def _resp_update_now(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core.windows_state import restart_waiting
            waiting = restart_waiting()
        except Exception:
            waiting = None
        return self._say8(lang,
            "Zwykle tak: poprawki zamykają dziury, przez które wchodzą wirusy. Najlepiej wtedy, gdy nie grasz i masz kilka minut na restart.",
            "Usually yes: updates close the holes viruses get in through. Best when you are not playing and have a few minutes for a restart.",
            _t(lang, "  Wyjątek: duża aktualizacja funkcji, raz w roku. Możesz poczekać tydzień lub dwa, aż Microsoft poprawi pierwsze błędy.",
               "  The exception: the big feature update, once a year. You can wait a week or two until Microsoft fixes the first bugs."),
            _t(lang, "  Teraz Windows czeka na restart, żeby dokończyć aktualizację.", "  Right now Windows is waiting for a restart to finish an update.") if waiting else "",
            "  [-> Windows Update]")

    def _resp_leave_on(self, r: ParseResult, lang: str = "pl") -> List[str]:
        boot = _boot()
        up = ""
        if boot:
            mins = (time.time() - boot) / 60
            if mins >= 1440:
                up = _t(lang, f"  Ten Windows działa bez restartu od {_date(boot, lang)} ({_dur(mins, lang)}). Restart raz na kilka dni czyści pamięć i kończy aktualizacje.",
                        f"  This Windows has run without a restart since {_date(boot, lang)} ({_dur(mins, lang)}). A restart every few days clears memory and finishes updates.")
            else:
                up = _t(lang, f"  Ten Windows działa od {time.strftime('%H:%M', time.localtime(boot))}.", f"  This Windows has been up since {time.strftime('%H:%M', time.localtime(boot))}.")
        return self._say8(lang,
            "Nic się od tego nie zepsuje: podzespoły znoszą pracę ciągłą, a włączanie i wyłączanie też ich nie niszczy. Kosztem jest prąd i kurz.",
            "Nothing breaks from it: the parts handle running all the time, and switching on and off does not wear them out either. The cost is electricity and dust.",
            _t(lang, "  Na noc wygodniej uśpić: budzi się w sekundę i bierze 1-3 W.", "  For the night sleep is handier: it wakes in a second and draws 1-3 W."),
            up)

    def _resp_sleep_hibernate(self, r: ParseResult, lang: str = "pl") -> List[str]:
        hib = _hibernation()
        state = {1: _t(lang, "  Na tym komputerze hibernacja jest włączona.", "  On this PC hibernation is on."),
                 0: _t(lang, "  Na tym komputerze hibernacja jest wyłączona. Włączysz ją poleceniem powercfg /hibernate on, w wierszu poleceń jako administrator.",
                       "  On this PC hibernation is off. You turn it on with powercfg /hibernate on, in a command prompt as administrator.")}.get(hib, "")
        tip = (_t(lang, "  Laptop w torbie albo dłużej bez ładowarki: hibernacja. Przerwa na kawę: uśpienie.",
                  "  A laptop in a bag or longer off the charger: hibernate. A coffee break: sleep.") if _is_laptop() else
               _t(lang, "  Na co dzień: uśpienie. Na kilka dni bez prądu: hibernacja albo zwykłe zamknięcie.",
                  "  Day to day: sleep. For a few days without power: hibernate or a plain shutdown."))
        return self._say8(lang,
            "Uśpienie trzyma pracę w RAM-ie: komputer budzi się w sekundę, ale bierze 1-3 W, a gdy zniknie prąd, niezapisana praca przepada. Hibernacja zapisuje pracę na dysk i wyłącza zasilanie: start trwa dłużej, za to nic nie ginie.",
            "Sleep keeps your work in RAM: the PC wakes in a second but draws 1-3 W, and if the power goes, unsaved work is lost. Hibernation writes the work to the drive and cuts the power: starting takes longer, but nothing is lost.",
            state, tip)

    def _resp_power_cut_sleep(self, r: ParseResult, lang: str = "pl") -> List[str]:
        seen = ""
        try:
            from core.pc_insight import hardware_errors
            e = hardware_errors()
            if e.get("ok"):
                n = int(e.get("restart") or 0)
                seen = (_t(lang, "  W 30 dniach dziennik Windows nie zapisał tu ani jednego nagłego wyłączenia.",
                           "  In 30 days the Windows log recorded no sudden shutdown here.") if n == 0 else
                        _t(lang, f"  W 30 dniach dziennik Windows zapisał tu {_pl(n, 'nagłe wyłączenie', 'nagłe wyłączenia', 'nagłych wyłączeń')}.",
                           f"  In 30 days the Windows log recorded {n} sudden shutdown{'s' if n != 1 else ''} here."))
        except Exception:
            pass
        return self._say8(lang,
            "W uśpieniu praca czeka w RAM-ie, a RAM bez prądu ją gubi. Komputer wystartuje od nowa, a to, czego nie zapisałeś, przepadnie. Windows i zapisane pliki nic nie tracą.",
            "In sleep your work waits in RAM, and RAM loses it without power. The PC starts afresh and whatever was not saved is gone. Windows and saved files lose nothing.",
            _t(lang, "  Hibernacja jest na to odporna, bo trzyma pracę na dysku. Na komputerach stacjonarnych Windows często ma też uśpienie hybrydowe: kopię pracy na dysku na taki wypadek.",
               "  Hibernation survives it, because it keeps the work on the drive. On desktops Windows often uses hybrid sleep too: a copy of the work on the drive for exactly this."),
            seen)

    def _resp_lock_signout(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "Zablokuj (Win+L): wszystko zostaje otwarte, wracasz po haśle. Wyloguj: zamyka Twoje programy, a komputer działa dalej. Zamknij: wyłącza komputer.",
            "Lock (Win+L): everything stays open, you come back with your password. Sign out: closes your programs, the PC keeps running. Shut down: turns the PC off.",
            _t(lang, "  Na chwilę od biurka: Win+L. Na noc: uśpienie. Gdy coś dziwnie działa: „Uruchom ponownie”.",
               "  A moment away from the desk: Win+L. For the night: sleep. When something acts strange: \"Restart\"."))

    # ── noise, heat, load ────────────────────────────────────────────────────
    def _resp_night_noise(self, r: ParseResult, lang: str = "pl") -> List[str]:
        now = time.time()
        lt = time.localtime(now)
        midnight = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, 0, 0, 0, 0, 0, -1))
        if lt.tm_hour < 7:
            midnight -= 86400
        since, until = midnight - 3600, midnight + 6 * 3600
        top = []
        try:
            from hck_gpt.process_usage import top_in_window
            top = top_in_window(since, min(until, now), n=3)
        except Exception:
            pass
        if top:
            names = ", ".join(t["name"] for t in top)
            last = _t(lang, f"  Ostatniej nocy (23:00-6:00) najwięcej pracowały: {names}.", f"  Last night (23:00-6:00) the busiest were: {names}.")
        else:
            last = _t(lang, "  Z ostatniej nocy nie mam zapisów: komputer spał albo PC Workman wtedy nie działał.",
                      "  I have no record of last night: the PC slept or PC Workman was not running.")
        return self._say8(lang,
            "W nocy Windows robi konserwację, gdy komputer jest bezczynny: aktualizacje, skan Defendera, optymalizację dysków, indeksowanie. Domyślnie około 2-3 w nocy.",
            "At night Windows does its maintenance while the PC is idle: updates, a Defender scan, drive optimization, indexing. By default around 2-3 a.m.",
            last,
            _t(lang, "  Ciszej w nocy: uśpij komputer albo przesuń godzinę w Panelu sterowania > Zabezpieczenia i konserwacja > Konserwacja.",
               "  Quieter nights: put the PC to sleep, or move the hour in Control Panel > Security and Maintenance > Maintenance."))

    def _resp_fans_spin_up(self, r: ParseResult, lang: str = "pl") -> List[str]:
        n = _now_load()
        now = ""
        if "cpu" in n:
            now = _t(lang, f"  Teraz: procesor {n['cpu']:.0f}%", f"  Right now: processor {n['cpu']:.0f}%")
            if n.get("top"):
                now += _t(lang, f", najwięcej bierze {n['top'][0]} ({n['top'][1]:.0f}%).", f", the most goes to {n['top'][0]} ({n['top'][1]:.0f}%).")
            else:
                now += "."
        return self._say8(lang,
            "Wentylatory przyspieszają, gdy coś na chwilę mocniej obciąży procesor albo kartę: aktualizacja, skan antywirusa, indeksowanie, przeglądarka z filmem.",
            "Fans speed up when something loads the processor or the card for a moment: an update, an antivirus scan, indexing, a browser playing video.",
            now,
            _t(lang, "  Kto to był, sprawdzisz po fakcie w [-> Process Center]. Same obroty pokażę, gdy działa LibreHardwareMonitor albo HWiNFO.",
               "  Who it was, you can check afterwards in [-> Process Center]. The fan speeds themselves show up while LibreHardwareMonitor or HWiNFO runs."))

    def _resp_full_load_ok(self, r: ParseResult, lang: str = "pl") -> List[str]:
        t = _raw(r)
        part = ("gpu" if re.search(r"\b(gpu|kart\w*|karci\w*|grafik\w*)\b", t) else
                "disk" if re.search(r"\b(dysk\w*|disk|drive|ssd)\b", t) else
                "ram" if re.search(r"\b(ram\w*|pamiec\w*|memory)\b", t) else "cpu")
        n = _now_load()
        if part == "gpu":
            g = n.get("gpu")
            return self._say8(lang,
                "Karta na 100% w grze to dobrze: gra bierze z niej wszystko, co się da. Martwi dopiero 100% przy pulpicie.",
                "A card at 100% in a game is good: the game takes everything it can. Only 100% on an idle desktop is worrying.",
                _t(lang, f"  Teraz karta: {g:.0f}%.", f"  The card right now: {g:.0f}%.") if g is not None else "")
        if part == "disk":
            return self._say8(lang,
                "Dysk na 100% zacina cały komputer, bo każdy program czeka na odczyt. Krótko przy instalacji to normalne, długo już nie.",
                "A drive at 100% stalls the whole PC, because every program waits for it. Briefly during an install it is normal, for long it is not.",
                _t(lang, "  Co go zajmuje: zapytaj „dlaczego dysk ma 100%”.", "  What keeps it busy: ask \"why is my disk at 100%\"."))
        if part == "ram":
            ram = n.get("ram")
            return self._say8(lang,
                "Pełny RAM nie szkodzi podzespołom, ale spowalnia: Windows przerzuca wtedy dane na dysk. Częściowo zajęty RAM to za to dobrze, Windows trzyma w nim podręczne dane.",
                "Full RAM does not harm the parts, but it slows things down: Windows then moves data to the drive. Partly used RAM is fine, Windows keeps a cache in it.",
                _t(lang, f"  Teraz RAM: {ram:.0f}%.", f"  RAM right now: {ram:.0f}%.") if ram is not None else "")
        hist = ""
        try:
            from hck_stats_engine import history
            st = history.stats("cpu", time.time() - 7 * 86400, time.time())
            if st.get("has_data"):
                hm, th = st.get("high_load_minutes") or 0, st.get("high_load_threshold") or 90
                hist = _t(lang, f"  Przez 7 dni średnio {st['avg']:.0f}%, najwyżej {st['max']:.0f}%, a powyżej {th:.0f}% łącznie {_dur(hm, lang)}.",
                          f"  Over 7 days: {st['avg']:.0f}% on average, {st['max']:.0f}% at the highest, and {_dur(hm, lang)} in all above {th:.0f}%.")
        except Exception:
            pass
        return self._say8(lang,
            "Krótko 100% to normalne: tak wygląda gra, kompresja czy instalacja, a procesor jest do tego zrobiony. Martwi dopiero 100%, które trzyma się, gdy nic nie robisz.",
            "Brief 100% is normal: that is what a game, compression or an install looks like, and the processor is built for it. Only 100% that stays while you do nothing is worrying.",
            _t(lang, f"  Teraz: {n['cpu']:.0f}%.", f"  Right now: {n['cpu']:.0f}%.") if "cpu" in n else "",
            hist)

    # ── this PC in numbers ───────────────────────────────────────────────────
    def _resp_total_hours(self, r: ParseResult, lang: str = "pl") -> List[str]:
        rows = _rows("SELECT COUNT(*), SUM(uptime_minutes), MIN(date_str) FROM daily_stats WHERE uptime_minutes > 0")
        n, total, first = rows[0] if rows else (0, 0, None)
        if not n or not total:
            return self._say8(lang,
                "Nie mam jeszcze pełnego dnia zapisów. Liczę czas, gdy działa PC Workman: zapytaj jutro.",
                "I do not have a full day of records yet. I count the time PC Workman runs: ask tomorrow.")
        h = total / 60
        return self._say8(lang,
            f"Od {_day_str(first, lang)} widziałem ten komputer włączony przez {h:.0f} h, w {_pl(n, 'dniu', 'dniach', 'dniach').replace('1 dniu', 'jednym dniu')}: średnio {_num(h / n, lang)} h dziennie.",
            f"Since {first} I have seen this PC on for {h:.0f} h, over {n} day{'s' if n != 1 else ''}: {_num(h / n, lang)} h a day on average.",
            _t(lang, "  Liczę tylko czas, gdy działał PC Workman, więc prawdziwa suma jest większa.",
               "  I only count the time PC Workman was running, so the real total is higher."))

    def _resp_watching_since(self, r: ParseResult, lang: str = "pl") -> List[str]:
        since = None
        try:
            from hck_stats_engine import history
            since = history.available_since()
        except Exception:
            pass
        if not since:
            return self._say8(lang,
                "Dopiero zaczynam: pierwsze zapisy pojawią się po kilku minutach pracy PC Workman.",
                "I am just starting: the first records appear after a few minutes of PC Workman running.")
        days = max(0, int((time.time() - since) // 86400))
        rows = _rows("SELECT SUM(uptime_minutes) FROM daily_stats")
        hours = (rows[0][0] or 0) / 60 if rows else 0
        more = _t(lang, f" Zapisów mam z {hours:.0f} h jego pracy.", f" I have records of {hours:.0f} h of its work.") if hours >= 1 else ""
        return self._say8(lang,
            f"Obserwuję ten komputer od {_date(since, lang)}, czyli {_pl(days, 'dzień', 'dni', 'dni')}." + more,
            f"I have been watching this PC since {_date(since, lang)}: {days} day{'s' if days != 1 else ''}." + more,
            _t(lang, "  Wszystko leży na tym komputerze. Czego się już nauczyłem: zapytaj „co wiesz o moim komputerze”.",
               "  All of it stays on this PC. What I have learned so far: ask \"what do you know about my pc\"."))

    def _resp_pc_birthday(self, r: ParseResult, lang: str = "pl") -> List[str]:
        out = []
        inst = _reg("HKEY_LOCAL_MACHINE", r"SOFTWARE\Microsoft\Windows NT\CurrentVersion", "InstallDate")
        try:
            inst = int(inst) if inst else 0
        except (TypeError, ValueError):
            inst = 0
        if inst > 0:
            years = (time.time() - inst) / (365.25 * 86400)
            months = int(years * 12)
            if years < 1:
                ago = _t(lang, _pl(months, "miesiąc", "miesiące", "miesięcy") + " temu" if months else "w tym miesiącu",
                         f"{months} month{'s' if months != 1 else ''} ago" if months else "this month")
            else:
                ago = _t(lang, f"ok. {_pl(int(round(years)), 'rok', 'lata', 'lat')} temu", f"about {years:.0f} year{'s' if round(years) != 1 else ''} ago")
            out.append(_t(lang, f"  Windows zainstalowano tu {_date(inst, lang)} ({ago}). Duża aktualizacja Windows też potrafi przestawić tę datę.",
                          f"  Windows was installed here on {_date(inst, lang)} ({ago}). A big Windows update can reset this date too."))
            lt, it = time.localtime(), time.localtime(inst)
            if (lt.tm_mon, lt.tm_mday) == (it.tm_mon, it.tm_mday) and lt.tm_year > it.tm_year:
                out.append(_t(lang, "  Dziś rocznica instalacji. Wszystkiego dobrego! 🎂", "  Today is the anniversary. Happy birthday! 🎂"))
        try:
            from core.pc_insight import pc_age
            a = pc_age()
            if a.get("age") is not None:
                p = a["parts"]
                part = (a.get("cpu_name"), p.get("cpu")) if p.get("cpu") else (a.get("gpu_name"), p.get("gpu"))
                if part[1]:
                    out.append(_t(lang, f"  Najstarsza część, {part[0]}, wyszła w {part[1]} r.", f"  The oldest part, {part[0]}, came out in {part[1]}."))
        except Exception:
            pass
        if not out:
            return self._say8(lang, "Nie odczytałem ani daty instalacji Windows, ani wieku podzespołów.",
                              "I could read neither the Windows install date nor the age of the parts.")
        return self._say8(lang, "Dnia zakupu nie znam, ale są dwie daty, które widzę:",
                          "I do not know the day it was bought, but here are two dates I can see:", *out)

    def _resp_pc_records(self, r: ParseResult, lang: str = "pl") -> List[str]:
        rows = _rows("SELECT date_str, uptime_minutes, cpu_avg, ram_avg, gpu_temp_avg FROM daily_stats WHERE uptime_minutes > 0")
        if len(rows) < 2:
            return self._say8(lang, "Rekordy policzę, gdy zbiorę kilka dni zapisów. Liczę, gdy działa PC Workman.",
                              "I will count records once I have a few days of data. I record while PC Workman runs.")
        out = []
        d = max(rows, key=lambda x: x[1] or 0)
        out.append(_t(lang, f"  Najdłuższy dzień: {_day_str(d[0], lang)}, {d[1] / 60:.0f} h włączony.", f"  The longest day: {d[0]}, on for {d[1] / 60:.0f} h."))
        c = max(rows, key=lambda x: x[2] or 0)
        if c[2]:
            out.append(_t(lang, f"  Najbardziej pracowity: {_day_str(c[0], lang)}, procesor średnio {c[2]:.0f}%.", f"  The busiest: {c[0]}, processor {c[2]:.0f}% on average."))
        m = max(rows, key=lambda x: x[3] or 0)
        if m[3]:
            out.append(_t(lang, f"  Najwięcej RAM-u: {_day_str(m[0], lang)}, średnio {m[3]:.0f}%.", f"  The most RAM: {m[0]}, {m[3]:.0f}% on average."))
        g = max(rows, key=lambda x: x[4] or 0)
        if g[4] and g[4] > 0:
            out.append(_t(lang, f"  Najcieplejszy dla karty: {_day_str(g[0], lang)}, średnio {g[4]:.0f}°C.", f"  The warmest for the card: {g[0]}, {g[4]:.0f}°C on average."))
        return self._say8(lang, f"Rekordy tego komputera z {_pl(len(rows), 'dnia', 'dni', 'dni')} zapisów:",
                          f"This PC's records from {len(rows)} days of data:", *out)

    def _resp_app_most_used(self, r: ParseResult, lang: str = "pl") -> List[str]:
        con = _con()
        d = {}
        if con is not None:
            try:
                from core.learned_profile import daily_programs
                d = daily_programs(con, days=30, top=8)
            except Exception:
                d = {}
        daily = sorted(d.get("daily") or [], key=lambda x: (-x["days"], -x["ram_mb"]))[:4]
        if not daily:
            return self._say8(lang, "Za mało zapisów z ostatnich dni, żeby to powiedzieć. Zapytaj za kilka dni.",
                              "Too few records from the last days to tell. Ask in a few days.")
        names = ", ".join(x["name"] for x in daily)
        heavy = max(daily, key=lambda x: x["ram_mb"])
        return self._say8(lang,
            f"Codziennie (z {_pl(d.get('days') or 0, 'dnia', 'dni', 'dni')} zapisów) działają u Ciebie: {names}.",
            f"Every day (from {d.get('days') or 0} days of records) you run: {names}.",
            _t(lang, f"  Najwięcej pamięci z nich bierze {heavy['name']}: średnio {heavy['ram_mb']:.0f} MB.",
               f"  The one taking the most memory is {heavy['name']}: {heavy['ram_mb']:.0f} MB on average."),
            _t(lang, "  Godzin nie podam: przeglądarka to wiele procesów i ich czasy się sumują. Gry liczę osobno: zapytaj „w co najczęściej gram”.",
               "  I will not give hours: a browser is many processes and their times add up. Games are counted apart: ask \"what do i play most\"."))

    def _resp_pc_one_line(self, r: ParseResult, lang: str = "pl") -> List[str]:
        f = _facts()
        s = _score().get("total")
        bits = [x for x in (f.get("cpu_name"), f.get("gpu")) if x]
        if f.get("ram"):
            bits.append(f"{f['ram']} GB RAM")
        if not bits:
            return self._say8(lang, "Nie znam jeszcze podzespołów: skan sprzętu trwa chwilę po starcie. Zapytaj za minutę.",
                              "I do not know the parts yet: the hardware scan takes a moment after start. Ask in a minute.")
        health = _t(lang, f", zdrowie {s}/100", f", health {s}/100") if s is not None else ""
        return self._say8(lang, f"{', '.join(bits)}{health}.", f"{', '.join(bits)}{health}.")

    def _resp_pc_mood(self, r: ParseResult, lang: str = "pl") -> List[str]:
        sc = _score()
        total = sc.get("total")
        if total is None:
            return self._say8(lang, "Uczuć komputer nie ma, a do oceny jego formy brakuje mi jeszcze danych. Zapytaj za godzinę.",
                              "A PC has no feelings, and I still lack the data to judge its shape. Ask in an hour.")
        mood = (_t(lang, "jest w świetnej formie", "is in great shape") if total >= 85 else
                _t(lang, "ma się dobrze", "is doing well") if total >= 70 else
                _t(lang, "trochę narzeka", "grumbles a little") if total >= 50 else
                _t(lang, "potrzebuje uwagi", "needs some care"))
        parts = [p for p in sc.get("parts") or [] if p.get("score") is not None]
        worst = min(parts, key=lambda p: p["score"]) if parts else None
        more = ""
        if worst and worst["score"] < 100 and worst.get("key") in _PARTS:
            name = _PARTS[worst["key"]][0 if lang != "en" else 1]
            more = _t(lang, f"  Najbardziej narzeka na: {name} ({worst['score']}/100).", f"  What bothers it most: {name} ({worst['score']}/100).")
        return self._say8(lang, f"Uczuć nie ma, ale po liczbach {mood}: zdrowie {total}/100.",
                          f"It has no feelings, but by the numbers it {mood}: health {total}/100.",
                          more, "  [-> Health Report]")

    def _resp_power_count(self, r: ParseResult, lang: str = "pl") -> List[str]:
        now = time.time()
        try:
            from core.power_timeline import spans
            sp = spans(now - 30 * 86400, now, 35)
        except Exception:
            sp = None
        if sp is None:
            return self._say8(lang, "Nie odczytałem dziennika Windows.", "I could not read the Windows log.")
        sleeps = [s for s in sp if s.get("kind") == "sleep"]
        offs = [s for s in sp if s.get("kind") == "off"]
        crash = [s for s in sp if s.get("kind") == "crash"]
        slept = sum(max(0.0, s["end"] - (s.get("start") or s["end"])) for s in sleeps) / 3600
        return self._say8(lang,
            f"W 30 dniach (z dziennika Windows): {_pl(len(offs), 'wyłączenie', 'wyłączenia', 'wyłączeń')} i {_pl(len(sleeps), 'uśpienie', 'uśpienia', 'uśpień')}, razem {slept:.0f} h snu.",
            f"In 30 days (from the Windows log): {len(offs)} shutdown{'s' if len(offs) != 1 else ''} and {len(sleeps)} sleep{'s' if len(sleeps) != 1 else ''}, {slept:.0f} h asleep in all.",
            _t(lang, f"  Do tego {_pl(len(crash), 'nagłe wyłączenie', 'nagłe wyłączenia', 'nagłych wyłączeń')}.", f"  Plus {len(crash)} sudden shutdown{'s' if len(crash) != 1 else ''}.") if crash else "")

    # ── about the assistant ──────────────────────────────────────────────────
    def _resp_offline_ai(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "Działam bez internetu: myślę na tym komputerze, bez chmury, bez konta i bez wysyłania rozmów. Pytanie rozpoznają reguły i mały model zapisany w programie, a odpowiedź biorę z pomiarów tego komputera.",
            "I work without the internet: I think on this PC, with no cloud, no account and no conversations sent anywhere. Rules and a small model inside the program recognise the question, and the answer comes from this PC's measurements.",
            _t(lang, "  Internet przydaje się programowi do kilku rzeczy, np. sprawdzenia nowej wersji, testu połączenia i anonimowej telemetrii raz dziennie (domyślnie włączonej: modele podzespołów, wersja Windows i programu, kraj).",
               "  The program uses the internet for a few things, such as checking for a new version, the connection test and anonymous telemetry once a day (on by default: hardware models, Windows and app version, country)."),
            _t(lang, "  Jednym przełącznikiem w Ustawieniach wyłączysz całą sieć programu, a ja dalej będę działał.",
               "  One switch in Settings turns off all of the program's network use, and I keep working."),
            "  [-> Settings]")

    def _resp_learn_from_chat(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "Z rozmów zapamiętuję niewiele i tylko tutaj: historię pytań (możesz ją przejrzeć i skasować) i to, co sam powiesz o komputerze, np. że to laptop.",
            "From our chats I keep little, and only here: the history of questions (you can view and clear it) and what you tell me about the PC, such as that it is a laptop.",
            _t(lang, "  Uczę się za to z pomiarów: jaka jest norma tego komputera przy grze, pracy i w spoczynku.",
               "  What I really learn from is measurements: what is normal for this PC in games, at work and at idle."),
            _t(lang, "  Rozmowy nie trafiają do żadnego modelu w chmurze.", "  The chats do not go to any cloud model."),
            "  [-> Data viewer]")

    def _resp_limits(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang, "Czego nie zrobię:", "What I will not do:",
            _t(lang, "  • nie zmieniam niczego z czatu bez Twojego kliknięcia;", "  • change anything from the chat without your click;"),
            _t(lang, "  • nie widzę ekranu, kamery, plików ani przeglądarki;", "  • see your screen, camera, files or browser;"),
            _t(lang, "  • nie znam cen, pogody ani wiadomości, bo nie szukam w internecie;", "  • know prices, the weather or the news, because I do not search the internet;"),
            _t(lang, "  • nie podaję liczb, których nic nie zmierzyło: bez czujnika powiem „nie wiem”;", "  • give numbers nothing measured: without a sensor I say \"I do not know\";"),
            _t(lang, "  • nie piszę wypracowań ani kodu: znam się na tym komputerze i na Windows.", "  • write essays or code: I know this PC and Windows."),
            _t(lang, "  Pytaj za to o wszystko, co dotyczy tego komputera.", "  Ask me anything about this PC instead."))

    def _resp_how_smart(self, r: ParseResult, lang: str = "pl") -> List[str]:
        online = False
        try:
            from hck_gpt.engine.hybrid_engine import hybrid_engine
            online = bool(hybrid_engine.ollama_online)
        except Exception:
            pass
        return self._say8(lang,
            "Nie jestem dużym modelem językowym. Pytanie rozpoznają reguły i mały model, który działa na tym komputerze, a odpowiadam z pomiarów i z przygotowanej wiedzy.",
            "I am not a large language model. Rules and a small model running on this PC recognise the question, and I answer from measurements and prepared knowledge.",
            _t(lang, "  Dzięki temu nie zmyślam: czego nie wiem, tego nie udaję. Najmocniejszy jestem w tym, co dotyczy tego komputera.",
               "  That is why I do not make things up: what I do not know, I do not pretend to. I am strongest at what concerns this PC."),
            _t(lang, "  Przy luźniejszych pytaniach pomaga mi teraz lokalny model z Ollama." if online else
               "  Luźniejsze pytania może przejąć lokalny model z Ollama, jeśli go wybierzesz w Ustawieniach.",
               "  A local model in Ollama helps me with open-ended questions right now." if online else
               "  A local model in Ollama can take the open-ended questions, if you choose it in Settings."))

    def _resp_camera_mic(self, r: ParseResult, lang: str = "pl") -> List[str]:
        out = []
        try:
            from core.windows_state import allowed
            for what, pl, en in (("webcam", "kamery", "the camera"), ("microphone", "mikrofonu", "the microphone")):
                a = allowed(what)
                if a is not None:
                    out.append(_t(lang, f"  W Windows dostęp aplikacji do {pl} jest teraz {'włączony' if a else 'wyłączony'}.",
                                  f"  In Windows, app access to {en} is {'on' if a else 'off'} right now."))
        except Exception:
            pass
        if out:
            out.append(_t(lang, "  Zmienisz to w Ustawieniach > Prywatność i zabezpieczenia.", "  Change it in Settings > Privacy & security."))
        return self._say8(lang, "Nie. PC Workman nie używa kamery ani mikrofonu i nie nagrywa ekranu.",
                          "No. PC Workman does not use the camera or the microphone and does not record the screen.", *out)

    def _resp_user_name(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang, "Nie znam Twojego imienia: nie czytam konta Windows ani plików. Za to Twój komputer znam całkiem dobrze.",
                          "I do not know your name: I do not read the Windows account or your files. Your PC, though, I know quite well.")

    def _resp_doing_now(self, r: ParseResult, lang: str = "pl") -> List[str]:
        n = _now_load()
        if "cpu" not in n:
            return self._say8(lang, "Pilnuję czujników tego komputera.", "Watching this PC's sensors.")
        gpu = _t(lang, f", karta {n['gpu_temp']:.0f}°C", f", the card at {n['gpu_temp']:.0f}°C") if n.get("gpu_temp") else ""
        top = _t(lang, f"  Najwięcej bierze teraz {n['top'][0]} ({n['top'][1]:.0f}% procesora).", f"  The most right now goes to {n['top'][0]} ({n['top'][1]:.0f}% CPU).") if n.get("top") else ""
        return self._say8(lang, f"Pilnuję czujników. Teraz: procesor {n['cpu']:.0f}%, RAM {n['ram']:.0f}%{gpu}.",
                          f"Watching the sensors. Right now: processor {n['cpu']:.0f}%, RAM {n['ram']:.0f}%{gpu}.", top)

    def _resp_chat_count(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import json
        n, first = 0, None
        try:
            from ui.components.data_viewer import chat_log_path
            with open(chat_log_path(), encoding="utf-8", errors="replace") as f:
                for line in f:
                    if not line.strip():
                        continue
                    n += 1
                    if first is None:
                        try:
                            first = float(json.loads(line).get("ts") or 0) or None
                        except Exception:
                            pass
        except OSError:
            pass
        if not n:
            return self._say8(lang, "To nasza pierwsza rozmowa, przynajmniej w zapisach. Miło mi! 🙂",
                              "This is our first chat, at least in the records. Nice to meet you! 🙂")
        since = _t(lang, f" od {_date(first, lang)}", f" since {_date(first, lang)}") if first else ""
        return self._say8(lang, f"Mam zapisanych {_pl(n, 'pytanie', 'pytania', 'pytań')}{since}.",
                          f"I have {n} question{'s' if n != 1 else ''} on record{since}.",
                          _t(lang, "  Leżą tylko na tym komputerze: przejrzysz je i wyczyścisz w [-> Data viewer].",
                             "  They stay on this PC only: view and clear them in [-> Data viewer]."))

    def _resp_can_shutdown(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "Z czatu nie wyłączam ani nie restartuję komputera: to robisz sam, żeby nic nie zniknęło bez zapisu.",
            "I do not shut down or restart the PC from the chat: you do that yourself, so nothing unsaved is lost.",
            _t(lang, "  Od razu: Start > Zasilanie. Z opóźnieniem: Win+R i shutdown /s /t 3600 (za godzinę), a anulujesz to poleceniem shutdown /a.",
               "  Right away: Start > Power. Later: Win+R and shutdown /s /t 3600 (in an hour), and shutdown /a cancels it."))

    def _resp_trust(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang, "Lepiej sprawdzać niż wierzyć na słowo, więc to, co możesz sprawdzić:",
                          "Better to check than to take my word for it, so here is what you can check:",
            _t(lang, "  • kod jest otwarty (GPL-3.0), każdy może go przeczytać;", "  • the code is open (GPL-3.0), anyone can read it;"),
            _t(lang, "  • nic nie zmieniam bez Twojego kliknięcia, a automatyczne działania są domyślnie wyłączone i trafiają do dziennika aktywności;",
               "  • nothing changes without your click, and automatic actions are off by default and go into the activity log;"),
            _t(lang, "  • anonimowa telemetria jest domyślnie włączona; co wysyła, widzisz w Ustawieniach, gdzie ją wyłączysz;",
               "  • anonymous telemetry is on by default; what it sends is shown in Settings, where you can turn it off;"),
            _t(lang, "  • dane leżą w zwykłych plikach na tym komputerze.", "  • the data lives in plain files on this PC."),
            "  [-> pcworkman.dev]")

    def _resp_platforms(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "Tylko Windows 10 i 11. Czytam czujniki i dziennik Windows, a na macOS i Linuksie wyglądają zupełnie inaczej.",
            "Windows 10 and 11 only. I read Windows' sensors and event log, and on macOS and Linux they look completely different.")

    def _resp_app_size(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import sys

        def size(path):
            total = 0
            for root, _dirs, files in os.walk(path):
                for f in files:
                    try:
                        total += os.path.getsize(os.path.join(root, f))
                    except OSError:
                        pass
            return total
        data = prog = 0
        try:
            from utils.paths import APP_DIR
            data = size(APP_DIR)
        except Exception:
            pass
        if getattr(sys, "frozen", False):
            prog = size(os.path.dirname(sys.executable))
        mb = data / 1024 ** 2
        more = _t(lang, f"  Sam program razem z danymi obok: {prog / 1024 ** 2:.0f} MB.", f"  The program itself, with the data next to it: {prog / 1024 ** 2:.0f} MB.") if prog else ""
        return self._say8(lang,
            f"Dane PC Workman (historia, ustawienia, dzienniki) zajmują tu {_num(mb, lang)} MB.",
            f"PC Workman's data (history, settings, logs) takes {_num(mb, lang)} MB here.",
            more,
            _t(lang, "  Najdrobniejsze zapisy program sam przycina z czasem, zostają podsumowania godzin i dni.",
               "  The finest records are trimmed by the program over time; hourly and daily summaries stay."))

    def _resp_uninstall(self, r: ParseResult, lang: str = "pl") -> List[str]:
        where = ""
        try:
            from utils.paths import APP_DIR
            where = _t(lang, f"  Dane (historia, ustawienia) leżą w: {APP_DIR}. Usuń ten folder, jeśli nie chcesz ich zostawiać.",
                       f"  The data (history, settings) lives in: {APP_DIR}. Delete that folder if you do not want to keep it.")
        except Exception:
            pass
        return self._say8(lang,
            "Ustawienia > Aplikacje > Zainstalowane aplikacje > PC Workman > Odinstaluj. Wersję przenośną po prostu usuwasz razem z folderem.",
            "Settings > Apps > Installed apps > PC Workman > Uninstall. The portable version you simply delete with its folder.",
            where,
            _t(lang, "  Jeśli coś nie działało, napisz, co: każde zgłoszenie czytam.", "  If something did not work, tell us what: every report is read."))

    def _resp_languages(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang, "Mówię po polsku i po angielsku. Pytać możesz w obu, a język programu zmienisz w Ustawieniach.",
                          "I speak Polish and English. You can ask in either, and the program's language is in Settings.")

    def _resp_fav_game(self, r: ParseResult, lang: str = "pl") -> List[str]:
        rows = []
        try:
            from hck_gpt import talk
            rows = talk.game_rows()
        except Exception:
            pass
        if rows:
            g = rows[0]
            return self._say8(lang,
                f"Sam nie gram, ale patrzę, w co gra ten komputer. Najczęściej w ostatnich 30 dniach: {g['name']} ({_dur(g['minutes'], lang)}).",
                f"I do not play myself, but I watch what this PC plays. The most in the last 30 days: {g['name']} ({_dur(g['minutes'], lang)}).")
        return self._say8(lang, "Sam nie gram, a w ostatnich 30 dniach nie widziałem tu gier. Jak coś odpalisz, zapamiętam.",
                          "I do not play myself, and I have seen no games here in the last 30 days. Start one and I will remember.")

    def _resp_streaming_ok(self, r: ParseResult, lang: str = "pl") -> List[str]:
        gpu = ""
        try:
            from hck_gpt.responses.r_everyday6 import known_hw
            gpu = str(known_hw().get("gpu_model") or "")
        except Exception:
            pass
        low = gpu.lower()
        if "rtx" in low or "gtx 16" in low:
            enc = _t(lang, f"  {gpu} ma sprzętowy koder NVENC: stream liczy karta, a procesor prawie tego nie czuje. Do 1080p to zwykle wystarcza.",
                     f"  {gpu} has the NVENC hardware encoder: the card encodes the stream and the processor hardly notices. Usually enough for 1080p.")
        elif "radeon" in low or re.search(r"\brx ?\d", low):
            enc = _t(lang, f"  {gpu} ma sprzętowy koder AMF: w OBS wybierz go zamiast kodowania procesorem.",
                     f"  {gpu} has the AMF hardware encoder: pick it in OBS instead of CPU encoding.")
        elif gpu:
            enc = _t(lang, f"  Karta: {gpu}. Sprawdź w OBS, czy oferuje koder sprzętowy; bez niego stream obciąży procesor.",
                     f"  Card: {gpu}. Check in OBS whether it offers a hardware encoder; without it the stream loads the processor.")
        else:
            enc = _t(lang, "  Nie znam jeszcze karty: skan sprzętu trwa chwilę po starcie.", "  I do not know the card yet: the hardware scan takes a moment after start.")
        return self._say8(lang, "Do streamu liczą się dwie rzeczy: koder w karcie i wysyłanie łącza.",
                          "Two things matter for streaming: the encoder in the card and the upload speed.",
                          enc,
                          _t(lang, "  Wysyłania nie zmierzę stąd: na 1080p potrzeba ok. 6 Mb/s uploadu.",
                             "  I cannot measure the upload from here: 1080p needs about 6 Mb/s of upload."))

    def _resp_vpn_advice(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "VPN chroni na publicznym Wi-Fi i ukrywa Twój adres przed stronami. W grach zwykle podnosi ping, bo ruch idzie dłuższą drogą.",
            "A VPN protects you on public Wi-Fi and hides your address from websites. In games it usually raises ping, because traffic takes a longer road.",
            _t(lang, "  Dostawców nie oceniam, bo nie widzę ich z komputera. Darmowe VPN-y często zarabiają na danych.",
               "  I do not rate providers, I cannot see them from the PC. Free VPNs often make money on data."))

    # ── what nobody can know from inside a PC ────────────────────────────────
    def _resp_browsing_history(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "Nie wiem i nie chcę wiedzieć: PC Workman nie czyta przeglądarki, historii stron ani tego, co piszesz.",
            "I do not know and do not want to: PC Workman does not read the browser, the history of sites or what you type.",
            _t(lang, "  Widzę tylko, ile pamięci i procesora brała przeglądarka jako program. Historię stron masz w samej przeglądarce: Ctrl+H.",
               "  I only see how much memory and CPU the browser took as a program. The history of sites is in the browser itself: Ctrl+H."))

    def _resp_pc_lifespan(self, r: ParseResult, lang: str = "pl") -> List[str]:
        out, bad = [], False
        try:
            from core.pc_insight import disks
            ds = disks()
            if ds:
                sick = [d for d in ds if d.get("health") and d["health"].lower() != "healthy"]
                bad |= bool(sick)
                out.append(_t(lang, "  • Dyski: " + (", ".join(f"{d['name']}: {d['health']}" for d in sick) if sick else "wszystkie zgłaszają dobry stan."),
                              "  • Drives: " + (", ".join(f"{d['name']}: {d['health']}" for d in sick) if sick else "all report a healthy state.")))
        except Exception:
            pass
        try:
            from core.pc_insight import hardware_errors
            e = hardware_errors()
            if e.get("ok"):
                bad |= (e["whea"] or 0) >= 2 or (e["bsod"] or 0) >= 1
                out.append(_t(lang, f"  • Dziennik Windows z 30 dni: błędy sprzętu {e['whea']}, niebieskie ekrany {e['bsod']}.",
                              f"  • Windows log, 30 days: hardware errors {e['whea']}, blue screens {e['bsod']}."))
        except Exception:
            pass
        try:
            from core.pc_insight import gaming_profile
            gp = gaming_profile()
            if gp.get("gpu_temp_max"):
                bad |= gp["gpu_temp_max"] >= 88
                out.append(_t(lang, f"  • Karta w grach najwyżej {gp['gpu_temp_max']:.0f}°C.", f"  • The card in games at most {gp['gpu_temp_max']:.0f}°C."))
        except Exception:
            pass
        end = ""
        if out:
            end = (_t(lang, "  Coś warto sprawdzić: zapytaj „czy mój komputer jest stabilny”.", "  Something is worth a look: ask \"is my pc stable\".") if bad else
                   _t(lang, "  Teraz nic nie zapowiada awarii.", "  Right now nothing points to a failure."))
        return self._say8(lang,
            "Tego nikt nie przewidzi co do dnia, a ja nie zgaduję. Widzę za to sygnały, które zwykle zapowiadają kłopoty:" if out else
            "Tego nikt nie przewidzi co do dnia, a ja nie zgaduję. Sygnałów ostrzegawczych (dyski, dziennik Windows) jeszcze nie odczytałem.",
            "Nobody can predict that to the day, and I do not guess. What I can see are the signs that usually come before trouble:" if out else
            "Nobody can predict that to the day, and I do not guess. I have not read the warning signs (drives, Windows log) yet.",
            *out, end)

    def _resp_device_status(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """B8: Device Manager's error codes, read now through WMI (no admin)."""
        from core import device_problems as dp
        data = dp.scan()
        lg = "pl" if lang == "pl" else "en"
        if not data.get("ok"):
            return self._say8(lang, "Nie udało się teraz odczytać listy urządzeń z Windows. Otwórz Menedżer urządzeń: urządzenie z problemem ma żółty trójkąt.",
                              "I could not read the device list from Windows right now. Open Device Manager: a device with a problem has a yellow triangle.",
                              "  [-> Device Manager]")
        bad = dp.broken(data)
        out = self._say8(lang, dp.summary(data, "pl"), dp.summary(data, "en"))
        for it in bad[:6]:
            w, s = dp.explain(it["code"], lg)
            out.append(_t(lang, f"  • {it['name']} (kod {it['code']}): {w}", f"  • {it['name']} (code {it['code']}): {w}"))
            out.append(_t(lang, f"    Krok: {s}", f"    Step: {s}"))
        off = dp.off_by_choice(data)
        if off:
            out.append(_t(lang, f"  Wyłączone celowo w Menedżerze urządzeń: {len(off)} (to nie usterka).",
                          f"  Turned off on purpose in Device Manager: {len(off)} (not a fault)."))
        if bad:
            out.append("  [-> Device Manager]")
        return out

    def _resp_warranty(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say8(lang,
            "Tego z komputera nie odczytam: gwarancja zależy od daty zakupu i sprzedawcy, a nie od sprzętu.",
            "I cannot read that from the PC: the warranty depends on the purchase date and the seller, not on the hardware.",
            _t(lang, "  Sprawdzisz ją na fakturze albo na stronie producenta po numerze seryjnym (naklejka, BIOS, albo w PowerShell: Get-CimInstance Win32_BIOS). Nie wklejaj go publicznie.",
               "  Check the invoice, or the maker's site with the serial number (sticker, BIOS, or in PowerShell: Get-CimInstance Win32_BIOS). Do not post it publicly."))

