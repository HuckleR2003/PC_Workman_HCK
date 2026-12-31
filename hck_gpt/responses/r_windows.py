"""
Windows by its names, one temperature answer, drivers, small repairs (2026-12-13)
=================================================================================
Week 3 of the 2.0.0 chat. Routed by hck_gpt/intents/windows_rules.py; the
longer tables (programs, devices) are in hck_gpt/windows_texts.py. Every
answer starts with the answer; what follows is what this PC says about it
(a service's state, a file's size, a drive's own temperature limit) and one
next step. Nothing is changed from here.
"""
from __future__ import annotations

import re
import time

from hck_gpt.responses.common import List, _t
from hck_gpt.actions import button as _btn
from hck_gpt.windows_texts import DEVICES, HEAD, PROGRAMS, WIN_PAGES_FOR, WORK


def _fold(raw: str) -> str:
    from hck_gpt.intents.semantic_rules import _fold as f
    return re.sub(r"[._-]+", " ", f(raw))


def _gb(n: float) -> str:
    return f"{n / 1024 ** 3:.1f} GB" if n >= 1024 ** 3 else f"{n / 1024 ** 2:.0f} MB"


# part -> (idle: normal to, load: normal to, act from)
LIMITS = {"cpu": (50, 85, 95), "gpu": (55, 83, 90), "ssd": (50, 65, 75), "hdd": (42, 48, 55)}
_OF = {"cpu": ("procesora", "a processor"), "gpu": ("karty graficznej", "a graphics card"),
       "ssd": ("dysku SSD", "an SSD"), "hdd": ("dysku talerzowego", "a hard drive")}


def judge_degrees(part: str, deg: float, idle: bool) -> str:
    """ok / warm / hot"""
    calm, load, hot = LIMITS[part]
    if deg >= hot:
        return "hot"
    return "ok" if deg <= (calm if idle else load) else "warm"


def part_in(text: str) -> str:
    if re.search(r"\bhdd\b|talerz|hard drive", text):
        return "hdd"
    if re.search(r"\b(dysk\w*|ssd|nvme|m ?2|drive|disk)\b", text):
        return "ssd"
    # "na karcie": the Polish locative drops the t (2026-12-25)
    if re.search(r"\b(kart\w*|karci\w*|grafi\w*|gpu|graphics|geforce|radeon|rtx|gtx|rx)\b", text):
        return "gpu"
    if re.search(r"\b(proc\w*|cpu|core|ryzen\w*|i[3579])\b", text):
        return "cpu"
    return ""


class WindowsResponses:

    # ── two parts named in one question ───────────────────────────────────
    def _resp_part_compare(self, r, lang: str = "pl") -> List[str]:
        """"3070 vs 5060", "5800x3d czy 7600x": a verdict first, then why."""
        from core.hardware_compat import _cpu_class, current_platform, named_cpus, named_gpus
        P, raw = self.PREFIX, r.raw_text or ""
        gpus, cpus = named_gpus(raw)[:2], named_cpus(raw)[:2]
        plat = current_platform() or {}
        if len(gpus) == 2:
            a, b = sorted(gpus, key=lambda g: -g["perf"])
            pct = round((a["perf"] / max(1, b["perf"]) - 1) * 100)
            if pct <= 8:
                more = max(gpus, key=lambda g: (g["vram_gb"], g["year"]))
                less = min(gpus, key=lambda g: (g["vram_gb"], g["year"]))
                why = []
                if more["vram_gb"] > less["vram_gb"]:
                    why.append(_t(lang, f"ma {more['vram_gb']} GB pamięci zamiast {less['vram_gb']} GB",
                                  f"it has {more['vram_gb']} GB of memory instead of {less['vram_gb']} GB"))
                if more["year"] > less["year"]:
                    why.append(_t(lang, f"jest nowsza ({more['year']}, tamta {less['year']})",
                                  f"it is newer ({more['year']} against {less['year']})"))
                if more["tdp"] < less["tdp"] - 20:
                    why.append(_t(lang, f"bierze {less['tdp'] - more['tdp']} W mniej", f"it draws {less['tdp'] - more['tdp']} W less"))
                out = [P + _t(lang, f" {a['label']} i {b['label']} są prawie tak samo szybkie (różnica do {max(pct, 3)}%).",
                              f" {a['label']} and {b['label']} are almost equally fast (within {max(pct, 3)}%).")]
                if why:
                    out.append(_t(lang, f"  Lepszy wybór: {more['label']}, bo " + ", ".join(why) + ".",
                                  f"  The better pick: {more['label']}, because " + ", ".join(why) + "."))
                out.append(_t(lang, "  Jeśli masz już jedną z nich, zostaw ją: zamiana się nie opłaca.",
                              "  If you already own one of them, keep it: swapping is not worth it."))
            else:
                out = [P + _t(lang, f" {a['label']} jest szybsza, mniej więcej o {pct}%.",
                              f" {a['label']} is faster, by roughly {pct}%."),
                       _t(lang, f"  Pamięć: {a['vram_gb']} GB i {b['vram_gb']} GB. Pobór mocy: {a['tdp']} W i {b['tdp']} W.",
                          f"  Memory: {a['vram_gb']} GB against {b['vram_gb']} GB. Power: {a['tdp']} W against {b['tdp']} W.")]
                if a["vram_gb"] < b["vram_gb"]:
                    out.append(_t(lang, f"  {b['label']} ma więcej pamięci: w 1440p i wyższych teksturach potrafi to odwrócić wynik.",
                                  f"  {b['label']} has more memory: at 1440p with higher textures that can turn the result around."))
            if min(g["vram_gb"] for g in gpus) <= 8:
                out.append(_t(lang, "  8 GB pamięci wystarcza w 1080p, w nowych grach na wysokich teksturach bywa na styk.",
                              "  8 GB of memory is enough at 1080p; new games with high textures can be tight."))
            out.append(_t(lang, "  To porównanie klas z mojej listy, nie pomiar. W konkretnej grze różnica bywa inna.",
                          "  This compares classes from my list, it is not a measurement. A single game can differ."))
            return out
        if len(cpus) == 2:
            a, b = sorted(cpus, key=lambda c: -_cpu_class(c))
            pct = round((_cpu_class(a) / max(1, _cpu_class(b)) - 1) * 100)
            if pct <= 8:
                head = _t(lang, f" {a['label']} i {b['label']} są w tej samej klasie, w grach różnicy prawie nie poczujesz.",
                          f" {a['label']} and {b['label']} are in the same class, you will barely feel a difference in games.")
            else:
                head = _t(lang, f" {a['label']} jest szybszy, mniej więcej o klasę wyżej.", f" {a['label']} is faster, roughly a class up.")
            out = [P + head,
                   _t(lang, f"  Rdzenie / wątki: {a['cores']}/{a['threads']} i {b['cores']}/{b['threads']}. Gniazdo: {a['socket']} i {b['socket']}.",
                      f"  Cores / threads: {a['cores']}/{a['threads']} and {b['cores']}/{b['threads']}. Socket: {a['socket']} and {b['socket']}.")]
            fits = [c["label"] for c in cpus if plat.get("socket") and c["socket"] == plat["socket"]]
            if len(fits) == 1:
                out.append(_t(lang, f"  Do Twojej płyty ({plat['socket']}) wejdzie tylko {fits[0]}.",
                              f"  Only the {fits[0]} fits your board ({plat['socket']})."))
            elif plat.get("socket") and not fits:
                out.append(_t(lang, f"  Żaden nie wejdzie do Twojej płyty ({plat['socket']}).",
                              f"  Neither fits your board ({plat['socket']})."))
            x3d = [c["label"] for c in cpus if "x3d" in c["key"]]
            if x3d:
                out.append(_t(lang, f"  {x3d[0]} ma dodatkową pamięć (X3D): w grach sieciowych i strategiach daje najwięcej, w pracy mniej.",
                              f"  {x3d[0]} has extra cache (X3D): it helps most in online games and strategies, less at work."))
            out.append(_t(lang, "  To porównanie klas z mojej listy, nie pomiar.", "  This compares classes from my list, it is not a measurement."))
            return out
        return self._resp_upgrade_compat(r, lang)

    # ── general questions, data/knowledge_cards.txt ───────────────────────
    def _resp_knowledge(self, r, lang: str = "pl") -> List[str]:
        from hck_gpt import knowledge as kn
        from hck_gpt.intents.semantic_rules import _fold as plain
        text = plain(r.raw_text or "")
        entry = kn.find(text)
        if not entry:
            return self._resp_error_help(r, lang)
        lines = kn.answer(entry, lang)
        out = [f"{self.PREFIX} {lines[0]}"] + ["  " + x for x in lines[1:]]
        # B8 (2.1.0): a card about Device Manager's codes ends with this PC's list
        if re.search(r"\b(kod\w*|code)( bledu| error)? (10|22|28|31|39|43|45|52)\b|menedzer\w* urzadzen\w*|device manager", text):
            try:
                from core import device_problems as dp
                data = dp.scan()
                if data.get("ok"):
                    lg = "pl" if lang == "pl" else "en"
                    out.append(_t(lang, "  Na tym komputerze teraz: ", "  On this PC now: ") + dp.summary(data, lg))
                    for it in dp.broken(data)[:4]:
                        w, st = dp.explain(it["code"], lg)
                        out.append(_t(lang, f"    • {it['name']} (kod {it['code']}): {w} Krok: {st}",
                                      f"    • {it['name']} (code {it['code']}): {w} Step: {st}"))
            except Exception:
                pass
        return out

    # ── names ─────────────────────────────────────────────────────────────
    def _resp_windows_name(self, r, lang: str = "pl") -> List[str]:
        from core import windows_names as wn
        e = wn.find(_fold(r.raw_text or ""))
        if not e:
            return self._resp_error_help(r, lang)
        what, do = e["en" if lang == "en" else "pl"]
        out = [f"{self.PREFIX} {what}"]
        if e["kind"] == "service":
            state = {"running": _t(lang, "U Ciebie teraz działa.", "On this PC it is running now."),
                     "stopped": _t(lang, "U Ciebie teraz nie działa (Windows uruchomi ją, gdy będzie potrzebna).",
                                   "On this PC it is not running now (Windows starts it when needed)."),
                     "disabled": _t(lang, "U Ciebie jest już wyłączona.", "On this PC it is already turned off."),
                     "missing": ""}[wn.service_state(e["at"])]
            if state:
                out.append("  " + state)
            out.append("  " + do)
            out.append(_t(lang, "  Zatrzymasz i uruchomisz ją tutaj: [-> Services Manager]",
                          "  Stop it and start it here: [-> Services Manager]"))
        elif e["kind"] == "file":
            size = wn.file_size(e["at"]) if e["at"] else None
            if size and size > 0:
                out.append(_t(lang, f"  U Ciebie zajmuje {_gb(size)}.", f"  On this PC it takes {_gb(size)}."))
            elif e["at"] and size is None:
                out.append(_t(lang, "  U Ciebie go nie ma.", "  This PC does not have it."))
            out.append("  " + do)
        else:
            out.append("  " + do)
            if e["kind"] == "stop":
                out += self._crashes_here(lang)
        return out

    def _crashes_here(self, lang: str) -> List[str]:
        try:
            from core.pc_insight import hardware_errors
            h = hardware_errors(days=30)
        except Exception:
            return []
        if not h.get("ok"):
            return []
        n = h.get("bsod", 0)
        if not n:
            return [_t(lang, "  W dzienniku Windows z 30 dni nie ma u Ciebie niebieskiego ekranu.",
                       "  The Windows log of 30 days has no blue screen on this PC.")]
        return [_t(lang, f"  Niebieskie ekrany w dzienniku z 30 dni: {n}.", f"  Blue screens in the log of 30 days: {n}."),
                "  " + _btn("shutdown", "last", _t(lang, "Zobacz, co się wtedy zmieniło", "See what changed then"))]

    # ── one temperature answer ────────────────────────────────────────────
    def _temps_now(self) -> dict:
        """{"cpu", "gpu"} in degrees, only real sensor readings."""
        out = {}
        try:
            from hck_gpt.data.live_sensors import snapshot
            s = snapshot()
            if float(s.get("gpu_temp") or -1) > 0:
                out["gpu"] = float(s["gpu_temp"])
            if float(s.get("cpu_temp") or -1) > 0 and str(s.get("cpu_temp_src") or "") == "sensor":
                out["cpu"] = float(s["cpu_temp"])
        except Exception:
            pass
        return out

    def _resp_part_temp(self, r, lang: str = "pl") -> List[str]:
        P, t = self.PREFIX, _fold(r.raw_text or "")
        m = re.search(r"\b(\d{2,3}) ?(?:c|st|stopni\w*|degrees?|celsjusz\w*|celsius)\b", t)
        deg, part = (float(m.group(1)) if m else None), part_in(t)
        idle = bool(re.search(r"spoczynk|pulpi|\bidle\b|bezczynn|nic nie rob|desktop", t))
        laptop = bool(re.search(r"laptop|notebook", t))
        out: List[str] = []
        if deg is not None and deg <= 120:
            p = part or "cpu"
            j = judge_degrees(p, deg - (5 if laptop else 0), idle)
            pl, en = {"ok": ("w normie", "normal"), "warm": ("ciepło, ale bezpiecznie", "warm but safe"),
                      "hot": ("za gorąco na dłuższą metę", "too hot for long")}[j]
            when = _t(lang, " w spoczynku", " at idle") if idle else ""
            if j == "warm" and idle:
                pl, en = "sporo jak na spoczynek", "a lot for an idle PC"
            out.append(f"{P} " + _t(lang, f"{deg:.0f}°C dla {_OF[p][0]}{when}: {pl}.",
                                    f"{deg:.0f}°C for {_OF[p][1]}{when}: {en}."))
        parts = [part] if part else (["cpu"] if out else ["cpu", "gpu"])
        limit = bool(re.search(r"zwalnia|throttl|granic|\bmax|krytyczn|za wysok|too (high|hot)", t))
        here = self._part_here(parts, lang)
        measured = parts[0] in ("ssd", "hdd") or any(p in self._temps_now() for p in parts)
        if deg is None and not limit and here and measured:          # "how hot is it": the reading first
            out, here = [f"{P} {here[0].strip()}"] + here[1:], []
        for p in parts:
            calm, load, hot = LIMITS[p]
            if laptop and p in ("cpu", "gpu"):       # the verdict above allows it 5 degrees more
                load, hot = load + 5, hot + 5
            out.append(("  " if out else f"{P} ") + _t(
                lang, f"Norma dla {_OF[p][0]}: w spoczynku do ok. {calm}°C, pod obciążeniem do ok. {load}°C. Od {hot}°C działaj.",
                f"Normal for {_OF[p][1]}: up to about {calm}°C at idle, about {load}°C under load. From {hot}°C act."))
        if "cpu" in parts:
            out.append(_t(lang, "  Procesor sam zwalnia przy swojej granicy: zwykle 100°C (Intel), 90-95°C (Ryzen). "
                                "Nie uszkodzi się, ale tracisz wydajność.",
                          "  A processor slows itself at its limit: usually 100°C (Intel), 90-95°C (Ryzen). "
                          "It is not damaged, you lose speed."))
        elif "gpu" in parts:
            out.append(_t(lang, "  Karta sama zwalnia w okolicy 83-90°C. Hot spot o 10-20°C wyższy niż zwykła temperatura jest normalny.",
                          "  A card slows itself around 83-90°C. A hot spot 10-20°C above the usual reading is normal."))
        if laptop:
            out.append(_t(lang, "  To liczby dla laptopa, w komputerze stacjonarnym są o 5°C niższe.",
                          "  These are laptop numbers, for a desktop they are 5°C lower."))
        return out + here

    def _part_here(self, parts: list, lang: str) -> List[str]:
        out, now = [], self._temps_now()
        if parts[0] in ("ssd", "hdd"):
            try:
                from core import disk_health as dh
                for d in (dh.snapshot() or dh.drives()):
                    if d.get("temp") is None:
                        continue
                    lim = d.get("temp_warn")
                    who = (d.get("model") or d.get("name") or "").strip() or _t(lang, "Dysk", "Drive")
                    if d.get("letters"):
                        who += f" ({', '.join(d['letters'])})"
                    out.append(f"  {who}: " + _t(
                        lang, f"teraz {d['temp']:.0f}°C" + (f", sam ostrzega od {lim:.0f}°C" if lim else ""),
                        f"{d['temp']:.0f}°C now" + (f", its own warning starts at {lim:.0f}°C" if lim else "")) + ".")
                    if d["temp"] >= LIMITS[parts[0]][2] or (lim and d["temp"] >= lim):
                        out.append(_t(lang, "  ⚠ To za gorąco. Daj mu przepływ powietrza albo radiator i przerwij długie kopiowanie.",
                                      "  ⚠ Too hot. Give it airflow or a heatsink and stop long copying."))
            except Exception:
                pass
            return out or [_t(lang, "  Twoje dyski nie podają temperatury.", "  Your drives do not report a temperature.")]
        for p in parts:
            if p in now:
                w = {"ok": ("w normie", "normal"), "warm": ("ciepło", "warm"),
                     "hot": ("za gorąco", "too hot")}[judge_degrees(p, now[p], False)]
                name = {"cpu": ("Twój procesor", "Your processor"), "gpu": ("Twoja karta", "Your card")}[p]
                out.append(_t(lang, f"  {name[0]} teraz: {now[p]:.0f}°C, {w[0]}.", f"  {name[1]} now: {now[p]:.0f}°C, {w[1]}."))
            elif p == "gpu":
                out.append(_t(lang, "  Karta nie podaje teraz temperatury.", "  The card does not report a temperature now."))
            elif p == "cpu":
                out.append(_t(lang, "  Twojego procesora teraz nie zmierzę: Windows nie podaje tej temperatury. "
                                    "Pomaga darmowy [-> LibreHardwareMonitor].",
                              "  I cannot measure your processor now: Windows does not report this temperature. "
                              "The free [-> LibreHardwareMonitor] helps."))
        if any(p in now for p in parts):
            out.append(_t(lang, "  Jak było wcześniej: [-> DeepMonitor]", "  How it was before: [-> DeepMonitor]"))
        return out

    # ── drivers and BIOS ──────────────────────────────────────────────────
    def _resp_gpu_driver(self, r, lang: str = "pl") -> List[str]:
        from core.component_check import drivers
        lines = drivers(lang)
        cut = lines.index("") if "" in lines else len(lines)
        out = [line.strip() for line in lines[1:cut] if line.strip()]
        head = _t(lang, f"{self.PREFIX} Sterownik karty graficznej:", f"{self.PREFIX} The graphics driver:")
        return [head] + out + [_t(
            lang, "  Nowszą wersję sprawdzisz i zainstalujesz tutaj: [-> Driver Center]",
            "  Check for a newer one and install it here: [-> Driver Center]")]

    def _resp_driver_rollback(self, r, lang: str = "pl") -> List[str]:
        return [
            _t(lang, f"{self.PREFIX} Cofnięcie sterownika karty, od najprostszego:",
               f"{self.PREFIX} Going back to an older graphics driver, simplest first:"),
            _t(lang, "  1. Menedżer urządzeń > Karty graficzne > Twoja karta > Sterownik > „Przywróć sterownik”.",
               "  1. Device Manager > Display adapters > your card > Driver > \"Roll Back Driver\"."),
            _t(lang, "  2. Przycisk jest szary: pobierz starszą wersję ze strony producenta karty i zaznacz przy instalacji „czysta instalacja”.",
               "  2. The button is grey: download an older version from the card maker's site and tick \"clean installation\"."),
            _t(lang, "  3. Windows nie startuje normalnie: tryb awaryjny, odinstaluj sterownik, zrestartuj.",
               "  3. Windows does not start normally: safe mode, uninstall the driver, restart."),
            _t(lang, "  Centrum sterowników robi punkt przywracania przed instalacją, więc jest do czego wrócić: [-> Driver Center]",
               "  Driver Center makes a restore point before an install, so there is something to go back to: [-> Driver Center]")]

    def _resp_driver_booster(self, r, lang: str = "pl") -> List[str]:
        return [
            _t(lang, f"{self.PREFIX} Nie potrzebujesz osobnego programu do sterowników.",
               f"{self.PREFIX} You do not need a separate driver program."),
            _t(lang, "  Takie programy często dokładają dodatki i sterowniki nie od producenta, a jeden zły potrafi wywołać niebieski ekran.",
               "  Such programs often add extras and drivers that are not the maker's, and one bad driver can cause a blue screen."),
            _t(lang, "  Wystarczy Windows Update i strona producenta karty graficznej. Jedno i drugie masz tu: [-> Driver Center]",
               "  Windows Update and the graphics card maker's site are enough. Both are here: [-> Driver Center]")]

    def _resp_bios_version(self, r, lang: str = "pl") -> List[str]:
        from core.component_check import _bios
        b = _bios()
        if not b.get("version"):
            return [_t(lang, f"{self.PREFIX} Windows nie podaje wersji BIOS-u na tym komputerze.",
                       f"{self.PREFIX} Windows does not report a BIOS version on this PC.")]
        day = b.get("date")
        return [
            _t(lang, f"{self.PREFIX} BIOS: wersja {b['version']}" + (f" z {day:%d.%m.%Y}" if day else "") + ".",
               f"{self.PREFIX} BIOS: version {b['version']}" + (f" from {day:%Y-%m-%d}" if day else "") + "."),
            "  " + _t(lang, "Płyta: ", "Board: ") + f"{b.get('maker', '')} {b.get('board', '')}".strip(),
            _t(lang, "  Aktualizuj tylko z powodu: nowy procesor, niestabilność albo poprawka bezpieczeństwa na stronie "
                     "producenta płyty. Działa dobrze: zostaw.",
               "  Update only for a reason: a new processor, instability or a security fix on the board maker's site. "
               "Works well: leave it.")]

    # ── security ──────────────────────────────────────────────────────────
    @staticmethod
    def _security_line(s: dict, lang: str) -> str:
        av = {"on": ("włączony", "on"), "off": ("WYŁĄCZONY", "OFF"), "snoozed": ("wstrzymany", "paused"),
              "unknown": ("nie wiem", "unknown")}[s["antivirus"]]
        fw = {"on": ("włączona", "on"), "off": ("WYŁĄCZONA", "OFF"), "snoozed": ("wstrzymana", "paused"),
              "unknown": ("nie wiem", "unknown")}[s["firewall"]]
        return _t(lang, f"Antywirus: {av[0]}. Zapora: {fw[0]}.", f"Antivirus: {av[1]}. Firewall: {fw[1]}.")

    def _resp_windows_security(self, r, lang: str = "pl") -> List[str]:
        from core.windows_state import security
        s = security()
        out = [f"{self.PREFIX} {self._security_line(s, lang)}",
               _t(lang, "  Tak mówi Centrum zabezpieczeń Windows; antywirus innej firmy też się liczy.",
                  "  This is what the Windows Security Center says; another maker's antivirus counts too.")]
        if s["firewall"] in ("off", "snoozed"):
            out.append(_t(lang, "§WARN Zapora jest wyłączona dla co najmniej jednego rodzaju sieci. Włącz ją, chyba że wyłączono ją celowo (np. robi to inny program).",
                          "§WARN The firewall is off for at least one type of network. Turn it on, unless it was turned off on purpose (for example another program does this job)."))
        if s["antivirus"] in ("off", "snoozed"):
            out.append(_t(lang, "§WARN Ochrona przed wirusami nie działa. Włącz ją teraz.",
                          "§WARN Virus protection is not working. Turn it on now."))
        if len(out) > 2:
            out.append("  [-> Windows Security]")
        return out

    def _resp_safe_banking(self, r, lang: str = "pl") -> List[str]:
        from core.windows_state import restart_waiting, security
        s = security()
        good = s["antivirus"] == "on" and s["firewall"] == "on"
        out = [f"{self.PREFIX} " + (_t(lang, "Podstawy są w porządku: antywirus i zapora działają.",
                                       "The basics are fine: the antivirus and the firewall are on.") if good else
                                    _t(lang, "Najpierw sprawdź ochronę, potem bank.", "Check the protection first, then the bank."))]
        if not good:
            out.append("§WARN " + self._security_line(s, lang) + " [-> Windows Security]")
        if restart_waiting():
            out.append(_t(lang, "  Windows czeka na restart, żeby dokończyć aktualizację: zrób go.",
                          "  Windows waits for a restart to finish an update: do it."))
        out.append(_t(lang, "  Gwarancji nie dam. Pieniądze najczęściej znikają przez fałszywe strony i telefony: adres banku wpisuj "
                            "ręcznie i nikomu nie podawaj kodów.",
                      "  I cannot guarantee it. Money is most often lost to fake pages and phone calls: type the bank's address "
                      "by hand and give codes to nobody."))
        out.append(_t(lang, "  Mogę też sprawdzić działające programy: napisz „skan bezpieczeństwa”.",
                      "  I can also check the running programs: type \"security scan\"."))
        return out

    def _resp_defender_scan(self, r, lang: str = "pl") -> List[str]:
        return [
            _t(lang, f"{self.PREFIX} Skan Defendera uruchamia się w Windows: [-> Windows Security] > Ochrona przed wirusami i zagrożeniami > Szybkie skanowanie.",
               f"{self.PREFIX} A Defender scan starts in Windows: [-> Windows Security] > Virus & threat protection > Quick scan."),
            _t(lang, "  Pełny: w tym samym miejscu „Opcje skanowania”, potem „Pełne skanowanie”. Potrafi trwać kilka godzin; szybki sprawdza miejsca, w których wirusy siedzą najczęściej.",
               "  Full: \"Scan options\" in the same place, then \"Full scan\". It can take hours; the quick one checks where viruses usually sit."),
            _t(lang, "  Ja w kilka sekund sprawdzę działające programy: „skan bezpieczeństwa”.",
               "  I can check the running programs in seconds: \"security scan\".")]

    # ── commands that belong to the person ────────────────────────────────
    def _resp_windows_steps(self, r, lang: str = "pl") -> List[str]:
        P, t = self.PREFIX, _fold(r.raw_text or "")
        if re.search(r"kosz|recycle|trash", t):
            return [_t(lang, f"{P} Kosz opróżnisz w Oczyszczaniu: [-> Cleanup]. Zobaczysz, ile zajmuje, i potwierdzisz.",
                       f"{P} Empty the Recycle Bin in Cleanup: [-> Cleanup]. It shows the size and asks first."),
                    _t(lang, "  Tego nie da się cofnąć, więc sam tego nie robię.", "  This cannot be undone, so I do not do it myself.")]
        if re.search(r"eksplorator|explorer|pulpit", t):
            return [_t(lang, f"{P} Ctrl+Shift+Esc > znajdź „Eksplorator Windows” > prawy przycisk > Uruchom ponownie.",
                       f"{P} Ctrl+Shift+Esc > find \"Windows Explorer\" > right click > Restart."),
                    _t(lang, "  Pasek zadań zniknie na sekundę i wróci. Otwarte foldery się zamkną, programy zostaną.",
                       "  The taskbar disappears for a second and comes back. Open folders close, programs stay.")]
        if re.search(r"punkt|restore point", t):
            return [_t(lang, f"{P} Tutaj: [-> Restore point] > Utwórz. Trwa to około minuty.",
                       f"{P} Here: [-> Restore point] > Create. It takes about a minute."),
                    _t(lang, "  Przycisk jest szary: naciśnij „Konfiguruj” i włącz ochronę dysku C:.",
                       "  The button is grey: press \"Configure\" and turn protection on for C:.")]
        return [_t(lang, f"{P} Komputera sam nie wyłączam ani nie restartuję: niezapisana praca mogłaby zginąć.",
                   f"{P} I do not restart or turn off the PC myself: unsaved work could be lost."),
                _t(lang, "  Start > Zasilanie > Uruchom ponownie. Restart odświeża Windows lepiej niż „Zamknij”, które przy szybkim "
                         "uruchamianiu zostawia część systemu w pamięci.",
                   "  Start > Power > Restart. A restart refreshes Windows better than \"Shut down\", which with Fast Startup keeps "
                   "part of the system in memory.")]

    # ── restarting ────────────────────────────────────────────────────────
    def _resp_restart_needed(self, r, lang: str = "pl") -> List[str]:
        from core.windows_state import restart_waiting
        waiting, days = restart_waiting(), 0.0
        try:
            import psutil
            days = (time.time() - psutil.boot_time()) / 86400
        except Exception:
            pass
        if waiting:
            first = _t(lang, "Tak: Windows czeka na restart, żeby dokończyć aktualizację.",
                       "Yes: Windows waits for a restart to finish an update.")
        elif days >= 7:
            first = _t(lang, "Warto. Nic na to nie czeka, ale po tygodniu restart odświeża pamięć i sterowniki.",
                       "Worth it. Nothing waits for it, but after a week a restart refreshes memory and drivers.")
        else:
            first = _t(lang, "Nie musisz. Windows na nic nie czeka.", "You do not have to. Windows is not waiting for anything.")
        out = [f"{self.PREFIX} {first}"]
        if days >= 2:
            out.append(_t(lang, f"  Windows działa bez restartu {days:.0f} dni.", f"  Windows has run {days:.0f} days without a restart."))
        out.append(_t(lang, "  Raz w tygodniu wystarczy, a zawsze po aktualizacji i zmianie sterownika. Wybieraj „Uruchom ponownie”, "
                            "nie „Zamknij”: przy szybkim uruchamianiu zamknięcie nie startuje Windows od nowa.",
                      "  Once a week is enough, and always after an update or a driver change. Pick \"Restart\", not \"Shut down\": "
                      "with Fast Startup a shutdown does not start Windows afresh."))
        return out

    def _resp_slow_shutdown(self, r, lang: str = "pl") -> List[str]:
        from core.windows_state import restart_waiting
        out = [_t(lang, f"{self.PREFIX} Windows długo się wyłącza, gdy na coś czeka. Po kolei:",
                  f"{self.PREFIX} Windows shuts down slowly when it waits for something. In this order:")]
        if restart_waiting():
            out.append(_t(lang, "  Czeka aktualizacja do dokończenia: najbliższe zamknięcie będzie dłuższe i to normalne.",
                          "  An update is waiting to finish: the next shutdown takes longer and that is normal."))
        return out + [
            _t(lang, "  1. Zamknij programy przed wyłączeniem. Idzie wtedy szybko: winny jest jeden z nich.",
               "  1. Close programs before shutting down. Fast then: one of them is to blame."),
            _t(lang, "  2. Zrób raz „Uruchom ponownie” zamiast „Zamknij”.", "  2. Do one \"Restart\" instead of \"Shut down\"."),
            _t(lang, "  3. Ogranicz to, co startuje z Windows: [-> Startup Manager]. Te same programy Windows musi potem zamknąć.",
               "  3. Trim what starts with Windows: [-> Startup Manager]. Windows has to close the same programs later."),
            _t(lang, "  4. Odłącz na próbę dyski i urządzenia USB.", "  4. As a test, unplug USB drives and devices.")]

    # ── devices and small repairs ─────────────────────────────────────────
    def _resp_fix_device(self, r, lang: str = "pl") -> List[str]:
        from core import windows_names as wn
        from core.windows_state import allowed
        t, en = _fold(r.raw_text or ""), lang == "en"
        d = next((d for d in DEVICES if re.search(d["rx"], t)), None)
        if d is None:
            return self._resp_error_help(r, lang)
        out = [f"{self.PREFIX} {HEAD[d['key']][1 if en else 0]}"]
        svc = d.get("service", "")
        if svc and wn.service_state(svc) == "disabled":
            out.append(_t(lang, f"§WARN Usługa Windows „{svc}” jest wyłączona, a bez niej to nie zadziała. Włącz ją: [-> Services Manager]",
                          f"§WARN The Windows service \"{svc}\" is turned off and this cannot work without it. Turn it on: [-> Services Manager]"))
        if d.get("privacy") and allowed(d["privacy"]) is False:
            out.append(_t(lang, "§WARN Windows nie daje programom dostępu i to pewnie to. Ustawienia > Prywatność i zabezpieczenia: włącz także „aplikacje klasyczne”.",
                          "§WARN Windows does not let programs use it, and this is probably it. Settings > Privacy & security: turn on \"desktop apps\" too."))
        if d["key"] == "update":
            try:
                import shutil
                free = shutil.disk_usage("C:\\").free
                if free < 20 * 1024 ** 3:
                    out.append(_t(lang, f"§WARN Na C: zostało {_gb(free)}. Duża aktualizacja potrzebuje ok. 20 GB.",
                                  f"§WARN C: has {_gb(free)} left. A big update needs about 20 GB."))
            except OSError:
                pass
        out += [f"  {i}. {s}" for i, s in enumerate(d["en" if en else "pl"], 1)]
        if d["key"] in WIN_PAGES_FOR:
            out.append(_t(lang, "  W samym Windows: ", "  In Windows itself: ") + f"[-> {WIN_PAGES_FOR[d['key']]}]")
        return out

    # ── one slow program, FPS falling with time ───────────────────────────
    def _pressure(self, lang: str) -> List[str]:
        try:
            import psutil
            vm = psutil.virtual_memory()
        except Exception:
            return []
        if vm.percent >= 85:
            return [_t(lang, f"§WARN RAM jest teraz zajęty w {vm.percent:.0f}% ({vm.total / 1024 ** 3:.0f} GB): samo to potrafi zwolnić wszystko.",
                       f"§WARN RAM is {vm.percent:.0f}% full now ({vm.total / 1024 ** 3:.0f} GB): that alone can slow everything down.")]
        return [_t(lang, f"  Pamięci teraz nie brakuje (RAM {vm.percent:.0f}%), więc szukaj w samym programie.",
                   f"  Memory is not short now (RAM {vm.percent:.0f}%), so look inside the program.")]

    def _resp_program_slow(self, r, lang: str = "pl") -> List[str]:
        t = _fold(r.raw_text or "")
        p = next(p for p in PROGRAMS if re.search(p["rx"], t))
        name = p["name"]
        head = _t(lang, f"{name} zwalnia. Co zwykle pomaga:" if name else "Jeden program zwalnia. Co zwykle pomaga:",
                  f"{name} is slow. What usually helps:" if name else "One program is slow. What usually helps:")
        return [f"{self.PREFIX} {head}"] + self._pressure(lang) + [
            f"  {i}. {s}" for i, s in enumerate(p["en" if lang == "en" else "pl"], 1)]

    def _resp_fps_over_time(self, r, lang: str = "pl") -> List[str]:
        out = [_t(lang, f"{self.PREFIX} Najpierw dobrze, potem FPS spada: to prawie zawsze ciepło albo zapełniająca się pamięć.",
                  f"{self.PREFIX} Fine at first, then FPS drops: that is almost always heat or memory filling up.")]
        if "gpu" in self._temps_now():
            out += self._part_here(["gpu"], lang)[:1]
        return out + self._pressure(lang)[:1] + [
            _t(lang, "  1. Ciepło: po pół godziny karta lub procesor dochodzi do granicy i zwalnia. Zobacz temperatury w nakładce: [-> In-Game Overlay]",
               "  1. Heat: after half an hour the card or processor reaches its limit and slows down. See the temperatures in the overlay: [-> In-Game Overlay]"),
            _t(lang, "  2. Pamięć: jeśli restart gry przywraca FPS, gra gubi pamięć. Zmniejsz tekstury i zamknij przeglądarkę.",
               "  2. Memory: if restarting the game brings FPS back, the game leaks memory. Lower textures and close the browser."),
            _t(lang, "  3. Laptop: graj na zasilaczu i w trybie wydajności.", "  3. Laptop: play on the charger and in the performance mode."),
            _t(lang, "  Mogę nagrać całą sesję i pokazać, co rosło, gdy FPS spadał:", "  I can record the whole session and show what grew while FPS fell:"),
            "§OFFER record"]

    # ── is this PC enough for this work ───────────────────────────────────
    def _resp_pc_for_work(self, r, lang: str = "pl") -> List[str]:
        t = _fold(r.raw_text or "")
        w = next((w for w in WORK if re.search(w["rx"], t)), WORK[-1])
        gb, cores, gpu = 0.0, 0, ""
        try:
            import psutil
            gb, cores = psutil.virtual_memory().total / 1024 ** 3, psutil.cpu_count(logical=False) or 0
            from core.component_check import _GPU_CLASS, _class_drivers
            gpu = next((g["name"] for g in _class_drivers(_GPU_CLASS)
                        if re.search(r"nvidia|geforce|radeon|\barc\b", g["name"], re.I)), "")
        except Exception:
            pass
        ram, least, good, card = round(gb), w["min"], w["good"], w["card"]
        if ram < least:
            verdict = _t(lang, f"za mało RAM. Masz {ram} GB, a potrzeba co najmniej {least} GB",
                         f"not enough RAM. {ram} GB here, at least {least} GB needed")
        elif ram < good or cores < 4 or (card and not gpu):
            verdict = _t(lang, "ruszy, ale przy większych projektach będzie ciasno", "it runs, but bigger projects will be tight")
        else:
            verdict = _t(lang, "tak, wystarczy", "yes, it is enough")
        name = w["name"]["en" if lang == "en" else "pl"]
        out = [f"{self.PREFIX} {name}: {verdict}.",
               _t(lang, f"  RAM: {ram} GB (wygodnie od {good} GB). Rdzenie procesora: {cores}." + (f" Karta: {gpu}." if gpu else ""),
                  f"  RAM: {ram} GB (comfortable from {good} GB). Processor cores: {cores}." + (f" Card: {gpu}." if gpu else ""))]
        if card and not gpu:
            out.append(_t(lang, "  Ten program dużo liczy na karcie graficznej, a osobnej tu nie widzę.",
                          "  This program does much of its work on a graphics card, and I see no separate one here."))
        if w.get("tip"):
            out.append("  " + w["tip"]["en" if lang == "en" else "pl"])
        if ram < good:
            out.append(_t(lang, "  Najtańsza poprawa to RAM: [-> Upgrade Readiness]", "  RAM is the cheapest improvement: [-> Upgrade Readiness]"))
        return out
