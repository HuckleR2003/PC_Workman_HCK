"""hck_gpt.responses.r_system - SystemResponses mixin (13 intent handlers).
Split out of the builder.py monolith; composed into ResponseBuilder via MRO."""
from hck_gpt.responses.common import (  # shared helpers/data
    List,
    ParseResult,
    _IDLE_PROC_NAMES,
    _followup,
    _hw_profile,
    _t,
)
from utils.win_tools import win_tool



# Task Manager display names -> exe (K14, 2026-12-07). Longest first; folded
# lowercase, Polish letters kept as typed.
_DISPLAY_NAMES = (
    ("antimalware service executable", "msmpeng.exe"),
    ("antimalware service", "msmpeng.exe"),
    ("microsoft defender", "msmpeng.exe"),
    ("windows defender", "msmpeng.exe"),
    ("desktop window manager", "dwm.exe"),
    ("menedżer okien pulpitu", "dwm.exe"),
    ("menedzer okien pulpitu", "dwm.exe"),
    ("client server runtime", "csrss.exe"),
    ("local security authority", "lsass.exe"),
    ("windows logon", "winlogon.exe"),
    ("service host", "svchost.exe"),
    ("runtime broker", "runtimebroker.exe"),
    ("windows explorer", "explorer.exe"),
    ("file explorer", "explorer.exe"),
    ("eksplorator windows", "explorer.exe"),
    ("eksplorator plików", "explorer.exe"),
    ("eksplorator plikow", "explorer.exe"),
    ("com surrogate", "dllhost.exe"),
    ("audio device graph", "audiodg.exe"),
    ("console window host", "conhost.exe"),
    ("ctf loader", "ctfmon.exe"),
    ("spooler subsystem", "spoolsv.exe"),
    ("shell experience host", "shellexperiencehost.exe"),
)

class SystemResponses:
    def _resp_processes(self, r: ParseResult, lang: str = "pl") -> List[str]:
        # 2.0.0 week 2: the first cpu_percent() of a process is always 0 and
        # the list stopped at the first 128 processes, so it showed "System,
        # Registry, smss.exe ... 0.0%". Now every process is sampled over
        # 0.4 s, copies of one program are added up, CPU is a share of the
        # whole processor, and the list is kept for "the first/second one".
        try:
            import time as _time
            import psutil
            procs = []
            for p in psutil.process_iter(["name"]):
                nm = (p.info.get("name") or "")
                if not nm or nm.lower() in _IDLE_PROC_NAMES:
                    continue
                try:
                    p.cpu_percent(None)
                    procs.append(p)
                except Exception:
                    continue
            _time.sleep(0.4)
            per: dict = {}
            mem: dict = {}
            for p in procs:
                try:
                    nm = p.info["name"]
                    per[nm] = per.get(nm, 0.0) + p.cpu_percent(None)
                    mem[nm] = mem.get(nm, 0.0) + p.memory_info().rss / 1_048_576
                except Exception:
                    continue
            ncpu = psutil.cpu_count() or 1
            top = sorted(per.items(), key=lambda kv: (-kv[1], -mem.get(kv[0], 0)))[:5]
            lines = [_t(lang, f"{self.PREFIX} Top procesy CPU teraz (pomiar 0,4 s):",
                        f"{self.PREFIX} Top CPU processes now (0.4 s sample):")]
            for i, (name, cpu) in enumerate(top, 1):
                ram = mem.get(name, 0.0)
                ram_s = f"{ram / 1024:.1f} GB" if ram >= 1024 else f"{ram:.0f} MB"
                lines.append(f"  {i}. {name[:28]:<28}  {cpu / ncpu:4.1f}% CPU   {ram_s}")
            try:
                from hck_gpt.memory.session_memory import session_memory
                session_memory.note_reference("process_list", ",".join(n for n, _c in top), "processes")
            except Exception:
                pass
            lines.append(_t(lang, "  Zapytaj np. „czy mogę zamknąć ten pierwszy” albo „co to jest drugi”.",
                            "  Ask e.g. \"can I close the first one\" or \"what is the second one\"."))
            return lines
        except Exception:
            return [_t(lang,
                       f"{self.PREFIX} Brak danych o procesach. Sprawdź: zakładka Efficiency",
                       f"{self.PREFIX} No process data. Check: Efficiency tab")]

    # Crypto miners: a name in the question is never answered with "no threats"
    # (2026-12-06, audit 2.0 K4: "jakiś dziwny proces xmrig, co to" got the
    # general "no threats" scan after 70 seconds).
    _MINERS = ("xmrig", "nbminer", "t-rex", "trex", "phoenixminer", "lolminer",
               "gminer", "teamredminer", "cpuminer", "minerd", "ethminer",
               "nanominer", "srbminer", "cgminer", "bfgminer", "xmr-stak")

    def _miner_warning(self, raw: str, lang: str) -> List[str]:
        raw = (raw or "").lower()
        name = next((m for m in self._MINERS if m in raw), None)
        if not name:
            return []
        running = []
        try:
            import psutil
            for p in psutil.process_iter(["name", "exe", "pid"]):
                n = (p.info.get("name") or "").lower()
                if name.replace("-", "") in n.replace("-", ""):
                    running.append((p.info.get("name"), p.info.get("exe") or "?", p.info.get("pid")))
        except Exception:
            pass
        lines = [_t(lang,
            f"{self.PREFIX} ⚠ {name} to koparka kryptowalut: zamienia Twój procesor albo kartę graficzną w maszynę do zarabiania dla kogoś.",
            f"{self.PREFIX} ⚠ {name} is a cryptocurrency miner: it turns your CPU or graphics card into a money-making machine for someone.")]
        if running:
            for nm, exe, pid in running[:3]:
                lines.append(_t(lang, f"  Działa teraz: {nm} (PID {pid}), plik: {exe}",
                                      f"  Running now: {nm} (PID {pid}), file: {exe}"))
        else:
            lines.append(_t(lang, "  Teraz nie widzę go wśród uruchomionych procesów.",
                                  "  I do not see it among the running processes right now."))
        lines += [
            _t(lang, "  Jeśli nie instalowałeś go sam, traktuj go jak szkodliwy program:",
                     "  If you did not install it yourself, treat it as malware:"),
            _t(lang, "  1. Zabezpieczenia Windows → Ochrona przed wirusami → Opcje skanowania → Pełne skanowanie.",
                     "  1. Windows Security → Virus & threat protection → Scan options → Full scan."),
            _t(lang, "  2. Sprawdź Autostart i Harmonogram zadań: koparki zwykle wracają po restarcie.  [-> Startup Manager]",
                     "  2. Check Startup and Task Scheduler: miners usually come back after a restart.  [-> Startup Manager]"),
            _t(lang, "  3. Zmień hasła z innego urządzenia, jeśli plik przyszedł z nieznanego źródła.",
                     "  3. Change passwords from another device if the file came from an unknown source."),
        ]
        return lines

    def _resp_virus_check(self, r: ParseResult, lang: str = "pl") -> List[str]:
        # Powered by the Process Suspect Guard engine: author (Authenticode)
        # verification + typosquat/homoglyph detection + masquerade checks.
        miner = self._miner_warning(r.raw_text, lang)
        if miner:
            return miner
        # A named process ("czy svchost to wirus", "is xyz.exe safe") gets the
        # answer about that process, not a general scan (2026-12-06, K4).
        import re as _re
        raw = (r.raw_text or "").lower()
        if _re.search(r"[\w\-]+\.exe", raw) or self._running_named(raw):
            try:
                return self._resp_process_identity(r, lang)
            except Exception:
                pass
        try:
            from core.process_guard import process_guard as _guard
        except Exception:
            return [_t(lang,
                       f"{self.PREFIX} Nie mogę teraz uruchomić skanera.",
                       f"{self.PREFIX} Cannot run the security scanner right now.")]

        # The signature check of unknown programs takes ~30 s on the first run
        # (then it is cached). The chat does not wait for it: after 2.5 s the
        # quick scan answers and the deep one finishes in the background
        # (2026-12-06, audit 2.0 K5).
        import concurrent.futures as _cf
        global _GUARD_POOL
        try:
            _GUARD_POOL
        except NameError:
            _GUARD_POOL = _cf.ThreadPoolExecutor(max_workers=1, thread_name_prefix="hck-guard")
        deep_pending = False
        fut = _GUARD_POOL.submit(_guard.scan_summary, True)
        try:
            summary = fut.result(timeout=2.5)
        except Exception:
            deep_pending = True
            summary = _guard.scan_summary(deep=False)
        counts  = summary["counts"]
        threats = summary["threats"]

        if threats:
            lines = [_t(lang,
                f"{self.PREFIX} ⚠ Process Suspect Guard - wykryto zagrożenia!",
                f"{self.PREFIX} ⚠ Process Suspect Guard - threats detected!")]
            for f in threats[:6]:
                lines.append(f"  {f.name}  (risk {f.score}/100)")
                for rl in f.reason_lines(lang)[:2]:
                    lines.append(f"     {rl}")
                if f.publisher:
                    lines.append(_t(lang, f"     Autor: {f.publisher}",
                                          f"     Author: {f.publisher}"))
            lines.append(_t(lang,
                "  → Optimization → ANTIVIRUS: zawieś / zakończ / dodaj do zaufanych.",
                "  → Optimization → ANTIVIRUS: suspend / kill / trust."))
            lines.append(_followup("security", lang))
            return lines

        lines = [_t(lang,
            f"{self.PREFIX} ✓ Skan bezpieczeństwa - brak zagrożeń.",
            f"{self.PREFIX} ✓ Security scan - no threats found.")]
        if deep_pending:
            lines.append(_t(lang,
                "  Sprawdziłem nazwy i lokalizacje procesów. Podpisy autorów sprawdzam jeszcze w tle (ok. pół minuty): zapytaj ponownie za chwilę.",
                "  I checked process names and locations. Author signatures are still being checked in the background (about half a minute): ask again in a moment."))
        else:
            lines.append(_t(lang,
                "  Zweryfikowałem autorów (podpisy), nazwy i lokalizacje procesów.",
                "  Verified process authors (signatures), names and locations."))
        n_caution = counts.get("caution", 0)
        if n_caution:
            lines.append(_t(lang,
                f"  {n_caution} proces(y) warte uwagi (nie groźne) - szczegóły w ANTIVIRUS.",
                f"  {n_caution} process(es) worth a look (not dangerous) - see ANTIVIRUS."))
        lines.append(_followup("security", lang))
        return lines

    def _resp_unnecessary_programs(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            import psutil
        except Exception:
            return [_t(lang,
                       f"{self.PREFIX} Brak dostępu do procesów.",
                       f"{self.PREFIX} Cannot read process list.")]

        running_names: list[str] = []
        try:
            for proc in psutil.process_iter(["name", "memory_info"]):
                try:
                    n = (proc.info.get("name") or "").lower()
                    if n:
                        running_names.append(n)
                except Exception:
                    continue
        except Exception:
            pass

        found_bloat: list[str] = []
        for name in running_names:
            if name in self._BACKGROUND_BLOAT:
                found_bloat.append(name)

        header = _t(lang,
                    f"{self.PREFIX} Programy działające w tle:",
                    f"{self.PREFIX} Background program check:")

        if not found_bloat:
            return [
                header,
                _t(lang,
                   "  ✓ Żadnych znanych zbędnych procesów w tle.",
                   "  ✓ No known unnecessary background apps detected."),
                _t(lang,
                   "  Możesz sprawdzić dalej: zakładka Efficiency -> lista procesów.",
                   "  You can dig deeper: Efficiency tab -> full process list."),
            ]

        lines = [
            header,
            _t(lang,
               f"  Znaleziono {len(found_bloat)} zbędnych procesów:",
               f"  Found {len(found_bloat)} potentially unnecessary programs:"),
        ]
        for b in found_bloat[:8]:
            lines.append(f"  - {b}")
        lines.append(_t(lang,
                        "  Możesz je wyłączyć ze startu: Start -> Menedżer zadań -> Autostart.",
                        "  Disable from startup: Start -> Task Manager -> Startup apps."))
        return lines

    def _resp_process_info(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """What is this program: the card every process list shows."""
        name = self._named_process((r.raw_text or "").lower())
        if name:
            return self._what_is_lines(name, "", lang) + [_followup("process", lang)]
        if lang == "en":
            return [
                f"{self.PREFIX} Which program do you mean?",
                "  Give me its name, for example: what is searchhost.exe",
                "  You can also point at any process in the program: its card says what it is.",
                _followup("process", lang),
            ]
        return [
            f"{self.PREFIX} O który program pytasz?",
            "  Podaj nazwę, na przykład: co to jest searchhost.exe",
            "  Możesz też najechać na dowolny proces w programie: karta powie, co to jest.",
            _followup("process", lang),
        ]

    def _what_is_lines(self, name: str, path: str, lang: str) -> List[str]:
        from core.what_is import look
        c = look(name, path, lang)
        head = c["title"] + (f" ({c['exe']})" if c["exe"].lower() != c["title"].lower() else "")
        return [f"{self.PREFIX} {head}" + (f", {c['vendor']}:" if c["vendor"] else ":"),
                *(f"  {x}" for x in (c["what"], c["verdict"]) if x)]

    def _named_process(self, raw: str) -> str:
        """The program a question names, "" when it names none. Remembered as
        "it" for the next question ("czy mogę go wyłączyć?")."""
        import re as _re
        name, lib = "", {}
        if _re.search(r"\bgr[aęe]\b|\bgame\b", raw):
            try:
                from core.game_library import by_title
                g = by_title(raw)
                if g:
                    return g["exe"][0]
            except Exception:
                pass
        try:
            from hck_gpt.process_library import process_library as _pl
            lib = _pl.processes
        except Exception:
            pass
        # Names with spaces first ("pc workman hck.exe", "stardew valley.exe"):
        # the pattern below stops at a space, so "czym jest PC Workman
        # HCK.exe" was read as "hck.exe" and PC Workman came out unknown
        # (2026-11-28). The longest library name found in the text wins.
        spaced = [k for k in lib if " " in k and k in raw]
        if spaced:
            name = max(spaced, key=len)
        if not name:
            match = _re.search(r'[\w\-.]+\.exe', raw)
            name = match.group(0) if match else ""
        if not name:                        # "co to conhost"
            _WIN_PROCS = {
                "svchost", "csrss", "lsass", "winlogon", "services", "smss",
                "conhost", "dwm", "ntoskrnl", "explorer", "taskhostw",
                "msiexec", "werfault", "searchindexer", "spoolsv",
                "audiodg", "runtimebroker", "settingssynchost",
            }
            hit = next((w for w in sorted(_WIN_PROCS) if w in raw), None)
            name = hit + ".exe" if hit else ""
        if not name:
            # any running program named without ".exe" ("co to msmpeng")
            name = self._running_named(raw) or ""
        if not name:
            # not running: the library still knows many programs ("co to teams")
            for w in _re.findall(r"[a-z0-9_.-]{3,}", raw):
                if w in ("jest", "czym", "proces", "procek", "program", "what", "this", "process", "safe", "that", "the", "bezpieczny", "ten"):
                    continue
                name = next((k for k in lib if k.rsplit(".exe", 1)[0] == w or k.startswith(w)), "")
                if name:
                    break
        if name:
            try:
                from hck_gpt.memory.session_memory import session_memory
                session_memory.note_reference("process", name, "process_identity")
            except Exception:
                pass
        return name

    def _resp_startup_check(self, r: ParseResult, lang: str = "pl") -> List[str]:
        # the state Windows keeps, one reader for the whole program: an entry
        # that is switched off is not counted or recommended (2026-12-18)
        from core import startup_state as st
        ents = st.read()
        if ents is None:
            return [_t(lang,
                       f"{self.PREFIX} Nie mogę odczytać wpisów startowych.",
                       f"{self.PREFIX} Can't read startup entries.")]
        on = st.on(ents)
        total, off = len(on), len(ents) - len(on)
        worth = st.worth_off(ents)
        if total <= 4:
            verdict = _t(lang, "✓ Bardzo dobry autostart.", "✓ Very clean startup.")
        elif not worth:
            verdict = _t(lang, "✓ W porządku: nic z tego nie trzeba wyłączać.", "✓ Fine: none of these needs switching off.")
        elif total <= 8:
            verdict = _t(lang, "Umiarkowany autostart - da się zoptymalizować.", "Moderate startup - could be trimmed.")
        else:
            verdict = _t(lang, "⚠ Za dużo elementów startowych - spowolnienie boot.", "⚠ Too many startup items - boot is slower.")

        lines = [_t(lang,
                    f"{self.PREFIX} Programy, które startują z Windows: {total}" + (f" (wyłączone: {off})" if off else ""),
                    f"{self.PREFIX} Programs that start with Windows: {total}" + (f" (switched off: {off})" if off else ""))]
        lines.append(f"  {verdict}")
        for key, pl, en, most in (("high", "Wysoki wpływ", "High impact", 4),
                                  ("medium", "Średni wpływ", "Medium impact", 4),
                                  ("low", "Niski wpływ", "Low impact", 3)):
            names = [st.clean(e.get("name")) for e in on if (e.get("impact") or "low") == key]
            if names:
                tail = "..." if len(names) > most else ""
                lines.append(f"  {_t(lang, pl, en)} ({len(names)}): {', '.join(names[:most])}{tail}")
        if worth:
            names = ", ".join(st.clean(e.get("name")) for e in worth[:3])
            lines.append(_t(lang, f"  Warte wyłączenia: {names}", f"  Worth switching off: {names}"))
        lines.append("")
        lines.append(_t(lang,
                        "  💬 Przejdź do Menadżera  [-> Startup Manager]   ·   lub napisz, co wyłączyć",
                        "  💬 Open the Manager  [-> Startup Manager]   ·   or tell me what to disable"))
        lines.append(_t(lang,
                        "  Wszystko, co wyłączysz, bezpiecznie włączysz z powrotem w zakładce Disabled.",
                        "  Anything you disable can be safely switched back on in the Disabled tab."))
        return lines

    def _resp_startup_safety(self, r: ParseResult, lang: str = "pl") -> List[str]:
        raw = (r.raw_text or "").lower()

        matched_slug = None
        matched_data = None
        for slug, data in self._STARTUP_SAFETY_KB.items():
            if slug in raw:
                matched_slug = slug
                matched_data = data
                break

        if matched_data:
            safe, reason_pl, reason_en = matched_data
            if safe is True:
                verdict = _t(lang, "✓ Bezpieczne do wyłączenia ze startu:", "✓ Safe to disable from startup:")
            elif safe is False:
                verdict = _t(lang, "⚠ Lepiej zostawić włączone:", "⚠ Better to keep enabled:")
            else:
                verdict = _t(lang, "➤ Zależy od użycia:", "➤ Depends on your usage:")
            reason = reason_en if lang == "en" else reason_pl
            return [
                _t(lang,
                   f"{self.PREFIX} Autostart - {matched_slug}:",
                   f"{self.PREFIX} Startup - {matched_slug}:"),
                f"  {verdict}",
                f"  {reason}",
                _t(lang,
                   "  Zarządzaj tym i innymi wpisami  [-> Startup Manager]",
                   "  Manage this and other startup entries  [-> Startup Manager]"),
                _followup("startup", lang),
            ]

        # No specific program matched - general guide
        if lang == "en":
            return [
                f"{self.PREFIX} Startup program safety guide:",
                "  ✓ Safe to disable:  Chrome, Firefox, Spotify, Discord, Steam, game launchers",
                "  ➤ Depends on use:   OneDrive, Teams, Zoom - disable if not used daily",
                "  ⚠ Keep enabled:     security software, audio/GPU drivers, system services",
                "  Rule: if you can launch it manually when you need it - disable it at boot.",
                "  💬 See all your startup entries  [-> Startup Manager]",
                _followup("startup", lang),
            ]
        return [
            f"{self.PREFIX} Poradnik - co wyłączyć ze startu:",
            "  ✓ Bezpieczne:    Chrome, Firefox, Spotify, Discord, Steam, launchery gier",
            "  ➤ Zależy:        OneDrive, Teams, Zoom - wyłącz jeśli nie używasz codziennie",
            "  ⚠ Zostaw:        antywirus, sterowniki audio/GPU, usługi systemowe",
            "  Zasada: jeśli możesz uruchomić ręcznie - nie potrzebuje startować z Windows.",
            "  💬 Przejrzyj wszystkie wpisy  [-> Startup Manager]",
            _followup("startup", lang),
        ]

    def _resp_system_risk(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Ranks current system state by risk level across performance,
        security and stability dimensions. Inspired by: 'which recent system
        changes are creating the highest performance, security, or stability risk?'
        """
        from hck_gpt.context.system_context import system_context
        from hck_gpt.memory.user_knowledge  import user_knowledge
        snap    = system_context.snapshot()
        hw      = user_knowledge.get_all_hardware()
        profile = _hw_profile(hw)

        # risks: list of (level, message) - level 3=high, 2=medium, 1=info
        risks: list[tuple[int, str]] = []

        cpu = float(snap.get("cpu_pct", 0) or 0)
        ram = float(snap.get("ram_pct", 0) or 0)

        # ── Performance ───────────────────────────────────────────────────────
        if cpu > 85:
            risks.append((3, _t(lang,
                f"🔴 CPU {cpu:.0f}% - ryzyko throttlingu i spowolnień (wydajność)",
                f"🔴 CPU {cpu:.0f}% - throttle and slowdown risk (performance)")))
        elif cpu > 70:
            risks.append((2, _t(lang,
                f"🟡 CPU {cpu:.0f}% - podwyższone obciążenie, mały margines",
                f"🟡 CPU {cpu:.0f}% - elevated load, low headroom")))

        if ram > 85:
            risks.append((3, _t(lang,
                f"🔴 RAM {ram:.0f}% - system może używać pagefile (stabilność/wydajność)",
                f"🔴 RAM {ram:.0f}% - system may be swapping to pagefile (stability/performance)")))
        elif ram > 70:
            risks.append((2, _t(lang,
                f"🟡 RAM {ram:.0f}% - mało wolnej pamięci, reaguj przy 85%+",
                f"🟡 RAM {ram:.0f}% - low free memory headroom, act at 85%+")))

        if snap.get("cpu_throttled"):
            risks.append((3, _t(lang,
                "🔴 CPU throttluje - moc ograniczona (przegrzanie / power limit) (stabilność)",
                "🔴 CPU throttling - power is being limited (heat or power limit) (stability)")))

        # ── Disk space ────────────────────────────────────────────────────────
        try:
            import psutil
            for p in psutil.disk_partitions(all=False):
                if "remote" in (p.opts or "").lower():
                    continue
                try:
                    u = psutil.disk_usage(p.mountpoint)
                    if u.percent > 90:
                        free_gb = round(u.free / 1_073_741_824, 1)
                        risks.append((3, _t(lang,
                            f"🔴 Dysk {p.device}: {u.percent:.0f}% pełny ({free_gb} GB wolne) - ryzyko awarii zapisu (stabilność)",
                            f"🔴 Drive {p.device}: {u.percent:.0f}% full ({free_gb} GB free) - write failure risk (stability)")))
                    elif u.percent > 80:
                        risks.append((2, _t(lang,
                            f"🟡 Dysk {p.device}: {u.percent:.0f}% zajęty - zacznij zwalniać miejsce",
                            f"🟡 Drive {p.device}: {u.percent:.0f}% used - start freeing space")))
                except Exception:
                    pass
        except Exception:
            pass

        # ── Startup count ─────────────────────────────────────────────────────
        try:
            from core.startup_state import on as _startup_on
            startup_count = len(_startup_on())        # only what really starts
            if startup_count > 12:
                risks.append((2, _t(lang,
                    f"🟡 Autostart: {startup_count} wpisów - zbędne tło + wolniejszy boot (wydajność)",
                    f"🟡 Startup: {startup_count} entries - background bloat + slower boot (performance)")))
            elif startup_count > 8:
                risks.append((1, _t(lang,
                    f"ℹ Autostart: {startup_count} wpisów - warto przejrzeć  [-> Startup Manager]",
                    f"ℹ Startup: {startup_count} entries - worth reviewing  [-> Startup Manager]")))
        except Exception:
            pass

        # ── Hardware profile ──────────────────────────────────────────────────
        if profile["ram_very_low"]:
            risks.append((3, _t(lang,
                f"🔴 RAM: tylko {profile['ram_gb']:.0f} GB - krytycznie mało dla nowoczesnych systemów",
                f"🔴 RAM: only {profile['ram_gb']:.0f} GB - critically low for modern workloads")))
        elif profile["ram_low"] and ram > 60:
            risks.append((2, _t(lang,
                f"🟡 RAM: {profile['ram_gb']:.0f} GB + {ram:.0f}% zajęte - bardzo mały margines",
                f"🟡 RAM: {profile['ram_gb']:.0f} GB + {ram:.0f}% used - very low margin")))
        if profile["is_hdd"]:
            risks.append((1, _t(lang,
                "ℹ HDD wykryty - wolniejszy dysk to systemowe spowolnienie przy każdej operacji na plikach",
                "ℹ HDD detected - slower disk causes system-wide slowdowns during file operations")))

        # ── Security ─────────────────────────────────────────────────────────
        try:
            import psutil
            from hck_gpt.process_library import process_library as _lib
            _SUSPICIOUS_KW = {"xmrig", "cpuminer", "nicehash", "minerd", "cgminer"}
            susp: list[str] = []
            checked = 0
            for proc in psutil.process_iter(["name"]):
                try:
                    nm = (proc.info.get("name") or "").lower()
                    base = nm.replace(".exe", "")
                    if any(kw in base for kw in _SUSPICIOUS_KW):
                        susp.append(nm)
                    else:
                        info = _lib.get_process_info(nm)
                        if info and info.get("safety") in ("suspicious", "unsafe"):
                            susp.append(nm)
                    checked += 1
                    if checked >= 120:
                        break
                except Exception:
                    continue
            if susp:
                names = ", ".join(susp[:3])
                risks.append((3, _t(lang,
                    f"🔴 Bezpieczeństwo: {len(susp)} podejrzanych procesów ({names}) - sprawdź natychmiast",
                    f"🔴 Security: {len(susp)} suspicious process(es) ({names}) - check immediately")))
        except Exception:
            pass

        # ── Sort descending by risk level ─────────────────────────────────────
        risks.sort(key=lambda x: x[0], reverse=True)

        header = _t(lang,
            f"{self.PREFIX} Analiza ryzyka systemu:",
            f"{self.PREFIX} System risk assessment:")
        lines = [header]

        if not risks:
            lines.append(_t(lang,
                "  ✅ Nie znaleziono aktywnych ryzyk. System wygląda zdrowo.",
                "  ✅ No active risks found. System looks healthy."))
        else:
            lines.append(_t(lang,
                f"  Wykryto {len(risks)} czynnik(ów) ryzyka - od najwyższego:",
                f"  Found {len(risks)} risk factor(s) - ranked highest first:"))
            for _, msg in risks[:6]:
                lines.append(f"  {msg}")

        lines.append("")
        lines.append(_t(lang,
            "  💬 Wpisz 'przyspiesz komputer' po plan naprawy  ·  'zdrowie systemu' po pełną diagnozę",
            "  💬 Type 'speed up pc' for a fix plan  ·  'health check' for full diagnostics"))
        lines.append(_followup("health", lang))
        return lines

    def _resp_driver_status(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """The drivers that matter, judged calmly (2026-11-17): graphics by
        date, the platform by its newest real date, RAM through the BIOS.
        Same report as the last step of the optimization guide. The old
        list led with "NVIDIA Virtual Audio Device · 33m old"."""
        try:
            from core.component_check import drivers
            return [_t(lang, f"{self.PREFIX} Sterowniki kluczowych podzespołów:",
                       f"{self.PREFIX} Drivers of the key components:")] + drivers(lang)
        except Exception:
            pass
        return self._driver_status_wmi(r, lang)

    def _driver_status_wmi(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Fallback: GPU/display/audio drivers with dates via PowerShell/WMI."""
        import subprocess, datetime

        lines = [_t(lang,
            f"{self.PREFIX} Status sterowników (kluczowe):",
            f"{self.PREFIX} Driver status (key drivers):")]

        # Query via PowerShell - fastest way to get driver dates on Windows
        ps_cmd = (
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-WmiObject Win32_PnPSignedDriver | "
            "Where-Object {$_.DeviceName -match 'Display|VGA|NVIDIA|AMD|Radeon|Intel.*Graphics|"
            "Audio|Sound|High Definition|Ethernet|Wi-Fi|Wireless'} | "
            "Select-Object DeviceName,DriverVersion,DriverDate | "
            "ConvertTo-Json"
        )
        try:
            result = subprocess.run(
                [win_tool("powershell"), "-NoProfile", "-Command", ps_cmd],
                capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=8
            )
            import json as _json
            raw = result.stdout.strip()
            if not raw:
                raise ValueError("empty")
            data = _json.loads(raw)
            if isinstance(data, dict):
                data = [data]

            now = datetime.datetime.now()
            for drv in data[:8]:
                name    = (drv.get("DeviceName")    or "?")[:40]
                version = (drv.get("DriverVersion") or "?")[:20]
                date_raw = drv.get("DriverDate") or ""

                # WMI DriverDate format: "20231005000000.000000-000"
                age_str = "?"
                color   = ""
                try:
                    # ConvertTo-Json returns "/Date(ms)/", not YYYYMMDD: the
                    # shared parser handles both (see core.hardware_detector)
                    from core.hardware_detector import parse_cim_date
                    dt = parse_cim_date(date_raw)
                    if dt is None:
                        raise ValueError(date_raw)
                    months = (now - dt).days // 30
                    age_str = f"{months}m"
                    if months < 6:
                        color = "✓"
                    elif months < 18:
                        color = "!"
                    else:
                        color = "⚠"
                except Exception:
                    color = " "

                lines.append(f"  {color} {name[:38]}")
                lines.append(f"    ver {version}  ·  {age_str} old")
        except Exception:
            lines.append(_t(lang,
                "  Nie udało się pobrać listy sterowników przez PowerShell.",
                "  Could not retrieve driver list via PowerShell."))
            lines.append(_t(lang,
                "  Sprawdź ręcznie: Start -> Menedżer urządzeń",
                "  Check manually: Start -> Device Manager"))

        lines.append("")
        lines.append(_t(lang,
            "  ⚠ = starszy niż 18 mies.  !  = 6-18 mies.  ✓ = świeży (<6 mies.)",
            "  ⚠ = older than 18 months  !  = 6-18 months  ✓ = recent (<6 months)"))
        lines.append(_t(lang,
            "  Zaktualizuj sterowniki GPU w: NVIDIA GeForce Experience / AMD Software",
            "  Update GPU drivers in: NVIDIA GeForce Experience / AMD Software"))
        return lines

    def _resp_process_identity(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Checks if a named .exe is part of Windows, a known app, or suspicious.
        Uses the process_library and a Windows system path check.
        """

        raw = (r.raw_text or "").lower()
        miner = self._miner_warning(raw, lang)
        if miner:
            return miner

        proc_name = self._named_process(raw)
        if not proc_name:
            if lang == "en":
                return [
                    f"{self.PREFIX} Which process do you want me to check?",
                    "  Include the .exe name, e.g.: 'is conhost.exe safe'",
                    "  or: 'what is werfault.exe'",
                ]
            return [
                f"{self.PREFIX} Który proces chcesz sprawdzić?",
                "  Podaj nazwę .exe, np.: 'czy conhost.exe jest bezpieczny'",
                "  lub: 'co to jest werfault.exe'",
            ]

        # ── Process Suspect Guard: author (signature) + typosquat + masquerade ──
        exe = ""
        pid = None
        try:
            import psutil
            for proc in psutil.process_iter(["name", "exe", "pid"]):
                try:
                    if (proc.info.get("name") or "").lower() == proc_name.lower():
                        exe = proc.info.get("exe") or ""
                        pid = proc.info.get("pid")
                        break
                except Exception:
                    continue
        except Exception:
            pass

        try:
            from core.process_guard import process_guard as _guard
            f = _guard.analyze(proc_name, exe=exe, pid=pid, deep=bool(exe))
        except Exception:
            f = None

        if f is None:
            return [_t(lang,
                f"{self.PREFIX} Nie mogę teraz sprawdzić {proc_name}.",
                f"{self.PREFIX} Cannot check {proc_name} right now.")]

        _icon = {"trusted": "✓", "unknown": "❓", "caution": "ℹ",
                 "suspicious": "⚠", "danger": "🔴"}.get(f.verdict, "❓")
        _label = {
            "trusted":    _t(lang, "Zaufany - wszystko się zgadza.",
                                    "Trusted - everything checks out."),
            "unknown":    _t(lang, "Nieznany - brak danych, ale i brak sygnałów zagrożenia.",
                                    "Unknown - no data, but no threat signals either."),
            "caution":    _t(lang, "Wart uwagi.", "Worth watching."),
            "suspicious": _t(lang, "Podejrzany - sprawdź uważnie.",
                                    "Suspicious - review carefully."),
            "danger":     _t(lang, "Niebezpieczny - reaguj.",
                                    "Dangerous - take action."),
        }.get(f.verdict, "")

        lines = self._what_is_lines(proc_name, exe, lang)
        game = None
        if f.verdict == "unknown":
            try:
                from core.game_library import known
                game = known(proc_name)
            except Exception:
                pass
        if game:                # "Unknown to the program" under the name of the game said the opposite
            lines.append(_t(lang, "  Gra z mojej biblioteki. Plik sprawdzę dokładnie, gdy będzie uruchomiona.",
                            "  A game from my library. I check the file itself when it is running."))
        else:
            lines.append(f"  {_icon} {_label}  (risk {f.score}/100)")
            for rl in f.reason_lines(lang):
                lines.append(f"  {rl}")
        if exe:
            lines.append(_t(lang, f"  Lokalizacja: {exe}", f"  Location: {exe}"))
        else:
            lines.append(_t(lang,
                "  (Proces nie jest teraz uruchomiony - sprawdzenie po samej nazwie.)",
                "  (Process not running right now - name-only check.)"))
        lines.append(_followup("security", lang))
        return lines

    def _resp_stale_apps(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """What can I uninstall: long unused programs, the biggest first
        (core/unused_programs.py). The full list opens in its window."""
        from core import unused_programs as up
        data = up.quick()
        s = up.summary(data)
        if not s["count"]:
            return self._no_data("stale_apps", lang,
                _t(lang, "brak dostępu do listy programów", "no access to the list of programs"))
        rows = s["stale"]
        if rows:
            size = up.size_text(s["bytes"], lang)
            lines = [_t(lang,
                f"{self.PREFIX} Nieużywane od 3 miesięcy: {len(rows)}. Razem zajmują {size}.",
                f"{self.PREFIX} Not used for 3 months: {len(rows)}. Together they take {size}.")]
        else:
            rows = sorted(data["rows"], key=lambda x: -(x["bytes"] or 0))
            lines = [_t(lang,
                f"{self.PREFIX} Nie widzę programów nieużywanych od 3 miesięcy. Najwięcej miejsca zajmują:",
                f"{self.PREFIX} I see no program unused for 3 months. These take the most space:")]
        for x in rows[:6]:
            lines.append(f"  - {x['name'][:44]}: {up.size_text(x['bytes'], lang)}, {up.last_text(x, s['since'], lang)}")
        if s["kept"]:
            lines.append(_t(lang, f"  Zostawione przez Ciebie: {len(s['kept'])}, tych nie doradzam.",
                            f"  Kept by you: {len(s['kept'])}, I do not bring these up."))
        if s["stale"] and s["since"]:
            since = s["since"].strftime("%d.%m.%Y")
            lines.append(_t(lang,
                f"  Zapisy użycia mam od {since}. Nie wszystko w nich widać, więc sprawdź, zanim usuniesz.",
                f"  My usage records start on {since}. They do not show everything, so check before you remove."))
        from hck_gpt.actions import button
        lines.append("  " + button("programs", "last", _t(lang, "Pokaż całą listę", "Show the whole list")))
        return lines

    def _resp_startup_slowdown(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Enhanced startup analysis - ranks startup entries by likely boot impact,
        measures current startup program count and gives actionable prioritization.
        """
        from core import startup_state as st

        lines = [_t(lang,
            f"{self.PREFIX} Co zwalnia uruchamianie komputera:",
            f"{self.PREFIX} What slows down your PC startup:")]
        ents = st.read()
        if ents is None:
            return self._no_data("startup_slowdown", lang,
                _t(lang, "brak dostępu do listy autostartu", "no access to the startup list"))
        on = st.on(ents)
        total, off = len(on), len(ents) - len(on)
        if total <= 4:
            verdict = _t(lang, "✓ Bardzo czysty autostart.", "✓ Very clean startup.")
        elif total <= 8:
            verdict = _t(lang, "! Umiarkowany - można skrócić czas boot.", "! Moderate - boot time can be reduced.")
        else:
            verdict = _t(lang, "⚠ Dużo wpisów - boot jest wyraźnie wolniejszy.", "⚠ Many entries - boot is noticeably slower.")
        lines.append(f"  {verdict}  " + _t(lang, f"(włączone: {total}, wyłączone: {off})", f"(on: {total}, off: {off})"))

        worth = st.worth_off(ents)
        if worth:
            lines.append(_t(lang, "  Największy wpływ (sugeruj wyłączyć):", "  Highest impact (suggest disabling):"))
            for e in worth[:6]:
                lines.append(f"  {'🔴' if e.get('impact') == 'high' else '🟡'} {st.clean(e.get('name'))}")
        else:
            lines.append(_t(lang, "  Żaden włączony wpis nie spowalnia startu na tyle, żeby go wyłączać.",
                            "  No entry that is on slows the start enough to switch it off."))

        lines.append("")
        lines.append(_t(lang,
            "  💬 Zarządzaj wpisami  [-> Startup Manager]",
            "  💬 Manage entries  [-> Startup Manager]"))
        lines.append(_followup("startup", lang))
        return lines

    def _resp_process_deep_dive(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            import psutil
            target = None
            ent = getattr(r, "entities", None) or {}
            wanted = str(ent.get("process", "") or "").lower()
            procs = []
            for p in psutil.process_iter(["name", "cpu_percent", "memory_info",
                                          "num_threads", "create_time"]):
                try:
                    procs.append(p)
                except Exception:
                    continue
            if wanted:
                target = next((p for p in procs
                               if wanted in (p.info.get("name") or "").lower()), None)
            if target is None:
                live = [p for p in procs
                        if (p.info.get("name") or "").lower() not in _IDLE_PROC_NAMES]
                target = max(live, key=lambda p: p.info.get("cpu_percent") or 0,
                             default=None)
            if target is None:
                raise RuntimeError
            import time as _tm
            nm  = target.info.get("name") or "?"
            cpu = target.info.get("cpu_percent") or 0
            ram = (target.info.get("memory_info").rss / (1024**2)
                   if target.info.get("memory_info") else 0)
            thr = target.info.get("num_threads") or 0
            up  = (_tm.time() - (target.info.get("create_time") or _tm.time())) / 60
            lines = [_t(lang, f"{self.PREFIX} Pod lupą: {nm}",
                              f"{self.PREFIX} Deep dive: {nm}")]
            lines.append(f"  CPU {cpu:.1f}% · RAM {ram:.0f} MB · "
                         + _t(lang, f"wątki {thr} · działa {up:.0f} min",
                                    f"threads {thr} · running {up:.0f} min"))
            try:
                from hck_gpt.process_library import process_library
                info = process_library.get(nm.lower())
                if info and info.get("description"):
                    lines.append(f"  ℹ {info['description'][:90]}")
            except Exception:
                pass
            lines.append(_t(lang, "  Tożsamość: napisz 'czy to wirus " + nm + "'",
                                  "  Identity: type 'is " + nm + " a virus'"))
            return lines
        except Exception:
            return [_t(lang,
                f"{self.PREFIX} Nie złapałem procesu do analizy - spróbuj 'top procesy'.",
                f"{self.PREFIX} Couldn't grab a process to analyse - try 'top processes'.")]

    @staticmethod
    def _running_named(raw: str) -> str:
        """A running program the message names without ".exe", Polish endings
        allowed: "opere" -> opera.exe, "discorda" -> discord.exe (2026-11-17)."""
        import re
        # Task Manager shows display names, not exe names (K14, 2026-12-07:
        # "antimalware service executable" matched services.exe on "service")
        folded = " ".join(re.findall(r"[a-ząćęłńóśźż0-9]+", raw.lower()))
        for alias, exe in _DISPLAY_NAMES:
            if alias in folded:
                return exe
        words = [w for w in re.findall(r"[a-ząćęłńóśźż0-9]+", raw) if len(w) >= 4]
        skip = {"zamknac", "zamknąć", "wylaczyc", "wyłączyć", "moge", "mogę", "czy",
                "close", "program", "proces", "aplikacje", "aplikację", "teraz",
                # generic words of display names, never a process on their own
                "service", "services", "usluga", "usługa", "executable", "windows", "host"}
        words = [w for w in words if w not in skip]
        if not words:
            return ""
        try:
            import psutil
            names = {(p.info.get("name") or "").lower() for p in psutil.process_iter(["name"])}
        except Exception:
            return ""
        for w in words:
            stem = w[:-1] if len(w) > 4 else w
            for n in sorted(names):
                base = n.rsplit(".exe", 1)[0]
                if len(base) >= 4 and (base.startswith(stem) or w.startswith(base)):
                    return n
        return ""

    # Windows processes the user may end: Windows starts them again when
    # needed (K13, 2026-12-07). Everything else in SYSTEM_CRITICAL keeps the
    # "do not close" answer.
    _RESTARTABLE = {
        "explorer.exe": (
            "To pulpit, pasek zadań i okna folderów. Najlepiej uruchomić go ponownie: Menedżer zadań, "
            "Eksplorator Windows, Uruchom ponownie. Samo zakończenie zostawi pusty ekran, dopóki go nie uruchomisz.",
            "It is the desktop, the taskbar and folder windows. Best restart it: Task Manager, Windows Explorer, "
            "Restart. Just ending it leaves an empty screen until you start it again."),
        "runtimebroker.exe": (
            "Pilnuje uprawnień aplikacji ze Sklepu (aparat, lokalizacja, powiadomienia); Windows uruchomi go "
            "znowu, gdy któraś go potrzebuje. Gdy zjada dużo CPU albo RAM, winna jest zwykle jedna aplikacja "
            "ze Sklepu, nie on sam.",
            "It checks permissions for Store apps (camera, location, notifications); Windows starts it again "
            "when one needs it. When it eats a lot of CPU or RAM, one Store app is usually behind it, not it."),
        "searchhost.exe": (
            "To wyszukiwarka w menu Start; wróci przy następnym otwarciu Startu.",
            "It is the search in the Start menu; it comes back the next time you open Start."),
        "startmenuexperiencehost.exe": (
            "To menu Start; Windows uruchomi je ponownie po chwili.",
            "It is the Start menu; Windows starts it again in a moment."),
        "shellexperiencehost.exe": (
            "Obsługuje okienka zegara, powiadomień i głośności; wróci samo.",
            "It drives the clock, notification and volume flyouts; it comes back by itself."),
        "dllhost.exe": (
            "To pomocnik (COM Surrogate), zwykle od miniatur w folderach; wróci, gdy będzie potrzebny.",
            "It is a helper (COM Surrogate), usually for folder thumbnails; it comes back when needed."),
        "audiodg.exe": (
            "To silnik dźwięku: dźwięk zniknie na chwilę i wróci.",
            "It is the sound engine: sound drops for a moment and comes back."),
    }

    @staticmethod
    def _known_not_running(raw: str):
        """(exe, library info) for a program the message names (Polish endings
        allowed) that the process library knows, or None."""
        import re
        try:
            from hck_gpt.process_library import process_library
            procs = process_library.processes
        except Exception:
            return None
        skip = {"zamknac", "zamknąć", "wylaczyc", "wyłączyć", "moge", "mogę", "close", "program", "proces",
                "aplikacje", "aplikację", "teraz", "kill", "stop"}
        for w in re.findall(r"[a-ząćęłńóśźż0-9]+", raw or ""):
            if len(w) < 4 or w in skip:
                continue
            stem = w[:-1] if len(w) > 4 else w
            for exe in sorted(procs):
                base = exe.rsplit(".exe", 1)[0]
                if base == w or base == stem or (len(base) >= 4 and base.startswith(stem) and len(base) - len(stem) <= 1):
                    return exe, procs[exe]
        return None

    def _resp_process_kill(self, r: ParseResult, lang: str = "pl") -> List[str]:
        # Safety by design: chat never kills anything. It can still identify the
        # named target and give a concrete, protected-process-aware verdict.
        import re
        raw = (r.raw_text or "").lower()
        match = re.search(r"[\w.-]+\.exe", raw)
        proc_name = match.group(0) if match else ""
        if not proc_name:
            proc_name = self._running_named(raw)
        proc_path = ""
        proc_cpu = proc_ram = None
        if proc_name:
            # every instance together: a browser is a dozen processes, the
            # first one alone said "opera.exe RAM 12 MB" (2026-11-17)
            try:
                import psutil
                import time as _time
                found = []
                for proc in psutil.process_iter(["name", "exe", "memory_info"]):
                    if (proc.info.get("name") or "").lower() != proc_name:
                        continue
                    found.append(proc)
                    proc_path = proc_path or proc.info.get("exe") or ""
                if found:
                    for p in found:
                        try:
                            p.cpu_percent(None)
                        except Exception:
                            pass
                    _time.sleep(0.4)
                    cpu = ram = 0.0
                    for p in found:
                        try:
                            cpu += p.cpu_percent(None)
                            mem = p.info.get("memory_info")
                            ram += (mem.rss / 1_048_576) if mem else 0.0
                        except Exception:
                            continue
                    proc_cpu = cpu / (psutil.cpu_count() or 1)
                    proc_ram = ram
            except Exception:
                pass

        critical = {
            "csrss.exe", "lsass.exe", "wininit.exe", "winlogon.exe",
            "services.exe", "smss.exe", "registry", "system",
        }
        protected = False
        protection_kind = ""
        if proc_name:
            try:
                from core.protected_processes import (
                    PROTECTED_EXES,
                    PROTECTED_KEYWORDS,
                    SELF_NAMES,
                    SYSTEM_CRITICAL,
                    is_protected,
                )
                protected = bool(is_protected(proc_name, proc_path))
                base = proc_name.rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
                if base in SYSTEM_CRITICAL or proc_name in SYSTEM_CRITICAL:
                    protection_kind = "windows"
                elif base in SELF_NAMES or proc_name in SELF_NAMES:
                    protection_kind = "self"
                elif (base in PROTECTED_EXES or proc_name in PROTECTED_EXES
                      or any(k in proc_name or k in proc_path.lower()
                             for k in PROTECTED_KEYWORDS)):
                    protection_kind = "anti_cheat"
            except Exception:
                pass

        # K13 (2026-12-07): "protected" means PC Workman never freezes or
        # trims it on its own. Some of those are still fine for the user to
        # end: Windows starts them again. Saying "it could sign you out" about
        # RuntimeBroker was wrong.
        if proc_name == "msmpeng.exe":
            # Defender cannot be ended at all; the useful answer is why it works
            lines = [_t(lang,
                f"{self.PREFIX} msmpeng.exe to Microsoft Defender (w Menedżerze zadań: Antimalware Service Executable). "
                "Nie zamkniesz go: Windows go chroni, a bez niego komputer zostaje bez antywirusa.",
                f"{self.PREFIX} msmpeng.exe is Microsoft Defender (Task Manager: Antimalware Service Executable). "
                "You cannot end it: Windows protects it, and without it the PC has no antivirus.")]
            if proc_cpu is not None:
                lines.append(f"  msmpeng.exe: CPU {proc_cpu:.1f}% · RAM {proc_ram:.0f} MB.")
            lines.append(_t(lang,
                "  Gdy zjada CPU, zwykle właśnie skanuje: po aktualizacji, po instalacji gry albo przy wielu nowych "
                "plikach. Skan sam się skończy. Częsty winowajca to skanowanie folderu z grą przy każdej aktualizacji.",
                "  When it eats CPU, it is usually scanning: after an update, after a game install or with many new "
                "files. The scan ends by itself. A common cause is rescanning a game folder on every update."))
            return lines

        restart_note = self._RESTARTABLE.get(proc_name)
        if restart_note:
            pl, en = restart_note
            lines = [_t(lang,
                        f"{self.PREFIX} Tak, {proc_name} możesz zakończyć: to część Windows, ale nie krytyczna. {pl}",
                        f"{self.PREFIX} Yes, you can end {proc_name}: it is part of Windows, but not a critical one. {en}")]
            if proc_cpu is not None:
                lines.append(f"  {proc_name}: CPU {proc_cpu:.1f}% · RAM {proc_ram:.0f} MB.")
            lines.append(_t(lang,
                "  Sam go nie zamykam ani nie usypiam: z czatu nie kończę procesów, a ten zostawiam Windowsowi.",
                "  I do not end or freeze it myself: chat never ends processes, and this one I leave to Windows."))
            return lines

        if proc_name and (proc_name in critical or protected):
            if proc_name in critical or protection_kind == "windows":
                why = _t(lang, "to chroniony element Windows",
                         "it is a protected Windows component")
            elif protection_kind == "self":
                why = _t(lang, "to proces PC Workmana",
                         "it is a PC Workman process")
            else:
                why = _t(lang, "należy do chronionego silnika anti-cheat",
                         "it belongs to a protected anti-cheat engine")
            return [
                _t(lang,
                   f"{self.PREFIX} Nie zamykaj {proc_name}: {why}.",
                   f"{self.PREFIX} Do not close {proc_name}: {why}."),
                _t(lang,
                   "  hck_GPT nie wykona tej operacji. Zamknięcie mogłoby wylogować użytkownika, zrestartować system albo przerwać grę.",
                   "  hck_GPT will not perform this action. Closing it could sign you out, restart Windows or interrupt the game."),
            ]

        # A verdict first (2026-11-17): "A czy mogę to wyłączyć?" got the numbers
        # and a general warning, never a plain "yes, you can".
        _sys_dirs = ("\\windows\\system32", "\\windows\\syswow64", "\\windows\\systemapps")
        _is_sys = any(d in (proc_path or "").lower() for d in _sys_dirs)
        if proc_name and proc_name != "explorer.exe" and not _is_sys:
            lines = [_t(lang,
                f"{self.PREFIX} Tak, {proc_name} możesz bezpiecznie zamknąć: to zwykły program, nie część Windows. "
                f"Stracisz tylko niezapisaną pracę w nim.",
                f"{self.PREFIX} Yes, you can safely close {proc_name}: it is an ordinary program, not part of Windows. "
                f"You only lose unsaved work in it.")]
        elif proc_name and _is_sys:
            lines = [_t(lang,
                f"{self.PREFIX} {proc_name} to składnik Windows (System32): lepiej go nie zamykać, Windows i tak go uruchomi ponownie.",
                f"{self.PREFIX} {proc_name} is part of Windows (System32): better not to close it, Windows would restart it anyway.")]
        else:
            # a known program that is not running now (2026-11-29: "can i close
            # opera" with Opera closed asked for the ".exe" name)
            known = self._known_not_running(raw)
            if known:
                name, info = known
                safe = str(info.get("safety", "")).lower() in ("safe", "bezpieczny")
                return [_t(lang,
                    f"{self.PREFIX} {info.get('name') or name} ({name}) teraz nie działa, więc nie ma czego zamykać.",
                    f"{self.PREFIX} {info.get('name') or name} ({name}) is not running right now, so there is nothing to close."),
                        _t(lang,
                    "  To zwykły program, nie część Windows: gdy działa, możesz go zamknąć; tracisz tylko niezapisaną pracę."
                    if safe else "  Gdy działa, sprawdzę go dokładnie: napisz to pytanie jeszcze raz przy uruchomionym programie.",
                    "  It is an ordinary program, not part of Windows: when it runs you can close it; you only lose unsaved work."
                    if safe else "  When it runs, I will check it properly: ask again while the program is open."),
                        _t(lang, "  · 'top procesy' pokaże, co teraz naprawdę zjada zasoby",
                           "  · 'top processes' shows what actually eats resources right now")]
            lines = [_t(lang,
                f"{self.PREFIX} Sprawdzam, ale nie zabijam procesów z czatu.",
                f"{self.PREFIX} I can check it, but I do not kill processes from chat.")]
        if proc_name:
            if proc_cpu is not None:
                lines.append(_t(
                    lang,
                    f"  {proc_name}: CPU {proc_cpu:.1f}% · RAM {proc_ram:.0f} MB.",
                    f"  {proc_name}: CPU {proc_cpu:.1f}% · RAM {proc_ram:.0f} MB.",
                ))
            if proc_name == "explorer.exe":
                lines.append(_t(
                    lang,
                    "  To powłoka Windows. Jej zakończenie ukryje pulpit i pasek zadań; użyj Menedżera zadań → Eksplorator Windows → Uruchom ponownie.",
                    "  This is the Windows shell. Ending it hides the desktop and taskbar; use Task Manager → Windows Explorer → Restart.",
                ))
            else:
                lines.append(_t(
                    lang,
                    "  Najpierw zamknij aplikację normalnie. Jeśli nie odpowiada, użyj Menedżera zadań dopiero po zapisaniu pracy.",
                    "  Close the app normally first. If it is unresponsive, use Task Manager only after saving your work.",
                ))
        else:
            lines.append(_t(
                lang,
                "  Podaj nazwę .exe, np. „czy mogę zamknąć discord.exe”, a sprawdzę konkretny cel.",
                "  Include the .exe name, for example “can I close discord.exe”, and I will check that exact target.",
            ))
        lines.append(_t(lang,
            "  · App Hibernation usypia zamiast zabijać [-> Optimization]",
            "  · App Hibernation suspends instead of killing [-> Optimization]"))
        lines.append(_t(lang,
            "  · 'top procesy' pokaże co naprawdę zjada zasoby",
            "  · 'top processes' shows what actually eats resources"))
        try:
            import psutil
            top = max((p for p in psutil.process_iter(["name", "cpu_percent"])
                       if (p.info.get("name") or "").lower() not in _IDLE_PROC_NAMES),
                      key=lambda p: p.info.get("cpu_percent") or 0, default=None)
            if top is not None and not proc_name:
                # psutil gives % of one core; the rest of PC Workman shows % of the
                # whole CPU ("RimWorld.exe (132% CPU)", 2026-11-29)
                pct = (top.info.get("cpu_percent") or 0) / (psutil.cpu_count() or 1)
                lines.append(_t(lang,
                    f"  Największy teraz: {top.info.get('name')} ({pct:.0f}% CPU)",
                    f"  Biggest right now: {top.info.get('name')} ({pct:.0f}% CPU)"))
        except Exception:
            pass
        return lines

    def _resp_desktop_problem(self, r: ParseResult,
                              lang: str = "pl") -> List[str]:
        """Guided, non-destructive Windows shell/desktop recovery."""
        import hck_gpt.responses.flows  # noqa: F401
        from hck_gpt.engine.flow_engine import flow_engine
        out = flow_engine.start(
            "desktop_repair", self, lang,
            initial_state={"raw_text": r.raw_text or ""},
        )
        return [f"{self.PREFIX} {out[0]}"] + out[1:] if out else [
            self.PREFIX + _t(
                lang,
                " Przewodnik naprawy pulpitu jest chwilowo niedostępny.",
                " The desktop repair guide is temporarily unavailable.",
            )
        ]

