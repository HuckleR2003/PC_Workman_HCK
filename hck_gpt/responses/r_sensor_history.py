"""
Sensor history answers  -  hck_GPT  (2.0.0, 2026-12-06)
=======================================================
DeepMonitor time travel in the chat: min, max and average of a sensor over
a period, when the peak happened, and today against the period.

    sensor_history   "jak zmieniała się temperatura GPU przez ostatnie 7 dni"
                     "jaki jest stan: procesor? min, max i średnia z miesiąca"
                     "max cpu temperature this week", "średnie obciążenie RAM dzisiaj"

Numbers come from core.time_travel (DeepMonitor history: one sample every
5 minutes, kept 183 days). The answer says how many samples it rests on.
Since 07.12 each sample also keeps the min and max seen every 2 s before it,
so a short spike counts; for older samples the answer says a spike shorter
than 5 minutes may be missing.
"""
from __future__ import annotations

import re

from hck_gpt.responses.common import List, ParseResult, _t

_UNIT = {"C": "°C", "%": "%", "W": "W", "MHz": "MHz", "GB": "GB", "V": "V"}
_DEC = {"C": 1, "%": 1, "W": 1, "MHz": 0, "GB": 2, "V": 3}

# component -> its stored columns, most telling first
_PARTS = {
    "cpu":   ["cpu_temp", "cpu_load", "cpu_power", "cpu_mhz", "mb_volt_vcore"],
    "gpu":   ["gpu_temp", "gpu_load", "gpu_power", "gpu_vram_pct"],
    "board": ["mb_temp_sys", "mb_temp_vrm", "mb_volt_12v", "mb_volt_5v", "mb_volt_33v"],
    "ram":   ["ram_pct", "ram_used_gb", "swap_pct"],
}
_PART_NAME = {"cpu": ("Procesor", "CPU"), "gpu": ("Karta graficzna", "Graphics card"),
              "board": ("Płyta główna", "Motherboard"), "ram": ("Pamięć RAM", "RAM"),
              "disk": ("Dyski", "Drives")}
# short names inside a component answer
_SHORT = {
    "cpu_temp": ("temperatura", "temperature"), "gpu_temp": ("temperatura", "temperature"),
    "cpu_load": ("obciążenie", "load"), "gpu_load": ("obciążenie", "load"),
    "cpu_power": ("pobór mocy", "power draw"), "gpu_power": ("pobór mocy", "power draw"),
    "cpu_mhz": ("taktowanie", "clock"), "mb_volt_vcore": ("Vcore", "Vcore"),
    "gpu_vram_pct": ("VRAM", "VRAM"), "mb_temp_sys": ("temperatura płyty", "board temperature"),
    "mb_temp_vrm": ("VRM", "VRM"), "mb_volt_12v": ("12V", "12V"), "mb_volt_5v": ("5V", "5V"),
    "mb_volt_33v": ("3.3V", "3.3V"), "ram_pct": ("zajętość", "usage"),
    "ram_used_gb": ("użyta", "used"), "swap_pct": ("plik wymiany", "swap"),
}
_RAIL = {"mb_volt_12v": 12.0, "mb_volt_5v": 5.0, "mb_volt_33v": 3.3}


def _fold(text: str) -> str:
    try:
        from hck_gpt.intents.semantic_rules import _fold as f
        return f(text)
    except Exception:
        return (text or "").lower()


def parse_period(t: str) -> str:
    if re.search(r"od poczatku|cal\w* histori|wszystk\w*|all history|all time|\bever\b|kiedykolwiek", t):
        return "all"
    if re.search(r"miesiac\w*|30 dni|\bmonth\b|30 days", t):
        return "month"
    if re.search(r"\b3 dni\b|trzy dni|\b3 days\b|three days", t):
        return "3d"
    if re.search(r"\b7 dni\b|siedem dni|tydzien|tygodni\w*|\bweek\b|\b7 days\b", t):
        return "7d"
    if re.search(r"\bdzis\w*|\btoday\b", t):
        return "today"
    return "7d"


def parse_subject(t: str):
    """('cols', [col, ...]) | ('part', part) | ('disk', 'C:' or None)"""
    part = None
    if re.search(r"kart\w* graficzn\w*|\bkart(a|y|e|o)\b|\bgpu\b|grafik\w*|graphics", t):
        part = "gpu"
    elif re.search(r"procesor\w*|\bcpu\b|processor", t):
        part = "cpu"
    elif re.search(r"plyt\w*|motherboard|\bboard\b", t):
        part = "board"
    for rx, col in ((r"\bvrm\b", "mb_temp_vrm"), (r"vcore", "mb_volt_vcore"),
                    (r"\b12 ?v\b", "mb_volt_12v"), (r"\b3 3 ?v\b|\b33v\b", "mb_volt_33v"),
                    (r"\b5 ?v\b", "mb_volt_5v"), (r"vram", "gpu_vram_pct"),
                    (r"swap|plik\w* wymiany", "swap_pct")):
        if re.search(rx, t):
            return "cols", [col]
    m = re.search(r"(?:dysk\w*|drive|disk)\s+([a-z])\b", t)
    if m or re.search(r"dysk\w*|\bdrives?\b|\bdisks?\b", t):
        return "disk", (m.group(1).upper() + ":") if m else None
    if part is None and re.search(r"\bram\b|pamiec\w*|\bmemory\b", t):
        if re.search(r"uzyt\w*|\bused\b|\bgb\b", t):
            return "cols", ["ram_used_gb"]
        return "cols", ["ram_pct"]
    metric = None
    if re.search(r"temperatur\w*|\btemp\b|stopni\w*|grzal\w*|\bhot\b", t):
        metric = "temp"
    elif re.search(r"obciazen\w*|\bload\b|uzyci\w*|usage", t):
        metric = "load"
    elif re.search(r"zegar\w*|taktowan\w*|\bmhz\b|\bghz\b|clock", t):
        metric = "mhz"
    elif re.search(r"\bmoc\w*|pobor\w*|\bwat\w*|power", t):
        metric = "power"
    if metric:
        if part == "board":
            return "cols", ["mb_temp_sys"] if metric == "temp" else ["mb_volt_12v"]
        parts = [part] if part else ["cpu", "gpu"]
        if metric == "mhz":
            parts = ["cpu"]
        return "cols", [f"{p}_{metric}" for p in parts]
    if part:
        return "part", part
    return "cols", ["cpu_load", "gpu_temp", "gpu_load", "ram_pct"]


class SensorHistoryResponses:

    def _resp_sensor_history(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core import time_travel as tt
        except Exception:
            return [self.PREFIX + _t(lang, " Historia czujników jest niedostępna.",
                                     " Sensor history is not available.")]
        t = _fold(getattr(r, "raw_text", "") or "")
        period = parse_period(t)
        st = tt.stats(period)
        per = tt.describe(period, lang)
        if not st:
            return [self.PREFIX + _t(lang,
                " Nie mam jeszcze historii czujników. DeepMonitor zapisuje próbkę co 5 minut, "
                "gdy PC Workman działa; po kilku godzinach odpowiem liczbami.",
                " There is no sensor history yet. DeepMonitor saves a sample every 5 minutes while "
                "PC Workman runs; give it a few hours and I will answer with numbers."),
                "  [-> DeepMonitor]"]
        if not st.get("samples"):
            all_st = tt.stats("all")
            first = tt.first_day_text(all_st, lang)
            return [self.PREFIX + _t(lang,
                f" {per.capitalize()} nie mam zapisów: PC Workman wtedy nie działał.",
                f" No records {per}: PC Workman was not running then."),
                _t(lang, f"  Historia zaczyna się {first}. Zapytaj np. o 7 dni albo o całą historię.",
                   f"  History starts {first}. Ask about 7 days or all history instead.")
                if first else "",
                "  [-> DeepMonitor]"]
        kind, what = parse_subject(t)
        if kind == "part":
            lines = self._sh_part(tt, st, what, per, lang)
        elif kind == "disk":
            lines = self._sh_disk(tt, st, what, per, lang)
        else:
            lines = []
            for col in what:
                lines += self._sh_col(tt, st, col, period, per, lang, first=not lines)
        lines.append(_t(lang,
            f"  Na podstawie {st['samples']} próbek co 5 min, {tt.first_day_text(st, lang)}. ",
            f"  Based on {st['samples']} samples every 5 min, {tt.first_day_text(st, lang)}. ")
            + self._sh_peaks_note(st, lang))
        lines.append("  [-> DeepMonitor]")
        return [ln for ln in lines if ln]

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def _sh_peaks_note(st, lang):
        """How far min and max can be trusted: 2-second extremes or samples only."""
        n, pk = st.get("samples", 0), st.get("peak_rows", 0)
        if n and pk >= n:
            return _t(lang, "Min i max obejmują też krótkie skoki, łapane co 2 s.",
                      "Min and max include short spikes too, caught every 2 s.")
        if pk:
            return _t(lang,
                      f"Min i max z ostatnich {pk} próbek obejmują skoki łapane co 2 s; "
                      "w starszych skok krótszy niż 5 minut mógł się nie zapisać.",
                      f"Min and max of the last {pk} samples include spikes caught every 2 s; "
                      "in older ones a spike shorter than 5 minutes may be missing.")
        return _t(lang, "Skok krótszy niż 5 minut mógł się nie zapisać.",
                  "A spike shorter than 5 minutes may be missing.")

    @staticmethod
    def _sh_num(v, unit, lang):
        s = f"{v:.{_DEC.get(unit, 1)}f}"
        if lang != "en":
            s = s.replace(".", ",")
        return f"{s} {_UNIT.get(unit, unit)}".replace(" %", "%")

    def _sh_verdict(self, col, c, lang):
        unit = __import__("core.time_travel", fromlist=["COLUMNS"]).COLUMNS.get(col)
        if unit == "C":
            mx = c["max"]
            if mx < 80:
                return _t(lang, "  W normie: szczyt poniżej 80 °C.", "  Fine: the peak stayed under 80 °C.")
            if mx < 90:
                return _t(lang, "  Szczyt wysoko (80-89 °C): w grach jeszcze dopuszczalne, ale sprawdź kurz i obieg powietrza.",
                          "  High peak (80-89 °C): acceptable in games, but check dust and airflow.")
            return _t(lang, "  Szczyt za wysoko (90 °C i więcej): sprawdź chłodzenie i pastę.",
                      "  Peak too high (90 °C or more): check the cooling and the paste.")
        if col in _RAIL:
            nom = _RAIL[col]
            ok = nom * 0.95 <= c["min"] and c["max"] <= nom * 1.05
            return (_t(lang, "  W normie ATX (±5%).", "  Within the ATX limit (±5%).") if ok else
                    _t(lang, "  Poza normą ATX (±5%): jeśli to nie błąd odczytu, sprawdź zasilacz.",
                       "  Outside the ATX limit (±5%): unless it is a misreading, check the power supply."))
        return ""

    def _sh_col(self, tt, st, col, period, per, lang, first=True):
        unit = tt.COLUMNS.get(col, "")
        name_pl, name_en = tt.NAMES.get(col, (col, col))
        c = (st.get("cols") or {}).get(col)
        head = self.PREFIX if first else " "
        if not c:
            return [head + _t(lang,
                f" {name_pl[:1].upper() + name_pl[1:]}: brak zapisów {per}. Ten czujnik nie był odczytywany "
                "(płyta i temperatura procesora wymagają LibreHardwareMonitor).",
                f" {name_en[:1].upper() + name_en[1:]}: no records {per}. This sensor was not read "
                "(board sensors and CPU temperature need LibreHardwareMonitor).")]
        n = lambda v: self._sh_num(v, unit, lang)  # noqa: E731
        out = [head + _t(lang,
            f" {name_pl[:1].upper() + name_pl[1:]} {per}: od {n(c['min'])} do {n(c['max'])}, średnio {n(c['avg'])}.",
            f" {name_en[:1].upper() + name_en[1:]} {per}: from {n(c['min'])} to {n(c['max'])}, {n(c['avg'])} on average."),
            _t(lang, f"  Najwyżej: {tt.when_text(c['max_ts'], lang)}, najniżej: {tt.when_text(c['min_ts'], lang)}.",
               f"  Highest: {tt.when_text(c['max_ts'], lang)}, lowest: {tt.when_text(c['min_ts'], lang)}.")]
        if period != "today":
            today = (tt.stats("today").get("cols") or {}).get(col)
            if today and today.get("n", 0) >= 3:
                d = today["avg"] - c["avg"]
                if abs(d) < (0.05 * abs(c["avg"]) or 0.01):
                    out.append(_t(lang, f"  Dziś średnio {n(today['avg'])}, tyle co zwykle.",
                                  f"  Today {n(today['avg'])} on average, the same as usual."))
                else:
                    more_pl, more_en = ("więcej", "more") if d > 0 else ("mniej", "less")
                    out.append(_t(lang,
                        f"  Dziś średnio {n(today['avg'])}, o {n(abs(d))} {more_pl} niż średnia {per}.",
                        f"  Today {n(today['avg'])} on average, {n(abs(d))} {more_en} than the average {per}."))
        v = self._sh_verdict(col, c, lang)
        if v:
            out.append(v)
        return out

    def _sh_part(self, tt, st, part, per, lang):
        pl, en = _PART_NAME.get(part, (part, part))
        out = [self.PREFIX + _t(lang, f" {pl} {per}:", f" {en} {per}:")]
        verdict = ""
        for col in _PARTS.get(part, []):
            c = (st.get("cols") or {}).get(col)
            if not c:
                continue
            unit = tt.COLUMNS.get(col, "")
            n = lambda v, u=unit: self._sh_num(v, u, lang)  # noqa: E731
            s_pl, s_en = _SHORT.get(col, (col, col))
            out.append(_t(lang,
                f"  • {s_pl}: {n(c['min'])} - {n(c['max'])}, średnio {n(c['avg'])}",
                f"  • {s_en}: {n(c['min'])} - {n(c['max'])}, {n(c['avg'])} on average"))
            if not verdict:
                verdict = self._sh_verdict(col, c, lang)
        if len(out) == 1:
            out.append(_t(lang,
                "  Brak zapisów tych czujników. Płyta główna i temperatura procesora wymagają LibreHardwareMonitor.",
                "  No records of these sensors. Board sensors and CPU temperature need LibreHardwareMonitor."))
        elif verdict:
            out.append(verdict)
        return out

    def _sh_disk(self, tt, st, drive, per, lang):
        disks = st.get("disks") or {}
        mounts = [m for m in disks if not drive or m.upper().startswith(drive)]
        if not mounts:
            return [self.PREFIX + _t(lang, f" Brak zapisów dysku {drive or ''} {per}.".replace("  ", " "),
                                     f" No records of drive {drive or ''} {per}.".replace("  ", " "))]
        out = [self.PREFIX + _t(lang, f" Dyski {per}:", f" Drives {per}:")]
        for m in mounts:
            p = disks[m].get("pct")
            f = disks[m].get("free_gb")
            if not p:
                continue
            free = (_t(lang, f", wolne od {self._sh_num(f['min'], 'GB', lang)} do {self._sh_num(f['max'], 'GB', lang)}",
                       f", free {self._sh_num(f['min'], 'GB', lang)} to {self._sh_num(f['max'], 'GB', lang)}")
                    if f else "")
            out.append(_t(lang,
                f"  • {m.rstrip(chr(92))} zajęte {self._sh_num(p['min'], '%', lang)} - {self._sh_num(p['max'], '%', lang)}{free}",
                f"  • {m.rstrip(chr(92))} used {self._sh_num(p['min'], '%', lang)} - {self._sh_num(p['max'], '%', lang)}{free}"))
            if p["max"] >= 90:
                out.append(_t(lang, "    Ponad 90% zajęte: Windows zwalnia, gdy brakuje miejsca. [-> Cleanup]",
                              "    Over 90% full: Windows slows down when space runs out. [-> Cleanup]"))
        return out
