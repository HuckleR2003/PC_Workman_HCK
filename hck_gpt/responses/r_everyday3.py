"""
Everyday answers, part 3  -  hck_GPT
====================================
From Marcin's chat log of 22.11.2026 (90 questions on the release build,
about half without a real answer) and his list of questions hck_GPT must handle:

    reinstall_advice    "co mi da zainstalowanie na nowo windowsa?", "reinstall os"
    os_info             "jaki mam system?", "jaką mam aktualizację windowsa?"
    windows_next        Windows 11 readiness, Windows 12 (estimated, not announced)
    linux_question      "czy linux będzie lepiej chodził?"
    program_tour        "czy jest poradnik programu?", "samouczek", "przewodnik"
    video_stutter       "zacina mi filmy / seriale"
    usage_top           "z czego najczęściej korzystam?", "co najczęściej jest włączone?"
    game_suggest        "w co mógłbym zagrać?", "co mógłbym porobić?"
    background_overview "czy dużo aplikacji chodzi w tle?"
    suggest_actions     "co proponujesz zrobić?", "czy coś byś naprawił?"
    startup_disable_ask "wyłącz opera", "nie wyłączasz"
    date_time           "jaką mamy datę?"
    negative_feedback   "nie", "nie to", "źle"
    about_scaling_laws  "czym jest Scaling Laws?"

Every number comes from this PC; estimates say they are estimates.
"""
from __future__ import annotations

import datetime as _dt
import os
import time

from hck_gpt.responses.common import List, ParseResult, _t


def _num(v, lang, nd=1):
    s = f"{v:.{nd}f}"
    return s.replace(".", ",") if lang != "en" else s


def _pl(n, one, few, many):
    """Polish plural: 1 wpis, 2-4 wpisy (not 12-14), 5+ wpisów."""
    n = abs(int(n))
    if n == 1:
        return one
    return few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many


_IMPACT_PL = {"high": "wysoki", "medium": "średni", "low": "niski"}


def _conn():
    try:
        from hck_stats_engine.db_manager import db_manager
        return db_manager.get_connection() if db_manager.is_ready else None
    except Exception:
        return None


_SKIP_PROC = ("system idle process", "idle", "system", "registry", "memory compression", "memcompression",
              "svchost.exe", "pc workman hck.exe", "python.exe", "pythonw.exe", "explorer.exe",
              "dwm.exe", "csrss.exe", "searchindexer.exe", "msmpeng.exe", "wmiprvse.exe",
              "backgrounddownload.exe", "conhost.exe")


_STARTUP_CMD_WORDS = {
    "wyłącz", "wylacz", "wyłączyć", "wylaczyc", "zablokuj", "usuń", "usun", "autostartu", "autostart",
    "autostarcie", "startu", "przy", "starcie", "proszę", "prosze", "turn", "off", "disable", "remove",
    "stop", "block", "from", "startup", "boot", "the", "with", "windows", "please", "starting", "running",
    "launching", "automatically", "itself", "program", "app", "don", "let", "opening", "can", "should"}


def best_startup_entry(raw: str, entries) -> dict | None:
    """The startup entry the question names: most of its words, then the
    closest name. "turn off opera gx browser assistant in startup" took
    "Opera GX Stable", the first entry with any word in it (2026-11-29)."""
    import re as _re
    words = [w for w in _re.split(r"[\s_.,!?-]+", (raw or "").lower())
             if len(w) >= 3 and w not in _STARTUP_CMD_WORDS]
    if not words:
        return None
    def _in(w, hay):
        # Polish endings: "operę", "teamsa" still name Opera and Teams
        return w in hay or (len(w) >= 4 and w[:4] in hay)

    best, best_key = None, None
    for e in entries or []:
        hay = f"{e.get('name') or ''} {e.get('exe') or ''}".lower()
        hits = sum(1 for w in words if _in(w, hay))
        if not hits:
            continue
        name_words = [w for w in _re.split(r"[\s_.-]+", (e.get("name") or "").lower()) if len(w) >= 3] or [""]
        covered = sum(1 for w in name_words if any(w in q or q in w for q in words)) / len(name_words)
        key = (hits, covered)
        if best_key is None or key > best_key:
            best, best_key = e, key
    return best


class MoreEverydayResponses3:

    # ── reinstall Windows ────────────────────────────────────────────────────
    def _resp_reinstall_advice(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core.system_footprint import footprint, reinstall_score
        fp = footprint()
        win = fp["windows"]
        level, reasons = reinstall_score(fp)
        L = [self.PREFIX + _t(lang, " Czy reinstalować Windows? Sprawdziłem ten komputer:",
                              " Should you reinstall Windows? I checked this PC:")]
        age = win.get("age_days")
        if age is not None:
            yrs = age / 365
            L.append(_t(lang,
                f"  • {win.get('product', 'Windows')} {win.get('display', '')}, instalacja sprzed "
                + (f"{_num(yrs, lang)} roku" if yrs >= 1 else f"{age} dni") + ".",
                f"  • {win.get('product', 'Windows')} {win.get('display', '')}, installed "
                + (f"{yrs:.1f} years" if yrs >= 1 else f"{age} days") + " ago."))
        L.append(_t(lang,
            f"  • Programy: {fp['programs']} {_pl(fp['programs'], 'zainstalowany', 'zainstalowane', 'zainstalowanych')}, "
            f"{fp['appdata']} {_pl(fp['appdata'], 'folder', 'foldery', 'folderów')} w AppData, "
            f"z czego ok. {len(fp['leftovers'])} wygląda na pozostałości po usuniętych programach (szacunek).",
            f"  • Programs: {fp['programs']} installed, {fp['appdata']} folders in AppData, "
            f"about {len(fp['leftovers'])} of them look like leftovers of removed programs (an estimate)."))
        if fp.get("free_pct") is not None:
            L.append(_t(lang, f"  • Dysk systemowy: {_num(fp['free_gb'], lang)} GB wolnego ({fp['free_pct']}%).",
                        f"  • System drive: {fp['free_gb']:.1f} GB free ({fp['free_pct']}%)."))
        why = {
            "old_install": _t(lang, "instalacja ma ponad 3 lata", "the install is over 3 years old"),
            "many_programs": _t(lang, "ponad 150 programów", "over 150 programs"),
            "many_leftovers": _t(lang, "dużo pozostałości po programach", "many leftovers of programs"),
            "big_registry": _t(lang, "duży rejestr", "a large registry"),
            "low_space": _t(lang, "mało miejsca na dysku", "little free space"),
        }
        if level == "no":
            L.append("§OK " + _t(lang, "Reinstalacja teraz niewiele da: system jest świeży i nie zarósł programami.",
                                 "A reinstall would give little now: Windows is fresh and not overgrown."))
        elif level == "maybe":
            L.append("§NOTE " + _t(lang, "Do rozważenia, ale najpierw tańsze kroki: ", "Worth considering, but cheaper steps first: ")
                     + ", ".join(why[k] for k in reasons) + ".")
        else:
            L.append("§WARN " + _t(lang, "Tu reinstalacja może realnie pomóc: ", "Here a reinstall can really help: ")
                     + ", ".join(why[k] for k in reasons) + ".")
        L.append(_t(lang,
            "  Co daje: czysty rejestr, zero śmieci i autostartu, świeże sterowniki. Ile kosztuje: dzień pracy, "
            "instalacja programów, logowania, ustawienia, gry do pobrania.",
            "  What it gives: a clean registry, no junk or startup clutter, fresh drivers. What it costs: a day, "
            "reinstalling programs, sign-ins, settings, games to download again."))
        L.append(_t(lang,
            "  Zanim: Oczyszczanie, autostart i usługi często dają większość efektu w 15 minut. Jeśli jednak "
            "reinstalujesz, wyeksportuj najpierw dane PC Workman (Twój profil › Eksportuj), żeby nie stracić nauki.",
            "  Before that: Cleanup, startup and services often give most of the effect in 15 minutes. If you do "
            "reinstall, export PC Workman's data first (Your profile › Export) so the learning is not lost."))
        L.append("  [-> Cleanup]  [-> Startup Manager]")
        return L

    # ── Windows version and what comes next ────────────────────────────────────
    def _resp_os_info(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core.system_footprint import windows_info
        w = windows_info()
        L = [self.PREFIX + _t(lang, " Twój system:", " Your system:")]
        L.append(f"  {w.get('product') or 'Windows'} {w.get('display', '')} (build {w.get('build') or '?'})")
        if w.get("installed_ts"):
            d = _dt.datetime.fromtimestamp(w["installed_ts"]).strftime("%d.%m.%Y")
            L.append(_t(lang, f"  Zainstalowany albo ostatnio podniesiony do nowej wersji: {d}.",
                        f"  Installed or last upgraded to a new version: {d}."))
        L.append(_t(lang,
            "  Aktualizacje sprawdzisz w Ustawienia › Windows Update. Wersja 25H2 to obecna wersja Windows 11.",
            "  Check updates in Settings › Windows Update. Version 25H2 is the current Windows 11 release."))
        return L

    def _resp_windows_next(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from core.system_footprint import footprint
        fp = footprint()
        w = fp["windows"]
        ok = lambda b: "✓" if b else ("✗" if b is False else "?")  # noqa: E731
        L = [self.PREFIX + _t(lang, " Nowszy Windows na tym komputerze:", " A newer Windows on this PC:")]
        if (w.get("build") or 0) < 22000:
            L.append(_t(lang, "  Windows 11 (oficjalne wymagania):", "  Windows 11 (official requirements):"))
            L.append(f"    {ok(fp['win11_cpu'])} " + _t(lang, "procesor: ", "CPU: ") + (fp["cpu"] or "?"))
            L.append(f"    {ok((fp['ram_gb'] or 0) >= 4)} RAM {fp['ram_gb']} GB (min 4)")
            L.append(f"    {ok(fp['tpm'])} TPM 2.0   {ok(fp['secure_boot'])} Secure Boot")
        else:
            L.append(_t(lang, f"  Masz już Windows 11 ({w.get('display', '')}).", f"  You already run Windows 11 ({w.get('display', '')})."))
        ram = fp.get("ram_gb") or 0
        L.append(_t(lang,
            "  Windows 12 nie jest ogłoszony, więc to szacunek: minimum ok. 8 GB RAM, a dla funkcji AI 16 GB "
            "i układ NPU (tyle dziś wymagają komputery Copilot+).",
            "  Windows 12 is not announced, so this is an estimate: about 8 GB of RAM minimum, and for the AI "
            "features 16 GB and an NPU (what Copilot+ PCs need today)."))
        L.append(f"    {ok(ram >= 8)} RAM {ram} GB (8)   {ok(ram >= 16)} 16 GB (AI)   "
                 f"{ok(fp['npu'])} NPU")
        if ram < 16:
            L.append(_t(lang, "  Najprostszy krok w stronę AI w Windowsie: druga kość RAM do 16 GB.",
                        "  The simplest step towards Windows AI features: RAM up to 16 GB."))
        return L

    def _resp_linux_question(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang, " Linux a ten komputer:", " Linux and this PC:"),
                _t(lang,
                   "  Lżejszy na starcie i w tle: mniej usług, mniej RAM na sam system. Gry ze Steama w większości "
                   "działają przez Proton, ale gry z anti-cheatem (np. Valorant, część strzelanek online) nie ruszą.",
                   "  Lighter at start and in the background: fewer services, less RAM for the system itself. Most "
                   "Steam games run through Proton, but games with anti-cheat (Valorant, some online shooters) will not."),
                _t(lang,
                   "  Jeśli Windows zwalnia przez programy w tle, zwykle szybciej pomaga porządek w autostarcie i usługach. "
                   "PC Workman działa tylko na Windowsie.",
                   "  If Windows is slow because of background programs, tidying startup and services usually helps faster. "
                   "PC Workman runs on Windows only."),
                "  [-> Startup Manager]"]

    # ── the program itself ─────────────────────────────────────────────────────
    def _resp_program_tour(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang, " Poradnik programu jest w środku:", " The program's guide is built in:"),
                _t(lang,
                   "  • Przewodnik (w menu po lewej): nowości, start w 3 krokach i Przewodnik LIVE, który "
                   "prowadzi po programie i podświetla każdą zakładkę.",
                   "  • Guide (left menu): what's new, start in 3 steps, and the LIVE tour that walks through the "
                   "program and highlights each tab."),
                _t(lang,
                   "  • Każda funkcja ma swoją stronę z opisem i zrzutem: pcworkman.dev/features",
                   "  • Every feature has its own page with a description and a screenshot: pcworkman.dev/features"),
                _t(lang,
                   "  • Albo pytaj mnie: „czym jest DeepMonitor”, „co potrafisz”, „gdzie są procesy”.",
                   "  • Or ask me: \"what is DeepMonitor\", \"what can you do\", \"where are the processes\"."),
                "  [-> Guide]"]

    def _resp_background_overview(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            import psutil
            procs = []
            for p in psutil.process_iter(["name", "memory_info"]):
                n = (p.info.get("name") or "")
                mi = p.info.get("memory_info")
                if n and mi:
                    procs.append((n, mi.rss))
            total = len(procs)
            agg = {}
            for n, rss in procs:
                if n.lower() in _SKIP_PROC:
                    continue
                agg[n] = agg.get(n, 0) + rss
            top = sorted(agg.items(), key=lambda x: -x[1])[:5]
            ram = psutil.virtual_memory().percent
        except Exception:
            total, top, ram = 0, [], None
        L = [self.PREFIX + _t(lang, " Co chodzi w tle:", " What runs in the background:")]
        L.append(_t(lang, f"  {total} {_pl(total, 'proces', 'procesy', 'procesów')}, RAM zajęty w {ram:.0f}%." if ram is not None else f"  {total} procesów.",
                    f"  {total} processes, RAM {ram:.0f}% used." if ram is not None else f"  {total} processes."))
        L.append(_t(lang, "  To normalne: sam Windows to ok. 100-150 procesów. Liczy się, kto bierze pamięć:",
                    "  That is normal: Windows alone runs about 100-150. What matters is who takes the memory:"))
        for n, rss in top:
            L.append(f"    {n}  {rss / 1024 ** 2:.0f} MB")
        L.append(_t(lang,
            "  Każdy proces wyjaśniony (co to, czy bezpieczny, ile kosztuje przez 7 dni) jest w Centrum procesów.",
            "  Every process explained (what it is, whether it is safe, what it costs over 7 days) is in Process Center."))
        L.append("  [-> Process Center]  [-> Startup Manager]")
        return L

    # ── stutter in films and series ────────────────────────────────────────────
    def _resp_video_stutter(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from hck_gpt.data import live_sensors as ls
            cpu = float(ls.get("cpu_load", -1) or -1)
            gpu = float(ls.get("gpu_load", -1) or -1)
        except Exception:
            cpu = gpu = -1
        try:
            import psutil
            ram = psutil.virtual_memory().percent
            browsers = sorted({p.info["name"] for p in psutil.process_iter(["name"])
                               if (p.info.get("name") or "").lower() in ("chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe")})
        except Exception:
            ram, browsers = None, []
        L = [self.PREFIX + _t(lang, " Zacinające filmy: sprawdzam, co może być winne.", " Stuttering video: checking what could be at fault.")]
        bits = []
        if cpu >= 0:
            bits.append(f"CPU {cpu:.0f}%")
        if gpu >= 0:
            bits.append(f"GPU {gpu:.0f}%")
        if ram is not None:
            bits.append(f"RAM {ram:.0f}%")
        if bits:
            L.append("  " + _t(lang, "Teraz: ", "Now: ") + " · ".join(bits))
        if cpu >= 85:
            L.append("§WARN " + _t(lang, "Procesor jest zajęty prawie do końca: coś w tle zabiera mu czas.",
                                   "The CPU is nearly fully busy: something in the background takes its time."))
        if ram is not None and ram >= 90:
            L.append("§WARN " + _t(lang, "Pamięć prawie pełna: przeglądarka z wieloma kartami potrafi wtedy klatkować.",
                                   "Memory is nearly full: a browser with many tabs stutters then."))
        L.append(_t(lang, "  Najczęstsze przyczyny, od najprostszej:", "  The usual causes, simplest first:"))
        L.append(_t(lang, "  1. Streaming (Netflix, YouTube): łącze. Sprawdź internet: wpisz „sprawdź internet”.",
                    "  1. Streaming (Netflix, YouTube): the connection. Check it: type \"check my internet\"."))
        L.append(_t(lang, "  2. Przeglądarka: włącz „Użyj akceleracji sprzętowej” w jej ustawieniach (karta graficzna dekoduje wideo).",
                    "  2. The browser: turn on \"Use hardware acceleration\" in its settings (the graphics card decodes video)."))
        L.append(_t(lang, "  3. Plik z dysku: odtwarzacz VLC albo mpv radzi sobie z większością formatów lepiej.",
                    "  3. A file from disk: VLC or mpv handles most formats better."))
        L.append(_t(lang, "  4. Laptop: tryb oszczędzania baterii obcina wydajność; podłącz zasilacz.",
                    "  4. A laptop: battery saver cuts performance; plug in the charger."))
        if browsers:
            L.append(_t(lang, f"  Działające przeglądarki: {', '.join(browsers)}.", f"  Browsers running: {', '.join(browsers)}."))
        return L

    # ── what is used most ──────────────────────────────────────────────────────
    def _top_apps(self, days=7, n=5):
        conn = _conn()
        if conn is None:
            return []
        try:
            # hours in which the program ran at all: one program is many
            # processes, so summing their seconds counted Opera 600 h a week
            rows = conn.execute(
                "SELECT COALESCE(NULLIF(MAX(display_name), ''), process_name) nm, "
                "COUNT(DISTINCT CAST(timestamp / 3600 AS INTEGER)) h, lower(process_name) pn "
                "FROM process_hourly_stats WHERE timestamp >= ? AND process_type != 'system' "
                # a known program or browser, or anything that really worked
                # (Windows' own helpers sit in memory all day at 0 % CPU)
                "AND (process_type IN ('browser', 'program') OR cpu_avg >= 1.0) "
                "GROUP BY lower(process_name) ORDER BY h DESC LIMIT 60", (time.time() - days * 86400,)).fetchall()
        except Exception:
            return []
        out = []
        system_like = ("service host", "host", "runtime broker", "windows", "microsoft windows", "console window host")
        for nm, h, pn in rows:
            if not nm or not h or pn in _SKIP_PROC or (nm or "").lower() in _SKIP_PROC                     or (nm or "").lower().startswith(system_like):
                continue
            if nm.lower().endswith(".exe"):
                try:
                    from core.game_detect import display_name
                    nm = display_name(nm) or nm
                except Exception:
                    pass
                if nm.lower().endswith(".exe"):
                    nm = nm[:-4]
            out.append((nm, float(h)))
            if len(out) >= n:
                break
        return out

    def _resp_usage_top(self, r: ParseResult, lang: str = "pl") -> List[str]:
        top = self._top_apps()
        if not top:
            return [self.PREFIX + _t(lang, " Jeszcze tego nie wiem: potrzebuję kilku godzin historii.",
                                     " I do not know that yet: I need a few hours of history.")]
        L = [self.PREFIX + _t(lang, " Z czego korzystasz najwięcej (ostatnie 7 dni):", " What you use most (last 7 days):")]
        for nm, h in top:
            L.append(f"  • {nm}: {h:.0f} h")
        L.append(_t(lang, "  Godziny, w których program był uruchomiony, z historii Activity Memory.",
                    "  Hours in which the program was running, from Activity Memory's history."))
        L.append("  [-> Process Center]")
        return L

    def _resp_game_suggest(self, r: ParseResult, lang: str = "pl") -> List[str]:
        played = []
        conn = _conn()
        if conn is not None:
            try:
                played = conn.execute(
                    "SELECT process_name, MAX(timestamp) last, SUM(COALESCE(resolved_at, timestamp) - timestamp) s "
                    "FROM events WHERE event_type = 'game_session' AND process_name != '' "
                    "GROUP BY lower(process_name) ORDER BY last ASC").fetchall()
            except Exception:
                played = []
        try:
            # an installer is not a game: "not played for a while: dotnetfx40_full_x86" (2026-11-29)
            from core.learned_profile import real_games
            keep = set(real_games([p[0] for p in played]))
            played = [p for p in played if p[0] in keep]
        except Exception:
            pass
        if not played:
            try:
                from core.learned_profile import _game_names
                n_known = len(_game_names()) or 313
            except Exception:
                n_known = 313
            return [self.PREFIX + _t(lang,
                " Nie widziałem jeszcze, żebyś grał na tym komputerze, więc nie podpowiem z historii. "
                f"Rozpoznaję {n_known} gier: uruchom którąś, a zapamiętam.",
                " I have not seen you play on this PC yet, so I cannot suggest from history. "
                f"I recognise {n_known} games: start one and I will remember it.")]
        L = [self.PREFIX + _t(lang, " Z Twoich gier:", " From your games:")]
        oldest = played[0]
        days = int((time.time() - oldest[1]) / 86400)
        L.append(_t(lang, f"  Dawno nie grane: {oldest[0]} (ostatnio {days} dni temu).",
                    f"  Not played for a while: {oldest[0]} (last {days} days ago)."))
        fav = max(played, key=lambda x: x[2] or 0)
        L.append(_t(lang, f"  Najdłużej grane: {fav[0]}, {_num((fav[2] or 0) / 3600, lang)} h.",
                    f"  Played the longest: {fav[0]}, {(fav[2] or 0) / 3600:.1f} h."))
        L.append(_t(lang, "  Przed grą wpisz „czy pójdzie mi [gra]”, sprawdzę wymagania.",
                    "  Before playing, ask \"can I run [game]\" and I will check the requirements."))
        return L

    # ── what would you do ──────────────────────────────────────────────────────
    def _resp_suggest_actions(self, r: ParseResult, lang: str = "pl") -> List[str]:
        items = []
        try:
            from hck_gpt.responses.flows import _startup_flagged, _short
            flagged, total = _startup_flagged()
            if flagged:
                items.append(("startup", _t(lang,
                    f"Autostart: {len(flagged)} {_pl(len(flagged), 'wpis spowalnia', 'wpisy spowalniają', 'wpisów spowalnia')} start, np. {', '.join(_short(e.get('name')) for e in flagged[:3])}.",
                    f"Startup: {len(flagged)} entries slow the start, e.g. {', '.join(_short(e.get('name')) for e in flagged[:3])}."),
                    "[-> Startup Manager]"))
        except Exception:
            pass
        try:
            import psutil
            ram = psutil.virtual_memory().percent
            if ram >= 85:
                items.append(("ram", _t(lang, f"Pamięć zajęta w {ram:.0f}%: zamknij nieużywane karty i programy albo pozwól TURBO uśpić tło.",
                                        f"Memory {ram:.0f}% used: close unused tabs and programs, or let TURBO put the background to sleep."),
                              "[-> Optimization]"))
            du = psutil.disk_usage(os.environ.get("SystemDrive", "C:") + "\\")
            if du.free / du.total < 0.15:
                items.append(("disk", _t(lang, f"Na dysku systemowym zostało {du.free / 1024 ** 3:.0f} GB: Oczyszczanie i Duplikaty.",
                                         f"{du.free / 1024 ** 3:.0f} GB left on the system drive: Cleanup and Duplicates."),
                              "[-> Cleanup]"))
        except Exception:
            pass
        try:
            from core.system_footprint import footprint
            fp = footprint()
            if len(fp["leftovers"]) >= 20:
                items.append(("left", _t(lang,
                    f"{len(fp['leftovers'])} {_pl(len(fp['leftovers']), 'folder', 'foldery', 'folderów')} w AppData wygląda na pozostałości po usuniętych programach (szacunek): "
                    "nieszkodliwe, ale zajmują miejsce.",
                    f"{len(fp['leftovers'])} folders in AppData look like leftovers of removed programs (an estimate): "
                    "harmless, but they take space."), ""))
        except Exception:
            pass
        L = [self.PREFIX + _t(lang, " Co bym zrobił na tym komputerze, od najważniejszego:",
                              " What I would do on this PC, most important first:")]
        if not items:
            L.append("§OK " + _t(lang, "Nic pilnego. Komputer jest w dobrym stanie.", "Nothing urgent. The PC is in good shape."))
        for i, (_k, txt, link) in enumerate(items[:5], 1):
            L.append(f"  {i}. {txt} {link}".rstrip())
        L.append(_t(lang, "  Sprzętu nie trzeba wymieniać, żeby to zrobić. Pełny przegląd: Raport zdrowia.",
                    "  None of this needs new hardware. A full review: the Health Report."))
        L.append("  [-> Health Report]")
        return L

    def _resp_startup_disable_ask(self, r: ParseResult, lang: str = "pl") -> List[str]:
        raw = (getattr(r, "raw_text", "") or "").lower()
        if "nie wy" in raw or "nic nie wy" in raw:
            return [self.PREFIX + _t(lang,
                " Wyłączam, ale zawsze po Twojej zgodzie: napisz „wyłącz [nazwa]” albo „oczyść autostart”, "
                "a otworzy się karta z opisem i przyciskiem „Zgadzam się”. Każda zmiana ma potem UNDO.",
                " I do turn things off, always after your yes: type \"turn off [name]\" or \"clean up startup\" "
                "and a card opens with the details and an \"I agree\" button. Every change then has UNDO."),
                "  [-> Changes]"]
        hit = None
        try:
            from ui.pages.startup_manager import _read_startup_entries
            hit = best_startup_entry(raw, _read_startup_entries())
        except Exception:
            hit = None
        L = [self.PREFIX + _t(lang, " Autostart:", " Startup:")]
        if hit is not None:
            on = hit.get("_enabled", True)
            L.append(_t(lang,
                f"  {hit.get('name')}: {'włączony' if on else 'już wyłączony'}, wpływ: {_IMPACT_PL.get(hit.get('impact'), '?')}. {hit.get('desc') or ''}".rstrip(),
                f"  {hit.get('name')}: {'enabled' if on else 'already off'}, impact: {hit.get('impact', '?')}. {hit.get('desc') or ''}".rstrip()))
        if hit is not None and hit.get("_enabled", True):
            # the card opens by itself: description, suggestion, one-click decision
            L.append(_t(lang, "  Otwieram kartę z decyzją. Nic nie zmieniam bez Twojego kliknięcia „Zgadzam się”.",
                        "  Opening the decision card. Nothing changes until you click \"I agree\"."))
            L.append("  " + self._act("startup", hit["id"], hit.get("name", "?")[:40]))
            L.append("§CARD startup|" + hit["id"])
        elif hit is None:
            L.append(_t(lang, "  Nie znalazłem takiego wpisu w autostarcie. Lista: napisz „oczyść autostart”.",
                        "  I did not find that entry at startup. The list: type \"clean up startup\"."))
        L.append("  [-> Startup Manager]  [-> Changes]")
        return L

    # ── small talk that deserves a real answer ─────────────────────────────────
    def _resp_date_time(self, r: ParseResult, lang: str = "pl") -> List[str]:
        now = _dt.datetime.now()
        if lang == "en":
            return [self.PREFIX + f" {now:%A, %d %B %Y, %H:%M}."]
        days = ["poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota", "niedziela"]
        months = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia",
                  "września", "października", "listopada", "grudnia"]
        return [self.PREFIX + f" {days[now.weekday()]}, {now.day} {months[now.month - 1]} {now.year}, {now:%H:%M}."]

    def _resp_negative_feedback(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " Rozumiem, nie o to chodziło. Napisz jednym zdaniem, co chcesz sprawdzić albo zrobić, "
            "np. „dlaczego komputer zwalnia”, „wyłącz autostart Discorda”, „ile mam miejsca”.",
            " Got it, that was not it. Say in one sentence what you want to check or do, "
            "e.g. \"why is my PC slow\", \"turn off Discord at startup\", \"how much space do I have\".")]

    def _resp_about_scaling_laws(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
                " Scaling Laws to gra autora PC Workman: tycoon, w którym prowadzisz laboratorium AI, od piwnicy "
                "do serwerowni. Budowana publicznie, jak ten program.",
                " Scaling Laws is the PC Workman author's game: a tycoon where you run an AI lab, from a basement "
                "to a server hall. Built in public, like this program."),
                "  pcworkman.dev/hck-labs/scaling-laws/"]

    # ── decision cards (2026-11-22, core/gpt_actions.py) ───────────────────────
    @staticmethod
    def _act(kind: str, target: str, label: str, verified: bool = True) -> str:
        """Marker the chat panel turns into a clickable name opening the card."""
        clean = label.replace("|", "/").replace("}", ")")
        return "{{act:" + kind + "|" + target + "|" + ("" if verified else "?") + clean + "}}"

    def _resp_startup_cleanup(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from ui.pages.startup_manager import _read_startup_entries
            from core.gpt_actions import program_info
            ents = [e for e in _read_startup_entries() if e.get("_enabled", True)]
        except Exception:
            ents, program_info = [], None
        rank = {"high": 0, "medium": 1, "low": 2}
        rec = {"disable": 0, "delay": 1, "keep": 2}
        worst = sorted(ents, key=lambda ent: (rec.get(ent.get("rec"), 2), rank.get(ent.get("impact"), 2)))
        worst = [e for e in worst if e.get("rec") in ("disable", "delay")][:5]
        L = [self.PREFIX + _t(lang, " Pewnie, bezpiecznie. Nic nie zmieniam bez Twojej zgody.",
                              " Sure, safely. I change nothing without your yes.")]
        if not worst:
            L.append("§OK " + _t(lang, "W autostarcie nie ma nic, co warto wyłączyć.", "Nothing at startup is worth turning off."))
            L.append("  [-> Disabled at startup]")
            return L
        L.append(_t(lang, f"  Top {len(worst)} do wyłączenia (kliknij nazwę: opis, rekomendacja i decyzja jednym kliknięciem):",
                    f"  Top {len(worst)} to turn off (click a name: what it is, the suggestion, and a one-click decision):"))
        imp = {"high": _t(lang, "duży wpływ", "high impact"), "medium": _t(lang, "średni wpływ", "medium impact"),
               "low": _t(lang, "mały wpływ", "low impact")}
        for i, e in enumerate(worst, 1):
            known = True
            try:
                known = program_info(e.get("exe", ""), "", deep=False)["known"] if program_info else True
            except Exception:
                pass
            L.append(f"  {i}. " + self._act("startup", e["id"], e.get("name", "?")[:40], known)
                     + f"  · {imp.get(e.get('impact'), '')}")
        L.append(_t(lang, "  Żółte nazwy to programy spoza bazy PC Workman: karta pokaże, kto je podpisał.",
                    "  Yellow names are programs outside PC Workman's library: the card shows who signed them."))
        L.append(_t(lang, "  Możesz też napisać „wyłącz [nazwa]” albo „opowiedz o [nazwa]”. Każda decyzja ląduje na liście zmian z UNDO.",
                    "  You can also type \"turn off [name]\" or \"tell me about [name]\". Every decision lands on the list of changes with UNDO."))
        return L

    def _resp_undo_help(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core.gpt_actions import history
            h = history()
        except Exception:
            h = []
        applied = [a for a in h if a.get("status") == "applied"]
        L = [self.PREFIX + _t(lang, " Jak cofnąć zmiany:", " How to undo changes:")]
        L.append(_t(lang,
            "  Każda zmiana, na którą zgodziłeś się na karcie hck_GPT, jest na liście zmian z datą i dużym przyciskiem UNDO. "
            "UNDO przywraca dokładnie stan sprzed zmiany.",
            "  Every change you agreed to on a hck_GPT card is on the list of changes, with the date and a big UNDO button. "
            "UNDO restores exactly the state before."))
        if applied:
            L.append(_t(lang, f"  Teraz w mocy: {len(applied)}. Ostatnia:", f"  In effect now: {len(applied)}. The last one:"))
            a = applied[0]
            when = _dt.datetime.fromtimestamp(a.get("ts", 0)).strftime("%d.%m %H:%M")
            L.append(f"    {when}  {a.get('label', a.get('target'))}")
        else:
            L.append(_t(lang, "  Nie ma teraz żadnej zmiany od hck_GPT do cofnięcia.", "  There is no hck_GPT change to undo right now."))
        L.append(_t(lang, "  Autostart wyłączony gdziekolwiek (też w Menedżerze zadań) włączysz w drugiej zakładce listy.",
                    "  Startup entries switched off anywhere (Task Manager too) can be turned back on in the list's second tab."))
        L.append("  [-> Changes]  [-> Disabled at startup]")
        return L

    def _resp_chat_history(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from ui.components.data_viewer import chat_log_path, count_lines
            n = count_lines(chat_log_path())
        except Exception:
            n = 0
        return [self.PREFIX + _t(lang,
                f" Historia naszych rozmów leży tylko na tym komputerze: {n} wpisów. Nic nie wychodzi do internetu.",
                f" Our chat history stays on this PC only: {n} entries. Nothing goes to the internet."),
                _t(lang, "  W Podglądzie danych zobaczysz ją surowo i wyczyścisz przyciskiem CLEANUP, razem z innymi "
                         "danymi, których PC Workman się nauczył.",
                   "  The Data viewer shows it raw and clears it with CLEANUP, next to everything else PC Workman learned."),
                "  [-> Data viewer]"]

    def _resp_disabled_list(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core.gpt_actions import disabled_startup
            items = disabled_startup()
        except Exception:
            items = []
        L = [self.PREFIX + _t(lang, f" Wyłączone w autostarcie: {len(items)}.", f" Off at startup: {len(items)}.")]
        src = {"hck_GPT": "hck_GPT", "PC Workman": _t(lang, "Menedżer autostartu", "Startup Manager"),
               "Windows": _t(lang, "poza PC Workman", "outside PC Workman")}
        for it in items[:8]:
            L.append(f"  • {it['name'][:40]}  ({src.get(it['source'], it['source'])}{', ' + it['when'] if it['when'] else ''})")
        if len(items) > 8:
            L.append(_t(lang, f"  … i {len(items) - 8} więcej.", f"  … and {len(items) - 8} more."))
        L.append("  [-> Disabled at startup]")
        return L
