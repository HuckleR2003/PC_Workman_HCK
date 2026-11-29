"""
Sensor answers  -  hck_GPT
==========================
Which temperature is the real one and why a board shows 110-127 °C
(2026-11-21). Kept out of r_hardware.py, which is at its size limit.
Uses the false-sensor flags from core/sensor_sanity.py.
"""
from __future__ import annotations

from hck_gpt.responses.common import List, ParseResult, _t


class SensorResponses:
    def _resp_sensor_truth(self, r: ParseResult, lang: str = "pl") -> List[str]:
        """Which CPU temperature is the real one, and why a board shows
        110-127 °C (2026-11-21, promised on the DeepMonitor page)."""
        ls = self._dm_live()
        lines = [_t(lang, f"{self.PREFIX} Która temperatura jest prawdziwa:",
                          f"{self.PREFIX} Which temperature is the real one:")]
        lines.append(_t(lang,
            "  Procesor: Intel podaje CPU Package (cały układ) i Core Max (najgorętszy rdzeń); "
            "AMD podaje Tctl/Tdie. Tctl na części starszych Ryzenów X ma dodane 10-20 °C dla "
            "wentylatorów, prawdziwa jest Tdie. PC Workman bierze kolejno: CPU Package, "
            "Tctl/Tdie, Package, Core Max.",
            "  CPU: Intel reports CPU Package (the whole chip) and Core Max (the hottest core); "
            "AMD reports Tctl/Tdie. On some older Ryzen X chips Tctl has 10-20 °C added for the "
            "fans; Tdie is the real one. PC Workman takes, in order: CPU Package, Tctl/Tdie, "
            "Package, Core Max."))
        src, t = ls.get("cpu_temp_src", ""), ls.get("cpu_temp", -1)
        if src == "sensor" and t and t > 0:
            lines.append(_t(lang, f"  Teraz: {t:.0f} °C z czujnika procesora.",
                            f"  Now: {t:.0f} °C from the CPU's sensor."))
        elif src == "flagged":
            lines.append(_t(lang, "  Teraz: czujnik procesora podał niemożliwą wartość, więc ją pomijam.",
                            "  Now: the CPU sensor gave an impossible value, so I skip it."))
        else:
            lines.append(_t(lang,
                "  Teraz: to szacunek z obciążenia, nie czujnik. Prawdziwą temperaturę daje LibreHardwareMonitor.",
                "  Now: an estimate from the load, not a sensor. LibreHardwareMonitor gives the real one."))
        lines.append(_t(lang,
            "  Płyta pokazuje 110-127 °C? To zwykle wejście czujnika, do którego nic nie jest "
            "podłączone, albo 127 jako „brak wartości”. Żadna część płyty tak nie pracuje: "
            "komputer by się wyłączył. Takie odczyty oznaczam jako fałszywe i pomijam w "
            "alertach i w nauce normy.",
            "  Board shows 110-127 °C? That is usually a sensor input with nothing connected, "
            "or 127 meaning \"no value\". No part of a board runs that hot: the PC would shut "
            "down. I mark such readings as false and skip them in alerts and in the learned normal."))
        flags = ls.get("sensor_flags") or {}
        try:
            from core.sensor_sanity import reason_text
            temps = {("mbt:" + x.get("name", "")): x.get("c") for x in (ls.get("mb_temps") or [])}
            raw = ls.get("mb_raw") or {}
            shown = 0
            for key, why in flags.items():
                if shown >= 4:
                    break
                val = temps.get(key, raw.get(key))
                name = key[4:] if key.startswith("mbt:") else key
                num = f" ({val:.0f})" if isinstance(val, (int, float)) and val >= 0 else ""
                lines.append(f"  ✗ {name}{num}: {reason_text(why, lang)}")
                shown += 1
            if not flags and ls.get("mb_source"):
                lines.append(_t(lang, "  ✓ Teraz żaden czujnik nie wygląda na fałszywy.",
                                "  ✓ Right now no sensor looks false."))
        except Exception:
            pass
        lines.append("  [-> DeepMonitor]")
        return lines
