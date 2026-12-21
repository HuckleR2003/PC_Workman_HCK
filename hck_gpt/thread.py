"""hck_gpt/thread.py - following a topic over several short messages (2.0.0, 2026-12-19).

People ask one full question and then talk in scraps: "a discord?", "a wczoraj?",
"czemu?", "na pewno?", "tak". Read alone, a scrap means nothing. This module
remembers the last real question and its answer, and turns a scrap into the full
question it stands for; the normal engine then answers that question.

    before(msg, lang)            -> None | ("ask", question) | ("intent", intent, text) | ("say", lines)
    after(q, intent, lines, ok)  -> remembers one answered turn
    next_questions(lang)         -> up to 2 questions that follow the topic (chat buttons)

A message that is a question of its own is never touched: every pattern here
is the whole message (^...$) or needs a family of the previous answer.
No Tk, no disk, no network.
"""
from __future__ import annotations

import re
import time
import unicodedata

KEEP_S = 1200            # a topic older than 20 minutes is not a topic any more

# the page a topic lives on: "pokaż" when the answer had no link of its own
PAGE = {"temp": "DeepMonitor", "proc": "Process Center", "hog": "Process Center", "slow": "Optimization", "speed": "Optimization",
        "games": "Learning Center", "lag": "Learning Center", "history": "DeepMonitor", "changes": "Changes",
        "upgrade": "Upgrade Readiness", "compat": "Upgrade Readiness", "hw": "Components", "startup": "Startup Manager",
        "disk": "Cleanup", "virus": "Windows Security", "xmp": "XMP guide", "lhm": "LibreHardwareMonitor", "crash": "Health Report",
        "status": "Health Report", "noise": "Fan Control", "update": "Driver Center", "bench": "Benchmark"}

_FAMILY = {
    "temp": "temperature gpu_temp_why part_temp temp_normal gaming_temps hottest_component temp_drift "
            "thermal_history cooling_advice thermal_prediction temp_comparison cpu_temp gpu_temp",
    "proc": "process_usage process_kill process_identity process_deep_dive process_info browser_heavy",
    "hog": "top_resource_hog processes closable_apps unnecessary_programs background_load ram_why_high "
           "background_overview process_anomaly usage_top swap_analysis ram_flush",
    "slow": "why_slow performance symptom_freeze slower_lately slowdown_cause continue_diagnosis "
            "predict_slowdown vague_problem cpu_100_idle still_lagging program_slow",
    "speed": "speed_up_pc optimization optimize_guide suggest_actions tuneup_guide turbo_boost",
    "games": "history_games gaming_vs_work_time game_hardware_stress games_held_back game_verdict game_suggest",
    "gamerun": "game_can_run game_at_quality",
    "lag": "game_lag fps_degradation shader_stutter fps_up screen_tearing game_followup",
    "history": "history_window sensor_history history_today history_peak history_sleep history_compare_days",
    "changes": "pc_changes recent_changes",
    "upgrade": "upgrade_advice bottleneck upgrade_feasibility upgrade_plan part_verdict ram_enough pc_age "
               "new_pc_advice board_cpu_upgrade ram_max",
    "compat": "upgrade_compat ram_compat part_compare psu_size",
    "hw": "hw_cpu hw_gpu hw_ram hw_motherboard hw_all cpu_cores vram_check",
    "startup": "startup_check startup_cleanup startup_disable_ask startup_slowdown startup_safety startup_entry_ask",
    "disk": "free_space disk_usage_why hw_storage disk_100 disk_health ssd_health disk_speed disk_speed_check",
    "virus": "virus_check impostor_check virus_capability defender_enough defender_scan windows_security system_risk",
    "xmp": "xmp_check ram_speed",
    "lhm": "lhm_status lhm_help voltage_check fan_speed sensor_driver",
    "crash": "restart_check stability_check",
    "status": "pc_status health_check pc_checkup usage_vs_normal",
    "noise": "symptom_noisy fan_noise_history fan_consult fan_can_set fan_quiet dust_cleaning",
    "update": "windows_update_state restart_needed driver_status driver_update_where gpu_driver version_check",
    "net": "network_check network_usage network_slow",
    "bench": "bench_result stress_where",
}
FAMILY = {i: fam for fam, names in _FAMILY.items() for i in names.split()}

# An answer of these kinds does not open a topic: "dzięki" keeps the old one.
_NO_TOPIC = frozenset((
    "greeting small_talk thanks reaction compliment negative_feedback enough ask_less help joke curiosity bored "
    "chance likes_you fun_roast explain_previous_advice explain_confidence how_to will_it_help about_assistant "
    "presence meta_feedback clarify_alternatives unknown explain_proactive app_capabilities").split())

# what people usually ask next, per topic: the chat buttons and "coś jeszcze?"
NEXT = {
    "temp": (("Jak obniżyć temperaturę?", "How do I lower the temperature?"),
             ("Jakie temperatury mam w grach?", "What are my temperatures in games?"),
             ("Jaka była temperatura karty wczoraj?", "What was my GPU temperature yesterday?")),
    "proc": (("Co zjada najwięcej RAM-u?", "What uses the most RAM?"),
             ("Co mogę zamknąć?", "What can I close?"),
             ("Co startuje z Windows?", "What starts with Windows?")),
    "hog": (("Co mogę zamknąć?", "What can I close?"),
            ("Czy mam dość RAM-u?", "Do I have enough RAM?"),
            ("Co startuje z Windows?", "What starts with Windows?")),
    "slow": (("Jak przyspieszyć komputer?", "How do I speed up my PC?"),
             ("Co zjada najwięcej RAM-u?", "What uses the most RAM?"),
             ("Co się zmieniło od wczoraj?", "What changed since yesterday?")),
    "speed": (("Co mogę wyłączyć z autostartu?", "What can I turn off in startup?"),
              ("Co ulepszyć najpierw?", "What should I upgrade first?"),
              ("Co mogę usunąć z dysku?", "What can I delete from the disk?")),
    "games": (("Co ogranicza moje gry?", "What holds back my games?"),
              ("Jakie temperatury mam w grach?", "What are my temperatures in games?"),
              ("W co by tu zagrać?", "What should I play?")),
    "gamerun": (("Co ulepszyć najpierw?", "What should I upgrade first?"),
                ("Co ogranicza moje gry?", "What holds back my games?"),
                ("Jak zwiększyć FPS?", "How do I get more FPS?")),
    "lag": (("Jak zwiększyć FPS?", "How do I get more FPS?"),
            ("Co mogę zamknąć?", "What can I close?"),
            ("Co ogranicza moje gry?", "What holds back my games?")),
    "history": (("Co się zmieniło od wczoraj?", "What changed since yesterday?"),
                ("W co grałem w tym tygodniu?", "What did I play this week?"),
                ("Co zjada najwięcej RAM-u?", "What uses the most RAM?")),
    "changes": (("Co robił komputer wczoraj?", "What did my PC do yesterday?"),
                ("Czy komputer jest sprawny?", "Is my PC healthy?"),
                ("Co startuje z Windows?", "What starts with Windows?")),
    "upgrade": (("Czy mogę dołożyć RAM?", "Can I add RAM?"),
                ("Co ogranicza moje gry?", "What holds back my games?"),
                ("Ile RAM-u mogę mieć maksymalnie?", "How much RAM can I have at most?")),
    "compat": (("Co ulepszyć najpierw?", "What should I upgrade first?"),
               ("Jaki zasilacz potrzebuję?", "What power supply do I need?"),
               ("Czy mogę dołożyć RAM?", "Can I add RAM?")),
    "hw": (("Co ulepszyć najpierw?", "What should I upgrade first?"),
           ("Czy mam wąskie gardło?", "Do I have a bottleneck?"),
           ("Pokaż specyfikację komputera", "What are my PC specs?")),
    "startup": (("Co mogę wyłączyć z autostartu?", "What can I turn off in startup?"),
                ("Co mogę zamknąć?", "What can I close?"),
                ("Jak przyspieszyć komputer?", "How do I speed up my PC?")),
    "disk": (("Co mogę usunąć z dysku?", "What can I delete from the disk?"),
             ("Co mogę odinstalować?", "What can I uninstall?"),
             ("Czy mój SSD jest zdrowy?", "Is my SSD healthy?")),
    "virus": (("Jak zrobić pełny skan?", "How do I run a full scan?"),
              ("Czy jakiś proces udaje Windows?", "Is any process pretending to be Windows?"),
              ("Co startuje z Windows?", "What starts with Windows?")),
    "xmp": (("Jak włączyć XMP?", "How do I turn on XMP?"),
            ("Czy mogę dołożyć RAM?", "Can I add RAM?"),
            ("Co ulepszyć najpierw?", "What should I upgrade first?")),
    "lhm": (("Jakie mam temperatury?", "What are my temperatures?"),
            ("Jak wyciszyć wentylatory?", "How do I make my fans quieter?"),
            ("Czy komputer jest sprawny?", "Is my PC healthy?")),
    "crash": (("Czy komputer jest stabilny?", "Is my PC stable?"),
              ("Jakie mam temperatury?", "What are my temperatures?"),
              ("Czy mam aktualne sterowniki?", "Are my drivers up to date?")),
    "status": (("Co się zmieniło od wczoraj?", "What changed since yesterday?"),
               ("Jak przyspieszyć komputer?", "How do I speed up my PC?"),
               ("Co ulepszyć najpierw?", "What should I upgrade first?")),
    "noise": (("Jak obniżyć temperaturę?", "How do I lower the temperature?"),
              ("Co zjada najwięcej procesora?", "What uses the most CPU?"),
              ("Jakie mam temperatury?", "What are my temperatures?")),
    "update": (("Czy mam aktualne sterowniki?", "Are my drivers up to date?"),
               ("Czy muszę zrestartować komputer?", "Do I need to restart my PC?"),
               ("Czy komputer jest sprawny?", "Is my PC healthy?")),
    "net": (("Co zużywa internet?", "What is using my internet?"),
            ("Czy komputer jest sprawny?", "Is my PC healthy?")),
    "bench": (("Co ulepszyć najpierw?", "What should I upgrade first?"),
              ("Jakie mam temperatury?", "What are my temperatures?")),
}

# "i co z tym zrobić?"
FIX = {
    "temp": ("jak obniżyć temperaturę?", "how do i lower the temperature?"),
    "hog": ("co mogę zamknąć?", "what can i close?"),
    "slow": ("jak przyspieszyć komputer?", "how to speed up my pc?"),
    "speed": ("zoptymalizuj komputer", "optimize my pc"),
    "games": ("jak zwiększyć fps?", "how do i get more fps?"),
    "gamerun": ("co ulepszyć najpierw?", "what should i upgrade first?"),
    "lag": ("jak zwiększyć fps?", "how do i get more fps?"),
    "upgrade": ("co ulepszyć najpierw?", "what should i upgrade first?"),
    "startup": ("co mogę wyłączyć z autostartu?", "what can i turn off in startup?"),
    "disk": ("co mogę usunąć z dysku?", "what can i delete from the disk?"),
    "virus": ("jak zrobić pełny skan?", "how do i run a full scan?"),
    "xmp": ("jak włączyć xmp?", "how do i turn on xmp?"),
    "noise": ("jak wyciszyć wentylatory?", "how do i make my fans quieter?"),
    "lhm": ("jak zainstalować librehardwaremonitor?", "how do i install librehardwaremonitor?"),
    "crash": ("czy komputer jest stabilny?", "is my pc stable?"),
    "status": ("jak przyspieszyć komputer?", "how to speed up my pc?"),
    "changes": ("czy komputer jest sprawny?", "is my pc healthy?"),
}

# "co to znaczy?", "po ludzku": one or two plain sentences per topic
PLAIN = {
    "bottleneck": ("Wąskie gardło to część, na którą reszta czeka. Wymiana innej nic wtedy nie da, bo dalej czekasz na tę jedną.",
                   "A bottleneck is the part the others wait for. Replacing another one changes nothing, because you still wait for this one."),
    "upgrade": ("Szukam części, która najczęściej pracuje na granicy. To od niej zależy, co poczujesz po wymianie.",
                "I look for the part that most often works at its limit. That one decides what you would feel after an upgrade."),
    "temp": ("Każda część ma zakres, w którym czuje się dobrze. W grze ma prawo być ciepła; źle jest dopiero, gdy zwalnia, żeby się chronić.",
             "Every part has a range where it is fine. In a game it may be warm; it is bad only when it slows down to protect itself."),
    "hog": ("RAM to biurko, na którym leżą otwarte programy. Gdy brakuje miejsca, Windows odkłada rzeczy na dysk i wszystko zwalnia.",
            "RAM is the desk your open programs lie on. When it is full, Windows puts things on the disk and everything slows down."),
    "xmp": ("Pamięć kupiona jako szybka startuje wolno, dopóki nie włączysz w BIOS-ie jej profilu. To jedno ustawienie, za darmo.",
            "Memory sold as fast starts slow until you turn on its profile in the BIOS. One setting, free of charge."),
    "slow": ("Patrzę, co w tej chwili jest najbardziej zajęte: procesor, pamięć czy dysk. To, co zajęte, trzyma resztę.",
             "I look at what is busiest right now: CPU, memory or disk. Whatever is busy holds the rest back."),
    "proc": ("Proces to po prostu działający program albo jego część. Jeden program potrafi mieć ich kilkanaście i to jest normalne.",
             "A process is simply a running program or a part of it. One program can have a dozen of them and that is normal."),
    "startup": ("Autostart to programy, które same włączają się z Windows. Wyłączenie niczego nie odinstalowuje: dalej uruchomisz je sam.",
                "Startup is the list of programs that start with Windows by themselves. Turning one off uninstalls nothing: you can still open it."),
    "disk": ("Windows potrzebuje wolnego miejsca na aktualizacje i pliki robocze. Poniżej około 10% wolnego zaczyna zwalniać.",
             "Windows needs free space for updates and working files. Below about 10% free it starts to slow down."),
    "gamerun": ("Porównuję Twoje części z wymaganiami podanymi przez twórców. Poniżej minimum gra może ruszyć, ale będzie się męczyć.",
                "I compare your parts with the requirements the makers publish. Below the minimum a game may start, but it will struggle."),
    "compat": ("Sprawdzam, czy część fizycznie i elektrycznie pasuje do Twojej płyty, i ile zyskasz względem obecnej.",
               "I check whether the part physically and electrically fits your board, and how much you gain over the current one."),
    "crash": ("Windows zapisuje każde wyłączenie w dzienniku. Nagłe znaczy: prąd zniknął albo system się zawiesił, bez normalnego zamknięcia.",
              "Windows writes every shutdown in its log. A sudden one means the power went or the system hung, with no normal shutdown."),
    "virus": ("Sprawdzam, czy działające programy mają podpis autora i leżą tam, gdzie powinny. Podejrzany jest ten, który udaje kogoś innego.",
              "I check that running programs are signed and sit where they should. The suspicious one is the one pretending to be another."),
    "lhm": ("Windows nie podaje temperatury procesora ani obrotów. Potrzebny jest mały darmowy program, który czyta czujniki na płycie.",
            "Windows does not report CPU temperature or fan speeds. A small free program that reads the board's sensors is needed."),
    "lag": ("FPS to liczba obrazów na sekundę. Przycięcie to jeden obraz, na który czekasz dłużej niż na pozostałe.",
            "FPS is the number of pictures per second. A stutter is one picture you wait for longer than for the others."),
    "bench": ("Punkty to porównanie Twoich części z typowymi. Najwięcej mówi powtórka: ten sam test po zmianie pokazuje różnicę.",
              "The score compares your parts with typical ones. A repeat tells the most: the same test after a change shows the difference."),
    "changes": ("Porównuję ostatnią dobę z tym, co na tym komputerze jest zwykłe. Pokazuję tylko prawdziwe różnice.",
                "I compare the last day with what is usual on this PC. I show only real differences."),
}

_LINK_RE = re.compile(r"\[->\s*[^\]]+\]")
_QUOTE_RE = re.compile(
    r"(?:zapytaj(?: mnie)?|napisz|wpisz|sprawdź też|sprawdź|ask(?: me)?|type|say|try)[:\s]*(?:np\.|e\.g\.|też|also)?[:\s]*"
    r"[„'\"“]([^„”'\"“]{4,60})[”'\"“]", re.I)
_TIMEWORD_RE = re.compile(
    r"\b(wczoraj\w*|przedwczoraj|dzis\w*|(w )?(poniedzialek|wtorek|srode|czwartek|piatek|sobote|niedziele)|"
    r"(w )?(zeszl\w*|poprzedni\w*|ubiegl\w*|tym|ostatni\w*) (tydz\w*|tygodni\w*|miesiac\w*|noc\w*|godzin\w*)|od (tygodnia|wczoraj)|"
    r"\d+ dni temu|dwa dni temu|w nocy|yesterday|today|last (week|night|hour|month)|this week|"
    r"(on )?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)|since last week|(two|2|three|3) days ago|the day before yesterday)\b")
_LEAD = r"^(?:(?:a|i|no|no a|ok|okej|dobra|and|so|ok and) )?(?:co z |jak z |dla |what about |how about |na |w |po |with |in |on |for |the |my |moj\w* )?(?:the |my |moj\w* )?"
_PART_RE = re.compile(r"\b((rtx|gtx|rx|ryzen|core)? ?(i[3579])?[ -]?(\d{3,5})(x3d|xtx|xt|ti super|ti|super|kf|ks|[kfxgs])?)\b")

_COMP = {"cpu": ("procesora", "CPU"), "gpu": ("karty", "GPU")}
_COMP_ACC = {"cpu": ("procesor", "CPU"), "gpu": ("kartę graficzną", "graphics card")}

_YES = re.compile(r"^(tak|ta|tak tak|no tak|jasne|pewnie|ok|okej|okay|no dawaj|dawaj|dobra|dobra dawaj|poprosze|tak poprosze|chetnie|zrob to|"
                  r"zaczynaj|zaczynajmy|zaczynamy|start|go|yes|yep|yeah|yup|sure|ok do it|do it|go ahead|yes please|please do|lets go|let s go)$")
_STRONG_YES = re.compile(r"^(ok|okej|okay|dobra)$")      # "ok" alone often means "I see"
_MORE = re.compile(r"^(a |i )?(cos|co) jeszcze$|^(anything|what) else$|^(a )?co dalej$|^(i )?to wszystko$|^is that (all|it)$|^co poza tym$|^(a |i )?(co )?potem$|^and then( what)?$|^what next$|^jeszcze cos$")
_WHY = re.compile(r"^(a |no |ale |but )?(czemu|dlaczego|why|how come|skad to|z czego to wynika|what causes (it|that|this)|po co)"
                  r"( to| tak| akurat to| tylko tyle| az tyle| tyle| that| so much| so| is that)?$")
_SURE = re.compile(r"^(a |no )?(na pewno|napewno|serio|naprawde|jestes pew\w*|czy to pewne|to pewne|are you sure|really|for real|is that (true|certain)|you sure|czyzby)$")
_HOWKNOW = re.compile(r"^(a )?(skad (to )?(ty )?(wiesz|masz)|jak (to )?(sprawdz\w*|policz\w*|zmierz\w*|ustal\w*)|na jakiej podstawie|"
                      r"how do you know( that)?|how did you (check|measure|calculate|work out)( (that|this|it))?|based on what|where is that from)$")
_MEAN = re.compile(r"^(a |no |i |ale )?(co to (znaczy|oznacza|w ogole znaczy)|co to wlasciwie znaczy|czyli( co)?|po ludzku|prosciej|wytlumacz( mi)?( to)?( prosciej| po ludzku)?|"
                   r"nie rozumiem( tego)?|w skrocie|what does (that|this|it) mean|meaning|in plain (words|english)|simpler|explain( it| that| this)?( simply)?|i don ?t (get|understand)( it| that)?|tl ?dr)$")
_FIXQ = re.compile(r"^(a |i |no |no i |wiec |so |ok |and )*(co (mam |moge |powinienem |powinnam |mozna )?(z tym |teraz )?(z tym )?(zrobic|robic|poradzic)( z tym| teraz)?|co teraz|"
                   r"jak (to|temu|ja|go|je) (naprawic|poprawic|zmienic|zwiekszyc|zmniejszyc|obnizyc|zaradzic|przyspieszyc|rozwiazac|wyleczyc)|jak temu zaradzic|da sie (to|cos z tym) (naprawic|zrobic|poprawic)|"
                   r"napraw to|pomoz( mi)?( z tym)?|what (should|can|do) i do( about (it|that|this))?|what now|how (do|can) i (fix|improve|change|solve|lower|increase) (it|that|this)|"
                   r"fix (it|that)|help me( with (it|that|this))?|can (it|that|this) be fixed)$")
_WHERE = re.compile(r"^(a |i |no )?(gdzie( to| go| ja)?( jest| znajde| znalezc| sprawdzic| to jest)?|gdzie (mam )?kliknac|where( is (it|that|this)| do i (find|click)( it| that)?)?)$")
_SHOW = re.compile(r"^(a |no |to )?(pokaz( mi)?( to)?|otworz( to)?|przejdz( tam)?|zabierz mnie tam|show( me)?( it| that)?|open( it| that)?|take me there|go there)$")
_HOW = re.compile(r"^(a |i |no |ok |and )*(jak( to)?( zrobic| wlaczyc| wylaczyc| ustawic)?|a jak|how( do i)?( do| turn)?( it| that| this)?( on| off)?|how to)$")
_PRICE = re.compile(r"^(a |i )?(ile (to |taka |taki )?(bedzie )?(kosztuj\w*|kosztowac)|za ile|jaka cena|cena|drogie( to)?|czy to drogie|how much (is|does|would) (it|that|this)( cost)?|"
                    r"price|is (it|that) expensive)$")
_BAD = re.compile(r"^(a |i )?(czy )?(to )?(jest )?(duzo|malo|dobrze|zle|normalne|w porzadku|w normie|ok|groznie|grozne|niebezpieczne|za duzo|za malo|dobry wynik|zly wynik|dobra|dobry)$|"
                  r"^(a )?is (that|this|it) (bad|good|ok|okay|normal|a lot|too (much|high|low|hot)|fine|dangerous)$")
_BADCUE = re.compile(r"\b(to|is|czy)\b")
_MINE = re.compile(r"^(a |i )?(u mnie|jak u mnie|co u mnie|moj\w*|ja (to )?mam|(czy )?(ja )?(to )?mam( to)?( wlaczone| u siebie)?|mam to( juz)?( wlaczone)?|(czy )?moj\w* (karta|procesor|komputer|plyta)( to)? (ma|obsluguje|wspiera|to ma)|"
                   r"and (mine|me|here)|do i have (it|that)( on| enabled)?|is (it|that) on( here| for me)?|mine|does (mine|my (card|gpu|cpu|pc)) (have|support) (it|that|this))$")
_WORTH = re.compile(r"^(a |i )?(czy )?(to )?(warto|oplaca sie|ma( to)? sens|is it worth it|worth it|should i)$|^(a )?is (that|it) worth it$")
_BETTER = re.compile(r"^(a )?(co|ktor\w*|ktora z nich|ktory z nich)( jest)? (lepsz\w*|szybsz\w*|wybrac|brac)$|^(so )?which( one)?( is)? (better|faster|should i (get|buy|pick))$")
_DONE = re.compile(r"^(juz )?(zrobione|zrobilem|zrobilam|gotowe|done|did it|i did it|finished)( to)?( juz)?$")
_HELPED = re.compile(r"^(i co |i |a )?(czy )?(to )?(pomoglo|lepiej( teraz)?|jest lepiej|teraz lepiej|cos dalo|dalo cos|did (it|that) help|better( now)?|is it better( now)?|any better)$")
_SEES = re.compile(r"^(a |i )?(czy )?(juz )?((go|to|ty go) )?(widzisz( go| to)?( juz)?|wykryl\w*( go| to)?|dziala( juz)?|polaczyl\w*( sie)?|do you see (it|that)( now)?|is it (working|connected)|can you see it|see it)$")
_CLOSE = re.compile(r"^(a |i )?(czy )?(mog\w*|mozna|da sie|can i|could i)?( ja| go| to| je)?( bezpiecznie| safely)? ?(zamkn\w*|wylacz\w*|ubi\w*|zabi\w*|usun\w*|close|kill|stop|turn off|remove)( it| go| to| ja| je)?( off)?$")
_SAFE = re.compile(r"^(a |i )?(czy )?(to |on |ona |is (it|this|that) |this )?(jest )?(bezpieczn\w*|groźn\w*|wirus\w*|safe|a virus|dangerous|malware)$")
_WHATIS = re.compile(r"^(a |i )?(co (to|on|ona)( jest| robi| za (program|proces|aplikacja))*|po co (to|on|ona)( jest| dziala)?|do czego (to|on)( jest| sluzy)?|co (on|ona|to) robi|"
                     r"what (is|does) (it|that|this)( do)?|whats (it|that)|what is it for|what is this (program|process)|is (this|that) (program|process) safe)$")
_WHICHOFF = re.compile(r"^(a |to )?(ktor\w*|co) (z nich )?(mog\w* )?(wylaczyc|usunac|zamknac)$|^which( one)?s?( can i| should i)? (turn off|disable|close|remove)$")
_RES = re.compile(r"^(a |and )?(w |na |in |on |at |what about )?(1080p|1440p|2k|4k|2160p|full hd|fullhd|qhd|ultra|wysokich|srednich|niskich|high|medium|low|najwyzszych|max|maksa)( ustawieniach| settings| detalach)?$")
_PSU = re.compile(r"^(a |czy )*(moj )?zasilacz\w*( moj)?( wystarczy| da rade| starczy| uciagnie)?$|^(and |will |is )*(my |the )?(psu|power supply)( be)?( enough| ok| handle it)?$")
_HEATS = re.compile(r"^(a )?(to )?(ktor\w*|which( one)?)( gra| z nich| game)? (najbardziej |najmocniej |runs |is )?(grzeje|obciaza|meczy|the hottest|hottest|heats)( najbardziej| najmocniej)?( the most)?$")

_BROWSERS = {"chrome.exe", "opera.exe", "msedge.exe", "firefox.exe", "brave.exe", "vivaldi.exe", "opera_gx.exe"}


def fold(text: str) -> str:
    t = "".join(c for c in unicodedata.normalize("NFD", (text or "").lower())
                if unicodedata.category(c) != "Mn").replace("ł", "l")
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s.:%]", " ", t)).strip(" .:")


def family(intent: str) -> str:
    return FAMILY.get(intent or "", "")


def _quiz_waits() -> bool:
    """A riddle asked a moment ago: "b" is its answer, not half a sentence."""
    from hck_gpt import talk
    return talk.quiz_open()


class Thread:
    """One conversation's topic."""

    def __init__(self) -> None:
        self.q = self.intent = ""
        self.lines: list = []
        self.ts = 0.0
        self.component = self.process = self.game = ""
        self.parts: list = []
        self.asked: list = []                # folded questions of this chat, newest last
        self.live: dict = {}                 # CPU / RAM when the topic opened
        self.guess = ""                      # a question offered by "did you mean"
        self.spoken = False                  # the last answer was a follow-up's own

    # ── what happened ───────────────────────────────────────────────────────
    def after(self, q: str, intent: str, lines: list, ok: bool = True) -> None:
        self.asked = (self.asked + [fold(q)])[-30:]
        if not ok:
            return
        self.guess = ""
        self.spoken = False
        if intent == "enough":
            self.q = self.intent = ""
            self.lines = []
            return
        if intent in _NO_TOPIC or not intent:
            return
        was = family(self.intent)
        self.q, self.intent, self.ts = q, intent, time.time()
        self.lines = [str(x) for x in lines or []]
        now = family(intent)
        if now != was:
            self.live = _live() if now in ("slow", "hog", "speed", "proc", "lag") else {}
        t = fold(q)
        comp = "gpu" if re.search(r"\b(gpu|kart\w*|grafik\w*|graphics|card)\b", t) else \
               "cpu" if re.search(r"\b(cpu|proc\w*|processor)\b", t) and "proces " not in t + " " and "process" not in t else ""
        if comp:
            self.component = comp
        elif now != was:
            self.component = ""
        prog = _program(q)
        if prog:
            self.process = prog
        elif now == "hog":
            self.process = self._top_program()
        elif now not in ("proc", "startup", "slow"):
            self.process = ""
        if now == "gamerun":
            g = _game(q)
            self.game = g or self.game
        parts = [m.group(1).strip() for m in _PART_RE.finditer(t)
                 if (m.group(2) or m.group(3) or m.group(5)) and not re.fullmatch(r"\d{3,5}[kg]?", m.group(1).strip())]
        if parts and now == "compat":
            self.parts = ([p for p in self.parts if p not in parts] + parts)[-2:]

    def fresh(self) -> bool:
        return bool(self.intent) and time.time() - self.ts < KEEP_S

    # ── what a scrap means ──────────────────────────────────────────────────
    def before(self, msg: str, lang: str = "pl"):
        t = fold(msg)
        if not t or len(t.split()) > 8:
            return None
        L = (lambda pl, en: en) if lang == "en" else (lambda pl, en: pl)
        if len(t) == 1 and not t.isdigit() and t not in "xk" and not (t in "abc" and _quiz_waits()):
            return "say", [L("hck_GPT: Poszła jedna litera, chyba za szybko. Dokończ pytanie, czekam.",
                             "hck_GPT: One letter went out, probably too early. Finish the question, I am waiting.")]
        if lang == "en" and t in ("no",):
            return None
        if self.guess and _YES.match(t):
            q, self.guess = self.guess, ""
            return "ask", q
        if not self.fresh():
            return None
        fam = family(self.intent)
        pointed = _pointed_at(self.ts)       # a program clicked since the answer
        if pointed:
            self.process = pointed
        say = lambda *rows: ("say", [f"hck_GPT: {rows[0]}", *[f"  {r}" for r in rows[1:]]])  # noqa: E731
        ask = lambda pl, en: ("ask", L(pl, en))  # noqa: E731

        if fam == "lhm" and _SEES.match(t):
            return "intent", "lhm_status", msg
        if _YES.match(t) and not _STRONG_YES.match(t):
            q = self._suggested()
            if q:
                return "ask", q
            if not self.spoken and any(x.rstrip().endswith("?") for x in self.lines[-3:]):
                return None                  # the engine asked something itself
        if _MORE.match(t) or (_YES.match(t) and not _STRONG_YES.match(t)):
            rest = [q for q in self._all_next(lang) if fold(q) not in self.asked][:3]
            if not rest:
                return say(L("W tym temacie powiedziałem, co wiem. Zapytaj o inną część komputera.",
                             "That is all I know on this topic. Ask about another part of the PC."))
            return say(L("W tym temacie mogę jeszcze odpowiedzieć na:", "On this topic I can also answer:"),
                       *[f"· {q}" for q in rest])
        if _SURE.match(t):
            return "say", self._how_sure(lang)
        if _HOWKNOW.match(t) or _WHY.match(t):
            if _WHY.match(t):
                if fam == "hog" and self.intent != "ram_why_high":
                    return ask("dlaczego RAM jest tak wysoki?", "why is my ram so high?")
                if fam == "proc" and self.process in _BROWSERS:
                    return "intent", "browser_heavy", msg
                if fam == "temp" and self.component == "gpu" and self.intent != "gpu_temp_why":
                    return "intent", "gpu_temp_why", self.q
            return "intent", "explain_previous_advice", msg
        if _MEAN.match(t):
            plain = PLAIN.get(self.intent) or PLAIN.get(fam)
            return say(L("Prościej: ", "In plain words: ") + L(*plain)) if plain else None
        if _FIXQ.match(t):
            if fam == "proc" and self.process:
                return ask(f"czy mogę zamknąć {self.process}?", f"can i close {self.process}?")
            return ask(*FIX[fam]) if fam in FIX else None
        if fam == "games" and _HEATS.match(t):
            return ask("która gra najbardziej grzeje?", "which game runs the hottest?")
        if (_DONE.match(t) or _HELPED.match(t)) and _has_advice():
            return "intent", "verify_after_action", msg
        if _DONE.match(t) or _HELPED.match(t):
            rows = self._then_and_now(lang)
            return ("say", rows) if rows else None
        if _WHERE.match(t) or _SHOW.match(t):
            links = self._links()
            if links:
                return say(L("Tutaj: ", "Here: ") + "  ".join(links[:2]))
            if fam in PAGE:
                return say(L("Tutaj: ", "Here: ") + f"[-> {PAGE[fam]}]")
            return None
        if _PRICE.match(t) and fam in ("upgrade", "compat", "hw", "xmp", "gamerun"):
            rows = [L("Cen nie znam: nie pytam sklepów ani internetu, a każda podana z pamięci byłaby nieaktualna.",
                      "I do not know prices: I ask no shop and no website, and any price from memory would be out of date.")]
            if fam == "xmp":
                rows = [L("Nic: XMP to ustawienie w BIOS-ie, pamięć już masz.", "Nothing: XMP is a BIOS setting, you already own the memory.")]
            else:
                rows.append(L("Wpisz w sklepie: ", "Search a shop for: ") + (", ".join(p.upper() for p in self.parts) or
                            L("dokładną nazwę części z mojej odpowiedzi.", "the exact part name from my answer.")))
                rows.append(L("Używana część z gwarancją sklepu zwykle jest sporo tańsza.", "A used part with a shop warranty is usually much cheaper."))
            return say(*rows)
        if _HOW.match(t) and (fam == "speed" or fam in ("slow", "hog")) and "wlacz" not in t:
            return ask("zoptymalizuj komputer", "optimize my pc")
        if _HOW.match(t) and fam in ("slow", "temp", "disk", "virus", "noise", "lag", "upgrade", "games") and "wlacz" not in t:
            return ask(*FIX[fam]) if fam in FIX and fold(FIX[fam][lang == "en"]) not in self.asked[-2:] else None
        if _BAD.match(t) and (_BADCUE.search(t) or len(t.split()) >= 2):
            return self._is_it_ok(fam, lang, L, say, ask)
        if _MINE.match(t):
            if fam == "temp":
                return ask("jaka temperatura karty?", "how hot is my gpu?")
            if fam == "xmp" or "xmp" in fold(self.q):
                return ask("czy xmp jest włączony?", "is xmp on?")
            if re.search(r"\b(dlss|fsr|xess|ray tracing|rtx)\b", fold(self.q)):
                return "intent", "card_supports", self.q
        if _WORTH.match(t):
            if fam == "xmp":
                return ask("czy warto włączyć xmp?", "is it worth turning on xmp?")
            if fam == "compat" and self.parts:
                return ask("co ulepszyć najpierw?", "what should i upgrade first?")
            if fam == "upgrade":
                return "intent", "explain_previous_advice", msg
        if _BETTER.match(t) and len(self.parts) == 2:
            a, b = self.parts
            return ask(f"{a} czy {b}?", f"{a} or {b}?")
        if fam == "startup" and _WHICHOFF.match(t):
            return ask(*FIX["startup"])
        if fam in ("proc", "hog", "startup", "slow") and self.process:
            p = self.process
            if _CLOSE.match(t) or (_CLOSE.match("czy moge " + t) and len(t.split()) <= 3):
                return ask(f"czy mogę zamknąć {p}?", f"can i close {p}?")
            if _SAFE.match(t) or _WHATIS.match(t):
                return ask(f"co to jest {p}?", f"what is {p}?")
        return self._another(t, msg, fam, lang, ask)

    # ── "a discord?", "a wczoraj?", "a 4060?": the same question, one thing changed
    def _another(self, t: str, msg: str, fam: str, lang: str, ask):
        body = re.sub(_LEAD, "", t).strip()
        words = len(body.split())
        lead = body != t or (msg or "").rstrip().endswith("?")
        if not lead or not body or words > 4:
            return None

        m = _TIMEWORD_RE.search(body)
        if m and len(re.sub(_TIMEWORD_RE, "", body).split()) == 0:
            return self._at_time(m.group(0), fam, lang, ask)

        if fam in ("compat", "upgrade"):
            if _PSU.match(t) and self.parts:
                return ask(f"jaki zasilacz do {self.parts[-1]}?", f"what power supply for {self.parts[-1]}?")
            p = _PART_RE.fullmatch(body)
            if p and not _TIMEWORD_RE.search(body) and fam == "compat":
                name = body
                if not (p.group(2) or p.group(3)) and self.parts:
                    brand = re.match(r"(rtx|gtx|rx|ryzen)", self.parts[-1])
                    name = f"{brand.group(1)} {body}" if brand else body
                return ask(f"czy {name} wejdzie na moją płytę?", f"will {name} fit my board?")
        if fam == "gamerun":
            if _RES.match(t) and self.game:
                return "intent", "game_at_quality", f"{self.game} {body}"
            g = _game(body)
            if g:
                return ask(f"czy pójdzie mi {g}?", f"can i run {g}?")
        if fam == "disk":
            d = re.fullmatch(r"(?:dysk\w* |drive |disk )?([c-z])(?: drive)?:?", body)
            if d:
                return ask(f"ile wolnego miejsca na dysku {d.group(1)}?", f"how much free space on drive {d.group(1)}?")

        comp = "gpu" if re.fullmatch(r"(gpu|kart\w*( graficzn\w*)?|grafik\w*|graphics( card)?|card)", body) else \
               "cpu" if re.fullmatch(r"(cpu|procesor\w*|procek|proca|processor)", body) else ""
        if comp and fam == "temp":
            return ask(f"jaka temperatura {_COMP[comp][0]}?", f"how hot is my {_COMP[comp][1]}?")
        if comp and fam in ("upgrade", "compat"):
            return ask(f"czy warto wymienić {_COMP_ACC[comp][0]}?", f"should i upgrade my {_COMP_ACC[comp][1]}?")
        if re.fullmatch(r"(ram\w*|pamiec\w*|memory)", body) and fam in ("upgrade", "compat"):
            return ask("czy warto dołożyć ramu?", "should i add more ram?")

        prog = _program(body, short=True)
        if prog and words <= 2 and fam not in ("temp", "hw", "upgrade", "compat", "history"):
            return self._same_about(prog, fam, ask)
        return None

    def _same_about(self, p: str, fam: str, ask):
        if fam == "startup":
            return ask(f"wyłącz {p[:-4]} z autostartu", f"disable {p[:-4]} from startup")
        if self.intent == "process_kill":
            return ask(f"czy mogę zamknąć {p}?", f"can i close {p}?")
        if self.intent in ("process_identity", "process_info", "process_deep_dive") or fam == "virus":
            return ask(f"co to jest {p}?", f"what is {p}?")
        return ask(f"ile ramu bierze {p}?", f"how much ram does {p} use?")

    def _at_time(self, when: str, fam: str, lang: str, ask):
        pl = when if when.startswith(("w ", "od ")) or not when.startswith(("zeszl", "poprzedn", "ubiegl", "ostatni", "tym")) else "w " + when
        if re.match(r"(poniedz|wtor|srod|czwart|piat|sobot|niedziel)", pl):
            pl = "w " + pl
        said = fold(self.q)
        if fam == "changes" or when.startswith(("od ", "since")):
            if "tygodni" in when or "week" in when:
                return ask("porównaj ten tydzień z poprzednim", "compare this week with last week")
            return ask("co się zmieniło od wczoraj?", "what changed since yesterday?")
        if fam == "games" or "gral" in said or "play" in said:
            return ask(f"w co grałem {pl}?", f"what did i play {when}?")
        if fam == "temp" or "temperatur" in said or "hot" in said.split():
            c = self.component or "gpu"
            return ask(f"jaka była temperatura {_COMP[c][0]} {pl}?", f"what was my {_COMP[c][1]} temperature {when}?")
        return ask(f"co robił komputer {pl}?", f"what did my pc do {when}?")

    def _is_it_ok(self, fam, lang, L, say, ask):
        if fam == "temp":
            return ask(f"jaka temperatura {_COMP[self.component or 'gpu'][0]}?", f"how hot is my {_COMP[self.component or 'gpu'][1]}?") \
                if not self._verdict() else say(self._verdict())
        if self._verdict():
            return say(self._verdict())
        if self.intent == "hw_ram" or fam == "hog":
            return ask("czy mam dość ramu?", "do i have enough ram?")
        if self.intent in ("hw_cpu", "hw_gpu"):
            return ask("czy mój procesor jest dobry?", "is my cpu still good?") if self.intent == "hw_cpu" else \
                ask("czy moja karta jest dobra?", "is my graphics card still good?")
        if fam == "disk":
            return say(L("Windows potrzebuje około 10% wolnego na dysku systemowym. Poniżej tego zaczyna zwalniać.",
                         "Windows needs about 10% free on the system drive. Below that it starts to slow down."))
        return None

    # ── small readers of the last answer ────────────────────────────────────
    def _verdict(self) -> str:
        for x in self.lines:
            s = x.replace("hck_GPT:", "").strip()
            if re.search(r"Werdykt|Verdict|w normie|w porządku|normalna temperatura|is normal|za dużo|too (hot|much|high)|"
                         r"Nie wystarcza|Wystarcza|Not enough|within (your|its) norm", s):
                return re.sub(r"^§\w+\s*", "", s)
        return ""

    def _links(self) -> list:
        out = []
        for x in self.lines:
            for k in _LINK_RE.findall(x):
                if k not in out and "Poradnik" not in k and "pcworkman" not in k.lower():
                    out.append(k)
        return out

    def said(self, lines: list) -> None:
        """A follow-up was answered here: "tak" now accepts what THAT answer
        offers, not the question before it."""
        rest, self.lines = self.lines, [str(x) for x in lines or []]
        self.guess = self._suggested()
        self.lines = rest if self.guess or self._links() == [] else rest + self.lines[-1:]
        self.spoken = True

    def _suggested(self) -> str:
        if self.spoken:
            return ""
        for x in self.lines:
            for q in _QUOTE_RE.findall(x):
                if fold(q) not in self.asked and fold(q) not in ("help", "pomoc", "tak", "yes"):
                    return q.strip()
        return ""

    def _all_next(self, lang: str) -> list:
        return [pair[lang == "en"] for pair in NEXT.get(family(self.intent), ())]

    def next_questions(self, lang: str = "pl") -> list:
        """Two questions that follow the topic and were not asked yet."""
        if not self.fresh():
            return []
        return [q for q in self._all_next(lang) if fold(q) not in self.asked and len(q) <= 38][:2]

    def _top_program(self) -> str:
        for x in self.lines:
            m = re.search(r"([\w.+-]{3,40})(?:\.exe)?\s+[\d.,]+\s?(MB|GB)\b", x.replace("hck_GPT:", ""))
            if m and not re.fullmatch(r"[\d.,]+|RAM|Model|GB|MB|zajęte|wolne|użyte", m.group(1), re.I):
                n = m.group(1).lower()
                return n if n.endswith(".exe") else n + ".exe"
        return ""

    def evidence(self, n: int = 3) -> list:
        """The lines of the last answer that hold a figure or a warning."""
        out = []
        for x in self.lines:
            s = re.sub(r"^§\w+\s*", "", x.replace("hck_GPT:", "").strip()).strip("·•▸ ")
            if "[->" in s or "{{" in s or "━" in s or len(s) < 8 or s.endswith(("?", ":")):
                continue
            if re.search(r"\d", s) or x.lstrip().startswith(("⚠", "§WARN")):
                out.append(s[:200])
        return out[:n]

    def _how_sure(self, lang: str) -> list:
        L = (lambda pl, en: en) if lang == "en" else (lambda pl, en: pl)
        fam = family(self.intent)
        if fam == "virus":
            return [L("hck_GPT: Na tyle, ile widać z zewnątrz. Sprawdziłem podpisy, nazwy i foldery działających programów.",
                      "hck_GPT: As far as it can be seen from outside. I checked signatures, names and folders of running programs."),
                    L("  To nie zastępuje antywirusa: ukryty plik, który nie działa, mi umknie.",
                      "  It does not replace an antivirus: a hidden file that is not running gets past me."),
                    L("  Pewność da pełne skanowanie Windows: zapytaj „jak zrobić pełny skan”.",
                      "  A full Windows scan gives certainty: ask \"how do I run a full scan\".")]
        if fam in ("slow", "upgrade", "gamerun", "lag", "compat", "noise", "speed"):
            rows = [L("hck_GPT: To ocena z pomiarów tego komputera, nie pewnik.", "hck_GPT: It is a judgement from this PC's readings, not a certainty.")]
            ev = self.evidence(2)
            if ev:
                rows.append(L("  Pewne są liczby: ", "  The figures are certain: ") + " | ".join(ev))
            rows.append(L("  Co z nich wynika, sprawdzisz zmianą jednej rzeczy naraz i porównaniem przed i po.",
                          "  What follows from them you can check by changing one thing at a time and comparing before and after."))
            return rows
        ev = self.evidence(2)
        rows = [L("hck_GPT: Tak, to odczyt z tego komputera, nie domysł.", "hck_GPT: Yes, it is a reading from this PC, not a guess.")]
        if ev:
            rows.append("  " + " | ".join(ev))
        rows.append(L("  Dopytaj „skąd to wiesz”, powiem, skąd wziąłem dane.", "  Ask \"how do you know\" and I will say where the data comes from."))
        return rows

    def _then_and_now(self, lang: str) -> list:
        then, now = self.live, _live()
        if not then or not now:
            return []
        L = (lambda pl, en: en) if lang == "en" else (lambda pl, en: pl)
        rows = [L(f"hck_GPT: Gdy zaczęliśmy: RAM {then['ram']:.0f}%, CPU {then['cpu']:.0f}%. Teraz: RAM {now['ram']:.0f}%, CPU {now['cpu']:.0f}%.",
                  f"hck_GPT: When we started: RAM {then['ram']:.0f}%, CPU {then['cpu']:.0f}%. Now: RAM {now['ram']:.0f}%, CPU {now['cpu']:.0f}%.")]
        d = then["ram"] - now["ram"]
        if d >= 4:
            rows.append(L(f"  §OK Zwolniło się {d:.0f} punktów procentowych pamięci.".replace("  §OK", "§OK"),
                          f"§OK {d:.0f} percentage points of memory are free again."))
        elif d <= -4:
            rows.append(L("  Pamięć jest teraz bardziej zajęta niż wtedy: coś doszło w międzyczasie.",
                          "  Memory is fuller now than then: something was opened meanwhile."))
        else:
            rows.append(L("  Różnicy w obciążeniu prawie nie ma. Jeśli czujesz poprawę, to z innego powodu, na przykład autostartu.",
                          "  The load barely changed. If it feels better, the reason is elsewhere, for example startup."))
        return rows


def _pointed_at(since: float) -> str:
    try:
        from hck_gpt.memory.session_memory import session_memory
        at = (session_memory._last_references.get("process") or {}).get("recorded_at", 0)
        return session_memory.last_reference("process") if at > since else ""
    except Exception:
        return ""


def _has_advice() -> bool:
    """An open diagnosis checks its own step (verify_after_action)."""
    try:
        from hck_gpt.memory.session_memory import session_memory
        f = session_memory.active_frame()
        return bool(f and f.advice)
    except Exception:
        return False


def _live() -> dict:
    try:
        import psutil
        return {"ram": psutil.virtual_memory().percent, "cpu": psutil.cpu_percent(interval=0.15)}
    except Exception:
        return {}


def _program(text: str, short: bool = False) -> str:
    try:
        from hck_gpt.process_usage import name_in_text
        p = name_in_text(text)
        if p and short and len(text.split()) == 1 and p[:-4] != text and not text.startswith(p[:-4][:4]):
            return ""
        return p
    except Exception:
        return ""


def _game(text: str) -> str:
    try:
        from hck_gpt.game_check import find_game
        g = find_game(text, sure=False)
        return (g or {}).get("name") or ""
    except Exception:
        return ""


# more questions worth offering when a message was not understood
_KNOWN = (
    ("Jaki mam procesor?", "What CPU do I have?"), ("Jaką mam kartę graficzną?", "What graphics card do I have?"),
    ("Ile mam RAM-u?", "How much RAM do I have?"), ("Ile wolnego miejsca na dysku?", "How much free space do I have?"),
    ("Jaka temperatura karty?", "How hot is my GPU?"), ("Czemu komputer jest wolny?", "Why is my PC slow?"),
    ("Czy mam wirusa?", "Do I have a virus?"), ("Czemu komputer się wyłączył?", "Why did my PC shut down?"),
    ("Ile godzin działa komputer?", "How long has my PC been on?"), ("Czy mam aktualny Windows?", "Is my Windows up to date?"),
    ("Jaka jest wersja programu?", "What version is this program?"), ("Gdzie włączyć benchmark?", "Where do I start the benchmark?"),
    ("Jak otworzyć rejestr?", "How do I open the registry?"), ("Czemu wentylatory są głośne?", "Why are my fans loud?"),
    ("Co obudziło komputer w nocy?", "What woke my PC at night?"), ("Jaka jest prędkość internetu?", "How fast is my internet?"),
    ("Czy XMP jest włączony?", "Is XMP on?"), ("Ile prądu zużywa komputer?", "How much power does my PC use?"),
    ("Jaki mam monitor?", "What monitor do I have?"), ("Co to jest svchost.exe?", "What is svchost.exe?"),
)
_STOP = frozenset("""jest jaki jaka jakie mnie moje moja moim moge mogę czy czemu dlaczego kiedy gdzie ktory mam masz tego tym ten
    jeszcze teraz komputer komputera komputerze ktore powiedz prosze chce zrobic zrob daje what does have this that with
    your from when where which there about tell please would could should much many computer myself here some just want""".split())


def closest(msg: str, lang: str = "pl") -> str:
    """The known question that shares the most word stems with the message, "" when none does."""
    i = int(lang == "en")
    said = {w[:5] for w in re.findall(r"[a-z]{4,}", fold(msg)) if w not in _STOP}
    if not said:
        return ""
    best, score = "", 0.0
    for pair in (*_KNOWN, *(p for group in NEXT.values() for p in group)):
        have = {w[:5] for w in re.findall(r"[a-z]{4,}", fold(pair[i])) if w not in _STOP}
        hit = len(said & have)
        val = hit / (len(have) ** 0.5) if hit else 0
        if val > score:
            best, score = pair[i], val
    return best


__all__ = ["closest", "Thread", "NEXT", "FIX", "PLAIN", "family", "fold"]
