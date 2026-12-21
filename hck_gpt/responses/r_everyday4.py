"""
Everyday answers, part 4  -  hck_GPT
====================================
2026-11-28: a sweep of 272 questions people really ask about their PC
(colloquial Polish, no Polish letters, typos, English) found 22 subjects
with no answer at all. Each answer here reads this PC first where Windows
can tell (registry, the hardware scan, the minutes PC Workman recorded)
and says plainly when a figure is an estimate.

    power_cost        "ile prądu zużywa mój komputer"
    psu_size          "jaki zasilacz potrzebuję", "ile watów do rtx 4070"
    sleep_vs_shutdown "wyłączać czy usypiać", "czy mogę zostawić na noc"
    fast_startup      "co to jest szybkie uruchamianie"
    game_mode         "czy włączyć tryb gry"
    hags              "sprzętowe planowanie GPU"
    cpu_cores         "ile mam rdzeni"
    ssd_vs_hdd        "czy mam SSD czy HDD", "czy warto kupić SSD"
    defrag            "czy defragmentować dysk"
    monitor_no_signal "monitor nie ma sygnału"
    mouse_lag         "myszka laguje", "input lag"
    laptop_charging   "laptop nie ładuje", "czy trzymać na ładowarce"
    bios_update       "czy aktualizować BIOS"
    resizable_bar     "co to Resizable BAR"
    dpc_latency       "co to DPC latency"
    wifi_vs_cable     "kabel czy Wi-Fi do gier"
    screen_tearing    "rwanie obrazu", "vsync czy gsync"
    shader_stutter    "przycięcia przy kompilacji shaderów"
    browser_heavy     "czemu Chrome tyle zużywa", "najlżejsza przeglądarka"
    cpu_100_idle      "procesor na 100% bez powodu"
    disk_100          "dysk na 100%"
    gpu_not_used      "gra chodzi na zintegrowanej"
"""
from __future__ import annotations

import time

from hck_gpt.responses.common import List, ParseResult, _t

# price used for the electricity estimate: Polish household tariff with
# distribution, gross, 2026 (about 1.1 zl per kWh); stated in the answer
PRICE_PLN_KWH = 1.1


# readable names for "you were just asking about ..." (chat_handler fallback);
# it printed the intent name ("psu size") before (2026-11-28)
_TOPIC = {
    "sensor_history": ("historia czujników", "sensor history"),
    "temp_drift": ("temperatura wyższa niż zwykle", "warmer than usual"),
    "power_cost": ("zużycie prądu", "electricity use"), "psu_size": ("zasilacz", "power supply"),
    "sleep_vs_shutdown": ("uśpienie czy wyłączanie", "sleep or shut down"),
    "memory_integrity": ("Integralność pamięci", "Memory Integrity"),
    "fast_startup": ("szybkie uruchamianie", "Fast Startup"), "game_mode": ("tryb gry", "Game Mode"),
    "hags": ("sprzętowe planowanie GPU", "GPU scheduling"), "cpu_cores": ("rdzenie procesora", "CPU cores"),
    "ssd_vs_hdd": ("SSD czy HDD", "SSD or HDD"), "defrag": ("defragmentacja", "defragmenting"),
    "monitor_no_signal": ("brak sygnału na monitorze", "no signal on the monitor"),
    "mouse_lag": ("opóźnienie myszy", "mouse lag"), "laptop_charging": ("ładowanie laptopa", "laptop charging"),
    "bios_update": ("aktualizacja BIOS-u", "BIOS update"), "resizable_bar": ("Resizable BAR", "Resizable BAR"),
    "dpc_latency": ("DPC latency", "DPC latency"), "wifi_vs_cable": ("kabel czy Wi-Fi", "cable or Wi-Fi"),
    "screen_tearing": ("rwanie obrazu", "screen tearing"), "shader_stutter": ("przycięcia od shaderów", "shader stutter"),
    "browser_heavy": ("przeglądarka i RAM", "browser and RAM"), "cpu_100_idle": ("procesor na 100%", "CPU at 100%"),
    "disk_100": ("dysk na 100%", "disk at 100%"), "gpu_not_used": ("gra na zintegrowanej grafice", "game on integrated graphics"),
}


def topic_label(intent: str, lang: str = "pl"):
    pair = _TOPIC.get(intent)
    return (pair[1] if lang == "en" else pair[0]) if pair else None


def _n(v, lang, nd=1):
    s = f"{v:.{nd}f}"
    return s.replace(".", ",") if lang != "en" else s


def _platform():
    try:
        from core.hardware_compat import current_platform
        return current_platform() or {}
    except Exception:
        return {}


def _reg(root_name: str, path: str, name: str):
    """One registry value, read only; None when absent or not on Windows."""
    try:
        import winreg
        root = getattr(winreg, root_name)
        with winreg.OpenKey(root, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except Exception:
        return None


def _week_usage():
    """(minutes recorded in 7 days, avg CPU %, avg GPU %) or None."""
    try:
        from hck_stats_engine.db_manager import db_manager
        if not db_manager.is_ready:
            return None
        con = db_manager.get_connection()
        row = con.execute(
            "SELECT COUNT(*), AVG(cpu_avg), AVG(gpu_avg) FROM minute_stats WHERE timestamp > ?",
            (time.time() - 7 * 86400,)).fetchone()
        if not row or not row[0]:
            return None
        return int(row[0]), float(row[1] or 0.0), float(row[2] or 0.0)
    except Exception:
        return None


def estimate_watts(cpu_tdp: float, gpu_tdp: float, cpu_pct: float, gpu_pct: float,
                   laptop: bool = False) -> float:
    """Average draw at the wall, a rough model: the rest of the PC (board,
    RAM, drives, fans, PSU losses) plus CPU and GPU from idle to full in
    proportion to their recorded load. Monitor not included."""
    base = 12.0 if laptop else 45.0
    cpu = cpu_tdp * (0.12 + 0.88 * max(0.0, min(cpu_pct, 100.0)) / 100.0)
    gpu = gpu_tdp * (0.08 + 0.92 * max(0.0, min(gpu_pct, 100.0)) / 100.0) if gpu_tdp else 0.0
    return base + cpu + gpu


def recommended_psu(gpu_rec: int, cpu_tdp: int) -> int:
    """The GPU maker's PSU figure assumes a typical CPU; a hungry one adds 100 W."""
    rec = gpu_rec or 450
    if cpu_tdp >= 150:
        rec += 100
    return int(rec)


class MoreEverydayResponses4:

    # ── power and electricity ─────────────────────────────────────────────────
    def _resp_power_cost(self, r: ParseResult, lang: str = "pl") -> List[str]:
        plat = _platform()
        cpu, gpu = plat.get("cpu") or {}, plat.get("gpu") or {}
        laptop = bool(gpu.get("laptop"))
        cpu_tdp = float(cpu.get("tdp") or (28 if laptop else 65))
        gpu_tdp = float(gpu.get("tdp") or 0)
        use = _week_usage()
        if use:
            minutes, cpu_pct, gpu_pct = use
            hours_day = minutes / 60.0 / 7.0
        else:
            cpu_pct, gpu_pct, hours_day = 20.0, 15.0, 6.0
        watts = estimate_watts(cpu_tdp, gpu_tdp, cpu_pct, gpu_pct, laptop)
        kwh_month = watts * hours_day * 30 / 1000.0
        lines = [self.PREFIX + _t(lang,
            f" Szacunek dla tego komputera: średnio około {watts:.0f} W z gniazdka (bez monitora).",
            f" Estimate for this PC: about {watts:.0f} W at the wall on average (monitor not included).")]
        if use:
            lines.append(_t(lang,
                f"  Z 7 dni nagranych przez PC Workman: {_n(hours_day, lang)} h dziennie, CPU średnio {cpu_pct:.0f}%, GPU {gpu_pct:.0f}%.",
                f"  From 7 days PC Workman recorded: {_n(hours_day, lang)} h a day, CPU {cpu_pct:.0f}% on average, GPU {gpu_pct:.0f}%."))
        else:
            lines.append(_t(lang,
                "  Nie mam jeszcze tygodnia nagrań, liczę 6 h dziennie przy lekkiej pracy.",
                "  There is no week of recordings yet, so I count 6 h a day of light use."))
        lines.append(_t(lang,
            f"  To około {_n(kwh_month, lang)} kWh miesięcznie, czyli ok. {kwh_month * PRICE_PLN_KWH:.0f} zł "
            f"(przy {_n(PRICE_PLN_KWH, lang)} zł za kWh, sprawdź swoją stawkę na rachunku).",
            f"  That is about {_n(kwh_month, lang)} kWh a month; multiply by your price per kWh."))
        lines.append(_t(lang,
            "  Najwięcej zmienia: granie (GPU pod obciążeniem bierze kilka razy więcej niż w spoczynku) "
            "i godziny włączenia. Uśpienie zamiast zostawiania włączonego na noc to 1-3 W zamiast kilkudziesięciu.",
            "  What changes it most: gaming (a loaded GPU draws several times its idle power) and the hours "
            "it is on. Sleep instead of leaving it on overnight is 1-3 W instead of tens."))
        lines.append(_t(lang,
            "  To model z mocy podzespołów, nie pomiar. Dokładnie zmierzy tylko watomierz w gniazdku (ok. 30-50 zł).",
            "  This is a model from the parts' power, not a measurement. Only a plug-in power meter measures it exactly."))
        return lines

    def _resp_psu_size(self, r: ParseResult, lang: str = "pl") -> List[str]:
        plat = _platform()
        cpu = plat.get("cpu") or {}
        target = None
        try:
            from core.hardware_compat import identify_gpu, named_gpus
            target = (named_gpus(r.raw_text or "") or [identify_gpu(r.raw_text or "")])[0]
        except Exception:
            target = None
        gpu = target or plat.get("gpu") or {}
        if gpu.get("laptop"):
            return [self.PREFIX + _t(lang,
                f" {gpu.get('label', 'Ta karta')} to układ laptopowy: zasilacz jest w zestawie z laptopem, "
                "używaj oryginalnego albo o tej samej mocy (W) i napięciu.",
                f" {gpu.get('label', 'That GPU')} is a laptop chip: the power adapter comes with the laptop; "
                "use the original or one with the same wattage and voltage.")]
        cpu_tdp = int(cpu.get("tdp") or 65)
        if gpu:
            rec = recommended_psu(int(gpu.get("rec_psu") or 0), cpu_tdp)
            who = _t(lang, "z tą kartą" if target else "dla tego komputera",
                     "with that card" if target else "for this PC")
            lines = [self.PREFIX + _t(lang,
                f" Zasilacz {who}: {rec} W, dobrej marki, minimum 80 PLUS Bronze.",
                f" PSU {who}: {rec} W, a good brand, 80 PLUS Bronze or better.")]
            # "is 550 W enough for a 5070": the watts the question names (2026-12-13)
            import re
            m = re.search(r"\b(\d{3,4}) ?(?:w|wat\w*)\b", (r.raw_text or "").lower())
            have = int(m.group(1)) if m else 0
            if have >= rec:
                lines[0] = self.PREFIX + _t(lang, f" Tak, {have} W wystarczy. Zalecane {who}: {rec} W.",
                                            f" Yes, {have} W is enough. Recommended {who}: {rec} W.")
            elif have >= rec - 100:
                lines[0] = self.PREFIX + _t(lang, f" {have} W jest na styk: zwykle ruszy z dobrym zasilaczem, zalecane {who} jest {rec} W.",
                                            f" {have} W is borderline: a good unit usually copes, recommended {who} is {rec} W.")
            elif have:
                lines[0] = self.PREFIX + _t(lang, f" Nie, {have} W to za mało. Zalecane {who}: {rec} W.",
                                            f" No, {have} W is too little. Recommended {who}: {rec} W.")
            lines.append(_t(lang,
                f"  {gpu.get('label', 'GPU')}: do {gpu.get('tdp', '?')} W; {cpu.get('label', 'CPU')}: do {cpu_tdp} W.",
                f"  {gpu.get('label', 'GPU')}: up to {gpu.get('tdp', '?')} W; {cpu.get('label', 'CPU')}: up to {cpu_tdp} W."))
        else:
            lines = [self.PREFIX + _t(lang,
                " Bez karty graficznej wystarczy 400-450 W dobrej marki.",
                " Without a graphics card, 400-450 W from a good brand is enough.")]
        lines.append(_t(lang,
            "  Ważniejsze od liczby watów: sprawdzona marka i model (Corsair RM, Seasonic Focus, be quiet! Pure Power, MSI MAG...), "
            "wtyczki pasujące do karty (8-pin albo 12V-2x6) i zapas ok. 20%. Tani zasilacz bez certyfikatu to częsty powód restartów w grach.",
            "  More important than the watts: a proven brand and model, the right plugs for the card (8-pin or 12V-2x6) "
            "and about 20% headroom. A cheap uncertified PSU is a common cause of restarts in games."))
        return lines

    def _resp_sleep_vs_shutdown(self, r: ParseResult, lang: str = "pl") -> List[str]:
        lines = [self.PREFIX + _t(lang,
            " Na co dzień uśpienie jest w porządku: komputer budzi się w kilka sekund i bierze 1-3 W.",
            " For everyday use sleep is fine: the PC wakes in seconds and draws 1-3 W.")]
        lines.append(_t(lang,
            "  Pełne wyłączenie albo restart raz na kilka dni czyści pamięć i kończy aktualizacje. "
            "Zostawienie włączonego na noc niczego nie psuje, ale to kilkadziesiąt watów przez 8 godzin.",
            "  A full shutdown or restart every few days clears the memory and finishes updates. Leaving it on "
            "overnight harms nothing, but it is tens of watts for 8 hours."))
        lines.append(_t(lang,
            "  Uwaga: w Windows „Zamknij” przy włączonym szybkim uruchamianiu to nie pełne wyłączenie; pełny start daje dopiero „Uruchom ponownie”.",
            "  Note: with Fast Startup on, Windows' \"Shut down\" is not a full shutdown; only \"Restart\" gives a clean start."))
        lines.append(_t(lang,
            "  Ile dziś był włączony i kiedy spał, powie Historia (zapytaj „czy komputer spał”).",
            "  How long it was on today and when it slept: History (ask \"did my PC sleep\")."))
        return lines

    def _resp_fast_startup(self, r: ParseResult, lang: str = "pl") -> List[str]:
        v = _reg("HKEY_LOCAL_MACHINE", r"SYSTEM\CurrentControlSet\Control\Session Manager\Power", "HiberbootEnabled")
        state = {1: _t(lang, "WŁĄCZONE", "ON"), 0: _t(lang, "wyłączone", "off")}.get(v)
        lines = [self.PREFIX + _t(lang,
            " Szybkie uruchamianie: „Zamknij” zapisuje jądro Windows na dysk, więc następny start jest szybszy.",
            " Fast Startup: \"Shut down\" saves the Windows kernel to disk so the next start is quicker.")]
        if state:
            lines.append(_t(lang, f"  Na tym komputerze: {state}.", f"  On this PC: {state}."))
        lines.append(_t(lang,
            "  Wada: sterowniki i błędy przechodzą z sesji na sesję, a „czas pracy” w Menedżerze zadań rośnie dniami. "
            "Na SSD zysk to zwykle 2-5 sekund. Jeśli coś dziwnie działa po starcie, a po „Uruchom ponownie” jest dobrze, "
            "warto je wyłączyć: Panel sterowania > Opcje zasilania > Wybierz działanie przycisków zasilania.",
            "  The catch: drivers and glitches carry over between sessions, and Task Manager's uptime grows for days. "
            "On an SSD the gain is usually 2-5 seconds. If something misbehaves after a start but a Restart fixes it, "
            "turn it off: Control Panel > Power Options > Choose what the power buttons do."))
        return lines

    def _resp_game_mode(self, r: ParseResult, lang: str = "pl") -> List[str]:
        v = _reg("HKEY_CURRENT_USER", r"Software\Microsoft\GameBar", "AutoGameModeEnabled")
        on = v is None or v == 1
        lines = [self.PREFIX + _t(lang,
            f" Tryb gry Windows jest tu {'WŁĄCZONY' if on else 'wyłączony'}.",
            f" Windows Game Mode is {'ON' if on else 'off'} here.")]
        lines.append(_t(lang,
            "  Zostaw włączony: daje grze pierwszeństwo do procesora i wstrzymuje instalację aktualizacji w trakcie gry. "
            "Wyłączać warto tylko na próbę, gdy konkretna gra po nim gorzej chodzi (rzadkie, starsze tytuły).",
            "  Leave it on: it gives the game priority on the CPU and holds update installs while you play. "
            "Turn it off only to test a specific game that runs worse with it (rare, older titles)."))
        lines.append(_t(lang,
            "  Ustawienia > Granie > Tryb gry. Więcej daje Turbo Boost w PC Workman (plan zasilania, zamknięcie tła).",
            "  Settings > Gaming > Game Mode. Turbo Boost in PC Workman does more (power plan, closing the background)."))
        return lines

    def _resp_memory_integrity(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """2026-12-05: the November 2026 update turns it on by itself on
        eligible PCs. This PC's state, when it changed and, when RTSS
        measured games on both sides, what it cost here."""
        try:
            from core.memory_integrity import report, describe_games
            rep = report()
        except Exception:
            rep, describe_games = {"state": "off", "change": None, "games": []}, None
        on = rep.get("state") == "on"
        lines = [self.PREFIX + _t(lang,
            " Integralność pamięci (Izolacja rdzenia, HVCI) pilnuje, żeby do jądra Windows nie dostał się "
            "niepodpisany albo podmieniony sterownik. Chroni przed częścią ataków, ale kosztuje trochę wydajności.",
            " Memory Integrity (Core isolation, HVCI) keeps unsigned or tampered drivers out of the Windows "
            "kernel. It blocks some attacks, at a small cost in performance.")]
        lines.append(_t(lang, f"  Na tym komputerze: {'WŁĄCZONA' if on else 'wyłączona'}.",
                        f"  On this PC: {'ON' if on else 'off'}."))
        ch = rep.get("change")
        if ch:
            import datetime
            day = datetime.datetime.fromtimestamp(ch["ts"]).strftime("%d.%m.%Y")
            lines.append(_t(lang,
                f"  Zmiana zapisana {day}: {'wyłączona -> włączona' if ch.get('after') == 'on' else 'włączona -> wyłączona'}.",
                f"  Change recorded on {day}: {'off -> on' if ch.get('after') == 'on' else 'on -> off'}."))
        games = rep.get("games") or []
        if games and describe_games:
            lines.append("§NOTE " + _t(lang, "W Twoich grach (przed i po zmianie, pomiar RTSS):",
                                       "In your games (before and after the change, RTSS):"))
            lines += ["  · " + x for x in describe_games(games, lang)]
        elif not ch:
            lines.append(_t(lang,
                "  Pilnuję tego: jeśli aktualizacja ją przełączy, zapiszę dzień i porównam FPS Twoich gier przed i po.",
                "  I keep an eye on it: if an update switches it, I note the day and compare your games' FPS before and after."))
        if not rep.get("measured_sessions"):
            lines.append(_t(lang,
                "  FPS mierzę przez RTSS (RivaTuner, instalowany z MSI Afterburnerem); bez niego porównania gier nie będzie.",
                "  FPS comes from RTSS (RivaTuner, installed with MSI Afterburner); without it there is no game comparison."))
        if ch and not games:
            lines.append(_t(lang,
                "  Do porównania w grach potrzebuję sesji z pomiarem FPS (RTSS) przed i po zmianie; po kilku "
                "graniach pokażę różnicę.",
                "  To compare games I need sessions with an FPS reading (RTSS) on both sides of the change; "
                "after a few sessions I will show the difference."))
        lines.append(_t(lang,
            "  Od aktualizacji z listopada 2026 Windows 11 włącza ją sam na zgodnych komputerach. Testy: w grach "
            "zwykle do 5% FPS, czasem około 10%, a 1% low potrafi spaść bardziej; najmocniej w grach, w których "
            "ogranicza procesor.",
            "  Since the November 2026 update Windows 11 turns it on by itself on eligible PCs. Tests: usually "
            "under 5% FPS in games, around 10% in some, with 1% lows hit harder; most in CPU-limited games."))
        lines.append(_t(lang,
            "  Moja rada: zostaw włączoną, jeśli nie czujesz różnicy albo komputer służy też do pracy i bankowości. "
            "Wyłączenie ma sens na komputerze tylko do gier, gdy pomiar pokazuje realną stratę. Zmienisz to w "
            "Zabezpieczenia Windows > Zabezpieczenia urządzenia > Szczegóły izolacji rdzenia (wymaga restartu). "
            "Nie zmieniam tego za Ciebie.",
            "  My advice: keep it on if you feel no difference or the PC is also for work and banking. Turning it "
            "off makes sense on a gaming-only PC when the measurement shows a real loss. Change it in Windows "
            "Security > Device security > Core isolation details (needs a restart). I do not change it for you."))
        return lines

    def _resp_hags(self, r: ParseResult, lang: str = "pl") -> List[str]:
        v = _reg("HKEY_LOCAL_MACHINE", r"SYSTEM\CurrentControlSet\Control\GraphicsDrivers", "HwSchMode")
        state = {2: _t(lang, "WŁĄCZONE", "ON"), 1: _t(lang, "wyłączone", "off")}.get(v)
        lines = [self.PREFIX + _t(lang,
            " Sprzętowe planowanie GPU (HAGS): karta sama układa swoją kolejkę zadań zamiast procesora.",
            " Hardware-accelerated GPU scheduling (HAGS): the card manages its own work queue instead of the CPU.")]
        if state:
            lines.append(_t(lang, f"  Na tym komputerze: {state}.", f"  On this PC: {state}."))
        lines.append(_t(lang,
            "  Potrzebne do generowania klatek (DLSS 3 / FSR 3 Frame Generation) na RTX 40/50. Poza tym różnica to zwykle "
            "0-3%, czasem mniejsze opóźnienie przy słabszym procesorze. Gdy po włączeniu pojawią się przycięcia, wyłącz. "
            "Ustawienia > System > Ekran > Grafika > Zmień domyślne ustawienia grafiki; wymaga restartu.",
            "  Needed for Frame Generation (DLSS 3 / FSR 3) on RTX 40/50. Otherwise the difference is usually 0-3%, "
            "sometimes lower latency with a weaker CPU. If stutters appear after turning it on, turn it off. "
            "Settings > System > Display > Graphics > Change default graphics settings; needs a restart."))
        return lines

    # ── hardware facts ────────────────────────────────────────────────────────
    def _resp_cpu_cores(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            import psutil
            phys, logi = psutil.cpu_count(logical=False), psutil.cpu_count(logical=True)
        except Exception:
            phys = logi = None
        cpu = (_platform().get("cpu") or {})
        name = cpu.get("label") or _t(lang, "Twój procesor", "Your CPU")
        if not phys:
            return [self.PREFIX + _t(lang, " Nie udało się odczytać liczby rdzeni.", " Could not read the core count.")]
        lines = [self.PREFIX + _t(lang,
            f" {name}: {phys} rdzeni, {logi} wątków.",
            f" {name}: {phys} cores, {logi} threads.")]
        if cpu.get("cores") and cpu.get("threads") and cpu["cores"] != phys:
            lines.append(_t(lang,
                f"  Według specyfikacji: {cpu['cores']} rdzeni / {cpu['threads']} wątków (część może być wyłączona w BIOS-ie).",
                f"  The spec says {cpu['cores']} cores / {cpu['threads']} threads (some may be off in the BIOS)."))
        lines.append(_t(lang,
            "  Dla gier liczy się dziś 6-8 rdzeni; więcej pomaga przy montażu wideo, kompilacji, streamingu w tle.",
            "  Games today want 6-8 cores; more helps video editing, compiling and streaming on the side."))
        return lines

    def _resp_ssd_vs_hdd(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core.pc_insight import disks
            ds = disks()
        except Exception:
            ds = []
        lines = [self.PREFIX + _t(lang, " Twoje dyski:", " Your drives:")]
        has_hdd = False
        for d in ds:
            media = (d.get("media") or "").upper()
            bus = (d.get("bus") or "").upper()
            kind = "NVMe SSD" if "NVME" in bus else "SSD" if "SSD" in media else "HDD" if "HDD" in media else "?"
            has_hdd = has_hdd or kind == "HDD"
            lines.append(f"  {d.get('name') or '?'}  {d.get('size_gb', '?')} GB  {kind}")
        if not ds:
            lines.append(_t(lang, "  Nie udało się odczytać typu dysków.", "  Could not read the drive types."))
        elif not has_hdd and all("?" not in l for l in lines[1:]):
            lines.append(_t(lang,
                "  Wszystkie dyski to SSD: tu nic więcej nie zyskasz, dysk nie jest wąskim gardłem.",
                "  Every drive is an SSD: nothing more to gain here, the drive is not the bottleneck."))
            return lines
        lines.append(_t(lang,
            "  Windows i gry na SSD to największa różnica w odczuciu szybkości za najmniejsze pieniądze: start w kilkanaście sekund zamiast minuty. "
            "HDD zostaw na zdjęcia, filmy i kopie.",
            "  Windows and games on an SSD are the biggest felt speed-up for the least money: a start in seconds instead "
            "of a minute. Keep the HDD for photos, videos and backups."))
        if has_hdd:
            lines.append(_t(lang,
                "  Masz HDD: jeśli system jest na nim, SSD 500 GB-1 TB to pierwszy upgrade, który bym zrobił.",
                "  You have an HDD: if Windows is on it, a 500 GB-1 TB SSD is the first upgrade I would make."))
        return lines

    def _resp_defrag(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " SSD nie defragmentuj: nic nie przyspieszy, a zużywa zapisy. Windows sam robi na SSD „optymalizację” (TRIM) raz w tygodniu, to jest w porządku.",
            " Do not defragment an SSD: it gains nothing and uses up writes. Windows runs \"optimize\" (TRIM) on SSDs weekly by itself, which is right."),
            _t(lang,
            "  HDD: Windows defragmentuje go automatycznie co tydzień. Ręcznie tylko gdy „Defragmentuj i optymalizuj dyski” pokazuje ponad 10% fragmentacji.",
            "  HDD: Windows defragments it weekly by itself. By hand only when \"Defragment and Optimize Drives\" shows over 10%.")]

    # ── symptoms ──────────────────────────────────────────────────────────────
    def _resp_monitor_no_signal(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " Brak sygnału, po kolei od najczęstszego:",
            " No signal, most common causes first:"),
            _t(lang,
            "  1. Kabel w karcie graficznej, nie w płycie głównej (przy karcie gniazda w płycie zwykle nie działają).\n"
            "  2. Wejście monitora: przycisk Input/Source, wybierz HDMI/DP, do którego jest kabel.\n"
            "  3. Inny kabel albo inne gniazdo; DisplayPort potrafi „zasnąć”, wyjmij i włóż.\n"
            "  4. Komputer startuje? Wentylatory, diody na płycie (CPU/DRAM/VGA/BOOT) wskazują, co stoi. Świeci DRAM: wyjmij i włóż RAM.\n"
            "  5. Po aktualizacji sterownika: Win+Ctrl+Shift+B resetuje sterownik grafiki.",
            "  1. Cable in the graphics card, not the motherboard (with a card, the board's outputs usually do nothing).\n"
            "  2. The monitor's input: Input/Source button, choose the HDMI/DP the cable is in.\n"
            "  3. Another cable or port; DisplayPort can \"sleep\", unplug and replug.\n"
            "  4. Does the PC start? Fans and the board's LEDs (CPU/DRAM/VGA/BOOT) show what is stuck. DRAM lit: reseat the RAM.\n"
            "  5. After a driver update: Win+Ctrl+Shift+B resets the graphics driver.")]

    def _resp_mouse_lag(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " Opóźniona albo skacząca myszka, co sprawdzić:",
            " Delayed or jumpy mouse, what to check:"),
            _t(lang,
            "  - Bezprzewodowa: odbiornik bliżej (przedłużacz USB na biurko), z dala od portów USB 3.0 i routera; bateria.\n"
            "  - W grze: V-Sync i limit klatek dodają opóźnienie; NVIDIA Reflex / AMD Anti-Lag je zmniejsza. Tryb pełnoekranowy zamiast okna.\n"
            "  - Gdy laguje też na pulpicie: procesor na 100% albo „DPC latency” sterownika (zapytaj o DPC latency).\n"
            "  - Inny port USB (z tyłu, prosto w płycie), bez koncentratora.",
            "  - Wireless: receiver closer (USB extension on the desk), away from USB 3.0 ports and the router; battery.\n"
            "  - In games: V-Sync and frame caps add delay; NVIDIA Reflex / AMD Anti-Lag reduce it. Fullscreen instead of windowed.\n"
            "  - If it lags on the desktop too: CPU at 100% or a driver's DPC latency (ask about DPC latency).\n"
            "  - Another USB port (at the back, straight on the board), no hub.")]

    def _resp_laptop_charging(self, r: ParseResult, lang: str = "pl") -> List[str]:
        bat = None
        try:
            import psutil
            bat = psutil.sensors_battery()
        except Exception:
            bat = None
        lines = [self.PREFIX + (
            _t(lang, f" Bateria teraz: {bat.percent:.0f}%, {'podłączona do ładowarki' if bat.power_plugged else 'na baterii'}.",
               f" Battery now: {bat.percent:.0f}%, {'plugged in' if bat.power_plugged else 'on battery'}.")
            if bat else _t(lang, " Nie widzę baterii (komputer stacjonarny?).", " I do not see a battery (a desktop?)."))]
        lines.append(_t(lang,
            "  Trzymanie na ładowarce jest w porządku, baterię najbardziej męczy stałe 100% w cieple. Jeśli producent ma "
            "„tryb ochrony baterii” / limit 80% (Lenovo Vantage, MyASUS, Dell Power Manager), włącz go.",
            "  Staying plugged in is fine; what wears a battery most is sitting at 100% while warm. If the maker has a "
            "battery care mode / 80% limit (Lenovo Vantage, MyASUS, Dell Power Manager), turn it on."))
        lines.append(_t(lang,
            "  Nie ładuje: inne gniazdko i ładowarka o tej samej mocy, kabel przy wtyczce, a gdy stoi na np. 80% to zwykle właśnie ten limit, nie usterka.",
            "  Not charging: another outlet and a charger of the same wattage, the cable near the plug; stuck at e.g. 80% is usually that limit, not a fault."))
        return lines

    def _resp_bios_update(self, r: ParseResult, lang: str = "pl") -> List[str]:
        board = ""
        try:
            from core.hardware_compat import _detector_data
            mb = (_detector_data().get("motherboard") or {})
            board = " ".join(x for x in (mb.get("manufacturer", ""), mb.get("product", "")) if x).strip()
        except Exception:
            board = ""
        lines = [self.PREFIX + _t(lang,
            " BIOS aktualizuj, gdy masz powód: nowy procesor wymaga nowszego BIOS-u, poprawka stabilności lub bezpieczeństwa "
            "z listy zmian producenta, problem z pamięcią RAM/XMP. „Bo jest nowszy” to za mało.",
            " Update the BIOS when there is a reason: a new CPU needs it, a stability or security fix in the maker's "
            "changelog, a RAM/XMP problem. \"Because there is a newer one\" is not enough.")]
        if board:
            lines.append(_t(lang, f"  Twoja płyta: {board}. BIOS tylko ze strony producenta, dla dokładnie tego modelu i rewizji.",
                            f"  Your board: {board}. BIOS only from the maker's site, for exactly this model and revision."))
        lines.append(_t(lang,
            "  Bezpiecznie: plik z pendrive'a przez narzędzie w BIOS-ie (M-Flash, Q-Flash, EZ Flash), bez wyłączania prądu w trakcie. "
            "Po aktualizacji XMP/EXPO i ustawienia wentylatorów wracają do domyślnych, trzeba je włączyć ponownie.",
            "  Safely: the file from a USB stick through the BIOS's own tool (M-Flash, Q-Flash, EZ Flash), never cutting power. "
            "After it XMP/EXPO and fan settings are back to defaults; set them again."))
        return lines

    def _resp_resizable_bar(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " Resizable BAR (u AMD: Smart Access Memory) pozwala procesorowi sięgać do całej pamięci karty naraz. "
            "W części gier daje 0-10% FPS, w innych nic.",
            " Resizable BAR (AMD: Smart Access Memory) lets the CPU reach all of the card's memory at once. "
            "Some games gain 0-10% FPS, others nothing."),
            _t(lang,
            "  Potrzebne: RTX 30+ / RX 6000+ / Intel Arc (dla Arc obowiązkowe), procesor Intel 10. gen.+ / Ryzen 3000+, "
            "w BIOS-ie „Above 4G Decoding” i „Re-Size BAR” włączone, CSM wyłączony. Stan sprawdzisz w panelu NVIDIA (Informacje o systemie) albo w AMD Software.",
            "  Needs: RTX 30+ / RX 6000+ / Intel Arc (required for Arc), Intel 10th gen+ / Ryzen 3000+ CPU, "
            "BIOS \"Above 4G Decoding\" and \"Re-Size BAR\" on, CSM off. Check it in NVIDIA Control Panel (System Information) or AMD Software.")]

    def _resp_dpc_latency(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " DPC latency to czas, w jakim sterowniki oddają procesor. Gdy jakiś sterownik trzyma go za długo, "
            "trzeszczy dźwięk, myszka skacze i gra przycina mimo wysokich FPS.",
            " DPC latency is how long drivers hold the CPU. When one holds it too long, audio crackles, the mouse "
            "jumps and games stutter despite high FPS."),
            _t(lang,
            "  Sprawdzisz darmowym LatencyMon (zakładka Drivers pokaże winowajcę). Najczęściej: sterownik Wi-Fi/sieci, "
            "dźwięku, stary sterownik karty, oszczędzanie energii procesora. Pomaga aktualny sterownik z producenta i plan zasilania „Zrównoważony” lub wyższy.",
            "  Check it with free LatencyMon (the Drivers tab shows the culprit). Usually: the Wi-Fi/network or audio driver, "
            "an old GPU driver, CPU power saving. A current driver from the maker and a Balanced or higher power plan help.")]

    def _resp_wifi_vs_cable(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " Do gier kabel: ping stabilny, bez skoków i zgubionych pakietów. Wi-Fi daje często dobrą prędkość, ale ping skacze, "
            "gdy ktoś inny korzysta z sieci albo za ścianą jest mikrofalówka.",
            " For games, a cable: a steady ping, no spikes or lost packets. Wi-Fi often gives good speed, but ping jumps "
            "when someone else uses the network or there is a wall and a microwave in the way."),
            _t(lang,
            "  Gdy kabla nie da się położyć: Wi-Fi 5 GHz zamiast 2,4 GHz, router w zasięgu wzroku, albo zestaw powerline (sieć przez gniazdka). "
            "PC Workman pokaże ping i straty: zapytaj „jak mój internet”.",
            "  If a cable is not possible: 5 GHz Wi-Fi instead of 2.4 GHz, the router in line of sight, or a powerline kit. "
            "PC Workman shows ping and loss: ask \"how is my internet\".")]

    def _resp_screen_tearing(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " Rwanie obrazu: karta wysyła klatkę w połowie odświeżania monitora.",
            " Tearing: the card sends a frame halfway through the monitor's refresh."),
            _t(lang,
            "  Najlepiej: G-Sync / FreeSync włączone (monitor i panel karty) + limit klatek 3 poniżej odświeżania (np. 141 przy 144 Hz). "
            "Bez nich V-Sync usuwa rwanie, ale dodaje opóźnienie. W grach rywalizacyjnych część osób woli rwanie i najniższe opóźnienie.",
            "  Best: G-Sync / FreeSync on (monitor and the card's panel) + a frame cap 3 below the refresh (e.g. 141 at 144 Hz). "
            "Without them V-Sync removes tearing but adds delay. In competitive games some prefer tearing and the lowest delay."),
            _t(lang,
            "  Sprawdź też, czy monitor chodzi na pełnym odświeżaniu (zapytaj „czy monitor chodzi na 144 Hz”).",
            "  Also check the monitor runs at its full refresh (ask \"is my monitor at 144 Hz\").")]

    def _resp_shader_stutter(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [self.PREFIX + _t(lang,
            " Przycięcia przy kompilacji shaderów: gra tłumaczy efekty dla Twojej karty w chwili, gdy pierwszy raz je widzisz. "
            "To wina gry, nie sprzętu; mija po pierwszych minutach w danym miejscu.",
            " Shader compilation stutter: the game builds effects for your card the first time you see them. "
            "It is the game, not the hardware; it fades after the first minutes in a place."),
            _t(lang,
            "  Pomaga: poczekać na „kompilację shaderów” w menu, jeśli gra ją ma; nie czyścić pamięci podręcznej shaderów "
            "(w panelu NVIDIA rozmiar „Shader Cache” na 10 GB lub bez limitu); po aktualizacji sterownika pierwsze uruchomienie zawsze tnie bardziej.",
            "  Helps: wait for the game's \"compiling shaders\" step if it has one; do not clear the shader cache "
            "(NVIDIA panel: Shader Cache size 10 GB or unlimited); the first run after a driver update always stutters more.")]

    def _resp_browser_heavy(self, r: ParseResult, lang: str = "pl") -> List[str]:
        totals = {}
        try:
            import psutil
            names = {"chrome.exe": "Chrome", "msedge.exe": "Edge", "opera.exe": "Opera", "firefox.exe": "Firefox",
                     "brave.exe": "Brave", "vivaldi.exe": "Vivaldi", "opera_gx.exe": "Opera GX"}
            for p in psutil.process_iter(["name", "memory_info"]):
                n = (p.info.get("name") or "").lower()
                if n in names and p.info.get("memory_info"):
                    totals[names[n]] = totals.get(names[n], 0) + p.info["memory_info"].rss
        except Exception:
            totals = {}
        lines = [self.PREFIX + _t(lang,
            " Przeglądarka trzyma każdą kartę i rozszerzenie w osobnym procesie, stąd dużo RAM-u.",
            " A browser keeps every tab and extension in its own process, hence the RAM.")]
        for name, rss in sorted(totals.items(), key=lambda x: -x[1]):
            lines.append(_t(lang, f"  Teraz: {name} {rss / 1e9:.1f} GB RAM.", f"  Now: {name} {rss / 1e9:.1f} GB of RAM."))
        lines.append(_t(lang,
            "  Co pomaga: usypianie kart (Edge „Karty uśpione”, Chrome „Oszczędzanie pamięci”), mniej rozszerzeń, "
            "zamknięcie kart z filmami. Różnice między przeglądarkami są mniejsze niż między 5 a 50 otwartymi kartami; "
            "lekko chodzą Edge i Firefox z usypianiem kart.",
            "  What helps: tab sleeping (Edge Sleeping tabs, Chrome Memory Saver), fewer extensions, closing video tabs. "
            "Browsers differ less than 5 and 50 open tabs do; Edge and Firefox with tab sleeping run light."))
        return lines

    def _top_cpu_now(self):
        try:
            import psutil
            n = psutil.cpu_count(logical=True) or 1
            procs = []
            for p in psutil.process_iter(["name"]):
                try:
                    p.cpu_percent(None)
                    procs.append(p)
                except Exception:
                    pass
            time.sleep(0.5)
            out = []
            for p in procs:
                try:
                    name = (p.info.get("name") or "").lower()
                    if name in ("system idle process", "idle", ""):
                        continue
                    out.append((p.cpu_percent(None) / n, p.info.get("name")))
                except Exception:
                    pass
            return sorted(out, reverse=True)[:3]
        except Exception:
            return []

    def _resp_cpu_100_idle(self, r: ParseResult, lang: str = "pl") -> List[str]:
        top = [x for x in self._top_cpu_now() if x[0] >= 1.0]
        lines = [self.PREFIX + _t(lang, " Co teraz bierze procesor:", " What is using the CPU right now:")]
        if top:
            for pct, name in top:
                lines.append(f"  {name}: {pct:.0f}%")
        else:
            lines.append(_t(lang, "  Teraz nic nie bierze więcej niż 1%.", "  Nothing takes more than 1% right now."))
        lines.append(_t(lang,
            "  Najczęstsze powody bez widocznego programu: Windows Update i indeksowanie po starcie (mija po 10-30 min), "
            "skan Defendera (MsMpEng), „Antimalware Service” po aktualizacji, koparka w zainfekowanym programie "
            "(proces z dziwną nazwą, który znika po otwarciu Menedżera zadań). Ten ostatni wymaga skanu: zapytaj „czy mam wirusa”.",
            "  Usual causes with no visible program: Windows Update and indexing after a start (gone in 10-30 min), "
            "a Defender scan (MsMpEng), a crypto miner in an infected program (an odd-named process that vanishes "
            "when Task Manager opens). The last one needs a scan: ask \"do I have a virus\"."))
        return lines

    def _resp_disk_100(self, r: ParseResult, lang: str = "pl") -> List[str]:
        lines = [self.PREFIX + _t(lang,
            " Dysk na 100% w Menedżerze zadań znaczy, że dysk jest zajęty cały czas, nie że jest pełny.",
            " Disk at 100% in Task Manager means the drive is busy all the time, not that it is full.")]
        try:
            from core.pc_insight import disks
            if any("HDD" in (d.get("media") or "").upper() for d in disks()):
                lines.append(_t(lang,
                    "  Masz HDD: to on najczęściej stoi na 100% po starcie (aktualizacje, indeksowanie, antywirus). Najlepsze lekarstwo: Windows na SSD.",
                    "  You have an HDD: that is what sits at 100% after a start (updates, indexing, antivirus). The cure: Windows on an SSD."))
        except Exception:
            pass
        lines.append(_t(lang,
            "  Sprawdź w Menedżerze zadań kolumnę „Dysk”, kto czyta i pisze. Częste: Windows Update, Defender, Wyszukiwanie, "
            "OneDrive/Steam przy synchronizacji, za mało RAM-u (Windows przerzuca pamięć na dysk). Długo po starcie: zapytaj „czy mój dysk jest zdrowy”.",
            "  Task Manager's Disk column shows who reads and writes. Usual: Windows Update, Defender, Search, OneDrive/Steam "
            "syncing, too little RAM (Windows pages memory to disk). Long after a start: ask \"is my disk healthy\"."))
        return lines

    def _resp_gpu_not_used(self, r: ParseResult, lang: str = "pl") -> List[str]:
        lines = [self.PREFIX + _t(lang,
            " Gra na grafice zintegrowanej zamiast na karcie, po kolei:",
            " A game on integrated graphics instead of the card, in order:")]
        gpu = (_platform().get("gpu") or {})
        if gpu:
            lines.append(_t(lang, f"  Twoja karta: {gpu.get('label')}.", f"  Your card: {gpu.get('label')}."))
        lines.append(_t(lang,
            "  1. Komputer stacjonarny: monitor podłączony do karty, nie do płyty głównej.\n"
            "  2. Ustawienia > System > Ekran > Grafika: dodaj plik .exe gry i wybierz „Wysoka wydajność”.\n"
            "  3. Panel NVIDIA > Zarządzaj ustawieniami 3D > Ustawienia programu > procesor graficzny NVIDIA (AMD: Przełączana grafika).\n"
            "  4. Laptop: na ładowarce, tryb wydajności producenta; w BIOS-ie/aplikacji producenta tryb „dGPU” lub MUX, jeśli jest.\n"
            "  5. Aktualny sterownik karty ze strony producenta.",
            "  1. Desktop: the monitor plugged into the card, not the motherboard.\n"
            "  2. Settings > System > Display > Graphics: add the game's .exe and pick \"High performance\".\n"
            "  3. NVIDIA Control Panel > Manage 3D settings > Program settings > NVIDIA processor (AMD: Switchable Graphics).\n"
            "  4. Laptop: on the charger, the maker's performance mode; \"dGPU\"/MUX mode in the BIOS or the maker's app if it has one.\n"
            "  5. A current driver from the card maker's site."))
        lines.append(_t(lang,
            "  W trakcie gry wykres GPU w PC Workman pokaże, czy karta ma obciążenie.",
            "  While playing, PC Workman's GPU chart shows whether the card has any load."))
        return lines

    # ── what holds my games back (2026-11-29) ─────────────────────────────────
    # "what holds back my games" got "I am adding that detail to the same
    # diagnosis": the program had learned it (Monitoring & Learning > Games)
    # and the chat could not say it.
    def _resp_games_held_back(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from hck_stats_engine.db_manager import db_manager
            con = db_manager.get_connection() if db_manager.is_ready else None
            from core import learned_profile as lp
            games = lp.games(con, days=30) if con is not None else []
        except Exception:
            games = []
        games = [g for g in games if g.get("held_back") not in (None, "unknown")]
        if not games:
            return [_t(lang,
                "hck_GPT: Nie widziałem jeszcze żadnej gry z zapisem obciążenia. Zagraj chwilę, a powiem, "
                "co ją ogranicza na tym komputerze: pamięć, karta graficzna czy procesor.",
                "hck_GPT: I have not seen a game with recorded load yet. Play for a while and I will tell you "
                "what holds it back on this PC: the memory, the graphics card or the processor.")]
        try:
            from core.game_detect import display_name
        except Exception:
            def display_name(n):
                return n
        what = {"ram": _t(lang, "pamięć (RAM)", "memory (RAM)"), "gpu": _t(lang, "karta graficzna", "graphics card"),
                "cpu": _t(lang, "procesor", "processor"), "none": _t(lang, "nic, jest zapas", "nothing, room to spare"),
                "vram": _t(lang, "pamięć karty (VRAM)", "the card's memory (VRAM)"), "heat": _t(lang, "temperatura", "heat"),
                "cap": _t(lang, "limit klatek, nie sprzęt", "a frame limit, not the hardware"),
                "mixed": _t(lang, "raz karta, raz procesor", "sometimes the card, sometimes the processor")}
        lines = [_t(lang, "hck_GPT: Co ogranicza Twoje gry (ostatnie 30 dni, średnie w czasie gry):",
                    "hck_GPT: What holds your games back (last 30 days, averages while playing):")]
        for g in games[:6]:
            nm = display_name(g["name"]) or g["name"]
            if nm.lower().endswith(".exe"):
                nm = nm[:-4]
            nums = []
            if g.get("ram") is not None:
                nums.append(f"RAM {g['ram']:.0f}%" + (f" ({_t(lang, 'szczyt', 'peak')} {g['ram_peak']:.0f}%)"
                                                     if g.get("ram_peak") is not None else ""))
            if g.get("gpu") is not None:
                nums.append(f"GPU {g['gpu']:.0f}%")
            if g.get("cpu") is not None:
                nums.append(f"CPU {g['cpu']:.0f}%")
            lines.append(f"  • {nm}: {what.get(g['held_back'], g['held_back'])}  ·  " + " · ".join(nums))
        # the advice follows the games that ARE held back (most played first on a tie)
        kinds = [g["held_back"] for g in games if g["held_back"] not in ("none", "cap", "mixed")]
        top = max(dict.fromkeys(kinds), key=kinds.count) if kinds else "none"
        if top == "ram":
            lines.append(_t(lang,
                "  Najczęściej brakuje pamięci: więcej RAM-u pomoże tu bardziej niż nowa karta graficzna. "
                "Przed grą zamknij przeglądarkę.",
                "  Memory runs out most often: more RAM will help here more than a new graphics card. "
                "Close the browser before playing."))
        elif top == "gpu":
            lines.append(_t(lang, "  Najczęściej limitem jest karta graficzna: niższe ustawienia grafiki albo mocniejsza karta.",
                            "  The graphics card is the limit most often: lower graphics settings or a stronger card."))
        elif top == "cpu":
            lines.append(_t(lang, "  Najczęściej limitem jest procesor: zamknij programy w tle, ogranicz FPS.",
                            "  The processor is the limit most often: close background programs, cap the FPS."))
        elif top == "vram":
            lines.append(_t(lang, "  Najczęściej kończy się pamięć karty: obniż jakość tekstur o jeden stopień.",
                            "  The card's own memory runs out most often: lower the texture quality by one step."))
        elif top == "heat":
            lines.append(_t(lang, "  Najczęściej zwalnia temperatura: wyczyść wentylatory i sprawdź przepływ powietrza.",
                            "  Heat slows it down most often: clean the fans and check the airflow."))
        lines.append(_t(lang,
            "  Skąd wiem: z pomiaru w czasie gry, co 3 sekundy. Gdzie go nie mam, patrzę na średnie "
            "(RAM od 85%, GPU od 90%, CPU od 85%). Szczegóły: [-> Learning Center]",
            "  How I know: measured while you play, every 3 seconds. Where I have no such measurement I use "
            "averages (RAM at 85%, GPU at 90%, CPU at 85%). Details: [-> Learning Center]"))
        return lines

    # ── the games' verdict inside the upgrade advice (2026-11-29) ─────────────
    # "should i buy more ram or a new graphics card" answered "your CPU is the
    # bottleneck" from one 100% peak at an average of 17%, while 7 Days to Die
    # was held back by RAM. The games come first: that is where a PC feels slow.
    def _game_limit_lines(self, lang: str, ram_gb=None) -> List[str]:
        try:
            from hck_stats_engine.db_manager import db_manager
            from core import learned_profile as lp
            con = db_manager.get_connection() if db_manager.is_ready else None
            part_key, g = lp.top_game_limit(lp.games(con, days=30) if con is not None else [])
        except Exception:
            part_key, g = None, None
        if not part_key:
            return []
        try:
            from core.game_detect import display_name
            name = display_name(g["name"]) or g["name"]
        except Exception:
            name = g["name"]
        if str(name).lower().endswith(".exe"):
            name = name[:-4]
        part = {"ram": _t(lang, "pamięć (RAM)", "memory (RAM)"), "gpu": _t(lang, "karta graficzna", "the graphics card"),
                "cpu": _t(lang, "procesor", "the processor")}[part_key]
        val = g.get(part_key) or 0
        peak = g.get("ram_peak") if part_key == "ram" else None
        out = [_t(lang,
                  f"  ▸ W Twoich grach najczęściej ogranicza {part}: np. {name}, średnio {val:.0f}%"
                  + (f", szczyt {peak:.0f}%" if peak is not None else "") + ".",
                  f"  ▸ In your games, {part} holds back most of the time: {name}, {val:.0f}% on average"
                  + (f", {peak:.0f}% at peak" if peak is not None else "") + ".")]
        have_pl = f" (masz {ram_gb:.0f} GB)" if ram_gb else ""
        have_en = f" (you have {ram_gb:.0f} GB)" if ram_gb else ""
        out.append({
            "ram": _t(lang, f"    Najpierw RAM{have_pl}: to tańsze niż karta i da więcej. Druga taka sama kość daje też dwa kanały.",
                      f"    RAM first{have_en}: cheaper than a card and it gives more. A second identical stick also gives you dual channel."),
            "gpu": _t(lang, "    Najpierw karta graficzna: to ona pracuje na maksa w Twoich grach.",
                      "    The graphics card first: it is the part running flat out in your games."),
            "cpu": _t(lang, "    Najpierw procesor: to on dobija do granicy w Twoich grach.",
                      "    The processor first: it is the part at its limit in your games."),
        }[part_key])
        out.append(_t(lang, "    Każda gra osobno: 'co ogranicza moje gry'.", "    Game by game: 'what holds back my games'."))
        return out
