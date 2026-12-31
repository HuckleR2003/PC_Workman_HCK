"""hck_gpt.responses.r_features - hck_GPT knows the program it lives in
(fifth long test, 2026-11-17).

"czym jest deepmonitor" got "which process do you want to check", "co mogę
robić w programie" got the list of background programs, "mam wolny
internet" got the lag check. These answers come from here:

    feature_info      one feature of PC Workman: what it does, where it is
    app_capabilities  a tour of the program, every feature with a link
    network_slow      slow internet: what the PC itself can show, then a guide
    undervolt         the same clock at a lower voltage (2026-12-18)
    gpu_overclock     overclocking the graphics card (the CPU answer said
                      "locked multiplier" to a GPU question)
    recent_events     what the Recent Events list counts
    joke              "opowiedz żart"

FEATURES is the single list both answers use. Each entry: the folded
patterns that name it, the PL/EN name, what it does, where it is, and the
chat link that opens it (a name registered with register_nav_callback).
"""
from __future__ import annotations

import random
import re
import time

from hck_gpt.responses.common import List, ParseResult, _t

FEATURES = [
    {"id": "deepmonitor", "rx": r"deep ?monitor\w*|all ?monitor",
     "name": ("DeepMonitor", "DeepMonitor"),
     "what": ("Pełna tabela parametrów na żywo: każdy czujnik CPU, GPU, RAM, dysków i sieci w jednym oknie, z wartościami min i max od uruchomienia. "
              "W tle co kilka minut zapisuje też migawki do bazy, z nich uczę się normy temperatur i napięć.",
              "A full live table of every sensor: CPU, GPU, RAM, drives and network in one window, with min and max since start. "
              "In the background it also saves snapshots every few minutes; I learn the normal temperatures and voltages from them."),
     "where": ("Dashboard → 📊 DeepMonitor (Zerknij na parametry).", "Dashboard → 📊 DeepMonitor."),
     "nav": "DeepMonitor"},
    {"id": "observation", "rx": r"nagrani\w*|nagrywani\w*|notatk\w* obserwac\w*|obserwacj\w*|recording|observation note",
     "name": ("Nagranie (notatka obserwacji)", "Recording (observation note)"),
     "what": ("Co sekundę zapisuję CPU, RAM, GPU, temperaturę GPU, zegar procesora i najcięższy proces. Po zakończeniu porównuję nagranie z poprzednim: "
              "widać, czy zmiana (sterownik, wyłączony autostart, nowe ustawienia gry) naprawdę pomogła.",
              "Every second I save CPU, RAM, GPU, GPU temperature, CPU clock and the heaviest process. When it ends I compare it with the previous "
              "recording, so you see whether a change (a driver, a disabled startup entry, new game settings) really helped."),
     "where": ("W czacie: 'zacznij nagrywanie' i 'zakończ nagrywanie'. Nagrania zostają w data\\observations.",
               "In the chat: 'start recording' and 'stop recording'. Recordings stay in data\\observations."),
     "offer": "record"},
    {"id": "process_center", "rx": r"centrum (informacji o )?proces\w*|process (information )?cent(er|re)|tabel\w* procesow",
     "name": ("Centrum informacji o procesach", "Process Information Center"),
     "what": ("Wszystkie procesy w jednej tabeli: ile biorą teraz i średnio przez 7 dni, czy działają codziennie, czy są zaufane i co z nimi zrobić. "
              "Do tego wykres liczby procesów w czasie. Jedno kliknięcie procesu w dowolnym miejscu programu otwiera tu jego kartę.",
              "Every process in one table: what it takes now and on average over 7 days, whether it runs every day, whether it is trusted and what to do with it. "
              "Plus a chart of the number of processes over time. One click on a process anywhere in the program opens its card here."),
     "where": ("Menu po lewej → Centrum procesów.", "Left menu → Process Center."),
     "nav": "Process Center"},
    {"id": "step_guides", "rx": r"poradnik\w* (krok|z odhacz|w program)\w*|odhaczani\w*|step by step guides?|guides? with tick\w*",
     "name": ("Poradniki krok po kroku", "Step-by-step guides"),
     "what": ("RAM, procesor, karta graficzna, dysk i XMP. Najpierw sprawdzam ten komputer: co jest w porządku, świeci na zielono, "
              "co wymaga poprawy, dostaje Twoją liczbę, a resztę odhaczasz. Na górze widać, od czego zacząć i wynik przed zmianą i po niej.",
              "RAM, processor, graphics card, disk and XMP. First I check this PC: what is fine lights up green, what needs work gets your "
              "number, and you tick off the rest. On top you see what to start with and the result before and after."),
     "where": ("Menu po lewej → Optymalizacja (strzałka) → Poradniki, albo kafelek w Mój PC.", "Left menu → Optimization → Step guides, or the tile in My PC."),
     "nav": "RAM guide"},
    {"id": "ignore", "rx": r"(funkcj\w*|opcj\w*|przycisk\w*) ignoruj\w*|ignore (button|option|feature)",
     "name": ("Ignorowanie zdarzenia", "Ignoring an event"),
     "what": ("Kliknij wniosek w Mój PC albo w Raporcie zdrowia: zobaczysz, co to jest, dlaczego i co zrobić. Pojedynczy błąd, którego nie da się wyjaśnić, "
              "możesz zignorować. Gdy się powtórzy, znów się liczy, a wynik zawsze mówi, że coś jest zignorowane.",
              "Click a finding in My PC or in the Health report: you see what it is, why and what to do. A single error with no explanation can be "
              "ignored. When it happens again it counts again, and the score always says that something is ignored."),
     "where": ("Mój PC → WYDAJNOŚĆ, kliknij wiersz.", "My PC → Performance, click a line."),
     "nav": "Health Report"},
    {"id": "quick_search", "rx": r"szukajk\w*|wyszukiwark\w* (w programie|stron|na pasku)|szybkie szukanie|quick search|ctrl ?\+? ?k\b",
     "name": ("Wyszukiwarka programu", "Quick search"),
     "what": ("Jedno pole do wszystkiego: piszesz własnymi słowami, np. „miejsce”, „głośno” albo „fps”, i Enter przenosi na właściwą stronę. "
              "Czego nie ma na liście stron, poszuka w Ustawieniach albo zapyta mnie.",
              "One box for everything: type in your own words, for example \"space\", \"loud\" or \"fps\", and Enter takes you to the right page. "
              "What is not a page it looks for in the Settings or asks me about."),
     "where": ("Ctrl+K w dowolnym miejscu programu albo „Szukaj” na górze menu.", "Ctrl+K anywhere in the program, or Search at the top of the menu.")},
    {"id": "cleanup", "rx": r"oczyszczani\w*|cleanup|sprzatani\w*",
     "name": ("Oczyszczanie", "Cleanup"),
     "what": ("Lista w grupach: Windows (pliki tymczasowe, miniatury, raporty błędów, shadery, pobrane aktualizacje), "
              "każda przeglądarka osobno (tylko pamięć podręczna, bez haseł i historii), Discord, Steam, Spotify oraz Twoje pliki (Kosz, duże stare w Pobranych). "
              "Obok wynik analizy z rozmiarami i plikami, pod nim porady przyspieszania, plus szybkie czyszczenie pamięci DNS. "
              "Usuwa tylko to, co zaznaczysz, po potwierdzeniu z kwotą; otwarte programy pomija.",
              "A list in groups: Windows (temporary files, thumbnails, error reports, shaders, downloaded updates), "
              "each browser on its own (only the cache, no passwords or history), Discord, Steam, Spotify and your files (Recycle Bin, big old ones in Downloads). "
              "Next to it what the scan found with sizes and files, below it speed-up tips, plus a quick DNS cache flush. "
              "It removes only what you tick, after a confirmation with the amount; open programs are skipped."),
     "where": ("My PC → Oczyszczanie.", "My PC → Cleanup."),
     "nav": "Cleanup"},
    {"id": "health_report", "rx": r"raport\w* zdrowia|health report|centrum zdrowia|health cent(?:er|re)",
     "name": ("Centrum zdrowia", "Health Center"),
     "what": ("Jedno miejsce na zdrowie, sprzątanie i naprawy (2.1.0). Pełny skan pod jednym przyciskiem tylko czyta: stabilność, dyski, temperatury, pamięć, bezpieczeństwo, sterowniki, autostart, programy i pliki do sprzątnięcia. Potem pokazuje, co zrobić: za Ciebie zaznacza tylko pliki, które odbudują się same, a zmiany systemowe nigdy. Nic się nie dzieje przed „Sprawdź i potwierdź”, a każdą zmianę cofniesz w Zmianach. Zakładka Zdrowie pokazuje wynik w procesorze i dokładnie, co go przesuwa; Historia i raport trzyma migawki i eksport HTML.",
              "One place for health, cleaning and fixes (2.1.0). The full scan under one button only reads: stability, drives, temperatures, memory, security, drivers, startup, programs and files to clean. Then it shows what to do: it ticks for you only files that rebuild themselves, never system changes. Nothing happens before \"Review and confirm\", and every change can be undone in Changes. The Health tab shows the score in a chip and exactly what moves it; History & report keeps snapshots and the HTML export."),
     "where": ("Pasek boczny → POPRAWIAJ → Centrum zdrowia (tarcza).", "Sidebar → IMPROVE → Health Center (the shield)."),
     "nav": "Health Report"},
    {"id": "profile", "rx": r"twoj\w* profil|profil\w* (uzytkownika|pc workman)|your profile",
     "name": ("Twój profil", "Your profile"),
     "what": ("Ten komputer, statystyki od początku (godziny, gry, nagrania, czyszczenia), kamienie milowe i prywatność w jednym miejscu. Bez konta, wszystko lokalnie.",
              "This PC, stats since the beginning (hours, games, recordings, cleanups), milestones and privacy in one place. No account, all local."),
     "where": ("My PC → Twój profil.", "My PC → Your profile."),
     "nav": "Your Profile"},
    {"id": "fan_dashboard", "rx": r"fan ?dashboard|fan ?control|centrum ac|wentylator\w* .{0,10}(panel|zakladk|strona)|krzyw\w* wentylator",
     "name": ("Fan Dashboard (Centrum AC)", "Fan Dashboard"),
     "what": ("Temperatury, obroty wentylatorów i krzywe w jednym miejscu, z historią. Obroty i temperaturę CPU czyta z LibreHardwareMonitor; "
              "bez niego pokazuje to, co podaje Windows i karta graficzna, i uczciwie oznacza oszacowania.",
              "Temperatures, fan speeds and curves in one place, with history. Fan speeds and the CPU temperature come from LibreHardwareMonitor; "
              "without it, it shows what Windows and the graphics card report and marks estimates as such."),
     "where": ("Menu po lewej → Wentylatory.", "Left menu → Fans."),
     "nav": "Fan Control"},
    {"id": "learning", "rx": r"monitoring (i |and |& )?learning|learning center|centrum nauki|nauk\w* (normy|programu)",
     "name": ("Monitoring & Learning", "Monitoring & Learning"),
     "what": ("Tu widać, czego program nauczył się o Twoim komputerze: normę temperatur dla bezczynności, pracy i grania, postęp nauki, "
              "okresy dużego obciążenia (z nazwą gry) i listę ostatnich zdarzeń.",
              "This shows what the program learned about your PC: the normal temperatures for idle, work and gaming, the learning progress, "
              "busy stretches (with the game's name) and the recent events list."),
     "where": ("Menu po lewej → Monitoring.", "Left menu → Monitoring."),
     "nav": "Learning Center"},
    {"id": "overlay", "rx": r"nakladk\w*|overlay|mini ?monitor",
     "name": ("In-Game Overlay", "In-Game Overlay"),
     "what": ("Licznik na wierzchu gry: FPS, CPU, GPU, temperatury, RAM. Wybierasz, co widać, i styl. Obok jest MiniOverlay, mały monitor, który działa cały czas.",
              "A counter on top of the game: FPS, CPU, GPU, temperatures, RAM. You pick what shows and the style. Next to it is MiniOverlay, a small always-on monitor."),
     "where": ("Mój PC → kafelek GAMING / In-Game.", "My PC → the GAMING / In-Game tile."),
     "nav": "In-Game Overlay"},
    {"id": "activity_memory", "rx": r"activity ?memory|pamiec\w* aktywnosci|histori\w* (cpu|ram|gpu|procesow)",
     "name": ("Activity Memory", "Activity Memory"),
     "what": ("Historia obciążenia CPU, RAM i GPU minuta po minucie, z procesami, które wtedy pracowały. Odpowiada na pytanie „co się działo wczoraj o 20:00”.",
              "CPU, RAM and GPU load minute by minute, with the processes that ran at the time. It answers \"what happened yesterday at 8 pm\"."),
     "where": ("Dashboard → wykres → Activity Memory.", "Dashboard → the chart → Activity Memory."),
     "nav": "Activity Memory"},
    {"id": "turbo", "rx": r"\bturbo\b|silnik turbo",
     "name": ("Turbo Boost", "Turbo Boost"),
     "what": ("Ustawiasz raz, a jeden przycisk włącza naraz: plan zasilania (MAX, domyślny albo eco), czyszczenie RAM (gdy wysoki albo co 5-60 min), usypianie wybranych aplikacji i zatrzymanie usług z profilu. "
              "Przed włączeniem widać, co dokładnie zrobi, a po włączeniu paragon RAM i procesora przed i po. Może włączać się sam przy starcie gry. Wyłączenie przywraca wszystko.",
              "Set it up once and one button turns on together: the power plan (MAX, default or eco), the RAM flush (when high or every 5-60 min), sleeping chosen apps and stopping the profile's services. "
              "Before a Launch you see exactly what it will do, after it a receipt of RAM and CPU before and after. It can turn on by itself when a game starts. Turning it off puts everything back."),
     "where": ("Dashboard → Turbo Boost → Configure, albo strona Turbo Boost.", "Dashboard → Turbo Boost → Configure, or the Turbo Boost page."),
     "nav": "Turbo Boost"},
    {"id": "process_guard", "rx": r"process ?guard|responsiveness ?guard|throttle ?guard",
     "name": ("Process Guard", "Process Guard"),
     "what": ("Przy prawdziwej presji na CPU obniża na chwilę priorytet procesów w tle. Nie rusza systemu, anti-cheatów ani aplikacji, której używasz; każda decyzja trafia do logu.",
              "Under real CPU pressure it lowers the priority of background processes for a while. It never touches the system, anti-cheats or the app you use; every decision is logged."),
     "where": ("Optymalizacja → Process Guard.", "Optimization → Process Guard."),
     "nav": "Optimization"},
    {"id": "hibernation", "rx": r"hibernac\w*|hibernation|usypia\w* aplikac",
     "name": ("App Hibernation", "App Hibernation"),
     "what": ("Usypia aplikacje, których nie używasz od ustalonej liczby minut, żeby oddały procesor i pamięć. Budzą się, gdy do nich wrócisz.",
              "Puts apps you have not used for a set number of minutes to sleep, so they give back CPU and memory. They wake up when you return."),
     "where": ("Optymalizacja → App Hibernation.", "Optimization → App Hibernation."),
     "nav": "Optimization"},
    {"id": "ram_flush", "rx": r"ram ?flush|flush ram|czyszczeni\w* (ram|pamieci)|paragon\w*",
     "name": ("RAM Flush", "RAM Flush"),
     "what": ("Oddaje systemowi pamięć, której programy nie używają (przycięcie working set). Po każdym czyszczeniu zostaje paragon: ile oddało i komu.",
              "Gives the system back memory programs are not using (working set trim). Each flush leaves a receipt: how much and from whom."),
     "where": ("Dashboard → FLUSH RAM, automatycznie: Optymalizacja → Auto RAM Flush.", "Dashboard → FLUSH RAM; automatic: Optimization → Auto RAM Flush."),
     "nav": "Optimization"},
    {"id": "upgrade_readiness", "rx": r"upgrade ?readiness|gotowosc\w* (do )?(rozbudowy|ulepszen)",
     "name": ("Upgrade Readiness", "Upgrade Readiness"),
     "what": ("Sprawdza, co pasuje do Twojej płyty: procesory, RAM, dyski, zasilacz, i co z tego da najwięcej przy Twoim sposobie używania.",
              "Checks what fits your board: CPUs, RAM, drives, power supply, and which of them helps most for the way you use the PC."),
     "where": ("Mój PC → Komponenty → UPGRADE READINESS przy części, albo Ctrl+K i „co pasuje”.", "My PC → Components → UPGRADE READINESS next to a part, or Ctrl+K and \"fits\"."),
     "nav": "Upgrade Readiness"},
    {"id": "pc_map", "rx": r"map\w* (pc|komputera|podzespolow|komponentow)|\bmapa\b",
     "name": ("Mapa PC", "PC Map"),
     "what": ("Płyta główna z podzespołami na swoich miejscach (gniazdo CPU, sloty RAM, PCIe, M.2), zasilacz i dyski obok; osobny widok laptopa. "
              "Kolory od zieleni do czerwieni według temperatury, teraz albo średnio z 7 dni. Najedź na część: model i liczby; "
              "kliknięcie CPU, GPU albo RAM otwiera ich historię.",
              "The motherboard with its parts in their places (CPU socket, RAM slots, PCIe, M.2), the PSU and drives beside it; a separate laptop view. "
              "Colours from green to red by temperature, now or as a 7-day average. Point at a part: its model and numbers; "
              "a click on the CPU, GPU or RAM opens its history."),
     "where": ("Mój PC → MAPA.", "My PC → MAP."),
     "nav": "My PC"},
    {"id": "stability", "rx": r"\bbenchmark\w*|test\w* stabilnosc\w*|stability test\w*|stres ?test\w*|stress ?test\w*|"
                              r"test\w* obciazen\w*|obciazeniow\w* test\w*",
     "name": ("Benchmark", "Benchmark"),
     "what": ("Testy obciążenia procesora, pamięci i karty (osobno także dysku). Dają punkty i pokazują, czy chłodzenie nadąża. Porównuję tylko z tym komputerem.",
              "Load tests of the processor, memory and card (the drive on its own). They give points and show whether the cooling keeps up. Compared only with this PC."),
     "where": ("Pasek boczny → Benchmark.", "Sidebar → Benchmark."),
     "nav": "Benchmark"},
    {"id": "startup_manager", "rx": r"startup ?manager|menedzer\w* autostartu|zakladk\w* autostart",
     "name": ("Autostart", "Startup Manager"),
     "what": ("Lista wszystkiego, co uruchamia się z Windows, z wpływem na start. Wpis wyłączasz jednym kliknięciem i możesz go przywrócić.",
              "Everything that starts with Windows, with its impact on boot. One click disables an entry and you can bring it back."),
     "where": ("Optymalizacja → Autostart.", "Optimization → Startup."),
     "nav": "Startup Manager"},
    {"id": "services_manager", "rx": r"services ?manager|menedzer\w* uslug|zakladk\w* uslug",
     "name": ("Usługi", "Services Manager"),
     "what": ("Usługi Windows z opisem po ludzku i oceną, które można bezpiecznie przełączyć na ręczne.",
              "Windows services with a plain description and which ones can safely be set to manual."),
     "where": ("Optymalizacja → Usługi.", "Optimization → Services."),
     "nav": "Services Manager"},
    {"id": "recent_events", "rx": r"recent ?events?|ostatnie zdarzeni\w*",
     "name": ("Recent Events", "Recent Events"),
     "what": ("Lista ostatnich zdarzeń: nagłe skoki obciążenia i okresy dużego obciążenia z nazwą gry.",
              "The latest events: sudden load spikes and busy stretches with the game's name."),
     "where": ("Monitoring & Learning → RECENT EVENTS.", "Monitoring & Learning → RECENT EVENTS."),
     "nav": "Learning Center"},
    {"id": "hck_labs", "rx": r"hck ?labs",
     "name": ("HCK_Labs", "HCK_Labs"),
     "what": ("Strona o projekcie: wersja, co nowego, statystyki Twojego używania i link do sprawdzenia aktualizacji.",
              "The project page: version, what is new, your usage statistics and a link to check for updates."),
     "where": ("Panel główny → HCK_Labs.", "Dashboard → HCK_Labs."),
     "nav": None},
]

_COMPILED = [(f, re.compile(f["rx"])) for f in FEATURES]


def find_feature(folded: str):
    for f, rx in _COMPILED:
        if rx.search(folded):
            return f
    return None


_JOKES_PL = [
    "Mój komputer ma tyle otwartych kart w przeglądarce, że RAM poprosił o urlop.",
    "Dlaczego procesor nigdy się nie spóźnia? Bo zawsze trzyma się zegara.",
    "Wentylator powiedział procesorowi: „spokojnie, ochłoń”. Procesor: „łatwo ci mówić, ty się tylko kręcisz”.",
    "Restart naprawia 90% problemów. Pozostałe 10% naprawia drugi restart.",
    "Karta graficzna i zasilacz poszły na randkę. Skończyło się na tym, że zasilacz płacił za wszystko.",
]
_JOKES_EN = [
    "My browser has so many tabs open that the RAM asked for a holiday.",
    "Why is the CPU never late? It always keeps to the clock.",
    "The fan told the CPU: \"chill out\". The CPU: \"easy for you to say, you just go round in circles\".",
    "A restart fixes 90% of problems. A second restart fixes the other 10%.",
]


class FeatureResponses:

    def _resp_feature_info(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt.intents.insight_rules import fold
        f = find_feature(fold(getattr(r, "raw_text", "") or ""))
        if f is None:
            return self._resp_app_capabilities(r, lang)
        i = 1 if lang == "en" else 0
        lines = [f"{self.PREFIX} {f['name'][i]}: {f['what'][i]}",
                 _t(lang, f"  Gdzie: {f['where'][0]}", f"  Where: {f['where'][1]}")]
        if f["id"] == "recent_events":
            lines += self._events_summary(lang)
        if f.get("nav"):
            lines.append(f"  [-> {f['nav']}]")
        if f.get("offer"):
            lines.append(f"§OFFER {f['offer']}")
        try:
            from hck_gpt.memory.session_memory import session_memory
            session_memory.note_reference("feature", f["id"], "feature_info")
        except Exception:
            pass
        return lines

    def _resp_app_capabilities(self, r: ParseResult, lang: str = "pl") -> List[str]:
        en = lang == "en"
        groups = [
            (("Na żywo", "Live"), ("process_center", "deepmonitor", "fan_dashboard", "overlay")),
            (("Historia i nauka", "History and learning"), ("activity_memory", "learning", "observation")),
            (("Przyspieszanie", "Speeding up"), ("turbo", "ram_flush", "cleanup", "startup_manager", "process_guard")),
            (("Sprzęt", "Hardware"), ("health_report", "pc_map", "upgrade_readiness", "stability")),
        ]
        by_id = {f["id"]: f for f in FEATURES}
        lines = [_t(lang, f"{self.PREFIX} Co możesz robić w PC Workman:", f"{self.PREFIX} What you can do in PC Workman:")]
        for (title, ids) in groups:
            lines.append(f"§STEP {title[1 if en else 0]}")
            for fid in ids:
                f = by_id[fid]
                short = f["what"][1 if en else 0].split(". ")[0].rstrip(".")
                lines.append(f"  · {f['name'][1 if en else 0]}: {short}." + (f" [-> {f['nav']}]" if f.get("nav") else ""))
        lines.append(_t(lang, "  Mnie możesz pytać o wszystko z tej listy, np. „czym jest DeepMonitor” albo „zoptymalizuj komputer”.",
                        "  You can ask me about anything on this list, e.g. \"what is DeepMonitor\" or \"optimize my pc\"."))
        return lines

    def _events_summary(self, lang: str) -> List[str]:
        try:
            from hck_stats_engine.query_api import query_api
            ev = query_api.get_events(start_ts=time.time() - 86400, limit=200) or []
        except Exception:
            ev = []
        if not ev:
            return []
        n = {}
        for e in ev:
            if e.get("event_type") == "shutdown":
                continue        # bookkeeping, hidden from the list as well
            n[e.get("event_type")] = n.get(e.get("event_type"), 0) + 1
        if not n:
            return [_t(lang, "  Z ostatnich 24 h: nic poza zwykłą pracą.", "  Last 24 h: nothing beyond normal work.")]
        names = {"shutdown": ("zamknięcia programu", "program shutdowns"),
                 "load_period": ("okresy dużego obciążenia", "busy stretches"),
                 "spike": ("nagłe skoki", "sudden spikes"),
                 "anomaly": ("odchylenia od normy", "anomalies")}
        i = 1 if lang == "en" else 0
        parts = [f"{names.get(k, (k, k))[i]} {v}" for k, v in sorted(n.items(), key=lambda kv: -kv[1])]
        out = [_t(lang, "  Z ostatnich 24 h: " + ", ".join(parts) + ".", "  Last 24 h: " + ", ".join(parts) + ".")]
        if n.get("load_period"):
            out.append(_t(lang, "  Okres dużego obciążenia to zwykle granie albo render: to zapis, nie alarm.",
                          "  A busy stretch is usually gaming or rendering: a record, not an alarm."))
        return out

    def _resp_recent_events(self, r: ParseResult, lang: str = "pl") -> List[str]:
        r.raw_text = "recent events"
        return self._resp_feature_info(r, lang)

    # _resp_network_slow: the network guide answers it now, tested first (r_network.py, 2026-11-20)

    def _resp_gpu_overclock(self, r: ParseResult, lang: str = "pl") -> List[str]:
        gpu = ""
        try:
            from hck_gpt.data.live_sensors import get as _ls_get
            gpu = str(_ls_get("gpu_name", "") or "")
        except Exception:
            gpu = ""
        lines = [_t(lang, f"{self.PREFIX} Kartę graficzną" + (f" ({gpu})" if gpu else "") + " da się podkręcić, bez BIOS-u, z poziomu Windows.",
                    f"{self.PREFIX} The graphics card" + (f" ({gpu})" if gpu else "") + " can be overclocked from Windows, no BIOS needed.")]
        lines += [
            _t(lang, "  · Narzędzie: MSI Afterburner (darmowe, działa z każdą marką karty). NVIDIA App ma też automatyczne strojenie.",
               "  · Tool: MSI Afterburner (free, works with any card brand). The NVIDIA App also has automatic tuning."),
            _t(lang, "  · Zacznij od +50 do +100 MHz rdzenia, sprawdź w grze 15 minut, potem dokładaj po 25 MHz. Pamięć osobno, krokami po 100 MHz.",
               "  · Start with +50 to +100 MHz on the core, test 15 minutes in a game, then add 25 MHz at a time. Memory separately, 100 MHz steps."),
            _t(lang, "  · Typowy zysk to kilka procent FPS. Artefakty, zawieszenia albo wyjście gry do pulpitu oznaczają, że trzeba cofnąć krok.",
                "  · The usual gain is a few percent FPS. Artifacts, freezes or the game crashing to desktop mean one step back."),
        ]
        lines += self._gpu_room(lang)
        lines += [
            _t(lang, "  W zakładce Overclock jest „Przed i po”: nagraj minutę gry przed zmianą i po niej, a zobaczysz, czy było warto.",
                "  The Overclock page has Before and after: record a minute of a game before the change and after it, and see if it was worth it."),
            "  [-> Overclock]",
        ]
        return lines

    @staticmethod
    def _gpu_room(lang: str) -> List[str]:
        """What this card itself says: its power range, and what holds its
        clock according to the clock map. Nothing when it does not say."""
        out = []
        try:
            from core import clock_map, gpu_limits
            g = gpu_limits.read()
            now, lo, hi = g.get("power"), g.get("power_min"), g.get("power_max")
            if now and lo and hi:
                room = hi > now + 1
                out.append(_t(lang, f"  · Twoja karta: limit mocy {now:.0f} W, suwak rusza się od {lo:.0f} do {hi:.0f} W" + (". Jest miejsce w górę." if room else ", czyli stoi najwyżej."),
                              f"  · Your card: the power limit is {now:.0f} W, the slider goes from {lo:.0f} to {hi:.0f} W" + (". There is room above." if room else ", so it is at the highest.")))
            f = clock_map.facts(clock_map.view("gpu"))
            share = round(100 * f.get("limited", 0))
            if share >= 30 and f.get("why") == "power":
                out.append(_t(lang, f"  · Przez {share}% czasu pod obciążeniem trzyma ją limit mocy. Tu więcej da niższe napięcie (undervolt) niż wyższy zegar.",
                              f"  · For {share}% of the time under load the power limit holds it. A lower voltage (undervolt) gives more here than a higher clock."))
            elif share >= 10 and f.get("why") in ("thermal", "hw"):
                out.append(_t(lang, f"  · Przez {share}% czasu pod obciążeniem zwalnia ją temperatura. Zacznij od chłodzenia.",
                              f"  · For {share}% of the time under load the heat slows it down. Start with the cooling."))
        except Exception:
            pass
        return out

    def _resp_undervolt(self, r: ParseResult, lang: str = "pl") -> List[str]:
        gpu = ""
        try:
            from hck_gpt.data.live_sensors import get as _ls_get
            gpu = str(_ls_get("gpu_name", "") or "")
        except Exception:
            pass
        tail = f" ({gpu})" if gpu else ""
        lines = [_t(lang, f"{self.PREFIX} Undervolt to ten sam zegar przy niższym napięciu. Karta{tail} grzeje się mniej i jest ciszej, a klatki zostają.",
                    f"{self.PREFIX} Undervolting is the same clock at a lower voltage. The card{tail} runs cooler and quieter, and the frames stay.")]
        lines += self._gpu_room(lang)
        if any(x in gpu.upper() for x in ("RADEON", "AMD")):
            lines += [_t(lang, "  1. AMD Adrenalin: Wydajność, Strojenie, tryb ręczny.", "  1. AMD Adrenalin: Performance, Tuning, manual mode."),
                      _t(lang, "  2. Włącz strojenie karty i zmniejszaj napięcie po 25 mV.", "  2. Turn on GPU tuning and lower the voltage 25 mV at a time.")]
        else:
            lines += [_t(lang, "  1. W MSI Afterburnerze naciśnij Ctrl+F: otworzy się krzywa napięcia i zegara.", "  1. In MSI Afterburner press Ctrl+F: the curve of voltage and clock opens."),
                      _t(lang, "  2. Zobacz, jaki zegar karta trzyma w grze. Znajdź na krzywej napięcie trochę niższe niż teraz i podnieś ten punkt do tego zegara.",
                         "  2. See which clock the card holds in a game. Find a voltage a little lower than now on the curve and raise that point to this clock."),
                      _t(lang, "  3. Wszystko na prawo od punktu ma być płaskie. Zatwierdź ptaszkiem.", "  3. Everything to the right of the point should be flat. Apply with the tick.")]
        lines += [
            _t(lang, "  Potem 30 minut gry. Zawieszenie albo artefakty znaczą: jeden krok napięcia w górę. Reset w programie cofa wszystko, sprzętu to nie uszkodzi.",
                "  Then 30 minutes of a game. A freeze or artifacts mean one step of voltage up. Reset in the program undoes it all, the hardware is safe."),
            _t(lang, "  Nie podaję gotowych miliwoltów: każda sztuka karty jest inna. Zakładka Overclock porówna nagranie przed i po.",
                "  I give no ready millivolts: every single card differs. The Overclock page compares a recording before and after."),
            "  [-> Overclock]",
        ]
        return lines

    def _resp_joke(self, r: ParseResult, lang: str = "pl") -> List[str]:
        pool = _JOKES_EN if lang == "en" else _JOKES_PL
        return [f"{self.PREFIX} {random.choice(pool)} 🙂"]
