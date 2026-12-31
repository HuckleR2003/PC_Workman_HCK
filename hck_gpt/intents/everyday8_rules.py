"""hck_gpt.intents.everyday8_rules - chatty and curious questions (2026-12-25).

People talk to hck_GPT like to a person: shut down or restart, sleep or
hibernate, why the fan is loud at night, what the PC did today, its busiest
hour and records, "are you an AI", "what can't you do", and things nobody can
know from a PC (its price, the warranty, who sat at it, which sites were
visited). Answers: responses/r_everyday8.py. Text arrives folded: lowercase,
no Polish letters, no signs ("what's" is "what s").

Every answer uses this PC's own data or says plainly what is missing.
"""
from __future__ import annotations

import re
from typing import Optional

_PC = r"(komp\w*|pc|pecet\w*|laptop\w*|computer|sprzet\w*|maszyn\w*)"
_ME = r"(hck ?gpt|you|ty|pc ?workman|asystent\w*|assistant)"

RULES = [(i, re.compile(rx)) for i, rx in (
    # ── shutting down, restarting, sleeping ──────────────────────────────────
    ("shutdown_restart", r"(zamknij|zamkniec\w*|wylacz\w*|shut ?down|shutting down|turn(ing)? off) .{0,30}\b(nie (jest|to)|not|isn t|vs|versus|czy|or|a|same as|to samo co|zamiast|instead of|differ\w*|rozni\w*)\b .{0,16}(restart\w*|uruchom\w* ponownie|ponowne uruchomienie|reboot\w*)"),
    ("shutdown_restart", r"(restart\w*|reboot\w*|uruchom\w* ponownie) .{0,24}\b(vs|versus|czy|or|a|same as|to samo co|differ\w*|rozni\w*|lepsz\w*|better than)\b .{0,16}(zamkn\w*|wylacz\w*|shut ?down|shutting down|turn(ing)? off)"),
    ("update_shutdown", r"(aktualizuj|update) (i|and) (zamknij|wylacz|shut ?down|uruchom ponownie|restart)"),
    ("update_now", r"^(should i |czy (mam |powinienem |powinnam |warto )?|warto (teraz )?)(teraz |now )?(update|aktualizowac|zaktualizowac) (windows|system)\w*( teraz| now| juz| today| dzis)?$"),
    ("leave_on", r"(zostawi\w*|zostawia\w*|leave|leaving|keep\w*) .{0,24}(wlaczon\w*|\bon\b|running) .{0,12}(caly czas|calymi dniami|cala dobe|24 ?7|24 ?h|all the time|all day|non ?stop|ciagle|stale|for days|for weeks|tygodniami)"),
    ("leave_on", r"(czy|is it) .{0,12}(szkodzi|zle|bad|harm\w*|ok|okay) .{0,24}(24 ?7|non ?stop|caly czas wlaczon\w*|on all the time|always on)"),
    ("sleep_hibernate", r"(uspieni\w*|usypia\w*|\bsleep\b|stan wstrzymania) .{0,14}\b(czy|or|vs|versus|a|and|od|from|than)\b .{0,8}(hibernac\w*|hibernat\w*)|(hibernac\w*|hibernat\w*) .{0,14}\b(czy|or|vs|versus|a|and|od|from|than)\b .{0,8}(uspieni\w*|usypia\w*|sleep\w*)|^(co to( jest)?|czym jest|what is|whats|what s) (a )?(hibernacja|hibernation)$"),
    ("power_cut_sleep", r"(prad|power|zasilani\w*|electricity) .{0,20}(zniknie|znika|wysiadzie|padnie|zgasnie|go(es)? out|went out|cut|fails?|outage) .{0,24}(uspieni\w*|sleep\w*|hibernac\w*|wstrzyman\w*)|(uspieni\w*|sleep\w*|hibernac\w*) .{0,24}(prad|power|zasilani\w*) .{0,14}(zniknie|wysiadzie|padnie|go(es)? out|cut|outage)"),
    ("lock_signout", r"(zablok\w*|blokad\w*|\block\w*) .{0,20}(wylog\w*|sign(ing)? out|log(ging)? off|log out)|(wylog\w*|sign(ing)? out|log(ging)? off|log out) .{0,24}(zablok\w*|\block\w*|zamkn\w*|shut ?down|wylacz\w*)"),
    ("uptime", r"(kiedy|when) .{0,10}(ostatnio|ostatni raz|last) .{0,10}(restart\w*|uruchamial\w* ponownie|rebooted|restarted|booted)|(when was|kiedy byl) (the )?(last|ostatni) (restart|reboot|boot)"),
    # ── noise, heat, load ────────────────────────────────────────────────────
    ("night_noise", r"(wentylator\w*|wiatrak\w*|fans?|" + _PC + r") .{0,24}(glosn\w*|halas\w*|wyj\w*|szumi\w*|buczy|loud|noisy|noise|spin\w*|revs?) .{0,24}(w nocy|noca|nocami|at night|overnight|in the night|middle of the night)|(w nocy|noca|at night) .{0,20}(wentylator\w*|wiatrak\w*|fans?) .{0,14}(glosn\w*|wyj\w*|szumi\w*|loud|spin\w*)"),
    ("fans_spin_up", r"(wentylator\w*|wiatrak\w*|fans?|cooler\w*) .{0,16}(nagle|losowo|co chwile|od czasu do czasu|suddenly|randomly|out of nowhere|sometimes|keep) .{0,14}(przyspiesz\w*|wyj\w*|rozkrec\w*|szum\w*|spin(s|ning)? up|ramp(s|ing)? up|rev(s|ving)?|get(s)? loud|go(es)? loud)|(fans?|wentylator\w*|wiatrak\w*) .{0,12}(spin(s|ning)? up|ramp(s|ing)? up|rev(s|ving)? up) .{0,20}(nothing|no reason|idle|bez powodu|randomly)"),
    ("full_load_ok", r"(czy|is|are) .{0,6}\b100( ?%| procent\w*| percent)? .{0,12}(procesor\w*|procka|cpu|ram\w*|pamieci|dysk\w*|disk|gpu|karty|karta) .{0,10}(to )?(zle|zly|szkodzi|niebezpieczn\w*|bad|dangerous|harmful|normal\w*|ok)\b|\b100( ?%| procent| percent)? (cpu|procesor\w*|gpu|dysk\w*|disk|ram) (is )?(bad|ok|normal|zle|normaln\w*|dangerous)|(is it|czy to) (bad|ok|normal|dangerous|zle|szkodzi|normalne) .{0,22}(cpu|procesor\w*|procek|gpu|karta|dysk\w*|disk|ram) .{0,14}\b100\b"),
    ("disk_health", r"(ile|jak dlugo|how long) .{0,10}(wytrzyma|pociagnie|posluzy|will .{0,10} last|last) .{0,14}(dysk\w*|ssd|nvme|hdd|drive)|(ile|jak dlugo|how long) .{0,10}(dysk\w*|ssd|drive) .{0,10}(wytrzyma|pociagnie|will last|last)"),
    ("bottleneck", r"^(?!.*\b(gra|game|haslo|password)\b).*(\bnajslabsz\w*|\bweakest\b|slabe ogniwo|weak (link|point|spot))"),
    # ── this PC in numbers ───────────────────────────────────────────────────
    ("history_today", r"^(?!.*\b(gr(a|am|al|alem|alam|ac)|play\w*|game\w*)\b)(ile|how (long|many hours|much time)) .{0,30}\b(siedz\w*|uzyw\w*|korzyst\w*|wlaczon\w*|dzial\w*|pracowal\w*|use|used|using|was on|been on|spent|spend)\b.{0,30}\b(dzis|dzisiaj|today)\b"),
    ("history_today", r"^(?!.*\b(gr(a|am|al|alem|alam|ac)|play\w*|game\w*)\b)(ile|how (long|many hours|much time)) .{0,12}\b(dzis|dzisiaj|today)\b .{0,30}\b(siedz\w*|uzyw\w*|korzyst\w*|wlaczon\w*|dzial\w*|pracowal\w*|use|used|using|was on|been on|spent|przy komputerze|on the (pc|computer)|at the (pc|computer))"),
    ("total_hours", r"(ile|how many) (godzin|hours) .{0,10}(w sumie|lacznie|razem|in total|total|altogether|overall)|(w sumie|lacznie|in total|altogether) .{0,20}(godzin|hours) .{0,24}(przepracowal\w*|dzialal\w*|worked|run|on)|(ile|how many) (godzin|hours) .{0,30}(przepracowal\w*|has (it|my \w+) (worked|been running)|worked so far)"),
    ("watching_since", r"(od kiedy|odkad|since when|how long have you been|jak dlugo (juz )?(mnie |go |ten komputer |moj komputer )?) .{0,24}(obserwujesz|obserwuje|patrzysz|patrzy|pilnujesz|pilnuje|znasz|monitorujesz|monitoruje|watching|watches|monitoring|tracking|know|zainstalowan\w*|installed|ze mna|with me)|(when did (you|pc ?workman) (start|first))|(kiedy (zaczales|zaczelas|pc ?workman zaczal))"),
    ("pc_birthday", r"(ile|jak) .{0,4}(lat|stary|stare) .{0,10}" + _PC + r"|how old .{0,10}" + _PC + r"|ile lat .{0,10}" + _PC + r"|"
                    + _PC + r".{0,14}(urodzin\w*|birthday)|(urodzin\w*|birthday).{0,14}" + _PC + r"|(kiedy|when) .{0,10}(zainstalowan\w*|installed|instalowal\w*) .{0,8}(windows\w*|system\w*)|(kiedy|when) .{0,6}(windows|system) .{0,10}(zainstalowan\w*|installed)|(data|date) (instalacji|of install\w*) .{0,6}(windows|systemu)"),
    ("pc_records", r"(rekord\w*|records?) .{0,20}(" + _PC + r"|wszech czasow|of all time|ever)|" + _PC + r" .{0,6}(rekord\w*|records?)|^(jakie|what|whats|what s) .{0,10}(rekord\w*|records?)$"),
    ("app_most_used", r"^(?!.*\b(gr(a|e|y|am|ach)|w co|games?|play\w*)\b).*(jaki\w*|which|what|z jakiego|z ktorego|ktor\w*) .{0,10}(program\w*|aplikacj\w*|apps?|application\w*|software) (najczesciej |najwiecej |the most |most )?(uzywam|korzystam|uruchamiam|odpalam|otwieram|do i use|i use|do i run|i run|do i open)\b|(najczesciej|most) (uzywan\w*|used) (program\w*|aplikacj\w*|apps?)"),
    ("pc_one_line", r"(opisz|describe|podsumuj|summari[sz]e|sum up) .{0,16}" + _PC + r" .{0,10}(jednym|w jednym|one|a single|1) (zdani\w*|sentence|line|word|slow\w*)|" + _PC + r" (w|in) (jednym|one) (zdaniu|sentence|slowie|word)"),
    ("pc_mood", _PC + r" .{0,10}(jest )?(szczesliw\w*|zadowolon\w*|smutn\w*|happy|sad|in a good mood|w dobrym humorze|w dobrym nastroju)|(is|czy) (my|moj|ten|this) " + _PC + r" (happy|sad|szczesliwy|zadowolony)"),
    ("power_count", r"(ile razy|how many times|how often) .{0,24}(wlaczal\w*|uruchamial\w*|startowal\w*|turned on|started|booted|switched on|went to sleep|spal|zasypial|uspion\w*|slept)|(ile|how many) (startow|uruchomien|boots|starts|wybudzen|wakes|drzemek|naps)\b"),
    ("history_window", r"^(what did (i|my (pc|computer)|the (pc|computer)) do|co (robilem|robilam|robil moj komputer|robil komputer)) .{0,14}(today|yesterday|dzis|wczoraj|last night|w nocy|this morning|rano)( na komputerze| on (the|my) (pc|computer))?$"),
    ("usage_hours", r"(busiest|najbardziej (zajet\w*|obciazon\w*|aktywn\w*)|most (active|busy)) (godzin\w*|hour|time of (the )?day|pora)|" + _PC + r" s busiest|(o ktorej|w jakich godzinach|what time|which hour) .{0,24}(najbardziej (zajety|obciazony|aktywny|uzywany)|busiest|most (busy|active|used))"),
    ("health_check", r"^(czy )?(moj |ten )?" + _PC + r" (jest )?(w porzadku|okej|zdrowy|sprawny)$"),
    ("battery_health", r"^(how is|hows|how s|jak (sie )?(ma|trzyma)|jaki (jest )?stan) (my |moja |moj |the )?(bateri\w*|battery)( health| doing)?$"),
    ("windows_update_state", r"(do i have|czy (mam|sa|czekaja)|are there|any) .{0,10}(updates?|aktualizacj\w*) .{0,12}(waiting|pending|czekaj\w*|do zainstalowania|to install|oczekuj\w*)"),
    # ── about the assistant ──────────────────────────────────────────────────
    ("offline_ai", r"\b" + _ME + r"\b .{0,16}(offline|bez internetu|without (the |an )?internet|w chmurze|in the cloud|need\w* (the )?internet|potrzebuj\w* internet\w*)|^(czy )?(dzialasz|pracujesz|myslisz|working|work|do you work) .{0,6}(offline|bez internetu|without internet)|(potrzebujesz|do you need|does it need) .{0,8}(internet\w*|sieci|polaczeni\w* z internetem)( .{0,14})?$"),
    ("chat_history", r"(zapisujesz|zapamietujesz|przechowujesz|trzymasz|logujesz|\bsave\b|saving|store|\bkeep\b|\blog\b) .{0,10}(nasz\w* |our |te |this |moj\w* |my )?(rozmow\w*|czat\w*|chat\w*|conversation\w*|wiadomosc\w*|messages)"),
    ("learn_from_chat", r"(uczysz sie|do you learn|learning) .{0,10}(z |from |o )?(naszych |our |mojej |my )?(rozmow\w*|chat\w*|conversation\w*|me|mnie)|(will you|czy) (remember|zapamietasz|bedziesz pamietac) .{0,16}(jutro|tomorrow|later|pozniej|next time|nastepnym razem)"),
    ("about_assistant", r"\b(are|r) (u|you) (chat ?gpt|gpt|openai|gemini|copilot|siri|alexa|grok|claude)\b|(jestes|czy jestes) (chat ?gpt\w*|gpt|gemini|copilot|siri|alexa|grok|claude)|^(what|whats|what s) (is )?(your|ur) name$|^jak sie nazywasz$"),
    ("limits", r"(czego|co) .{0,6}nie (potrafisz|umiesz|mozesz|zrobisz|jestes w stanie|wiesz)|what (can t|cannot|can not|are you not able to|don t) you (do|know)|(your|twoje) (limit\w*|ograniczeni\w*)|what are you (bad at|not able)"),
    ("how_smart", r"(jak|how) (madr\w*|inteligent\w*|bystr\w*|smart|clever|intelligent) (jestes|are you|is hck ?gpt)|^(jak|how) (dzialasz|myslisz|do you work|do you think)( w srodku| inside| under the hood)?$|(are you|czy jestes) (a |an )?(llm|duzy model|large language model|neural network|siec neuronow\w*)"),
    ("camera_mic", r"(widzisz|slyszysz|podgladasz|nagrywasz|\bsee\b|\bhear\b|record\w*|listen\w*) .{0,10}(\bmnie\b|\bme\b|przez kamer\w*|through (the |my )?(camera|webcam)|(moj\w*|my) (ekran|screen|kamer\w*|camera|webcam|mikrofon\w*|mic\w*))|(kamer\w*|camera|webcam|mikrofon\w*|microphone) .{0,16}(uzywasz|dostep|access|\buse\b|using|wlaczasz|turn on)"),
    ("user_name", r"^(what s|whats|what is|do you know|tell me) (my|me my) name$|^(jak|czy wiesz jak) (mam na imie|sie nazywam)$|^(kim|who) (ja )?(jestem|am i)$"),
    ("doing_now", r"^(a )?(co|what) (teraz |aktualnie |wlasnie )?(robisz|are you doing|r u doing|you doing)( teraz| now| right now)?$|^(co porabiasz|whatcha doing|wyd)$"),
    ("chat_count", r"(ile|how many) .{0,10}(pytan|wiadomosci|questions|messages) .{0,20}(zadal\w*|napisal\w*|wyslal\w*|asked|sent|written|wrote)|(how many times|ile razy) .{0,10}(rozmawialismy|pisalem do ciebie|pisalam do ciebie|we (talked|chatted)|have we talked|did i ask you)"),
    ("can_shutdown", r"(mozesz|potrafisz|can you|could you|umiesz) .{0,6}(wylaczyc|zamknac|zrestartowac|uspic|restart|shut ?down|turn off|reboot|put to sleep) .{0,6}(moj |my |ten |this |the )?(" + _PC + r"|windows|system)( .{0,20})?$|^(wylacz|zrestartuj|uspij|shut down|restart|turn off) (moj |my |ten |this |the )?" + _PC + r"( za .{0,12}| in .{0,12}| o .{0,8}| at .{0,8})?$"),
    ("trust", r"(moge|mozna|can i|should i) (ci |you )?(ufac|zaufac|trust)( ci| you| pc ?workman| this (app|program))?$|(czy )?(pc ?workman|ten program|this (app|program)) (jest )?(is )?(bezpieczn\w*|safe|legit\w*|trustworthy|a virus|malware|spyware|wirus\w*)"),
    ("platforms", r"\b" + _ME + r"\b .{0,16}(mac\w*|macos|linux\w*|ubuntu|chromebook|steam deck)|^(czy )?(dzialasz|works?|is there .{0,10}version|jest wersja) .{0,10}(na |on |for )(mac\w*|linux\w*|macos|ubuntu)"),
    ("app_size", r"(ile|how much) .{0,10}(miejsca|space|disk|dysku|storage) .{0,14}(zajmujesz|zajmuje pc ?workman|take up|do you take|does pc ?workman take|zajmuja (twoje )?dane)|(how big|jak duz\w*) (are you|is pc ?workman|jestes|sa twoje dane|is your data)"),
    ("uninstall", r"(jak|how (do i|to|can i)) .{0,6}(odinstalowac|usunac|uninstall|remove|delete|pozbyc sie) .{0,6}(cie|ciebie|you|pc ?workman|ten program|this (app|program)|hck ?gpt)\b"),
    ("languages", r"(jakie|what|which|w jakich|ile) (jezyk\w*|languages?) .{0,10}(mowisz|znasz|rozumiesz|speak|know|understand|do you)|(mowisz|do you speak|can you speak|rozumiesz|do you understand) .{0,6}(po |in )?(niemiecku|ukrainsku|hiszpansku|francusku|rosyjsku|german|ukrainian|spanish|french|russian|deutsch|chinese|chinsku)"),
    ("fav_game", r"(twoja|your|ur) (ulubion\w*|favou?rite) (gra|game\w*)|^(w co|what) (lubisz|do you like to|do you) (grac|play)( .{0,10})?$|^(grasz|do you play) (w gry|w cos|games|anything|video games)"),
    ("streaming_ok", r"(stream\w*|transmisj\w*|nadawa\w*) .{0,24}(" + _PC + r"|karta|karcie|card|gpu|obs)|(" + _PC + r"|karta|card|gpu) .{0,24}(do |for |na )(stream\w*|transmisj\w*)|(can i|czy moge|da sie|mozna) .{0,6}(stream\w*|streamowac|nadawac)"),
    ("vpn_advice", r"\bvpn\w*\b"),
    ("curiosity", r"(zdradz|powiedz|tell)( mi| me)? (jakis |jakas |a )?(sekret\w*|tajemnic\w*|secret)( .{0,24})?$"),
    # ── what nobody can know from inside a PC ────────────────────────────────
    ("browsing_history", r"(jakie|ktore|which|what) (strony|witryny|websites?|sites|pages) .{0,24}(odwiedzal\w*|ogladal\w*|visit\w*|went to|browse\w*|przegladal\w*)|(historia|history) (przegladani\w*|przegladarki|browsing|of (my )?brows\w*|internetu)|(what|co) .{0,10}(did i (google|search for|watch online)|wyszukiwalem|googlowalem)"),
    ("pc_lifespan", r"(kiedy|when|jak szybko|how soon) .{0,14}(" + _PC + r"|karta|card|gpu|cpu|procesor\w*) .{0,14}(sie )?(zepsuje|padnie|umrze|nie wytrzyma|break\w*|die\w*|fail\w*|stop working)|how long (will|does|until) .{0,10}" + _PC + r" (last|live|break|die)|(ile|jak dlugo) .{0,10}" + _PC + r" .{0,10}(wytrzyma|pozyje|posluzy|pociagnie)( jeszcze)?"),
    # B8 (2.1.0): Device Manager's codes in plain words
    ("device_status", r"\b(kod|code|blad|error)( bledu| error)? (43|28|10|22|31|39|45|52)\b|(menedzer\w* urzadzen\w*|device manager) .{0,30}(zolt\w*|yellow|wykrzyknik\w*|exclamation|trojkat\w*|triangle|blad\w*|error\w*|problem\w*)|(zolt\w* (trojkat\w*|wykrzyknik\w*)|yellow (triangle|exclamation))|(czy )?(wszystkie )?(urzadzeni\w*|devices?) .{0,20}(dziala\w*|nie dziala\w*|work(s|ing)?|broken|ok\b|maja (blad|problem)\w*|have (errors?|problems?))|(ktore|jakie|which|any) (urzadzeni\w*|devices?) .{0,12}(nie dziala\w*|(do|does) ?n[o ]?t work|broken|maja (blad|problem)\w*|ha(ve|s) (errors?|problems?))"),
    ("warranty", r"^(?!.*(void|unieważ|uniewaz|traci|stracic|stracę|strace|overclock|undervolt|podkrec|bios)).*\b(gwarancj\w*|warrant(y|ies)|rekojmi\w*)\b"),
)]


# Answers that replace a wrong one ("is 100% cpu bad" showed the processor's
# specs, "what websites did i visit" the website card): checked early. The
# rest only fill gaps, after every older rule, so a question that already had
# its answer keeps it.
EARLY = frozenset({"update_shutdown", "power_cut_sleep", "full_load_ok", "usage_hours", "pc_one_line",
                   "streaming_ok", "curiosity", "browsing_history", "total_hours",
                   "watching_since"})


def route(text: str, early: Optional[bool] = None) -> Optional[str]:
    """early=True: only the EARLY rules; False: only the others; None: all."""
    t = (text or "").strip()
    for intent, rx in RULES:
        if early is not None and (intent in EARLY) != early:
            continue
        if rx.search(t):
            return intent
    return None


INTENTS = tuple(dict.fromkeys(i for i, _ in RULES))
