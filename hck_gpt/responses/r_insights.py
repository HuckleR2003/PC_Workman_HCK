"""hck_gpt.responses.r_insights - InsightsResponses mixin (15 intent handlers).
Split out of the builder.py monolith; composed into ResponseBuilder via MRO."""
from hck_gpt.responses.common import (  # shared helpers/data
    List,
    ParseResult,
    _followup,
    _t,
)
import time

from utils.win_tools import win_tool


class InsightsResponses:
    def _resp_stats(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.context.system_context import system_context
        snap    = system_context.snapshot()
        cpu_avg = snap.get("cpu_avg_today", _t(lang, "brak danych", "no data"))
        cpu_max = snap.get("cpu_max_today", "-")
        ram_avg = snap.get("ram_avg_today", _t(lang, "brak danych", "no data"))
        gpu_avg = snap.get("gpu_avg_today", None)

        header = _t(lang, f"{self.PREFIX} Dzisiejsze statystyki:", f"{self.PREFIX} Today's stats:")
        lines = [
            header,
            f"  CPU avg:  {cpu_avg}%   peak: {cpu_max}%",
            f"  RAM avg:  {ram_avg}%",
        ]
        if gpu_avg:
            lines.append(f"  GPU avg:  {gpu_avg}%")

        # Week-over-week trend
        try:
            from hck_stats_engine.query_api import query_api
            this_week = query_api.get_summary_stats(days=7)
            last_week = query_api.get_summary_stats(days=14)
            if this_week and last_week:
                tw_cpu = this_week.get("cpu_avg") or 0
                lw_cpu = last_week.get("cpu_avg") or 0
                if lw_cpu > 0:
                    diff = tw_cpu - lw_cpu
                    sign = "+" if diff >= 0 else ""
                    arrow = "↑" if diff > 3 else ("↓" if diff < -3 else "->")
                    lines.append(_t(lang,
                                    f"  CPU vs poprzedni tydzień: {arrow} {sign}{diff:.0f}% (śr. {lw_cpu:.0f}% -> {tw_cpu:.0f}%)",
                                    f"  CPU vs last week: {arrow} {sign}{diff:.0f}% (avg {lw_cpu:.0f}% -> {tw_cpu:.0f}%)"))
        except Exception:
            pass

        hint = _t(lang,
                  "  (Pełny raport: zakładka AllMonitor lub 'today report')",
                  "  (Full report: AllMonitor tab or type 'today report')")
        lines.append(hint)
        return lines

    def _resp_pc_changes(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """"What changed since yesterday": the last 24 hours against this PC's own
        two weeks, only real differences (core/day_compare.py, rewritten 2026-12-18)."""
        from core.day_compare import compare
        try:
            d = compare()
        except Exception:
            d = {"ready": False, "items": [], "hours": 0}
        lines = self._changes_lines(d, lang)
        lines.append(_followup("session", lang))
        return lines

    _WORK = {"gaming": ("w grach", "in games"), "heavy": ("przy dużym obciążeniu", "under heavy load"),
             "medium": ("przy średnim obciążeniu", "under medium load"), "light": ("przy lekkiej pracy", "at light work"),
             "idle": ("w spoczynku", "at idle")}

    @classmethod
    def _changes_lines(cls, d: dict, lang: str) -> List[str]:
        from core.system_changes import describe
        if not d.get("ready") and d.get("known"):
            return [_t(lang, f"{cls.PREFIX} W ostatniej dobie PC Workman nie był włączony, więc nie mam czego porównać z normą.",
                       f"{cls.PREFIX} PC Workman was not running in the last 24 hours, so there is nothing to compare with the normal."),
                    _t(lang, "  Zapytaj jeszcze raz, gdy popracuje godzinę.", "  Ask again after an hour of use.")]
        if not d.get("ready"):
            return [_t(lang, f"{cls.PREFIX} Jeszcze nie mam z czym porównać: potrzebuję kilku dni zapisu tego komputera.",
                       f"{cls.PREFIX} Nothing to compare with yet: I need a few recorded days of this PC."),
                    _t(lang, "  Zapis robi się sam, gdy PC Workman działa.", "  It records by itself while PC Workman runs.")]
        few = lambda names, n=4: ", ".join(names[:n]) + (_t(lang, f" i {len(names) - n} więcej", f" and {len(names) - n} more")
                                                          if len(names) > n else "")
        out, notes = [], []
        for i in d["items"]:
            k = i["kind"]
            work = cls._WORK.get(i.get("work"), ("", ""))[lang != "pl"]
            if k == "crash":
                when = time.strftime("%d.%m %H:%M", time.localtime(i["ts"]))
                out.append("§WARN " + _t(lang, f"Nagłe wyłączenie {when}. Zapytaj: „czemu komputer się wyłączył”.",
                                         f"Sudden shutdown on {when}. Ask: \"why did my pc shut down\"."))
            elif k == "warmer":
                up = i["now"] > i["usual"]
                out.append(("§WARN " if up else "§OK ") + _t(
                    lang, f"Karta graficzna {work}: {i['now']:.0f}°C, zwykle {i['usual']:.0f}°C.",
                    f"Graphics card {work}: {i['now']:.0f}°C, usually {i['usual']:.0f}°C."))
                if up and i["work"] == "gaming":
                    notes.append(_t(lang, "  Inna, cięższa gra też daje wyższą temperaturę.", "  A different, heavier game also runs warmer."))
            elif k == "load":
                name = {"ram": ("Pamięć", "Memory"), "cpu": ("Procesor", "Processor")}[i["part"]][lang != "pl"]
                out.append(("§WARN " if i["now"] > i["usual"] else "§OK ") + _t(
                    lang, f"{name} {work}: {i['now']:.0f}%, zwykle {i['usual']:.0f}%.",
                    f"{name} {work}: {i['now']:.0f}%, usually {i['usual']:.0f}%."))
            elif k == "version":
                out.append("  " + describe(i["what"], i["before"], i["after"], lang))
            elif k == "startup":
                out.append(_t(lang, f"  Nowe w autostarcie: {few(i['names'])}  [-> Startup Manager]",
                              f"  New in startup: {few(i['names'])}  [-> Startup Manager]"))
            elif k == "installed":
                out.append(_t(lang, f"  Doinstalowane: {few(i['names'])}", f"  Installed: {few(i['names'])}"))
            elif k == "new":
                out.append(_t(lang, f"  Uruchomione pierwszy raz: {few(i['names'])}", f"  Ran for the first time: {few(i['names'])}"))
            elif k == "disk":
                out.append(_t(lang, f"  Dysk {i['drive']} {'+' if i['gb'] > 0 else '−'}{abs(i['gb'])} GB wolnego, zostaje {i['free']} GB.",
                              f"  Drive {i['drive']} {'+' if i['gb'] > 0 else '−'}{abs(i['gb'])} GB free, {i['free']} GB left."))
            elif k == "gone":
                notes.append(_t(lang, f"  Zwykle codziennie, od wczoraj ani razu: {few(i['names'], 3)}",
                                f"  Usually every day, not once since yesterday: {few(i['names'], 3)}"))
        if not out:
            lines = [_t(lang, f"{cls.PREFIX} Od wczoraj nic ważnego się nie zmieniło. Komputer trzyma swoją normę.",
                        f"{cls.PREFIX} Nothing important changed since yesterday. The PC keeps to its normal."),
                     _t(lang, "  Sprawdzone: obciążenie i temperatury, Windows i sterownik karty, autostart, nowe programy, miejsce na dysku, nagłe wyłączenia.",
                        "  Checked: load and temperatures, Windows and the graphics driver, startup, new programs, disk space, sudden shutdowns.")]
        else:
            lines = [_t(lang, f"{cls.PREFIX} Co się zmieniło od wczoraj, względem normy tego komputera:",
                        f"{cls.PREFIX} What changed since yesterday, against this PC's own normal:")] + out
        lines += notes
        if d.get("hours") and d.get("usual_hours"):
            lines.append(_t(lang, 
                            f"  Ostatnia doba: {d['hours']:.0f} h pracy, zwykle około {d['usual_hours']:.0f} h dziennie.",
                            f"  Last 24 hours: {d['hours']:.0f} h of use, usually about {d['usual_hours']:.0f} h a day."))
        return lines

    # ── a true fact about this PC ─────────────────────────────────────────────
    def _resp_curiosity(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """"Tell me something interesting about my PC" (core/curiosities.py)."""
        from core import curiosities
        raw = (r.raw_text or "").lower()
        items = curiosities.facts()
        startup = [f for f in items if f["id"] == "startup"]
        if startup and any(w in raw for w in ("autosta", "startup", "oszcz", "zaoszcz", "saved", "save")):
            return [_t(lang, f"{self.PREFIX} Ciekawostka o autostarcie:", f"{self.PREFIX} About your startup:"),
                    "§FACT " + curiosities.line(startup[0], lang), "  [-> Startup Manager]"]
        f = curiosities.next_fact(items=items)
        if f is None:
            return [_t(lang, f"{self.PREFIX} Jeszcze za krótko się znamy na ciekawostki. Wróć do mnie za kilka dni.",
                       f"{self.PREFIX} We have not known each other long enough for fun facts. Come back in a few days.")]
        return [_t(lang, f"{self.PREFIX} Ciekawostka o tym komputerze:", f"{self.PREFIX} A fact about this PC:"),
                "§FACT " + curiosities.line(f, lang),
                _t(lang, f"  Mam ich teraz {len(items)}. Napisz „jeszcze jedna ciekawostka”.",
                   f"  I have {len(items)} of them now. Type \"another fun fact\".")]

    def _resp_perf_change(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from hck_stats_engine.query_api import query_api
            today = query_api.get_daily_summary(days=1)
            yest  = query_api.get_daily_summary(days=2)
        except Exception:
            today = None
            yest  = None

        lines = [_t(lang,
                    f"{self.PREFIX} Co się zmieniło w wydajności:",
                    f"{self.PREFIX} Performance change since last session:")]

        if not today or not yest:
            # two full daily rows are not there yet, the minute history is:
            # compare today with yesterday from it (2026-11-17)
            try:
                return self._resp_history_compare_days(r, lang) + [_t(lang,
                    "  Co doszło od wczoraj (nowe procesy, autostart): 'co się zmieniło'.",
                    "  What is new since yesterday (processes, startup): 'what changed'.")]
            except Exception:
                lines.append(_t(lang,
                                "  Za mało danych - potrzebuję minimum 2 dni historii.",
                                "  Not enough data - need at least 2 days of history."))
                return lines

        cpu_t = today.get("cpu_avg") or 0
        cpu_y = yest.get("cpu_avg")  or 0
        ram_t = today.get("ram_avg") or 0
        ram_y = yest.get("ram_avg")  or 0

        def _delta(val, ref, unit=""):
            d = val - ref
            sign = "+" if d >= 0 else ""
            tag = "⚠ " if abs(d) > 10 else ("↑ " if d > 3 else ("↓ " if d < -3 else "  "))
            return f"{tag}{sign}{d:.0f}{unit}"

        cpu_d = _delta(cpu_t, cpu_y, "%")
        ram_d = _delta(ram_t, ram_y, "%")

        # ── record for cross-response references ───────────────────
        from hck_gpt.memory.session_memory import session_memory
        session_memory.record_response_data("perf_change", {
            "cpu_today": cpu_t,
            "cpu_yest":  cpu_y,
            "ram_today": ram_t,
            "ram_yest":  ram_y,
        })

        lines.append(_t(lang,
                        f"  CPU:  dziś {cpu_t:.0f}%  vs  wczoraj {cpu_y:.0f}%   {cpu_d}",
                        f"  CPU:  today {cpu_t:.0f}%  vs  yesterday {cpu_y:.0f}%   {cpu_d}"))
        lines.append(_t(lang,
                        f"  RAM:  dziś {ram_t:.0f}%  vs  wczoraj {ram_y:.0f}%   {ram_d}",
                        f"  RAM:  today {ram_t:.0f}%  vs  yesterday {ram_y:.0f}%   {ram_d}"))

        if today.get("cpu_temp_avg") and yest.get("cpu_temp_avg"):
            ct = today["cpu_temp_avg"]
            cy = yest["cpu_temp_avg"]
            td = _delta(ct, cy, "°C")
            lines.append(_t(lang,
                            f"  Temp: dziś {ct:.0f}°C  vs  wczoraj {cy:.0f}°C   {td}",
                            f"  Temp: today {ct:.0f}°C  vs  yesterday {cy:.0f}°C   {td}"))

        # New heavy processes today (not in yesterday top)
        try:
            from datetime import datetime
            from hck_stats_engine.query_api import query_api as qa
            today_str = datetime.now().strftime("%Y-%m-%d")
            from datetime import timedelta
            yest_str  = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
            t_procs = {r.get("process_name") for r in (qa.get_process_daily_breakdown(today_str, top_n=10) or [])}
            y_procs = {r.get("process_name") for r in (qa.get_process_daily_breakdown(yest_str,  top_n=10) or [])}
            new_today = t_procs - y_procs - {None}
            if new_today:
                names = ", ".join(list(new_today)[:3])
                lines.append(_t(lang,
                                f"  Nowe procesy dziś (nie było wczoraj): {names}",
                                f"  New processes today (not in yesterday): {names}"))
        except Exception:
            pass

        lines.append(_t(lang,
                        "  💬 Pełne wykresy: zakładka DayStats lub AllMonitor.",
                        "  💬 Full charts: DayStats or AllMonitor tab."))
        lines.append(_followup("session", lang))
        return lines

    def _resp_session_compare(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from hck_stats_engine.query_api import query_api
            today = query_api.get_daily_summary(days=1)
            yest  = query_api.get_daily_summary(days=2)
        except Exception:
            today = None
            yest  = None

        if not today and not yest:
            if lang == "en":
                return [
                    f"{self.PREFIX} Not enough history yet for comparison.",
                    "  The stats engine needs at least 2 days of data.",
                    "  Check back tomorrow - I'll have something to compare.",
                ]
            return [
                f"{self.PREFIX} Za mało danych historycznych do porównania.",
                "  Silnik statystyk potrzebuje minimum 2 dni danych.",
                "  Wróć jutro - będę miał co porównać.",
            ]

        lines = [_t(lang,
                    f"{self.PREFIX} Porównanie sesji - wczoraj vs dziś:",
                    f"{self.PREFIX} Session comparison - yesterday vs today:")]

        def _row(label_pl, label_en, val_today, val_yest, unit=""):
            label = label_en if lang == "en" else label_pl
            t = f"{val_today:.0f}{unit}" if val_today is not None else "-"
            y = f"{val_yest:.0f}{unit}" if val_yest is not None else "-"
            diff = ""
            if val_today is not None and val_yest is not None:
                delta = val_today - val_yest
                diff = f"  ({'+' if delta >= 0 else ''}{delta:.0f}{unit})"
            lines.append(f"  {label:<18} dziś: {t:<8} wczoraj: {y}{diff}"
                         if lang == "pl" else
                         f"  {label:<18} today: {t:<8} yest: {y}{diff}")

        if today and yest:
            _row("CPU średnia", "CPU avg",
                 today.get("cpu_avg"), yest.get("cpu_avg"), "%")
            _row("CPU max", "CPU peak",
                 today.get("cpu_max"), yest.get("cpu_max"), "%")
            _row("RAM średnia", "RAM avg",
                 today.get("ram_avg"), yest.get("ram_avg"), "%")
            if today.get("cpu_temp_avg") or yest.get("cpu_temp_avg"):
                _row("CPU temp avg", "CPU temp avg",
                     today.get("cpu_temp_avg"), yest.get("cpu_temp_avg"), "°C")

            # ── record for cross-response references ────────────────
            from hck_gpt.memory.session_memory import session_memory
            session_memory.record_response_data("session_compare", {
                "cpu_today": today.get("cpu_avg"),
                "cpu_yest":  yest.get("cpu_avg"),
                "ram_today": today.get("ram_avg"),
                "ram_yest":  yest.get("ram_avg"),
            })

        lines.append(_t(lang,
                        "  💬 Pełne wykresy: zakładka AllMonitor lub DayStats.",
                        "  💬 Full charts: AllMonitor or DayStats tab."))
        lines.append(_followup("session", lang))
        return lines

    def _resp_explain_proactive(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Explain the most recently pushed proactive / teaser message.
        Triggered when user asks: 'what does that mean?', 'what 3/7?',
        'explain that', 'co to znaczy?', etc.
        """
        from hck_gpt.memory.session_memory import session_memory
        last = session_memory.get_last_proactive()

        if not last or not last.get("text"):
            return [_t(lang,
                f"{self.PREFIX} Nie mam żadnej ostatniej wiadomości do wyjaśnienia. "
                "Zapytaj np. 'zdrowie systemu' lub 'stats'.",
                f"{self.PREFIX} I don't have a recent message to explain. "
                "Try asking 'health check' or 'stats'.")]

        text = last.get("text", "")
        ctx  = last.get("context", {})
        ptype = ctx.get("type", "")

        lines = [_t(lang,
            f"{self.PREFIX} Wyjaśniam ostatni komunikat:",
            f"{self.PREFIX} Here's what that message meant:")]
        lines.append(f"  » {text}")
        lines.append("")

        if ptype == "teaser":
            proc = ctx.get("process", "?")
            freq = ctx.get("freq",    "?")
            cpu  = ctx.get("cpu",     None)
            if lang == "en":
                lines.append(f"  '{proc}' was active on {freq} out of the last 7 days.")
                lines.append("  That makes it one of your regular tools - I track patterns over time.")
                if cpu:
                    lines.append(f"  When it runs, it averages {cpu:.0f}% CPU load.")
            else:
                lines.append(f"  '{proc}' był aktywny przez {freq} z ostatnich 7 dni.")
                lines.append("  Oznacza to, że to regularny element Twojego zestawu.")
                if cpu:
                    lines.append(f"  Średnie obciążenie CPU gdy działa: {cpu:.0f}%.")

        elif ptype in ("cpu_high", "cpu_crit"):
            val = ctx.get("val", "?")
            if lang == "en":
                lines.append(f"  Your CPU was running at {val}% - that's sustained high load.")
                lines.append("  Type 'top processes' to see which app caused it.")
            else:
                lines.append(f"  CPU pracował na {val}% - to utrzymane wysokie obciążenie.")
                lines.append("  Wpisz 'top procesy' by znaleźć winowajcę.")

        elif ptype in ("ram_high", "ram_crit"):
            val = ctx.get("val", "?")
            if lang == "en":
                lines.append(f"  RAM was at {val}% - memory was getting tight.")
                lines.append("  Ask me 'why is RAM high' for a detailed breakdown.")
            else:
                lines.append(f"  RAM był na {val}% - mało wolnej pamięci.")
                lines.append("  Zapytaj 'dlaczego ram wysoki' po szczegółową analizę.")

        elif ptype == "throttle":
            val = ctx.get("val", "?")
            if lang == "en":
                lines.append(f"  Your CPU was throttled - running at only {val}% of max power.")
                lines.append("  This is usually caused by heat. Check 'temperatures'.")
            else:
                lines.append(f"  CPU był dławiony - pracował na zaledwie {val}% mocy maksymalnej.")
                lines.append("  Zwykle winne jest przegrzanie. Sprawdź 'temperatury'.")

        elif ptype == "disk_low":
            val = ctx.get("val", "?")
            if lang == "en":
                lines.append(f"  Your disk had only {val} GB of free space.")
                lines.append("  Clean up TEMP files via the Optimization tab.")
            else:
                lines.append(f"  Na dysku zostało tylko {val} GB wolnego miejsca.")
                lines.append("  Wyczyść pliki TEMP przez zakładkę Optimization.")

        elif ptype == "long_session":
            val = ctx.get("val", "?")
            if lang == "en":
                lines.append(f"  PC has been running for {val} hours without a restart.")
                lines.append("  Memory leaks can accumulate over long sessions - consider restarting tonight.")
            else:
                lines.append(f"  PC działa od {val} godzin bez restartu.")
                lines.append("  Przy długich sesjach mogą gromadzić się wycieki pamięci.")

        elif ptype == "gpu_temp_spike":
            val = ctx.get("val", "?")
            if lang == "en":
                lines.append(f"  GPU temperature hit {val}°C - that's a sudden heat spike.")
                lines.append("  Check cooling, airflow, or lower your GPU load settings.")
            else:
                lines.append(f"  Temperatura GPU osiągnęła {val}°C - ostry skok ciepła.")
                lines.append("  Sprawdź chłodzenie, wentylację lub obniż ustawienia GPU.")

        elif ptype in ("all_clear",):
            if lang == "en":
                lines.append("  That was a routine status check - everything was healthy at that moment.")
            else:
                lines.append("  To był rutynowy przegląd - wszystko działało prawidłowo w tym momencie.")

        elif ptype == "greeting":
            if lang == "en":
                lines.append("  That was my greeting - a quick summary of your PC's state when you opened the app.")
            else:
                lines.append("  To było powitanie - szybki przegląd stanu PC przy otwarciu aplikacji.")

        else:
            # Generic fallback
            if lang == "en":
                lines.append("  That was a proactive system notification. Ask me 'health check' or 'stats' for more.")
            else:
                lines.append("  To był proaktywny komunikat o stanie systemu. Zapytaj 'health' lub 'stats' po więcej.")

        lines.append(_followup("health", lang))
        return lines

    def _resp_app_behavior_change(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Time-Travel: checks if performance shifted since a week ago.
        Helps answer "why did X start acting differently".
        """
        from hck_gpt.context.system_context import system_context
        from hck_gpt.memory.user_knowledge  import user_knowledge

        snap     = system_context.snapshot()
        patterns = user_knowledge.get_all_patterns()

        cpu  = float(snap.get("cpu_pct", 0) or 0)

        # 7-day CPU delta
        cpu_hist = self._get_historical_comparison("cpu_load", 7, lang)
        ram_hist = self._get_historical_comparison("ram_pct",  7, lang)

        lines = [_t(lang,
            f"{self.PREFIX} Analiza zmiany zachowania aplikacji:",
            f"{self.PREFIX} App behavior change analysis:")]

        # Check for notable changes
        typ_cpu = float(patterns.get("typical_cpu_avg") or 0)
        if typ_cpu > 0 and cpu > typ_cpu + 15:
            lines.append(_t(lang,
                f"  ⚠ CPU teraz {cpu:.0f}% vs norma {typ_cpu:.0f}% - coś pobiera więcej mocy niż zwykle.",
                f"  ⚠ CPU now {cpu:.0f}% vs typical {typ_cpu:.0f}% - something is consuming more than usual."))

        if cpu_hist:
            lines.append(_t(lang, "  CPU trend (7 dni):", "  CPU trend (7 days):"))
            lines.append(cpu_hist)
        if ram_hist:
            lines.append(_t(lang, "  RAM trend (7 dni):", "  RAM trend (7 days):"))
            lines.append(ram_hist)

        if not cpu_hist and not ram_hist:
            lines.append(_t(lang,
                "  Brak wystarczającej historii metryk - potrzebuję 7+ dni danych.",
                "  Not enough metric history - need 7+ days of data."))

        lines.append("")
        lines.append(_t(lang,
            "  Typowe przyczyny zmiany zachowania aplikacji:",
            "  Typical causes of app behavior change:"))
        lines.append(_t(lang,
            "  • Aktualizacja aplikacji - sprawdź w Ustawienia -> Aplikacje",
            "  • App update - check Settings -> Apps for recent updates"))
        lines.append(_t(lang,
            "  • Nowa usługa w tle odciągająca CPU/RAM",
            "  • New background service consuming CPU/RAM"))
        lines.append(_t(lang,
            "  • Pełny dysk - < 10 GB wolne spowalnia wszystko",
            "  • Full disk - < 10 GB free slows everything down"))
        lines.append(_t(lang,
            "  • Problem z temperaturą - CPU/GPU throttluje pod obciążeniem",
            "  • Thermal issue - CPU/GPU throttling under load"))
        lines.append(_t(lang,
            "  💬 Sprawdź 'co się zmieniło od wczoraj' po konkretne zmiany procesów",
            "  💬 Try 'what changed since yesterday' for specific process changes"))
        return lines

    def _resp_crash_context(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Provides context about what was likely happening before the last freeze.
        Uses session_memory events + trends + last known snapshot.
        """
        from hck_gpt.memory.session_memory  import session_memory
        from hck_gpt.context.system_context import system_context

        snap     = system_context.snapshot()

        lines = [_t(lang,
            f"{self.PREFIX} Analiza kontekstu przed ostatnim freezem:",
            f"{self.PREFIX} Context analysis before the last freeze:")]

        # Session events
        recent_evts = session_memory.recent_events(n=20)
        freeze_hint = None
        for evt in reversed(recent_evts):
            if evt.event_type in ("cpu_spike", "high_temp", "throttle", "high_ram"):
                freeze_hint = evt
                break

        if freeze_hint:
            age = freeze_hint.age_minutes()
            lines.append(_t(lang,
                f"  Ostatnie zdarzenie: {freeze_hint.event_type} - {age:.0f} min temu",
                f"  Last event: {freeze_hint.event_type} - {age:.0f} min ago"))
            if freeze_hint.detail:
                lines.append(f"  Szczegóły: {freeze_hint.detail}")
        else:
            lines.append(_t(lang,
                "  Brak nagranych zdarzeń w tej sesji przed pytaniem.",
                "  No events recorded in this session before the query."))

        # CPU/RAM at freeze time (current as approximation)
        cpu = float(snap.get("cpu_pct", 0) or 0)
        ram = float(snap.get("ram_pct", 0) or 0)
        lines.append(_t(lang,
            f"  Stan teraz: CPU {cpu:.0f}%  RAM {ram:.0f}%",
            f"  Current state: CPU {cpu:.0f}%  RAM {ram:.0f}%"))

        # Temperature context
        temps = snap.get("temperatures", [])
        if temps:
            max_temp = max(t for _, t in temps)
            if max_temp > 80:
                lines.append(_t(lang,
                    f"  ⚠ Temperatura teraz: {max_temp:.0f}°C - przegrzanie jest częstą przyczyną freezów.",
                    f"  ⚠ Temperature now: {max_temp:.0f}°C - overheating is a frequent freeze cause."))

        # Historical crash patterns from metrics
        cpu_temp_hist = self._get_historical_comparison("cpu_temp", 7, lang)
        if cpu_temp_hist:
            lines.append(_t(lang, "  CPU temp trend 7 dni:", "  CPU temp trend 7 days:"))
            lines.append(cpu_temp_hist)

        lines.append("")
        lines.append(_t(lang,
            "  Typowe przyczyny freezów/crashów:",
            "  Common causes of freezes/crashes:"))
        lines.append(_t(lang,
            "  🌡 Przegrzanie CPU/GPU - sprawdź temperatury i kurz",
            "  🌡 CPU/GPU overheating - check temps and dust"))
        lines.append(_t(lang,
            "  💾 RAM - uszkodzony moduł lub przeciążony pagefile (niski wolny RAM)",
            "  💾 RAM - faulty module or overloaded pagefile (low free RAM)"))
        lines.append(_t(lang,
            "  ⚡ Zasilanie - PSU zbyt słabe dla obciążenia, szczególnie przy graniu",
            "  ⚡ PSU - underpowered for load, especially during gaming"))
        lines.append(_t(lang,
            "  🔄 Sterowniki GPU - niestabilne wersje czasem powodują crash",
            "  🔄 GPU driver - unstable versions can cause crashes"))
        lines.append(_t(lang,
            "  💬 Sprawdź Windows Event Viewer: Win+R -> eventvwr -> System Logs",
            "  💬 Check Windows Event Viewer: Win+R -> eventvwr -> System Logs"))
        return lines

    def _resp_health_check(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Comprehensive health overview: live metrics, temps, throttle, disk.
        Gives an overall verdict with actionable follow-ups.
        """
        from hck_gpt.context.system_context import system_context
        from hck_gpt.memory.user_knowledge  import user_knowledge
        snap     = system_context.snapshot()
        patterns = user_knowledge.get_all_patterns()

        cpu  = float(snap.get("cpu_pct",  0) or 0)
        ram  = float(snap.get("ram_pct",  0) or 0)
        cpu_t = snap.get("cpu_temp")
        if snap.get("cpu_temp_src") not in (None, "", "sensor"):
            cpu_t = None                 # an estimate is not a reading
        gpu_t = snap.get("gpu_temp")
        disk_free = snap.get("disk_free_gb", 0) or 0
        throttled = snap.get("cpu_throttled", False)

        # The score is core.health_score, the one the Health report, the
        # Health centre and Monitoring show (2026-11-28). This answer had a
        # formula of its own on the load of this one second and said
        # "EXCELLENT 100/100" on a PC whose RAM reached 99.9% every day.
        # What is happening right now is listed below it, as "now".
        try:
            from core.health_score import cached_score, verdict as _vd
            scored = cached_score()
        except Exception:
            scored, _vd = {"total": None, "parts": []}, (lambda t: "unknown")
        score = scored.get("total")
        _words = {"excellent": (("DOSKONAŁY", "EXCELLENT"), "✓"), "good": (("DOBRY", "GOOD"), "✓"),
                  "fair": (("PRZECIĘTNY", "FAIR"), "!"), "poor": (("SŁABY", "POOR"), "⚠"),
                  "unknown": (("ZA MAŁO DANYCH", "NOT ENOUGH DATA"), "·")}
        (w_pl, w_en), verdict_sym = _words[_vd(score)]
        verdict = _t(lang, w_pl, w_en)
        shown = "--" if score is None else score

        issues: List[str] = []           # what is happening NOW (not scored)
        if cpu > 90:
            issues.append(_t(lang, "CPU teraz bardzo wysoko", "CPU very high right now"))
        if ram > 90:
            issues.append(_t(lang, "RAM teraz prawie pełny", "RAM almost full right now"))
        if cpu_t and cpu_t > 88:
            issues.append(_t(lang, f"CPU gorący ({cpu_t:.0f}°C)", f"CPU hot ({cpu_t:.0f}°C)"))
        if gpu_t and gpu_t > 88:
            issues.append(_t(lang, f"GPU gorący ({gpu_t:.0f}°C)", f"GPU hot ({gpu_t:.0f}°C)"))
        if throttled:
            issues.append(_t(lang, "CPU throttluje", "CPU throttling"))
        if disk_free and disk_free < 5:
            issues.append(_t(lang, f"Dysk prawie pełny ({disk_free:.0f} GB wolne)",
                             f"Disk nearly full ({disk_free:.0f} GB free)"))

        lines = [_t(lang,
            f"{self.PREFIX} Stan zdrowia komputera  [{verdict_sym} {verdict}  {shown}/100]",
            f"{self.PREFIX} PC health  [{verdict_sym} {verdict}  {shown}/100]")]
        try:
            from ui.components.health_center import part_text
            for p in sorted(scored.get("parts") or [], key=lambda x: x["score"])[:4]:
                name, why = part_text(p, lang)
                mark = "✓" if p["score"] >= 80 else "!" if p["score"] >= 55 else "⚠"
                lines.append(f"  {mark} {name} {p['score']}: {why}")
        except Exception:
            pass
        if scored.get("ignored"):
            from ui.components.finding_window import count_text
            n = count_text(len(scored["ignored"]), "en" if lang == "en" else "pl")
            lines.append(_t(lang, f"  {n}, więc wynik nie pokaże 100.", f"  {n}, so the score will not show 100."))
        lines.append(_t(lang, "  Pełny obraz z czynnikami: [-> Health Report]",
                        "  The full picture with its factors: [-> Health Report]"))
        lines.append("")

        # Live metrics row
        temp_str = ""
        if cpu_t:
            temp_str += f"  {cpu_t:.0f}°C CPU"
        if gpu_t:
            temp_str += f"  {gpu_t:.0f}°C GPU"
        lines.append(_t(lang, "  Teraz:", "  Now:") + f"  CPU {cpu:.0f}%   RAM {ram:.0f}%{temp_str}")
        if snap.get("cpu_mhz") and snap.get("cpu_max_mhz"):
            ratio = snap["cpu_mhz"] / snap["cpu_max_mhz"] * 100
            if ratio < 75:
                lines.append(_t(lang,
                    f"  Taktowanie: {snap['cpu_mhz']} MHz  ({ratio:.0f}% mocy)",
                    f"  Freq: {snap['cpu_mhz']} MHz  ({ratio:.0f}% of max)"))

        # Issues
        if issues:
            lines.append(_t(lang, "  W tej chwili:", "  At this moment:"))
            for iss in issues:
                lines.append(f"  • {iss}")

        # Typical vs now comparison
        typ_cpu = float(patterns.get("typical_cpu_avg") or 0)
        if typ_cpu > 0 and abs(cpu - typ_cpu) > 10:
            delta = cpu - typ_cpu
            sign = "+" if delta > 0 else ""
            lines.append(_t(lang,
                f"  CPU teraz {sign}{delta:.0f}% vs Twoja norma ({typ_cpu:.0f}%)",
                f"  CPU now {sign}{delta:.0f}% vs your typical ({typ_cpu:.0f}%)"))

        # Tips
        lines.append("")
        if score is not None and score < 75:
            lines.append(_t(lang,
                "  💬 Rekomendowane: 'optymalizacja' · 'top procesy' · 'temperatura'",
                "  💬 Recommended: 'optimization' · 'top processes' · 'temperature'"))
        else:
            lines.append(_t(lang,
                "  💬 Sprawdź: 'stats' · 'temperatura' · 'specs'",
                "  💬 Check: 'stats' · 'temperature' · 'specs'"))

        return lines

    def _resp_morning_brief(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from hck_gpt.data.metrics_store import metrics_store
            ext = metrics_store.last_session_extremes()
        except Exception:
            ext = {}
        ls = self._dm_live()
        lines = [_t(lang, f"{self.PREFIX} Dzień dobry! Szybki brief:",
                          f"{self.PREFIX} Good morning! Quick brief:")]
        y = (ext or {}).get("yesterday") or {}
        if y:
            lines.append(_t(lang,
                f"  Wczoraj: CPU max {self._dm_val(y.get('cpu_max'),'%')} · "
                f"temp max {self._dm_val(y.get('cpu_temp_max'),'°C')} · "
                f"RAM max {self._dm_val(y.get('ram_max'),'%')}",
                f"  Yesterday: CPU max {self._dm_val(y.get('cpu_max'),'%')} · "
                f"temp max {self._dm_val(y.get('cpu_temp_max'),'°C')} · "
                f"RAM max {self._dm_val(y.get('ram_max'),'%')}"))
        lines.append(_t(lang,
            f"  Teraz: CPU {self._dm_val(ls.get('cpu_load'),'%')} · "
            f"{self._dm_val(ls.get('cpu_temp'),'°C')} · "
            f"GPU {self._dm_val(ls.get('gpu_temp'),'°C')}",
            f"  Now: CPU {self._dm_val(ls.get('cpu_load'),'%')} · "
            f"{self._dm_val(ls.get('cpu_temp'),'°C')} · "
            f"GPU {self._dm_val(ls.get('gpu_temp'),'°C')}"))
        try:
            from core.voltage_analyzer import voltage_analyzer
            score = voltage_analyzer.overall_health_score()
            lines.append(_t(lang, f"  Zasilanie: {score}/100 wg Twojej normy",
                                  f"  Power health: {score}/100 vs your baseline"))
        except Exception:
            pass
        lines.append(_t(lang, "  Miłego dnia - pilnuję wszystkiego w tle. ✅",
                              "  Have a good one - I'm watching everything. ✅"))
        return lines

    def _resp_session_digest(self, r: ParseResult, lang: str = "pl") -> List[str]:
        ls = self._dm_live()
        hist = ls.get("session_hist") or {}
        try:
            from hck_gpt.memory.session_memory import session_memory
            dur = session_memory.session_duration_str()
        except Exception:
            dur = "-"
        lines = [_t(lang, f"{self.PREFIX} Podsumowanie tej sesji ({dur}):",
                          f"{self.PREFIX} This session's digest ({dur}):")]
        label = {"cpu_load": "CPU %", "cpu_temp": "CPU °C",
                 "gpu_load": "GPU %", "gpu_temp": "GPU °C",
                 "cpu_power": "CPU W", "gpu_power": "GPU W"}
        shown = 0
        for k, lab in label.items():
            mm = hist.get(k)
            if mm and mm[0] >= 0:
                lines.append(f"  {lab:<7} min {mm[0]:.0f} · max {mm[1]:.0f}")
                shown += 1
        if not shown:
            lines.append(_t(lang, "  Sesja dopiero się rozkręca - spytaj za parę minut.",
                                  "  Session just warming up - ask again in a few minutes."))
        return lines

    def _resp_weekly_trends(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from hck_gpt.data.metrics_store import metrics_store
            days = metrics_store.daily_summary(days=7)
        except Exception:
            days = []
        if len(days) < 2:
            return [_t(lang,
                f"{self.PREFIX} Potrzebuję co najmniej 2 dni danych na trend tygodnia "
                "(DeepMonitor zapisuje historię lokalnie).",
                f"{self.PREFIX} I need at least 2 days of data for a weekly trend "
                "(DeepMonitor stores history locally).")]
        lines = [_t(lang, f"{self.PREFIX} Trend z {len(days)} dni (avg / max):",
                          f"{self.PREFIX} Trend across {len(days)} days (avg / max):")]
        for d in days[:7]:
            lines.append(
                f"  {d.get('date_str','?')}  CPU {self._dm_val(d.get('cpu_avg'),'%')}/"
                f"{self._dm_val(d.get('cpu_max'),'%')}  ·  "
                f"temp {self._dm_val(d.get('cpu_temp_max'),'°C')}  ·  "
                f"RAM {self._dm_val(d.get('ram_max'),'%')}")
        newest, oldest = days[0], days[-1]
        try:
            dt = (newest.get("cpu_temp_max") or 0) - (oldest.get("cpu_temp_max") or 0)
            if abs(dt) >= 3:
                arrow = "↑" if dt > 0 else "↓"
                lines += ["", _t(lang,
                    f"  {arrow} Max temperatura CPU {'wzrosła' if dt>0 else 'spadła'} o {abs(dt):.0f}°C w tym okresie.",
                    f"  {arrow} Max CPU temperature went {'up' if dt>0 else 'down'} {abs(dt):.0f}°C over this period.")]
        except Exception:
            pass
        return lines

    def _resp_compare_baseline(self, r: ParseResult, lang: str = "pl") -> List[str]:
        ls = self._dm_live()
        try:
            from core.thermal_baseline import thermal_baseline
            thermal_baseline.maybe_rebuild()
            block = thermal_baseline.format_for_chat(
                self._real_cpu_temp(ls), ls.get("cpu_load", -1),
                ls.get("gpu_load", -1), lang,
                gpu_temp=ls.get("gpu_temp", -1)).split("\n")
        except Exception:
            block = []
        head = _t(lang, f"{self.PREFIX} Teraz vs Twoja nauczona norma:",
                        f"{self.PREFIX} Now vs your learned baseline:")
        if not block:
            return [head, _t(lang,
                "  Baza jeszcze się uczy - każda godzina pracy poprawia dokładność.",
                "  Baseline still learning - every hour of use improves accuracy.")]
        return [head] + [f"  {b}" for b in block if b.strip()]

    def _resp_symptom_freeze(self, r: ParseResult, lang: str = "pl") -> List[str]:
        ls = self._dm_live()
        finds = []
        try:
            import psutil
            vm, sw = psutil.virtual_memory(), psutil.swap_memory()
            if vm.percent >= 88:
                finds.append(_t(lang, f"RAM {vm.percent:.0f}% - system dusi się pamięcią",
                                      f"RAM {vm.percent:.0f}% - memory pressure"))
            if sw.percent >= 60:
                finds.append(_t(lang, f"SWAP {sw.percent:.0f}% - dysk ratuje RAM (lagi)",
                                      f"SWAP {sw.percent:.0f}% - disk backing RAM (stutter)"))
        except Exception:
            pass
        ct = ls.get("cpu_temp", -1)
        if ct >= 92:
            finds.append(_t(lang, f"CPU {ct:.0f}°C - throttling bardzo prawdopodobny",
                                  f"CPU {ct:.0f}°C - throttling very likely"))
        head = _t(lang, f"{self.PREFIX} Zawiesza się? Sprawdziłem typowych winnych:",
                        f"{self.PREFIX} Freezing? I checked the usual suspects:")
        if not finds:
            return [head,
                _t(lang, "  ✅ RAM, SWAP i temperatury wyglądają zdrowo TERAZ.",
                         "  ✅ RAM, SWAP and temps look healthy RIGHT NOW."),
                _t(lang, "  Jeśli zwiesza się przy starcie gry → 'gotowy do gry'. "
                         "Historia: 'temperatury dzisiaj'.",
                         "  If it freezes at game launch → 'game ready'. "
                         "History: 'temps today'.")]
        return [head] + [f"  ⚠ {f}" for f in finds] + [
            _t(lang, "  Szybka pomoc: [-> Optimization] (RAM Flush / Hibernation).",
                     "  Quick help: [-> Optimization] (RAM Flush / Hibernation).")]

    def _resp_symptom_noisy(self, r: ParseResult, lang: str = "pl") -> List[str]:
        # "loud at night": Windows' maintenance hour and last night's busiest
        # programs (hck_gpt/responses/r_everyday8.py, 2026-12-25)
        import re as _re
        if _re.search(r"\b(night|nights|overnight|nocy|noca|nocami|nocna|nocne)\b", (r.raw_text or "").lower()):
            return self._resp_night_noise(r, lang)
        ls = self._dm_live()
        ct, gt = ls.get("cpu_temp", -1), ls.get("gpu_temp", -1)
        cause_pl, cause_en = "nie widzę gorącego podzespołu - możliwy kurz/łożysko wentylatora", \
                             "no hot component visible - possibly dust or a fan bearing"
        if gt >= 75:
            cause_pl = f"GPU {gt:.0f}°C - to jego wentylatory słyszysz"
            cause_en = f"GPU {gt:.0f}°C - that's its fans you hear"
        elif ct >= 80:
            cause_pl = f"CPU {ct:.0f}°C - chłodzenie procesora pracuje na wysokich obrotach"
            cause_en = f"CPU {ct:.0f}°C - the CPU cooler is spinning hard"
        return [
            _t(lang, f"{self.PREFIX} Głośno? Najpewniej: {cause_pl}.",
                     f"{self.PREFIX} Noisy? Most likely: {cause_en}."),
            _t(lang, f"  CPU {self._dm_val(ct,'°C')} · GPU {self._dm_val(gt,'°C')} · "
                     "RPM: napisz 'wentylatory' (wymaga LHM).",
                     f"  CPU {self._dm_val(ct,'°C')} · GPU {self._dm_val(gt,'°C')} · "
                     "RPM: type 'fans' (needs LHM)."),
            _t(lang, "  Utrzymuje się przy bezczynności? 'top procesy' znajdzie winnego.",
                     "  Persists at idle? 'top processes' finds the culprit."),
        ]

