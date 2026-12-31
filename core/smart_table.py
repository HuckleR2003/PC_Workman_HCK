"""core/smart_table.py - the S.M.A.R.T. view's rows (2.1.0, Marcin 28.12)
======================================================================
One table per drive, like CrystalDiskInfo's, but every row has a plain name
and one line of what it means:

    NVMe        the drive's health log (page 02h), no administrator needed
    SATA        the drive's statistics log (04h), no administrator needed;
                the classic attribute table (current / worst / threshold /
                raw) when Windows gives it, which is to an administrator only

Attribute names are the usual ones: makers may use an ID differently, and
the table says so. Nothing here reads a drive; it only formats what
core.disk_health and core.disk_center already read. Never raises.

    rows(d, lang) -> (kind, [row]); kind: "nvme" | "ata" | "stats" | "none"
    row = {id, name, meaning, current, worst, threshold, raw, alert}
"""
from __future__ import annotations


def _t(lang, pl, en):
    return pl if lang == "pl" else en


# id: (English name, Polish name, English meaning, Polish meaning)
ATA = {
    0x01: ("Read Error Rate", "Błędy odczytu (wskaźnik)", "How often reading needed a retry. The raw number means "
           "something different for each maker.", "Jak często odczyt wymagał ponowienia. Surowa liczba znaczy u "
           "każdego producenta co innego."),
    0x02: ("Throughput Performance", "Wydajność przesyłu", "The drive's own measure of its speed.",
           "Własna miara szybkości dysku."),
    0x03: ("Spin-Up Time", "Czas rozkręcania", "How long the platters take to reach full speed (HDD).",
           "Ile trwa rozkręcenie talerzy (HDD)."),
    0x04: ("Start/Stop Count", "Liczba startów i zatrzymań", "How many times the platters started and stopped.",
           "Ile razy talerze ruszyły i stanęły."),
    0x05: ("Reallocated Sectors Count", "Sektory realokowane", "Sectors the drive replaced with spare ones. "
           "Watch whether it grows.", "Sektory zastąpione zapasowymi. Obserwuj, czy liczba rośnie."),
    0x07: ("Seek Error Rate", "Błędy pozycjonowania", "Head positioning errors (HDD); maker-specific raw value.",
           "Błędy ustawiania głowicy (HDD); surowa wartość zależy od producenta."),
    0x08: ("Seek Time Performance", "Wydajność pozycjonowania", "The drive's own measure of seek speed.",
           "Własna miara szybkości pozycjonowania."),
    0x09: ("Power-On Hours", "Czas pracy", "Hours the drive has been switched on.",
           "Godziny, przez które dysk był włączony."),
    0x0A: ("Spin Retry Count", "Ponowne rozkręcanie", "Platters that needed a second try to spin up (HDD).",
           "Ile razy talerze nie rozkręciły się za pierwszym razem (HDD)."),
    0x0B: ("Calibration Retry Count", "Ponowna kalibracja", "Calibrations that needed another try (HDD).",
           "Kalibracje, które trzeba było powtórzyć (HDD)."),
    0x0C: ("Power Cycle Count", "Liczba włączeń", "How many times the drive was powered on.",
           "Ile razy dysk był włączany."),
    0xAA: ("Available Reserved Space", "Dostępny zapas", "Spare blocks left (SSD, maker-specific).",
           "Ile zostało zapasowych bloków (SSD, zależy od producenta)."),
    0xAB: ("Program Fail Count", "Błędy zapisu komórek", "Writes to flash that failed (SSD).",
           "Nieudane zapisy do pamięci flash (SSD)."),
    0xAC: ("Erase Fail Count", "Błędy kasowania komórek", "Erases of flash that failed (SSD).",
           "Nieudane kasowania pamięci flash (SSD)."),
    0xAD: ("Wear Leveling Count", "Wyrównywanie zużycia", "How evenly the flash wears (SSD, maker-specific).",
           "Jak równo zużywa się pamięć flash (SSD, zależy od producenta)."),
    0xAE: ("Unexpected Power Loss", "Nagłe utraty zasilania", "Times power went away without a proper shutdown.",
           "Ile razy zasilanie zniknęło bez poprawnego wyłączenia."),
    0xB1: ("Wear Leveling Count", "Wyrównywanie zużycia", "Flash wear; the current value falls as it wears (SSD).",
           "Zużycie pamięci flash; bieżąca wartość spada z zużyciem (SSD)."),
    0xB3: ("Used Reserved Block Count", "Użyte bloki zapasowe", "Spare blocks already used (SSD).",
           "Ile zapasowych bloków już użyto (SSD)."),
    0xB5: ("Program Fail Count", "Błędy zapisu komórek", "Writes to flash that failed (SSD).",
           "Nieudane zapisy do pamięci flash (SSD)."),
    0xB6: ("Erase Fail Count", "Błędy kasowania komórek", "Erases of flash that failed (SSD).",
           "Nieudane kasowania pamięci flash (SSD)."),
    0xB7: ("Runtime Bad Block / SATA Downshift", "Złe bloki w pracy / spadek prędkości SATA",
           "Maker-specific: bad blocks found in use, or SATA speed drops.",
           "Zależnie od producenta: złe bloki wykryte w pracy albo spadki prędkości SATA."),
    0xB8: ("End-to-End Error", "Błąd ścieżki danych", "Data that changed inside the drive's cache.",
           "Dane, które zmieniły się w pamięci podręcznej dysku."),
    0xBB: ("Reported Uncorrectable Errors", "Zgłoszone błędy nie do naprawienia",
           "Reads the drive could not fix and reported to Windows. Back up if it is not zero.",
           "Odczyty, których dysk nie naprawił i zgłosił Windows. Jeśli nie zero, zrób kopię."),
    0xBC: ("Command Timeout", "Przekroczony czas polecenia", "Commands that took too long; often power or cable.",
           "Polecenia, które trwały za długo; często zasilanie albo kabel."),
    0xBD: ("High Fly Writes", "Zapis przy za wysokiej głowicy", "Writes with the head too high (HDD).",
           "Zapisy przy zbyt wysoko uniesionej głowicy (HDD)."),
    0xBE: ("Airflow Temperature", "Temperatura powietrza", "Temperature of the air around the drive.",
           "Temperatura powietrza przy dysku."),
    0xBF: ("G-Sense Error Rate", "Wstrząsy", "Shocks the drive felt (HDD).", "Wstrząsy, które dysk odczuł (HDD)."),
    0xC0: ("Power-off Retract Count", "Awaryjne parkowania głowicy", "Heads parked because power went away (HDD).",
           "Parkowania głowicy po zaniku zasilania (HDD)."),
    0xC1: ("Load/Unload Cycle Count", "Cykle parkowania głowicy", "How many times the heads parked (HDD).",
           "Ile razy głowice zaparkowały (HDD)."),
    0xC2: ("Temperature", "Temperatura", "The drive's temperature; the low byte is degrees Celsius.",
           "Temperatura dysku; najniższy bajt to stopnie Celsjusza."),
    0xC3: ("Hardware ECC Recovered", "Błędy poprawione sprzętowo", "Errors the drive corrected itself; "
           "maker-specific raw value.", "Błędy, które dysk sam poprawił; surowa wartość zależy od producenta."),
    0xC4: ("Reallocation Event Count", "Zdarzenia realokacji", "How many times sectors were moved to spare ones.",
           "Ile razy sektory przenoszono na zapasowe."),
    0xC5: ("Current Pending Sector Count", "Sektory oczekujące", "Sectors the drive cannot read reliably now. "
           "Back up if it is not zero.", "Sektory, których dysk nie umie teraz pewnie odczytać. Jeśli nie zero, "
           "zrób kopię."),
    0xC6: ("Uncorrectable Sector Count", "Sektory nie do odczytania", "Sectors unreadable even after correction. "
           "Back up if it is not zero.", "Sektory nieczytelne nawet po poprawkach. Jeśli nie zero, zrób kopię."),
    0xC7: ("UltraDMA CRC Error Count", "Błędy przesyłu po kablu", "Transfer errors over the cable: usually the "
           "SATA cable or port.", "Błędy przesyłu po kablu: zwykle kabel SATA albo gniazdo."),
    0xC8: ("Write Error Rate", "Błędy zapisu (wskaźnik)", "How often writing needed a retry (HDD).",
           "Jak często zapis wymagał ponowienia (HDD)."),
    0xCA: ("Percentage Lifetime Used", "Zużyta żywotność", "How much of the rated life is used (SSD).",
           "Ile przewidzianej żywotności zużyto (SSD)."),
    0xE7: ("SSD Life Left", "Pozostałe życie SSD", "Life left as the maker counts it (SSD).",
           "Pozostałe życie liczone przez producenta (SSD)."),
    0xE8: ("Available Reserved Space", "Dostępny zapas", "Spare blocks left (SSD).",
           "Ile zostało zapasowych bloków (SSD)."),
    0xE9: ("Media Wearout Indicator", "Wskaźnik zużycia", "Flash wear; the current value falls as it wears (SSD).",
           "Zużycie pamięci flash; bieżąca wartość spada z zużyciem (SSD)."),
    0xF1: ("Total Host Writes", "Łącznie zapisano", "Data written by the computer; the unit depends on the maker.",
           "Dane zapisane przez komputer; jednostka zależy od producenta."),
    0xF2: ("Total Host Reads", "Łącznie odczytano", "Data read by the computer; the unit depends on the maker.",
           "Dane odczytane przez komputer; jednostka zależy od producenta."),
}
ALERT_ATA = {0x05, 0xBB, 0xC5, 0xC6}           # not zero: worth a look (as CrystalDiskInfo's Caution)


def _tb(n) -> str:
    return f"{n / 1e12:.2f} TB"


def _nvme_rows(d: dict, lang: str) -> list:
    h = d.get("nvme_log") or {}
    if not h:
        return []
    def row(i, en, pl, men, mpl, raw, alert=False):
        return {"id": f"{i:02X}", "name": _t(lang, pl, en), "meaning": _t(lang, mpl, men), "current": None,
                "worst": None, "threshold": None, "raw": raw, "alert": alert}
    out = [
        row(0x01, "Critical Warning", "Ostrzeżenie krytyczne", "Warning bits the drive raised; 0 = none.",
            "Bity ostrzeżeń, które dysk podniósł; 0 = brak.", f"0x{int(h.get('crit_warn') or 0):02X}",
            bool(h.get("crit_warn"))),
        row(0x02, "Composite Temperature", "Temperatura", "The drive's temperature now.", "Temperatura dysku teraz.",
            f"{h['temp']:.0f} °C" if h.get("temp") is not None else "-"),
        row(0x03, "Available Spare", "Dostępny zapas", "Spare cells left, in percent.",
            "Ile zostało zapasowych komórek, w procentach.", f"{h.get('spare_pct')} %"),
        row(0x04, "Available Spare Threshold", "Próg zapasu", "Below this the drive warns.",
            "Poniżej tej wartości dysk ostrzega.", f"{h.get('spare_thr')} %"),
        row(0x05, "Percentage Used", "Zużycie", "The maker's estimate of life used; 100 = rated life reached, "
            "not a failure.", "Szacunek producenta, ile życia zużyto; 100 = koniec przewidzianej żywotności, nie "
            "awaria.", f"{h.get('used_pct')} %", (h.get("used_pct") or 0) >= 100),
        row(0x06, "Data Units Read", "Odczytano", "Data the computer read from the drive.",
            "Dane odczytane przez komputer.", _tb(h.get("bytes_read") or 0)),
        row(0x07, "Data Units Written", "Zapisano", "Data the computer wrote to the drive.",
            "Dane zapisane przez komputer.", _tb(h.get("bytes_written") or 0)),
        row(0x08, "Host Read Commands", "Polecenia odczytu", "Read commands from the computer.",
            "Polecenia odczytu od komputera.", f"{h.get('host_reads', 0):,}"),
        row(0x09, "Host Write Commands", "Polecenia zapisu", "Write commands from the computer.",
            "Polecenia zapisu od komputera.", f"{h.get('host_writes', 0):,}"),
        row(0x0A, "Controller Busy Time", "Czas zajętości kontrolera", "Minutes the controller was busy.",
            "Minuty pracy kontrolera.", f"{h.get('busy_min', 0):,} min"),
        row(0x0B, "Power Cycles", "Liczba włączeń", "How many times the drive was powered on.",
            "Ile razy dysk był włączany.", f"{h.get('power_cycles', 0):,}"),
        row(0x0C, "Power On Hours", "Czas pracy", "Hours the drive has been switched on.",
            "Godziny, przez które dysk był włączony.", f"{h.get('power_on_h', 0):,} h"),
        row(0x0D, "Unsafe Shutdowns", "Nagłe wyłączenia", "Power cuts without a proper shutdown.",
            "Wyłączenia bez poprawnego zamknięcia.", f"{h.get('unsafe', 0):,}"),
        row(0x0E, "Media and Data Integrity Errors", "Błędy nośnika", "Errors the drive could not fix. Back up "
            "if it is not zero.", "Błędy, których dysk nie naprawił. Jeśli nie zero, zrób kopię.",
            f"{h.get('media_err', 0):,}", bool(h.get("media_err"))),
        row(0x0F, "Error Information Log Entries", "Wpisy w dzienniku błędów", "Entries in the drive's error log; "
            "often harmless commands it refused.", "Wpisy w dzienniku błędów dysku; często niegroźne odrzucone "
            "polecenia.", f"{h.get('err_log', 0):,}"),
        row(0x10, "Warning Temperature Time", "Czas powyżej ostrzeżenia", "Minutes above the warning temperature.",
            "Minuty powyżej temperatury ostrzegawczej.", f"{h.get('warn_temp_min', 0):,} min"),
        row(0x11, "Critical Temperature Time", "Czas powyżej krytycznej", "Minutes above the critical temperature.",
            "Minuty powyżej temperatury krytycznej.", f"{h.get('crit_temp_min', 0):,} min",
            bool(h.get("crit_temp_min"))),
    ]
    if lang == "pl":
        for r in out:
            r["raw"] = r["raw"].replace(",", " ").replace(".", ",") if r["raw"][:1].isdigit() else r["raw"]
    return out


STATS = (  # key, page.offset, English, Polish, English meaning, Polish meaning, alert when > 0
    ("power_on_h", "1.10", "Power-On Hours", "Czas pracy", "Hours the drive has been switched on.",
     "Godziny, przez które dysk był włączony.", False),
    ("power_cycles", "1.08", "Power Cycles", "Liczba włączeń", "How many times the drive was powered on.",
     "Ile razy dysk był włączany.", False),
    ("bytes_written", "1.18", "Data Written", "Zapisano", "Data the computer wrote to the drive.",
     "Dane zapisane przez komputer.", False),
    ("bytes_read", "1.28", "Data Read", "Odczytano", "Data the computer read from the drive.",
     "Dane odczytane przez komputer.", False),
    ("reported_unc", "4.08", "Reported Uncorrectable Errors", "Zgłoszone błędy nie do naprawienia",
     "Reads the drive could not fix and reported to Windows. Back up if it is not zero.",
     "Odczyty, których dysk nie naprawił i zgłosił Windows. Jeśli nie zero, zrób kopię.", True),
    ("cmd_resets", "4.10", "Resets During Commands", "Resety w trakcie poleceń",
     "Commands interrupted by a reset; often power or cable.", "Polecenia przerwane resetem; często zasilanie "
     "albo kabel.", False),
    ("temp_now", "5.08", "Current Temperature", "Temperatura teraz", "The drive's temperature now.",
     "Temperatura dysku teraz.", False),
    ("temp_high", "5.20", "Highest Temperature", "Najwyższa temperatura", "The hottest the drive has been.",
     "Najwyższa temperatura w życiu dysku.", False),
    ("temp_low", "5.28", "Lowest Temperature", "Najniższa temperatura", "The coldest the drive has been.",
     "Najniższa temperatura w życiu dysku.", False),
    ("temp_max_spec", "5.58", "Specified Maximum Temperature", "Dopuszczalna temperatura",
     "The maker's maximum operating temperature.", "Najwyższa temperatura pracy według producenta.", False),
    ("hw_resets", "6.08", "Hardware Resets", "Resety sprzętowe", "Times the drive was reset by the computer.",
     "Ile razy komputer zresetował dysk.", False),
    ("crc", "6.18", "Interface CRC Errors", "Błędy przesyłu po kablu", "Transfer errors over the cable: usually "
     "the SATA cable or port, not the drive.", "Błędy przesyłu po kablu: zwykle kabel SATA albo gniazdo, nie dysk.",
     False),
    ("endurance_used", "7.08", "Percentage Used Endurance", "Zużycie wg dysku", "The maker's estimate of life "
     "used; 100 = rated life reached, not a failure.", "Szacunek producenta, ile życia zużyto; 100 = koniec "
     "przewidzianej żywotności, nie awaria.", False),
)


def _stat_value(key, v, lang):
    if key.startswith("bytes_"):
        s = _tb(v)
    elif key.startswith("temp"):
        s = f"{v:.0f} °C"
    elif key == "power_on_h":
        s = f"{int(v):,} h"
    elif key == "endurance_used":
        s = f"{int(v)} %"
    else:
        s = f"{int(v):,}"
    return s.replace(",", " ").replace(".", ",") if lang == "pl" else s


def _stats_rows(d: dict, lang: str) -> list:
    st = d.get("stats") or {}
    out = []
    for key, pid, en, pl, men, mpl, alert in STATS:
        if st.get(key) is None:
            continue
        out.append({"id": pid, "name": _t(lang, pl, en), "meaning": _t(lang, mpl, men), "current": None,
                    "worst": None, "threshold": None, "raw": _stat_value(key, st[key], lang),
                    "alert": bool(alert and st[key])})
    return out


def _ata_rows(d: dict, lang: str) -> list:
    out = []
    for a in d.get("smart_table") or []:
        aid = int(a.get("id") or 0)
        name = ATA.get(aid)
        raw = int(a.get("raw") or 0)
        if aid == 0xC2 or aid == 0xBE:
            raw_s = f"{raw & 0xFF} °C"
        elif aid == 0x09:
            raw_s = f"{raw & 0xFFFFFFFF:,} h"
        else:
            raw_s = f"{raw:,}"
        if lang == "pl":
            raw_s = raw_s.replace(",", " ")
        thr = a.get("threshold")
        crossed = thr not in (None, 0) and a.get("current") is not None and a["current"] <= thr
        out.append({"id": f"{aid:02X}",
                    "name": _t(lang, name[1], name[0]) if name else _t(lang, "Atrybut producenta", "Maker's attribute"),
                    "meaning": _t(lang, name[3], name[2]) if name else _t(
                        lang, "Producent nie opisuje go publicznie.", "The maker does not describe it publicly."),
                    "current": a.get("current"), "worst": a.get("worst"), "threshold": thr, "raw": raw_s,
                    "alert": crossed or (aid in ALERT_ATA and raw > 0)})
    return out


def rows(d: dict, lang: str = "pl"):
    """(kind, rows) for one drive. kind tells the view which columns to show
    and whether to offer the administrator button."""
    try:
        if str(d.get("bus") or "").lower() == "nvme" or d.get("kind") == "nvme":
            r = _nvme_rows(d, lang)
            return ("nvme", r) if r else ("none", [])
        ata = _ata_rows(d, lang)
        if ata:
            return "ata", ata + _stats_rows(d, lang)
        st = _stats_rows(d, lang)
        return ("stats", st) if st else ("none", [])
    except Exception:
        return "none", []
