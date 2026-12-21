"""hck_gpt.responses.r_health_fix - "walk me through it" for the health
score and the startup list (2026-11-28, Marcin's list for the next version).

    health_fix         "Jak poprawić pamięć? Prowadź mnie krok po kroku."
                       sent by "Ask hck_GPT" next to each item of the Health
                       report's "What to do first"; steps for that part with
                       this PC's own numbers and a link to where it is fixed
    startup_entry_ask  "Co to jest Discord w autostarcie i czy mogę to
                       wyłączyć?" sent by the Startup Manager's menu: what the
                       program is, who made it, what it costs at boot, the
                       suggestion, and the decision card one click away

Nothing here changes anything: the steps point at the pages, and turning a
startup entry off still goes through the decision card and its UNDO.
"""
from __future__ import annotations

import re

from hck_gpt.responses.common import List, ParseResult, _t

# folded whole words that name each part of core.health_score. Whole words:
# "oprogramowanie" contains "ram" and "driver" contains "drive".
_PART_WORDS = (
    ("startup", re.compile(r"\b(autostart\w*|startup|uruchamian\w*)\b")),
    ("software", re.compile(r"\b(oprogramowan\w*|software|programy|programs)\b")),
    ("drivers", re.compile(r"\b(sterownik\w*|drivers?)\b")),
    ("memory", re.compile(r"\b(pamiec\w*|ram\w*|memory)\b")),
    ("stability", re.compile(r"\b(stabilnosc\w*|stability|restart\w*|niebiesk\w*)\b")),
    ("drives", re.compile(r"\b(dysk\w*|drives?|miejsc\w*)\b")),
    ("temps", re.compile(r"\b(temperatur\w*|przegrzew\w*|overheat\w*)\b")),
)


# the step-by-step guide of a part (core/guides.py); the others have their own page
GUIDE = {"memory": "RAM guide", "temps": "CPU guide", "stability": "GPU guide", "drives": "Disk guide"}


def part_from_text(folded: str) -> str | None:
    for key, rx in _PART_WORDS:
        if rx.search(folded):
            return key
    return None


def _fold(text: str) -> str:
    try:
        from hck_gpt.intents.insight_rules import fold
        return fold(text or "")
    except Exception:
        return (text or "").lower()


class HealthFixResponses:

    # ── health_fix ────────────────────────────────────────────────────────────
    def _resp_health_fix(self, r: ParseResult, lang: str = "pl") -> List[str]:
        key = part_from_text(_fold(getattr(r, "raw_text", "") or ""))
        try:
            from core.health_score import cached_score
            scored = cached_score()
        except Exception:
            scored = {"total": None, "parts": []}
        parts = {p["key"]: p for p in scored.get("parts") or []}
        if key is None:
            # no part named: the weakest one
            weakest = sorted(parts.values(), key=lambda p: p["score"])
            key = weakest[0]["key"] if weakest else "memory"
        part = parts.get(key, {"key": key, "score": None, "factors": []})
        fac = {f["key"]: f for f in part.get("factors") or []}
        try:
            from ui.components.health_center import part_text
            name = part_text({"key": key, "why": ""}, lang)[0]
        except Exception:
            name = key
        score = part.get("score")
        head = _t(lang, f"{self.PREFIX} {name}: krok po kroku",
                  f"{self.PREFIX} {name}: step by step")
        if score is not None:
            head += f"  ({score}/100)"
        steps = getattr(self, f"_fix_{key}", self._fix_generic)(fac, lang)
        out = [head]
        for i, s in enumerate(steps, 1):
            out.append(f"  {i}. {s}")
        if key in GUIDE:
            out.append(_t(lang, f"  Cała lista kroków z odhaczaniem:  [-> {GUIDE[key]}]",
                          f"  The whole list of steps, with ticking:  [-> {GUIDE[key]}]"))
        out.append(_t(lang,
            "  Po zmianach zapisz migawkę w Raporcie zdrowia: następny raport pokaże, ile to dało.  [-> Health Report]",
            "  After the changes keep a snapshot in the Health report: the next one shows what it did.  [-> Health Report]"))
        return out

    @staticmethod
    def _pct(f):
        try:
            return round(float(f["value"]) * 100)
        except Exception:
            return None

    def _fix_memory(self, fac, lang):
        s = []
        p75 = self._pct(fac["ram_75"]) if "ram_75" in fac else None
        gb = (fac.get("ram_size") or {}).get("value")
        if p75 is not None:
            s.append(_t(lang,
                f"Stan: przez ostatnie 7 dni RAM był powyżej 75% przez {p75}% czasu" + (f" ({gb} GB)." if gb else "."),
                f"Where you are: in the last 7 days the RAM was above 75% for {p75}% of the time" + (f" ({gb} GB)." if gb else ".")))
        top = []
        try:
            import psutil
            from core.protected_processes import is_protected
            procs = []
            for pr in psutil.process_iter(["name", "memory_info"]):
                try:
                    procs.append((pr.info["memory_info"].rss, pr.info["name"]))
                except Exception:
                    pass
            seen = set()
            for rss, nm in sorted(procs, reverse=True):
                low = (nm or "").lower()
                # never suggest closing Windows itself, the antivirus, an
                # anti-cheat or PC Workman (the first sample listed MsMpEng)
                if not nm or low in seen or is_protected(nm) or \
                        low in ("system", "memory compression", "registry", "memcompression"):
                    continue
                seen.add(low)
                top.append(f"{nm} {rss / 1024 ** 2:.0f} MB")
                if len(top) == 3:
                    break
        except Exception:
            pass
        s.append(_t(lang,
            "Zamknij w tle to, czego teraz nie używasz" + (f". Najwięcej bierze teraz: {', '.join(top)}." if top else ".")
            + "  [-> Process Center]",
            "Close what you are not using in the background" + (f". Taking the most right now: {', '.join(top)}." if top else ".")
            + "  [-> Process Center]"))
        s.append(_t(lang, "Wyłącz z autostartu programy, które od razu po starcie zajmują pamięć.  [-> Startup Manager]",
                    "Take programs that fill the memory right after boot out of startup.  [-> Startup Manager]"))
        if "xmp" in fac and fac["xmp"]["state"] != "ok":
            s.append(_t(lang, "Włącz XMP/EXPO w BIOS-ie: RAM chodzi wolniej, niż może.",
                        "Turn on XMP/EXPO in the BIOS: the RAM runs slower than it can."))
        if "pagefile" in fac and fac["pagefile"]["state"] != "ok":
            s.append(_t(lang, "Włącz z powrotem pamięć wirtualną (plik stronicowania): bez niej pełny RAM kończy się zamknięciem programu.",
                        "Turn virtual memory (the page file) back on: without it a full RAM ends in a program closing."))
        s.append(_t(lang, "Jeśli po tym RAM dalej stoi wysoko, dołożenie pamięci da najwięcej. Upgrade Readiness powie, jaka pasuje.  [-> Upgrade Readiness]",
                    "If the RAM still sits high after that, more memory helps the most. Upgrade Readiness says what fits.  [-> Upgrade Readiness]"))
        return s

    def _fix_startup(self, fac, lang):
        n = (fac.get("startup_n") or {}).get("value")
        s = []
        if n:
            s.append(_t(lang, f"Stan: {n} programów spowalnia start Windows.",
                        f"Where you are: {n} programs slow the Windows start."))
        s.append(_t(lang, "Napisz „oczyść autostart”: dostaniesz 5 najcięższych z decyzją jednym kliknięciem i UNDO.",
                    "Type \"clean up startup\": you get the 5 heaviest with a one-click decision and UNDO."))
        s.append(_t(lang, "Albo przejrzyj listę: kliknij wpis i wybierz „Zapytaj hck_GPT”, jeśli nie wiesz, co to.  [-> Startup Manager]",
                    "Or go through the list: click an entry and choose \"Ask hck_GPT\" when you do not know what it is.  [-> Startup Manager]"))
        s.append(_t(lang, "Zostaw antywirusa, sterowniki dźwięku i grafiki; launchery gier, komunikatory i chmury uruchomisz ręcznie.",
                    "Keep the antivirus and the sound and graphics drivers; game launchers, chat apps and cloud sync can start by hand."))
        return s

    def _fix_software(self, fac, lang):
        progs = (fac.get("programs") or {}).get("value")
        left = (fac.get("leftovers") or {}).get("value")
        s = []
        if progs or left:
            s.append(_t(lang, f"Stan: {progs or '?'} programów, ok. {left or 0} pozostałości w AppData.",
                        f"Where you are: {progs or '?'} programs, about {left or 0} leftovers in AppData."))
        s.append(_t(lang, "Odinstaluj, czego nie używasz od miesięcy: Ustawienia > Aplikacje > Zainstalowane aplikacje.",
                    "Uninstall what you have not used for months: Settings > Apps > Installed apps."))
        s.append(_t(lang, "Potem Oczyszczanie: pozostałości po usuniętych programach i pliki tymczasowe.  [-> Cleanup]",
                    "Then Cleanup: leftovers of removed programs and temporary files.  [-> Cleanup]"))
        if "win_age" in fac and fac["win_age"]["state"] != "ok":
            s.append(_t(lang, "Windows ma kilka lat: zapytaj „czy reinstalować Windows”, zanim się zdecydujesz.",
                        "Windows is a few years old: ask \"should I reinstall Windows\" before you decide."))
        return s

    def _fix_stability(self, fac, lang):
        return [
            _t(lang, "Sprawdź, co pokazuje dziennik: napisz „czy komputer jest stabilny”.",
               "See what the log shows: type \"is my PC stable\"."),
            _t(lang, "Restart bez czystego zamknięcia to najczęściej zasilanie, temperatura albo sterownik: sprawdź temperatury w grze.  [-> Activity Memory]",
               "A restart without a clean shutdown is usually power, heat or a driver: check the temperatures in a game.  [-> Activity Memory]"),
            _t(lang, "Uruchom benchmark, żeby sprawdzić procesor, pamięć i grafikę pod obciążeniem.  [-> Benchmark]",
               "Run the benchmark to check the CPU, memory and graphics under load.  [-> Benchmark]"),
            _t(lang, "Kody błędów (Kernel-Power 41, WHEA, nvlddmkm) objaśnia poradnik na stronie.  [-> pcworkman.dev]",
               "The error codes (Kernel-Power 41, WHEA, nvlddmkm) are explained on the website.  [-> pcworkman.dev]"),
        ]

    def _fix_drives(self, fac, lang):
        s = []
        if "disk_health" in fac and fac["disk_health"]["state"] != "ok":
            s.append(_t(lang, "Najpierw kopia: dysk zgłasza zły stan. Skopiuj ważne pliki dziś, zanim zrobisz cokolwiek innego.",
                        "Back up first: a drive reports a bad state. Copy what matters today, before anything else."))
        free = (fac.get("c_free") or {}).get("value")
        if free is not None:
            s.append(_t(lang, f"Na C: zostało {free:.0f} GB: zwolnij miejsce w Oczyszczaniu.  [-> Cleanup]",
                        f"C: has {free:.0f} GB left: free some room in Cleanup.  [-> Cleanup]"))
        else:
            s.append(_t(lang, "Zwolnij miejsce i zobacz, co zajmuje dysk.  [-> Cleanup]",
                        "Free some room and see what takes the drive.  [-> Cleanup]"))
        if "system_ssd" in fac and fac["system_ssd"]["state"] != "ok":
            s.append(_t(lang, "Windows jest na dysku talerzowym: SSD to największa różnica w szybkości.  [-> Upgrade Readiness]",
                        "Windows is on a hard disk: an SSD is the biggest speed difference.  [-> Upgrade Readiness]"))
        return s

    def _fix_temps(self, fac, lang):
        t = (fac.get("gpu_game_max") or {}).get("value")
        s = []
        if t:
            s.append(_t(lang, f"Stan: karta graficzna dochodzi w grach do {t:.0f}°C.",
                        f"Where you are: the graphics card reaches {t:.0f}°C in games."))
        s += [
            _t(lang, "Wyczyść kurz z wentylatorów i filtrów, sprawdź, czy obudowa ma czym oddychać.",
               "Clean the dust off the fans and filters, and check that the case can breathe."),
            _t(lang, "Ustaw krzywą wentylatorów albo profil hck_GPT - AI.  [-> Fan Control]",
               "Set a fan curve or the hck_GPT - AI profile.  [-> Fan Control]"),
            _t(lang, "Porównaj z poprzednimi tygodniami: wyższa temperatura w tej samej grze to sygnał.  [-> Activity Memory]",
               "Compare with previous weeks: a higher temperature in the same game is the signal.  [-> Activity Memory]"),
        ]
        return s

    def _fix_drivers(self, fac, lang):
        m = (fac.get("driver_age") or {}).get("value")
        s = []
        if m is not None:
            s.append(_t(lang, f"Stan: sterownik karty graficznej ma {m} mies.",
                        f"Where you are: the graphics driver is {m} months old."))
        s += [
            _t(lang, "Zaktualizuj go z NVIDIA App albo AMD Adrenalin (nie z Windows Update).",
               "Update it from the NVIDIA App or AMD Adrenalin (not Windows Update)."),
            _t(lang, "PC Workman sam zauważy zmianę sterownika i zapisze migawkę zdrowia, więc zobaczysz, co dała.",
               "PC Workman notices the driver change by itself and keeps a health snapshot, so you see what it did."),
        ]
        return s

    def _fix_generic(self, fac, lang):
        return [_t(lang, "Otwórz Raport zdrowia: każda część ma tam swoje czynniki.  [-> Health Report]",
                   "Open the Health report: each part lists its factors there.  [-> Health Report]")]

    # ── startup_entry_ask ─────────────────────────────────────────────────────
    @staticmethod
    def find_startup_entry(raw: str, entries=None):
        """The startup entry the question names: its name or exe appears in
        the text; the longest match wins ("Steam" vs "Steam Client")."""
        low = (raw or "").lower()
        if entries is None:
            try:
                from ui.pages.startup_manager import _read_startup_entries
                entries = _read_startup_entries()
            except Exception:
                entries = []
        best, best_len = None, 0
        for e in entries:
            for cand in ((e.get("name") or "").lower(),
                         ((e.get("exe") or "").lower().rsplit(".exe", 1)[0])):
                if len(cand) >= 3 and cand in low and len(cand) > best_len:
                    best, best_len = e, len(cand)
        return best

    def _resp_startup_entry_ask(self, r: ParseResult, lang: str = "pl") -> List[str]:
        raw = getattr(r, "raw_text", "") or ""
        e = self.find_startup_entry(raw)
        if e is None:
            return self._resp_startup_safety(r, lang)
        name, exe = e.get("name", "?"), e.get("exe", "")
        L = [f"{self.PREFIX} " + _t(lang, f"{name} w autostarcie:", f"{name} at startup:")]
        info = {}
        try:
            from core.gpt_actions import program_info
            info = program_info(exe, "", deep=False)
        except Exception:
            pass
        if info.get("known"):
            what = info.get("description") or info.get("name") or ""
            who = info.get("vendor") or ""
            L.append("  " + (f"{what} ({who})" if who else what))
        else:
            L.append(_t(lang, "  Nie ma go w bazie PC Workmana. Karta decyzji pokaże, kto podpisał plik.",
                        "  It is not in PC Workman's library. The decision card shows who signed the file."))
        imp = {"high": ("duży", "high"), "medium": ("średni", "medium"), "low": ("mały", "low")}.get(
            e.get("impact"), ("?", "?"))
        L.append(_t(lang, f"  Wpływ na start: {imp[0]}.", f"  Effect on the start: {imp[1]}."))
        try:
            from core.boot_cost import entry_cost
            c = entry_cost(exe)
        except Exception:
            c = None
        if c:
            L.append(_t(lang,
                f"  Zmierzone u Ciebie: {c['cpu_s']} s procesora przy starcie, gotowy po ok. {c['after_s']} s (mediana z {c['boots']} uruchomień).",
                f"  Measured here: {c['cpu_s']} s of CPU at boot, ready after about {c['after_s']} s (median of {c['boots']} starts)."))
        rec = e.get("rec")
        if rec == "disable":
            L.append("§OK " + _t(lang, "Można wyłączyć: uruchomisz go ręcznie, gdy będzie potrzebny.",
                                 "Safe to turn off: start it by hand when you need it."))
        elif rec == "delay":
            L.append(_t(lang, "  Można opóźnić albo wyłączyć, jeśli nie potrzebujesz go od razu po starcie.",
                        "  Can be delayed or turned off if you do not need it right after boot."))
        else:
            L.append(_t(lang, "  Lepiej zostawić: zwykle jest potrzebny od startu.",
                        "  Better to keep: usually needed from the start."))
        if e.get("desc"):
            L.append(f"  {e['desc']}")
        if e.get("_enabled", True):
            L.append(_t(lang, "  Chcesz go wyłączyć? Kliknij nazwę, karta pokaże decyzję i UNDO: ",
                        "  Want it off? Click the name, the card shows the decision and UNDO: ")
                     + self._act("startup", e["id"], name[:40], bool(info.get("known", True))))
        else:
            L.append(_t(lang, "  Jest już wyłączony.  [-> Changes]", "  It is already off.  [-> Changes]"))
        return L
