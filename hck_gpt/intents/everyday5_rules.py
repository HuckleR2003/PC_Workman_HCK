"""hck_gpt.intents.everyday5_rules - 390 more ways of asking (2026-12-18).

tests/hck_gpt_question_forms_2_0.txt: short, annoyed, bored and half-typed
messages, many of them from a real chat log. About a third reached their
answer before these rules. Checked right after conversation control: every pattern
names its subject or is the whole message (^...$).

Text arrives folded: lowercase, no Polish letters, punctuation as spaces.
"""
from __future__ import annotations

import re
from typing import Optional

_MY = r"(moj\w*|mego|tym|ten|tego|mnie|mna|my|this|the)"
_PC = r"(komp\w*|pc|pecet\w*|laptop\w*|computer|sprzet\w*)"

RULES = [(i, re.compile(rx)) for i, rx in (
    # ── the fan trial and the Debug centre (2026-12-19) ──────────────────────
    ("fan_can_set", r"(sterowa\w*|sterujesz|regulowa\w*|regulujesz|kontrolowa\w*|przyspieszy\w*|spowolni\w*|zwolni\w*) .{0,18}(wentylator\w*|wiatrak\w*)|"
                    r"^(?!.*(profil|krzyw))(ustaw|daj|wlacz|zmniejsz|zwieksz|podkrec|przykrec) .{0,20}(wentylator\w*|wiatrak\w*)( na)? ?\d{0,3}( procent)?$|"
                    r"^(set|turn|slow|speed) .{0,16}fans? .{0,12}\d{0,3}( percent)?$|(can|could|do) (you|i|it|pc workman) (control|set|change|slow|speed)\w* .{0,16}fans?\b"),
    ("debug_center", r"centrum debug\w*|debug (cent\w*|control)|(zasymuluj|symulacj\w*|udaj|simulate) .{0,24}(alarm\w*|skok\w*|awari\w*|temperatur\w*|przegrz\w*|alert\w*|overheat\w*|spike\w*)"),
    ("impostor_check", r"(process|program)\w* .{0,16}(pretend\w*|pos(ing|es) as|disguis\w*|masquerad\w*)|(pretend\w*|pos(ing|es) as) .{0,24}(windows|system|process)"),
    # ── facts, boredom, chance ───────────────────────────────────────────────
    ("curiosity", r"ciekawostk\w*|fun facts?|zaskocz mnie|^surprise me$|"
                  r"(co|cos|czego) .{0,30}ciekaw\w* .{0,40}(" + _PC + r"|o mnie|wiesz|nauczyl\w*)|(nauczyl\w*|wiesz) .{0,20}ciekaw\w*|"
                  r"(tell|something|anything) .{0,15}interesting|"
                  r"^opowiedz (mi )?cos( ciekawego)?$|"
                  r"(zaoszczedz\w*|oszczedz\w*|saved?) .{0,25}(autostar\w*|start ?up|starcie)|(autostar\w*|start ?up) .{0,20}(zaoszczedz\w*|oszczedz\w*|saved?\b)"),
    ("bored", r"\bnud(zi|no|y|ze)\b|nudzi mi|\bbored\b|entertain me|zabaw mnie|^nie wiem co robic$|co (moge )?porobic"),
    ("chance", r"(rzuc|rzucisz) .{0,8}(monet\w*|kostk\w*|koscia|koscmi)|orzel (czy|albo) reszka|(wylosuj|losuj|losow\w* liczb)|"
               r"(flip|toss) a coin|heads or tails|roll (a |the )?(dice|die)|(pick|random|give me a) .{0,10}number"),
    ("joke", r"\b(zart|zarty|kawal|suchar\w*|dowcip\w*)\b|rozsmiesz|\bjokes?\b|make me laugh"),
    ("game_suggest", r"w co (dzis\w* |teraz |by tu )?(zagrac|pograc|gramy|gram\b)|co (dzis\w* |teraz )?gramy|polec\w* .{0,14}(gre|gry|grac)|"
                     r"what (should|can) i play|recommend .{0,10}game"),
    ("fun_roast", r"(pojedz|pocisnij|jedz) (mi )?(po )?" + _PC + r"|obraz " + _MY + r" ?" + _PC + r"|\broast\b"),
    ("likes_you", r"lubisz mnie|^(czy )?mnie lubisz|do you (like|love) me|masz uczuci\w*|have feelings|"
                  r"(twoj\w*|your) (ulubion\w*|favou?rite)|ulubion\w* .{0,12}(masz|twoj\w*)|jest twoj\w* ulubion\w*|"
                  r"(czy )?jestes (czlowiekiem|zywy|zywa)|are you (human|alive)|what do you like"),
    ("about_assistant", r"(madrzejsz\w*|lepsz\w*|glupsz\w*|smarter|better) .{0,12}(chat ?gpt|gpt|gemini|copilot\w*|claude)|"
                        r"jak masz na imie|jak sie nazywasz|whats? (is )?your name|are you a (robot|bot)|opowiedz .{0,8}o sobie"),
    ("app_capabilities", r"^co (ty )?(rozumiesz|potrafisz|umiesz)$|(jakie|jakies) pytania|o co moge (cie )?(za)?pytac|what can i ask|przyklad\w* pytan|example questions"),
    ("small_talk", r"^(a )?co (tam )?u ciebie|^(a )?co (u ciebie )?slychac( u ciebie)?$|how are you|jak (ci )?(minal|mija|leci) ?(dzien|wieczor)?$"),
    ("compliment", r"you are (great|awesome|amazing|the best)|(kocham|uwielbiam|lubie) (ten|twoj|ciebie|cie|pc ?workman\w*) ?(program\w*)?$"),
    # ── stop, not again, annoyed ─────────────────────────────────────────────
    ("ask_less", r"^nie pytaj\b|przestan (mnie )?(pytac|prosic)|stop asking|(nie|dont|don t) .{0,20}(opini\w*|recenzj\w*|review)"),
    ("enough", r"^(koniec|przerwij|stop|wystarczy( juz)?|cicho|dosc|starczy|that ?s? (is )?(all|enough)|nic juz nie (chce|trzeba)|nie (nie ?)+|no no( no)*|never ?mind|niewazne|cancel|anuluj)$"),
    ("negative_feedback", r"bezuzyteczn\w*|useless|nic nie (umiesz|wiesz|rozumiesz)|^(to|ale|jakie to) (jest )?(glupi\w*|bez sensu)|"
                          r"(makes|made) no sense|odpowiedz normalnie|(zle|glupio) odpowied\w*|^(zla|bledna) odpowiedz|glupi (jestes|bot)|jestes glupi|"
                          r"wrong answer|bzdur\w*|malo szczegol\w*|nie o to (pytal\w*|mi chodzi\w*)"),
    ("privacy_data", r"does .{0,14}(collect|store) .{0,10}data|\bs?z?pieg\w*|podgladasz|spying|spy on|(kto|ktos) .{0,12}(widzi|czyta) .{0,15}(rozmow\w*|czat\w*|pytani\w*)"),
    ("data_stored", r"(jakie|co) .{0,8}(dane )?(zapisuje|zbiera|przechowuje|zapisujesz|zbierasz) .{0,20}(program|aplikacj\w*|pc ?workman\w*)?$|"
                    r"what data .{0,20}(collect|store|save|keep)"),
    # ── the program itself ───────────────────────────────────────────────────
    ("about_central", r"(co to|czym jest|co robi|what is|whats|po co) .{0,12}central\b|workman central$"),
    ("is_it_free", r"(pc ?workman\w*|workman\w*|ten program|this (app|program)|ta aplikacja) .{0,14}(platn\w*|darmow\w*|free|paid|kosztuj\w*|cost\w*|za darmo)|"
                   r"(ile kosztuj\w*|czy platn\w*|how much (is|does)|is|czy darmow\w*) .{0,6}(pc ?workman\w*|ten program|this (app|program))( free| cost| jest)?$"),
    # every other sentence with the word: the result, the last two, "run it", "which 3D test"
    ("bench_result", r"^(?!.*\b(gdzie|where|jak (zrobic|uruchomic|wlaczyc|odpalic)|how (do|can|to))\b)(?!.*\b(dysk\w*|ssd|disk|drive|fps|klat\w*)\b)(?:.*\b)?(benchmark\w*|bencz\w*)|"
                     r"(wynik\w*|punkt\w*|score) .{0,16}(test\w* (wydajnosc\w*|obciazen\w*|procesor\w*|kart\w*)|performance test)|"
                     r"^(test\w*|przetestuj|zbadaj) (moj\w* |mi )?(kart\w*|gpu|grafik\w*|procesor\w*|procek|cpu|wydajnosc\w*)( graficzn\w*)?$"),
    ("stress_where", r"(gdzie|where) .{0,14}(test\w* (stabilnosc\w*|obciazen\w*)|stability tests?)|(gdzie|jak|skad|where|how) .{0,30}(benchmark\w*|stress ?test\w*)|"
                     r"(jak|how) .{0,16}(przetestow\w*|test) .{0,12}(stabiln\w*|stability)"),
    ("new_part_seen", r"(bedziesz|zobaczysz|wykryjesz|zauwazysz|rozpoznasz) .{0,25}(now\w*|wymien\w*|zmien\w*) ?.{0,14}(procesor\w*|procek\w*|cpu|kart\w*|gpu|ram\w*|czesc\w*|dysk\w*|sprzet\w*)|"
                      r"will you (notice|see|detect) .{0,25}(new|change|swap|replac\w*)"),
    # ── Windows ──────────────────────────────────────────────────────────────
    ("windows_update_state", r"(windows\w*|system\w*) .{0,12}(jest )?(aktualn\w*|up to date|zaktualizowan\w*)$|"
                             r"(mam|masz|czy) .{0,8}(aktualn\w*|aktauln\w*|najnowsz\w*) (windows\w*|system\w*)|"
                             r"(sprawdz|check|szukaj) .{0,12}(aktualizacj\w*|updates?) .{0,8}(windows\w*|system\w*)|(windows|system) .{0,5}up to date"),
    ("free_space", r"(ile|how much) .{0,25}(wolneg\w*|miejsc\w*|free|space|left) .{0,18}(dysk\w*|drive|disk|\b(na|on) [a-z]\b)|"
                   r"dysk\w* .{0,8}(sie )?(sam )?(zapelni\w*|zapycha)|(drive|disk) .{0,10}(fills|filling)|"
                   r"^(co )?(mozesz|da sie|mozna) (wy|po)czyscic|co (mozesz|da sie|mozna) (wy|po)czyscic|^(zrob )?clean ?up$|zrob (cleanup|czyszczenie|porzadek na dysku)|"
                   r"posprzataj (dysk|komp\w*|pliki)|what can you clean"),
    ("reinstall_advice", r"(czy )?(warto|trzeba|robic|zrobic) .{0,12}(formatowac|formata|format)\b|(postawic|stawiac) (system|windows\w*) (od nowa|na nowo)"),
    ("connected_devices", r"(jakie|co) .{0,14}(podlaczon\w*|podpiet\w*)( .{0,16}(urzadzeni\w*|" + _PC + r"|usb))?|urzadzeni\w* .{0,12}(podlaczon\w*|podpiet\w*)|"
                          r"(what|which|list) .{0,14}(devices?|usb) .{0,14}(connected|plugged|attached)|connected devices"),
    ("services_advice", r"(porzadek|czyszczenie|przejrzyj|clean ?up|tidy) .{0,10}(uslug\w*|services)|(jakie|ktore|which) .{0,12}(uslug\w*|services) .{0,18}(wylaczyc|disable|turn off|stop)"),
    ("knowledge", r"\b(gra|gry|game)\b .{0,8}(crashuje|crashuja|wywala|crashes)"),
    ("process_usage", r"^(a )?ile (ramu |pamieci |cpu )?(zajmuje|bierze|zjada|zuzywa) (mi )?(?!gra\b|prad|energi|dysk|karta|grafik|proces|procek|ram\b|cpu|gpu|to\b|instal|przegladark|browser|windows|system|miejsc|aktualizac|pc ?workman)[a-z][a-z0-9]{2,}$"),
    ("process_identity", r"(co to za gra|jaka to gra|what game is|znasz gre|do you know the game) \w"),
    # ── programs ─────────────────────────────────────────────────────────────
    ("browser_heavy", r"(ile|how much) .{0,20}(przegladark\w*|browser\w*)|(przegladark\w*|browser) .{0,12}(zajmuje|bierze|zjada)"),
    ("process_kill", r"^(wylacz|zamknij|ubij|zabij|zakoncz|kill|close|end) (proces\w* |process |the )?[a-z0-9 ._-]{2,24} ?exe$|^(wylacz|zamknij|ubij|zabij|zakoncz) proces\w* (?!.*autosta)"),
    ("closable_apps", r"^(?!.*(szybci|faster|przyspiesz))(?:.*\b)?(?:czy )?(powinienem|powinnam|mam|musze|warto|moge) (cos|czegos) (teraz )?(zamknac|wylaczyc|powylaczac)|should i (close|turn off|stop) (something|anything)|co (mozna|moge|da sie) (teraz )?powylaczac"),
    ("virus_check", r"proces\w* .{0,6}(o )?dziwn\w* nazw\w*|(strange|weird) (process|name)"),
    # ── trouble ──────────────────────────────────────────────────────────────
    ("symptom_freeze", r"(okn\w*|wszystko|windows\w*|komp\w*|pc) .{0,16}(freez\w*|fryzuj\w*|zamraz\w*|zamarz\w*|zaciel\w*|przymarz\w*)|keeps? freezing|everything (froze|is frozen)"),
    ("why_slow", r"^(?!.*\b(pendrive\w*|usb|kopi\w*|start\w*|program\w*|gra|gry|gier|grze|dysk\w*|internet\w*|net|neta|stron\w*|przegladark\w*|game|app|browser)\b)(?:.*\b)?(czemu|dlaczego|nagle|why) .{0,20}(nagle |suddenly )?(zwolnil\w*|wolno|muli|(get|got|so) slow)|suddenly .{0,10}slow"),
    ("restart_check", r"unexpected(ly)? (shut ?down|restart|reboot)|kiedy .{0,20}(wylaczyl\w*|zrestartowal\w*|restartowal\w*)( sie)?( sam\w*)?$"),
    ("desktop_problem", r"pulpit\w* .{0,10}(znika\w*|miga\w*|mruga\w*)|(nie widze|znika\w*|miga\w*) .{0,12}ikon\w* .{0,12}(pulpi\w*)|desktop .{0,8}(disappear\w*|flicker\w*|black)|desktop icons (disappear|flicker)\w*"),
    ("fix_device", r"(headphones?|headset|microphone|mic|speakers?|webcam|camera|printer|keyboard|mouse) .{0,8}(do(es)? ?n ?t|not|stopped) work\w*"),
    ("temp_normal", r"^(?!.*\d{2,3} ?(stopni\w*|c|degrees|celsius\w*)?\b.*\b(kar\w*|gpu|cpu|proc\w*|dysk\w*|ssd|spoczynk\w*|idle)\b)(?!.*\b(kar\w*|gpu|cpu|proc\w*|dysk\w*|ssd)\b.*\d{2,3}\b)(?:.*(?:(normaln\w*|prawidlow\w*|bezpieczn\w*|dobra|normal|safe) .{0,10}(temp\w*)|(temp\w*) .{0,30}(normaln\w*|prawidlow\w*|jest (ok|dobra)|is (ok|normal|safe))|"
                    r"\b\d{2,3} ?(stopni\w*|c|degrees|celsius\w*)\b .{0,18}(duzo|za duzo|ok|normaln\w*|zle|high|bad|hot|much|safe|fine)|(is|czy) \d{2,3} ?(c|stopni\w*|degrees) ))"),
    # ── this PC ──────────────────────────────────────────────────────────────
    ("hw_cpu", r"^(a )?(co|jaki) (to )?(za )?(mam )?(procesor|procek|cpu)( mam| to)?$|^what (cpu|processor) (do i have|is this)$"),
    ("hw_gpu", r"^(a )?(co|jaka|jaki) (to )?(za |mam )?(graf\w{1,2}|grafik\w*|gpu|karta graficzna)( mam)?$|^gpu co to$"),
    ("ram_max", r"(ile|jaki\w*|how much|what|max\w*) .{0,28}(moge (miec|wlozyc|dac)|obsluz\w*|przyjmie|max\w*|limit\w*|can (my|i|this|it)|support\w*) .{0,28}(ram\w*|pamiec\w*|memory)|"
                r"(ile|how much) (gb )?(ram\w*|pamieci|memory) .{0,14}(moge|can|max\w*|obsluz\w*|przyjmie)|limit\w* (pamieci|ram\w*)"),
    ("ram_speed", r"(pred\w*|szybk\w*|taktowan\w*|mhz|speed|fast) .{0,22}(ram\w*|pamieci\w*|memory)|(ram\w*|pamiec\w*|memory) .{0,12}(pred\w*|taktow\w*|mhz|speed)"),
    ("ram_enough", r"(wiecej|more|doklad\w*|dolozen\w*|dokupi\w*|dolozy\w*) .{0,8}(ram\w*|pamieci|memory) .{0,14}(cos da\w*|pomoze\w*|help\w*|warto|sens)|(warto|czy) .{0,8}(dokupic|dolozyc) (ram\w*|pamiec\w*)"),
    ("pc_age", r"(mam|czy) .{0,8}(aktualn\w*|nowoczesn\w*|przestarzal\w*) sprzet"),
    ("part_verdict", r"(warto|oplaca sie|worth|should i) .{0,10}(kupic|wymienic|zmienic|buy\w*|upgrad\w*) .{0,10}(nowa |new )?(kart\w*|gpu|grafik\w*)"),
    ("uptime", r"(ile|od ilu) (godzin|czasu|minut) (juz )?(dziala|chodzi|jest wlaczon\w*)(?!.*\b(dysk|ssd|hdd))|(ile|od kiedy) .{0,16}" + _PC + r" .{0,10}wlaczon\w*"),
    ("history_games", r"(ile|how many|how much) (godzin|czasu|hours|time) .{0,24}(w grach|na grani\w*|gral\w*|play\w*|gam(es|ing))|(w jakie|jakie) gry (grane|gral\w*)"),
    ("history_window", r"co (sie )?(robil\w*|dzialo\w*) .{0,24}(dni temu|wczoraj o|w (poniedzialek|wtorek|srode|czwartek|piatek|sobote|niedziele))"),
    ("pc_changes", r"(co|czym|cos|what) .{0,30}(now\w*|inacz\w*|rozni\w*|zmieni\w*|different|changed?|new) .{0,22}(wczoraj|yesterday)|what is different today|co (dzis|dzisiaj) (jest )?inaczej"),
    ("pc_status", r"(system|windows|wszystko|komp\w*) (dziala|jest) (prawidlowo|poprawnie|ok|dobrze)|^(czy )?(jest|wszystko) (git|ok|w porzadku|gra)$"),
    ("voltage_check", r"zasilacz\w* .{0,10}(jest )?(ok|dobry|sprawny|zepsut\w*|pada)|(nie tak|problem) .{0,6}z zasilacz\w*|is my (psu|power supply) (ok|fine|dying)"),
)]


def route(text: str) -> Optional[str]:
    t = (text or "").strip()
    for intent, rx in RULES:
        if rx.search(t):
            if intent in ("why_slow", "symptom_freeze"):
                # "why is excel slow": the named program has its own answer
                from hck_gpt.intents.windows_rules import route as named
                if named(t):
                    return None
            return intent
    return None
