"""hck_gpt.responses.r_everyday6 - answers for intents/everyday6_rules.py and
for the scraps hck_gpt/thread.py understands (2026-12-19).

Is LibreHardwareMonitor seen, how long Windows has been running, what would
give more FPS here, can my card do DLSS, will the game I asked about run at
1440p. Everything is read on this PC, nothing is fetched.
"""
from __future__ import annotations

import re
import time

from hck_gpt.responses.common import List, ParseResult, _t

# how much more card a picture needs than 1080p high
_QUALITY = (
    (r"\b(4k|2160p)\b", 3.0, "4K", "4K"), (r"\b(1440p|2k|qhd)\b", 1.6, "1440p", "1440p"),
    (r"\b(ultra|max|maksa|najwyzszych)\b", 1.35, "ustawieniach ultra", "ultra settings"),
    (r"\b(wysokich|high)\b", 1.0, "wysokich ustawieniach", "high settings"),
    (r"\b(srednich|medium)\b", 0.75, "średnich ustawieniach", "medium settings"),
    (r"\b(niskich|low)\b", 0.55, "niskich ustawieniach", "low settings"),
    (r"\b(1080p|full ?hd)\b", 1.0, "1080p", "1080p"),
)


def _gpu_name() -> str:
    try:
        from hck_gpt.memory.user_knowledge import user_knowledge
        n = str((user_knowledge.get_all_hardware() or {}).get("gpu_model") or "")
        if n:
            return n
    except Exception:
        pass
    try:
        from hck_gpt.data.live_sensors import snapshot
        n = (snapshot().get("gpu_name") or "").strip()
        if n:
            return n
    except Exception:
        pass
    try:
        from core import hardware_compat as hc
        return str(hc.current_platform().get("gpu_name") or "")
    except Exception:
        return ""


def known_hw() -> dict:
    """The saved parts, with the names Windows gives at once while the first scan still runs."""
    hw = {}
    try:
        from hck_gpt.memory.user_knowledge import user_knowledge
        hw = dict(user_knowledge.get_all_hardware() or {})
    except Exception:
        pass
    if not all(hw.get(k) for k in ("gpu_model", "cpu_model", "motherboard_model")):
        try:
            from core import hardware_compat as hc
            plat = hc.current_platform()
            hw["cpu_model"] = hw.get("cpu_model") or plat.get("cpu_name") or ""
            hw["motherboard_model"] = hw.get("motherboard_model") or plat.get("board") or ""
            hw["gpu_model"] = hw.get("gpu_model") or _gpu_name()
        except Exception:
            pass
    return {k: v for k, v in hw.items() if v not in ("", None)}


# (words, Polish, English, the question that shows this PC's own part)
_PARTS = (
    (r"vram", "VRAM to pamięć na karcie graficznej. Leżą w niej tekstury gry; gdy się kończy, gra zacina przy obracaniu kamery.",
     "VRAM is the memory on the graphics card. It holds a game's textures; when it runs out, the game stutters as you turn.",
     "ile mam vramu?", "how much vram do i have?"),
    (r"gpu|karta|graphics", "GPU to procesor karty graficznej. Rysuje obraz, więc w grach zwykle od niego zależy liczba klatek.",
     "The GPU is the graphics card's processor. It draws the picture, so in games the frame rate usually depends on it.",
     "jaką mam kartę graficzną?", "what graphics card do i have?"),
    (r"cpu|procesor", "Procesor (CPU) liczy wszystko poza obrazem: programy, Windows, ruch postaci w grze.",
     "The processor (CPU) works out everything except the picture: programs, Windows, characters in a game.",
     "jaki mam procesor?", "what cpu do i have?"),
    (r"ram", "RAM to pamięć na to, co masz teraz otwarte. Po wyłączeniu komputera znika. Gdy brakuje, Windows używa dysku i wszystko zwalnia.",
     "RAM holds what you have open now. It empties when the PC turns off. When it runs short, Windows uses the disk and everything slows down.",
     "ile mam ramu?", "how much ram do i have?"),
    (r"ssd", "SSD to dysk bez ruchomych części. Windows i gry startują z niego kilka razy szybciej niż z HDD.",
     "An SSD is a drive with no moving parts. Windows and games start from it several times faster than from an HDD.",
     "jakie mam dyski?", "what drives do i have?"),
    (r"hdd", "HDD to dysk z talerzami. Tani i pojemny, dobry na filmy i kopie, za wolny na Windows.",
     "An HDD is a drive with spinning platters. Cheap and large, good for films and backups, too slow for Windows.",
     "jakie mam dyski?", "what drives do i have?"),
    (r"fps", "FPS to liczba klatek na sekundę. 60 jest płynne, poniżej 30 widać szarpanie. Równe klatki są ważniejsze niż wysoka średnia.",
     "FPS is frames per second. 60 is smooth, below 30 it looks choppy. Even frames matter more than a high average.",
     "jak zwiększyć fps?", "how do i get more fps?"),
    (r"plyta|motherboard", "Płyta główna łączy wszystkie części. To ona decyduje, jaki procesor i jaka pamięć pasują.",
     "The motherboard connects every part. It decides which processor and which memory fit.",
     "jaką mam płytę główną?", "what motherboard do i have?"),
    (r"zasilacz|psu", "Zasilacz zamienia prąd z gniazdka na napięcia dla części. Markowy z zapasem mocy chroni resztę komputera.",
     "The power supply turns mains power into what the parts need. A good brand with some reserve protects the rest of the PC.",
     "czy mój zasilacz wystarczy?", "is my psu enough?"),
)


class MoreEverydayResponses6:

    # ── "gpu co to" ──────────────────────────────────────────────────────────
    def _resp_what_is_part(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.thread import fold
        raw = fold(r.raw_text or "")
        p = next((x for x in _PARTS if re.search(x[0], raw)), _PARTS[2])
        own = {"GPU": "_resp_hw_gpu", "Pro": "_resp_hw_cpu", "RAM": "_resp_hw_ram"}.get(p[1][:3])
        try:
            mine = [x for x in getattr(self, own)(r, lang)[1:4] if "[->" not in x and x.strip()] if own else []
        except Exception:
            mine = []
        if mine:
            return [f"{self.PREFIX} " + _t(lang, p[1], p[2]), _t(lang, "  Twój:", "  Yours:"), *mine]
        return [f"{self.PREFIX} " + _t(lang, p[1], p[2]),
                _t(lang, f"  O Twoim: zapytaj „{p[3]}”.", f"  About yours: ask \"{p[4]}\".")]

    # ── "widzisz go?", "mam już LHM, czemu nie działa?" ──────────────────────
    def _resp_lhm_status(self, r: ParseResult, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        mb = {}
        try:
            from core.live_collector import fetch_mb_sensors
            mb = fetch_mb_sensors(block=True) or {}
        except Exception:
            pass
        cpu_t = float(mb.get("cpu_temp", -1) or -1)
        volts = any((mb.get(k) or -1) > 0 for k in ("volt_12v", "volt_vcore", "volt_5v"))
        if cpu_t > 0 or volts:
            got = [x for x in (_t(lang, f"temperatura procesora {cpu_t:.0f}°C", f"CPU temperature {cpu_t:.0f}°C") if cpu_t > 0 else "",
                               _t(lang, "napięcia", "voltages") if volts else "") if x]
            return [_t(lang, f"{P} Tak, widzę go. Przychodzą: {', '.join(got)}.", f"{P} Yes, I see it. Coming in: {', '.join(got)}."),
                    _t(lang, "  Od teraz zapisuję je do historii i uczę się, co jest u Ciebie normalne.",
                       "  From now on I record them and learn what is normal on this PC.")]
        if mb.get("answered"):
            return [_t(lang, f"{P} Widzę go, ale nie wysyła temperatur ani napięć.", f"{P} I see it, but it sends no temperatures or voltages."),
                    _t(lang, "  Zamknij go i uruchom jako administrator (prawym na plik). Bez tego sam nie widzi czujników.",
                       "  Close it and run it as administrator (right-click the file). Without that it cannot see the sensors itself.")]
        on = False
        try:
            import psutil
            on = any("librehardware" in (p.info.get("name") or "").lower() for p in psutil.process_iter(["name"]))
        except Exception:
            pass
        if on:
            return [_t(lang, f"{P} Program działa, ale jeszcze nie udostępnia mi danych.", f"{P} The program runs, but it does not share its data with me yet."),
                    _t(lang, "  W nim: Options → Remote Web Server → Run. To jedno kliknięcie, dane zostają na tym komputerze.",
                       "  In it: Options → Remote Web Server → Run. One click, and the data stays on this PC."),
                    _t(lang, "  Potem zapytaj „widzisz go?”.", "  Then ask \"do you see it?\".")]
        return [_t(lang, f"{P} Nie widzę go teraz: LibreHardwareMonitor nie jest uruchomiony.",
                   f"{P} I do not see it now: LibreHardwareMonitor is not running."),
                _t(lang, "  1. Uruchom go jako administrator (prawym na plik LibreHardwareMonitor.exe).",
                   "  1. Run it as administrator (right-click LibreHardwareMonitor.exe)."),
                _t(lang, "  2. W menu: Options → Remote Web Server → Run.", "  2. In its menu: Options → Remote Web Server → Run."),
                _t(lang, "  3. Options → Run On Windows Startup, żeby nie robić tego co dzień.", "  3. Options → Run On Windows Startup, so you do it once."),
                _t(lang, "  Potem zapytaj „widzisz go?”.", "  Then ask \"do you see it?\".")]

    # ── "ile godzin już działa ten komputer?" ────────────────────────────────
    def _resp_uptime(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.memory.session_memory import session_memory
        out = []
        try:
            import psutil
            boot = psutil.boot_time()
            mins = max(0, int((time.time() - boot) // 60))
            d, h, m = mins // 1440, mins % 1440 // 60, mins % 60
            pl = " ".join(x for x in (f"{d} {'dzień' if d == 1 else 'dni'}" if d else "", f"{h} h" if h else "", f"{m} min" if not d else "") if x)
            en = " ".join(x for x in (f"{d} day{'s' if d != 1 else ''}" if d else "", f"{h} h" if h else "", f"{m} min" if not d else "") if x)
            when = time.strftime("%d.%m %H:%M", time.localtime(boot))
            out.append(_t(lang, f"{self.PREFIX} Windows działa od {when}, czyli {pl}.", f"{self.PREFIX} Windows has been running since {when}: {en}."))
            if d >= 1:
                out.append(_t(lang, "  Uśpienie i zwykłe „Zamknij” tego nie zerują. Zeruje dopiero „Uruchom ponownie”.",
                              "  Sleep and a plain \"Shut down\" do not reset this. Only \"Restart\" does."))
            if d >= 7:
                out.append(_t(lang, "  Po tygodniu restart ma sens: czyści pamięć i kończy aktualizacje.",
                              "  After a week a restart makes sense: it clears memory and finishes updates."))
        except Exception:
            pass
        dur = session_memory.session_duration_str()
        out.append((f"{self.PREFIX} " if not out else "  ") + _t(lang, f"PC Workman działa od {dur}.", f"PC Workman has been running for {dur}."))
        return out

    # ── "jak zwiększyć FPS?" ─────────────────────────────────────────────────
    def _resp_fps_up(self, r: ParseResult, lang: str = "pl") -> List[str]:
        out = [_t(lang, f"{self.PREFIX} Więcej FPS na tym komputerze. Najpierw to, co zmierzyłem:", f"{self.PREFIX} More FPS on this PC. First what I measured:")]
        out += self._fps_checklist(lang)
        out += [x for x in self._game_limit_lines(lang)[:2]]
        out.append(_t(lang, "  Za darmo w każdej grze: cienie o stopień niżej, DLSS lub FSR na „Jakość”, limit klatek tuż pod odświeżaniem monitora.",
                      "  Free in every game: shadows one step lower, DLSS or FSR on Quality, a frame cap just under the monitor's refresh rate."))
        out.append(_t(lang, "  Sprawdź różnicę liczbą: napisz „zacznij nagrywanie” przed zmianą i po niej.",
                      "  Check the difference in numbers: type \"start recording\" before the change and after it."))
        return out

    def _resp_fan_quiet(self, r: ParseResult, lang: str = "pl") -> List[str]:
        return [_t(lang, f"{self.PREFIX} Ciszej, od najprostszego:", f"{self.PREFIX} Quieter, the simplest first:"),
                _t(lang, "  1. Kurz: przedmuchaj filtry i radiator. Brudny komputer musi kręcić szybciej.", "  1. Dust: blow out the filters and the heatsink. A dirty PC has to spin faster."),
                _t(lang, "  2. Limit FPS w grze: karta robi mniej, więc wentylator zwalnia. Zwykle największa różnica.", "  2. An FPS cap in games: the card does less, so its fan slows. Usually the biggest difference."),
                _t(lang, "  3. Krzywa wentylatora w BIOS-ie: wolniej do 60°C, szybciej dopiero wyżej.", "  3. The fan curve in the BIOS: slow up to 60°C, faster only above."),
                _t(lang, "  4. Nagłe wycie bez powodu: zapytaj „co zjada najwięcej procesora”, gdy to słychać.", "  4. A sudden roar for no reason: ask \"what uses the most cpu\" while you hear it."),
                "  [-> Fan Control]"]

    # ── "moja karta to ma?" after DLSS / FSR / ray tracing ───────────────────
    def _resp_card_supports(self, r: ParseResult, lang: str = "pl") -> List[str]:
        name, raw = _gpu_name(), (r.raw_text or "").lower()
        low = name.lower()
        if not name:
            return [_t(lang, f"{self.PREFIX} Nie znam jeszcze nazwy Twojej karty. Zapytaj za minutę.", f"{self.PREFIX} I do not know your card's name yet. Ask in a minute.")]
        rtx = "rtx" in low
        gen = int((re.search(r"rtx\s*(\d)\d{3}", low) or [0, 0])[1] or 0)
        rows = [f"{self.PREFIX} {name}:",
                _t(lang, "  DLSS: " + ("tak" if rtx else "nie, działa tylko na kartach RTX"), "  DLSS: " + ("yes" if rtx else "no, only RTX cards have it"))
                + (_t(lang, ", bez generowania klatek (to od RTX 4000)", ", without frame generation (that starts with RTX 4000)") if rtx and gen and gen < 4 else "") + ".",
                _t(lang, "  FSR i XeSS: tak, działają na każdej w miarę nowej karcie.", "  FSR and XeSS: yes, they work on any fairly recent card.")]
        if "ray" in raw or "rtx" in raw:
            can = rtx or re.search(r"rx\s*[6-9]\d{3}|arc", low)
            rows.append(_t(lang, "  Ray tracing: " + ("tak, ale mocno obniża FPS." if can else "nie ma go sprzętowo."),
                           "  Ray tracing: " + ("yes, but it costs a lot of FPS." if can else "not in hardware.")))
        return rows

    # ── "a w 1440p?" after "pójdzie mi Cyberpunk?" ───────────────────────────
    def _resp_game_at_quality(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt import game_check as gc
        from hck_gpt.thread import fold
        raw = fold(r.raw_text or "")
        game, name = gc.find_game(raw), _gpu_name()
        mine = gc.gpu_power(name) if name else 0
        q = next(((k, pl, en) for rx, k, pl, en in _QUALITY if re.search(rx, raw)), (1.0, "1080p", "1080p"))
        if not game or not mine:
            return self._resp_game_can_run(r, lang)
        hi = [p for _n, p in gc.gpu_powers((game.get("rec") or {}).get("gpu", ""))]
        lo = [p for _n, p in gc.gpu_powers((game.get("min") or {}).get("gpu", ""))]
        need = min(hi) if hi else (min(lo) * 1.8 if lo else 0)
        if not need:
            return self._resp_game_can_run(r, lang)
        ratio = mine / (need * q[0])
        where = _t(lang, f"w {q[1]}" if q[1][0].isdigit() else f"na {q[1]}", f"in {q[2]}" if q[2][0].isdigit() else f"at {q[2]}")
        if ratio >= 1.25:
            say = _t(lang, "tak, z zapasem.", "yes, with room to spare.")
        elif ratio >= 0.93:
            say = _t(lang, "tak, powinna iść płynnie.", "yes, it should run smoothly.")
        elif ratio >= 0.6:
            say = _t(lang, "tak, ale z niższymi ustawieniami albo z DLSS / FSR na „Jakość”.", "yes, but with lower settings or DLSS / FSR on Quality.")
        else:
            say = _t(lang, "raczej nie: karta jest na to za słaba.", "not really: the card is too weak for that.")
        out = [f"{self.PREFIX} {game['name']} {where}: {say}",
               _t(lang, f"  {name} ma około {ratio * 100:.0f}% mocy, jakiej to wymaga. To szacunek z wymagań twórców, nie pomiar.",
                  f"  {name} has about {ratio * 100:.0f}% of the power this needs. An estimate from the makers' requirements, not a measurement.")]
        try:
            import psutil
            gb = psutil.virtual_memory().total / 1024 ** 3
            need_ram = (game.get("min") or {}).get("ram") or 0
            if need_ram and gb < need_ram * 0.9:
                out.append(_t(lang, f"§WARN Pamięć i tak jest pod minimum: {gb:.0f} GB, a gra chce {need_ram:.0f} GB.",
                              f"§WARN Memory is below the minimum anyway: {gb:.0f} GB, the game wants {need_ram:.0f} GB."))
        except Exception:
            pass
        return out
