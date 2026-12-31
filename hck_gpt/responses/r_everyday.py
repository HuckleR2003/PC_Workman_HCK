"""hck_gpt.responses.r_everyday - everyday questions (2026-11-16).

Added after the first long test, where 28 of 71 questions ended in "I did not
understand": where is the overlay, is everything fine, do I have the latest
version, where is the website, what can I delete, where do I update drivers,
has the program learned, are you an AI, Ollama, and plain reactions.
Every answer is built from what this PC recorded; nothing is guessed.
"""
import os
import time

from hck_gpt.responses.common import List, ParseResult, _t
from hck_gpt.actions import button as _btn

SITE = "pcworkman.dev"


class EverydayResponses:

    # ── where is the in-game overlay ─────────────────────────────────────────
    def _resp_overlay_where(self, r: ParseResult, lang: str = "pl") -> List[str]:
        raw = (r.raw_text or "").lower()
        if any(k in raw for k in ("nie dzia", "nie widac", "nie widać", "nie pokazuje",
                                  "nie wyswietla", "nie wyświetla", "not work", "doesn",
                                  "not show")):
            # "nakladka nie dziala w grze" got only where it is (2026-11-17)
            return [
                _t(lang, f"{self.PREFIX} Gdy nakładki nie widać w grze, sprawdź po kolei:",
                   f"{self.PREFIX} When the overlay does not show in game, check in order:"),
                _t(lang, "  1. Czy jest włączona: My PC → kafelek GAMING / In-Game.",
                   "  1. Is it on: My PC → GAMING / In-Game tile."),
                _t(lang, "  2. Tryb gry: „Pełny ekran w oknie” (borderless). Wyłączny pełny ekran "
                         "zasłania nakładki innych programów.",
                   "  2. The game's display mode: borderless / windowed fullscreen. Exclusive "
                   "fullscreen hides other programs' overlays."),
                _t(lang, "  3. Gra uruchomiona jako administrator: wtedy PC Workman też musi być "
                         "uruchomiony jako administrator.",
                   "  3. A game run as administrator needs PC Workman run as administrator too."),
                "  [-> In-Game Overlay]",
            ]
        return [
            _t(lang,
               f"{self.PREFIX} In-Game Overlay jest w My PC, na kafelku GAMING / In-Game.",
               f"{self.PREFIX} The In-Game Overlay is in My PC, on the GAMING / In-Game tile."),
            _t(lang,
               "  Wybierasz tam, co widać w grze (FPS, CPU, GPU, temperatury) i mini monitor.",
               "  There you pick what shows in game (FPS, CPU, GPU, temperatures) and the mini monitor."),
            "  [-> In-Game Overlay]",
        ]

    # ── is everything fine ────────────────────────────────────────────────────
    def _resp_pc_status(self, r: ParseResult, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        now = time.time()
        live = {}
        try:
            import psutil
            live["cpu"] = psutil.cpu_percent(interval=0.2)
            live["ram"] = psutil.virtual_memory().percent
        except Exception:
            pass
        try:
            from hck_gpt.data.live_sensors import snapshot
            snap = snapshot() or {}
            g = snap.get("gpu_load", -1)
            if g is not None and g >= 0:
                live["gpu"] = float(g)
            if snap.get("gpu_ok") and (snap.get("gpu_temp") or -1) > 0:
                live["gpu_temp"] = float(snap["gpu_temp"])
            if snap.get("cpu_temp_src") == "sensor" and (snap.get("cpu_temp") or -1) > 0:
                live["cpu_temp"] = float(snap["cpu_temp"])
        except Exception:
            pass

        issues, notes = [], []
        recorded_h = 0.0
        try:
            from hck_stats_engine import history
            for comp in ("cpu", "ram", "gpu"):
                st = history.stats(comp, now - 7 * 86400, now)
                if not st.get("has_data"):
                    continue
                recorded_h = st["recorded_hours"]
                cur = live.get(comp)
                if cur is None or st["recorded_hours"] < 3:
                    continue
                if cur > st["p95"] + 10 and cur > 60:
                    issues.append(_t(lang,
                        f"{comp.upper()} {cur:.0f}% - wyżej niż zwykle (95% czasu do {st['p95']:.0f}%)",
                        f"{comp.upper()} {cur:.0f}% - higher than usual (95% of the time under {st['p95']:.0f}%)"))
        except Exception:
            pass
        if (live.get("ram") or 0) >= 92 and not any("RAM" in i for i in issues):
            issues.append(_t(lang, f"pamięć zajęta w {live['ram']:.0f}%: Windows zaczyna odkładać programy na dysk",
                             f"memory is {live['ram']:.0f}% full: Windows starts moving programs to the disk"))
        gt = live.get("gpu_temp")
        if gt is not None and gt >= 85:
            issues.append(_t(lang, f"GPU ma {gt:.0f}°C - gorąco", f"GPU is at {gt:.0f}°C - hot"))
        ct = live.get("cpu_temp")
        if ct is not None and ct >= 90:
            issues.append(_t(lang, f"CPU ma {ct:.0f}°C - gorąco", f"CPU is at {ct:.0f}°C - hot"))
        try:
            import psutil
            sysd = os.environ.get("SystemDrive", "C:") + "\\"
            du = psutil.disk_usage(sysd)
            if du.free / du.total < 0.08:
                issues.append(_t(lang,
                    f"na dysku {sysd[:2]} zostało {du.free / 1024**3:.0f} GB",
                    f"{sysd[:2]} has {du.free / 1024**3:.0f} GB left"))
        except Exception:
            pass

        # today's high-load periods
        try:
            from hck_stats_engine.load_periods import periods
            import datetime
            midnight = datetime.datetime.combine(datetime.date.today(),
                                                 datetime.time()).timestamp()
            today = periods(midnight, now)
            if today:
                longest = max(today, key=lambda p: p["minutes"])
                who = longest.get("process_name") or "-"
                notes.append(_t(lang,
                    f"Dziś {len(today)}× wysokie obciążenie, najdłużej {longest['minutes']} min "
                    f"({longest['metric'].upper()}, {who}) - przy grze to normalne.",
                    f"Today {len(today)} high-load period(s), the longest {longest['minutes']} min "
                    f"({longest['metric'].upper()}, {who}) - normal while gaming."))
        except Exception:
            pass

        cur_line = "  " + "  ·  ".join(
            f"{k.upper()} {live[k]:.0f}%" for k in ("cpu", "ram", "gpu") if k in live)
        if gt is not None:
            cur_line += f"  ·  GPU {gt:.0f}°C"

        if issues:
            out = [_t(lang, f"{P} ⚠ Prawie wszystko gra, ale jest {len(issues)} rzecz(y) do uwagi:",
                            f"{P} ⚠ Mostly fine, with {len(issues)} thing(s) to look at:")]
            out += [f"  • {i}" for i in issues]
            out.append(cur_line)
        else:
            out = [_t(lang, f"{P} ✓ Wszystko gra.", f"{P} ✓ Everything looks fine."),
                   cur_line + _t(lang, "  - w normie tego komputera" if recorded_h >= 3 else "",
                                       "  - within this PC's normal" if recorded_h >= 3 else "")]
        out += [f"  {n}" for n in notes]

        try:
            from core.thermal_baseline import thermal_baseline as tb
            pct = tb.overall_training_pct()
            if pct < 60:
                out.append(_t(lang,
                    f"  Uczę się tego komputera ({pct}%). Im dłużej działam, tym pewniejsza ocena. [-> Learning Center]",
                    f"  I am still learning this PC ({pct}%). The longer I run, the surer the verdict. [-> Learning Center]"))
        except Exception:
            pass
        return out

    # ── latest version ────────────────────────────────────────────────────────
    def _resp_version_check(self, r: ParseResult, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        try:
            from utils.app_version import APP_VERSION, RELEASE_DATE
        except Exception:
            return [_t(lang, f"{P} Nie mogę odczytać wersji. [-> {SITE}]",
                             f"{P} I cannot read the version. [-> {SITE}]")]
        import datetime
        rel = datetime.date.fromisoformat(RELEASE_DATE)
        days = (datetime.date.today() - rel).days
        date_txt = rel.strftime("%d.%m.%Y")
        if days < 21:
            verdict = _t(lang, f"Wersja {APP_VERSION} z {date_txt} - powinna być jak najbardziej aktualna.",
                               f"Version {APP_VERSION} from {date_txt} - it should be current.")
        elif days < 45:
            verdict = _t(lang, f"Wersja {APP_VERSION} ma ponad 3 tygodnie - pewnie czeka nowa, z prostą aktualizacją.",
                               f"Version {APP_VERSION} is over 3 weeks old - a newer one is probably out, easy to update.")
        elif days < 100:
            verdict = _t(lang, f"Wersja {APP_VERSION} ma około {days // 30} miesięcy - powinny być nowe wersje.",
                               f"Version {APP_VERSION} is about {days // 30} months old - there should be newer versions.")
        else:
            verdict = _t(lang, f"Ten build ma już {days // 30} miesięcy, czas go zaktualizować :)",
                               f"This build is {days // 30} months old, time to update :)")
        # 2.0.0: a real answer when the user already checked online
        # (core/update_check.py keeps the last one); otherwise the estimate
        # from the release date and a link that asks before going online.
        last = None
        try:
            from core.update_check import last_result, describe
            last = last_result()
        except Exception:
            last = None
        if last:
            out = [f"{P} " + describe(last, lang),
                   _t(lang, f"  Sprawdzone {last.get('checked_at', '')} na GitHubie.",
                            f"  Checked {last.get('checked_at', '')} on GitHub.")]
            if last.get("status") == "newer":
                out.append(_t(lang, "  Pobierzesz ją z GitHuba albo ze strony; ze Sklepu przyjdzie sama.",
                                    "  Get it from GitHub or the website; the Store version updates itself."))
            out.append(_t(lang, "  Sprawdzić jeszcze raz teraz? [-> Sprawdź online]",
                                "  Check again now? [-> Check online]"))
            return out
        return [
            f"{P} {verdict}",
            _t(lang,
               "  Sam nie łączę się z internetem bez Twojej zgody. Kliknij, a zapytam GitHub o numer najnowszej wersji (nic o komputerze): [-> Sprawdź online]",
               "  I do not go online without your OK. Click and I will ask GitHub for the newest version number (nothing about your PC): [-> Check online]"),
            _t(lang,
               f"  Pobierzesz ją też ze strony: [-> {SITE}]. Z Microsoft Store aktualizacje przychodzą same.",
               f"  You can also get it from the website: [-> {SITE}]. The Microsoft Store version updates itself."),
        ]

    # ── website ───────────────────────────────────────────────────────────────
    def _resp_website(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [
            _t(lang, f"{self.PREFIX} Strona PC Workman to {SITE}:",
                     f"{self.PREFIX} PC Workman's website is {SITE}:"),
            _t(lang,
               "  pobieranie (na środku i w nagłówku), poradniki i historia projektu.",
               "  downloads (middle and header), guides and the story of the project."),
            f"  [-> {SITE}]",
        ]

    # ── what can I delete ─────────────────────────────────────────────────────
    @staticmethod
    def _folder_size(path: str, budget_s: float = 1.2) -> float:
        """Bytes in a folder, stopping after budget_s seconds (a lower bound)."""
        total, end = 0, time.time() + budget_s
        try:
            for root, _dirs, files in os.walk(path):
                for f in files:
                    try:
                        total += os.path.getsize(os.path.join(root, f))
                    except OSError:
                        pass
                if time.time() > end:
                    break
        except Exception:
            pass
        return total

    def _how_much_free(self, raw: str, lang: str) -> List[str]:
        """"How much is free on C": the figure first (2026-12-18), the named
        drive or all of them."""
        import re
        low = raw.lower()
        if not re.search(r"\bile\b|how much|zostało|zostalo|left\b", low):
            return []
        m = re.search(r"\b(?:na|on|dysku|drive|dysk)\s+([a-z])\b:?", low)
        rows = []
        try:
            import psutil
            for part in psutil.disk_partitions():
                if m and part.device[:1].lower() != m.group(1):
                    continue
                try:
                    du = psutil.disk_usage(part.mountpoint)
                except Exception:
                    continue
                rows.append((part.device[:2], du.free / 1024 ** 3, du.total / 1024 ** 3))
        except Exception:
            return []
        if not rows:
            return [_t(lang, f"{self.PREFIX} Dysku {m.group(1).upper()}: teraz tu nie widzę.",
                       f"{self.PREFIX} I do not see drive {m.group(1).upper()}: here right now.")] if m else []
        say = ", ".join(_t(lang, f"{d} {f:.0f} GB z {t:.0f} GB", f"{d} {f:.0f} GB of {t:.0f} GB") for d, f, t in rows)
        return [_t(lang, f"{self.PREFIX} Wolne miejsce: {say}.", f"{self.PREFIX} Free space: {say}.")]

    def _resp_free_space(self, r: ParseResult, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        out = self._how_much_free(r.raw_text or "", lang)
        out.append(_t(lang, "  Gdzie odzyskać miejsce:", "  Where to get space back:") if out else
                   _t(lang, f"{P} Gdzie odzyskać miejsce:", f"{P} Where to get space back:"))
        try:
            import psutil
            for part in psutil.disk_partitions():
                try:
                    du = psutil.disk_usage(part.mountpoint)
                except Exception:
                    continue
                if du.percent >= 85:
                    out.append(_t(lang,
                        f"  ⚠ {part.device[:2]} zajęty w {du.percent:.0f}% (wolne {du.free / 1024**3:.0f} GB)",
                        f"  ⚠ {part.device[:2]} is {du.percent:.0f}% full ({du.free / 1024**3:.0f} GB free)"))
        except Exception:
            pass
        temp = os.environ.get("TEMP", "")
        if temp:
            gb = self._folder_size(temp) / 1024 ** 3
            if gb >= 0.2:
                out.append(_t(lang,
                    f"  • Pliki tymczasowe: co najmniej {gb:.1f} GB ({temp}) - bezpieczne do usunięcia.",
                    f"  • Temporary files: at least {gb:.1f} GB ({temp}) - safe to delete."))
        dl = os.path.join(os.path.expanduser("~"), "Downloads")
        if os.path.isdir(dl):
            gb = self._folder_size(dl) / 1024 ** 3
            if gb >= 1:
                out.append(_t(lang,
                    f"  • Pobrane: co najmniej {gb:.1f} GB - instalatory zwykle można usunąć.",
                    f"  • Downloads: at least {gb:.1f} GB - installers can usually go."))
        out.extend(self._last_cleanup_scan(lang))
        out.extend(self._disk_story(lang))
        out.append(_t(lang,
            "  • Oczyszczanie w PC Workman pokaże, ile zajmuje każda kategoria, i usunie to, co zaznaczysz: [-> Cleanup]",
            "  • Cleanup in PC Workman shows what each category holds and removes what you choose: [-> Cleanup]"))
        out.append(_t(lang,
            "  Programy, których dawno nie używasz: zapytaj 'co mogę odinstalować'.",
            "  Programs you have not used in a while: ask 'what can I uninstall'."))
        return out

    _CLEANUP_NAMES = {
        "user_temp": ("pliki tymczasowe", "temporary files"),
        "windows_temp": ("pliki tymczasowe Windows", "Windows temporary files"),
        "thumb_cache": ("miniatury", "thumbnails"),
        "error_reports": ("raporty błędów", "error reports"),
        "system_reports": ("raporty systemowe", "system reports"),
        "shader_cache": ("pamięć shaderów", "shader cache"),
        "update_cache": ("pobrane aktualizacje", "downloaded updates"),
        "delivery_opt": ("optymalizacja dostarczania", "Delivery Optimization"),
        "big_downloads": ("duże pliki w Pobranych", "big files in Downloads"),
        "recycle_bin": ("Kosz", "Recycle Bin"),
        "br_operagx": ("Opera GX", "Opera GX"),
        "steam_shaders": ("shadery gier Steam", "Steam game shaders"),
        "driver_installers": ("instalatory sterowników", "driver installers"),
        "dev_npm": ("pamięć npm", "npm cache"),
        "dev_pip": ("pamięć pip", "pip cache"),
        "dev_gradle": ("pamięć Gradle", "Gradle cache"),
    }

    def _disk_story(self, lang: str = "pl") -> List[str]:
        """The trend of the system drive (core.disk_history) and the biggest
        top-level folders from the last disk analysis (core.disk_usage)."""
        out = []
        try:
            from core import disk_history, disk_usage
            from core.cleanup import fmt_size
            drv = (os.environ.get("SystemDrive") or "C:").upper()
            t = disk_history.trend(drv)
            v = disk_history.verdict(t)
            if v == "shrinks":
                s = fmt_size(-t["per_day"], lang)
                out.append(_t(lang,
                    f"  • Na {drv} ubywa średnio {s} dziennie od {t['days']} dni; w tym tempie dysk zapełni się za około {t['full_in']} dni.",
                    f"  • {drv} loses about {s} a day for {t['days']} days; at this pace it is full in about {t['full_in']} days."))
            elif v == "steady":
                out.append(_t(lang,
                    f"  • Wolne miejsce na {drv} stoi w miejscu od {t['days']} dni, więc nic nie zapycha dysku na bieżąco.",
                    f"  • Free space on {drv} has held steady for {t['days']} days, so nothing is filling it right now."))
            r = disk_usage.last()
            if r:
                top = disk_usage.top_summary(r, 3)
                if top:
                    parts = ", ".join(f"{n} {fmt_size(sz, lang)}" for n, sz, _k in top)
                    out.append(_t(lang,
                        f"  • Najwięcej na {drv} zajmuje (ostatnia analiza): {parts}. Co to jest i co wolno ruszyć, pokaże Oczyszczanie.",
                        f"  • The most on {drv} (last analysis): {parts}. Cleanup says what each is and what may go."))
        except Exception:
            pass
        return out

    def _last_cleanup_scan(self, lang: str = "pl", max_age_s: float = 7 * 86400) -> List[str]:
        """The Cleanup page's last scan (data/cache/cleanup_scan.json), when
        it is under a week old: what it found and the three biggest items."""
        try:
            import time as _time
            from core.cleanup import last_scan, fmt_size
            s = last_scan()
            if not s or _time.time() - float(s.get("ts", 0)) > max_age_s:
                return []
            items = [(k, v) for k, v in (s.get("items") or {}).items()
                     if v.get("size") and not v.get("blocked")]
            if not items:
                return []
            items.sort(key=lambda kv: -kv[1]["size"])
            i = 1 if lang == "en" else 0

            def nm(k):
                if k in self._CLEANUP_NAMES:
                    return self._CLEANUP_NAMES[k][i]
                # br_chrome -> Chrome, app_discord -> Discord
                return k.split("_", 1)[-1].capitalize()
            top = ", ".join(f"{nm(k)} {fmt_size(v['size'], lang)}" for k, v in items[:3])
            day = _time.strftime("%d.%m", _time.localtime(s["ts"]))
            return [_t(lang,
                f"  • Ostatni skan Oczyszczania ({day}): do odzyskania {fmt_size(s.get('total', 0), lang)}. Najwięcej: {top}.",
                f"  • The last Cleanup scan ({day}): {fmt_size(s.get('total', 0), lang)} to free. Biggest: {top}.")]
        except Exception:
            return []

    # ── where to update drivers ───────────────────────────────────────────────
    def _resp_driver_update_where(self, r: ParseResult, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        gpu = ""
        try:
            from hck_gpt.data.live_sensors import get as _ls_get
            gpu = str(_ls_get("gpu_name", "") or "")
        except Exception:
            pass
        if not gpu:
            try:
                from hck_gpt.memory.user_knowledge import user_knowledge
                gpu = str((user_knowledge.get_all_hardware() or {}).get("gpu_model") or "")
            except Exception:
                gpu = ""
        g = gpu.upper()
        if "NVIDIA" in g or "GEFORCE" in g or "RTX" in g or "GTX" in g:
            gpu_line = _t(lang, "  • Karta graficzna (NVIDIA): aplikacja NVIDIA App albo nvidia.com/drivers.",
                                "  • Graphics (NVIDIA): the NVIDIA App or nvidia.com/drivers.")
        elif "AMD" in g or "RADEON" in g:
            gpu_line = _t(lang, "  • Karta graficzna (AMD): AMD Software: Adrenalin Edition.",
                                "  • Graphics (AMD): AMD Software: Adrenalin Edition.")
        elif "INTEL" in g or "ARC" in g:
            gpu_line = _t(lang, "  • Karta graficzna (Intel): Intel Driver & Support Assistant.",
                                "  • Graphics (Intel): Intel Driver & Support Assistant.")
        else:
            gpu_line = _t(lang, "  • Karta graficzna: aplikacja producenta karty.",
                                "  • Graphics: the card maker's app.")
        return [
            _t(lang, f"{P} Gdzie zaktualizować sterowniki:", f"{P} Where to update drivers:"),
            _t(lang, "  • Najprościej: Centrum sterowników. Jednym kliknięciem sprawdza Windows Update, "
                     "instaluje (z punktem przywracania) i daje linki do producenta karty i płyty.  [-> Driver Center]",
                     "  • Easiest: the Driver Center. One click checks Windows Update, installs "
                     "(with a restore point) and links the card and board makers.  [-> Driver Center]"),
            gpu_line,
            _t(lang, "  • Chipset, sieć, audio: strona producenta płyty głównej (dział Support).",
                     "  • Chipset, network, audio: the motherboard maker's support page."),
            _t(lang, "  Które sterowniki są stare, widać w Setup & Drivers: [-> Setup & Drivers]",
                     "  Which drivers are old is shown in Setup & Drivers: [-> Setup & Drivers]"),
        ]

    # ── are you an AI ─────────────────────────────────────────────────────────
    def _resp_about_assistant(self, r: ParseResult, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        online = False
        try:
            from hck_gpt.engine.hybrid_engine import hybrid_engine
            online = bool(hybrid_engine.ollama_online)
        except Exception:
            pass
        out = [
            _t(lang, f"{P} Jestem hck_GPT, asystent wbudowany w PC Workman. Nie jestem ChatGPT.",
                     f"{P} I am hck_GPT, the assistant built into PC Workman. I am not ChatGPT."),
            _t(lang, "  Działam na Twoim komputerze: rozpoznaję pytanie (słownik i mały model",
                     "  I run on your PC: I recognise the question (a vocabulary and a small"),
            _t(lang, "  uczony na pytaniach) i odpowiadam z danych, które PC Workman tu zebrał.",
                     "  trained model) and answer from the data PC Workman collected here."),
        ]
        out.append(_t(lang,
            "  Lokalne AI (Ollama) jest włączone - z niego korzystam przy luźniejszych pytaniach." if online else
            "  Przy luźniejszych pytaniach może odpowiadać model z Ollama, jeśli go wybierzesz w Ustawieniach.",
            "  Local AI (Ollama) is on - I use it for open-ended questions." if online else
            "  A model in Ollama can answer the open-ended ones, if you choose it in Settings."))
        return out

    # ── Ollama ────────────────────────────────────────────────────────────────
    def _resp_ollama_info(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """What is chosen, what is running, and the switch itself."""
        P = self.PREFIX
        try:
            from hck_gpt.engine.hybrid_engine import hybrid_engine
            st = hybrid_engine.look()
        except Exception:
            st = {"choice": "core", "running": False, "model": ""}
        on, model = st["choice"] == "ollama", st["model"]
        if on and model:
            return [_t(lang, f"{P} Wybrana jest Ollama, model {model}.", f"{P} Ollama is chosen, model {model}."),
                    _t(lang, "  Odpowiada na luźniejsze pytania. Liczby z tego komputera i każde działanie zostają w CORE.",
                             "  It answers the open-ended questions. This PC's numbers and every action stay with CORE."),
                    "  " + _btn("engine", "core", _t(lang, "Wróć do samego CORE", "Go back to CORE only"))]
        out = [_t(lang, f"{P} Wybrana jest Ollama, ale teraz odpowiada CORE.", f"{P} Ollama is chosen, but CORE answers now.") if on else
               _t(lang, f"{P} Odpowiada CORE: reguły i dane zebrane na tym komputerze.",
                        f"{P} CORE answers: rules and the data collected on this PC.")]
        if model:
            out += [_t(lang, f"  Ollama działa, model {model}. Może odpowiadać na luźniejsze pytania.",
                             f"  Ollama is running, model {model}. It can answer the open-ended questions."),
                    "  " + _btn("engine", "ollama", _t(lang, "Przełącz na Ollama", "Switch to Ollama"))]
        elif st["running"]:
            out.append(_t(lang, "  Ollama działa, ale nie ma modelu na tym komputerze. Pobierz go: ollama pull llama3.2",
                                "  Ollama is running but has no model on this PC. Get one: ollama pull llama3.2"))
        else:
            out.append(_t(lang, "  Ollamy nie widzę. Jeśli chcesz luźnych rozmów z modelem: ollama.com, potem ollama pull llama3.2",
                                "  I do not see Ollama. For open-ended talk with a model: ollama.com, then ollama pull llama3.2"))
        out.append(_t(lang, "  Modeli „cloud” nie używam, bo liczą na serwerach Ollamy.",
                            "  I do not use its \"cloud\" models: those run on Ollama's servers."))
        return out

    # ── reactions ─────────────────────────────────────────────────────────────
    def _resp_reaction(self, r: ParseResult, lang: str = "pl") -> List[str]:
        text = (r.raw_text or "").lower()
        if "co powiesz" in text:
            return [_t(lang,
                f"{self.PREFIX} Mogę powiedzieć, jak dziś pracował komputer - zapytaj 'wszystko działa?'.",
                f"{self.PREFIX} I can tell you how the PC did today - ask 'is everything fine?'.")]
        if "co to bylo" in text or "co to było" in text:
            return [_t(lang,
                f"{self.PREFIX} Jeśli coś było niejasne, zapytaj inaczej albo napisz 'co potrafisz'.",
                f"{self.PREFIX} If something was unclear, ask another way or type 'what can you do'.")]
        return [_t(lang, f"{self.PREFIX} 🙂 Pytaj śmiało dalej.",
                         f"{self.PREFIX} 🙂 Ask away.")]
