"""
Warmer than usual  -  hck_GPT  (2.0.0, 2026-12-07)
==================================================
"Czy komputer grzeje się bardziej niż zwykle?" answered from the history
(core/history_alert.py): each part's last 24 h against its own 14 days
before, at the same load, so a gaming evening is not compared with a quiet
desktop week.
"""
from __future__ import annotations

from hck_gpt.responses.common import List, ParseResult, _t


class TempDriftResponses:

    def _resp_temp_drift(self, r: ParseResult, lang: str = "pl") -> List[str]:
        try:
            from core import history_alert as ha
            res = ha.drift()
        except Exception:
            res = {}
        found, compared = res.get("findings") or [], res.get("compared") or []
        if found:
            out = [self.PREFIX + " " + ha.message(found[0], lang)]
            for f in found[1:3]:
                out.append("  " + ha.short(f, lang))
            out.append(_t(lang, "  Wykres z 7 dni i szczyty:  [-> DeepMonitor]",
                          "  The 7-day graph and peaks:  [-> DeepMonitor]"))
            return out
        if not compared:
            return [self.PREFIX + _t(lang,
                " Jeszcze nie umiem porównać: potrzebuję co najmniej doby pracy i dwóch "
                "tygodni wcześniejszej historii z prawdziwymi czujnikami temperatury.",
                " I cannot compare yet: I need at least a day of use and two weeks of "
                "earlier history with real temperature sensors.")]
        out = [self.PREFIX + _t(lang,
                " Nie: nic nie grzeje się bardziej niż zwykle przy podobnym obciążeniu.",
                " No: nothing runs warmer than usual at a similar load.")]
        seen = set()
        for f in compared:
            if f["key"] in seen:
                continue
            seen.add(f["key"])
            out.append(_t(lang,
                f"  {ha.part_name(f, lang)} {ha.band_text(f['band'], lang)}: {f['recent']:.0f} °C, "
                f"zwykle {f['usual']:.0f} °C",
                f"  {ha.part_name(f, lang)} {ha.band_text(f['band'], lang)}: {f['recent']:.0f} °C, "
                f"usually {f['usual']:.0f} °C"))
            if len(seen) >= 4:
                break
        out.append(_t(lang,
            f"  Ostatnia doba kontra 2 tygodnie wcześniej; odezwę się sam, gdy różnica dojdzie do {ha.WARN_DELTA:.0f} °C.",
            f"  The last day against the 2 weeks before; I will speak up myself at {ha.WARN_DELTA:.0f} °C."))
        return out
