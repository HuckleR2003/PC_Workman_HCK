"""
A question about a moment in the past  -  hck_GPT  (2.0.0 week 2, 2026-12-07)
=============================================================================
"Jak wysoka była temperatura wczoraj wieczorem", "co obciążało komputer
ostatniej nocy", "was my pc busy at 3 am", "the last 10 minutes", "this
week against the last". They got the state of right now (audit 2.0,
pattern 3). Now the span comes from hck_gpt/time_window.py and the numbers
from the DeepMonitor history (core/time_travel, a sample every 5 min) and the
per-process hourly stats.
"""
from __future__ import annotations

import re

from hck_gpt.responses.common import List, ParseResult, _t

_OVERVIEW_RE = re.compile(
    r"co (sie )?dzial\w*|co (robil|obciazal|meczyl|zjadal|zzeral|chodzil|dzialalo)\w*|"
    r"what (happened|was running|ran|was going on|loaded|was using)|busy|zajety|obciazony|"
    r"(czy|did) .{0,20}(pracowal|work|run)|activity|aktywnos")


class HistoryWindowResponses:

    def _resp_history_window(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt import time_window as tw
        from hck_gpt.responses.r_sensor_history import _fold, parse_subject
        try:
            from core import time_travel as tt
        except Exception:
            return [self.PREFIX + _t(lang, " Historia czujników jest niedostępna.",
                                     " Sensor history is not available.")]
        raw = getattr(r, "raw_text", "") or ""
        w = tw.parse(raw)
        if not w:
            return self._resp_sensor_history(r, lang)
        t = _fold(raw)
        per = w["pl"] if lang == "pl" else w["en"]
        if w["kind"] == "compare":
            return self._hw_compare(tt, w, t, lang)

        st = tt.stats(since=w["since"], until=w["until"])
        if not st or not st.get("samples"):
            first = tt.first_day_text(tt.stats("all"), lang)
            return [self.PREFIX + _t(lang,
                f" {per[:1].upper() + per[1:]}: nie mam zapisów, PC Workman wtedy nie działał"
                f"{' (albo minęło mniej niż 5 minut od ostatniej próbki)' if w['until'] - w['since'] <= 900 else ''}.",
                f" {per[:1].upper() + per[1:]}: no records, PC Workman was not running then"
                f"{' (or less than 5 minutes passed since the last sample)' if w['until'] - w['since'] <= 900 else ''}."),
                _t(lang, f"  Historia zaczyna się {first}." if first else "  Historia jest jeszcze pusta.",
                   f"  History starts {first}." if first else "  The history is still empty."),
                "  [-> DeepMonitor]"]

        overview = bool(_OVERVIEW_RE.search(t))
        kind, what = parse_subject(t)
        if overview or (kind == "cols" and what == ["cpu_load", "gpu_temp", "gpu_load", "ram_pct"]):
            lines = self._hw_overview(tt, st, w, per, lang)
        elif kind == "part":
            lines = self._sh_part(tt, st, what, per, lang)
        elif kind == "disk":
            lines = self._sh_disk(tt, st, what, per, lang)
        else:
            lines = []
            for col in what:
                lines += self._sh_col(tt, st, col, "today", per, lang, first=not lines)
        span = tw.span_text(w, lang)
        span = f" ({span})" if span else ""
        n_s = st["samples"]
        lines.append(_t(lang,
            f"  Na podstawie {n_s} {'próbki' if n_s == 1 else 'próbek'} co 5 min{span}. ",
            f"  Based on {n_s} sample{'' if n_s == 1 else 's'} every 5 min{span}. ")
            + self._sh_peaks_note(st, lang))
        lines.append("  [-> DeepMonitor]")
        return [ln for ln in lines if ln]

    def _hw_overview(self, tt, st, w, per, lang):
        """What the PC did in the span: load, RAM, and the programs behind it."""
        from hck_gpt import process_usage as pu
        cols = st.get("cols") or {}
        cpu, gpu, ram = cols.get("cpu_load"), cols.get("gpu_load"), cols.get("ram_pct")
        busy = (cpu and cpu["avg"] >= 25) or (gpu and gpu["avg"] >= 40)
        spikes = (cpu and cpu["max"] >= 50) or (gpu and gpu["max"] >= 70)
        if busy:
            how_pl, how_en = "pracował pod obciążeniem", "was under load"
        elif spikes:
            how_pl, how_en = "był głównie spokojny, z okresami dużego obciążenia", "was mostly quiet, with spells of heavy load"
        else:
            how_pl, how_en = "był spokojny", "was quiet"
        head = _t(lang, f" {per[:1].upper() + per[1:]}: komputer {how_pl}.",
                  f" {per[:1].upper() + per[1:]}: the PC {how_en}.")
        lines = [self.PREFIX + head]
        n = lambda v, u: self._sh_num(v, u, lang)  # noqa: E731
        for c, pl, en in ((cpu, "Procesor", "CPU"), (gpu, "Karta graficzna", "Graphics card"),
                          (ram, "RAM", "RAM")):
            if c:
                lines.append(_t(lang,
                    f"  • {pl}: średnio {n(c['avg'], '%')}, szczyt {n(c['max'], '%')} ({tt.when_text(c['max_ts'], lang)})",
                    f"  • {en}: {n(c['avg'], '%')} on average, peak {n(c['max'], '%')} ({tt.when_text(c['max_ts'], lang)})"))
        for col, pl, en in (("cpu_temp", "temperatura procesora", "CPU temperature"),
                            ("gpu_temp", "temperatura karty", "GPU temperature")):
            c = cols.get(col)
            if c:
                lines.append(_t(lang, f"  • {pl}: maks. {n(c['max'], 'C')}",
                                f"  • {en}: max {n(c['max'], 'C')}"))
        top = pu.top_in_window(w["since"], w["until"])
        if top:
            names = ", ".join(f"{a['name']} ({a['cpu_avg']:.0f}% CPU)" for a in top)
            lines.append(_t(lang, f"  Najwięcej pracowały: {names}.",
                            f"  Working hardest: {names}."))
            if any(a["name"] == "msmpeng.exe" for a in top):
                lines.append(_t(lang,
                    "  msmpeng.exe to skan Microsoft Defendera: nocą to zwykle zaplanowane skanowanie.",
                    "  msmpeng.exe is a Microsoft Defender scan: at night it is usually the scheduled one."))
            if w["until"] - w["since"] < 3600:
                lines.append(_t(lang, "  Programy liczę w pełnych godzinach, więc lista obejmuje całą godzinę.",
                                "  Programs are counted per full hour, so the list covers the whole hour."))
        return lines

    def _hw_compare(self, tt, w, t, lang):
        from hck_gpt.responses.r_sensor_history import parse_subject
        kind, what = parse_subject(t)
        cols = what if kind == "cols" else ["cpu_temp", "gpu_temp", "cpu_load", "gpu_load", "ram_pct"]
        if re.search(r"temperatur\w*|\btemp\w*", t):
            cols = ["cpu_temp", "gpu_temp"]
        now = tt.stats(since=w["since"], until=w["until"])
        prev = tt.stats(since=w["prev_since"], until=w["prev_until"])
        if not now.get("samples") or not prev.get("samples"):
            return [self.PREFIX + _t(lang,
                " Do porównania potrzebuję dwóch tygodni historii; na razie mam mniej.",
                " To compare I need two weeks of history; I have less so far."), "  [-> DeepMonitor]"]
        lines = [self.PREFIX + _t(lang, " Ostatnie 7 dni wobec 7 dni wcześniej:",
                                  " The last 7 days against the 7 days before:")]
        for col in cols:
            a, b = (now.get("cols") or {}).get(col), (prev.get("cols") or {}).get(col)
            if not a or not b:
                continue
            unit = tt.COLUMNS.get(col, "")
            n = lambda v: self._sh_num(v, unit, lang)  # noqa: E731
            name_pl, name_en = tt.NAMES.get(col, (col, col))
            d = a["avg"] - b["avg"]
            trend = (_t(lang, "bez zmian", "no change") if abs(d) < max(0.03 * abs(b["avg"]), 0.5) else
                     _t(lang, f"o {n(abs(d))} {'więcej' if d > 0 else 'mniej'}",
                        f"{n(abs(d))} {'higher' if d > 0 else 'lower'}"))
            lines.append(_t(lang,
                f"  • {name_pl}: średnio {n(a['avg'])} wobec {n(b['avg'])} ({trend}); szczyt {n(a['max'])} wobec {n(b['max'])}",
                f"  • {name_en}: {n(a['avg'])} on average against {n(b['avg'])} ({trend}); peak {n(a['max'])} against {n(b['max'])}"))
        lines.append(_t(lang, f"  Próbki: {now['samples']} i {prev['samples']}, co 5 min.",
                        f"  Samples: {now['samples']} and {prev['samples']}, every 5 min."))
        # a week has 2016 five-minute slots; say when one side is thin
        thin = min(now["samples"], prev["samples"])
        if thin < 0.4 * max(now["samples"], prev["samples"]):
            days = thin * 300 / 86400
            lines.append(_t(lang,
                f"  Uwaga: jedna strona ma tylko ok. {days:.1f} doby zapisów, więc porównanie jest orientacyjne.",
                f"  Note: one side has only about {days:.1f} days of records, so take the comparison as rough."))
        lines.append("  [-> DeepMonitor]")
        return lines
