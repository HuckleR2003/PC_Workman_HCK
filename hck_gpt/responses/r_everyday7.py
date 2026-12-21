"""hck_gpt.responses.r_everyday7 - answers for intents/everyday7_rules.py (2026-12-19).

Small facts about this PC, requests of one word, shopping with a number in it,
sums, and small talk (hck_gpt/talk.py, hck_gpt/calc.py). Everything is read
here, nothing is fetched, and nothing is changed from the chat.
"""
from __future__ import annotations

import re

from hck_gpt.responses.common import List, ParseResult, _t


def _raw(r) -> str:
    from hck_gpt.intents.semantic_rules import _fold
    return _fold(r.raw_text or "")


# the page where each finding is looked after
_WHERE = {"hw_errors": "Health Report", "xmp_off": "XMP guide", "ram_small": "Upgrade Readiness",
          "gpu_driver": "Driver Center", "firewall_off": "Windows Security"}


class MoreEverydayResponses7:

    def _say7(self, lang, pl, en, *more) -> List[str]:
        return [f"{self.PREFIX} " + _t(lang, pl, en)] + [x for x in more if x]

    # ── the choice behind the button "Optimization" ─────────────────────────
    def _resp_optimize_menu(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.optimize_menu import menu_lines
        return menu_lines(lang)

    def _resp_optimize_more(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.optimize_menu import more_lines
        return more_lines(lang)

    # ── small talk, riddles, sums ────────────────────────────────────────────
    def _resp_talk(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt import talk
        entry = talk.find(_raw(r) or (r.raw_text or "").strip())
        if entry is None:
            return self._resp_small_talk(r, lang)
        lines = talk.quiz_start(lang) if entry == "quiz" else talk.answer(entry, lang)
        return [f"{self.PREFIX} {lines[0]}", *lines[1:]]

    def _resp_quiz_answer(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt import talk
        lines = talk.quiz_check(_raw(r), lang)
        return [f"{self.PREFIX} {lines[0]}", *lines[1:]]

    def _resp_calc(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.calc import solve
        got = solve(r.raw_text or "")
        if not got:
            return self._say7(lang, "Tego nie policzę. Umiem proste działania, procenty i jednostki.",
                              "I cannot work that out. I do simple sums, percentages and units.")
        more = ""
        if "TB" in got[0] + got[1]:
            more = _t(lang, "  Windows liczy po 1024, dlatego dysk 1 TB pokazuje jako 931 GB.",
                      "  Windows counts by 1024, which is why it shows a 1 TB drive as 931 GB.")
        result = got[1].replace(".", ",") if lang != "en" else got[1]
        return self._say7(lang, f"{got[0]} = {result}", f"{got[0]} = {result}", more)

    # ── facts about this PC ──────────────────────────────────────────────────
    def _resp_pc_name(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import platform
        return self._say7(lang, f"Ten komputer nazywa się {platform.node()}. Tak widzą go inne urządzenia w sieci.",
                          f"This PC is called {platform.node()}. That is how other devices on the network see it.",
                          _t(lang, "  Zmienisz to w Ustawienia > System > Informacje > „Zmień nazwę tego komputera”.",
                             "  Change it in Settings > System > About > \"Rename this PC\"."))

    @staticmethod
    def _nets() -> list:
        """[(name, is it Wi-Fi, address, Mb/s)] of the connections that are up."""
        import ipaddress
        import psutil
        up, out = psutil.net_if_stats(), []
        for name, addrs in psutil.net_if_addrs().items():
            st = up.get(name)
            if not st or not st.isup or re.search(
                    r"(?i)loopback|vethernet|virtual|vmware|bluetooth|tailscale|wsl", name):
                continue
            for a in addrs:
                try:
                    ip = ipaddress.ip_address(a.address)
                except ValueError:
                    continue
                if ip.version == 4 and not ip.is_loopback and not ip.is_link_local:
                    out.append((name, bool(re.search(r"(?i)wi-?fi|wlan|wireless|bezprzew", name)), a.address, st.speed))
        return out

    def _no_net7(self, lang) -> List[str]:
        return self._say7(lang, "Nie widzę teraz połączenia z siecią.", "I do not see a network connection right now.")

    def _resp_my_ip(self, r: ParseResult, lang: str = "pl") -> List[str]:
        nets = self._nets()
        if not nets:
            return self._no_net7(lang)
        return self._say7(lang, "Adres tego komputera w Twojej sieci:", "This PC's address in your own network:",
                          *[f"  {n[0]}: {n[2]}" for n in nets],
                          _t(lang, "  Adres publiczny nadaje dostawca i widzą go strony internetowe. Nie sprawdzam go, bo musiałbym zapytać obcy serwer.",
                             "  The public address comes from your provider and web pages see it. I do not check it, that would mean asking someone else's server."))

    def _resp_wifi_or_cable(self, r: ParseResult, lang: str = "pl") -> List[str]:
        nets = self._nets()
        if not nets:
            return self._no_net7(lang)
        rows = [f"  {n[0]}: " + ("Wi-Fi" if n[1] else _t(lang, "kabel", "cable")) + (f", {n[3]} Mb/s" if n[3] else "") for n in nets]
        wifi = all(n[1] for n in nets)
        return self._say7(lang, "Jesteś na Wi-Fi." if wifi else "Jesteś na kablu.",
                          "You are on Wi-Fi." if wifi else "You are on a cable.", *rows,
                          _t(lang, "  Do gier online kabel daje równiejszy ping.", "  For online games a cable gives a steadier ping.") if wifi else "")

    def _resp_has_bluetooth(self, r: ParseResult, lang: str = "pl") -> List[str]:
        n = 0
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Services\BTHUSB\Enum") as k:
                n = int(winreg.QueryValueEx(k, "Count")[0])
        except (OSError, ImportError, ValueError):
            pass
        if n:
            return self._say7(lang, "Tak, Bluetooth jest i działa. Urządzenie dodasz w Ustawienia > Bluetooth i urządzenia.",
                              "Yes, there is Bluetooth and it works. Add a device in Settings > Bluetooth & devices.")
        return self._say7(lang, "Nie widzę działającego Bluetootha.", "I do not see a working Bluetooth adapter.",
                          _t(lang, "  Płyta bez Wi-Fi zwykle go nie ma. Wystarczy mały adapter USB: wtykasz i działa.",
                             "  A board without Wi-Fi usually has none. A small USB adapter is enough: plug it in and it works."))

    def _resp_process_count(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import psutil
        n = len(psutil.pids())
        return self._say7(lang, f"Liczba działających teraz procesów: {n}.", f"{n} processes are running now.",
                          _t(lang, "  150-300 to norma w Windows 11. Sama liczba niczego nie spowalnia, robią to pojedyncze duże.",
                             "  150-300 is normal for Windows 11. The number itself slows nothing down, single large ones do."),
                          "  [-> Process Center]")

    def _resp_gpu_release(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import time
        from core import hardware_compat as hc
        from hck_gpt.responses.r_everyday6 import _gpu_name
        rec = hc.identify_gpu(_raw(r)) or hc.identify_gpu(_gpu_name() or "")
        if not rec or not rec.get("year"):
            return self._resp_hw_gpu(r, lang)
        age = time.localtime().tm_year - int(rec["year"])
        years = "rok" if age == 1 else "lata" if age in (2, 3, 4) else "lat"
        return self._say7(lang, f"{rec['label']} jest na rynku od {rec['year']} roku" + (f", czyli około {age} {years}." if age > 0 else "."),
                          f"{rec['label']} has been on the market since {rec['year']}" + (f", about {age} year{'s' if age != 1 else ''}." if age > 0 else "."),
                          _t(lang, "  Wiek mówi mniej niż obciążenie: zapytaj „czy warto wymienić kartę”.",
                             "  Age says less than load: ask \"is it worth replacing my card\"."))

    def _resp_gpu_busy(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.responses.r_everyday6 import _gpu_name
        load, temp = self._gpu_now7()
        name = re.sub(r"(?i)nvidia |amd ", "", _gpu_name() or _t(lang, "Karta", "The card"))
        if load is None:
            return self._say7(lang, "Nie mam teraz odczytu obciążenia karty. Zapytaj za chwilę.",
                              "I have no reading of the card's load right now. Ask in a moment.")
        t = f", {temp:.0f}°C" if temp else ""
        if load < 10:
            return self._say7(lang, f"Odpoczywa: {name} {load:.0f}%{t}. Na pulpicie tak ma być.",
                              f"It is resting: {name} {load:.0f}%{t}. On the desktop that is how it should be.")
        if load < 60:
            return self._say7(lang, f"Pracuje spokojnie: {name} {load:.0f}%{t}.", f"It works at an easy pace: {name} {load:.0f}%{t}.")
        return self._say7(lang, f"Nie nudzi się: {name} {load:.0f}%{t}.", f"It is anything but idle: {name} {load:.0f}%{t}.",
                          _t(lang, "  W grze to dobrze: karta daje z siebie wszystko.", "  In a game that is good: the card gives all it has."))

    @staticmethod
    def _gpu_now7():
        """(load %, °C) or (None, None). Nothing is guessed."""
        try:
            from hck_gpt.data.live_sensors import snapshot
            s = snapshot() or {}
        except Exception:
            s = {}
        load, temp = s.get("gpu_load"), s.get("gpu_temp")
        return (float(load) if isinstance(load, (int, float)) and load >= 0 else None,
                float(temp) if isinstance(temp, (int, float)) and temp > 0 else None)

    def _resp_pc_now(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import psutil
        cpu, mem = psutil.cpu_percent(0.3), psutil.virtual_memory().percent
        out = self._say7(lang, f"Procesor {cpu:.0f}%, pamięć {mem:.0f}%.", f"Processor {cpu:.0f}%, memory {mem:.0f}%.")
        try:
            out += [x for x in self._resp_top_resource_hog(r, lang)[1:6] if x.strip()]
        except Exception:
            pass
        return out

    def _resp_hottest_day(self, r: ParseResult, lang: str = "pl") -> List[str]:
        rows = []
        try:
            from hck_stats_engine.db_manager import db_manager
            rows = db_manager.get_connection().execute(
                "SELECT date_str, MAX(gpu_temp) m FROM deepmonitor_snapshots WHERE gpu_temp BETWEEN 20 AND 115 "
                "GROUP BY date_str ORDER BY m DESC, date_str DESC LIMIT 3").fetchall()
        except Exception:
            pass
        if not rows:
            return self._say7(lang, "Nie mam jeszcze zapisanych temperatur z kilku dni.", "I do not have several days of temperatures yet.")

        def day(d):
            return ".".join(reversed(d.split("-"))) if lang != "en" else d
        return self._say7(lang, f"Najcieplej było {day(rows[0][0])}: karta doszła do {rows[0][1]:.0f}°C.",
                          f"The warmest day was {day(rows[0][0])}: the card reached {rows[0][1]:.0f}°C.",
                          (_t(lang, "  Potem: ", "  Then: ") + ", ".join(f"{day(d)} ({m:.0f}°C)" for d, m in rows[1:]) + ".") if len(rows) > 1 else "",
                          _t(lang, "  Liczę z pomiarów, które mam zapisane. Karty pracują normalnie do ok. 83°C.",
                             "  Counted from the measurements I keep. Cards normally work up to about 83°C."))

    # ── games ────────────────────────────────────────────────────────────────
    def _resp_i_play(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt import game_check as gc
        from hck_gpt import talk
        name = (gc.find_game(_raw(r)) or {}).get("name") or ""
        row = next((g for g in talk.game_rows() if g["name"].lower() == name.lower()), None)
        if row:
            h = f"{row['minutes'] / 60:.0f}"
            return self._say7(lang, f"{name}: w tym miesiącu {h} h. Miłej gry!", f"{name}: {h} h this month. Enjoy!",
                              _t(lang, "  Po wszystkim zapytaj „jak poszła gra”, powiem, co ograniczało FPS. Liczby na wierzchu gry: [-> Gaming]",
                                 "  Afterwards ask \"how did the game go\" and I will tell you what held FPS back. Numbers on top of the game: [-> Gaming]"))
        return self._say7(lang, f"{name}, dobry wybór. Miłej gry!", f"{name}, good choice. Enjoy!",
                          _t(lang, f"  Przypatrzę się, jak radzi sobie komputer. Chcesz wiedzieć wcześniej: „pójdzie mi {name}?”. Liczby na wierzchu: [-> Gaming]",
                             f"  I will watch how the PC copes. To know beforehand: \"can I run {name}?\". Numbers on top: [-> Gaming]"))

    def _resp_too_much_play(self, r: ParseResult, lang: str = "pl") -> List[str]:
        got = [x for x in self._resp_history_games(r, lang) if x.strip()][:3]
        return self._say7(lang, "To Twój czas i sam wiesz najlepiej. Mam takie liczby:", "It is your time and you know best. The numbers I have:",
                          *["  " + x.replace(self.PREFIX, "").strip() for x in got],
                          _t(lang, "  Komputerowi to nie szkodzi. Ty rób przerwę co godzinę: oczy i plecy podziękują.",
                             "  The PC does not mind. Take a break every hour yourself: your eyes and back will thank you."))

    def _resp_last_fps(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say7(lang, "FPS z ostatniej gry nie mam: zapisuję je tylko wtedy, gdy o to poprosisz.",
                          "I have no FPS of your last game: I only record it when you ask.",
                          _t(lang, "  Przed grą napisz „zacznij nagrywanie”, po grze „zakończ nagrywanie”. Dostaniesz średnią i najgorsze momenty.",
                             "  Type \"start recording\" before the game and \"stop recording\" after it. You will get the average and the worst moments."),
                          _t(lang, "  Na żywo pokaże je nakładka: [-> Gaming]", "  The overlay shows it live: [-> Gaming]"))

    def _resp_card_resolution(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt import game_check as gc
        from hck_gpt.responses.r_everyday6 import _gpu_name
        name, raw = _gpu_name() or "", _raw(r)
        p = gc.gpu_power(name) if name else 0
        if not p:
            return self._say7(lang, "Nie znam jeszcze mocy Twojej karty, więc nie będę zgadywać.", "I do not know your card's power yet, so I will not guess.")
        if p >= gc.gpu_power("rtx 4070 ti"):
            best, pl, en = "4K", "4K, 27-32 cale, 120 Hz i więcej", "4K, 27-32 inches, 120 Hz or more"
        elif p >= gc.gpu_power("rtx 3060 ti"):
            best, pl, en = "1440p", "1440p, 27 cali, 144-180 Hz", "1440p, 27 inches, 144-180 Hz"
        else:
            best, pl, en = "1080p", "1080p, 24 cale, 144 Hz", "1080p, 24 inches, 144 Hz"
        short = re.sub(r"(?i)nvidia |amd ", "", name)
        if re.search(r"\b(4k|2160p)\b", raw) and best != "4K":
            out = self._say7(lang, f"Do nowych gier nie: {short} jest na to za słaba. Filmy, pulpit i starsze gry pójdą w 4K dobrze.",
                             f"Not for new games: {short} is too weak for that. Films, the desktop and older games will be fine in 4K.",
                             _t(lang, f"  Najlepiej pasuje do niej {pl}.", f"  Its best match is {en}."))
        else:
            out = self._say7(lang, f"{short} pasuje najlepiej do {best}: {pl}.", f"{short} suits {best} best: {en}.")
        out.append(_t(lang, "  Weź FreeSync albo G-Sync: wyrównuje obraz, gdy FPS skacze. Konkretną grę sprawdzę: „pójdzie mi Cyberpunk w 1440p?”.",
                      "  Take one with FreeSync or G-Sync: it evens the picture when FPS jumps. I can check a game: \"can I run Cyberpunk in 1440p?\"."))
        return out

    def _budget_steps(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """The amount, then what this PC needs first: a budget without a first
        step answered nothing (2026-12-19). For _resp_upgrade_budget; [] when unknown."""
        tips = []
        try:
            from core.upgrade_advice import advise, gather
            tips = advise(*gather(), lang=lang)
        except Exception:
            pass
        if not tips:
            return []
        m = re.search(r"(\d{2,5}) ?(zl\w*|pln|usd|eur\w*|dollars?|bucks|pounds|funtow|\$|€)?", _raw(r))
        if m:
            unit = {"zl": "zł", "zlotych": "zł", "dollar": "$", "dollars": "$", "usd": "$"}.get(m[2] or "", m[2] or "")
            money = f"${m[1]}" if unit == "$" else f"{m[1]} {unit}".strip()
            head = _t(lang, f"Za {money}" + " zacznij od tego, czego brakuje tu najbardziej:", f"With {money}" + " start with what is missing here the most:")
        else:
            head = _t(lang, "Tu brakuje najbardziej:", "What is missing here the most:")
        return [f"{self.PREFIX} {head}"] + [f"  {i}. {x['title']}. {x['why']}" for i, x in enumerate(tips[:2], 1)] + [
            _t(lang, "  Cen nie znam, działam bez internetu: sprawdź je w sklepie. Czy część pasuje, powiem od razu: „czy pasuje ...?”.",
               "  I do not know prices, I work offline: check them in a shop. Whether a part fits I can say at once: \"does ... fit?\".")]

    # ── shopping ─────────────────────────────────────────────────────────────
    def _resp_cooler_pick(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core import hardware_compat as hc
        cpu = (hc.current_platform() or {}).get("cpu") or {}
        w, name, sock = cpu.get("tdp") or 0, cpu.get("label") or "", cpu.get("socket") or ""
        if not w:
            return self._say7(lang, "Zwykła wieża 120 mm pasuje do większości procesorów. Nie znam jeszcze Twojego, zapytaj za chwilę.",
                              "A plain 120 mm tower suits most processors. I do not know yours yet, ask in a moment.")
        if w <= 95:
            pl, en = "wystarczy zwykła wieża z jednym wentylatorem 120 mm", "a plain tower with one 120 mm fan is enough"
        elif w <= 130:
            pl, en = "weź dużą wieżę z dwoma wentylatorami", "take a large tower with two fans"
        else:
            pl, en = "weź największą wieżę albo AIO 280-360 mm", "take the largest tower or a 280-360 mm AIO"
        return self._say7(lang, f"{name} ({w} W): {pl}.", f"{name} ({w} W): {en}.",
                          _t(lang, f"  Sprawdź dwie rzeczy: mocowanie {sock} w zestawie i wysokość, jaką mieści obudowa.",
                             f"  Check two things: a {sock} bracket in the box and the height your case takes."),
                          _t(lang, "  Zanim kupisz: kurz i stara pasta potrafią kosztować 10°C. Zapytaj „czy procesor się przegrzewa”.",
                             "  Before you buy: dust and old paste can cost 10°C. Ask \"is my cpu overheating\"."))

    # ── one word, or everything at once ──────────────────────────────────────
    def _found7(self, lang, low=1, high=2) -> list:
        """[(finding, its sentence)], worst first; what the user ignored is left out."""
        from core.pc_insight import findings
        out = []
        for f in findings(deep=True):
            if low <= (f.get("sev") or 0) <= high and not f.get("ignored"):
                try:
                    out.append((f, self._finding_text(f, lang)))
                except Exception:
                    continue
        return out

    @staticmethod
    def _page7(f) -> str:
        page = _WHERE.get(f.get("code"))
        return f" [-> {page}]" if page else ""

    def _all_good7(self, lang) -> List[str]:
        return self._say7(lang, "Nie znalazłem nic, co trzeba poprawić. Najlepsza rada: kopia ważnych plików na drugim dysku, bo tego nie naprawi żaden program.",
                          "I found nothing to fix. The best advice: a copy of important files on another drive, no program can repair that.")

    def _resp_one_tip(self, r: ParseResult, lang: str = "pl") -> List[str]:
        got = self._found7(lang)
        if not got:
            return self._all_good7(lang)
        f, text = next((x for x in got if x[0].get("code") != "hw_errors"), got[0])
        return self._say7(lang, "Jedna rada na dziś:", "One tip for today:", f"  {text}{self._page7(f)}",
                          _t(lang, "  Więcej: „co ulepszyć” albo „jak przyspieszyć komputer”.",
                             "  More: \"what should I upgrade\" or \"how do I speed up my pc\"."))

    def _resp_biggest_problem(self, r: ParseResult, lang: str = "pl") -> List[str]:
        got = self._found7(lang)
        if not got:
            return self._all_good7(lang)
        out = self._say7(lang, "Najważniejsze teraz:", "The most important now:", f"  {got[0][1]}{self._page7(got[0][0])}")
        if len(got) > 1:
            out += [_t(lang, "  Potem:", "  Then:")] + [f"  · {t}{self._page7(f)}" for f, t in got[1:3]]
        return out

    def _resp_works_well(self, r: ParseResult, lang: str = "pl") -> List[str]:
        good = [t for _f, t in self._found7(lang, 0, 0)]
        if not good:
            return self._say7(lang, "Za mało jeszcze zmierzyłem, żeby chwalić. Zapytaj za dzień lub dwa.",
                              "I have not measured enough to praise yet. Ask in a day or two.")
        return self._say7(lang, "To działa dobrze:", "This works well:", *[f"  ✓ {x}" for x in good[:5]])

    def _resp_do_it_all(self, r: ParseResult, lang: str = "pl") -> List[str]:
        got = self._found7(lang)
        if not got:
            return self._all_good7(lang)
        return self._say7(lang, "Bez Twojego kliknięcia niczego nie zmieniam, ale wiem, od czego zacząć:",
                          "I change nothing without your click, but I know where to start:",
                          *[f"  {i}. {t}{self._page7(f)}" for i, (f, t) in enumerate(got[:3], 1)],
                          _t(lang, "  Porządki i lżejsze tło: [-> Optimization]", "  Tidying and a lighter background: [-> Optimization]"))

    def _resp_rate_pc(self, r: ParseResult, lang: str = "pl") -> List[str]:
        total = None
        try:
            from ui.components.mypc_home import first_things
            total = (first_things(lang) or {}).get("total")
        except Exception:
            pass
        if total is None:
            return self._resp_pc_checkup(r, lang)
        ten = f"{total / 10:.1f}".removesuffix(".0")
        got = self._found7(lang)
        return self._say7(lang, f"{ten.replace('.', ',')} na 10 za stan: wynik zdrowia to {total}/100.",
                          f"{ten} out of 10 for its condition: the health score is {total}/100.",
                          *([_t(lang, "  Do poprawy:", "  To improve:")] + [f"  · {t}{self._page7(f)}" for f, t in got[:2]] if got else []),
                          _t(lang, "  Moc najlepiej oceni gra: „pójdzie mi Cyberpunk?”.", "  Power is best judged by a game: \"can I run Cyberpunk?\"."))

    def _resp_usage_hours(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """How long a day the PC is used, and at which hours it works hardest."""
        days, hours = [], []
        try:
            from hck_stats_engine.db_manager import db_manager
            con = db_manager.get_connection()
            days = con.execute("SELECT date_str, uptime_minutes FROM daily_stats WHERE uptime_minutes > 0 ORDER BY date_str DESC LIMIT 14").fetchall()
            hours = con.execute("SELECT CAST(strftime('%H', ts, 'unixepoch', 'localtime') AS INTEGER) h, COUNT(*) n FROM deepmonitor_snapshots "
                                "WHERE ts > strftime('%s','now') - 14*86400 GROUP BY h ORDER BY n DESC").fetchall()
        except Exception:
            pass
        if len(days) < 3:
            return self._say7(lang, "Potrzebuję kilku dni pomiarów, żeby to powiedzieć. Zapytaj pod koniec tygodnia.", "I need a few days of measurements for that. Ask at the end of the week.")
        avg = sum(d[1] for d in days) / len(days) / 60
        top = max(days, key=lambda d: d[1])
        day = ".".join(reversed(top[0].split("-"))) if lang != "en" else top[0]
        num = f"{avg:.1f}" if lang == "en" else f"{avg:.1f}".replace(".", ",")
        busy = ""
        if hours:
            first = sorted(h[0] for h in hours[:4])
            busy = _t(lang, f"  Najczęściej około godziny: {', '.join(f'{h}:00' for h in first)}.", f"  Most often around: {', '.join(f'{h}:00' for h in first)}.")
        return self._say7(lang, f"Z {len(days)} ostatnich dni: średnio {num} h dziennie.", f"Over the last {len(days)} days: {num} h a day on average.", busy,
                          _t(lang, f"  Najdłużej {day}: {top[1] / 60:.0f} h.", f"  The longest was {day}: {top[1] / 60:.0f} h."),
                          _t(lang, "  Liczę czas, gdy działał PC Workman.", "  I count the time PC Workman was running."))

    # ── the program ──────────────────────────────────────────────────────────
    def _resp_version_news(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say7(lang, "Najważniejsze w 2.0.0:", "The main things in 2.0.0:",
                          _t(lang, "  · Benchmark: punkty za procesor, kartę, pamięć i dysk, porównywane zawsze z tym samym komputerem. [-> Benchmark]",
                             "  · Benchmark: points for the processor, card, memory and drive, always compared with this same PC. [-> Benchmark]"),
                          _t(lang, "  · Poradniki do odhaczania: RAM, procesor, karta, dysk i XMP. Część kroków sprawdzam sam.",
                             "  · Guides to tick off: RAM, processor, card, drive and XMP. I check some of the steps myself."),
                          _t(lang, "  · Próba jednego wentylatora obudowy z wykresem na żywo. [-> Fan Control]",
                             "  · A trial of one case fan with a live chart. [-> Fan Control]"),
                          _t(lang, "  · Ja: trzymam temat, więc „a wczoraj?” i „czemu?” już się nie gubią.",
                             "  · Me: I keep the topic, so \"and yesterday?\" and \"why?\" no longer get lost."))

    def _resp_quit_app(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say7(lang, "Prawym na ikonę PC Workmana przy zegarze i „Exit Program”. Zwykły X chowa mnie do zasobnika i dalej zbieram pomiary.",
                          "Right-click the PC Workman icon next to the clock and choose \"Exit Program\". The plain X hides me in the tray and I go on measuring.",
                          _t(lang, "  Nie chcesz mnie na starcie Windows albo wolisz mniej wiadomości: [-> Settings]",
                             "  Not at Windows startup, or fewer messages from me: [-> Settings]"))

    def _resp_vs_others(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say7(lang, "Cudzych wyników nie mam, więc nie będę udawać porównania.", "I have no results of other people, so I will not pretend to compare.",
                          _t(lang, "  Uczciwie porównam go z nim samym: [-> Benchmark] przed zmianą i po niej.",
                             "  What I can do honestly is compare it with itself: [-> Benchmark] before a change and after it."),
                          _t(lang, "  Do porównania ze światem służą 3DMark i Cinebench: oba mają darmowe wersje i tabele wyników.",
                             "  For the world there are 3DMark and Cinebench: both have free versions and result tables."))

    def _resp_where_charts(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say7(lang, "Wykresy są w trzech miejscach:", "Charts are in three places:",
                          _t(lang, "  · Na żywo: [-> DeepMonitor]", "  · Live: [-> DeepMonitor]"),
                          _t(lang, "  · Godziny, dni i tygodnie: [-> Monitoring]", "  · Hours, days and weeks: [-> Monitoring]"),
                          _t(lang, "  · Wentylatory i ich krzywa: [-> Fan Control]", "  · Fans and their curve: [-> Fan Control]"))

    def _resp_another_pc(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say7(lang, "Jasne, na ilu chcesz. PC Workman jest darmowy, bez konta i bez klucza.",
                          "Sure, on as many as you like. PC Workman is free, with no account and no key.",
                          _t(lang, "  Pobierzesz go na pcworkman.dev. Każdy komputer uczy się osobno, bo każdy ma inną normę.",
                             "  Get it at pcworkman.dev. Every PC learns on its own, since each has a different normal."))

    def _resp_watch_for_me(self, r: ParseResult, lang: str = "pl") -> List[str]:
        n = re.search(r"\b([4-9]\d|1[01]\d)\b", _raw(r))
        pl = "Pilnuję tego cały czas, gdy PC Workman działa: znam normę tego komputera i odzywam się, gdy coś z niej wyraźnie wychodzi."
        en = "I watch this all the time while PC Workman runs: I know what is normal for this PC and speak up when something clearly leaves it."
        if n:
            pl = f"Własnego progu {n[1]} jeszcze nie ustawię. " + pl
            en = f"I cannot set your own limit of {n[1]} yet. " + en
        return self._say7(lang, pl, en,
                          _t(lang, "  W grze najwygodniej mieć temperatury na wierzchu: nakładka w [-> Gaming].",
                             "  In a game it is handiest to see the temperatures on top: the overlay in [-> Gaming]."))

    def _resp_miner_check(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import psutil
        known = ("xmrig", "nicehash", "phoenixminer", "t-rex", "nbminer", "gminer", "lolminer", "ethminer", "minerd",
                 "cgminer", "bfgminer", "teamredminer", "claymore", "nanominer")
        hit = sorted({p.info["name"] for p in psutil.process_iter(["name"]) if any(k in (p.info.get("name") or "").lower() for k in known)})
        scan = _t(lang, "  Pewność da pełny skan: [-> Windows Security]", "  A full scan makes sure: [-> Windows Security]")
        if hit:
            return self._say7(lang, f"Działa program do kopania: {', '.join(hit)}.", f"A mining program is running: {', '.join(hit)}.",
                              _t(lang, "  Nie Twój? Zamknij go i odinstaluj.", "  Not yours? Close it and uninstall it."), scan)
        load, _temp = self._gpu_now7()
        now = "" if load is None else _t(lang, f"  Karta pracuje teraz na {load:.0f}%.", f"  The card is at {load:.0f}% right now.")
        return self._say7(lang, "Nie widzę żadnego znanego programu do kopania.", "I see no known mining program.", now,
                          _t(lang, "  Koparkę zdradza praca karty lub procesora, gdy nic nie robisz. Zamknij wszystko, odczekaj 5 minut i zapytaj „czy karta się nudzi”.",
                             "  A miner is given away by the card or processor working while you do nothing. Close everything, wait 5 minutes and ask \"is my gpu idle\"."), scan)

    def _resp_drive_unseen(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return self._say7(lang, "Win+X > Zarządzanie dyskami i szukaj go na dole:", "Win+X > Disk Management and look for it at the bottom:",
                          _t(lang, "  · Jest bez litery: prawym > „Zmień literę dysku i ścieżki”.",
                             "  · It is there without a letter: right-click > \"Change Drive Letter and Paths\"."),
                          _t(lang, "  · „Nieprzydzielone” i dysk jest nowy: prawym > „Nowy wolumin prosty”. Były na nim pliki: nie formatuj.",
                             "  · \"Unallocated\" and the drive is new: right-click > \"New Simple Volume\". It held files: do not format it."),
                          _t(lang, "  · Nie ma go wcale: wyłącz komputer, sprawdź kabel SATA i zasilanie albo śrubkę M.2, potem listę dysków w BIOS-ie.",
                             "  · It is not there at all: switch off, check the SATA and power cables or the M.2 screw, then the drive list in the BIOS."))
