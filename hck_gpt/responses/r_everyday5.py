"""hck_gpt.responses.r_everyday5 - answers for intents/everyday5_rules.py (2026-12-18).

Boredom, chance, "stop", "do not ask again", and questions about this PC that
had no answer: is Windows up to date, what is plugged in, how much memory the
board takes, how fast it runs, is 85 degrees a lot.
"""
from __future__ import annotations

import random
import re
import time

from hck_gpt.responses.common import List, ParseResult, _t

# °C: (fine up to, warm up to, where it starts to slow down)
LIMITS = {"gpu": (75, 83, 83), "cpu": (80, 90, 95), "disk": (55, 70, 70)}


def verdict(value: float, part: str) -> int:
    """0 fine, 1 warm but allowed, 2 too much."""
    ok, warm, _ = LIMITS[part]
    return 0 if value <= ok else 1 if value < warm else 2


class MoreEverydayResponses5:

    # ── boredom and chance ───────────────────────────────────────────────────
    def _resp_bored(self, r: ParseResult, lang: str = "pl") -> List[str]:
        L = [_t(lang, f"{self.PREFIX} Nuda? Mam parę pomysłów:", f"{self.PREFIX} Bored? I have a few ideas:")]
        try:
            L += self._resp_game_suggest(r, lang)[1:2]
        except Exception:
            pass
        return L + [
            _t(lang, "  Napisz „ciekawostka”: coś prawdziwego o tym komputerze.", "  Type \"fun fact\": something true about this PC."),
            _t(lang, "  „Pojedź mi po kompie”: powiem, co myślę o podzespołach. Bez litości.", "  \"Roast my pc\": my honest view of the parts. No mercy."),
            _t(lang, "  „Powiedz żart”, „rzuć monetą” albo „co się zmieniło od wczoraj”.", "  \"Tell me a joke\", \"flip a coin\" or \"what changed since yesterday\"."),
        ]

    def _resp_chance(self, r: ParseResult, lang: str = "pl") -> List[str]:
        raw = (r.raw_text or "").lower()
        n = [int(x) for x in re.findall(r"\d{1,9}", raw)]
        if len(n) >= 2 and min(n[:2]) < max(n[:2]):
            a, b = sorted(n[:2])
            return [f"{self.PREFIX} 🎲 {random.randint(a, b)} ({a}-{b})."]
        if any(w in raw for w in ("kostk", "dice", "a die", "kości")):
            return [f"{self.PREFIX} 🎲 {random.randint(1, 6)}."]
        if "tak czy nie" in raw or "yes or no" in raw:
            return [f"{self.PREFIX} " + random.choice([_t(lang, "Tak.", "Yes."), _t(lang, "Nie.", "No.")])]
        if any(w in raw for w in ("liczb", "number")):
            return [f"{self.PREFIX} 🎲 {random.randint(1, 100)} (1-100)."]
        return [f"{self.PREFIX} 🪙 " + random.choice([_t(lang, "Orzeł.", "Heads."), _t(lang, "Reszka.", "Tails.")])]

    def _resp_likes_you(self, r: ParseResult, lang: str = "pl") -> List[str]:
        raw = (r.raw_text or "").lower()
        if re.search(r"\bgr[aęey]\b|game", raw):
            try:
                from hck_stats_engine.db_manager import db_manager
                from core.learned_profile import games
                g = games(db_manager.get_connection())[0]
                h = g["minutes"] / 60
                return [_t(lang, f"{self.PREFIX} Nie gram, ale najlepiej znam {g['name']}: przez {h:.0f} h w ostatnich 30 dniach patrzyłem, jak radzi sobie z nią komputer.",
                           f"{self.PREFIX} I do not play, but I know {g['name']} best: for {h:.0f} h in the last 30 days I watched how this PC handles it.")]
            except Exception:
                pass
        if any(w in raw for w in ("kolor", "colo")):
            return [_t(lang, f"{self.PREFIX} Zielony na wykresie temperatury. Uspokaja.", f"{self.PREFIX} Green on a temperature chart. Very calming.")]
        return [_t(lang, f"{self.PREFIX} Jestem programem, uczuć nie mam. Ale ten komputer znam lepiej niż jakikolwiek inny i chętnie go pilnuję. 🙂",
                   f"{self.PREFIX} I am a program, I have no feelings. But I know this PC better than any other and I like looking after it. 🙂")]

    # ── stop ─────────────────────────────────────────────────────────────────
    def _resp_enough(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [_t(lang, f"{self.PREFIX} Jasne, zostawiam temat. Jestem tu, gdy będzie potrzeba.",
                   f"{self.PREFIX} Sure, I leave it there. I am here when you need me.")]

    def _resp_ask_less(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core import review_ask
            review_ask.stop()
        except Exception:
            return self._resp_enough(r, lang)
        return [_t(lang, f"{self.PREFIX} Dobrze, o opinię już nie zapytam.", f"{self.PREFIX} Alright, I will not ask for a review again."),
                _t(lang, "  Podpowiedzi, ciekawostki i alerty mają osobne przełączniki: [-> Settings]", "  Tips, fun facts and alerts have their own switches: [-> Settings]")]

    # ── the program ──────────────────────────────────────────────────────────
    def _resp_is_it_free(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [_t(lang, f"{self.PREFIX} PC Workman jest darmowy: cały, bez konta, bez reklam i bez wersji „Pro”.",
                   f"{self.PREFIX} PC Workman is free: all of it, no account, no ads and no \"Pro\" version."),
                _t(lang, "  Kod jest otwarty (GPL-3.0), każdy może go przeczytać. [-> pcworkman.dev]",
                   "  The code is open (GPL-3.0), anyone can read it. [-> pcworkman.dev]")]

    def _resp_about_central(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [_t(lang, f"{self.PREFIX} PC Workman Central to osobny program dla sal i firm: wiele komputerów na jednym ekranie. Jest w przygotowaniu.",
                   f"{self.PREFIX} PC Workman Central is a separate program for classrooms and companies: many PCs on one screen. It is in preparation."),
                _t(lang, "  Więcej na stronie: [-> pcworkman.dev]", "  More on the site: [-> pcworkman.dev]")]

    def _resp_fan_can_set(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Control means one case fan (core/fan_control.py)."""
        from core import fan_control as fc
        on = fc.allowed()
        out = [_t(lang, f"{self.PREFIX} Z czatu nie ruszam wentylatorów.", f"{self.PREFIX} I do not touch the fans from the chat."),
               _t(lang, "  Obrotami rządzi płyta główna i najbezpieczniej ustawia się je w BIOS-ie albo w programie producenta.",
                  "  The motherboard runs them, and the safest place to set them is the BIOS or the maker's own program.")]
        if on:
            out.append(_t(lang, f"  Sterowanie masz włączone: jeden wentylator obudowy, od {fc.FLOOR}% w górę, aż zatrzymasz. Przy {fc.HOT_C:.0f}°C i po zamknięciu programu wraca do płyty.",
                          f"  Control is switched on: one case fan, from {fc.FLOOR}% up, until you stop it. At {fc.HOT_C:.0f}°C, or when the program closes, the board has it back."))
            c = fc.TRIAL.change()
            if c:
                (r0, r1), (c0, c1) = c["rpm"], c["cpu"]
                out.append(_t(lang, f"  Ostatnio: {r0} -> {r1} rpm, procesor {c0:.0f}°C -> {c1:.0f}°C.", f"  Last time: {r0} -> {r1} rpm, processor {c0:.0f}°C -> {c1:.0f}°C."))
            out.append("  [-> Fan Control]")
        else:
            out.append(_t(lang, f"  Na stronie Wentylatory możesz jednak włączyć sterowanie: jeden wentylator obudowy, od {fc.FLOOR}% w górę, aż zatrzymasz, z wykresem na żywo. Potrzebny jest LibreHardwareMonitor.",
                          f"  On the Fans page you can switch on control, though: one case fan, from {fc.FLOOR}% up, until you stop it, with a live chart. It needs LibreHardwareMonitor."))
            out.append("  [-> Fan Control]")
        return out + [_t(lang, "Głośno? Zapytaj: 'dlaczego wentylatory są głośne'.", "Loud? Ask: 'why are my fans loud'.")]

    def _resp_debug_center(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [_t(lang, f"{self.PREFIX} Centrum Debugowania to miejsce dla autora i testerów, zamknięte PIN-em.",
                   f"{self.PREFIX} The Debug centre is a place for the author and the testers, behind a PIN."),
                _t(lang, "  Wymyśla kłopot, np. gorący procesor, i pokazuje, kiedy bym to zauważył i co bym powiedział.",
                   "  It makes up some trouble, such as a hot processor, and shows when I would notice and what I would say."),
                _t(lang, "  Symulacja ma osobną bazę: nic z niej nie trafia do historii, nauki ani telemetrii.",
                   "  A simulation has a database of its own: nothing of it reaches the history, the learning or the telemetry."),
                _t(lang, "Znajdziesz je w Ustawieniach.", "You will find it in Settings.")]

    def _resp_stress_where(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [_t(lang, f"{self.PREFIX} Test procesora, pamięci, karty i dysku jest na stronie Benchmark:",
                   f"{self.PREFIX} The test of the processor, memory, card and drive is on the Benchmark page:"),
                "  [-> Benchmark]",
                _t(lang, "  Daje punkty i pokazuje, czy chłodzenie nadąża. Chcesz porównać „przed i po” w grze: napisz „zacznij nagrywanie”.",
                   "  It gives points and shows whether the cooling keeps up. To compare \"before and after\" in a game, type \"start recording\".")]

    def _resp_bench_result(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """The last benchmark in words; before and after; which 3D test to take."""
        from core import benchmark as bm
        from hck_gpt.intents.semantic_rules import _fold
        raw = _fold(r.raw_text)
        go = "  [-> Benchmark]"
        if re.search(r"\b3d\b|polec\w*|recommend|profesjonaln\w*|professional", raw):
            return [_t(lang, f"{self.PREFIX} Do głębszej analizy 3D polecam te trzy:", f"{self.PREFIX} For a deeper 3D analysis I recommend these three:")] + [
                f"  • {x['name']}: {x['pl' if lang == 'pl' else 'en']}" for x in bm.TOOLS] + [
                _t(lang, "  Linki są na dole strony Benchmark.", "  The links are at the bottom of the Benchmark page."), go]
        if re.search(r"co to|czym jest|what is (a |the )?benchmark$|whats", raw):
            return [_t(lang, f"{self.PREFIX} Benchmark to test z punktami: zawsze ta sama praca, więc widać, czy komputer zwolnił albo przyspieszył.",
                       f"{self.PREFIX} A benchmark is a test with points: always the same work, so you see whether the PC got slower or faster."),
                    _t(lang, "  Mój porównuje ten komputer tylko z nim samym.", "  Mine compares this PC only with itself."), go]
        if re.search(r"grzeje|nagrzew\w*|bezpieczn\w*|szkodz\w*|zepsu\w*|uszkodz\w*|\bsafe\b|damag\w*|\bheat\w*|\bhot\b", raw):
            return [_t(lang, f"{self.PREFIX} Grzeje tak jak ciężka gra i sam się zatrzymuje: przy 95 °C na procesorze albo 90 °C na karcie.",
                       f"{self.PREFIX} It heats like a heavy game and stops by itself: at 95 °C on the processor or 90 °C on the card."),
                    _t(lang, "  Gdy procesor nie podaje temperatury, pilnuję jego zegara.", "  When the processor gives no temperature, I watch its clock."), go]
        if bm.runner.busy():
            return [_t(lang, f"{self.PREFIX} Test właśnie trwa. Wynik pojawi się na stronie Benchmark.", f"{self.PREFIX} The test is running now. The result will show on the Benchmark page."), go]
        rows = [x for x in bm.results() if x.get("score")]
        asked = None
        for m, rx in (("cpu", r"procesor\w*|procek\w*|\bcpu\b|processor"), ("ram", r"pamiec\w*|pamieci|\bram\w*|memory"), ("gpu", r"kart\w*|\bgpu\b|grafik\w*|graphics")):
            if re.search(rx, raw):
                asked = m
                rows = [x for x in rows if bm.part_score(x, m)]
                break
        if re.search(r"^(zrob|uruchom|wlacz|odpal|zacznij|run|start|do|test\w*|przetestuj|zbadaj) ", raw):
            said = [_t(lang, f"{self.PREFIX} Sam go nie włączam, bo obciąża cały komputer. Zapisz pracę, zamknij gry i naciśnij START:",
                       f"{self.PREFIX} I do not start it myself, it loads the whole PC. Save your work, close games and press START:"), go]
            return said + ([f"  {bm.last_line(lang)}."] if rows else [])
        if not rows:
            return [_t(lang, f"{self.PREFIX} Nie ma jeszcze żadnego wyniku. Trzy minuty wystarczą:", f"{self.PREFIX} There is no result yet. Three minutes are enough:"), go]
        new = rows[0]
        when = time.strftime("%d.%m %H:%M", time.localtime(new["ts"]))
        name = bm.NAMES[new["mode"]][0 if lang == "pl" else 1].lower()
        out = [_t(lang, f"{self.PREFIX} Ostatni wynik ({name}, {when}): {new['score']} punktów.", f"{self.PREFIX} The last result ({name}, {when}): {new['score']} points.")]
        v = bm.judge(new, bm.results(), lang)
        out.append(f"  {v['headline']}")
        if asked and new["mode"] == "all" and not bm.disturbed(new):
            p = new["parts"][asked]["score"]
            mid, _best, n = bm.usual(bm.earlier(new, bm.results()), asked)
            ch = bm.change(p, mid)
            usual = "" if ch is None else _t(lang, ", jak zwykle", ", as usual") if abs(ch) <= bm.NOISE else _t(lang, f", {ch:+.0f}% do zwykłego", f", {ch:+.0f}% against the usual")
            out.append(f"  {bm.NAMES[asked][0 if lang == 'pl' else 1]}: {p} " + _t(lang, "punktów", "points") + f"{usual}.")
        prev = None if bm.disturbed(new) else next((x for x in bm.earlier(new, rows) if x["mode"] == new["mode"]), None)
        if prev is not None:
            d = bm.compare(new, prev, lang)
            parts = ", ".join(f"{n} {'=' if not way else f'{c:+.0f}%'}" for n, _a, _b, c, way in d["rows"])
            out.append(_t(lang, f"  Do poprzedniego: {parts}.", f"  Against the one before: {parts}."))
            if d.get("why"):
                out.append(f"  {d['why']}")
        elif v["lines"]:
            out.append(f"  {v['lines'][0]}")
        return out + [go]

    def _resp_new_part_seen(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [_t(lang, f"{self.PREFIX} Tak. Podzespoły odczytuję z Windows, więc po wymianie i włączeniu komputera zobaczysz nową część w „Mój PC”.",
                   f"{self.PREFIX} Yes. I read the parts from Windows, so after the swap the new one shows up in \"My PC\"."),
                _t(lang, "  Norma temperatur jest nauczona na starej części: po wymianie karty albo chłodzenia daj mi kilka dni.",
                   "  The normal temperatures were learned on the old part: after a new card or cooler give me a few days."),
                _t(lang, "  Przed zakupem sprawdź, czy pasuje: [-> Upgrade Readiness]", "  Before you buy, check that it fits: [-> Upgrade Readiness]")]

    # ── Windows ──────────────────────────────────────────────────────────────
    def _resp_windows_update_state(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core import windows_care
        u = windows_care.updates()
        n = len(u["waiting"])
        head = {
            "ok": ("Tak, Windows jest aktualny. Nic nie czeka.", "Yes, Windows is up to date. Nothing is waiting."),
            "waiting": (f"Nie do końca. Aktualizacje, które czekają: {n}.", f"Not quite. Updates waiting: {n}."),
            "restart": ("Prawie: Windows czeka na ponowne uruchomienie, żeby dokończyć aktualizację.", "Almost: Windows waits for a restart to finish an update."),
            "old": ("Nie wiem na pewno: Windows od ponad dwóch tygodni nie szukał aktualizacji.", "Not sure: Windows has not looked for updates for over two weeks."),
            "unknown": ("Windows nie odpowiedział na pytanie o aktualizacje.", "Windows did not answer the question about updates."),
        }[u["state"]]
        L = [f"{self.PREFIX} {head[lang != 'pl']}"]
        L += [f"    {t[:90]}" for t in u["waiting"][:3]]

        def day(ts):
            return time.strftime("%d.%m.%Y", time.localtime(ts))
        if u.get("last_ts"):
            L.append(_t(lang, f"  Ostatnia zainstalowana: {day(u['last_ts'])}.", f"  Last installed: {day(u['last_ts'])}."))
        if u.get("checked"):
            L.append(_t(lang, f"  Windows ostatnio sprawdzał: {day(u['checked'])}.", f"  Windows last checked: {day(u['checked'])}."))
        L.append("  [-> Windows Update]")
        return L

    def _resp_connected_devices(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core.connected_devices import devices
        got = devices()
        if not got:
            return [_t(lang, f"{self.PREFIX} Windows nie podał mi listy. Zobaczysz ją w Ustawienia > Bluetooth i urządzenia.",
                       f"{self.PREFIX} Windows gave me no list. You will find it in Settings > Bluetooth & devices.")]
        L = [_t(lang, f"{self.PREFIX} Podłączone teraz:", f"{self.PREFIX} Connected now:")]
        for label, names in got:
            more = f" (+{len(names) - 6})" if len(names) > 6 else ""
            L.append(f"  {label[lang != 'pl']}: {', '.join(names[:6])}{more}")
        return L

    # ── the memory ───────────────────────────────────────────────────────────
    def _resp_ram_max(self, r: ParseResult, lang: str = "pl") -> List[str]:
        import psutil
        from core.hardware_compat import current_platform, ram_facts
        p = current_platform() or {}
        f = ram_facts(p)
        now = round(psutil.virtual_memory().total / 1024 ** 3)
        board = (p.get("board") or "").strip()
        if f.get("max_gb"):
            L = [_t(lang, f"{self.PREFIX} Twoja płyta ({board}) przyjmie najwyżej {f['max_gb']} GB. Teraz masz {now} GB.",
                    f"{self.PREFIX} Your board ({board}) takes {f['max_gb']} GB at most. You have {now} GB now.")]
        else:
            L = [_t(lang, f"{self.PREFIX} Limitu tej płyty ({board or 'model nieznany'}) nie mam w bazie, jest na stronie producenta. Teraz masz {now} GB.",
                    f"{self.PREFIX} I do not have the limit of this board ({board or 'unknown model'}), the maker's page lists it. You have {now} GB now.")]
        if f.get("slots"):
            L.append(_t(lang, f"  Gniazda: {f['slots']}, zajęte: {f['used']}, wolne: {f['free']}.", f"  Slots: {f['slots']}, used: {f['used']}, free: {f['free']}."))
        L.append(_t(lang, "  Do gier w zupełności wystarcza 32 GB. Więcej przydaje się przy montażu i maszynach wirtualnych.",
                    "  For games 32 GB is plenty. More helps with video editing and virtual machines."))
        return L + ["  [-> Upgrade Readiness]"]

    def _resp_ram_speed(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core.hardware_compat import current_platform, ram_facts
        p = current_platform() or {}
        f = ram_facts(p)
        mhz = f.get("running") or p.get("ram_speed") or 0
        if not mhz:
            return [_t(lang, f"{self.PREFIX} Windows nie podał prędkości pamięci na tym komputerze.", f"{self.PREFIX} Windows did not report the memory speed on this PC.")]
        ddr = (p.get("ram_actual") or "").strip()
        ddr = ddr + " " if ddr else ""
        L = [_t(lang, f"{self.PREFIX} Pamięć {ddr}działa teraz z prędkością {mhz} MT/s.", f"{self.PREFIX} The memory {ddr}runs at {mhz} MT/s now.")]
        if f.get("xmp_off"):
            L.append(_t(lang, f"§WARN Kości są zrobione na {f['rated']} MT/s: w BIOS-ie wyłączony jest profil XMP/EXPO. Zapytaj „jak włączyć XMP”.",
                        f"§WARN The sticks are made for {f['rated']} MT/s: the XMP/EXPO profile is off in the BIOS. Ask \"how do I enable XMP\"."))
        elif f.get("rated"):
            L.append(_t(lang, "§OK To pełna prędkość tych kości.", "§OK That is the full speed of these sticks."))
        if f.get("used") == 1:
            L.append(_t(lang, "  Masz jedną kość: druga taka sama podwoi przepustowość pamięci.", "  You have one stick: a second identical one doubles the memory bandwidth."))
        return L

    # ── "is 85 degrees a lot" ────────────────────────────────────────────────
    @staticmethod
    def _game_warmth(raw: str):
        """(title, usual °C, highest °C) of a game named in the question and played here."""
        try:
            from core import learned_profile as lp
            from core.game_detect import display_name
            from hck_gpt.game_check import fold_name
            from hck_stats_engine.db_manager import db_manager
            con = db_manager.get_connection() if db_manager.is_ready else None
            from hck_gpt.game_check import find_game
            said = f" {fold_name(raw)} {fold_name((find_game(raw, sure=False) or {}).get('name') or '')} "
            for g in (lp.games(con, days=30) if con is not None else []):
                title = display_name(g["name"]) or g["name"]
                exe = fold_name(g["name"].lower().replace(".exe", ""))
                if g.get("gpu_temp") and (f" {fold_name(title)} " in said or f" {exe} " in said):
                    return title, g["gpu_temp"], g.get("gpu_temp_max") or g["gpu_temp"]
        except Exception:
            pass
        return None

    def _resp_temp_normal(self, r: ParseResult, lang: str = "pl") -> List[str]:
        raw = (r.raw_text or "").lower()
        m = re.search(r"(?<!\d)(\d{2,3})(?!\d)", re.sub(r"\b(rtx|gtx|rx|i[3579]|cs)\s*-?\d+", "", raw))
        v = int(m.group(1)) if m and 20 <= int(m.group(1)) <= 120 else None
        part = ("gpu" if re.search(r"gpu|kart|grafi|card", raw) else "disk" if re.search(r"dysk|ssd|disk|drive", raw)
                else "cpu" if re.search(r"cpu|proc", raw) else None)
        names = {"gpu": ("karta graficzna", "graphics card"), "cpu": ("procesor", "processor"), "disk": ("dysk", "drive")}
        i = 0 if lang == "pl" else 1
        L = []
        g = None if v is not None else self._game_warmth(raw)
        if g:
            # "normalna temperatura w cs2" got the general table (2026-12-19)
            return [_t(lang, f"{self.PREFIX} {g[0]} na tym komputerze: karta zwykle {g[1]:.0f}°C, najcieplej {g[2]:.0f}°C.",
                       f"{self.PREFIX} {g[0]} on this PC: the card usually {g[1]:.0f}°C, at most {g[2]:.0f}°C."),
                    _t(lang, f"  Granica spokoju dla karty to {LIMITS['gpu'][0]}°C, od około {LIMITS['gpu'][2]}°C zwalnia. "
                             + ("Masz zapas." if g[2] < LIMITS['gpu'][1] else "Jesteś blisko: sprawdź kurz i przewiew."),
                       f"  The calm limit for a card is {LIMITS['gpu'][0]}°C, from about {LIMITS['gpu'][2]}°C it slows down. "
                       + ("You have room." if g[2] < LIMITS['gpu'][1] else "You are close: check dust and airflow.")),
                    _t(lang, "  Z ostatnich 30 dni grania.", "  From the last 30 days of play.")]
        if v is not None:
            words = (("w porządku", "fine"), ("ciepło, ale dopuszczalnie", "warm but allowed"), ("za dużo", "too much"))
            says = [f"{names[p][i]}: {words[verdict(v, p)][i]}" for p in ([part] if part else ["gpu", "cpu"])]
            L.append(f"{self.PREFIX} {v}°C, " + ", ".join(says) + ".")
        else:
            L.append(_t(lang, f"{self.PREFIX} Pod obciążeniem normalnie jest tyle:", f"{self.PREFIX} Under load these are normal:"))
        for p in ([part] if part else ["cpu", "gpu"]):
            ok, warm, slow = LIMITS[p]
            L.append(_t(lang, f"  {names[p][0].capitalize()}: do {ok}°C spokojnie, {ok}-{warm}°C ciepło, od około {slow}°C zwalnia, żeby się chronić.",
                        f"  {names[p][1].capitalize()}: up to {ok}°C is calm, {ok}-{warm}°C warm, from about {slow}°C it slows down to protect itself."))
        if part in (None, "gpu"):
            try:
                from hck_stats_engine.db_manager import db_manager
                from core.learned_profile import workload_norms
                g = (workload_norms(db_manager.get_connection()).get("gaming") or {}).get("gpu_temp")
                if g:
                    L.append(_t(lang, f"  Na tym komputerze karta w grach ma zwykle {g:.0f}°C.", f"  On this PC the card usually sits at {g:.0f}°C in games."))
            except Exception:
                pass
        if v is not None and part != "disk" and verdict(v, part or "gpu") > 0:
            L.append(_t(lang, "  Pomagają: kurz z filtrów i radiatora, limit FPS i przewiew w obudowie.", "  What helps: cleaning the dust, an FPS limit and airflow in the case."))
        return L
