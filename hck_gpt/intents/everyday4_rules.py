"""hck_gpt.intents.everyday4_rules - a sweep of 272 everyday questions (2026-11-28).

193 of 272 questions people really ask (colloquial Polish, no Polish
letters, typos, English) reached their answer; 22 subjects had no answer
at all (hck_gpt/responses/r_everyday4.py). semantic_rules.route_semantic
checks these right after the "Ask hck_GPT" buttons and conversation
control: each pattern names its subject, so a broad rule further down
("ram" -> hw_ram, "dysk" -> hw_storage) does not take it.

Text arrives folded: lowercase, no Polish letters, punctuation as spaces.
"""
from __future__ import annotations

import re
from typing import Optional

RULES = [
    # the post for a forum (core/forum_report.py, 2026-12-12)
    ("forum_report", re.compile(
        r"(raport\w*|specyfikacj\w*|opis\w*|dane|podsumowani\w*|post\w*) .{0,25}\b(na|do) (forum|reddit\w*|discord\w*|elektrod\w*|grup\w*)|"
        r"(wrzuci\w*|wklei\w*|skopiuj\w*|kopiuj\w*) .{0,20}(specyfikacj\w*|raport\w*|podzespol\w*)|"
        r"(report|specs?|summary|post) .{0,20}\b(for|to|on) (a |the |my )?(forum|reddit|discord|support)|"
        r"copy (my |the )?(pc |computer )?specs?|share my (pc )?specs?|forum report")),
    # an old LibreHardwareMonitor and its WinRing0 driver (core/fan_sensors.old_driver)
    ("sensor_driver", re.compile(
        r"winring ?0\w*|pawnio|(stary|stare|starego|aktualizacj\w*|zaktualizowac|aktualn\w*|old|outdated|update|vulnerable) .{0,15}"
        r"(libre ?hardware ?monitor|open ?hardware ?monitor|\blhm\b)|"
        r"(libre ?hardware ?monitor|open ?hardware ?monitor|\blhm\b) .{0,25}(stary|stara|aktualn\w*|aktualizacj\w*|wersj\w*|up to date|outdated|old|wirus\w*|virus|safe|bezpieczn\w*)")),
    # ── 2026-12-08 pool (tests/hck_gpt_pool_2026_12_08.json, 211 of our own
    # phrasings). New: an online check for a new PC Workman (core/update_check),
    # what woke the PC (powercfg /lastwake) and battery wear (powercfg
    # /batteryreport). Windows, drivers, BIOS and games keep their own rules.
    ("version_check", re.compile(
        r"^(?!.*\b(windows\w*|sterownik\w*|driver\w*|bios\w*|nvidia|amd|intel|steam|gr[ayi]\b|gier|game\w*)\b)"
        r"(?:.*\b(nowa|nowsz\w*|nowej|nowego|najnowsz\w*) (wersj\w*|pc ?workman\w*)|"
        r".*\b(aktualizacj\w*|update\w*) (dla )?(pc ?workman\w*|programu|aplikacji|tej aplikacji|this app|the app)|"
        r".*\bsprawdz\w* (czy jest )?(aktualizacj\w*|update\w*)|"
        r".*\bczy (jest|sa|wyszla|wyszly) .{0,12}(aktualizacj\w*|update\w*|nowa wersj\w*)|"
        r".*\bkiedy (wyjdzie|bedzie) (nowa|nastepna|kolejna) wersj\w*|"
        r".*\b(newer|new) version|.*\bany updates?\b|.*\bcheck (for )?updates?\b|"
        r".*\bupdates? (for|to) (pc ?workman|this app|the app)|"
        r".*\b(pc ?workman|this app|the app) (is )?up to date|.*\bis my pc ?workman up to date)")),
    ("wake_reason", re.compile(
        r"\b(obudzil\w*|wybudz\w*|budzi\w*)\b.{0,30}\b(komp\w*|komputer\w*|pc|laptop\w*|system\w*)|"
        r"\b(komp\w*|komputer\w*|pc|laptop\w*)\b.{0,25}\b(wybudza|budzi)|"
        r"\b(komp\w*|komputer\w*|pc|laptop\w*)\b.{0,12}\b(sam\w* (sie )?wlacza|wlacza (sie )?sam\b|wlacza sie w nocy)|"
        r"\b(nie chce|nie moze) (spac|zasnac|usnac)|"
        r"\bwake ?(up )?timers?\b|\bwoke\b|\bwaking\b|\bwakes? (up )?(from|at|by)|"
        r"\b(pc|computer|laptop)s?\b.{0,15}\bwakes? up\b|\bturns? (itself )?on by itself|\bstay asleep\b|\bwon t (stay asleep|sleep)")),
    # "zuzycie baterii" is how fast it drains, not wear
    ("battery_drain", re.compile(r"^(?!.*(zdrowi|kondycj|pojemnosc|cykl|zuzyt))(?:.*\bzuzyci\w* bateri\w*|.*\bbateri\w* .{0,10}zuzyci\w*)")),
    ("battery_health", re.compile(
        r"\b(kondycj\w*|zdrowi\w*|zuzyt\w*|pojemnosc\w*|cykl\w*|wymienic|wymiane|wymiana|stracil\w*)\b.{0,25}\bbateri\w*|"
        r"\bbateri\w*\b.{0,25}\b(kondycj\w*|zdrowi\w*|zuzyt\w*|pojemnosc\w*|cykl\w*|stracil\w*|do wymiany)|"
        r"\bbattery (health|wear|capacity|cycles?|condition|life ?span)|"
        r"\b(worn|wear|replace|capacity|charge cycles?)\b.{0,25}\bbattery|\bbattery\b.{0,15}\bworn")),
    # specs, uptime, restarts, page file and others from the same pool
    ("hw_all", re.compile(r"^(full|all|complete) specs?\b|^(pelna|cala) specyfikacj\w*")),
    ("uptime", re.compile(r"jak dlugo (juz )?(dziala|chodzi|jest wlaczony) (komp\w*|komputer\w*|pc|laptop\w*)|"
                          r"how long (has )?(my |the )?(pc|computer|laptop) (been )?(on|running|up)")),
    ("restart_check", re.compile(r"czy (musze|powinienem|powinnam|trzeba) (go )?(zrestartowac|restartowac)|"
                                 r"(randomly|keeps?|sam\w*) (restart\w*|reboot\w*)")),
    ("virtual_memory", re.compile(r"^(?!.*\b(min|max|sredni\w*|average|zmienial\w*)\b)(?:.*)(?:\bpage ?file\b|\bplik\w* (wymiany|stronicowania))")),
    ("windows_update_off", re.compile(r"aktualizacj\w* windows\w* (wylaczyc|wylacz|zablokowac)|"
                                      r"(wylaczyc|wylacz|zablokowac) aktualizacj\w* windows")),
    ("driver_update_where", re.compile(r"(where|gdzie) .{0,20}(download|pobrac|sciagnac|pobiore) .{0,10}(sterownik\w*|drivers?)")),
    # "is there a driver update" is the driver check, not a new PC Workman
    ("driver_status", re.compile(r"^(?=.*\b(czy|is|are|check|sprawdz\w*|any|mam)\b)(?:.*)(aktualizacj\w*|updates?|nowsz\w*|nowy|nowe|new) .{0,15}(sterownik\w*|drivers?)|(sterownik\w*|drivers?) .{0,15}(aktualn\w*|up to date|updates?)")),
    ("pc_age", re.compile(r"how old is (my |this )?(pc|computer|laptop)")),
    ("new_pc_advice", re.compile(r"jaki (komputer|laptop|pc|zestaw) (kupic|wybrac)|what (pc|computer|laptop) should i (buy|get)")),
    ("privacy_data", re.compile(r"co (o mnie )?(zbierasz|zbiera|wysylasz)|what (data )?do you (collect|send)")),
    ("data_stored", re.compile(r"gdzie (sa|trzymasz|zapisujesz) (moje )?dane|where (is|are) my data")),
    ("language_change", re.compile(r"^(switch|change) (to|language to) (polish|english)|^(przelacz|zmien) (na|jezyk na) (polski|angielski)")),
    ("history_sleep", re.compile(r"o ktorej (zasnal|usnal|poszedl spac|sie uspil) (komp\w*|komputer\w*|pc|laptop\w*)|when did (my )?(pc|computer) (go to )?sleep")),
    ("network_usage", re.compile(r"co (zuzywa|zjada|zzera|ciagnie) (internet|transfer|lacze)|(which|what) (app|program)\w* (uses|is using|eats) (my )?(bandwidth|internet)")),
    ("power_cost", re.compile(r"(cost|costs) .{0,15}electricity|electricity (cost|bill)")),
    ("psu_size", re.compile(r"czy (moj )?zasilacz (wystarczy|da rade|uciagnie)|is my psu (enough|big enough|good enough)")),
    ("upgrade_budget", re.compile(r"upgrade (with|for) .{0,6}\d+|\d+ ?(\$|dollars?|zl|pln|euro) (na|for) (upgrade|ulepszen\w*)")),
    ("ram_compat", re.compile(r"czy (ten|ta|te) (ram|pamiec\w*|kosc\w*) .{0,12}(pasowa\w*|pasuje|bedzie dzialac)")),
    ("disk_100", re.compile(r"\bdisk (at |is at |usage )?100\b|\bdysk (na |ma )?100\b")),
    ("ssd_vs_hdd", re.compile(r"\bssd\b.{0,25}\bhdd\b|\bhdd\b.{0,25}\bssd\b")),
    ("game_lag", re.compile(r"\bgra (mi )?sie (tnie|przycina|zacina|laguje)|stutter\w* in games?")),
    # ── DeepMonitor time travel (2.0.0, 2026-12-06): a stored sensor over a
    # period. Asked from the DeepMonitor menu in fixed words, or freely:
    # a period, a statistic and a sensor together ("max temp gpu w tym tygodniu").
    ("sensor_history", re.compile(
        r"jaki jest stan\b.{0,40}\bmin max i srednia|how is my .{0,30} doing min max and average|"
        r"jak zmienial\w* sie .{0,60}(dzisiaj|przez ostatni\w*|od poczatku historii)|"
        r"how did the .{0,60} change (today|over)|"
        r"^(?=.*(\bdzis\w*|przez ostatni\w*|z ostatni\w*|w (tym|ostatnim|zeszlym) (tygodniu|miesiacu)|"
        r"od poczatku|z (calej|calego) (historii|okresu)|z (\d+ )?(dni|tygodnia|miesiaca)\b|\b\d+ dni\b|"
        r"\btoday\b|over the last|last (\d+ )?(days?|week|month)|this (week|month)|all history|past (\d+ )?(days?|week|month)))"
        r"(?=.*(\bmin\b|\bmax\b|minimal\w*|maksymal\w*|\bmaks\b|najwyzsz\w*|najnizsz\w*|sredni\w*|srednio|"
        r"zmienial\w*|wahal\w*|average|highest|lowest|\bpeak\b|maximum|minimum))"
        r"(?=.*(temperatur\w*|\btemp\b|stopni|obciazen\w*|zegar\w*|taktowan\w*|\bmhz\b|\bghz\b|\bmoc\w*|"
        r"pobor\w*|\bwat\w*|napiec\w*|\bvolt\w*|vcore|\b12 ?v\b|\bram\b|pamiec\w*|vram|swap|dysk\w*|"
        r"procesor\w*|\bcpu\b|graficzn\w*|\bgpu\b|grafik\w*|plyt\w*|\bvrm\b|\bload\b|clock|power|"
        r"voltage|memory|\bdisks?\b|\bdrives?\b|motherboard))")),
    # ── Warmer than usual at the same load (core/history_alert.py, 2026-12-07)
    ("temp_drift", re.compile(
        r"(cieplej|gorecej|cieplejsz\w*|gorets\w*|grzeje sie bardziej|grzeje sie mocniej)\b.{0,25}\b(niz zwykle|niz kiedys|niz wczesniej|niz normalnie|niz przedtem)|"
        r"(hotter|warmer) than (usual|normal|before)|running (hot|warm)er than (usual|normal)")),
    # ── Drive health, temperature, SMART (core/disk_health.py, 2026-12-07).
    # Not "zuzycie dysku": in Polish that usually means disk activity.
    ("disk_health", re.compile(
        r"\b(smart|temperatur\w*|gorac\w*|ile stopni|godzin\w* prac\w*|przepracowal\w*)\b.{0,20}\b(dysk\w*|ssd|hdd|nvme)\b|"
        r"\b(dysk\w*|ssd|hdd|nvme)\b.{0,12}\b(smart|temperatur\w*|gorac\w*)|"
        r"\bzuzyci\w* (ssd|nvme|komorek|dysku ssd)|"
        r"\b(ssd|nvme|hdd|drive|disk) (wear|temp\w*|health|smart|power on hours)|"
        r"\b(how hot|temperature of) (is )?(my )?(ssd|nvme|hdd|drive|disk)|"
        r"\bsmart (status|check|data|values)|\b(check|sprawdz) smart")),
    # ── new subjects ──────────────────────────────────────────────────────────
    ("power_cost", re.compile(
        r"(ile|jak duzo) (pradu|energii|watow|kwh)\b.{0,30}(zuzywa|bierze|pobiera|zjada|kosztuje|place|zaplace)|"
        r"(zuzycie|koszt\w*) (pradu|energii)|ile (place|zaplace|kosztuje) .{0,20}(prad|komputer|pc)|"
        r"(how much|what) (electricity|power|energy)\b.{0,25}(use|draw|cost)|power (consumption|bill)|electricity (cost|bill)")),
    ("psu_size", re.compile(
        r"(jaki|jakiego|jaka moc|ile wat\w*|ile w)\b.{0,15}zasilacz|zasilacz\w* .{0,20}(do|pod|dla) (rtx|gtx|rx|arc|karty|tej karty)|"
        r"ile wat\w* .{0,12}(do|na|pod|dla) (rtx|gtx|rx|arc|radeon|geforce|karty|grafiki)|watts? (for|do i need for) (an? )?(rtx|gtx|rx|arc)|"
        r"what (psu|power supply)|(psu|power supply) (do i need|for|size|wattage)|how many watts .{0,20}psu")),
    ("sleep_vs_shutdown", re.compile(
        r"(wylaczac|wylaczyc) .{0,25}(czy|albo) (usypiac|uspic|uspienie|hibern)|(usypiac|uspic) .{0,15}(czy|albo) wylacz|"
        r"(zostawic|zostawiac|zostawiam) (komputer|kompa|pc|laptopa)\w* (wlaczon\w* )?na noc|(komputer|pc) (wlaczony )?na noc|"
        r"(shut ?down|turn off) or (sleep|hibernate)|(sleep|hibernate) or (shut ?down|turn off)|"
        r"leave (my |the )?(pc|computer) on (overnight|all night)")),
    # Windows 11 turns it on by itself from the November 2026 update (2026-12-05)
    ("memory_integrity", re.compile(
        r"integralnos\w* pamieci|izolacj\w* rdzenia|memory integrity|core isolation|\bhvci\b|"
        r"\bvbs\b .{0,20}(fps|gr|game|wydajnos|performance)|(fps|gry|gier|games?).{0,30}\bvbs\b")),
    ("fast_startup", re.compile(r"szybki\w* (uruchamian|start)\w*|fast ?(startup|boot)\b")),
    ("game_mode", re.compile(r"tryb\w* gry\b|game ?mode\b")),
    ("hags", re.compile(r"\bhags\b|sprzetow\w* planowan\w*|hardware.?accelerated gpu|gpu scheduling")),
    ("cpu_cores", re.compile(r"ile (mam )?(rdzeni|watkow)|(how many|number of) (cores|threads)")),
    ("ssd_vs_hdd", re.compile(
        r"\bssd\b (czy|albo|or) \bhdd\b|\bhdd\b (czy|albo|or) \bssd\b|(warto|oplaca sie) (kupic |dokupic )?(dysk )?\bssd\b|"
        r"czy (warto )?(kupic|dokupic) (dysk )?ssd|czy mam (dysk )?ssd|do i have (an )?ssd|is (my drive|my disk) (an )?(ssd|hdd)|"
        r"(worth|should i) (buy|get)\w* (an )?ssd")),
    ("defrag", re.compile(r"defrag\w*")),
    ("monitor_no_signal", re.compile(
        r"(monitor|ekran)\w* .{0,15}(brak sygnalu|nie ma sygnalu|bez sygnalu|no signal|nie wykrywa|nie widzi)|"
        r"brak (obrazu|sygnalu)|no (display|signal)\b|monitor (not detected|says no signal)")),
    ("mouse_lag", re.compile(
        r"(mysz|myszk)\w* .{0,15}(laguje|skacze|tnie|przycina|opozni|zacina|ma opoznienie)|input ?lag|"
        r"opoznieni\w* (myszy|wejscia)|mouse (lag|stutter|delay|is lagging)")),
    ("laptop_charging", re.compile(
        r"(laptop|bateri)\w* .{0,15}(nie laduje|nie chce sie ladowac)|"
        r"(trzymac|trzymam|zostawiac) .{0,25}(na|pod) (ladowar|zasilacz|kablu)\w*|ciagle na ladowarce|"
        r"(laptop|battery) (not|won t|isn t) charging|(keep|leave) .{0,15}plugged in")),
    ("bios_update", re.compile(r"(aktualizow\w*|zaktualizow\w*|wgrac|update|flash)\w* .{0,10}bios|bios\w* .{0,10}(aktualiz|update)")),
    ("resizable_bar", re.compile(r"resizable ?bar|\brebar\b|re.?size bar|smart access memory")),
    ("dpc_latency", re.compile(r"\bdpc\b|latencymon")),
    ("wifi_vs_cable", re.compile(
        r"(kabel|lan|ethernet|przewod)\w* (czy|albo|vs|jest lepsz\w* (niz|od)|lepsz\w* (niz|od)) (wifi|wi fi|bezprzewod)|"
        r"(wifi|wi fi) (czy|albo|vs) (kabel|lan|ethernet)|(ethernet|cable|wired) (vs|or|better than) (wifi|wi fi|wireless)|"
        r"(wifi|wireless) (vs|or) (ethernet|cable|wired)")),
    ("screen_tearing", re.compile(
        r"rwani\w* (obrazu|ekranu)|rwie (sie )?obraz|screen ?tearing|\btearing\b|\bv ?sync\b|\bg ?sync\b|\bfree ?sync\b")),
    ("shader_stutter", re.compile(r"shader\w*")),
    ("browser_heavy", re.compile(
        r"(czemu|dlaczego|why) (chrome|opera|edge|firefox|brave|przegladark\w*) .{0,15}(tyle|tak duzo|duzo|so much)|"
        r"(najlzejsz|najlepsz|najszybsz)\w* przegladark|przegladark\w* (najlzejsz|najlepsz|najszybsz)\w*|"
        r"(lightest|best|fastest) browser|which browser")),
    ("cpu_100_idle", re.compile(
        r"(procesor|cpu)\w* .{0,10}100.{0,25}(bez powodu|nic nie robie|nic nie robi|w spoczynku|na pulpicie|bez niczego)|"
        r"cpu (at |is at )?100.{0,20}(doing nothing|idle|for no reason)")),
    ("disk_100", re.compile(r"(dysk|disk)\w* .{0,10}100\b|disk usage 100")),
    ("gpu_not_used", re.compile(
        r"(gra|gry|game)\w* .{0,25}(nie uzywa|nie korzysta z|nie wykorzystuje) .{0,10}(karty|gpu|grafiki)|"
        r"(chodzi|dziala|leci|odpala sie) na (zintegrowan|integr|intel)\w*|"
        r"(uses|using|runs on) (the )?(integrated|intel) (graphics|gpu)|not using (my |the )?(gpu|graphics card)")),

    # ── existing answers the sweep missed ────────────────────────────────────
    # before why_slow: "after the update my pc is slower" is a change, not a state
    ("perf_change", re.compile(r"od (tygodnia|kilku dni|wczoraj|miesiaca) .{0,25}(gorzej|wolniej|muli)|after (a |the )?(windows )?update .{0,20}slower")),
    ("upgrade_compat", re.compile(
        r"czy .{2,30}(pojdzie|pasuje|bedzie (dzialac|pasowac|chodzic)|wejdzie) (na|do|z|w) (moja|mojej|moim|moj) (plyt|komput|kompi|pc)")),
    ("health_check", re.compile(
        r"health score|what is my health|(ocena|wynik|punkt\w*) zdrowia|ile punktow (zdrowia )?ma|"
        r"^(zrob|przeprowadz|uruchom) (mi )?(diagnostyk|diagnoz|przeglad)\w*|"
        r"^(sprawdz|przeskanuj|zdiagnozuj) (mi )?(kompa|komputer|pc|laptopa|system)\w*\s*$")),
    ("pc_status", re.compile(
        r"^jak (tam )?(moj |sie ma )?(komp|komputer|pc|laptop)\w*\s*$|^(komp|komputer|pc|laptop)\w* (w porzadku|ok|okej|dziala)\s*$|"
        r"z (moim )?(komputerem|kompem|pc|laptopem) (jest )?(wszystko )?(dobrze|ok|w porzadku)|"
        r"^is my (pc|computer|laptop) (ok|okay|fine|alright)\s*$|how is my (pc|computer|laptop) doing")),
    ("why_slow", re.compile(
        r"why is my (pc|computer|laptop) (so )?(slow|laggy)|my (pc|computer|laptop) is (so )?(lagging|slow)|"
        r"(gry|gra) (mi )?(sie )?(tna|tnie|przycina|zacina|laguj)|stutter\w* in games")),
    ("speed_up_pc", re.compile(
        r"(przyspiesz|zoptymalizuj) (mi )?(kompa|komputer|pc|laptop\w*|windows\w*|system)|"
        r"(zeby|by) (komp|komputer|pc|laptop)\w* (chodzil|dzialal) szybciej")),
    # "podkrecic wydajnosc windowsa" is not overclocking
    ("speed_up_pc", re.compile(r"(podkrec\w*|zwieksz\w*|poprawic|popraw) wydajnosc\w* (windows\w*|systemu|kompa|komputera|laptopa|pc)")),
    ("game_ready", re.compile(r"przygotuj (mi )?(kompa|komputer|pc|laptop\w*) (pod|do) (gr|grania)|get (my )?pc ready for (gaming|a game)")),
    ("ram_why_high", re.compile(r"\d{2} (ramu|ram|pamieci) (zajet|uzyt|w uzyciu)|(czemu|dlaczego) .{0,10}\d{2} .{0,6}(ramu|ram)\b")),
    ("ram_enough", re.compile(
        r"czy \d{1,2} ?gb (ramu |ram |pamieci )?(wystarcz|starczy|to (duzo|malo))|is \d{1,2} ?gb (of )?ram enough|"
        r"(potrzebuje|przydaloby sie) (wiecej )?(ramu|ram|pamieci)|need more ram|"
        r"ile (ramu|ram|pamieci) (potrzebuje|potrzeba|do gier|na gry)|how much ram (do i need|for gaming)")),
    ("ram_compat", re.compile(
        r"(jaki|jaka|ktory|ktora|what) (ram|pamiec\w*|kosc\w*) .{0,25}(pasuje|pasowac|kompatybil|compatible|fits?)|"
        r"(dolozyc|dokupic|dodac) .{0,12}(kosc|ram|pamiec)|"
        # K11 (2026-12-07): "which RAM to buy" is a purchase, not a usage card
        r"(jaki|jaka|jakie|ktory|ktora|ktore|what|which) (ram\w*|pamiec\w*|kosc\w*|memory) .{0,25}"
        r"(kupic|kupie|wziac|wlozyc|polecasz|to buy|should i (buy|get)|do i (buy|get))|"
        r"(ramu|ram|pamieci|kosci) .{0,12}(jaki|jakie|jaka) .{0,10}(kupic|wziac|wlozyc)|"
        r"(polec\w*|doradz\w*|recommend|suggest) (mi |me )?(jaki\w* |jakas |some |a |good )?"
        r"(ram\w*|kosc\w*|pamiec\w*|memory|ddr\d)")),
    ("gaming_temps", re.compile(r"(goraco|cieplo|temperatur\w*) .{0,15}(jak|kiedy|gdy) (gram|gramy)")),
    ("symptom_noisy", re.compile(r"(komp|komputer|pc|laptop)\w* (wyje|huczy|szumi|halasuje)")),
    ("hw_all", re.compile(r"^what are my (pc )?specs|^(my |show )?(pc )?specs\s*$")),
    ("upgrade_advice", re.compile(r"what (should|do) i upgrade( first)?|co (najpierw|na poczatek) (wymienic|ulepszyc|kupic)")),
    ("upgrade_budget", re.compile(r"(mam|budzet|budget|i have) .{0,10}\d{3,5} ?(zl|pln|usd|eur|euro|dollars)")),
    ("bottleneck", re.compile(r"(procesor|cpu) .{0,15}(blokuje|ogranicza|dlawi|trzyma) .{0,6}(karte|gpu|grafike)|bottleneck")),
    ("game_suggest", re.compile(r"polec\w* (mi )?(jakas |jakies )?gr|recommend (me )?a game")),
    ("startup_cleanup", re.compile(r"(ktore|jakie) programy (usunac|wylaczyc|wyrzucic) (ze|z) (startu|autostartu)")),
    ("startup_safety", re.compile(r"wylaczenie .{1,30} (ze startu|z autostartu) (jest )?bezpieczn")),
    ("services_advice", re.compile(
        r"(jakie|ktore) uslugi (windows )?(sa )?(niepotrzebne|zbedne|do wylaczenia)|"
        r"which (windows )?services (can|should) i (disable|turn off)")),
    ("closable_apps", re.compile(r"(ktore|jakie) programy w tle (moge |mozna )?(wylaczyc|zamknac)|what can i close (right )?now")),
    ("stale_apps", re.compile(r"what (programs|apps) (can|should) i uninstall|co odinstalowac")),
    ("free_space", re.compile(
        r"(brakuje|brak) (mi )?miejsca|dysk\w* (c )?(sie )?(zapchal|zapelnil)|(malo|nie ma) miejsca na dysku")),
    ("disk_health", re.compile(r"is my (ssd|hdd|disk|drive) (dying|failing|ok|healthy)|(umiera|padnie|psuje sie) (mi )?dysk")),
    ("disk_speed_check", re.compile(r"(test|sprawdz\w*) (predkosci|szybkosci) (dysku|ssd|hdd)|disk speed test")),
    ("virus_check", re.compile(r"zainfekowan|zawirusowan")),
    ("defender_enough", re.compile(r"(potrzebuje|czy kupic|jaki) (dodatkow\w* )?antywirus|do i need (an )?antivirus")),
    ("svchost_safety", re.compile(r"(tyle|tak duzo|wiele|so many) svchost")),
    ("driver_update_where", re.compile(r"how (to|do i) update (my )?(gpu |graphics |nvidia |amd )?drivers?")),
    ("network_drop", re.compile(r"(internet|wifi|siec|net)\w* .{0,15}(sie )?(zrywa|rozlacza|przerywa|znika)")),
    ("network_dns", re.compile(r"\bdns\b")),
    ("restart_check", re.compile(r"^(my )?(pc|computer) (crashed|crashes|keeps crashing)|(komputer|pc) (sie )?(wywala|wysypal|crashuje)")),
    ("symptom_freeze", re.compile(r"(zamraza|zawiesza|zamarza) (mi )?(sie )?(obraz|ekran|komputer|system)")),
    ("turbo_boost", re.compile(r"(co to (jest )?|jak dziala |how does |what is )turbo ?boost")),
    ("history_today", re.compile(r"ile (dzis|dzisiaj) (pracowal|dzialal|chodzil|byl wlaczony)")),
    ("weekly_trends", re.compile(r"(jak wygladal|podsumuj\w*|podsumowanie) (ten |ostatni |caly )?tydz|weekly (summary|report)")),
    ("session_digest", re.compile(r"co sie (dzis |dzisiaj )?dzialo( dzis| dzisiaj)?\s*$|co sie dzialo (jak|gdy|kiedy) mnie nie bylo|what happened (today|while i was away)")),
    ("recent_changes", re.compile(r"co sie (ostatnio )?zmienilo (w|na) (komputerze|kompie|pc|systemie)")),
    ("perf_change", re.compile(r"od (tygodnia|kilku dni|wczoraj|miesiaca) .{0,25}(gorzej|wolniej|muli)|after (a |the )?(windows )?update .{0,20}slower")),
    ("learning_eta", re.compile(r"ile (jeszcze )?(nauki|sie uczysz|bedziesz sie uczyc)|kiedy (skonczysz|przestaniesz) (sie )?uczyc")),
    ("program_tour", re.compile(r"oprowadz (mnie )?(po )?(programie|aplikacji)|show me around|take me on a tour")),
    ("overlay_where", re.compile(r"(wlaczyc|pokazac|wyswietlic) (fps\w*|licznik fps|klatki) (w grze|w grach)")),
    ("version_check", re.compile(r"(jaka|ktora) (jest )?wersja (programu|pc ?workman|aplikacji)|what version")),
    ("whats_new", re.compile(r"^what s new|^co nowego\b|nowosci w (programie|wersji)")),
    ("self_usage", re.compile(r"ile (zasobow|ramu|cpu|procesora|pamieci) .{0,10}(zre|zzera|bierze|zuzywa|zjada) pc ?workman")),
    ("report_bug", re.compile(r"(znalazlem|znalazlam|mam) (blad|bug\w*) (w programie|w pc ?workman|w aplikacji)|cos nie dziala w (pc ?workman|programie|aplikacji)")),
    ("compliment", re.compile(r"^(dobra|swietna|kawal dobrej) robot\w*|^good job|^well done")),
    ("negative_feedback", re.compile(r"^(to )?nie pomoglo|(glupia|zla|bez sensu|beznadziejna) odpowiedz|that didn t help|^useless")),
    ("date_time", re.compile(r"(jaki|ktory) (dzis|dzisiaj|mamy) (jest )?dzien|what day is (it|today)")),
    ("new_pc_advice", re.compile(r"(oplaca sie|warto|czy kupic) (nowy|nowego) (pc|komputer|kompa|laptop)")),
    ("audio_crackle", re.compile(r"trzeszczy (mi )?(dzwiek|audio|w glosnikach|w sluchawkach)|(dzwiek|audio) (mi )?trzeszczy")),
    ("voltage_check", re.compile(r"zasilacz\w* (daje rade|wystarcza|starcza|umiera|pada)|is my psu (enough|dying|ok)")),
    ("usb_transfer", re.compile(r"(pendrive|usb|dysk zewnetrzny)\w* .{0,15}(wolno|powoli) (kopiuje|przesyla|zapisuje)|slow usb (transfer|copy)")),
    ("disabled_list", re.compile(r"^co (wylaczyles|wylaczylas|zostalo wylaczone|jest wylaczone)|what (did you|have you) (turn(ed)? off|disable)")),
]

# ── word families (second pass, 2026-11-28) ──────────────────────────────────
# The rules above reached 320 of 320 questions they were written from but only
# 85 of 138 new ones: too close to the wording. These name a subject and a
# family of verbs instead of a sentence. Checked after RULES.
_PC = r"(komp\w*|komputer\w*|pc|pecet\w*|laptop\w*|windows\w*|system\w*|sprzet\w*|rig|computer|machine)"
_SLOW = r"(wlecze|wleka|slamazarn\w*|jak zolw|jak slimak|muli|zamula|ociezal\w*|wolno|wolny|powolny|slimaczy|slow|sluggish)"
_STUTTER = r"(przycina|tnie|laguje|zacina|klatkuje|stutter\w*|lag\w*)"

GENERAL = [
    # third pass (a third new set: 56 of 84)
    ("disk_health", re.compile(r"(dysk|ssd|hdd|nvme)\w* .{0,12}(w dobrym stanie|w dobrej kondycji|zdrow\w*|sprawn\w*)")),
    ("report_bug", re.compile(r"^(ten |twoj )?(program|pc ?workman|aplikacja) (sie )?(zawiesza|wywala|crashuje|nie odpowiada|zamyka)")),
    ("upgrade_compat", re.compile(
        r"czy .{2,30}(pojdzie|pasuje|bedzie (dzialac|pasowac|chodzic)|wejdzie|zadziala) (na|do|z|w|ze) (mo[ji]\w*) (zasilacz\w*|plyt\w*|procesor\w*|obudow\w*)")),
    ("power_cost", re.compile(r"pradu (zjada|bierze|ciagnie|zuzywa|zre|pobiera)|(zjada|bierze|zuzywa|pobiera) .{0,10}pradu")),
    ("ssd_vs_hdd", re.compile(r"^(czy )?mam (dysk )?(ssd|hdd)\b")),
    ("monitor_no_signal", re.compile(r"monitor\w* (jest )?(czarny|nic nie pokazuje|gasnie|sie nie wlacza)")),
    ("wifi_vs_cable", re.compile(r"(wifi|wi fi)\b.{0,20}(gorsz|lepsz)\w* (od|niz) (kabl|lan|ethernet|przewod)\w*")),
    ("restart_check", re.compile(r"(sie )?(restartuje|wylacza|resetuje|gasnie)( sie)? (podczas|w trakcie|w czasie|przy) (gry|grania|grze)")),
    # asked about the past (2026-11-29: "czy moj komputer sie wylaczal" got a greeting)
    ("restart_check", re.compile(
        r"czy (moj |ten |m[oó]j )?(komputer|komp|pc|laptop|sprzet)? ?(sie )?(nagle )?(wylaczal|wylaczyl|restartowal|"
        r"zrestartowal|resetowal|zresetowal|zawiesil|crashowal|scrashowal)|"
        r"(ile|jak czesto) .{0,20}(wylaczal|wylaczyl|restartowal|zawiesil)|nagl\w* (wylaczen|restart)\w*|"
        r"did (my |the |this )?(pc|computer|laptop) (crash|shut ?down|restart|reboot)|sudden (shutdown|restart)s?")),
    # "why did it turn off" in the past tense, the PC or nothing named
    # (2026-12-12, with core/shutdown_story.py): not the screen, a game or Wi-Fi
    ("restart_check", re.compile(
        r"^(hej |ej )?(a )?(dlaczego|czemu|przez co|od czego|co sie stalo,? ze) (mi |moj |ten |nagle )*"
        r"(sie |sam |nagle )*(komputer|komp|pc|laptop|sprzet)? ?(mi |sie |sam |nagle |znow |znowu )*"
        r"(wylaczyl|zgasl|zresetowal|zrestartowal)( mi| sie| sam| nagle)*( (komputer|komp|pc|laptop|sprzet|w nocy|wczoraj|dzis|dzisiaj)){0,2}$|"
        r"^(moj |ten )?(komputer|komp|pc|laptop) (mi |sie |sam |nagle |znow |znowu )*(wylaczyl|zgasl|zresetowal|zrestartowal)\b|"
        r"^(kto|co) (mi )?(wylaczyl|wylaczylo|zrestartowal|zrestartowalo) (mi )?(komputer|komp|pc|laptop)\b|"
        r"why (did|does|has) (my |the |this )?(pc|computer|laptop|it) (just |suddenly |randomly |keep |keeps )*"
        r"(turn(ed|ing)? off|shut(ting)? (down|off)|restart(ed|ing)?|reboot(ed|ing)?)( by itself| on its own| last night| yesterday| today| again)*$|"
        r"^(my |the |this )?(pc|computer|laptop) (just |suddenly |randomly )*"
        r"(turned off|shut (down|off)|restarted|rebooted)( by itself| on its own| randomly| suddenly| again)")),
    ("network_drop", re.compile(r"wywala (mi )?(wifi|wi fi|internet|neta|net|siec)")),
    ("network_slow", re.compile(r"\bping\w*\b|\bpakiet\w* (gubi|traci)|packet loss")),
    ("privacy_data", re.compile(r"(co robisz|co robicie|co sie dzieje|gdzie (ida|trafiaja)) (z )?(moimi |moje )?dan\w*")),
    ("feature_info", re.compile(r"do czego (sluzy|jest) (ten |to )?(program|pc ?workman|aplikacja)|what is (this )?(app|program) for")),
    ("os_info", re.compile(r"(ktory|jaki) (mam )?windows\b|(which|what) windows (do i have|is this)")),
    ("weekly_trends", re.compile(r"podsumuj (mi )?(ten |ostatni )?tydz\w*|summari[sz]e (my |the )?week")),
    ("session_digest", re.compile(r"co sie (wydarzylo|stalo|dzialo) (wczoraj|dzis|dzisiaj|w nocy|ostatnio)")),
    ("driver_status", re.compile(r"(sprawdz\w*|stan|wersj\w*) sterownik\w*|check (my )?drivers")),
    ("virus_check", re.compile(r"(hakuje|hackuje|zhakowan\w*|wlamal\w*|szpieguje mnie)|(am i|been) hacked")),
    ("services_advice", re.compile(r"(wylaczyc|wylacz|zatrzymac) (jakies |niektore |zbedne )?uslug\w*")),
    ("game_suggest", re.compile(r"(jaka|jaki|jakie) gr\w* (polecasz|polecisz|proponujesz|zagrac)")),
    ("game_can_run", re.compile(r"(pociagn|uciagn|odpal|udzwign)\w*")),
    ("bottleneck", re.compile(r"ogranicza\w* (przez|przez moj) (procesor|cpu)|(procesor|cpu) (ogranicza|hamuje|spowalnia) (karte|gpu|grafike)")),
    ("upgrade_advice", re.compile(r"co (mam |powinienem |warto )?(ulepszyc|wymienic|kupic|poprawic) (najpierw|w pierwszej kolejnosci|na poczatek)")),
    ("ram_why_high", re.compile(r"\bram\w* .{0,15}(zapchan\w*|pelny|pelen|zawalony|zatkany)|(memory|ram) (is )?(always )?(full|maxed)")),
    ("top_resource_hog", re.compile(
        r"co (mi )?(ciagnie|obciaza|meczy|dusi|zabiera) (procesor|cpu|ram|pamiec|gpu|karte)|"
        r"which (process|app|program) is (hogging|using|eating)")),
    ("health_check", re.compile(r"(w jakiej|w dobrej|w dobrym) (formie|kondycji|stanie)")),
    ("network_slow", re.compile(r"\blag\w* (w sieci|w necie|internetu|na necie)|(siec|internet|net)\w* (laguje|zacina)|"
                                # K12 (2026-12-07): English "wifi is so slow" fell to unknown
                                r"\b(internet|wifi|wi fi|net|connection|network)\b .{0,20}\b(slow\w*|lagg\w*|crawl\w*)|"
                                r"\bslow\w* (internet|wifi|wi fi|connection|network)\b")),
    ("restart_check", re.compile(r"wywal\w* (mnie )?(do pulpitu|z gry)|crash\w* (do pulpitu|to desktop)|crash(es|ed|ing)\b")),
    ("gpu_not_used", re.compile(
        r"nie widzi (karty|gpu|grafiki)|(na|z) (intel\w*|zintegrowan\w*|integr\w*) zamiast|zamiast (na )?(nvidi\w*|karcie|radeon\w*|gpu)")),
    ("wifi_vs_cable", re.compile(r"(kabl\w*|lan|ethernet|przewod\w*)\b.{0,15}(czy|albo|or|vs)\b.{0,10}(wifi|wi fi|bezprzewod\w*|wireless)")),
    ("psu_size", re.compile(r"\b\d{3,4} ?w\b.{0,20}(wystarcz|starcz|da rade|enough|pociagnie)|zasilacz\w* (do|na|pod) (moj|mojego|tego)")),
    ("power_cost", re.compile(r"power draw|ile wat\w* (bierze|ciagnie|pobiera|zuzywa)|(watt|wattage) .{0,10}(my pc|does my)")),
    ("monitor_no_signal", re.compile(r"czarny ekran|black screen")),
    ("bios_update", re.compile(r"aktualizacj\w* bios\w*|bios\w* (update|flash)")),
    ("screen_tearing", re.compile(r"\brwie\b|\brwanie\b|\btear\w*")),
    ("browser_heavy", re.compile(r"przegladark\w* (do|na|dla) (slab|star|wolnego)|browser for (a )?(slow|old|weak)")),
    ("ssd_vs_hdd", re.compile(r"dysk\w* (to|jest) (ssd|hdd)|(is it|is my drive) (an )?(ssd|hdd)")),
    ("throttle_check", re.compile(r"(zwalnia|dlawi|obniza taktowanie|throttl\w*) .{0,10}(przez|od|z powodu|because of) (temperatur|ciepl|grzan|heat)")),
    ("windows_update_off", re.compile(r"wylacz\w* (automatyczne )?aktualizacj\w*|(stop|disable|pause) (windows )?updates?\b")),
    ("reinstall_advice", re.compile(r"\bformat\w* (c|dysku|systemu|kompa|komputera)\b|^format c|formatowac (komputer|dysk|system)")),
    ("undo_help", re.compile(r"przywroc (poprzednie |stare |domyslne )?ustawien\w*|cofnij (zmiany|to|ustawienia)|undo (the )?changes|"
                             r"cofnij (moja |twoja )?ostatni\w* (\w+ )?(zmian\w*|decyzj\w*)|undo (the |my |your )?last (\w+ )?(change|decision)|"
                             r"revert (the |my )?last (\w+ )?change")),
    ("still_lagging", re.compile(r"^(dalej|nadal|wciaz|ciagle) (to samo|tak samo|nic|sie tnie|laguje|muli)|^(still|same) (the same|problem)")),
    ("joke", re.compile(r"rozsmiesz|zartuj|make me laugh|tell me something funny")),
    ("report_bug", re.compile(r"problem z (programem|pc ?workman|aplikacja|ta aplikacja)|(program|pc ?workman|aplikacja) (sie )?(wywala|zawiesza|nie dziala|crashuje)")),
    ("recent_changes", re.compile(r"^czy (cos )?(sie )?(cos )?zmienilo\b|^(did|has) anything change")),
    ("session_digest", re.compile(r"co sie dzialo (w nocy|wczoraj|rano|po poludniu|ostatnio)|what happened (overnight|last night|yesterday)")),
    ("uptime", re.compile(r"od (kiedy|ilu godzin|jak dawna) .{0,15}(wlaczon\w*|chodzi|dziala)|how long .{0,15}(been on|running)")),
    ("vram_check", re.compile(r"pamiec\w* (na|w) karc\w*|pamiec\w* karty|\bvram\w*|video memory")),
    ("xmp_check", re.compile(r"(pamiec\w*|ram\w*) .{0,15}(pelnej|nominalnej|fabrycznej|reklamowanej) (predkosc|szybkosc|czestotliwosc)\w*|ram (running )?at (full|rated) speed")),
    ("turbo_boost", re.compile(r"(uruchom|wlacz|odpal|wylacz|zatrzymaj|aktywuj|start|run|launch|stop|enable|disable|activate)\w* (tryb )?turbo\b|"
                               r"turn (on|off) (the )?turbo|turbo (mode )?(on|off)$")),
    ("browser_cache", re.compile(r"(wyczysc|oczysc|usun|skasuj|clear|clean|delete|wipe|empty)\w* .{0,20}(cache|pamiec\w* podreczn\w*)\b.{0,25}(przegladar|browser|chrome|opera|edge|firefox|brave)|"
                                 r"(wyczysc|oczysc|usun|skasuj|clear|clean|delete|wipe|empty)\w* .{0,20}(przegladar\w*|browser|chrome|opera|edge|firefox|brave)\w* (cache|pamiec\w* podreczn)")),
    ("battery_drain", re.compile(r"bateri\w* .{0,10}(siada|pada|szybko|krotko|trzyma krotko|nie trzyma)|battery (dies|drains|doesn t last)")),
    ("virus_check", re.compile(r"\b(wirus\w*|virus\w*|infected|malware|trojan\w*|koparka)\b")),
    ("disk_health", re.compile(r"dysk\w* .{0,10}(padnie|umiera|zdechnie|nie padnie|sie psuje|konczy sie)|(drive|disk|ssd) (about to )?(die|fail)")),
    ("free_space", re.compile(r"dysk\w* .{0,10}(prawie )?(pelny|zapchany|zapelniony)|(zrobic|zwolnic|odzyskac) (troche )?miejsc\w*|(make|get) (more )?(space|room) on")),
    ("stale_apps", re.compile(r"programy (moge|mozna|warto) (usunac|odinstalowac)|(jakie|ktore) programy (usunac|odinstalowac)")),
    ("closable_apps", re.compile(r"co (zamknac|wylaczyc) (przed|do|na czas) (gra|grania|gry|meczem)|what to close before (gaming|a game|playing)")),
    ("startup_check", re.compile(r"(start|uruchamian\w*|wlaczan\w*|bootowan\w*|boot)\b.{0,20}(trwa|wieki|dlugo|wolno|forever|ages|slow)")),
    ("game_suggest", re.compile(r"^w co (mam |moge |by )?(zagrac|pograc)|what (game )?(should|can) i play")),
    ("game_can_run", re.compile(r"(uciagnie|pociagnie|udzwignie|odpali|odpale|uruchomi|ruszy)\b|can (my pc|it|i) (run|handle)")),
    ("upgrade_advice", re.compile(r"(najlepsz\w*|jaki|jakie) (upgrade|ulepszen\w*)|best upgrade")),
    ("hw_cpu", re.compile(r"(co to za|jaki) procesor (u mnie|mam|jest u mnie|w kompie)|which cpu (is in|do i)")),
    ("hw_all", re.compile(r"podzespol\w*|czesci (w|mam w) (kompie|komputerze|pc)|(moja |jaka )?konfiguracj\w* (kompa|komputera|pc|sprzetu)|my (pc )?components")),
    ("symptom_noisy", re.compile(r"(wiatrak|wentylator|fan)\w* .{0,10}(szalej|wyj|wyja|wariuj|ryczy|halasuj|kreca sie jak|going crazy)")),
    ("ram_enough", re.compile(r"\b\d{1,2} ?(gb|giga|gigabajt\w*)\b.{0,20}(wystarcz|starcz|przesad|za malo|za duzo|enough|overkill)")),
    ("top_resource_hog", re.compile(r"kto (mi )?(zjada|zzera|zre|bierze|kradnie)|what s (eating|hogging|using) (my )?(memory|ram|cpu)|"
                                    # "co mi zżera procesor" got the CPU spec card (2026-12-07)
                                    r"\bco (mi |tak )?(zjada|zzera|zre|obciaza|meczy|dusi|zabiera) (ten |caly )?(procesor\w*|proca|cpu)")),
    ("speed_up_pc", re.compile(
        _PC + r"\b.{0,15}(szybsz\w*|szybciej)|(szybsz\w*|szybciej) .{0,10}" + _PC +
        r"|speed up (my |the )?" + _PC + r"|podkrec\w* wydajnosc|zwieksz\w* wydajnosc|make (my |the )?" + _PC + r" faster")),
    ("why_slow", re.compile(
        _PC + r"\b.{0,20}" + _SLOW + r"|" + _SLOW + r"\b.{0,10}" + _PC + r"|everything is (so )?slow|"
        r"\b[a-z0-9]{3,}\b (mi )?" + _STUTTER + r"\b|\blag\w* (w|na) [a-z]{3,}")),
    ("health_check", re.compile(
        r"raport\w* (zdrowia|stanu)|przeglad\w* (komputera|kompa|pc|sprzetu|laptopa)|"
        + _PC + r"\b.{0,10}(zdrow\w*|w dobrej formie|w formie)|how s my (rig|pc|computer)|health report")),
]


def route(text: str) -> Optional[str]:
    t = (text or "").strip()
    for intent, rx in RULES:
        if rx.search(t):
            return intent
    # subject-specific families early too: an older broad rule ("pamiec" ->
    # hw_ram, "podkrec" -> overclock, "temperatur" -> temperature) took them
    for intent, rx in GENERAL:
        if intent in EARLY and rx.search(t):
            return intent
    return None


EARLY = frozenset({
    "free_space", "turbo_boost", "browser_cache", "undo_help", "xmp_check", "vram_check", "windows_update_off", "throttle_check",
    "gpu_not_used", "disk_health", "ssd_vs_hdd", "psu_size", "power_cost", "wifi_vs_cable",
    "monitor_no_signal", "bios_update", "battery_drain",
    "report_bug", "upgrade_compat", "top_resource_hog", "ram_why_high", "bottleneck", "services_advice",
})


def route_general(text: str) -> Optional[str]:
    """Word families; the caller runs it after the narrower older rules."""
    t = (text or "").strip()
    for intent, rx in GENERAL:
        if rx.search(t):
            return intent
    return None
