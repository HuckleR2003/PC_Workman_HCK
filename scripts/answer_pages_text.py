"""Contents of the answer pages (EN, PL). Built by scripts/answer_pages.py.

Each page answers one question people really type, and the answer stands in
the first sentence. Every text is a pair (English, Polish). {P:/x/} links to
the same page in the reader's language.

Rule for numbers: a limit or a licence is written here only after it was read
on the maker's own page. CHECKED says when.
"""

CHECKED = ("19 December 2026", "19 grudnia 2026")

# ── maker limits, read on the maker's page on CHECKED ─────────────────────
# id, name, limit in °C, the maker's page, what was read there
CPU = [
    ("i12", "Intel Core 12th, 13th, 14th gen (desktop)", "Intel Core 12., 13. i 14. generacji (stacjonarny)", 100,
     "https://www.intel.com/content/www/us/en/products/sku/134587/intel-core-i512400f-processor-18m-cache-up-to-4-40-ghz/specifications.html", "i5-12400F, i9-14900K"),
    ("iu2", "Intel Core Ultra 200S (desktop)", "Intel Core Ultra 200S (stacjonarny)", 105,
     "https://www.intel.com/content/www/us/en/products/sku/241060/intel-core-ultra-9-processor-285k-36m-cache-up-to-5-70-ghz/specifications.html", "Ultra 9 285K"),
    ("r56", "AMD Ryzen 5 5600X", "AMD Ryzen 5 5600X", 95, "https://www.amd.com/en/products/processors/desktops/ryzen/5000-series/amd-ryzen-5-5600x.html", "5600X"),
    ("r58", "AMD Ryzen 7 5800X, 5800X3D, Ryzen 9 5900X", "AMD Ryzen 7 5800X, 5800X3D, Ryzen 9 5900X", 90,
     "https://www.amd.com/en/products/processors/desktops/ryzen/5000-series/amd-ryzen-7-5800x.html", "5800X, 5800X3D, 5900X"),
    ("r7", "AMD Ryzen 7000 (7600, 7600X)", "AMD Ryzen 7000 (7600, 7600X)", 95, "https://www.amd.com/en/products/processors/desktops/ryzen/7000-series/amd-ryzen-5-7600x.html", "7600, 7600X"),
    ("r73", "AMD Ryzen 7 7800X3D", "AMD Ryzen 7 7800X3D", 89, "https://www.amd.com/en/products/processors/desktops/ryzen/7000-series/amd-ryzen-7-7800x3d.html", "7800X3D"),
    ("r9", "AMD Ryzen 9000 (9600X, 9800X3D, 9950X3D)", "AMD Ryzen 9000 (9600X, 9800X3D, 9950X3D)", 95,
     "https://www.amd.com/en/products/processors/desktops/ryzen/9000-series/amd-ryzen-7-9800x3d.html", "9600X, 9800X3D, 9950X3D"),
]
GPU = [
    ("g5090", "GeForce RTX 5090", "GeForce RTX 5090", 90, "https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5090/", "5090"),
    ("g5080", "GeForce RTX 5080, 5070 Ti", "GeForce RTX 5080, 5070 Ti", 88, "https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5080/", "5080, 5070 Ti"),
    ("g5070", "GeForce RTX 5070", "GeForce RTX 5070", 85, "https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5070-family/", "5070"),
    ("g5060t", "GeForce RTX 5060 Ti, 5050", "GeForce RTX 5060 Ti, 5050", 87, "https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5060-family/", "5060 Ti, 5050"),
    ("g5060", "GeForce RTX 5060", "GeForce RTX 5060", 89, "https://www.nvidia.com/en-us/geforce/graphics-cards/50-series/rtx-5060-family/", "5060"),
    ("g40", "GeForce RTX 40 (4060 to 4090)", "GeForce RTX 40 (od 4060 do 4090)", 90, "https://www.nvidia.com/en-us/geforce/graphics-cards/40-series/rtx-4070-family/", "4060, 4060 Ti, 4070, 4080, 4090"),
    ("g30", "GeForce RTX 30 (3050 to 3090)", "GeForce RTX 30 (od 3050 do 3090)", 93, "https://www.nvidia.com/en-us/geforce/graphics-cards/30-series/rtx-3050/", "3050, 3060, 3070, 3080, 3090"),
]
SSD = [("s990", "NVMe SSD (Samsung 990 PRO and similar)", "Dysk SSD NVMe (Samsung 990 PRO i podobne)", 70,
        "https://download.semiconductor.samsung.com/resources/data-sheet/Samsung_NVMe_SSD_990_PRO_Datasheet_Rev.1.0_10129514072296.pdf", "990 PRO")]
OTHER = {"cpu": ("Another processor or not sure", "Inny procesor albo nie wiem", 95),
         "gpu": ("Another card (Radeon, Arc, older GeForce) or not sure", "Inna karta (Radeon, Arc, starszy GeForce) albo nie wiem", 90)}

# ranges per kind of work, °C: desktop. The processor rows are the ones of the CPU temperature guide.
RANGE = {"cpu": {"idle": (30, 45), "light": (40, 55), "office": (55, 70), "heavy": (65, 85), "game": (60, 80)},
         "gpu": {"idle": (30, 55), "light": (35, 60), "office": (40, 65), "heavy": (60, 83), "game": (60, 83)},
         "ssd": {"idle": (30, 50), "light": (30, 55), "office": (35, 58), "heavy": (45, 68), "game": (35, 60)}}
LAPTOP = {"cpu": (8, 15), "gpu": (5, 4), "ssd": (3, 5)}
WORK = [("idle", "Nothing, the desktop", "Nic, sam pulpit"), ("light", "Browsing, a film", "Przeglądanie, film"), ("office", "Many programs at once", "Wiele programów naraz"),
        ("game", "A game", "Gra"), ("heavy", "Rendering, a long full load", "Renderowanie, długie pełne obciążenie")]


def limits_table(i):
    head = (("Part", "Maker's limit", "Read on the page for"), ("Część", "Limit producenta", "Odczytane na stronie"))[i]
    rows = "".join(f'<tr><td>{r[1 + i]}</td><td><b>{r[3]} °C</b></td><td><a href="{r[4]}" target="_blank" rel="noopener">{r[5]} ↗</a></td></tr>' for r in CPU + GPU + SSD)
    return f'<div class="ft-table-wrap"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table></div>'


def ranges_table(i):
    head = (("What the PC is doing", "Processor", "Graphics card", "NVMe SSD"), ("Co robi komputer", "Procesor", "Karta graficzna", "Dysk SSD NVMe"))[i]
    sep = (" to ", " do ")[i]
    rows = "".join("<tr><td>" + w[1 + i] + "</td>" + "".join(f"<td>{RANGE[k][w[0]][0]}{sep}{RANGE[k][w[0]][1]} °C</td>" for k in ("cpu", "gpu", "ssd")) + "</tr>" for w in WORK)
    return f'<div class="ft-table-wrap"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table></div>'


PAGES = {}

# ── is my temperature normal ──────────────────────────────────────────────
PAGES["guides/is-my-temperature-normal"] = dict(
    kind="tool",
    crumb=("Is my temperature normal?", "Czy moja temperatura jest normalna?"),
    badge=("Check it here &middot; Temperatures", "Sprawdź tutaj &middot; Temperatury"),
    title=("Is My CPU, GPU or SSD Temperature Normal? Check It Here", "Czy temperatura procesora, karty i dysku jest normalna?"),
    h1=("Is my temperature normal?", "Czy moja temperatura jest normalna?"),
    desc=("Type the temperature of your processor, graphics card or SSD and what the PC is doing. You get a verdict, the maker's limit and one next step.",
          "Wpisz temperaturę procesora, karty albo dysku SSD i to, co robi komputer. Dostaniesz ocenę, limit producenta i jeden następny krok."),
    keywords=("is my CPU temperature normal, is 80 degrees hot for a CPU, is 85 C too hot for a GPU, normal GPU temperature gaming, normal SSD temperature, CPU temperature checker",
              "czy temperatura procesora jest normalna, czy 80 stopni to dużo, temperatura karty graficznej w grach, normalna temperatura dysku ssd"),
    tagline=("The same 80 °C is fine in a game and a warning on an empty desktop. Say what the PC is doing and get the answer for that.",
             "Te same 80 °C to norma w grze i ostrzeżenie na pustym pulpicie. Powiedz, co robi komputer, a dostaniesz odpowiedź na to."),
    quick=("It depends on what the PC is doing. On a desktop, a processor at 60 to 80 °C in a game and 30 to 45 °C with nothing open is typical, a graphics card at 60 to 83 °C in a game is typical, and an NVMe drive should stay below 70 °C. Laptops run warmer. The makers' own limits are between 85 and 105 °C, and near them the part slows itself down to stay safe.",
           "To zależy od tego, co robi komputer. W stacjonarnym typowe jest 60 do 80 °C na procesorze w grze i 30 do 45 °C, gdy nic nie jest otwarte, 60 do 83 °C na karcie graficznej w grze, a dysk NVMe powinien trzymać się poniżej 70 °C. Laptopy są cieplejsze. Limity producentów leżą między 85 a 105 °C i blisko nich część sama zwalnia, żeby się chronić."),
    sections=[
        ("check", "Check your number", "Sprawdź swoją liczbę", "{TEMP}", "{TEMP}"),
        ("ranges", "Typical temperatures by what the PC is doing", "Typowe temperatury zależnie od pracy",
         "<p>Desktop with air cooling. For a laptop add about 8 to 15 °C to the processor.</p>{RANGES}<p>The processor rows are the ones from <a href=\"{P:/guides/normal-cpu-temperature/}\">What is a normal CPU temperature</a>. The card and the drive rows are our guide values, on purpose wider than one PC. On mine, an RTX 3050 learned as 39 to 56 °C at idle and 59 to 72 °C in games, so a card that reached 83 °C there would already mean something, although the table calls it typical.</p>",
         "<p>Komputer stacjonarny z chłodzeniem powietrzem. Dla laptopa dolicz do procesora około 8 do 15 °C.</p>{RANGES}<p>Wiersze procesora pochodzą z poradnika <a href=\"{P:/guides/normal-cpu-temperature/}\">Jaka temperatura procesora jest normalna</a>. Wiersze karty i dysku to nasze wartości orientacyjne, celowo szersze niż dla jednego komputera. U mnie RTX 3050 ma wyuczone 39 do 56 °C w spoczynku i 59 do 72 °C w grach, więc 83 °C już by coś znaczyło, choć tabela nazywa to typowym.</p>"),
        ("limits", "The limits set by the makers", "Limity podane przez producentów",
         "<p>This is the temperature at which the part starts protecting itself, not the one it should live at. Each number was read on the maker's own page on {CHECKED}. Cards from other brands can have a lower limit set by the brand.</p>{LIMITS}<p>For Radeon cards we found no limit on AMD's product page (checked on the RX 7800 XT), so the tool uses a careful 90 °C there. Intel says that for most of its processors the limit is <a href=\"https://www.intel.com/content/www/us/en/support/articles/000005597/processors.html\" target=\"_blank\" rel=\"noopener\">usually between 100 and 110 °C ↗</a>.</p>",
         "<p>To temperatura, przy której część zaczyna się chronić, a nie ta, w której ma pracować. Każda liczba została odczytana na stronie producenta {CHECKED}. Karty innych marek mogą mieć niższy limit ustawiony przez markę.</p>{LIMITS}<p>Dla kart Radeon nie znaleźliśmy limitu na stronie produktu AMD (sprawdzone na RX 7800 XT), więc narzędzie przyjmuje tam ostrożne 90 °C. Intel podaje, że dla większości jego procesorów limit leży <a href=\"https://www.intel.com/content/www/us/en/support/articles/000005597/processors.html\" target=\"_blank\" rel=\"noopener\">zwykle między 100 a 110 °C ↗</a>.</p>"),
        ("read", "Where to read the temperature", "Gdzie odczytać temperaturę",
         "<ul><li><b>Graphics card:</b> Ctrl+Shift+Esc, Performance, GPU. Windows shows it without any program.</li><li><b>SSD:</b> Settings, System, Storage, Advanced storage settings, Disks and volumes, Properties of the drive. Most NVMe drives show a temperature there.</li><li><b>Processor:</b> Windows does not show it. Use <a href=\"{P:/download/}\">PC Workman</a> with LibreHardwareMonitor, or HWiNFO. On Intel look at CPU Package, on Ryzen at Tctl/Tdie.</li></ul><p>A reading of 0, 127 or a number that never moves is a wrong sensor, not a hot part.</p>",
         "<ul><li><b>Karta graficzna:</b> Ctrl+Shift+Esc, Wydajność, GPU. Windows pokazuje ją bez żadnego programu.</li><li><b>Dysk SSD:</b> Ustawienia, System, Pamięć, Zaawansowane ustawienia magazynu, Dyski i woluminy, Właściwości dysku. Większość dysków NVMe pokazuje tam temperaturę.</li><li><b>Procesor:</b> Windows jej nie pokazuje. Użyj <a href=\"{P:/download/}\">PC Workmana</a> z LibreHardwareMonitor albo HWiNFO. Na Intelu patrz na CPU Package, na Ryzenie na Tctl/Tdie.</li></ul><p>Odczyt 0, 127 albo liczba, która nigdy się nie rusza, to zły czujnik, a nie gorąca część.</p>"),
        ("better", "What is better than any table", "Co jest lepsze niż każda tabela",
         "<p>Your own history. A clean PC is very predictable: the same game in the same room gives almost the same number every week. So the useful question is not \"is 78 °C a lot\" but \"why is it 78 °C when it was 69 °C in autumn\". That is dust, a tired fan or dry paste, and it shows months before the PC starts slowing down.</p><p>PC Workman learns this range for your PC, separately for idle, light, medium and heavy work and for games, and warns when a reading leaves it. <a href=\"{P:/features/learning/}\">How the learning works</a>.</p>",
         "<p>Twoja własna historia. Czysty komputer jest bardzo przewidywalny: ta sama gra w tym samym pokoju daje co tydzień prawie tę samą liczbę. Dlatego pytanie nie brzmi „czy 78 °C to dużo”, tylko „dlaczego 78 °C, skoro jesienią było 69 °C”. To kurz, zmęczony wentylator albo wyschnięta pasta, i widać to na wiele miesięcy przed tym, jak komputer zacznie zwalniać.</p><p>PC Workman uczy się tego zakresu na Twoim komputerze, osobno dla spoczynku, lekkiej, średniej i ciężkiej pracy oraz dla gier, i ostrzega, gdy odczyt z niego wychodzi. <a href=\"{P:/features/learning/}\">Jak działa nauka</a>.</p>"),
    ],
    faq=[("Is 80 °C too hot for a CPU?", "In a game or under full load, usually not: makers set the limit between 89 and 105 °C. With nothing open, yes: something is working in the background, or the cooler is not doing its job.",
          "Czy 80 °C to za dużo dla procesora?", "W grze albo przy pełnym obciążeniu zwykle nie: producenci ustawiają limit między 89 a 105 °C. Gdy nic nie jest otwarte, tak: coś pracuje w tle albo chłodzenie nie daje rady."),
         ("Is 85 °C too hot for a graphics card?", "It is warm, but below the limit of most cards. NVIDIA lists 85 °C for the RTX 5070, 90 °C for the RTX 40 series and 93 °C for most of the RTX 30 series. If it used to be 75 °C in the same game, clean the card.",
          "Czy 85 °C to za dużo dla karty graficznej?", "To ciepło, ale poniżej limitu większości kart. NVIDIA podaje 85 °C dla RTX 5070, 90 °C dla serii RTX 40 i 93 °C dla większości serii RTX 30. Jeśli w tej samej grze było kiedyś 75 °C, wyczyść kartę."),
         ("What SSD temperature is too high?", "Samsung gives 0 to 70 °C as the working range of the 990 PRO. Close to 70 °C an NVMe drive slows down to cool off. A heatsink or a bit of air usually fixes it.",
          "Jaka temperatura dysku SSD jest za wysoka?", "Samsung podaje dla 990 PRO zakres pracy od 0 do 70 °C. Blisko 70 °C dysk NVMe zwalnia, żeby ostygnąć. Zwykle wystarcza radiator albo trochę powietrza."),
         ("Can a high temperature break my PC?", "The part slows down and then switches the PC off long before damage from one hot day. Years spent at the limit are another matter: the fans wear out, the paste dries and the PC is slower than it should be.",
          "Czy wysoka temperatura zepsuje komputer?", "Część najpierw zwalnia, a potem wyłącza komputer, na długo zanim zaszkodzi jej jeden gorący dzień. Lata spędzone przy limicie to co innego: wentylatory się zużywają, pasta schnie, a komputer jest wolniejszy, niż powinien."),
         ("Does this page save what I type?", "No. The comparison runs in your browser, nothing is sent and nothing is stored.",
          "Czy ta strona zapisuje to, co wpisuję?", "Nie. Porównanie działa w Twojej przeglądarce, nic nie jest wysyłane ani zapisywane.")],
    related=[("/guides/normal-cpu-temperature/", "Processor step by step: 20 fixes", "Procesor krok po kroku: 20 sposobów"), ("/guides/gpu-dying-or-driver/", "Graphics card step by step: 20 fixes", "Karta graficzna krok po kroku: 20 sposobów"),
             ("/guides/is-my-ssd-dying-drive-health/", "Is my SSD dying?", "Czy mój dysk SSD umiera?"), ("/guides/why-are-my-pc-fans-so-loud/", "Why are my fans so loud?", "Dlaczego wentylatory są głośne?"),
             ("/guides/cpu-gpu-throttling-thermal-vs-power/", "Is heat slowing my PC down?", "Czy ciepło spowalnia mój komputer?")],
    quote=("This project started on a laptop that idled at 94 °C. After cleaning and fresh paste it was 61 °C.",
           "Ten projekt zaczął się na laptopie, który w spoczynku miał 94 °C. Po czyszczeniu i nowej paście było 61 °C."))

# ── the tools ─────────────────────────────────────────────────────────────
_T = [  # name, link, question, open source, history, note   (each text a pair)
    ("Task Manager", "", ("What is busy right now?", "Co jest teraz zajęte?"), ("Part of Windows", "Część Windows"), ("About a minute", "Około minuty"), ("Already on your PC. Start here.", "Masz go już w komputerze. Zacznij od niego.")),
    ("PC Workman", "{P:/}", ("What slowed it down an hour or a month ago, and is this number normal here?", "Co spowolniło go godzinę albo miesiąc temu i czy ta liczba jest tu normalna?"), ("Yes, GPL-3.0", "Tak, GPL-3.0"),
     ("By the minute for 7 days, by the hour for 90, by the day for good", "Co minutę przez 7 dni, co godzinę przez 90, co dzień na stałe"), ("Ours. Says what to do in plain words, offline.", "Nasz. Mówi zwykłymi słowami, co zrobić, offline.")),
    ("AppControl", "https://www.appcontrol.com/", ("Which program made that spike?", "Który program zrobił ten skok?"), ("No, proprietary", "Nie, zamknięty"), ("72 hours free, up to 30 days paid", "72 godziny za darmo, do 30 dni w płatnej"), ("A polished Task Manager with a past.", "Dopracowany Menedżer zadań z przeszłością.")),
    ("Process Explorer", "https://learn.microsoft.com/en-us/sysinternals/downloads/process-explorer", ("What exactly does this one program hold open?", "Co dokładnie trzyma ten jeden program?"), ("No, free from Microsoft", "Nie, darmowy od Microsoftu"), ("No", "Nie"), ("The deepest look at one process.", "Najgłębsze spojrzenie na jeden proces.")),
    ("System Informer", "https://github.com/winsiderss/systeminformer", ("The same, with open code", "To samo, z otwartym kodem"), ("Yes, MIT", "Tak, MIT"), ("While it runs", "Dopóki działa"), ("For people who know Windows well.", "Dla osób, które dobrze znają Windows.")),
    ("HWiNFO", "{P:/alternatives/hwinfo/}", ("What does every single sensor say?", "Co mówi każdy pojedynczy czujnik?"), ("No, free for personal use", "Nie, darmowy do użytku domowego"), ("A log you start yourself", "Zapis, który włączasz sam"), ("The reference for sensors.", "Wzorzec, jeśli chodzi o czujniki.")),
    ("LibreHardwareMonitor", "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor", ("Temperatures, fans and voltages", "Temperatury, wentylatory i napięcia"), ("Yes, MPL-2.0", "Tak, MPL-2.0"), ("No", "Nie"), ("Small and honest. PC Workman can read it.", "Mały i uczciwy. PC Workman potrafi go czytać.")),
    ("CapFrameX", "https://www.capframex.com/", ("Why does this game stutter?", "Dlaczego ta gra przycina?"), ("Yes, MIT", "Tak, MIT"), ("The runs you record", "Nagrane przejazdy"), ("Frame times, 1% lows, comparisons.", "Czasy klatek, 1% low, porównania.")),
    ("LatencyMon", "https://www.resplendence.com/latencymon", ("Which driver makes the sound crackle?", "Który sterownik psuje dźwięk?"), ("No, free Home edition", "Nie, darmowa wersja Home"), ("While it runs", "Dopóki działa"), ("Short freezes and crackling audio.", "Krótkie zacięcia i trzeszczący dźwięk.")),
    ("WizTree", "https://diskanalyzer.com/", ("What fills my drive?", "Co zajmuje mój dysk?"), ("No, free for personal use", "Nie, darmowy do użytku domowego"), ("No", "Nie"), ("Very fast on big drives.", "Bardzo szybki na dużych dyskach.")),
]


def tools_table(i):
    head = (("Program", "The question it answers", "Open source", "Remembers", "In one line"), ("Program", "Pytanie, na które odpowiada", "Otwarty kod", "Pamięta", "Jednym zdaniem"))[i]
    def name(t):
        if not t[1]:
            return f"<b>{t[0]}</b>"
        out = t[1].startswith("http")
        return f'<a href="{t[1]}"{" target=" + chr(34) + "_blank" + chr(34) + " rel=" + chr(34) + "noopener" + chr(34) if out else ""}><b>{t[0]}</b>{" ↗" if out else ""}</a>'
    rows = "".join(f"<tr><td>{name(t)}</td>" + "".join(f"<td>{t[k][i]}</td>" for k in (2, 3, 4, 5)) + "</tr>" for t in _T)
    return f'<div class="ft-table-wrap"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table></div>'


PAGES["guides/best-free-tools-to-find-out-why-your-pc-is-slow"] = dict(
    kind="guide",
    crumb=("Best free tools for a slow PC", "Najlepsze darmowe programy na wolny PC"),
    badge=("Guide &middot; Comparison", "Poradnik &middot; Porównanie"),
    title=("Best Free Tools to Find Out Why Your PC Is Slow (2026)", "Czym sprawdzić, dlaczego komputer jest wolny (2026)"),
    h1=("The best free tools to find out why your PC is slow", "Najlepsze darmowe programy, które pokażą, dlaczego komputer jest wolny"),
    desc=("Ten free Windows tools, each matched to the question it answers: what is slow now, what was slow an hour ago, what stutters, what overheats. Open source marked.",
          "Dziesięć darmowych programów dla Windows, każdy do innego pytania: co zwalnia teraz, co zwalniało godzinę temu, co przycina, co się grzeje. Otwarty kod oznaczony."),
    keywords=("why is my PC slow tool, best free PC monitoring software, open source Windows system monitor, program that shows what slowed down my PC, Task Manager with history, AppControl alternative open source",
              "program do sprawdzenia dlaczego komputer jest wolny, darmowy monitor systemu windows, menedżer zadań z historią, program open source do monitorowania komputera"),
    tagline=("There is no single best one. There is a best one for the question you have, and for two of these questions Windows already gives you the answer.",
             "Nie ma jednego najlepszego. Jest najlepszy do Twojego pytania, a na dwa z tych pytań Windows odpowiada już sam."),
    quick=("If the PC is slow right now, open Task Manager. If it was slow an hour or a week ago, you need a program that keeps history: PC Workman (open source, keeps months) or AppControl (72 hours in the free version). For sensors use HWiNFO or LibreHardwareMonitor, for stutter in games CapFrameX, for crackling sound LatencyMon, for a full drive WizTree. All of them are free at home.",
           "Jeśli komputer jest wolny teraz, otwórz Menedżera zadań. Jeśli był wolny godzinę albo tydzień temu, potrzebujesz programu z historią: PC Workman (otwarty kod, pamięta miesiące) albo AppControl (72 godziny w darmowej wersji). Do czujników HWiNFO albo LibreHardwareMonitor, do przycinania w grach CapFrameX, do trzeszczącego dźwięku LatencyMon, do pełnego dysku WizTree. W domu wszystkie są darmowe."),
    sections=[
        ("table", "Ten tools, ten questions", "Dziesięć programów, dziesięć pytań",
         "<p><b>Who writes this:</b> I make PC Workman, so read my opinion of it with that in mind. The facts about the other programs come from their own pages, read on {CHECKED}, and nobody paid to be here.</p>{TOOLS}",
         "<p><b>Kto to pisze:</b> jestem autorem PC Workmana, więc moją opinię o nim czytaj z tą wiedzą. Fakty o pozostałych programach pochodzą z ich własnych stron, odczytanych {CHECKED}, i nikt nie zapłacił, żeby tu być.</p>{TOOLS}"),
        ("now", "It is slow right now", "Jest wolny w tej chwili",
         "<ol><li>Press <b>Ctrl+Shift+Esc</b> and look at the top of the Processes tab. Four columns: CPU, Memory, Disk, Network. One of them near 100% is your suspect.</li><li>Click the name of that column. The program on top is the first one to ask about: <a href=\"{P:/guides/what-is-this-process/}\">what is this process</a>.</li><li>Nothing near 100% and still slow? Then the PC is waiting, not working: <a href=\"{P:/guides/pc-slow-but-task-manager-looks-normal/}\">slow, but Task Manager looks normal</a>.</li></ol>",
         "<ol><li>Naciśnij <b>Ctrl+Shift+Esc</b> i spójrz na górę karty Procesy. Cztery kolumny: procesor, pamięć, dysk, sieć. Ta blisko 100% to Twój podejrzany.</li><li>Kliknij nazwę tej kolumny. Program na górze to pierwszy, o który warto zapytać: <a href=\"{P:/guides/what-is-this-process/}\">co to za proces</a>.</li><li>Nic nie jest blisko 100%, a i tak jest wolno? Wtedy komputer czeka, a nie pracuje: <a href=\"{P:/guides/pc-slow-but-task-manager-looks-normal/}\">wolny, choć Menedżer zadań wygląda dobrze</a>.</li></ol>"),
        ("past", "It was slow, and now it is fine", "Był wolny, a teraz jest dobrze",
         "<p>This is the most common case, and the one Task Manager cannot help with: by the time you open it, the moment is gone. You need something that was already recording.</p><ul><li><b>PC Workman</b> writes down processor, memory, graphics card and temperatures with the programs behind them. You go back to 21:00 yesterday and see who it was. It also compares the number with what is normal for that PC, and says it in words.</li><li><b>AppControl</b> shows the same kind of past in a very tidy window. The free version remembers 72 hours.</li><li><b>Windows itself</b> keeps one useful list: press Win, type <b>reliability</b> and open Reliability Monitor. Crashes and failed updates are there by day, for weeks back.</li></ul>",
         "<p>To najczęstszy przypadek i jedyny, w którym Menedżer zadań nie pomoże: zanim go otworzysz, chwila minęła. Potrzebny jest program, który już wtedy zapisywał.</p><ul><li><b>PC Workman</b> zapisuje procesor, pamięć, kartę graficzną i temperatury razem z programami, które za nimi stoją. Wracasz do wczorajszej 21:00 i widzisz, kto to był. Porównuje też liczbę z tym, co jest normalne dla tego komputera, i mówi to słowami.</li><li><b>AppControl</b> pokazuje podobną przeszłość w bardzo schludnym oknie. Darmowa wersja pamięta 72 godziny.</li><li><b>Sam Windows</b> trzyma jedną przydatną listę: naciśnij Win, wpisz <b>niezawodność</b> i otwórz Monitor niezawodności. Są tam awarie i nieudane aktualizacje, dzień po dniu, na tygodnie wstecz.</li></ul>"),
        ("game", "Only games are slow", "Wolne są tylko gry",
         "<p>Average FPS hides the problem. <b>CapFrameX</b> records every frame, so you see the 1% lows and the exact second of a stutter. Then ask what held the game back: the card, the processor, memory or heat. Low use of the card with one full processor core is the processor; a card at 97% or more is the card. More: <a href=\"{P:/guides/game-stutters-high-fps-frame-time/}\">high FPS and the game still stutters</a>.</p>",
         "<p>Średnia liczba klatek ukrywa problem. <b>CapFrameX</b> nagrywa każdą klatkę, więc widzisz 1% low i dokładną sekundę przycięcia. Potem zapytaj, co hamowało grę: karta, procesor, pamięć czy ciepło. Mało zajęta karta i jeden pełny rdzeń to procesor, karta na 97% i więcej to karta. Więcej: <a href=\"{P:/guides/game-stutters-high-fps-frame-time/}\">dużo klatek, a gra i tak przycina</a>.</p>"),
        ("open", "Only open source, please", "Tylko z otwartym kodem",
         "<p>Four programs from the table have public code and a free licence: <b>PC Workman</b> (GPL-3.0), <b>LibreHardwareMonitor</b> (MPL-2.0), <b>CapFrameX</b> (MIT) and <b>System Informer</b> (MIT). Together they cover history and explanations, sensors, games and single processes. LibreHardwareMonitor and PC Workman also work as a pair: the first reads the chips on the board, the second remembers what they said.</p>",
         "<p>Cztery programy z tabeli mają publiczny kod i wolną licencję: <b>PC Workman</b> (GPL-3.0), <b>LibreHardwareMonitor</b> (MPL-2.0), <b>CapFrameX</b> (MIT) i <b>System Informer</b> (MIT). Razem obejmują historię i wyjaśnienia, czujniki, gry i pojedyncze procesy. LibreHardwareMonitor i PC Workman działają też w parze: pierwszy czyta układy na płycie, drugi pamięta, co powiedziały.</p>"),
        ("not", "When PC Workman is the wrong choice", "Kiedy PC Workman to zły wybór",
         "<ul><li>You need every sensor of the board, or a log every second: take <b>HWiNFO</b>.</li><li>You want to know which file or key one program holds open: <b>Process Explorer</b>.</li><li>You test graphics cards and need frame times to the millisecond: <b>CapFrameX</b>.</li><li>You have macOS or Linux: PC Workman works on Windows 10 and 11 only.</li><li>You installed it a minute ago and ask about last week. It cannot know what happened before it arrived.</li></ul>",
         "<ul><li>Potrzebujesz każdego czujnika płyty albo zapisu co sekundę: weź <b>HWiNFO</b>.</li><li>Chcesz wiedzieć, który plik albo klucz trzyma jeden program: <b>Process Explorer</b>.</li><li>Testujesz karty graficzne i liczysz czasy klatek co do milisekundy: <b>CapFrameX</b>.</li><li>Masz macOS albo Linuksa: PC Workman działa tylko na Windows 10 i 11.</li><li>Masz go od minuty i pytasz o zeszły tydzień. Nie może wiedzieć, co było, zanim się pojawił.</li></ul>"),
        ("skip", "What to skip", "Czego nie brać",
         "<p>Registry cleaners, \"driver boosters\" and one-click speed-up buttons that show no numbers. If a program says the PC is faster, it should show memory, startup and processor use before and after. More on how to tell them apart: <a href=\"{P:/guides/are-pc-cleaners-safe/}\">are PC cleaners safe</a>.</p>",
         "<p>Czyścików rejestru, „przyspieszaczy sterowników” i przycisków, które przyspieszają jednym kliknięciem, ale nie pokazują liczb. Jeśli program mówi, że komputer jest szybszy, niech pokaże pamięć, autostart i procesor przed i po. Jak je odróżnić: <a href=\"{P:/guides/are-pc-cleaners-safe/}\">czy programy czyszczące są bezpieczne</a>.</p>"),
    ],
    faq=[("Is there a free, open-source program that explains why my PC is slow?", "Yes, PC Workman. It records processor, memory, graphics card and temperatures with the programs behind them, learns what is normal for your PC and answers in plain English or Polish, offline. Other open-source monitors, like LibreHardwareMonitor, show the readings and leave the explanation to you.",
          "Czy jest darmowy program z otwartym kodem, który wyjaśni, dlaczego mój komputer jest wolny?", "Tak, PC Workman. Zapisuje procesor, pamięć, kartę graficzną i temperatury razem z programami, które za nimi stoją, uczy się, co jest normalne dla Twojego komputera, i odpowiada zwykłymi słowami, po polsku albo angielsku, offline. Inne otwarte monitory, jak LibreHardwareMonitor, pokazują odczyty, a wyjaśnienie zostawiają Tobie."),
         ("Can I see what slowed my PC down an hour ago?", "Only with a program that was running then. PC Workman keeps every minute for 7 days and AppControl Free up to 72 hours. Task Manager shows about the last minute.",
          "Czy mogę zobaczyć, co spowolniło komputer godzinę temu?", "Tylko programem, który wtedy działał. PC Workman trzyma każdą minutę przez 7 dni, a darmowy AppControl do 72 godzin. Menedżer zadań pokazuje mniej więcej ostatnią minutę."),
         ("Is Task Manager enough?", "For a PC that is slow right now, very often yes. It cannot show the past, processor temperature, or whether a number is normal for your PC.",
          "Czy Menedżer zadań wystarczy?", "Gdy komputer jest wolny teraz, bardzo często tak. Nie pokaże przeszłości, temperatury procesora ani tego, czy liczba jest normalna dla Twojego komputera."),
         ("Do these programs slow the PC down themselves?", "Each takes a little. Open Task Manager, find the monitor on the list and look: a few percent of one core is fine for something that runs all day, more is not. PC Workman is in that list too, so you can check it.",
          "Czy te programy same nie spowalniają komputera?", "Każdy trochę bierze. Otwórz Menedżera zadań, znajdź monitor na liście i popatrz: kilka procent jednego rdzenia jest w porządku dla czegoś, co działa cały dzień, więcej już nie. PC Workman też jest na tej liście, więc możesz go sprawdzić."),
         ("Do I need an account for any of them?", "Not for PC Workman. Most of the others are also a plain download from the maker's page. Always take them from there, not from a download portal.",
          "Czy któryś wymaga konta?", "PC Workman nie. Większość pozostałych to też zwykłe pobranie ze strony producenta. Zawsze bierz je stamtąd, a nie z portalu z programami.")],
    related=[("/guides/pc-slow-but-task-manager-looks-normal/", "Slow, but Task Manager looks normal", "Wolny, choć Menedżer zadań wygląda dobrze"), ("/guides/why-is-my-ram-usage-so-high/", "Memory step by step: 20 fixes", "Pamięć krok po kroku: 20 sposobów"),
             ("/guides/is-my-temperature-normal/", "Is my temperature normal? Check it", "Czy moja temperatura jest normalna? Sprawdź"), ("/alternatives/", "PC Workman next to eight other programs", "PC Workman obok ośmiu innych programów"),
             ("/what-is-pc-workman/", "What is PC Workman: facts and limits", "Czym jest PC Workman: fakty i granice")],
    quote=("A good tool is the one that answers your question, also when it is not mine.",
           "Dobry program to ten, który odpowiada na Twoje pytanie, także wtedy, gdy nie jest mój."))

# ── the facts ─────────────────────────────────────────────────────────────
_F = [
    (("What it is", "Co to jest"), ("A free system monitor for Windows that keeps history, learns what is normal for one PC and explains it in words", "Darmowy monitor systemu dla Windows, który trzyma historię, uczy się, co jest normalne dla danego komputera, i wyjaśnia to słowami")),
    (("Made by", "Autor"), ("Marcin Firmuga, one developer from Poland, under the name HCK_Labs", "Marcin Firmuga, jeden programista z Polski, pod nazwą HCK_Labs")),
    (("Tested on", "Testowany na"), ("More than 1,900 automated tests, Windows 11 virtual machines and a real PC before every release from 2.0.0. <a href=\"{P:/how-pc-workman-is-tested/}\">How</a>", "Ponad 1900 testów automatycznych, maszyny wirtualne z Windows 11 i prawdziwy komputer przed każdym wydaniem od 2.0.0. <a href=\"{P:/how-pc-workman-is-tested/}\">Jak</a>")),
    (("Price", "Cena"), ("Free. No account, no ads, no paid version of this program", "Za darmo. Bez konta, bez reklam, bez płatnej wersji tego programu")),
    (("Licence", "Licencja"), ("GPL-3.0 (from version 1.9.3; earlier versions: MIT)", "GPL-3.0 (od wersji 1.9.3, wcześniejsze: MIT)")),
    (("Latest version", "Najnowsza wersja"), ("{VERSION}", "{VERSION}")),
    (("Works on", "Działa na"), ("Windows 10 and 11, 64-bit. Not on macOS or Linux", "Windows 10 i 11, 64-bitowe. Nie na macOS ani Linuksie")),
    (("Size", "Rozmiar"), ("About 50 MB to download, about 100 MB on the disk", "Około 50 MB do pobrania, około 100 MB na dysku")),
    (("Languages", "Języki"), ("English and Polish, the program and the assistant", "Angielski i polski, program i asystent")),
    (("Administrator", "Uprawnienia administratora"), ("Not needed for monitoring. Asked for only by single actions that change Windows", "Do monitorowania niepotrzebne. Proszą o nie tylko pojedyncze akcje, które zmieniają Windows")),
    (("Internet", "Internet"), ("Not needed. A small anonymous note about the hardware is on by default, and one switch turns it off", "Niepotrzebny. Mała anonimowa notka o sprzęcie jest domyślnie włączona, a jeden przełącznik ją wyłącza")),
    (("The assistant", "Asystent"), ("hck_GPT: 335 kinds of questions, offline, from rules and a small model trained for this job. Not ChatGPT, no cloud", "hck_GPT: 335 rodzajów pytań, offline, z reguł i małego modelu wytrenowanego do tego zadania. To nie ChatGPT, bez chmury")),
    (("First public version", "Pierwsza publiczna wersja"), ("1.0.0, 27 October 2025", "1.0.0, 27 października 2025")),
    (("Where to get it", "Skąd pobrać"), ("<a href=\"https://apps.microsoft.com/detail/9PGW6WS2N50V\" target=\"_blank\" rel=\"noopener\">Microsoft Store ↗</a>, <a href=\"https://github.com/HuckleR2003/PC_Workman_HCK/releases\" target=\"_blank\" rel=\"noopener\">GitHub ↗</a>, <a href=\"https://sourceforge.net/projects/pc-workman-hck/\" target=\"_blank\" rel=\"noopener\">SourceForge ↗</a>. Nowhere else",
                                            "<a href=\"https://apps.microsoft.com/detail/9PGW6WS2N50V\" target=\"_blank\" rel=\"noopener\">Microsoft Store ↗</a>, <a href=\"https://github.com/HuckleR2003/PC_Workman_HCK/releases\" target=\"_blank\" rel=\"noopener\">GitHub ↗</a>, <a href=\"https://sourceforge.net/projects/pc-workman-hck/\" target=\"_blank\" rel=\"noopener\">SourceForge ↗</a>. Nigdzie indziej")),
]
_Q = [
    (("Why is my PC slow?", "Dlaczego komputer jest wolny?"), ("The programs behind the load, now and back in time", "Programy stojące za obciążeniem, teraz i wstecz"), "/features/time-travel/", ("Activity Memory", "Pamięć aktywności")),
    (("Is this temperature normal for my PC?", "Czy ta temperatura jest normalna dla mojego PC?"), ("A range learned on this PC, separately for each kind of work", "Zakres wyuczony na tym komputerze, osobno dla każdego rodzaju pracy"), "/features/learning/", ("Monitoring & Learning", "Monitoring i nauka")),
    (("Is my PC healthy, and what comes first?", "Czy komputer jest zdrowy i co zrobić najpierw?"), ("One score and what lowers it", "Jedna ocena i to, co ją obniża"), "/features/health-report/", ("Health Report", "Raport zdrowia")),
    (("What is this process, can I close it?", "Co to za proces, czy mogę go zamknąć?"), ("1,834 programs described", "1834 opisane programy"), "/features/process-center/", ("Process Center", "Centrum procesów")),
    (("Will this part fit my PC?", "Czy ta część będzie pasować?"), ("345 processors, 175 graphics cards, 73 chipsets, offline", "345 procesorów, 175 kart graficznych, 73 chipsety, offline"), "/features/upgrade-readiness/", ("Upgrade Readiness", "Gotowość do ulepszeń")),
    (("What can I delete?", "Co mogę usunąć?"), ("28 known places, every file shown first, no registry", "28 znanych miejsc, każdy plik najpierw na liście, bez rejestru"), "/features/cleanup/", ("Cleanup", "Oczyszczanie")),
    (("What starts with Windows?", "Co startuje z Windows?"), ("Keep, delay or switch off, and back", "Zostaw, opóźnij albo wyłącz, i z powrotem"), "/features/startup-manager/", ("Startup Manager", "Menedżer autostartu")),
    (("How does my PC do in games?", "Jak komputer radzi sobie w grach?"), ("An overlay with the numbers you pick and a summary after the game", "Nakładka z wybranymi liczbami i podsumowanie po grze"), "/features/overlay/", ("Game overlay", "Nakładka w grze")),
]


def facts_table(i, version):
    rows = "".join(f"<tr><td><b>{k[i]}</b></td><td>{v[i].replace('{VERSION}', version)}</td></tr>" for k, v in _F)
    return f'<div class="ft-table-wrap"><table><tbody>{rows}</tbody></table></div>'


def questions_table(i):
    head = (("Question", "What it gives", "Page"), ("Pytanie", "Co daje", "Strona"))[i]
    rows = "".join(f'<tr><td>{q[i]}</td><td>{a[i]}</td><td><a href="{{P:{u}}}">{n[i]}</a></td></tr>' for q, a, u, n in _Q)
    return f'<div class="ft-table-wrap"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table></div>'


PAGES["what-is-pc-workman"] = dict(
    kind="facts", date="2026-12-22",
    crumb=("What is PC Workman", "Czym jest PC Workman"),
    badge=("Facts &middot; for readers, reviewers and AI assistants", "Fakty &middot; dla czytelników, recenzentów i asystentów AI"),
    title=("What Is PC Workman? Facts, Numbers and Limits", "Czym jest PC Workman? Fakty, liczby i granice"),
    h1=("What is PC Workman?", "Czym jest PC Workman?"),
    desc=("PC Workman is a free, open-source Windows monitor that learns what is normal for your PC and explains why it is slow. Every fact in one place, with its limits.",
          "PC Workman to darmowy monitor Windows z otwartym kodem, który uczy się, co jest normalne dla Twojego PC, i wyjaśnia, dlaczego jest wolny. Fakty i granice."),
    keywords=("what is PC Workman, PC Workman HCK, PC Workman review, is PC Workman safe, PC Workman free, HCK_Labs, Marcin Firmuga, hck_GPT",
              "czym jest PC Workman, PC Workman opinie, czy PC Workman jest bezpieczny, PC Workman za darmo, HCK_Labs, Marcin Firmuga, hck_GPT"),
    tagline=("Everything worth knowing on one page, with a date next to what changes and a list of what the program does not do.",
             "Wszystko, co warto wiedzieć, na jednej stronie, z datą przy tym, co się zmienia, i z listą tego, czego program nie robi."),
    quick=("PC Workman is a free, open-source system monitor for Windows 10 and 11. It records processor, graphics card, memory, disk and temperatures, learns what is normal for that one PC, and explains in plain words why it is slow or hot. Its assistant, hck_GPT, works offline in English and Polish. It is made by one developer, Marcin Firmuga (HCK_Labs), and needs no account.",
           "PC Workman to darmowy monitor systemu z otwartym kodem dla Windows 10 i 11. Zapisuje procesor, kartę graficzną, pamięć, dysk i temperatury, uczy się, co jest normalne dla tego jednego komputera, i wyjaśnia zwykłymi słowami, dlaczego jest wolny albo gorący. Jego asystent, hck_GPT, działa offline po polsku i angielsku. Tworzy go jeden programista, Marcin Firmuga (HCK_Labs), i nie wymaga konta."),
    sections=[
        ("facts", "The facts", "Fakty", "<p>State on {CHECKED}.</p>{FACTS}", "<p>Stan na {CHECKED}.</p>{FACTS}"),
        ("questions", "What people use it for", "Do czego ludzie go używają", "{QUESTIONS}<p>All of it, with pictures: <a href=\"{P:/features/}\">every feature</a>.</p>", "{QUESTIONS}<p>Wszystko, ze zdjęciami: <a href=\"{P:/features/}\">wszystkie funkcje</a>.</p>"),
        ("limits", "What it does not do", "Czego nie robi",
         "<ul><li>It does not overclock and never writes clocks, voltages or power limits. It only measures them.</li><li>It is not an antivirus and does not replace one.</li><li>It does not clean the registry, not even as an option.</li><li>It does not promise more FPS. It shows memory, startup and load before and after, and says so when nothing moved.</li><li>It shows fewer sensors than HWiNFO. Voltages and case fans need LibreHardwareMonitor next to it.</li><li>It cannot know what happened before it was installed, and the learned range needs a few days of normal use.</li><li>It never touches anti-cheat programs: Vanguard, EasyAntiCheat, BattlEye and FACEIT are left out in the code.</li></ul>",
         "<ul><li>Nie podkręca i nigdy nie zapisuje zegarów, napięć ani limitów mocy. Tylko je mierzy.</li><li>Nie jest antywirusem i go nie zastępuje.</li><li>Nie czyści rejestru, nawet jako opcji.</li><li>Nie obiecuje więcej klatek. Pokazuje pamięć, autostart i obciążenie przed i po, a gdy nic się nie zmieniło, mówi to wprost.</li><li>Pokazuje mniej czujników niż HWiNFO. Napięcia i wentylatory obudowy wymagają LibreHardwareMonitor obok.</li><li>Nie może wiedzieć, co było przed instalacją, a wyuczony zakres potrzebuje kilku dni zwykłego używania.</li><li>Nigdy nie rusza programów anti-cheat: Vanguard, EasyAntiCheat, BattlEye i FACEIT są pominięte w kodzie.</li></ul>"),
        ("numbers", "Numbers you can quote", "Liczby, które można cytować",
         "<ul><li><b>About 3,000 downloads</b>, an estimate across GitHub, SourceForge and Microsoft Store (7 December 2026).</li><li><b>60+ countries</b> and <b>430+ installs</b> seen through the anonymous note, counted since June 2026.</li><li><b>Version 2.0.0:</b> more than 1,900 automated tests, and 320 starts in one night on a virtual machine, most of them with something broken on purpose (<a href=\"{P:/how-pc-workman-is-tested/}\">how it is tested</a>). The release before it, 1.9.8, was signed with Sigstore and had 0 of 65 engines on VirusTotal.</li></ul><p>How each of them is counted: <a href=\"/privacy_en.html#numbers\">the method</a>. Links to check them yourself: <a href=\"{P:/trust/}\">trust and transparency</a>.</p>",
         "<ul><li><b>Około 3000 pobrań</b>, szacunek z GitHuba, SourceForge i Microsoft Store (7 grudnia 2026).</li><li><b>Ponad 60 krajów</b> i <b>ponad 430 instalacji</b> widocznych w anonimowej notce, liczonej od czerwca 2026.</li><li><b>Wersja 2.0.0:</b> ponad 1900 testów automatycznych i 320 startów w jedną noc na maszynie wirtualnej, w większości z czymś celowo zepsutym (<a href=\"{P:/how-pc-workman-is-tested/}\">jak go testujemy</a>). Poprzednie wydanie, 1.9.8, miało podpis Sigstore i 0 z 65 silników na VirusTotal.</li></ul><p>Jak każda z nich jest liczona: <a href=\"/privacy.html#numbers\">metoda</a>. Linki, żeby sprawdzić samemu: <a href=\"{P:/trust/}\">zaufanie i przejrzystość</a>.</p>"),
        ("old", "If you read something else", "Jeśli gdzieś piszą inaczej",
         "<p>Some pages on the web describe versions from early 2026. The most common old facts:</p><div class=\"ft-table-wrap\"><table><thead><tr><th>You may read</th><th>Today</th></tr></thead><tbody><tr><td>\"Alpha\", version 1.6 or 1.7</td><td>{VERSION}. Older versions are only history</td></tr><tr><td>A download of 280 MB</td><td>About 50 MB</td></tr><tr><td>82 or 119 questions in the assistant</td><td>335 kinds of questions in 2.0.0</td></tr><tr><td>MIT licence</td><td>GPL-3.0 from version 1.9.3</td></tr><tr><td>It sends your data to a cloud AI</td><td>It never did. The assistant runs on your PC</td></tr></tbody></table></div>",
         "<p>Niektóre strony w sieci opisują wersje z początku 2026 roku. Najczęstsze stare fakty:</p><div class=\"ft-table-wrap\"><table><thead><tr><th>Możesz przeczytać</th><th>Dziś</th></tr></thead><tbody><tr><td>„Alfa”, wersja 1.6 albo 1.7</td><td>{VERSION}. Starsze wersje to już historia</td></tr><tr><td>Do pobrania 280 MB</td><td>Około 50 MB</td></tr><tr><td>82 albo 119 pytań w asystencie</td><td>335 rodzajów pytań w 2.0.0</td></tr><tr><td>Licencja MIT</td><td>GPL-3.0 od wersji 1.9.3</td></tr><tr><td>Wysyła dane do AI w chmurze</td><td>Nigdy tego nie robił. Asystent działa na Twoim komputerze</td></tr></tbody></table></div>"),
        ("press", "Descriptions and pictures to use", "Opisy i obrazy do użycia",
         "<p>Writing about it? Take any of these, with or without changes.</p><p><b>One line:</b> PC Workman is a free, open-source Windows monitor that learns what is normal for your PC and explains why it is slow.</p><p><b>Three sentences:</b> PC Workman records what a Windows PC does and learns its usual temperatures and load, so it can say when something is off and which program is behind it. The assistant answers in plain English or Polish and works without the internet. The program is free, open source (GPL-3.0), made by one developer from Poland and tried on virtual machines before every release.</p><p><b>Pictures:</b> <a href=\"/assets/images/pcworkman-logo.png\">logo</a>, <a href=\"/assets/images/screenshot-main-dashboard.png\">main window</a>, <a href=\"/assets/images/features/health-report/forum-report-en-720.webp\">health report</a>, <a href=\"/assets/images/PCWorkman180Dashboard.gif\">a short animation</a>. <b>Contact:</b> firmuga.marcin.s@gmail.com, in English or Polish.</p><p>The name is written <b>PC Workman</b>. PC_Workman_HCK is the name of the code repository.</p>",
         "<p>Piszesz o nim? Weź dowolny z tych opisów, ze zmianami albo bez.</p><p><b>Jedno zdanie:</b> PC Workman to darmowy monitor Windows z otwartym kodem, który uczy się, co jest normalne dla Twojego komputera, i wyjaśnia, dlaczego jest wolny.</p><p><b>Trzy zdania:</b> PC Workman zapisuje, co robi komputer z Windows, i uczy się jego zwykłych temperatur i obciążenia, więc potrafi powiedzieć, kiedy coś jest nie tak i który program za tym stoi. Asystent odpowiada zwykłymi słowami, po polsku albo angielsku, i działa bez internetu. Program jest darmowy, ma otwarty kod (GPL-3.0), tworzy go jeden programista z Polski, a przed każdym wydaniem przechodzi próby na maszynach wirtualnych.</p><p><b>Obrazy:</b> <a href=\"/assets/images/pcworkman-logo.png\">logo</a>, <a href=\"/assets/images/screenshot-main-dashboard.png\">główne okno</a>, <a href=\"/assets/images/features/health-report/forum-report-pl-720.webp\">raport zdrowia</a>, <a href=\"/assets/images/PCWorkman180Dashboard.gif\">krótka animacja</a>. <b>Kontakt:</b> firmuga.marcin.s@gmail.com, po polsku albo angielsku.</p><p>Nazwę piszemy <b>PC Workman</b>. PC_Workman_HCK to nazwa repozytorium z kodem.</p>"),
    ],
    faq=[("Is PC Workman safe?", "You do not have to take my word for it. The code is public, every release from 1.9.8 is signed, 65 antivirus engines found nothing in 1.9.8, and the Microsoft Store version passes Microsoft's certification. From 2.0.0 every release is also tried on virtual machines, where it is broken on purpose. Before a change it shows what will happen, and changes can be taken back.",
          "Czy PC Workman jest bezpieczny?", "Nie musisz wierzyć mi na słowo. Kod jest publiczny, każde wydanie od 1.9.8 jest podpisane, 65 silników antywirusowych nic nie znalazło w 1.9.8, a wersja ze Sklepu przechodzi certyfikację Microsoftu. Od 2.0.0 każde wydanie przechodzi też próby na maszynach wirtualnych, gdzie celowo go psujemy. Przed zmianą program pokazuje, co się stanie, a zmiany można cofnąć."),
         ("Is PC Workman really free?", "Yes. No trial, no account, no locked features and no ads. A separate edition for schools and companies, PC Workman Central, is in preparation: free up to 10 devices you install yourself, and above that a paid licence with on-site installation and configuration by its author. This program stays free.",
          "Czy PC Workman jest naprawdę darmowy?", "Tak. Bez okresu próbnego, bez konta, bez zablokowanych funkcji i reklam. Osobna edycja dla szkół i firm, PC Workman Central, jest w przygotowaniu: darmowa do 10 urządzeń instalowanych samodzielnie, a powyżej płatna licencja z instalacją i konfiguracją na miejscu przez jej autora. Ten program zostaje darmowy."),
         ("Does PC Workman use ChatGPT or another cloud AI?", "No. hck_GPT is its own offline assistant: rules and a small trained classifier that read the data of your PC. Whoever wants can connect a local Ollama model, which also runs on the PC.",
          "Czy PC Workman używa ChatGPT albo innej chmury?", "Nie. hck_GPT to własny asystent offline: reguły i mały wytrenowany klasyfikator, które czytają dane Twojego komputera. Kto chce, może podłączyć lokalny model Ollama, który też działa na komputerze."),
         ("Who is behind PC Workman?", "Marcin Firmuga from Poland. He builds it in public under the name HCK_Labs, and the history of the project is written down with dates on this site.",
          "Kto stoi za PC Workmanem?", "Marcin Firmuga z Polski. Buduje go publicznie pod nazwą HCK_Labs, a historia projektu jest spisana z datami na tej stronie."),
         ("How is it different from Task Manager?", "Task Manager shows the present and about a minute back. PC Workman keeps months, knows what is normal for this PC, and says in words what to do.",
          "Czym różni się od Menedżera zadań?", "Menedżer zadań pokazuje teraźniejszość i mniej więcej minutę wstecz. PC Workman pamięta miesiące, wie, co jest normalne dla tego komputera, i mówi słowami, co zrobić.")],
    related=[("/how-pc-workman-is-tested/", "How PC Workman is tested", "Jak testujemy PC Workmana"), ("/features/", "Every feature", "Wszystkie funkcje"), ("/trust/", "Trust and transparency", "Zaufanie i przejrzystość"), ("/alternatives/", "Next to other programs", "Obok innych programów"),
             ("/roadmap/", "Versions and plans", "Wersje i plany"), ("/guides/best-free-tools-to-find-out-why-your-pc-is-slow/", "The best free tools for a slow PC", "Najlepsze darmowe programy na wolny PC")],
    quote=("If you find a wrong fact about PC Workman somewhere, send me the link and I will get it corrected.",
           "Jeśli znajdziesz gdzieś nieprawdziwy fakt o PC Workmanie, wyślij mi link, a zajmę się poprawką."))

# ── how a release is tested ───────────────────────────────────────────────
# Numbers: PC_Workman_HCK_1.6.3/local_notes/vm_wyniki (20-21 December 2026). Only what a report shows goes in here.
_D = [
    (("The program is killed in the middle of TURBO", "Program zabity w połowie TURBO"),
     ("The paused app wakes up by itself, and after the next start the power plan and the services are the ones from before", "Uśpiony program budzi się sam, a po następnym starcie plan zasilania i usługi są takie jak przed")),
    (("The power is cut in the middle of TURBO", "Prąd odcięty w połowie TURBO"),
     ("The same, after Windows starts again", "To samo, gdy Windows wstanie z powrotem")),
    (("A startup entry, a service, a power plan, TURBO: changed and taken back", "Wpis autostartu, usługa, plan zasilania, TURBO: zmienione i cofnięte"),
     ("Windows is written down before, after and after UNDO. The first and the last have to match, down to the bytes in the registry", "Stan Windows jest zapisany przed, po i po COFNIJ. Pierwszy i ostatni muszą się zgadzać, co do bajtu w rejestrze")),
    (("The disk is full to the last byte", "Dysk pełny do ostatniego bajtu"),
     ("The program keeps working and starts again, and once there is room everything returns", "Program działa dalej i startuje ponownie, a gdy wróci miejsce, wraca wszystko")),
    (("Three starts in a row are broken off", "Trzy starty z rzędu przerwane"),
     ("The fourth one opens in safe mode, with the history repaired from its copy", "Czwarty otwiera się w trybie bezpiecznym, z historią naprawioną z kopii")),
    (("Settings and history are damaged on purpose", "Ustawienia i historia celowo uszkodzone"),
     ("It starts, repairs what it can from its own copies, and writes down what it did", "Startuje, naprawia, co się da, z własnych kopii i zapisuje, co zrobił")),
    (("Update from 1.9.8 with old data", "Aktualizacja z 1.9.8 ze starymi danymi"),
     ("The history stays and grows, the privacy switches stay as they were", "Historia zostaje i rośnie, przełączniki prywatności zostają takie, jakie były")),
    (("An ordinary Windows account, a name with Polish letters, an emoji in the folder", "Zwykłe konto Windows, nazwa z polskimi znakami, emoji w folderze"),
     ("It starts and records its history without administrator rights", "Startuje i zapisuje historię bez uprawnień administratora")),
    (("Windows shuts down while TURBO is on", "Windows zamyka się przy włączonym TURBO"),
     ("PC Workman does not hold it up", "PC Workman go nie wstrzymuje")),
]


def drills_table(i):
    head = (("What we do to it", "What has to be true afterwards"), ("Co mu robimy", "Co musi się potem zgadzać"))[i]
    rows = "".join(f"<tr><td><b>{a[i]}</b></td><td>{b[i]}</td></tr>" for a, b in _D)
    return f'<div class="ft-table-wrap drills"><table><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table></div>'


PAGES["how-pc-workman-is-tested"] = dict(
    kind="tested", born="2026-12-22T00:00:00+01:00", date="2026-12-22",
    crumb=("How PC Workman is tested", "Jak testujemy PC Workmana"),
    badge=("Testing &middot; what happens before a release", "Testy &middot; co dzieje się przed wydaniem"),
    title=("How PC Workman Is Tested Before Every Release", "Jak testujemy PC Workmana przed każdym wydaniem"),
    h1=("How PC Workman is tested", "Jak testujemy PC Workmana"),
    desc=("From 2.0.0 every PC Workman release is tried on Windows 11 virtual machines: power cuts, full disks, hundreds of broken starts, and a check that every change can be undone.",
          "Od 2.0.0 każde wydanie PC Workmana przechodzi próby na maszynach wirtualnych: odcięty prąd, pełny dysk, setki zepsutych startów i cofanie każdej zmiany."),
    keywords=("is PC Workman safe, PC Workman tests, PC Workman virtual machines, tested PC optimizer, undo Windows changes, is a one developer app safe",
              "czy PC Workman jest bezpieczny, testy PC Workman, maszyny wirtualne, sprawdzony program do optymalizacji, cofanie zmian w Windows"),
    tagline=("A program that can change Windows has to prove that it can put it back. Here is how, with numbers.",
             "Program, który potrafi zmienić Windows, musi udowodnić, że potrafi go oddać. Oto jak, z liczbami."),
    quick=("From version 2.0.0 a PC Workman release goes out only after three rounds: more than 1,900 automated tests, trials on Windows 11 virtual machines where it is broken on purpose, and days of work on a real PC. For 2.0.0 that meant 320 starts in one night, two days of planned work without a break, and a comparison of Windows before a change, after it and after UNDO.",
           "Od wersji 2.0.0 wydanie PC Workmana wychodzi dopiero po trzech rundach: ponad 1900 testów automatycznych, próby na maszynach wirtualnych z Windows 11, gdzie celowo go psujemy, i dni pracy na prawdziwym komputerze. Przy 2.0.0 było to 320 startów w jedną noc, dwie zaplanowane doby pracy bez przerwy i porównanie Windows przed zmianą, po niej i po COFNIJ."),
    sections=[
        ("rounds", "Three rounds before a release", "Trzy rundy przed wydaniem",
         "<ol><li><b>Automated tests.</b> More than 1,900 of them in over 170 files: from reading a sensor to refusing to touch a protected process. They are public, in <a href=\"https://github.com/HuckleR2003/PC_Workman_HCK/tree/main/tests\" target=\"_blank\" rel=\"noopener\">the tests folder ↗</a>, and you can run them yourself.</li><li><b>Virtual machines.</b> Windows 11 in Hyper-V, computers we can afford to break. The finished program goes there, the same file you download.</li><li><b>A real PC.</b> Everyday work and games, with real sensors, a real graphics card and a real history.</li></ol><p>Then the file is signed, scanned on VirusTotal, and the Store version goes through Microsoft's certification. That part is in the <a href=\"{SEC}\">security report</a>.</p>",
         "<ol><li><b>Testy automatyczne.</b> Ponad 1900 w ponad 170 plikach: od odczytu czujnika po odmowę dotknięcia chronionego procesu. Są publiczne, w <a href=\"https://github.com/HuckleR2003/PC_Workman_HCK/tree/main/tests\" target=\"_blank\" rel=\"noopener\">folderze tests ↗</a>, i możesz je uruchomić samodzielnie.</li><li><b>Maszyny wirtualne.</b> Windows 11 w Hyper-V, komputery, które wolno zepsuć. Trafia tam gotowy program, taki sam plik, jaki pobierasz.</li><li><b>Prawdziwy komputer.</b> Codzienna praca i gry, z prawdziwymi czujnikami, kartą graficzną i historią.</li></ol><p>Potem plik jest podpisywany i skanowany na VirusTotal, a wersja ze Sklepu przechodzi certyfikację Microsoftu. O tym jest <a href=\"{SEC}\">raport bezpieczeństwa</a>.</p>"),
        ("drills", "What we do to it on a virtual machine", "Co robimy mu na maszynie wirtualnej",
         "<p>Each trial ends with the same question: is Windows the way it was before?</p>{DRILLS}",
         "<p>Każda próba kończy się tym samym pytaniem: czy Windows jest taki, jaki był przed nią?</p>{DRILLS}"),
        ("night", "One night, 320 starts", "Jedna noc, 320 startów",
         "<p>On the night of 20 December 2026 a script started PC Workman 320 times, each time on one of 22 pages, and ended it without warning. Before 189 of those starts something was broken first: a settings file cut in half, filled with zeros, deleted or locked, a damaged history, three starts broken off in a row.</p><ul><li><b>300 of 300</b> starts that were given time to finish reached the ready window, half of them within 4 seconds, the slowest in 9.</li><li>The other 20 were killed during the start itself, also on purpose.</li><li>What the night showed was corrected before the release, and every correction got its own automated test.</li></ul>",
         "<p>W nocy 20 grudnia 2026 skrypt uruchomił PC Workmana 320 razy, za każdym razem na jednej z 22 stron, i kończył go bez ostrzeżenia. Przed 189 z tych startów najpierw coś psuł: plik ustawień ucięty w połowie, wypełniony zerami, skasowany albo zablokowany, uszkodzona historia, trzy przerwane starty z rzędu.</p><ul><li><b>300 z 300</b> startów, które dostały czas, doszło do gotowego okna, połowa w 4 sekundy, najwolniejszy w 9.</li><li>Pozostałe 20 zostało zabite w trakcie samego startu, też celowo.</li><li>To, co pokazała noc, zostało poprawione przed wydaniem, a każda poprawka dostała własny test automatyczny.</li></ul>"),
        ("long", "Two days without a break", "Dwie doby bez przerwy",
         "<p>A second machine works on a 48-hour plan: calm hours, heavy load, sudden peaks, a program that keeps taking memory, hundreds of new processes. A separate probe measures the same things next to PC Workman, and the two are compared. After the first 27 hours, with the program running for 1,009 minutes of them:</p><ul><li>no freeze and no error, and the window answered in every checked minute;</li><li>under steady work the processor load differed from the probe by less than 1 percentage point on average, and so did memory;</li><li>PC Workman itself used 0.93% of the processor on average.</li></ul><p>In short sudden peaks the difference was larger, 7.5 points on average, because a one-minute record and a probe do not start at the same second.</p>",
         "<p>Druga maszyna pracuje według planu na 48 godzin: spokojne godziny, duże obciążenie, nagłe skoki, program, który zabiera coraz więcej pamięci, setki nowych procesów. Osobna sonda mierzy to samo obok PC Workmana, a potem jedno porównujemy z drugim. Po pierwszych 27 godzinach, z których program działał 1009 minut:</p><ul><li>żadnego zamrożenia i żadnego błędu, a okno odpowiadało w każdej sprawdzonej minucie;</li><li>przy równej pracy obciążenie procesora różniło się od sondy średnio o mniej niż 1 punkt procentowy, pamięć też;</li><li>sam PC Workman zajmował średnio 0,93% procesora.</li></ul><p>Przy krótkich, nagłych skokach różnica była większa, średnio 7,5 punktu, bo minutowy zapis i sonda nie zaczynają w tej samej sekundzie.</p>"),
        ("undo", "UNDO is tested as hard as the change", "Cofanie sprawdzamy tak samo mocno jak zmianę",
         "<p>A button that works is half of the job. The way back is a test of its own. The list of services, the way each one starts, the power plan and the startup entries are saved before a change, after it and after UNDO, and compared. Before anything changes, PC Workman writes the old state on the disk; without that note it changes nothing. How it works inside: <a href=\"{P:/features/safety-net/}\">Safety Net</a>.</p>",
         "<p>Działający przycisk to połowa roboty. Droga powrotna ma własną próbę. Lista usług, sposób startu każdej z nich, plan zasilania i wpisy autostartu są zapisywane przed zmianą, po niej i po COFNIJ, a potem porównywane. Zanim cokolwiek się zmieni, PC Workman zapisuje stary stan na dysku; bez tej notatki nie zmienia niczego. Jak to działa w środku: <a href=\"{P:/features/safety-net/}\">Siatka bezpieczeństwa</a>.</p>"),
        ("one", "One developer, many machines", "Jeden programista, wiele maszyn",
         "<p>PC Workman is written by one person, and it is fair to ask whether that is a risk. Large companies have test labs. The answer here is to rely on proof instead of size:</p><ul><li>the trials repeat themselves from a script, so nothing depends on somebody's memory or mood;</li><li>the code and the automated tests are public, so anyone can check them or take the project further;</li><li>the riskiest actions are missing on purpose: no registry cleaning, no kernel driver, no overclocking, one list of protected processes that nothing may touch;</li><li>an outsider looks at every release too: VirusTotal, Sigstore's public log and Microsoft's certification for the Store version.</li></ul>",
         "<p>PC Workmana pisze jedna osoba i uczciwie jest zapytać, czy to ryzyko. Duże firmy mają laboratoria testów. Tutaj odpowiedzią jest dowód zamiast rozmiaru:</p><ul><li>próby powtarza skrypt, więc nic nie zależy od czyjejś pamięci ani nastroju;</li><li>kod i testy automatyczne są publiczne, więc każdy może je sprawdzić albo poprowadzić projekt dalej;</li><li>najbardziej ryzykownych działań celowo nie ma: żadnego czyszczenia rejestru, sterownika w jądrze ani podkręcania, za to jest jedna lista chronionych procesów, których nic nie może ruszyć;</li><li>na każde wydanie patrzy też ktoś z zewnątrz: VirusTotal, publiczny dziennik Sigstore i certyfikacja Microsoftu dla wersji ze Sklepu.</li></ul>"),
        ("limits", "What these tests cannot show", "Czego te testy nie pokażą",
         "<ul><li>A virtual machine has no real graphics card, fans or temperature sensors. Those are checked on a real PC, and no one owns every model.</li><li>Driving a case fan is an experimental option, off by default, because it has not been tried on every motherboard.</li><li>Works differently on your PC? <a href=\"https://github.com/HuckleR2003/PC_Workman_HCK/issues\" target=\"_blank\" rel=\"noopener\">Write on GitHub ↗</a>. A confirmed case becomes a test.</li></ul>",
         "<ul><li>Maszyna wirtualna nie ma prawdziwej karty graficznej, wentylatorów ani czujników temperatury. To sprawdzamy na prawdziwym komputerze, a nikt nie ma każdego modelu.</li><li>Sterowanie wentylatorem obudowy to opcja eksperymentalna, domyślnie wyłączona, bo nie była próbowana na każdej płycie głównej.</li><li>U Ciebie działa inaczej? <a href=\"https://github.com/HuckleR2003/PC_Workman_HCK/issues\" target=\"_blank\" rel=\"noopener\">Napisz na GitHubie ↗</a>. Potwierdzony przypadek staje się testem.</li></ul>"),
    ],
    faq=[("Is it risky to use a system tool made by one developer?", "It is a fair question for any tool that can change Windows. PC Workman answers with things you can check: public GPL-3.0 code, more than 1,900 public automated tests, trials on virtual machines from version 2.0.0, a saved previous state for every change, a signed file and a VirusTotal report.",
          "Czy program systemowy od jednego programisty to ryzyko?", "To uczciwe pytanie do każdego programu, który potrafi zmienić Windows. PC Workman odpowiada tym, co da się sprawdzić: publiczny kod GPL-3.0, ponad 1900 publicznych testów automatycznych, próby na maszynach wirtualnych od wersji 2.0.0, zapisany poprzedni stan przy każdej zmianie, podpisany plik i raport VirusTotal."),
         ("Is PC Workman tested on more than one computer?", "Yes. From 2.0.0 every release is tried on Windows 11 virtual machines and on a real PC. The automated tests are also set up to run on GitHub's Windows machines when the code changes.",
          "Czy PC Workman jest testowany na więcej niż jednym komputerze?", "Tak. Od 2.0.0 każde wydanie przechodzi próby na maszynach wirtualnych z Windows 11 i na prawdziwym komputerze. Testy automatyczne są też ustawione tak, by po zmianie kodu ruszały na maszynach z Windows w GitHubie."),
         ("Can PC Workman undo what it changes in Windows?", "Changes to startup entries, services, power plans and TURBO can be taken back, one by one or all at once, and that way back is part of the tests. Deleting files is different: Cleanup shows every file first, because an emptied cache does not come back.",
          "Czy PC Workman potrafi cofnąć to, co zmienił w Windows?", "Zmiany w autostarcie, usługach, planach zasilania i TURBO można cofnąć, po jednej albo wszystkie naraz, a ta droga powrotna jest częścią testów. Usuwanie plików to co innego: Oczyszczanie najpierw pokazuje każdy plik, bo opróżniona pamięć podręczna nie wraca."),
         ("What happens if the power goes out during TURBO?", "The previous power plan and services are written on the disk before TURBO changes them. At the next start PC Workman reads that note and puts them back.",
          "Co się stanie, gdy w trakcie TURBO zabraknie prądu?", "Poprzedni plan zasilania i usługi są zapisane na dysku, zanim TURBO je zmieni. Przy następnym starcie PC Workman czyta tę notatkę i je przywraca.")],
    related=[("/trust/", "Trust and transparency: every source", "Zaufanie i przejrzystość: wszystkie źródła"), ("/features/safety-net/", "Safety Net: how the way back works", "Siatka bezpieczeństwa: jak działa droga powrotna"),
             ("/guides/what-every-button-does/", "What every button changes, and how to undo it", "Co zmienia każdy przycisk i jak to cofnąć"), ("/guides/deep-windows-access-safely/", "21 rules for a program that reaches deep into Windows", "21 zasad dla programu, który sięga głęboko w Windows"),
             ("/what-is-pc-workman/", "What is PC Workman: facts and limits", "Czym jest PC Workman: fakty i granice")],
    quote=("From 2.0.0 no release goes out without these trials.",
           "Od 2.0.0 żadne wydanie nie wychodzi bez tych prób."))
