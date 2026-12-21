"""hck_gpt.responses.r_gaming - GamingResponses mixin (6 intent handlers).
Split out of the builder.py monolith; composed into ResponseBuilder via MRO."""
import re

from hck_gpt.responses.common import (  # shared helpers/data
    List,
    Optional,
    ParseResult,
    _followup,
    _t,
)


class GamingResponses:
    def _resp_gaming_vs_work_time(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Categorizes process CPU time from today's stats engine data into
        gaming / productive / background categories.
        """
        lines = [_t(lang,
            f"{self.PREFIX} Podział czasu na PC dziś:",
            f"{self.PREFIX} Time breakdown on PC today:")]

        _GAME_SLUGS = {
            "csgo", "cs2", "valorant", "fortnite", "minecraft", "steam",
            "epicgameslauncher", "battlenet", "gog", "ubisoft",
            "leagueoflegends", "dota2", "rocketleague", "cyberpunk",
            "witcher3", "ac_valhalla", "elden_ring", "apex", "pubg",
            "overwatch", "destiny2", "r5apex", "cod", "warzone",
        }
        _WORK_SLUGS = {
            "chrome", "firefox", "msedge", "brave", "opera",
            "code", "pycharm", "devenv", "rider", "clion", "idea",
            "word", "excel", "powerpnt", "winword", "excel",
            "notepad", "notepad++", "sublime_text", "atom",
            "cmd", "powershell", "windowsterminal", "python",
            "node", "java", "slack", "teams", "zoom", "outlook",
            "filezilla", "putty", "winscp",
        }

        gaming_cpu = 0.0
        work_cpu   = 0.0
        other_cpu  = 0.0
        found_any  = False

        try:
            import psutil
            for proc in psutil.process_iter(["name", "cpu_percent"]):
                try:
                    nm  = (proc.info.get("name") or "").lower().replace(".exe", "").replace("-", "").replace(" ", "")
                    cpu = proc.info.get("cpu_percent") or 0
                    if cpu < 0.1:
                        continue
                    found_any = True
                    if any(g in nm for g in _GAME_SLUGS):
                        gaming_cpu += cpu
                    elif any(w in nm for w in _WORK_SLUGS):
                        work_cpu += cpu
                    else:
                        other_cpu += cpu
                except Exception:
                    continue
        except Exception:
            pass

        if not found_any:
            return self._no_data("gaming_vs_work_time", lang,
                _t(lang, "brak aktywnych procesów", "no active processes"))

        total = gaming_cpu + work_cpu + other_cpu or 1.0
        g_pct = gaming_cpu / total * 100
        w_pct = work_cpu   / total * 100
        o_pct = other_cpu  / total * 100

        lines.append(_t(lang,
            "  (Podział bazuje na aktywnych procesach teraz, nie całym dniu)",
            "  (Split based on currently active processes, not full-day history)"))
        lines.append("")
        lines.append(_t(lang,
            f"  🎮 Gry/Gaming:       {g_pct:.0f}%  CPU share",
            f"  🎮 Gaming:           {g_pct:.0f}%  CPU share"))
        lines.append(_t(lang,
            f"  💼 Praca/Produktywność:  {w_pct:.0f}%  CPU share",
            f"  💼 Productive/Work:  {w_pct:.0f}%  CPU share"))
        lines.append(_t(lang,
            f"  ⚙ System/Inne:       {o_pct:.0f}%  CPU share",
            f"  ⚙ System/Other:     {o_pct:.0f}%  CPU share"))
        lines.append("")

        # Verdict
        if g_pct > 50:
            lines.append(_t(lang, "  -> Aktualnie dominuje gaming.", "  -> Gaming is currently dominant."))
        elif w_pct > 50:
            lines.append(_t(lang, "  -> Aktualnie dominuje produktywność.", "  -> Productivity is currently dominant."))
        else:
            lines.append(_t(lang, "  -> Mix - nic nie dominuje wyraźnie.", "  -> Mixed session - nothing clearly dominant."))

        lines.append(_t(lang,
            "  💬 Pełna historia: zakładka Statistics -> Weekly",
            "  💬 Full history: Statistics -> Weekly tab"))
        return lines

    def _resp_fps_degradation(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """
        Time-Travel: compares current GPU load + temps to 30-day history.
        Looks for patterns that explain why FPS would degrade over time.
        """
        lines = [_t(lang,
            f"{self.PREFIX} Analiza degradacji FPS (Time-Travel):",
            f"{self.PREFIX} FPS degradation analysis (Time-Travel):")]

        # GPU load trend
        gpu_hist = self._get_historical_comparison("gpu_load", 30, lang)
        # CPU temp trend (thermal throttle is fps killer)
        cpu_temp_hist = self._get_historical_comparison("cpu_temp", 30, lang)
        # GPU temp trend
        gpu_temp_hist = self._get_historical_comparison("gpu_temp", 30, lang)

        if not gpu_hist and not cpu_temp_hist:
            lines.append(_t(lang,
                "  Brak danych historycznych (min. 7 dni wymagane).",
                "  Not enough historical data (need 7+ days of metrics_store data)."))
        else:
            if gpu_hist:
                lines.append(_t(lang, "  GPU load (30 dni):", "  GPU load (30 days):"))
                lines.append(gpu_hist)
            if gpu_temp_hist:
                lines.append(_t(lang, "  GPU temp (30 dni):", "  GPU temp (30 days):"))
                lines.append(gpu_temp_hist)
            if cpu_temp_hist:
                lines.append(_t(lang, "  CPU temp (30 dni):", "  CPU temp (30 days):"))
                lines.append(cpu_temp_hist)

        lines.append("")
        lines.append(_t(lang,
            "  Najczęstsze przyczyny degradacji FPS z czasem:",
            "  Most common causes of FPS degradation over time:"))
        lines.append(_t(lang,
            "  🌡 Kurz -> gorzsze chłodzenie -> CPU/GPU throttluje -> gorsza wydajność",
            "  🌡 Dust buildup -> worse cooling -> CPU/GPU throttles -> lower FPS"))
        lines.append(_t(lang,
            "  💾 Pełny dysk C: < 10 GB wolne -> Windows swap spowalnia grę",
            "  💾 Full drive C: < 10 GB free -> Windows swap slows the game"))
        lines.append(_t(lang,
            "  🔄 Aktualizacja sterownika GPU - czasem nowe wersje są gorsze dla starszych gier",
            "  🔄 GPU driver update - newer versions sometimes regress older titles"))
        lines.append(_t(lang,
            "  📦 Nowe apki w autostarcie pożerają RAM przy każdym starcie",
            "  📦 New startup apps eating RAM from boot"))

        # Trigger micro benchmark for disk
        self._trigger_micro_benchmark("disk_seq")
        lines.append("")
        lines.append(_t(lang,
            "  🔬 Uruchomiono micro-test dysku w tle - zapytaj 'jak szybki jest mój dysk' za 10s.",
            "  🔬 Disk micro-benchmark running in background - ask 'disk speed' in ~10s for results."))

        lines.append(_followup("perf", lang))
        return lines

    def _resp_game_hardware_stress(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Which game works this PC the hardest: from the averages recorded
        during its sessions, the same numbers the Games view shows (2026-12-18;
        it used to list the processor's load of this moment instead)."""
        try:
            from core import learned_profile as lp
            from hck_stats_engine.db_manager import db_manager
            con = db_manager.get_connection() if db_manager.is_ready else None
            rows = lp.hardest(lp.games(con, days=30) if con is not None else [])
        except Exception:
            rows = []
        if not rows:
            return [_t(lang,
                f"{self.PREFIX} Jeszcze nie wiem. Zagraj z włączonym PC Workmanem co najmniej 10 minut, a porównam gry ze sobą.",
                f"{self.PREFIX} I do not know yet. Play for at least 10 minutes with PC Workman running and I will compare your games.")]
        from core.game_detect import display_name

        def _nums(g):
            n = [f"{k} {g[v]:.0f}%" for k, v in (("GPU", "gpu"), ("CPU", "cpu"), ("RAM", "ram")) if g.get(v) is not None]
            if g.get("gpu_temp") is not None:
                n.append(f"GPU {g['gpu_temp']:.0f}°C")
            return " · ".join(n)
        top = rows[0]
        lines = [_t(lang, f"{self.PREFIX} Najmocniej męczy sprzęt: {display_name(top['name'])}.",
                    f"{self.PREFIX} The hardest on your hardware: {display_name(top['name'])}."),
                 "  " + _t(lang, "Średnio w czasie gry: ", "On average while playing: ") + _nums(top)]
        if top.get("gpu_temp_max") is not None:
            lines.append(_t(lang, f"  Najcieplej na karcie: {top['gpu_temp_max']:.0f}°C.",
                            f"  The warmest the card got: {top['gpu_temp_max']:.0f}°C."))
        if len(rows) > 1:
            lines.append(_t(lang, "  Dalej:", "  Next:"))
            lines += [f"  {i}. {display_name(g['name'])}: {_nums(g)}" for i, g in enumerate(rows[1:4], 2)]
        lines.append(_t(lang, "  Z ostatnich 30 dni. Więcej: [-> Learning Center]", "  From the last 30 days. More: [-> Learning Center]"))
        return lines

    @staticmethod
    def _game_installed(game_name: str) -> bool:
        """Whether a game with this name is in an installed Steam / Epic /
        GOG library folder (folder names, read once)."""
        try:
            import os
            import re
            from core import game_detect
            key = re.sub(r"[^a-z0-9]", "", game_name.lower())
            aliases = {"cs2": "counterstrikeglobaloffensive", "gtav": "grandtheftautov",
                       "witcher3": "thewitcher3"}
            want = {key, aliases.get(key, key)}
            roots = getattr(game_detect, "_LIB_FOLDERS", None)
            if roots is None:
                roots = set()
                try:
                    import winreg
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
                        steam = winreg.QueryValueEx(k, "SteamPath")[0]
                    paths = [os.path.join(steam, "steamapps", "common")]
                    vdf = os.path.join(steam, "steamapps", "libraryfolders.vdf")
                    if os.path.exists(vdf):
                        txt = open(vdf, encoding="utf-8", errors="replace").read()
                        paths += [os.path.join(p.replace("\\\\", "\\"), "steamapps", "common")
                                  for p in re.findall(r'"path"\s+"([^"]+)"', txt)]
                    for pth in paths:
                        if os.path.isdir(pth):
                            roots |= {re.sub(r"[^a-z0-9]", "", d.lower()) for d in os.listdir(pth)}
                except Exception:
                    pass
                game_detect._LIB_FOLDERS = roots
            return any(w and any(w in r_ for r_ in roots) for w in want)
        except Exception:
            return False

    def _resp_game_can_run(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Does this PC (or the card named in the question) meet what the
        game's maker asks for. The verdict stands first, then part by part.
        Requirements: data/game_requirements.json (2026-12-13, 770 games
        instead of 18)."""
        from hck_gpt import game_check as gc
        from hck_gpt.memory.user_knowledge import user_knowledge

        raw = r.raw_text or ""

        # GTA 6 is not on PC yet; "gta 6" used to match "gta" and got the
        # GTA V requirements (2026-11-17)
        if re.search(r"gta ?(6|vi)(?![0-9a-z])", raw.lower()):
            return [_t(lang,
                f"{self.PREFIX} GTA 6 nie ma jeszcze wersji na PC ani oficjalnych wymagań.",
                f"{self.PREFIX} GTA 6 has no PC version or official requirements yet."),
                _t(lang,
                   "  Gdy Rockstar je poda, porównam je z Twoim sprzętem. Na dziś mogę sprawdzić GTA V.",
                   "  Once Rockstar publishes them I can compare them with your hardware. GTA V I can check today.")]

        game = gc.find_game(raw)
        hw = user_knowledge.get_all_hardware()

        ram_gb: Optional[float] = None
        try:
            import psutil
            ram_gb = psutil.virtual_memory().total / (1024 ** 3)
        except Exception:
            pass

        vram_gb: Optional[float] = None
        raw_vram = (hw.get("gpu_vram_gb", "") or hw.get("gpu_vram", "") or hw.get("vram", "") or "")
        try:
            vram_gb = float(str(raw_vram).replace("GB", "").replace("MB", "").strip())
            if "MB" in str(raw_vram):
                vram_gb /= 1024
        except Exception:
            vram_gb = None

        gpu_name = str(hw.get("gpu_model", "") or hw.get("gpu_name", "") or "")
        if not gpu_name:
            try:
                from hck_gpt.data.live_sensors import get as _ls_get
                gpu_name = str(_ls_get("gpu_name", "") or "")
            except Exception:
                gpu_name = ""
        cpu_name = str(hw.get("cpu_model", "") or hw.get("cpu_name", "") or "")
        if not gpu_name or not cpu_name:
            try:
                from core import hardware_compat as _hc
                plat = _hc.current_platform()
                gpu_name = gpu_name or str(plat.get("gpu_name") or "")
                cpu_name = cpu_name or str(plat.get("cpu_name") or "")
            except Exception:
                pass

        if game is None:
            mine = [x for x in (cpu_name, gpu_name, f"{ram_gb:.0f} GB RAM" if ram_gb else "") if x]
            return [_t(lang,
                       f"{self.PREFIX} Nie znam wymagań tej gry. Mam je dla {len(gc.all_games())} innych.",
                       f"{self.PREFIX} I do not have this game's requirements. I know them for {len(gc.all_games())} others."),
                    _t(lang, "  Porównaj sam: na stronie gry w Steam, na samym dole, są „Wymagania systemowe”.",
                       "  Compare it yourself: \"System Requirements\" stand at the bottom of the game's Steam page."),
                    _t(lang, f"  Twój komputer: {', '.join(mine)}" if mine else "  Napisz „moje specs”, a pokażę Twój sprzęt.",
                       f"  Your PC: {', '.join(mine)}" if mine else "  Type \"my specs\" and I will show your hardware.")]

        # "will it run on an RTX 3060?": the card from the question counts
        asked = ""
        try:
            from core import hardware_compat as hc
            text = gc.fold_name(raw)
            for n in [game["name"], *game.get("aka", [])]:
                text = text.replace(gc.fold_name(n), " ")
            if re.search(r"\b(rtx|gtx|rx|arc|radeon|geforce)\b", text):
                named = hc.named_gpus(text)
                if named:
                    asked, gpu_name, vram_gb = named[0]["label"], named[0]["label"], named[0].get("vram_gb")
        except Exception:
            asked = ""

        name, lo, hi = game["name"], game.get("min") or {}, game.get("rec") or {}
        j = gc.judge(game, ram_gb, gpu_name, vram_gb, cpu_name)
        part = {"ram": ("pamięć RAM", "RAM"), "gpu": ("karta graficzna", "graphics card"),
                }.get(j["weak"], ("", ""))
        strong = gc.gpu_power(gpu_name)
        good = [p for _n, p in gc.gpu_powers(hi.get("gpu", ""))]

        if j["verdict"] == "rec":
            ultra = bool(strong and good and strong >= min(good) * 1.6)
            lines = [_t(lang,
                f"{self.PREFIX} {name}: tak, pójdzie dobrze. W 1080p licz na ustawienia {'wysokie i ultra' if ultra else 'wysokie'}.",
                f"{self.PREFIX} {name}: yes, it will run well. At 1080p expect {'high and ultra' if ultra else 'high'} settings.")]
        elif j["verdict"] == "min":
            pl, en = ("średnich lub wysokich", "medium or high") if j["near"] else ("niskich lub średnich", "low or medium")
            lines = [_t(lang,
                f"{self.PREFIX} {name}: pójdzie, w 1080p na {pl} ustawieniach.",
                f"{self.PREFIX} {name}: it will run, at 1080p on {en} settings.")]
        elif j["verdict"] == "low":
            lines = [_t(lang,
                f"{self.PREFIX} {name}: raczej nie. Poniżej minimum jest {part[0]}.",
                f"{self.PREFIX} {name}: probably not. The {part[1]} is below the minimum.")]
        else:
            lines = [_t(lang,
                f"{self.PREFIX} {name}: za mało danych, żeby odpowiedzieć pewnie. Oto wymagania.",
                f"{self.PREFIX} {name}: not enough data for a sure answer. Here are the requirements.")]
        if game.get("soon"):
            lines.append(_t(lang, "  Gra jeszcze nie wyszła: to zapowiedziane wymagania, mogą się zmienić.",
                            "  The game is not out yet: these are the announced requirements and may change."))

        lines.append(_t(lang, f"§STEP {name} · Twój sprzęt i wymagania", f"§STEP {name} · your hardware and the requirements"))

        def row(state, label_pl, label_en, mine, need, better):
            if not need and not better:
                return
            tail_pl = "  ·  ".join(x for x in (f"minimum {need}" if need else "", f"zalecane {better}" if better else "") if x)
            tail_en = "  ·  ".join(x for x in (f"minimum {need}" if need else "", f"recommended {better}" if better else "") if x)
            tag = {"rec": "§OK ", "min": "§OK ", "low": "§WARN "}.get(state, "  ")
            lines.append(tag + _t(lang, f"{label_pl}: {mine or 'brak danych'}  ·  {tail_pl}",
                                  f"{label_en}: {mine or 'no data'}  ·  {tail_en}"))

        def ask(side, key):
            v = side.get(key) or ""
            if key == "gpu" and not gc.gpu_powers(v):        # "must be 1 GB or more and should be..."
                if side.get("vram"):
                    v = f"{side['vram']:g} GB VRAM" if side["vram"] >= 1 else f"{side['vram'] * 1024:.0f} MB VRAM"
                elif len(v) > 60:
                    v = ""
            return re.sub(r"\s(?:or|OR)\s", " lub ", v) if lang != "en" else v

        def gb(v):
            return f"{v:g} GB" if v else ""
        card = gpu_name + (f", {vram_gb:.0f} GB" if vram_gb and not re.search(r"\d ?GB", gpu_name) else "")
        row(j["gpu"], "Karta", "Graphics", card.strip(", "), ask(lo, "gpu"), ask(hi, "gpu"))
        row(j["ram"], "RAM", "RAM", f"{ram_gb:.0f} GB" if ram_gb else "", gb(lo.get("ram")), gb(hi.get("ram")))
        row(j["cpu"], "Procesor", "Processor", cpu_name, ask(lo, "cpu"), ask(hi, "cpu"))

        # the drive with the most room, not just C:, and only for a game that
        # is not installed yet. It says where, it never changes the verdict.
        need_gb = max(lo.get("disk") or 0, hi.get("disk") or 0)
        installed = False
        try:
            installed = bool(self._game_installed(name))
        except Exception:
            installed = False
        if installed:
            lines.append("§OK " + _t(lang, "Dysk: gra jest już zainstalowana.", "Disk: the game is already installed."))
        elif need_gb:
            drive, free = _roomiest_drive()
            if free is not None:
                lines.append(("§OK " if free >= need_gb else "§WARN ") + _t(lang,
                    f"Dysk: {drive} ma {free:.0f} GB wolnego  ·  gra zajmie ok. {need_gb:g} GB",
                    f"Disk: {drive} has {free:.0f} GB free  ·  the game takes about {need_gb:g} GB"))

        lines.append("")
        if re.search(r"\bfps|klatek|frames", r.raw_text or "", re.I):
            lines.append(_t(lang, "  Dokładnej liczby FPS nie podam, nie mam pomiarów tej gry. Najpewniej pokaże ją film z testem tej karty.",
                            "  I will not name an exact FPS, I have no measurements of this game. A benchmark video of this card shows it best."))
        if asked:
            lines.append(_t(lang, f"  Liczę z kartą {asked} z pytania, reszta to Twój komputer.",
                            f"  Counted with the {asked} from your question, the rest is your PC."))
        if j["gpu"] == "low" and gc.is_integrated(gpu_name):
            lines.append(_t(lang, "  Twoja karta jest wbudowana w procesor. Ta gra potrzebuje osobnej.",
                            "  Your graphics are built into the processor. This game needs a separate card."))
        if j["cpu"] == "low":
            lines.append(_t(lang, "  Procesor jest wyraźnie słabszy od wymaganego: licz się z przycięciami nawet na niskich ustawieniach.",
                            "  The processor is clearly weaker than required: expect stutter even on low settings."))
        if j["ram"] == "low":
            lines.append(_t(lang, "  Pamięć da się dołożyć. Napisz „jaki RAM mogę dołożyć”, sprawdzę, co pasuje.",
                            "  Memory can be added. Type \"what ram can i add\" and I will check what fits."))
        elif j["ram"] == "min":
            lines.append(_t(lang, "  Przed grą zamknij przeglądarkę i komunikatory: pamięci jest na styk.",
                            "  Close the browser and chat apps before playing: memory is tight."))
        if j["verdict"] in ("rec", "min"):
            lines.append(_t(lang, "  Ustawienia to szacunek z porównania kart, nie pomiar w tej grze.",
                            "  The settings are an estimate from comparing cards, not a test in this game."))
        try:
            from hck_gpt.memory.session_memory import session_memory
            session_memory.note_reference("game", name, "game_can_run")
        except Exception:
            pass
        lines.append(_followup("hw", lang))
        return lines

    def _resp_game_ready(self, r: ParseResult, lang: str = "pl") -> List[str]:
        ls = self._dm_live()
        checks = []
        def _chk(ok, pl, en):
            checks.append(("✅" if ok else "⚠️") + " " + _t(lang, pl, en))
        ct, gt = ls.get("cpu_temp", -1), ls.get("gpu_temp", -1)
        _chk(ct < 0 or ct < 75, f"CPU {self._dm_val(ct,'°C')} - chłodne na start",
                                f"CPU {self._dm_val(ct,'°C')} - cool to start")
        _chk(gt < 0 or gt < 70, f"GPU {self._dm_val(gt,'°C')} - gotowe",
                                f"GPU {self._dm_val(gt,'°C')} - ready")
        try:
            import psutil
            ram = psutil.virtual_memory().percent
            _chk(ram < 80, f"RAM {ram:.0f}% - jest zapas",
                           f"RAM {ram:.0f}% - headroom available")
        except Exception:
            pass
        vram = ls.get("gpu_vram_pct", -1)
        if vram >= 0:
            _chk(vram < 70, f"VRAM {vram:.0f}%", f"VRAM {vram:.0f}%")
        bad = sum(1 for c in checks if c.startswith("⚠"))
        head = _t(lang,
            f"{self.PREFIX} Gotowość do grania: " + ("PEŁNA 🎮" if bad == 0 else f"{bad} rzecz(y) do sprawdzenia"),
            f"{self.PREFIX} Game readiness: " + ("ALL CLEAR 🎮" if bad == 0 else f"{bad} thing(s) to check"))
        return [head] + [f"  {c}" for c in checks]

    def _resp_gaming_session(self, r: ParseResult, lang: str = "pl") -> List[str]:
        ls = self._dm_live()
        try:
            from core.thermal_baseline import thermal_baseline
            bucket = thermal_baseline.classify(ls.get("cpu_load", 0) or 0,
                                               ls.get("gpu_load", 0) or 0)
        except Exception:
            bucket = "?"
        hist = ls.get("session_hist") or {}
        gmax = (hist.get("gpu_temp") or [-1, -1])[1]
        lines = [_t(lang, f"{self.PREFIX} Sesja gamingowa - stan:",
                          f"{self.PREFIX} Gaming session - status:")]
        lines += _current_games(lang)
        lines.append(_t(lang,
            f"  Tryb obciążenia: {bucket} · GPU {self._dm_val(ls.get('gpu_load'),'%')} "
            f"@ {self._dm_val(ls.get('gpu_temp'),'°C')} · clock {self._dm_val(ls.get('gpu_clk_gr'),' MHz')}",
            f"  Workload bucket: {bucket} · GPU {self._dm_val(ls.get('gpu_load'),'%')} "
            f"@ {self._dm_val(ls.get('gpu_temp'),'°C')} · clock {self._dm_val(ls.get('gpu_clk_gr'),' MHz')}"))
        if gmax and gmax >= 0:
            lines.append(_t(lang, f"  Szczyt GPU w tej sesji: {gmax:.0f}°C",
                                  f"  GPU peak this session: {gmax:.0f}°C"))
        lines.append(_t(lang,
            "  Nakładka In-Game: My PC → GAMING (FPS przez RTSS).",
            "  In-Game overlay: My PC → GAMING (FPS via RTSS)."))
        return lines


_GENRE_NAMES = {
    "fps": ("strzelanka", "shooter"), "moba": ("MOBA", "MOBA"), "action": ("akcja", "action"),
    "rpg": ("RPG", "RPG"), "cozy": ("spokojna", "cozy"), "sim": ("symulator", "simulation"),
    "strategy": ("strategia", "strategy"), "survival": ("survival", "survival"),
    "sandbox": ("sandbox", "sandbox"), "racing": ("wyścigi", "racing"), "sports": ("sport", "sports"),
    "horror": ("horror", "horror"), "party": ("imprezowa / co-op", "party / co-op"),
    "puzzle": ("logiczna / karciana", "puzzle / cards"),
}


def _current_games(lang: str) -> list:
    """'  Gra: PlateUp! (spokojna)' for every game running now."""
    out = []
    try:
        from ui.components.gaming_toast import gaming_watcher
        from core.game_library import resolve
        for exe in sorted(getattr(gaming_watcher, "_active", set())):
            info = resolve(exe, getattr(gaming_watcher, "_paths", {}).get(exe))
            g = _GENRE_NAMES.get(info["genre"])
            kind = f" ({g[1] if lang == 'en' else g[0]})" if g else ""
            out.append(_t(lang, f"  Gra: {info['name']}{kind}", f"  Game: {info['name']}{kind}"))
    except Exception:
        pass
    return out


def _roomiest_drive():
    """(name, free GB) of the local fixed drive with the most free space."""
    try:
        import psutil
        best = (None, None)
        for part in psutil.disk_partitions(all=False):
            opts = (part.opts or "").lower()
            if "cdrom" in opts or "removable" in opts or "remote" in opts or not part.fstype:
                continue
            try:
                free = psutil.disk_usage(part.mountpoint).free / (1024 ** 3)
            except Exception:
                continue
            if best[1] is None or free > best[1]:
                best = (part.mountpoint.rstrip("\\"), free)
        return best
    except Exception:
        return (None, None)


def _gpu_score(name: str) -> int:
    """Rough 1080p power of a graphics card, GTX 1060 = 100 (game_check)."""
    from hck_gpt.game_check import gpu_power
    return gpu_power(name)
