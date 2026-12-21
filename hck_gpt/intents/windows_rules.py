"""hck_gpt.intents.windows_rules - week 3 of the 2.0.0 chat (2026-12-13).

A question that names one exact thing (a stop code, a Windows folder, a
number of degrees, a printer) has to win before the broad families further
down: "is 45c ok for an ssd" got the drive's size, "do I need to restart"
got the story of the last crash, "critical process died" asked which .exe
was meant. Every phrasing the rules were written from is our own
(tests/test_hckgpt_week3.py); none comes from the blind bank.

Text arrives folded: lowercase, no Polish letters, punctuation as spaces.
"""
from __future__ import annotations

import re
from typing import Optional

from core.windows_names import WORDS as _NAMES

_CPU = r"procesor\w*|proc\w{0,2}|cpu|core i\d|ryzen\w*"
_GPU = r"kart\w*( graficzn\w*)?|grafik\w*|gpu|graphics( card)?|geforce|radeon|rtx|gtx"
_DISK = r"dysk\w*|ssd|hdd|nvme|m ?2|drive|disk"
_PART = rf"({_CPU}|{_GPU}|{_DISK}|laptop\w*)"
_DEG = r"\b\d{2,3} ?(c|st|stopni\w*|degrees?|celsjusz\w*|celsius)\b"
_BROKEN = (r"(nie (dziala\w*|drukuje|slychac|widac|widzi|wykrywa\w*|lacz\w*|chce|rozpozna\w*|reaguje|odpowiada|gra)|przestal\w*|zniknal\w*|zepsu\w*|brak|"
           r"\bgone\b|not? (work\w*|recogni\w*|detect\w*|connect\w*|print\w*|found|show\w*)|(isn t|doesn t|won t|stopped|can t|cannot) ?\w*|missing|\bno\b)")

RULES = [
    # what Windows calls things ---------------------------------------------------
    ("safe_banking", re.compile(
        r"(bezpieczn\w*|safe|ryzyko).{0,30}(bank\w*|przelew\w*|zakup\w*|placic|platnosc\w*|shopping|payments?)|"
        r"(bank\w*|przelew\w*|online shopping).{0,30}(bezpieczn\w*|safe)")),
    ("windows_security", re.compile(
        r"(defender\w*|antywirus\w*|antivirus|zapor\w*|firewall\w*).{0,25}(wlaczon\w*|wylaczon\w*|dziala\w*|aktywn\w*|\bon\b|\boff\b|enabled|disabled|running|active|working)|"
        r"(wlaczon\w*|dziala|aktywn\w*|is|mam).{0,15}(defender\w*|antywirus\w*|antivirus|zapor\w*|firewall\w*)( (wlaczon\w*|on|dziala))?$")),
    ("defender_scan", re.compile(
        r"(uruchom|zrob|wlacz|odpal|start|run|do)\w* .{0,20}(skan\w*|scan\w*) .{0,15}(defender\w*)|defender\w* .{0,10}(skan\w*|scan\w*)|"
        r"(przeskanuj|scan) .{0,30}defender\w*")),
    # commands the chat does not run itself ----------------------------------------
    ("windows_steps", re.compile(
        r"(oproznij|wyczysc|empty|clear) .{0,12}(kosz|recycle bin|trash)|"
        r"(zrestartuj|uruchom ponownie|restart|zresetuj) .{0,10}(eksplorator\w*|explorer\w*|pulpit)|"
        r"^(zrestartuj|uruchom ponownie|zresetuj|restart|reboot|wylacz|shut ?down|turn off) (mi |moj |the |my )?(komputer\w*|kompa?|pc|laptop\w*|computer|system|windows\w*)( (teraz|now|please|prosze))?$|"
        r"(zrob|utworz|stworz|create|make|set) .{0,10}(punkt\w* przywracania|restore point)")),
    # restarting --------------------------------------------------------------------
    ("restart_needed", re.compile(
        r"(czy )?(musze|powinienem|powinnam|trzeba|warto|potrzebn\w*).{0,25}(zrestart\w*|restart\w*|uruchomic ponownie)|"
        r"(do i|should i|need to|have to).{0,15}(restart|reboot)|kiedy ostatnio .{0,20}restart\w*|when did i last (restart|reboot)|jak czesto .{0,25}(restart\w*|wylacza\w*)|how often .{0,25}(restart|reboot|shut)")),
    ("slow_shutdown", re.compile(
        r"(dlugo|wolno|nie chce|nie moze|wieki).{0,15}(sie )?(wylacz\w*|zamyka\w*)( sie)?( windows\w*| komputer\w*| system\w*)?$|"
        r"(windows\w*|komputer\w*|system\w*|laptop\w*|pc) .{0,12}(dlugo|wolno|nie chce) (sie )?(wylacz\w*|zamyka\w*)|"
        r"(slow|long|forever|won t|doesn t).{0,15}(shut ?down|shutting down|turn off)|shut ?down.{0,12}(slow|long|forever|stuck)")),
    # devices and small repairs -----------------------------------------------------
    ("fix_device", re.compile(
        rf"(drukark\w*|printer|glosnik\w*|dzwiek\w*|sound|audio|bluetooth\w*|kamer\w*|camera|webcam|mikrofon\w*|microphone|\bmic\b|\busb\b|pendrive\w*|mysz\w*|mouse|klawiatur\w*|keyboard)\b ?.{{0,25}}{_BROKEN}|"
        rf"{_BROKEN} .{{0,20}}(drukark\w*|printer|glosnik\w*|dzwiek\w*|sound|audio|bluetooth\w*|kamer\w*|camera|webcam|mikrofon\w*|microphone|\bmic\b|\busb\b|pendrive\w*|mysz\w*|mouse|klawiatur\w*|keyboard|speakers?|headphones|sluchaw\w*)|"
        r"(ekran\w*|monitor\w*|obraz\w*|screen|display).{0,10}(miga\w*|mruga\w*|migocz\w*|flicker\w*|blinking)|(miga|mruga|flickering) .{0,6}(ekran|monitor|obraz|screen)|"
        r"plik\w* .{0,30}(jest |w )?(uzywan\w*|uzyci\w*|otwart\w* w)|nie (moge|da sie) (usunac|skasowac) .{0,15}(plik\w*|folder\w*)|(can t|cannot) delete .{0,15}(file|folder)|file .{0,15}in use|"
        r"(windows update|aktualizacj\w*( windows\w*)?) .{0,15}(zawies\w*|stoi|utkn\w*|nie (dziala|instaluj\w*|chce|rusza)|stuck|fail\w*|hang\w*|frozen)|(stuck|frozen|failed) .{0,15}(windows )?update")),
    ("windows_name", _NAMES),
    # temperatures ------------------------------------------------------------------
    ("part_temp", re.compile(
        rf"{_DEG}.{{0,40}}(duzo|za duzo|ok\w*|normaln\w*|dobrze|zle|niebezpieczn\w*|bezpieczn\w*|przegrz\w*|za goraco|wysok\w*|too (hot|high|much)|normal|fine|safe|bad|dangerous|hot|worry)|"
        rf"(is|czy|ma) .{{0,25}}{_DEG}.{{0,30}}{_PART}|{_PART}.{{0,20}}{_DEG}|"
        rf"(od jakiej|przy jakiej|jaka|ile|what|which) (temperatur\w*|temp|stopni).{{0,20}}(zwalnia|throttl\w*|za wysok\w*|za duzo|maksymaln\w*|bezpieczn\w*|normaln\w*|graniczn\w*|krytyczn\w*|too high|too hot|safe|normal|max\w*)|"
        rf"(max\w*|bezpieczn\w*|normaln\w*|safe|normal) (temperatur\w*|temp\w*) .{{0,20}}{_PART}|"
        rf"(temperatur\w*|temp\w*) (mojego |moj\w* |of (my |the )?)?({_DISK})\b|({_DISK}) temp\w*|how hot is (my |the )?({_DISK}|{_GPU}|{_CPU})\b|"
        rf"(ile stopni|jak goracy|jak ciepl\w*) (ma|jest) .{{0,10}}{_PART}")),
    # drivers and BIOS ----------------------------------------------------------------
    ("driver_booster", re.compile(r"driver ?(booster|easy|pack\w*|genius|max|hub)|snappy driver|(program\w*|aplikacj\w*|app|tool) do (aktualizacji )?sterownik\w*")),
    ("driver_rollback", re.compile(r"(cofn\w*|przywroc\w*|wroc\w*|odinstalow\w*|roll ?back|revert|uninstall|downgrade|poprzedni\w*|starsz\w*) .{0,25}(sterownik\w*|driver\w*)|"
                                   r"(sterownik\w*|driver\w*)\b.{0,30}(cofnac|wrocic|wroce|go back|roll ?back|poprzedni\w*|previous)")),
    ("gpu_driver", re.compile(
        rf"(jaki|jaka|ktory|jaka wersj\w*|wersj\w*|which|what|version).{{0,20}}(sterownik\w*|driver\w*).{{0,25}}({_GPU}|nvidi\w*|amd)|(sterownik\w*|driver\w*) (karty|grafiki|nvidi\w*|gpu).{{0,15}}(star\w*|old|aktualn\w*|wersj\w*)|"
        rf"({_GPU}|nvidia) driver\w* .{{0,15}}(old|version|date|out ?dated|up to date)|(which|what) (nvidia|amd|graphics|gpu) driver")),
    ("bios_version", re.compile(r"\b(jaka|jaki|ktor\w*|moj\w*|what|which|my) .{0,12}(wersj\w* )?(bios\w*|uefi)( version)?( (mam|do i have|jest|wersj\w*))?$|\b(wersj\w*|version|data|date) .{0,8}(bios\w*|uefi)|(od kiedy|z kiedy|jak stary).{0,15}bios\w*|how old is .{0,8}bios")),
    # is this PC enough for work -------------------------------------------------------
    ("pc_for_work", re.compile(
        r"(wystarcz\w*|starcz\w*|nadaje\w* sie|da(m)? rade|poradzi\w*|uciagnie|good enough|enough|able|can .{0,12}(run|handle)|run|handle|dobry).{0,30}"
        r"(photoshop\w*|lightroom\w*|premiere\w*|davinci\w*|resolve|after effects|blender\w*|autocad\w*|solidworks\w*|obs\b|stream\w*|nagrywani\w*|nagrywac|montaz\w*|montowani\w*|video editing|edit videos?|"
        r"programowani\w*|programming|coding|visual studio|unity|unreal|office|excel\w*|word\b|szkol\w*|nauki|studi\w*|school|obrobk\w* (zdjec|filmow|wideo))|"
        r"\b(will|would|does|czy) (photoshop|lightroom|premiere|davinci|resolve|after effects|blender|autocad|solidworks|obs|unity|unreal|visual studio)\b.{0,20}\b(run|work|pojdzie|ruszy|zadziala|bedzie dzialac)")),
    # one slow program -------------------------------------------------------------------
    ("program_slow", re.compile(
        r"\b(obs|davinci\w*|resolve|premiere\w*|photoshop\w*|chrome\w*|firefox\w*|edge|opera|brave|przegladark\w*|browser|explorer\w*|eksplorator\w*|excel\w*|word|discord\w*|teams|steam\w*|spotify)\b.{0,25}"
        r"(tnie|tna|laguj\w*|lag\w*|wolno|wolny|muli\w*|zamula\w*|zacina\w*|dlugo|przycina\w*|slow\w*|stutter\w*|drop\w* frames|freez\w*)|"
        r"(tnie|laguje|muli|zamula|zacina|przycina|slow|laggy|lagging).{0,10}\b(mi )?(obs|davinci\w*|resolve|premiere|photoshop|chrome|firefox|edge|opera|brave|przegladark\w*|browser|explorer|eksplorator\w*|excel|discord|teams|spotify)\b")),
    ("fps_over_time", re.compile(
        r"(fps\w*|klatk\w*|gra|gry|game\w*).{0,40}\b(po|after) .{0,15}(godzin\w*|chwil\w*|czasie|minut\w*|hour\w*|while|minutes?)|"
        r"\b(po|after) .{0,15}(godzin\w*|chwil\w*|czasie|minut\w*|hour\w*|while|minutes?).{0,25}(fps\w*|klatk\w*|gra |gry |game)")),
    # phrasings of subjects that already had an answer ------------------------------------
    ("history_window", re.compile(r"(co|czy cos|what|anything).{0,30}(wczoraj (w nocy|wieczorem|rano|po poludniu)|(zeszlej|ostatniej) nocy|last night|overnight)")),
    ("history_games", re.compile(r"ile .{0,12}(gralem|gralam|gralismy|grania).{0,25}(tydzien|tygodni\w*|miesiac\w*|wczoraj|ostatnio)|how (long|much).{0,10}(have i|did i|i) play")),
    ("restart_check", re.compile(r"(did|has) (anything|something|windows|it|my pc) (crash\w*|shut ?down|restart\w*)|czy cos sie (wysypal\w*|wywalil\w*|zawiesil\w*)")),
    ("bottleneck", re.compile(rf"({_CPU}|{_GPU}) .{{0,10}}(the limit|limiting|holding .{{0,6}}back)|better (gpu|card|cpu) help")),
    ("upgrade_feasibility", re.compile(rf"(zmiesci\w*|wejdzie|dolozyc|dodac|dorzucic|miejsce na|room for|fit|add) .{{0,20}}(drug\w*|kolejn\w*|second|another|extra|nastepn\w*) .{{0,6}}({_DISK})")),
    ("ram_enough", re.compile(r"(warto|oplaca sie|jest sens|worth|should i).{0,12}(dolozyc|dokupic|dodac|wiecej|buy\w*|add\w*|get\w*|more).{0,12}(ram\w*|pamieci|memory)")),
    ("ram_flush", re.compile(r"^(zwolnij|free up|free|oproznij|release) (mi |troche |some |the |my )?(ram\w*|pamiec|memory)$")),
    ("free_space", re.compile(r"^(zwolnij|odzyskaj|free up|free|make) (mi |troche |some |more )?(miejsce|miejsca|space)")),
    ("stale_apps", re.compile(r"(which|what) (apps?|programs?|software).{0,12}(never|not|don t|rarely).{0,6}us\w*|(jakich|ktorych) programow nie uzywam|(nieuzywane|niepotrzebne) programy")),
    ("network_usage", re.compile(r"(co|ktory\w*|jaki\w*|kto|what|which|who)\b.{0,40}\b(internet\w*|transfer\w*|lacz\w*|bandwidth|data usage)\b.{0,15}(zuzywa|zjada|bierze|uzywa|obciaza)?")),
]
# words that keep a broad-looking rule away from other subjects
_NOT = {
    "windows_security": re.compile(r"win\w* ?10|dziesiat"),
    "network_usage": re.compile(r"wolny|wolno|slow|nie dziala|down|kabel|wifi czy|predkosc|speed|test|bez internetu|offline|without|wysyla\w* do|privacy|prywatn|laczysz|uzywasz|you"),
    "program_slow": re.compile(r"\bgra\b|\bgry\b|\bgame|ile (ram|cpu|pamieci)|how much"),
    "pc_for_work": re.compile(r"\bgta\b|\bgame\b|\bgra\b"),
    "fix_device": re.compile(r"\bping\b|opoznieni|latency|trzeszcz|crackl|bez dzwieku w pc ?workman|powiadom|\b(lag|lagi|laguje|tnie|skacze|slow|internet\w*|wifi)\b"),
    "windows_name": re.compile(r"ile (ram|cpu|pamieci) .{0,10}(bierze|zjada|uzywa)|how much (ram|cpu|memory)|nie drukuje|\bexe\b|whea.{0,20}\b1[79]\b"),
    "fps_over_time": re.compile(r"aktualizacj|update|sterownik|driver|wymian|upgrade|\bprad\w*|electricity|kwh"),
    "part_temp": re.compile(r"wczoraj|yesterday|last night|w nocy|tydzien|tygodni|week|histor|sredni|average|highest|najwyzsz|^(?!.*\b\d{2,3} ?(c|st)\b).*(w grach|podczas gry|while gaming)|^gdzie|^where|dlaczego|czemu|why|na (sekunde|chwile)|for a (second|moment)"),
    "restart_needed": re.compile(r"router|modem|kart"),
    "history_window": re.compile(r"wybudz|obudzil|woke|wylaczyl|shut"),
}


def route(text: str) -> Optional[str]:
    t = re.sub(r"[._-]+", " ", text or "").strip()
    for intent, rx in RULES:
        if rx.search(t) and not (intent in _NOT and _NOT[intent].search(t)):
            return intent
    return None


INTENTS = frozenset(n for n, _rx in RULES)
