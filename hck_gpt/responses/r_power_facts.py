"""
What woke the PC, battery wear  -  hck_GPT  (2.0.0, 2026-12-08)
==============================================================
Answers from core/power_facts.py: the wake history in the System event log
with each wake's source, the devices allowed to wake the PC, and the battery
report's design vs full charge capacity and cycles. Both questions came from
the 2026-12-08 pool (tests/hck_gpt_pool_2026_12_08.json); before, the first
got "I did not understand" and the second the general health check.
"""
from __future__ import annotations

from hck_gpt.responses.common import List, _t

_KIND_PL = {"button": "przycisk zasilania", "device": "urządzenie (mysz, klawiatura, USB)",
            "network": "karta sieciowa", "timer": "zaplanowane zadanie (wake timer)",
            "unknown": "Windows nie podał źródła"}
_KIND_EN = {"button": "the power button", "device": "a device (mouse, keyboard, USB)",
            "network": "the network card", "timer": "a scheduled task (wake timer)",
            "unknown": "Windows did not record a source"}


def _read(*kinds) -> None:
    """Tell "How do I know?" what this answer reads (the Windows event log,
    powercfg). core.power_facts is imported inside the answer, after the
    readers were wrapped, so the wrapping alone would miss the first question
    and the line said "general answer, no reading of this PC" (2026-12-29)."""
    try:
        from hck_gpt import provenance
        for k in kinds:
            provenance.note(k)
    except Exception:
        pass


class PowerFactsResponses:

    def _resp_wake_reason(self, r, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        try:
            from core import power_facts as pf
            _read("events", "windows")          # loaded only now, so "How do I know?" is told here
            wakes = pf.wake_history(10)
            armed = pf.wake_armed_devices()
        except Exception:
            wakes, armed = [], []
        kinds = _KIND_EN if lang == "en" else _KIND_PL
        if not wakes:
            out = [_t(lang,
                      f"{P} W dzienniku Windows nie ma żadnego wybudzenia ze snu. "
                      "Albo komputer nie był usypiany, albo dziennik został wyczyszczony.",
                      f"{P} The Windows log has no wake from sleep. Either the PC was not put "
                      "to sleep, or the log was cleared.")]
        else:
            night = [w for w in wakes if w.get("wake_hour") is not None and 0 <= w["wake_hour"] < 6]
            out = [_t(lang, f"{P} Ostatnie wybudzenia ze snu (z dziennika Windows):",
                            f"{P} The last wakes from sleep (from the Windows log):")]
            for w in wakes[:5]:
                src = kinds.get(w.get("kind"), w.get("source", ""))
                if w.get("kind") in ("device", "network") and w.get("source"):
                    src += f": {w['source']}"
                if w.get("timer"):
                    src += f": {w['timer']}"
                out.append(_t(lang, f"  • {w.get('wake', '?')}  (spał od {w.get('sleep', '?')})  ->  {src}",
                                    f"  • {w.get('wake', '?')}  (asleep since {w.get('sleep', '?')})  ->  {src}"))
            if night:
                out.append(_t(lang,
                              f"  W nocy (0:00-6:00) obudził się {len(night)} z {len(wakes)} razy.",
                              f"  It woke at night (0:00-6:00) {len(night)} of {len(wakes)} times."))
            if any(w.get("kind") == "timer" for w in wakes):
                out.append(_t(lang,
                              "  Budzi go zaplanowane zadanie. Opcje zasilania > Zmień ustawienia zaawansowane > "
                              "Uśpienie > Zezwalaj na czasomierze wznawiania: Wyłącz.",
                              "  A scheduled task wakes it. Power Options > Change advanced settings > "
                              "Sleep > Allow wake timers: Disable."))
            if any(w.get("kind") == "unknown" for w in wakes):
                out.append(_t(lang,
                              "  „Brak źródła” to najczęściej automatyczna konserwacja Windows albo karta sieciowa "
                              "(Wake on LAN). Konserwację wyłączysz w Panelu sterowania > Zabezpieczenia i konserwacja > "
                              "Konserwacja > „Zezwalaj na wybudzanie komputera”.",
                              "  \"No source\" is most often Windows automatic maintenance or the network card "
                              "(Wake on LAN). Maintenance: Control Panel > Security and Maintenance > "
                              "Maintenance > \"Allow scheduled maintenance to wake up my computer\"."))
        if armed:
            names = ", ".join(armed[:5]) + (" …" if len(armed) > 5 else "")
            out.append(_t(lang,
                          f"  Wybudzić komputer mogą teraz ({len(armed)}): {names}.",
                          f"  Allowed to wake the PC now ({len(armed)}): {names}."))
            out.append(_t(lang,
                          "  Żeby mysz albo karta sieciowa go nie budziła: Menedżer urządzeń > urządzenie > "
                          "Właściwości > Zarządzanie energią > odznacz „Zezwalaj temu urządzeniu na wznawianie”.",
                          "  To stop a mouse or network card waking it: Device Manager > the device > "
                          "Properties > Power Management > untick \"Allow this device to wake the computer\"."))
        return out

    def _resp_battery_health(self, r, lang: str = "pl") -> List[str]:
        P = self.PREFIX
        try:
            from core import power_facts as pf
            _read("hardware")
            rep = pf.battery_report()
        except Exception:
            pf, rep = None, {"present": False, "batteries": [], "platform": ""}
        if not rep.get("present"):
            if (rep.get("platform") or "").lower().startswith("desktop"):
                return [_t(lang, f"{P} To komputer stacjonarny: Windows nie widzi tu żadnej baterii.",
                                 f"{P} This is a desktop: Windows sees no battery here."),
                        _t(lang, "  Kondycję baterii sprawdzę na laptopie: pojemność fabryczną, obecną i liczbę cykli.",
                                 "  On a laptop I check the battery's design and current capacity and its cycles.")]
            return [_t(lang, f"{P} Nie udało się odczytać raportu baterii z Windows.",
                             f"{P} I could not read Windows' battery report."),
                    _t(lang, "  Ręcznie: wiersz poleceń > powercfg /batteryreport, potem otwórz plik HTML.",
                             "  By hand: command prompt > powercfg /batteryreport, then open the HTML file.")]
        out = []
        for b in rep["batteries"]:
            pct = b.get("health_pct")
            verdict = pf.health_verdict(pct) if pf else ""
            name = b.get("name") or _t(lang, "Bateria", "Battery")
            if pct is None:
                out.append(_t(lang, f"{P} {name}: Windows nie podaje pojemności, więc nie policzę zużycia.",
                                    f"{P} {name}: Windows does not report the capacity, so I cannot work out the wear."))
                continue
            out.append(_t(lang,
                          f"{P} {name}: {pct}% pojemności fabrycznej "
                          f"({b['full_mwh'] / 1000:.1f} z {b['design_mwh'] / 1000:.1f} Wh).",
                          f"{P} {name}: {pct}% of its design capacity "
                          f"({b['full_mwh'] / 1000:.1f} of {b['design_mwh'] / 1000:.1f} Wh)."))
            if b.get("cycles"):
                out.append(_t(lang, f"  Cykle ładowania: {b['cycles']}.", f"  Charge cycles: {b['cycles']}."))
            out.append({
                "good": _t(lang, "  Dobra kondycja: bateria trzyma prawie tyle, co nowa.",
                                 "  Good shape: it holds nearly as much as when new."),
                "worn": _t(lang, "  Zużyta, ale do używania: czas pracy jest wyraźnie krótszy niż na początku.",
                                 "  Worn but usable: runtime is clearly shorter than when new."),
                "replace": _t(lang, "  Mocno zużyta (poniżej 60%): warto pomyśleć o wymianie.",
                                    "  Heavily worn (under 60%): worth thinking about a replacement."),
            }.get(verdict, ""))
        out.append(_t(lang,
                      "  Żeby wolniej się zużywała: nie trzymaj jej cały czas na 100% przy ładowarce, "
                      "jeśli producent laptopa ma limit ładowania (np. 80%), włącz go.",
                      "  To slow the wear: do not keep it at 100% on the charger all the time; "
                      "if the laptop maker offers a charge limit (e.g. 80%), turn it on."))
        return [x for x in out if x]
