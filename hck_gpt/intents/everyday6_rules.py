"""hck_gpt.intents.everyday6_rules - from the real chat log (2026-12-19).

310 messages people really sent were asked again, in order. These are the ones
that still got another question's answer. Checked before everyday5: every
pattern names its subject. Text arrives folded, punctuation as spaces.
"""
from __future__ import annotations

import re
from typing import Optional

_PC = r"(komp\w*|pc|pecet\w*|laptop\w*|computer|sprzet\w*)"
_LHM = r"(libre ?hardware\w*( monitor)?|lhm)"
_BR = r"(przegladark\w*|browser\w*|chrome\w*|oper[aey]\w*|firefox\w*|edge\w*|brave\w*)"

_PAST = r"(wczoraj\w*|przedwczoraj|zeszl\w*|w (poniedzialek|wtorek|srode|czwartek|piatek|sobote|niedziele)|dni temu|yesterday|last (night|week)|on (monday|tuesday|wednesday|thursday|friday|saturday|sunday)|days ago)"

RULES = [(i, re.compile(rx)) for i, rx in (
    ("history_window", r"(jak\w* (byl\w*|mial\w*)|ile (byl\w*|mial\w*)|what was|how hot (was|did)) .{0,40}" + _PAST + r"|what did my (pc|computer) .{0,12}" + _PAST + r"|porownaj (ten|ostatni) tydzien|compare (this|the last) week|co .{0,6}zmienil\w* .{0,16}od (zeszlego )?tygodnia|what .{0,10}changed .{0,12}(since last|this) week"),
    ("game_hardware_stress", r"(ktora|ktore|jaka|which|what) (gr[aey]|games?) .{0,20}(grzej\w*|najciepl\w*|obciaz\w*|meczy\w*|hot\w*|heat\w*|hardest)"),
    ("what_is_part", r"^(co to( jest)?( w ogole)?|czym jest|what is( a| the)?|whats( a)?) (gpu|cpu|ram|vram|ssd|hdd|fps|procesor|karta graficzna|plyta glowna|motherboard|graphics card|zasilacz|psu)$|^(gpu|cpu|ram|vram|ssd|hdd|fps|psu) (co to( jest)?|what is( it| that)?)$"),
    ("lhm_status", r"(mam|masz|widzisz|wlaczyl\w*|zainstalowal\w*|uruchomil\w*|odpalil\w*|czemu|dlaczego|why|have|installed|running|started|see) .{0,24}" + _LHM + r"(?!.{0,30}(po co|potrzebn|need))|"
                   + _LHM + r" .{0,12}(juz |now |is )?(dziala|chodzi|wlaczon\w*|works|running|nie dziala|not working|installed)"),
    ("uptime", r"(ile|od kiedy|odkad|jak dlugo) .{0,18}(dziala|chodzi|pracuje|wlaczon\w*|odpalon\w*)( juz)?( ten| moj)? ?" + _PC + r"?$|"
               r"kiedy .{0,24}(sie )?(ostatnio |ostatni )?(uruchomil\w*|uruchomion\w*|wlaczyl\w*|wlaczon\w*|restartowal\w*|zrestartowal\w*|restart\w*)( sie| ponownie)?$|"
               r"when .{0,20}(last (restart|reboot|boot|start)\w*|(pc|computer) (start|boot|turn)\w*( on)?)|\buptime\b|how long .{0,20}(pc|computer|it) been (on|running|up)"),
    ("history_window", r"^co robil\w* (.{2,16} )?dzis\w*$|^co dzis\w* robil\w*.{0,16}$|what (did|has) my (pc|computer) .{0,10}(do|done|been doing) today"),
    ("hw_all", r"^(co to (za|jest za)|jaki|jakiego) (ja )?(mam |to )?(moj )?" + _PC + r"( mam)?$|^what (pc|computer|laptop) (do i have|is this|have i got)$|what is (in|inside) my (pc|computer|laptop)|co mam w srodku|(opisz|przedstaw) (mi )?(moj |ten )?" + _PC + r"|describe my (pc|computer)|(pokaz|show|podaj|give) .{0,12}(specyfikac\w*|specs?)( komp\w*)?$"),
    ("refresh_rate", r"(jaki|jaka|jakie|ile|what|which) .{0,16}(monitor\w*|hz|hercow|rozdzielczosc\w*|resolution|refresh)( do i have| mam)?$|ile (hz|hercow) .{0,12}monitor"),
    ("hw_ram", r"^(jaka|jaki|ile) (mam|masz) (pamiec\w*|ram\w*)( mam)?$"),
    ("connected_devices", r"(jaka|jaki|jakie|what|which) .{0,10}(klawiatur\w*|mysz\w*|myszk\w*|sluchawk\w*|keyboard|mouse|headset)( do i have)?$|^what is (plugged in|connected)( to my (pc|computer))?$"),
    ("bottleneck", r"do czego (sie )?nadaje( sie)? .{0,8}" + _PC + r"|how good is (my|this) (pc|computer|laptop)"),
    ("pc_age", r"kiedy .{0,6}(kupil\w*|zlozyl\w*) .{0,8}" + _PC + r"|when did i (buy|build) (my|this) (pc|computer)"),
    ("knowledge", r"(jak|gdzie|how|where|otworz\w*|open) .{0,20}(rejestr|registry)$"),
    ("fps_up", r"(jak|co) .{0,20}(zwieksz\w*|podnies\w*|popraw\w*|podbi\w*|wiecej|da wiecej) .{0,10}(fps\w*|klat\w*)|(more|higher|increase|boost|improve|better) .{0,10}(fps|frame ?rate|frames)"),
    ("fan_quiet", r"(wycisz\w*|uciszy\w*|ciszej|cichsz\w*|quiet\w*|silen\w*) .{0,16}(wentylator\w*|wiatrak\w*|fans?\b|" + _PC + r")|(wentylator\w*|wiatrak\w*|fans?|" + _PC + r") .{0,14}(ciszej|cichsz\w*|quieter|silent)"),
    ("ram_enough", r"^(?!.*vram).*(\b(dosc|dosyc|wystarczajaco|enough) .{0,6}\b(ram\w*|pamieci|memory)|\b(ram\w*|pamiec\w*) .{0,8}(wystarcz\w*|starcz\w*)$)|^(can i|could i|czy moge) (add|fit|doloz\w*) (more |some |wiecej )?(ram\w*|memory|pamiec\w*)$"),
    ("cooling_advice", r"(jak|how) .{0,16}(obniz\w*|zbi[cj]\w*|zmniejsz\w*|lower|reduce|bring down) .{0,18}(temperat\w*|temps?\b|temperature)"),
    ("xmp_check", r"(warto|oplaca sie|worth|should i) .{0,18}\b(xmp|expo|docp)\b|\b(xmp|expo|docp)\b .{0,14}(warto|worth)|(czy|is) .{0,12}\b(xmp|expo|docp)\b .{0,10}(wlaczon\w*|dziala|on|enabled)"),
    ("defender_scan", r"(pelny|pelne|caly|gleboki|full|deep|offline) .{0,10}(skan\w*|scan)|(przeskanuj|skanuj|zeskanuj) .{0,12}(caly |" + _PC + r"|dysk\w*)"),
    ("part_verdict", r"(warto|oplaca sie|worth|should i|trzeba) .{0,12}(kup\w*|wymien\w*|zmien\w*|buy\w*|upgrad\w*|replac\w*) .{0,10}(nowa |nowy |new |my |moj\w* )?(kart\w*|gpu|grafik\w*|procesor\w*|procek|cpu|processor|graphics)(?!.*\b\d{4}\b)"),
    ("closable_apps", r"(ram|memory|pamiec\w*) .{0,16}(co|what) .{0,14}(zamknac|wylaczyc|close|turn off|kill)|^co (moge|mozna|warto) (teraz )?(zamknac|powylaczac)( .{0,12}tle)?$|^what (can|should) i close"),
    ("browser_heavy", r"(otworzyl\w*|wlaczyl\w*|odpalil\w*|uruchomil\w*|opened|started) .{0,6}" + _BR + r" .{0,24}(ram\w*|pamiec\w*|memory|\d{2,3} ?%?)"),
    ("process_identity", r"co to (za|jest)? ?(procek|proces|process) (?!na\b|do\b|w\b|za\b|o\b|intel|amd|ryzen|i[3579]|mam\b)[a-z][a-z0-9]{3,}$"),
    ("desktop_problem", r"(znika\w*|miga\w*|mruga\w*|gasnie|chowa) .{0,14}pulpit\w*"),
    ("pc_status", r"^(jak|how) (dziala|chodzi|pracuje|(is|does)) ?(moj |ten |my |the )?" + _PC + r"( (dziala|chodzi|doing|running|teraz))?$"),
    ("game_suggest", r"^(w )?co (dzis\w* |teraz )?gramy( dzis\w*)?$|^fancy .{2,30} again( today)?$|^(dzis\w* )?(znowu|znow) (lecimy|gramy) .{0,24}$"),
    ("bottleneck", r"(co to( jest| znaczy)?|czym jest|what is( a)?|whats) (bottleneck\w*|waskie gardlo|waskim gardlem)|(bottleneck\w*|waskie gardlo) (co to|what is)"),
)]


def route(text: str) -> Optional[str]:
    t = (text or "").strip()
    for intent, rx in RULES:
        if rx.search(t):
            return intent
    return None
