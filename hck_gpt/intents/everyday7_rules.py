"""hck_gpt.intents.everyday7_rules - from 277 questions written for the
2.0.0 test build (2026-12-19), each with a second wording in the other language.

Facts about this PC, one-word requests ("fix it"), shopping with a number,
and small talk. Text arrives folded: lowercase, no Polish letters, no signs.
Answers: responses/r_everyday7.py; small talk itself: hck_gpt/talk.py.
"""
from __future__ import annotations

import re
from typing import Optional

_PC = r"(komp\w*|pc|pecet\w*|laptop\w*|computer|sprzet\w*|maszyn\w*)"
_GPU = r"(kart\w*( graficzn\w*)?|gpu|grafik\w*|graphics( card)?|(my|this) card|rtx|gtx|geforce|radeon)"
_DISK = r"(dysk\w*|drives?|disks?)"
_WHAT = r"(co to( jest| sa| za)?|czym (jest|sa)|co (oznacza|znaczy)|what is( a| an| the)?|what are|whats( a)?|what does|explain|wytlumacz( mi)?)"

RULES = [(i, re.compile(rx)) for i, rx in (
    # ── the choice behind the button "Optimization" (hck_gpt/optimize_menu.py)
    ("optimize_menu", r"^((pokaz |jakie (sa |znasz )?|show( me)? |what are )?(the |mi )?)?(metod\w*|sposob\w*|ways|methods) .{0,8}(optymali\w*|optimi[sz]\w*)( .{0,10})?$"),
    ("optimize_menu", r"^(optymalizacj[ae]|optimi[sz]ation|optimi[sz]e|optimi[sz]ation methods)$"),
    ("optimize_guide", r"^(kompletn\w*|pelne|wszystkie|complete|all|full) (kroki|optimi[sz]ation steps|steps)( optymali\w*| of optimi[sz]ation)?$"),
    ("optimize_more", r"^(powiedz|opowiedz|tell me|napisz)( mi)? (cos )?(wiecej |more )?(o|about) (tych |the |these |waszych |your )?(poradnik\w*|(optimi[sz]ation )?guides?)( .{0,20})?$"),
    # ── questions shown in the topics list (hck_gpt/topics.py) ───────────────
    ("my_ip", r"^(jaki\w*|what|whats|what s) (mam |jest |is )?(moj\w* |my )?(adres )?ip$"),
    ("startup_check", r"^(co|jakie programy|what|which programs) (sie )?(uruchamia\w*|wlacza\w*|startuj\w*|odpala\w*|starts?|launch\w*|runs?) (sie )?(razem )?(z|ze|przy|with|at)( starcie| startem)? ?(windows\w*|system\w*|startup)$"),
    ("system_risk", r"^co .{0,6}(zagraza|grozi) .{0,8}" + _PC + r"$"),
    ("data_stored", r"^(jakie|co|ktore) .{0,10}(dane |danych |informacje ).{0,12}(zbiera\w*|zapisuj\w*|przechowuj\w*|gromadz\w*|trzyma\w*)"),
    ("driver_status", r"^(which|what) drivers (do i have|are installed|have i got)$"),
    ("free_space", r"^(jak |how (do|can) i |how to )?(wyczyscic|oczyscic|clean|clean up|free up) (moj |my |the |this )?(dysk\w*|disk|drive|disk space)( c)?$"),
    # ── facts about this PC ──────────────────────────────────────────────────
    ("pc_name", r"(zmienic|zmien|zmiana) .{0,4}nazw\w* .{0,8}" + _PC + r"|rename .{0,8}" + _PC + r"|change .{0,10}" + _PC + r"( s)? name|(jak|jaka) .{0,8}(nazywa|nazwe|nazwa|nazwany) .{0,10}" + _PC + r"|(what is|whats|what s) (my|this|the) " + _PC + r" (called|named|name)|(nazwa|name of) .{0,6}" + _PC + r"$|" + _PC + r" name$"),
    ("my_ip", r"\b(adres\w* ip|ip address|moje ip|my ip|local ip)\b"),
    ("my_ip", r"^(pokaz |podaj |jakie )?(mi )?(moje |moj |my |show )?(my )?ip$"),
    ("wifi_or_cable", r"(moj|my|ten) (net|internet|pc|komp\w*) .{0,14}(wi ?fi|kab\w*|cable) (czy|or) (wi ?fi|kab\w*|cable|ethernet\w*|po kablu)"),
    ("has_bluetooth", r"(ma|mam|have|has|czy jest|is there) .{0,24}bluetooth\w*$|(does|do) .{0,16}have bluetooth"),
    ("wifi_or_cable", r"(jestem|mam|am i|korzystam|lacze sie|polaczon\w*|is this|connected) .{0,14}(wi ?fi|kabl\w*|cable|ethernet\w*) .{0,6}(czy|or) .{0,6}(wi ?fi|kab\w*|cable|ethernet\w*)"),
    ("ssd_vs_hdd", r"(ile|how many) .{0,10}" + _DISK + r"( mam|.{0,14}(in here|do i have|in this \w+|installed))?$|(what|which) (kind|type|model) of " + _DISK + r"|how (big|large) (is|are) (my|the) " + _DISK + r"|(jaka|ile) .{0,10}(pojemnosc|ma) .{0,10}" + _DISK),
    ("ssd_vs_hdd", r"^(ile|how many) (mam |jest |siedzi )?(dysk\w*|drives|disks)( .{0,24})?$"),
    ("drive_unseen", r"(nie widzi|nie widac|nie wykrywa|nie pokazuje|does ?n ?t see|does not see|not (detected|showing|recogni\w*)|can ?t see|missing) .{0,20}(drugi\w* |now\w* |second |new |my )*" + _DISK + r"|" + _DISK + r" .{0,14}(nie widac|zniknal|disappeared|not (detected|showing|recogni\w*))"),
    ("process_count", r"(ile|how many) .{0,14}(proces\w*) .{0,14}(dziala|jest|chodzi|uruchomion\w*|mam|running|are there|active)|(ile|how many) (proces\w*)$"),
    ("gpu_release", r"(kiedy|ktorego roku|when|how old|ile lat|z ktorego roku) .{0,24}(wyszl\w*|premier\w*|wydan\w*|releas\w*|came out|ma|jest|is) ?.{0,14}" + _GPU + r"|(kiedy|when) .{0,12}" + _GPU + r" .{0,12}(wyszl\w*|releas\w*|came out)"),
    ("gpu_release", _GPU + r" .{0,14}(kiedy|when) .{0,10}(wydali|wydan\w*|wypusc\w*|wysz\w*|releas\w*|came out)"),
    ("gpu_busy", _GPU + r" .{0,8}(sie )?(obija|leni\w*|spi\b|lazy|sleeping|slacking)"),
    ("gpu_busy", _GPU + r" .{0,10}(sie )?(nudzi|odpoczywa|pracuje|is idle|idle|busy|bored|doing)(?!.*(min|srednia|average|today|history|last))|is my " + _GPU + r" (idle|busy|bored|working|being used)|(ile|jak bardzo) .{0,12}(obciazon\w*|uzywan\w*|pracuje) .{0,10}" + _GPU),
    ("power_cost", r"(ile|how many|how much) .{0,10}(pradu|watow|watts?|energii|power|electricity) .{0,24}(bierze|zuzywa|ciagnie|pobiera|uses?|using|draw\w*|taking)"),
    ("pc_now", r"(co|what) .{0,10}(teraz |aktualnie )?\b(robi|dzieje|is|happening|doing)\b (?!waking|keeping|slowing|wrong).{0,14}" + _PC + r"( doing)?( teraz| right now| now| at the moment)?$|^co (teraz )?robi( teraz)? (moj |ten )?" + _PC + r"$"),
    ("self_usage", r"(ile|how much) .{0,6}(ty|you|pc ?workman\w*|ten program|this (app|program)) .{0,12}(zuzywa\w*|bierze\w*|zajmuje\w*|zjada\w*|uses?|take\w*)?.{0,14}(ram\w*|pamiec\w*|memory|cpu|zasob\w*|resources|procesor\w*)|how much (ram|memory|cpu) (do|does) (you|pc ?workman\w*|this (app|program)) (use|take)|(ile|czy) .{0,12}(ram\w*|pamieci|zasobow) .{0,10}(zuzywasz|bierzesz|zajmujesz|zjadasz)"),
    ("history_window", r"^(co|what) .{0,10}\b(dzialo|happened)\b.{0,12}\b(z|to|with|on) .{0,20}$"),
    ("game_lag", r"\b(game|games)\b .{0,10}(stutter\w*|hitch\w*) .{0,40}(fps|second)"),
    ("gaming_temps", r"(typow\w*|zwykl\w*|normaln\w*|usual|typical|average) temp\w* .{0,14}(gr\w+|gam\w+)"),
    ("top_resource_hog", r"(co|kto|what|who|which \w+)( mi)?( tak)? .{0,8}(obciaza|meczy|zapycha|hammer\w*|stress\w*|load\w*|hogging|maxing) .{0,12}(procesor\w*|procek|cpu|" + _PC + r")"),
    ("network_speed", r"(jak|how) (szybk\w*|fast) .{0,12}(internet\w*|net|lacz\w*|connection)"),
    ("network_usage", r"(cos|something|anything) .{0,20}(pobiera|sciaga|download\w*)|(co|what) .{0,16}(sie )?(teraz )?(pobiera|sciaga|is downloading|eating my (internet|bandwidth))"),
    ("hottest_day", r"(najgoretsz\w*|najciepl\w*|hottest) (dzien|dni|day)"),
    # ── games ────────────────────────────────────────────────────────────────
    ("history_games", r"(w co|co) .{0,8}(ostatnio |najwiecej |najczesciej )(gra\w*)|(w co|co) (gram|gralem|gralam) (najczesciej|ostatnio)|(what|which).{0,14}(is my most played|did i play (recently|last)|do i play (the )?most)|most played game|ulubion\w* gra$|moja ulubiona gra"),
    ("too_much_play", r"(za duzo|zbyt duzo|too much) .{0,12}\b(gram|gralem|gralam|play\w*|gam(e|es|ing))\b|(gram|do i play|am i playing|play) .{0,8}(za duzo|too much)|uzalezniony od g\w+|addicted to gam\w+"),
    ("last_fps", r"(ile|jaki\w*|what|how many) .{0,14}(fps\w*|klat\w*) .{0,20}(ostatni\w*|wczoraj\w*|last|previous|earlier)"),
    ("fps_up", r"(gra\w*|game\w*) .{0,14}(plynniej\w*|smoother|szybciej|faster)|(plynniej\w*|smoother) .{0,10}(gra\w*|game\w*|gaming)|make .{0,14}games? .{0,8}(run )?(smoother|faster|better)"),
    ("vram_check", r"(brak\w*|malo|out of|not enough|za malo|insufficient) .{0,6}(pamiec\w* (wideo|graficzn\w*|karty)|video memory|vram)"),
    ("card_resolution", r"\b(4k|1440p|2k|qhd|2160p)\b .{0,24}(ma sens|na moj\w*|on my|udzwignie|pociagnie|da rade|worth)|(can|will|does|czy) .{0,16}" + _GPU + r" .{0,16}(handle|uciagnie|pociagnie|udzwignie|run|do|starczy|wystarczy) .{0,8}\b(4k|1440p|2k|qhd)\b|"
                        r"(jaki|what|which) monitor\w* .{0,18}(do|dla|pod|fits?|for|with|pasuje|match\w*|suit\w*) .{0,12}" + _GPU),
    ("card_resolution", r"\b(4k|1440p|2k|qhd|2160p)\b .{0,14}(na|on|for|do) (tej|ta|mojej|moja|my|this) (karcie|karte|card|gpu)|(czy|will|can) .{0,20}(karta|card|gpu) .{0,14}\b(4k|1440p|2k|qhd)\b"),
    ("game_suggest", r"(jaka|which|what) .{0,6}(jest |is )?(the )?(najlepsz\w*|best) (gra|game)$|w co .{0,10}(zagrac|pograc)$|what (should|can|could) i play"),
    ("mouse_lag", r"(mysz\w*|mouse) .{0,12}(lag\w*|muli|opozni\w*|slow|delay\w*|skacze|jumpy)"),
    ("ram_enough", r"(is|czy|are) \d{1,3} ?(gb|gigs?) .{0,10}(ok|okay|enough|fine|good|wystarcz\w*|starczy|malo|ok$)"),
    # ── shopping ─────────────────────────────────────────────────────────────
    ("upgrade_budget", r"(za|mam|for|with|under|have|budzet|budget|do) .{0,8}\d{2,5} ?(zl|zlotych|pln|usd|eur|euro|dollars?|bucks|pounds|funtow)? .{0,30}(kup\w*|ulepsz\w*|wymien\w*|upgrad\w*|buy|szybc\w*|faster|co brac)|(kup\w*|ulepsz\w*|upgrad\w*|buy|get) .{0,20}(za|for|under|with) .{0,4}\d{2,5}|"
                       r"(zmien\w*|wymien\w*|wloz\w*|chang\w*|improv\w*|poprawi\w*) .{0,34}\b(za|majac|for|with|having) .{0,4}\d{2,5}( ?(zl|zlotych|pln|usd|eur|euro|dollars?|bucks|pounds|funtow))?$"),
    ("cooler_pick", r"(jaki\w*|which|what|polec\w*|recommend) .{0,14}(chlodzeni\w*|cooler\w*|cooling|radiator\w*|aio)( .{0,10}(kupic|wybrac|buy|get|wziac|polecasz|need))?|(kupic|buy) .{0,10}(chlodzeni\w*|cooler)"),
    ("upgrade_advice", r"(warto|oplaca|sens|worth) .{0,24}(moderniz\w*|rozbudow\w*|ulepsz\w*|upgrad\w*|inwestow\w*) .{0,12}(ten|moj|this|my)\w* " + _PC + r"$|is (this|my) " + _PC + r" (still )?worth upgrading"),
    ("upgrade_compat", r"(procesor\w*|procek|cpu) .{0,14}(wystarcz\w*|starcz\w*|da rade|uciagnie|bottleneck\w*|enough|handle|limit\w*) .{0,14}(rtx|rx|gtx|arc) ?[a-z]?\d{3,4}"),
    ("ram_compat", r"\bddr[345]\b .{0,20}(sens|pasuje|wejdzie|zadziala|wlozyc|w moim|fit|work)|(can|could) i (put|use|install|fit) ddr[345]"),
    # ── one word, or everything at once ──────────────────────────────────────
    ("one_tip", r"^(daj|podaj|masz|give|got|have you got)( mi| me)? (jakies |jedna |jakas |a |one |any |some )?(rada|rade|porade|wskazowke|tip|advice|tips)( .{0,20})?$|^(jakas|jakies) (rada|rady|wskazowk\w*)$|^any (tips?|advice)( for me| for my pc)?$"),
    ("biggest_problem", r"(najwiekszy|glowny|najgorszy|biggest|main|worst) (problem|klopot|issue|weakness|minus)|(slabe strony|najslabsz\w*) .{0,10}" + _PC),
    ("rate_pc", r"(co|what) .{0,8}(sadzisz|myslisz|you think) .{0,10}" + _PC + r"$|(ocen\w*|rate|score|ile (na|punktow|gwiazdek)) .{0,12}" + _PC + r" .{0,14}(1 (do|to) 10|od 1|10|skali|scale)?$"),
    ("works_well", r"(co|what) .{0,6}(dziala|jest|is|s) .{0,8}(dobrze|dobre|swietnie|w porzadku|working well|good|fine|ok)( .{0,8}" + _PC + r")?$|(mocne strony|strong points|strengths) .{0,10}" + _PC),
    ("do_it_all", r"^(prosze )?(napraw|napraw (to|go|mi|wszystko|komp\w*|pc)|fix (it|this|my (pc|computer)|everything))( prosze| please)?$|(zrob|do) (to )?(wszystko|everything) .{0,12}(za mnie|for me)|^(zrob|ogarnij|zajmij sie) (cos (milego|dobrego)|nim|tym|moj\w* komp\w*|komp\w*).{0,24}$|^do something (nice|good) .{0,16}$|^(ogarnij|zajmij sie|take care of)( to| tym| it| this| go)?$"),
    ("suggest_actions", r"co .{0,8}(mam|powinien\w*|powinnam|moge) .{0,16}zrobic .{0,12}" + _PC + r"|what (should|can|could) i do (for|with|about) .{0,6}" + _PC + r"|(co|what) .{0,14}dzis\w* zrobic .{0,8}" + _PC),
    ("free_space", r"^(zrob |make )?(porzadek|porzadki)( (na|w|z) (dysku?|plikach|plikami|kompie|kompem|komputerze))?$|^(posprzataj|sprzataj|wyczysc( go)?|oczysc|porzadki|clean( it)?( up)?|clean up|tidy up)( prosze| please| my (pc|computer)| (moj |ten )?komp\w*)?$|(low on|running out of|malo|brakuje) .{0,6}(disk )?(space|storage|miejsca) .{0,40}(delete|usun\w*|remove|wyrzucic|co robic|what)"),
    ("speed_up_pc", r"^(przyspiesz|przyspiesz (go|mi|komp\w*|pc)|make (it|my pc|this pc) (faster|quicker)|speed it up|szybciej)( prosze| please)?$"),
    # ── the program ──────────────────────────────────────────────────────────
    ("version_news", r"(co|what) .{0,6}(nowego|new) .{0,10}(wersj\w*|version|aktualizacj\w*|update|2 0|pc ?workman\w*)|(co|what) .{0,6}(zmienil\w*|changed) .{0,12}(w (tej |nowej )?wersji|in (this|the new) version)|changelog|lista zmian"),
    ("ai_context", r"(jak dlugo|od kiedy|how long) .{0,14}(mnie |me )?(znasz|uczysz|obserwujesz|known|know|learning|watching)"),
    ("weekly_trends", r"(raport|podsumowani\w*|report|summary) .{0,10}(tygod\w*|week\w*)|(week s|weekly|this weeks?) (report|summary)"),
    ("quit_app", r"(jak|how) .{0,12}(cie|ciebie|you|pc ?workman\w*|ten program|this (app|program)) .{0,10}(wylaczyc|zamknac|wylaczam|off|close|quit|exit|stop)|(jak|how) .{0,12}(wylaczyc|zamknac|turn|close|quit|exit|stop) .{0,8}(cie|ciebie|you|pc ?workman\w*|ten program|this (app|program))( off)?$"),
    ("data_reset", r"^(zapomnij|forget|wymaz|usun|wykasuj|skasuj|wyczysc|delete|erase|wipe|clear) .{0,12}(o mnie|about me|wszystko|everything|moje dane|my data|nauk\w*|what you (know|learned)).{0,16}$"),
    ("vs_others", r"na tle innych|compared? (to|with) (others?|other)|od innych$|(porownaj|compare|jak wypada\w*|lepszy|gorszy|better|how does) .{0,20}" + _PC + r" .{0,16}(innymi|innych|inne|others?|other people|reszt\w*|average|sredni\w*|stand|rank)"),
    ("where_charts", r"(gdzie|where|pokaz|show) .{0,16}(wykres\w*|charts?|graphs?|histori\w* (w )?(pomiar\w*|czujnik\w*))"),
    ("watch_for_me", r"(powiadom|daj znac|ostrzez|zaalarmuj|ustaw alarm|alarm|alert|warn|notify|tell) (mnie |me |mi )?(gdy|jak|jesli|kiedy|when|if) .{0,40}|^(prosze |please |can you |mozesz )?(pilnuj|obserwuj|monitoruj|sledz|watch|monitor(?! (nie|sie|is|not|won|do|for))|keep an eye on) .{0,16}(temp\w*|cpu|gpu|komp\w*|pc|procesor\w*|kart\w*|computer) ?.{0,24}"),
    ("miner_check", r"(koparka|koparke|kopark\w* (krypto\w*|bitcoin\w*)|crypto ?miner|miner|kopie (krypto\w*|bitcoin\w*)|mining) .{0,20}|.{0,30}(koparka|koparke|crypto ?miner|bitcoin miner)$"),
    ("virus_check", r"(wlamal\w*|zhakowa\w*|hacked|hack(ed)? (me|my)|przejal|broken into) .{0,20}(" + _PC + r"|mnie|me)?$|(someone|ktos) .{0,14}(hack\w*|wlamal\w*)"),
    ("fan_quiet", r"(co zrobic|zrob|jak|make|how) .{0,24}(ciszej|cichszy|cicho|quieter|silent|less noisy)"),
    ("symptom_noisy", r"why is (my|this) " + _PC + r" (so |that )?(loud|noisy)|czemu .{0,16}(tak )?(glosno|halasuje|glosny|wyje)|dlaczego .{0,16}(glosno|halasuje|glosny)"),
    ("cooling_advice", r"(co zrobic|zrob|jak|make|how) .{0,24}(chlodniej|chlodniejszy|run cooler|cooler temps)"),
    ("symptom_freeze", r"(komp\w*|pc|computer|windows(?! update)\w*|wszystko|nic|nothing|everything) .{0,12}(nie reaguje|nie odpowiada|zawiesi\w*|zamarz\w*|not respond\w*|responds|is frozen|froze|freezes)"),
    ("version_check", r"(kiedy|when) .{0,16}(nowa|next|new) (wersja|version|aktualizacja pc ?workman\w*)|(when|kiedy) .{0,14}(next|nastepna) (release|wersja)"),
    ("part_verdict", r"(czy |is )?(moja|my) " + _GPU + r" .{0,8}(dobra|slaba|good|bad|any good|ok|weak)$"),
    ("driver_status", r"(are |is |czy )?(my|moje|moj) (drivers?|sterownik\w*) .{0,12}(ok|okay|good|fine|up to date|current|old|aktualn\w*|dobr\w*|w porzadku|stare)$"),
    ("what_remembered", r"(what|co) .{0,12}(learn\w*|know|nauczyl\w*|zapamietal\w*|wiesz) .{0,12}(about me|o mnie)"),
    ("restart_check", r"(when|kiedy) .{0,20}(last|ostatnio|ostatni raz) .{0,14}(crash\w*|shut down by itself|wywali\w*|padl\w*|sam wylaczyl)"),
    ("startup_check", r"(windows\w*|system|komp\w*|pc) .{0,10}(start|boot|wstaje|uruchamia\w*) .{0,8}(faster|quicker|szybciej)|(start|boot|uruchomi\w*) .{0,12}(windows\w*|pc|my computer|komp\w*) (faster|szybciej)|(przyspieszyc|speed up) .{0,8}(start|uruchamianie|startup|boot)\b"),
    ("background_load", r"(co|what) .{0,8}(siedzi|dziala|chodzi|wisi|sits|runs) .{0,8}(w tle|in the background)"),
    ("free_space", r"(jaka|ile) .{0,10}(woln\w*) (przestrzen\w*|miejsc\w*)|how much (space|room) .{0,10}(left|free)"),
    ("suggest_actions", r"(czy )?(pan |pani )?(wiesz|wie) .{0,4}co .{0,10}(z |jest z )(moim )?" + _PC + r"$"),
    ("psu_size", r"(zasilacz|psu|power supply|\d{3,4} ?w(at\w*)?) .{0,16}(styknie|wystarczy|starczy|da rade|uciagnie|enough)"),
    ("process_identity", r"^co to (za |ten |to )?(trustedinstaller|svchost|csrss|lsass|dwm|runtimebroker|searchindexer|msmpeng|wmiprvse|conhost|dllhost|ctfmon|sihost)(\.exe| exe)?$"),
    ("fps_up", r"(wiecej|more) (klatek|fps\w*|frames)"),
    ("ram_why_high", r"(zrob|do|fix) .{0,10}(cos|something|anything) .{0,12}(ram\w*|pamieci\w*|memory)|(cos|something) zrob .{0,10}ram\w*"),
    ("app_capabilities", r"^(po co|na co|why|what) .{0,10}(mi |do i need |is )?(ten program|this (program|app))( for)?$"),
    ("enough", r"^(przestan|dosc|starczy|wystarczy)( juz)?$"),
    ("power_cost", r"(ile|how much) .{0,18}(kosztuje|cost\w*) .{0,24}(miesi\w*|to run|a month|per month|rocznie|dziennie|prad\w*)"),
    ("history_games", r"(jak dlugo|ile) (juz )?dzis\w* (gram|gralem|gralam)|how long did i play today"),
    ("app_capabilities", r"^(co|o co|what) (moge|mozna|can i|should i) .{0,10}(zapytac|pytac|ask)( .{0,8})?$"),
    ("stale_apps", r"ktor\w* gr[ay] zajmuj\w* najwiecej$|(jak\w*|ktor\w*|co|which|what) .{0,14}(program\w*|gr[ay]\w*|gier|aplikacj\w*|apps?|games?)? ?.{0,10}(zajmuj\w*|takes?|uses?) .{0,8}(najwiecej|most)( miejsca| space| disk space)$|(najwieksze|biggest|largest) (gry|programy|games|programs|apps)"),
    ("uptime", r"(kiedy|when|what time) .{0,14}(ostatnio |last )?(wlaczyl\w*|uruchomil\w*|restart(ed)?\b|turn\w* on|\bstart\w*|\bboot\w*) .{0,10}" + _PC),
    ("startup_check", r"(co|what) .{0,10}(laduje|startuje|wlacza|odpala|loads?|launch\w*|starts?) .{0,12}(starcie|poczatku|startup|boot|razem z|with windows)"),
    ("browser_heavy", r"(chrome|opera|edge|firefox|brave|przegladark\w*|browser) .{0,14}(zarlok\w*|zre|zjada|hog|heavy|hungry|pozera)"),
    ("pc_checkup", r"^(sprawdz|check|przejrzyj|zbadaj|obejrzyj) .{0,12}(" + _PC + r"|czy wszystko .{0,12}|wszystko|everything)$"),
    ("optimize_guide", r"^(zoptymalizuj|optymalizuj|optimi[sz]e)( .{0,12})?$"),
    ("ram_enough", r"(czy )?(potrzebuje|potrzeba mi|do i need|need) (wiecej|more) (ramu?|pamieci|memory)|starczy mi ramu"),
    ("new_pc_advice", r"(kiedy|when) .{0,14}(wymienic|kupic|buy|replace) .{0,12}" + _PC + r"$"),
    ("disk_health", r"(ile|how long) .{0,12}(wytrzyma|pozyje|posluzy|will) .{0,10}(moj|my|this|ten) (dysk|ssd|drive|disk)( last)?$"),
    ("new_part_seen", r"(kupilem|kupilam|dostalem|dostalam|wlozylem|zamontowalem|mam|got|bought|installed|have) .{0,12}(now\w*|new) (kart\w*|graphics card|gpu|procesor\w*|cpu|ram|pamiec\w*|memory|dysk\w*|ssd|drive|zasilacz\w*|psu|chlodzeni\w*|cooler|plyt\w*|motherboard)"),
    ("curiosity", r"^(pokaz|show)( mi| me)? (cos|something) (fajnego|ciekawego|super|cool|interesting|fun)$"),
    ("network_drop", r"(pada|zrywa|rozlacza|przerywa|znika|drop\w*|disconnect\w*|cuts out|dies) .{0,10}(mi |sie )?(net|internet|wi ?fi|connection)\b|\b(net|internet|wi ?fi|connection) .{0,12}(pada|zrywa|rozlacza|przerywa|znika|keeps? (drop\w*|disconnect\w*|cutting))"),
    ("is_it_free", r"^(ile kosztujesz|are you free|how much do you cost|jestes (darmow\w*|za darmo|platn\w*))$"),
    ("language_change", r"(jakie|ile|what|which|how many) .{0,10}(jezyk\w*|languages?)( .{0,10}(masz|znasz|mowisz|obslugujesz|do you|speak))?$"),
    ("ask_less", r"^(nie spamuj|badz cicho|zamknij sie|shut up|be quiet|stop spamming|nie gadaj tyle)( .{0,10})?$"),
    ("suggest_actions", r"(co|what) (bys|would you|by sie) .{0,8}(zmienil\w*|poprawil\w*|change|improve|zrobil\w*) .{0,12}" + _PC),
    ("perf_change", _PC + r" .{0,10}(szybszy|wolniejszy|faster|slower) .{0,8}(niz|than)"),
    ("new_pc_advice", r"(ile lat|jak dlugo|how long|how many years) .{0,10}(pozyje|posluzy|wytrzyma|will) .{0,10}" + _PC + r"( last)?$"),
    ("disk_usage_why", r"(co|what|kto|who) .{0,10}(uzywa|obciaza|meczy|uses?|using|hammering) .{0,8}" + _DISK),
    ("about_author", r"(twoj|your) (autor|tworca|author|creator|maker)"),
    ("compliment", r"^(dobra|swietna|super|nice|good|great) (robota|work|job)( .{0,10})?$"),
    ("usage_hours", r"(kiedy|o ktorej( godzinie)?|w jakich godzinach|when|what (time|hours?)( of the day)?) .{0,12}(jest|is|are|does) .{0,14}" + _PC + r" .{0,10}(najbardziej (zajety|obciazony|uzywany)|busiest|most (busy|used|active)|busy)|"
                    r"(ile|how many|how much) (godzin\w*|hours|time) (dziennie|na dzien|w ciagu dnia|a day|per day|daily|each day|every day) (?!.*\b(play\w*|gram|gra|game\w*)\b).{0,14}(dziala|chodzi|pracuje|jest wlaczon\w*|do|does|is|am|siedze|work\w*|run\w*|on|use\w*)|"
                    r"(ile|how many|how long) .{0,10}" + _PC + r" .{0,10}(dziala|chodzi|pracuje|jest wlaczon\w*|work\w*|run\w*|is on) (dziennie|na dzien|a day|per day|every day|each day)|(jak wyglada|how does) .{0,12}(dzien|day) .{0,14}" + _PC + r"|(kiedy|o ktorej|when|what hours) .{0,24}(siedze|uzywam|korzystam|jestem|sit|use|am i) .{0,14}" + _PC + r"|(ile|how long|how many hours) .{0,24}(siedze|spedzam|sit|spend) .{0,14}" + _PC),
    # ── trouble said in other words ──────────────────────────────────────────
    ("monitor_no_signal", _PC + r" .{0,14}(wlacza sie|dziala|turns on|starts|is on) .{0,14}(nie ma|brak|bez|no) (obraz\w*|display|picture|signal|sygnal\w*)|(drugi|second|dwa|two) .{0,6}monitor\w* .{0,18}(nie dziala|jeden|not (detected|working)|nie wykryw\w*|only one)"),
    ("battery_drain", r"(laptop\w*|bateri\w*|battery) .{0,10}(szybko|fast|quickly) .{0,8}(sie )?(rozladow\w*|drain\w*|dies)|(laptop\w*|bateri\w*|battery).{0,8}(sie )?(szybko )?(rozladowuj\w*|drains?)"),
    ("fix_device", r"(nie mam|brak|nie ma|no) (dzwieku|sound|audio) .{0,8}(w|na|in|on|from) .{0,8}(sluchawk\w*|glosnik\w*|headphones?|speakers?|headset)"),
    ("audio_crackle", r"(dzwiek|sound|audio) .{0,12}(przerywa|rwie|skacze|cuts out|stutters)"),
    ("cpu_100_idle", r"(nic nie robie|doing nothing|idle) .{0,30}(100|cpu|procesor\w*) .{0,10}"),
    ("curiosity", r"^(opowiedz|powiedz)( mi)? cos( ciekawego)?$|^tell me something( interesting| cool| fun)?$|co nowego.{0,3}ciekaw\w*$"),
    ("game_suggest", r"^(zgadnij|guess) .{0,10}(gram|playing|play)"),
    ("negative_feedback", r"^(you are|you re|youre|jestes) .{0,10}(dumb|stupid|useless|bad|glup\w*|beznadziejn\w*|slab\w*|idiot\w*)( .{0,12})?$"),
    ("compliment", r"^(jestes|you are|you re|youre) .{0,8}(madr[ya]\b|bystr\w*|fajn\w*|dobry|dobra|mil\w*|smart|clever|funny|nice|cool|good|najlepsz\w*|super|swietn\w*|genialn\w*|kochan\w*|wspanial\w*|the best|great|awesome|amazing|brilliant)( .{0,12})?$"),
    ("joke", r"^(opowiedz |daj |dawaj |tell me |a )?(inny|jeszcze jeden|kolejny|nastepny|another( one)?|one more|next one)( kawal| zart| joke| dowcip)?$"),
    ("history_window", r"^co (ty )?(dzis\w* |wczoraj )(robiles|robilas|robil\w*)$|^what did you (do|see) (today|yesterday)$"),
)]
_OTHER_PC = re.compile(r"(moge|mozna|can i|could i|czy|install|zainstal\w*|uzywac|use).{0,34}(drugim|drugi|innym|inny|another|second|other|wszystkich|kilku|two|dwoch).{0,10}" + _PC)


def route(text: str) -> Optional[str]:
    t = (text or "").strip()
    if re.fullmatch(r"[abc1-3]", t):
        from hck_gpt import talk
        return "quiz_answer" if talk.quiz_open() else None
    if _OTHER_PC.search(t) and re.search(r"\b(cie|ciebie|you|pc ?workman\w*|program\w*|app|licencj\w*)\b", t):
        return "another_pc"
    from hck_gpt import talk
    for intent, rx in RULES:
        if rx.search(t):
            return intent
    if re.fullmatch(r"(teraz |wlasnie |dzis |now )?(gram|bede gral|bede grac|odpalam|i am playing|i m playing|im playing|i play)( teraz| dzis| now)? (w |in )?[\w ]{3,40}", t):
        from hck_gpt import game_check as gc
        if gc.find_game(t, sure=True):
            return "i_play"
    if re.search(r"(ustawieni\w*|settings) .{0,10}(do|dla|w|for|in) ", t + " "):
        from hck_gpt import game_check as gc
        if gc.find_game(t, sure=True):
            return "game_can_run"
    return "talk" if talk.find(t) else None
