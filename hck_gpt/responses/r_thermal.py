"""hck_gpt.responses.r_thermal - ThermalResponses mixin (9 intent handlers).
Split out of the builder.py monolith; composed into ResponseBuilder via MRO."""
from hck_gpt.responses.common import (  # shared helpers/data
    List,
    Optional,
    ParseResult,
    _followup,
    _t,
)

_BUCKET_PL = {"idle": "bezczynność", "light": "lekkie", "medium": "średnie", "heavy": "ciężkie",
              "gaming": "granie"}


def _learned_ranges(lang: str) -> List[str]:
    """The normal range PC Workman learned on this PC for each workload
    (5-95% of its readings), for the metric it learns on (GPU temperature
    when there is no CPU sensor). Empty when nothing is learned yet."""
    try:
        from core.thermal_baseline import thermal_baseline as tb, T_BASIC
        pm = tb.primary_metric()
        status = tb.training_status(pm)
        unit = tb.metric_unit(pm)
    except Exception:
        return []
    rows = [(b, status[b]) for b in ("idle", "light", "medium", "heavy", "gaming")
            if status.get(b, {}).get("n", 0) >= T_BASIC]
    if not rows:
        return []
    out = [_t(lang, f"  Twoja norma ({tb.metric_label(pm, lang)}), nauczona na tym komputerze:",
              f"  Your normal ({tb.metric_label(pm, lang)}), learned on this PC:")]
    for b, info in rows:
        name = _BUCKET_PL.get(b, b) if lang == "pl" else b
        out.append(f"    {name:<12} {info['p5']:.0f}-{info['p95']:.0f}{unit}")
    out.append(_t(lang, "  Odczyt w tym zakresie jest dla tego obciążenia normalny. [-> Learning Center]",
                  "  A reading inside the range is normal for that workload. [-> Learning Center]"))
    return out


def _gpu_verdict(gpu_temp: float, cpu_load: float, gpu_load: float, lang: str) -> Optional[str]:
    """"✓ GPU now 48 °C: inside your idle normal (36-50 °C)", or None when the
    normal for the current workload is not learned yet."""
    try:
        from core.thermal_baseline import thermal_baseline as tb, T_BASIC
        bucket = tb.classify(cpu_load, gpu_load)
        info = tb.training_status("gpu_temp").get(bucket) or {}
        if info.get("n", 0) < T_BASIC:
            return None
        lo, hi = float(info["p5"]), float(info["p95"])
    except Exception:
        return None
    name = _BUCKET_PL.get(bucket, bucket) if lang == "pl" else bucket
    if gpu_temp > hi:
        return _t(lang,
                  f"⚠ GPU teraz {gpu_temp:.0f}°C: o {gpu_temp - hi:.0f}°C ponad Twoją normę dla obciążenia „{name}” ({lo:.0f}-{hi:.0f}°C).",
                  f"⚠ GPU now {gpu_temp:.0f}°C: {gpu_temp - hi:.0f}°C above your normal for {name} ({lo:.0f}-{hi:.0f}°C).")
    return _t(lang,
              f"✓ GPU teraz {gpu_temp:.0f}°C: w Twojej normie dla obciążenia „{name}” ({lo:.0f}-{hi:.0f}°C).",
              f"✓ GPU now {gpu_temp:.0f}°C: inside your normal for {name} ({lo:.0f}-{hi:.0f}°C).")


class ThermalResponses:

    # ── Fan Dashboard consult (the chart's hck_GPT [AI] button) ──────────────
    def _resp_fan_consult(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Friendly pre-fan-tuning check: temps NOW + learned history verdict
        + a gentle (never aggressive) tuning suggestion + the learned
        hck_GPT - AI profile as the one-click alternative."""
        P = self.PREFIX
        cpu_t = gpu_t = None
        try:
            from hck_gpt.data.live_sensors import snapshot as _ls
            s = _ls()
            v = self._real_cpu_temp(s); cpu_t = v if v > 0 else None
            v = s.get("gpu_temp"); gpu_t = float(v) if v and v > 0 else None
        except Exception:
            pass
        now_bits = []
        if cpu_t: now_bits.append(f"CPU {cpu_t:.0f}°C")
        if gpu_t: now_bits.append(f"GPU {gpu_t:.0f}°C")
        now_txt = "  ·  ".join(now_bits) if now_bits else \
            _t(lang, "brak odczytu czujników", "no sensor reading")

        # History verdict from the learned baseline (honest when untrained)
        hist_pl = hist_en = ""
        try:
            from core.thermal_baseline import thermal_baseline as _tb
            pm = _tb.primary_metric()
            if "temp" in pm:
                st = _tb.training_status(pm)
                gi = st.get("gaming", {}) or st.get("medium", {})
                if int(gi.get("n", 0)) >= 20:
                    p5, p95 = gi.get("p5", 0), gi.get("p95", 0)
                    lbl = _tb.metric_label(pm)
                    hist_pl = (f"  Historycznie {lbl} pod obciążeniem trzyma "
                               f"{p5:.0f}-{p95:.0f}°C - bez śladów przegrzewania.")
                    hist_en = (f"  Historically {lbl} under load sits at "
                               f"{p5:.0f}-{p95:.0f}°C - no overheating pattern.")
        except Exception:
            pass

        ref = max((v for v in (cpu_t, gpu_t) if v is not None), default=None)
        if ref is None:
            v_pl = v_en = ""
        elif ref < 55:
            v_pl, v_en = " Chłodno i spokojnie.", " Cool and calm."
        elif ref < 70:
            v_pl, v_en = " Ciepło, ale w normie.", " Warm, but normal."
        elif ref < 82:
            v_pl, v_en = (" Gorąco - krzywa w górę to dobry pomysł.",
                          " Hot - lifting the curve is a good idea.")
        else:
            v_pl, v_en = (" Bardzo gorąco - zacznij od sprawdzenia przepływu powietrza!",
                          " Very hot - check the airflow first!")
        lines = [_t(lang,
                    f"{P} Hej! Zerknąłem na czujniki: {now_txt}.{v_pl}",
                    f"{P} Hey! Sensor check: {now_txt}.{v_en}")]
        if hist_pl:
            lines.append(_t(lang, hist_pl, hist_en))
        else:
            lines.append(_t(lang,
                "  Historii jeszcze się uczę - po kilku dniach powiem, co jest normą TEJ maszyny.",
                "  Still learning your history - a few more days and I'll know THIS machine's normal."))
        lines.append(_t(lang,
            "  Konfiguruj śmiało. Delikatna zabawa: podnieś środkowe punkty krzywej o 5-10%,",
            "  Tune away. Gentle play: lift the middle curve points by 5-10%,"))
        lines.append(_t(lang,
            "  posłuchaj minutę i dopiero wtedy idź wyżej - bez skoków na 100%.",
            "  listen for a minute, then go higher - no jumps straight to 100%."))
        lines.append(_t(lang,
            "  Albo wybierz profil 'hck_GPT - AI' - krzywą uszytą z Twoich wyuczonych temperatur.",
            "  Or pick the 'hck_GPT - AI' profile - a curve shaped from your learned temperatures."))
        lines.append(_t(lang,
            "  Chcesz, żebym przełączył go teraz? Napisz: 'ustaw profil AI wentylatorów'.",
            "  Want me to switch it now? Say: 'apply the AI fan profile'."))
        return lines

    def _resp_fan_apply_ai(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Actually switch the Fan Dashboard to the learned profile - the
        dashboard registers itself as ui.fan_dashboard when built."""
        P = self.PREFIX
        try:
            from import_core import COMPONENTS
            dash = COMPONENTS.get("ui.fan_dashboard")
        except Exception:
            dash = None
        if dash is not None and getattr(dash, "apply_ai_profile", None):
            ok = False
            try:
                ok = bool(dash.apply_ai_profile())
            except Exception:
                ok = False
            if ok:
                return [_t(lang,
                    f"{P} Zrobione ✓ Profil 'hck_GPT - AI' aktywny - krzywa z Twoich wyuczonych temperatur.",
                    f"{P} Done ✓ 'hck_GPT - AI' profile active - the curve shaped from your learned temps."),
                    _t(lang,
                    "  Kolano krzywej siedzi tuż nad Twoją normą pod obciążeniem: cicho w normie, pewnie powyżej.",
                    "  The knee sits just above your load-time normal: quiet inside it, firm above it.")]
        return [_t(lang,
            f"{P} Otwórz najpierw Fan Dashboard (Fan Control), a potem poproś ponownie -",
            f"{P} Open the Fan Dashboard first (Fan Control), then ask again -"),
            _t(lang,
            "  profil przełączam na żywo na otwartej stronie.",
            "  I switch the profile live on the open page.")]

    def _resp_temperature(self, r: ParseResult, lang: str = "pl") -> List[str]:
        # Leads with the learned, workload-aware verdict (thermal_baseline) so
        # the answer is "82C is +14% above your gaming norm", not a fixed 85C cutoff.
        from hck_gpt.context.system_context import system_context
        snap     = system_context.snapshot()
        cpu_load = float(snap.get("cpu_pct",  0) or 0)
        cpu_temp = float(snap.get("cpu_temp", 0) or 0)
        cpu_src  = str(snap.get("cpu_temp_src", "") or "")
        gpu_temp = float(snap.get("gpu_temp", 0) or 0)
        gpu_load = 0.0
        try:
            from hck_gpt.data.live_sensors import snapshot as _ls
            ls = _ls()
            if (ls.get("gpu_load", -1) or -1) >= 0:
                gpu_load = float(ls["gpu_load"])
            if cpu_temp <= 0 and (ls.get("cpu_temp", -1) or -1) > 0:
                cpu_temp = float(ls["cpu_temp"])
                cpu_src = str(ls.get("cpu_temp_src", "") or "")
            if gpu_temp <= 0 and (ls.get("gpu_temp", -1) or -1) > 0:
                gpu_temp = float(ls["gpu_temp"])
        except Exception:
            pass

        raw_q = (getattr(r, "raw_text", "") or "").lower()
        ask_gpu = any(w in raw_q for w in ("gpu", "graphics", "grafik", "graficzn", "karta", "karty", "karcie", "kartę", "card"))
        ask_cpu = any(w in raw_q for w in ("cpu", "proceso", "proca", "procek", "processor"))
        if ask_cpu and not ask_gpu and cpu_temp <= 0:
            # "jaka temperatura cpu" got the graphics card's (2026-12-19)
            out = [_t(lang, f"{self.PREFIX} Temperatury procesora nie widzę: Windows jej nie podaje.",
                      f"{self.PREFIX} I cannot see the CPU temperature: Windows does not report it."),
                   _t(lang, "  Pokaże ją darmowy LibreHardwareMonitor uruchomiony w tle. Zapytaj „jak zainstalować librehardwaremonitor”.",
                      "  The free LibreHardwareMonitor running in the background shows it. Ask \"how do i install librehardwaremonitor\"."),
                   _t(lang, f"  Procesor pracuje teraz na {cpu_load:.0f}%. Normalnie w grze ma do 80°C, zwalnia od około 95°C.",
                      f"  The CPU is at {cpu_load:.0f}% load now. In a game up to 80°C is normal, it slows from about 95°C.")]
            if gpu_temp > 0:
                out.append(_t(lang, f"  Karta graficzna ma teraz {gpu_temp:.0f}°C.", f"  The graphics card is at {gpu_temp:.0f}°C now."))
            return out

        if ask_gpu and not ask_cpu and gpu_temp <= 0:
            return [_t(lang, f"{self.PREFIX} Karta graficzna nie podaje teraz temperatury.", f"{self.PREFIX} The graphics card reports no temperature right now."),
                    *_learned_ranges(lang)]

        lines: List[str] = []
        if cpu_temp > 0 and cpu_src == "sensor" and not (ask_gpu and not ask_cpu and gpu_temp > 0):
            try:
                from core.thermal_baseline import thermal_baseline
                thermal_baseline.maybe_rebuild()
                block = thermal_baseline.format_for_chat(
                    cpu_temp, cpu_load, gpu_load, lang, gpu_temp=gpu_temp
                ).split("\n")
                block[0] = f"{self.PREFIX} {block[0].lstrip()}"
                lines.extend(block)
            except Exception:
                pass
        # The GPU reading judged against this PC's learned normal for the load
        # it is under now. Without it the answer listed "GPU now: 48 °C" and the
        # ranges side by side and left the verdict to the reader; a GPU question
        # also began with the CPU estimate (2026-11-29, question catalogue).
        gpu_line = _gpu_verdict(gpu_temp, cpu_load, gpu_load, lang) if gpu_temp > 0 else None
        if gpu_temp > 0 and not gpu_line:
            g_state = "✓" if gpu_temp <= 83 else "⚠"
            gpu_line = _t(lang, f"{g_state} GPU teraz: {gpu_temp:.0f}°C", f"{g_state} GPU now: {gpu_temp:.0f}°C")
        gpu_first = bool(gpu_line) and not lines and ask_gpu
        if gpu_first:
            lines.append(f"{self.PREFIX} {gpu_line}")
        if cpu_temp > 0 and cpu_src != "sensor":
            lines.extend([
                _t(lang,
                   f"{'  ' if lines else self.PREFIX + ' '}Szacowana temperatura CPU: około {cpu_temp:.0f}°C.",
                   f"{'  ' if lines else self.PREFIX + ' '}Estimated CPU temperature: about {cpu_temp:.0f}°C."),
                _t(lang,
                   "  To wyliczenie z obciążenia, nie odczyt czujnika. Nie używam go do alarmów ani oceny przegrzewania.",
                   "  This is calculated from load, not read from a sensor. I do not use it for alerts or overheating verdicts."),
            ])
        if gpu_line and not gpu_first:
            lines.append(("  " if lines else self.PREFIX + " ") + gpu_line)

        # What is normal HERE, learned per workload. Without a CPU sensor the
        # verdict block above is skipped, and "what GPU temperature is normal
        # for me" got "no temperature data" while the ranges were learned
        # (found asking the real chat, 2026-11-29).
        if not (cpu_temp > 0 and cpu_src == "sensor"):
            lines.extend(_learned_ranges(lang))

        try:
            from hck_stats_engine.query_api import query_api
            ts = query_api.get_temperature_summary(days=7)
            if ts and ts.get("cpu_temp_avg"):
                lines.append(_t(lang,
                    f"  Śr. 7 dni: CPU {ts['cpu_temp_avg']:.0f}°C (max {ts.get('cpu_temp_max', '-')}°C)",
                    f"  7-day avg: CPU {ts['cpu_temp_avg']:.0f}°C (peak {ts.get('cpu_temp_max', '-')}°C)"))
        except Exception:
            pass

        if lines and not lines[0].lstrip().startswith(self.PREFIX):
            lines.insert(0, _t(
                lang,
                f"{self.PREFIX} Brak bieżącego odczytu CPU. Pokazuję dostępne "
                "dane GPU i historię, bez zgadywania temperatury procesora:",
                f"{self.PREFIX} No live CPU reading. Showing available GPU "
                "and historical data without guessing the processor temperature:",
            ))

        if not lines:
            # "check back shortly" was not true where Windows has no CPU sensor
            # to read: what is normal, and what helps (2026-12-13)
            return self._resp_part_temp(r, lang)

        lines.append(_followup("health", lang))
        return lines

    def _resp_voltage_check(self, r: ParseResult, lang: str = "pl") -> List[str]:
        # Real voltage answer backed by the learned SPC analyzer (was aliased to temperature).
        try:
            from core.voltage_analyzer import voltage_analyzer
            voltage_analyzer.maybe_rebuild()
            block = voltage_analyzer.format_for_chat(lang).split("\n")
        except Exception:
            return [_t(lang,
                f"{self.PREFIX} Nie mogę teraz odczytać napięć.",
                f"{self.PREFIX} Cannot read voltages right now.")]
        block[0] = f"{self.PREFIX} {block[0].lstrip()}"
        return block

    def _resp_gpu_temp_why(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.context.system_context import system_context
        snap     = system_context.snapshot()
        gpu_temp = snap.get("gpu_temp", None)
        if not gpu_temp:
            try:
                from hck_gpt.data.live_sensors import snapshot as _live
                s = _live() or {}
                if s.get("gpu_ok") and (s.get("gpu_temp") or -1) > 0:
                    gpu_temp = round(float(s["gpu_temp"]))
            except Exception:
                pass
        # "too hot in games" is answered from the games themselves (2026-12-25)
        games = None
        try:
            from core.pc_insight import gaming_profile
            gp = gaming_profile()
            if gp.get("gpu_temp_max"):
                games = float(gp["gpu_temp_max"])
        except Exception:
            pass
        games_line = ""
        if games is not None:
            verdict_pl = "w normie" if games < 84 else "dużo, sprawdź przepływ powietrza" if games < 90 else "za gorąco, wyczyść chłodzenie"
            verdict_en = "normal" if games < 84 else "a lot, check the airflow" if games < 90 else "too hot, clean the cooling"
            games_line = (f"  W grach z ostatnich 7 dni najwyżej {games:.0f}°C: {verdict_pl}." if lang != "en" else
                          f"  In games over the last 7 days at most {games:.0f}°C: {verdict_en}.")

        if lang == "en":
            lines = [f"{self.PREFIX} GPU temperature analysis:"]
            if gpu_temp:
                if gpu_temp > 90:
                    lines += [
                        f"  ⚠ {gpu_temp}°C - CRITICAL. GPU is thermal throttling.",
                        "  Causes: full load (gaming/rendering), poor airflow, dusty heatsink.",
                        "  Fix: clean GPU cooler, improve case airflow, lower in-game settings.",
                    ]
                elif gpu_temp > 80:
                    lines += [
                        f"  ! {gpu_temp}°C - high but within spec for most GPUs under load.",
                        "  Modern GPUs are designed for up to 85-95°C under full load.",
                        "  Check airflow if idle temp is also high.",
                    ]
                else:
                    lines += [
                        f"  ✓ {gpu_temp}°C - normal operating temperature.",
                        "  GPUs under load typically run 65-80°C. You're fine.",
                    ]
            else:
                lines += [
                    "  The card reports no temperature right now.",
                    "  Under load (gaming): 65-80°C is normal. 85°C+ warrants attention.",
                ]
            if games_line:
                lines.append(games_line)
            lines.append("  💬 Type 'temperatures' for full thermal report.")
        else:
            lines = [f"{self.PREFIX} Analiza temperatury GPU:"]
            if gpu_temp:
                if gpu_temp > 90:
                    lines += [
                        f"  ⚠ {gpu_temp}°C - KRYTYCZNA. GPU throttluje termicznie.",
                        "  Przyczyny: pełne obciążenie (gry/render), słaby przepływ powietrza, zakurzony chłodnik.",
                        "  Fix: wyczyść chłodnik GPU, popraw obieg powietrza, obniż ustawienia gry.",
                    ]
                elif gpu_temp > 80:
                    lines += [
                        f"  ! {gpu_temp}°C - wysoka, ale w normie dla większości GPU pod obciążeniem.",
                        "  Nowoczesne GPU są projektowane do 85-95°C pod pełnym ładunkiem.",
                        "  Sprawdź przepływ powietrza jeśli temp na jałowym też jest wysoka.",
                    ]
                else:
                    lines += [
                        f"  ✓ {gpu_temp}°C - normalna temperatura robocza.",
                        "  GPU pod obciążeniem gier: 65-80°C to norma. Wszystko OK.",
                    ]
            else:
                lines += [
                    "  Karta nie podaje teraz temperatury.",
                    "  Pod obciążeniem (gry): 65-80°C norma. Powyżej 85°C warto reagować.",
                ]
            if games_line:
                lines.append(games_line)
            lines.append("  💬 Wpisz 'temperatury' po pełny raport termiczny.")
        return lines

    def _resp_fan_noise_history(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.context.system_context import system_context

        snap = system_context.snapshot()
        cpu  = float(snap.get("cpu_pct",  0) or 0)
        temp_now: Optional[float] = None

        # Get current temperatures from snapshot
        temps = snap.get("temperatures", [])
        if temps:
            temp_now = max(t for _, t in temps) if temps else None

        # Historical temperature trend from metrics_store
        hist_temp_cmp = self._get_historical_comparison("cpu_temp", 7, lang)

        lines = [_t(lang,
            f"{self.PREFIX} Analiza głośności wentylatora:",
            f"{self.PREFIX} Fan noise analysis:")]

        # Main cause: temperature and CPU load
        if cpu > 80 or (temp_now and temp_now > 80):
            lines.append(_t(lang,
                f"  🔴 CPU na {cpu:.0f}%{f' / temp {temp_now:.0f}°C' if temp_now else ''} - wentylatory kręcą się szybciej, to normalne.",
                f"  🔴 CPU at {cpu:.0f}%{f' / temp {temp_now:.0f}°C' if temp_now else ''} - fans spinning up, that's expected."))
        elif cpu > 55 or (temp_now and temp_now > 65):
            lines.append(_t(lang,
                f"  🟡 Umiarkowane obciążenie (CPU {cpu:.0f}%{f' / {temp_now:.0f}°C' if temp_now else ''}) - wentylatory mogą być słyszalne.",
                f"  🟡 Moderate load (CPU {cpu:.0f}%{f' / {temp_now:.0f}°C' if temp_now else ''}) - fans may be audible."))
        else:
            lines.append(_t(lang,
                f"  ✓ Niskie obciążenie (CPU {cpu:.0f}%) - jeśli fan hałasuje, może być kurz lub starzejące się łożysko.",
                f"  ✓ Low load (CPU {cpu:.0f}%) - if fan is loud, suspect dust or aging bearing."))

        # Historical comparison (time-travel)
        if hist_temp_cmp:
            lines.append(_t(lang, "  Porównanie historyczne (7 dni):", "  Historical comparison (7 days):"))
            lines.append(hist_temp_cmp)
        else:
            lines.append(_t(lang,
                "  Brak danych historycznych - wentylatory nie mają czujnika RPM przez psutil.",
                "  No historical fan data - fan RPM not exposed via psutil on Windows."))

        # Practical tips
        lines.append("")
        lines.append(_t(lang,
            "  Możliwe przyczyny głośniejszego wentylatora:",
            "  Possible causes of increased fan noise:"))
        lines.append(_t(lang,
            "  • Kurz w chłodniku - wyczyść sprężonym powietrzem (1x rok)",
            "  • Dust in heatsink - clean with compressed air (1x/year)"))
        lines.append(_t(lang,
            "  • Zużyte łożysko wentylatora - charakterystyczny warkot/szum",
            "  • Worn fan bearing - grinding or rattling sound"))
        lines.append(_t(lang,
            "  • Wysokie obciążenie (gry, render) - normalne i tymczasowe",
            "  • High load (gaming, rendering) - normal and temporary"))
        lines.append(_t(lang,
            "  💬 Wpisz 'temperatury' po pełny raport termiczny",
            "  💬 Type 'temperatures' for full thermal report"))
        return lines

    def _resp_temp_comparison(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Time-Travel: compares current temps to 7-day and 30-day historical averages.
        Answers "is my PC hotter than usual lately?"
        """
        cpu_7d  = self._get_historical_comparison("cpu_temp", 7,  lang)
        cpu_30d = self._get_historical_comparison("cpu_temp", 30, lang)
        gpu_7d  = self._get_historical_comparison("gpu_temp", 7,  lang)

        has_data = any([cpu_7d, cpu_30d, gpu_7d])
        if not has_data:
            # _no_data already carries the hck_GPT: prefix - don't prepend a
            # second prefixed header (was producing a double "hck_GPT:" line).
            lines = self._no_data("temp_comparison", lang,
                _t(lang, "brak danych z metrics_store", "no metrics_store temperature history"))
            lines.append(_t(lang,
                "  PC Workman zbiera dane co 5 min - wróć za kilka dni.",
                "  PC Workman collects data every 5 min - check back in a few days."))
            return lines

        lines = [_t(lang,
            f"{self.PREFIX} Porównanie temperatur - czy jest goręcej niż zwykle?",
            f"{self.PREFIX} Temperature comparison - running hotter than usual?")]

        if cpu_7d:
            lines.append(_t(lang, "  CPU temp vs 7 dni:", "  CPU temp vs 7 days:"))
            lines.append(cpu_7d)
        if cpu_30d:
            lines.append(_t(lang, "  CPU temp vs 30 dni:", "  CPU temp vs 30 days:"))
            lines.append(cpu_30d)
        if gpu_7d:
            lines.append(_t(lang, "  GPU temp vs 7 dni:", "  GPU temp vs 7 days:"))
            lines.append(gpu_7d)

        lines.append("")
        lines.append(_t(lang,
            "  Jeśli temperatury są wyraźnie wyższe niż zwykle:",
            "  If temperatures are notably higher than normal:"))
        lines.append(_t(lang,
            "  • Wyczyść chłodnik ze kurzu (sprężone powietrze)",
            "  • Clean heatsink of dust (compressed air)"))
        lines.append(_t(lang,
            "  • Sprawdź plan zasilania - High Performance grzeje bardziej",
            "  • Check power plan - High Performance runs hotter"))
        lines.append(_t(lang,
            "  • Sprawdź czy pasta termoprzewodząca nie wymaga wymiany (>3-4 lata)",
            "  • Check if thermal paste needs replacing (>3-4 years old)"))
        lines.append(_t(lang,
            "  💬 Wpisz 'temperatury' po aktualny live raport",
            "  💬 Type 'temperatures' for current live report"))
        return lines

    def _resp_fan_speed(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core.hardware_sensors import get_hardware_sensors
            fans = [s for s in get_hardware_sensors().get_flat_sensor_list()
                    if "rpm" in str(s.get("unit", "")).lower()
                    or "fan" in str(s.get("type", "")).lower()]
        except Exception:
            fans = []
        if not fans:
            return [_t(lang,
                f"{self.PREFIX} Nie widzę odczytów wentylatorów. Do RPM potrzebny jest "
                "LibreHardwareMonitor (uruchomiony w tle) - psutil ich nie podaje.",
                f"{self.PREFIX} No fan readings available. RPM needs LibreHardwareMonitor "
                "running in the background - psutil doesn't expose them."),
                _t(lang, "  Sprawdź też: 'temperatura' · 'najgorętszy podzespół'",
                         "  Also try: 'temperature' · 'hottest component'")]
        lines = [_t(lang, f"{self.PREFIX} Wentylatory teraz:",
                          f"{self.PREFIX} Fans right now:")]
        for s in fans[:6]:
            lines.append(f"  {str(s.get('sensor_name','?'))[:30]:<30} {s.get('value','-')}")
        return lines

    def _resp_thermal_history(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from hck_gpt.data.metrics_store import metrics_store
            rows = metrics_store.get_history(hours=12)
        except Exception:
            rows = []
        cpu = [x["cpu_temp"] for x in rows if (x.get("cpu_temp") or -1) >= 0]
        gpu = [x["gpu_temp"] for x in rows if (x.get("gpu_temp") or -1) >= 0]
        if not cpu and not gpu:
            return [_t(lang,
                f"{self.PREFIX} Za mało zapisanych temperatur (DeepMonitor zbiera migawki "
                "co 5 min - daj mi trochę czasu po starcie).",
                f"{self.PREFIX} Not enough recorded temperatures yet (DeepMonitor snapshots "
                "every 5 min - give me a little time after startup).")]
        lines = [_t(lang, f"{self.PREFIX} Temperatury z ostatnich 12 h "
                          f"({len(rows)} migawek DeepMonitor):",
                          f"{self.PREFIX} Temperatures over the last 12 h "
                          f"({len(rows)} DeepMonitor snapshots):")]
        if cpu:
            lines.append(f"  CPU   min {min(cpu):.0f}°C · avg {sum(cpu)/len(cpu):.0f}°C · max {max(cpu):.0f}°C")
        if gpu:
            lines.append(f"  GPU   min {min(gpu):.0f}°C · avg {sum(gpu)/len(gpu):.0f}°C · max {max(gpu):.0f}°C")
        try:
            from core.thermal_baseline import thermal_baseline
            ls = self._dm_live()
            verdict = thermal_baseline.format_for_chat(
                self._real_cpu_temp(ls), ls.get("cpu_load", -1),
                ls.get("gpu_load", -1), lang,
                gpu_temp=ls.get("gpu_temp", -1)).split("\n")[0]
            lines += ["", verdict]
        except Exception:
            pass
        return lines

    def _resp_thermal_prediction(self, r: ParseResult, lang: str = "pl") -> List[str]:
        ls = self._dm_live()
        try:
            from core.thermal_baseline import thermal_baseline
            bucket = thermal_baseline.classify(ls.get("cpu_load", -1) or 0,
                                               ls.get("gpu_load", 0) or 0)
            rng = thermal_baseline.bucket_range(bucket) if hasattr(thermal_baseline, "bucket_range") else None
        except Exception:
            bucket, rng = None, None
        cur = self._dm_val(ls.get("cpu_temp"), "°C")
        if cur != "-" and ls.get("cpu_temp_src") != "sensor":
            cur = "~" + cur          # an estimate, not a reading
        if not bucket:
            return [_t(lang,
                f"{self.PREFIX} Jeszcze uczę się Twoich temperatur - wróć po kilku "
                "sesjach, wtedy przewidzę zakres dla każdego obciążenia.",
                f"{self.PREFIX} Still learning your temperatures - come back after a "
                "few sessions and I'll predict the range for each workload.")]
        head = _t(lang,
            f"{self.PREFIX} Przy obecnym obciążeniu ({bucket}) Twoje CPU zwykle trzyma:",
            f"{self.PREFIX} At your current workload ({bucket}) your CPU usually holds:")
        lines = [head]
        if rng:
            lines.append(f"  {rng[0]:.0f}-{rng[1]:.0f}°C  ·  " +
                         _t(lang, f"teraz: {cur}", f"now: {cur}"))
        else:
            try:
                from core.thermal_baseline import thermal_baseline as _tb
                lines += _tb.format_for_chat(self._real_cpu_temp(ls),
                                             ls.get("cpu_load", -1),
                                             ls.get("gpu_load", -1), lang,
                                             gpu_temp=ls.get("gpu_temp", -1)).split("\n")
            except Exception:
                lines.append(_t(lang, f"  teraz: {cur}", f"  now: {cur}"))
        lines.append(_t(lang,
            "  Nauczone na Twoich danych (Welford) - nie z tabelki producenta.",
            "  Learned from your own data (Welford) - not a vendor spec sheet."))
        return lines

    def _resp_cooling_advice(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Four-step cooling diagnosis with sensor-provenance and re-check."""
        import hck_gpt.responses.flows  # noqa: F401
        from hck_gpt.engine.flow_engine import flow_engine
        out = flow_engine.start(
            "cooling", self, lang,
            initial_state={"raw_text": r.raw_text or ""},
        )
        return [f"{self.PREFIX} {out[0]}"] + out[1:] if out else [
            self.PREFIX + _t(
                lang,
                " Przewodnik chłodzenia jest chwilowo niedostępny.",
                " The cooling guide is temporarily unavailable.",
            )
        ]

