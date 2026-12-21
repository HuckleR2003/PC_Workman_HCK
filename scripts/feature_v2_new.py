"""Pages added on the day of 2.0.0 (EN, PL): benchmark, guides, my-pc, whats-changed, stability-tests.

Same form as feature_v2_pages.py, which puts them into PAGES. Built by scripts/feature_v2.py.
Screenshots: the 2.0.0 program, with demo data where the caption says so.
"""
NEW = {}

# ── benchmark ─────────────────────────────────────────────────────────────
NEW["benchmark"] = dict(
    crumb=("Benchmark", "Benchmark"),
    badge=("Feature &middot; Performance", "Funkcja &middot; Wydajność"),
    title=("PC Benchmark That Compares Your PC With Itself", "Benchmark komputera: Twój PC na tle samego siebie"),
    h1=("A benchmark of your PC against itself", "Benchmark, który porównuje komputer z nim samym"),
    desc=("Free PC benchmark for Windows: processor, memory, graphics card and drive. It tells you what changed since last time and why. No ranking, nothing sent.",
          "Darmowy benchmark dla Windows: procesor, pamięć, karta i dysk. Mówi, co się zmieniło od ostatniego razu i dlaczego. Bez rankingów i bez wysyłania."),
    keywords=("free PC benchmark Windows, compare benchmark before and after, did my driver make my PC slower, CPU GPU RAM benchmark, benchmark without ranking, test XMP difference",
              "darmowy benchmark komputera, porównanie wydajności przed i po, czy sterownik spowolnił komputer, test procesora karty i RAM, benchmark bez rankingu, test XMP"),
    tagline=("A stranger's score says little about your PC. Your own score from last month says whether the new driver, the new cooler or a year of dust changed anything. That is the only comparison made here.",
             "Wynik obcego komputera mówi o Twoim niewiele. Twój własny wynik sprzed miesiąca mówi, czy coś zmienił nowy sterownik, nowe chłodzenie albo rok kurzu. Tylko takie porównanie tu znajdziesz."),
    facts=[("4", "parts to test: processor, memory, graphics, drive", "części do sprawdzenia: procesor, pamięć, karta, dysk"),
           ("3 min", "is the recommended run", "to polecany czas"),
           ("3%", "below this a difference is called noise", "poniżej tego różnica to zwykły szum"),
           ("0", "results sent anywhere", "wyników wysłanych gdziekolwiek")],
    shot=("benchmark/benchmark", 1104, 664,
          "Benchmark page after a three minute run: 965 points overall, processor 996, memory 907, graphics card 996. The verdict: 3% below this PC's usual result, the processor and the card keep 97% and 99% of their speed once warm, memory checked with patterns, no errors. Below: temperature during the test and the list of earlier results.",
          "Strona Benchmark po trzyminutowym teście: ogólnie 965 punktów, procesor 996, pamięć 907, karta 996. Werdykt: 3% poniżej zwykłego wyniku tego komputera, procesor i karta trzymają na ciepło 97% i 99% szybkości, pamięć sprawdzona wzorcami, bez błędów. Niżej temperatura w czasie testu i lista wcześniejszych wyników.",
          "My own PC. The memory lost 8% since the last run, and the page says so.", "Mój własny komputer. Pamięć straciła 8% od ostatniego razu i strona mówi o tym wprost."),
    sections=[
        ("why", "What it answers", "Na co odpowiada",
         "<p>You changed something. Did it help? Run the test before and after, and the page puts the two results side by side, with what was different on the PC between them:</p>"
         "<ul><li>the speed your memory runs at, so you see what XMP gave;</li><li>the graphics driver;</li><li>the power plan;</li><li>the version of Windows.</li></ul>"
         "<p>A change under 3% is called what it is: noise. Two runs differ by that much for no reason.</p>",
         "<p>Coś zmieniłeś. Pomogło? Zrób test przed i po, a strona postawi oba wyniki obok siebie, razem z tym, co między nimi było na komputerze inne:</p>"
         "<ul><li>szybkość, z jaką pracuje pamięć, więc widać, ile dał XMP;</li><li>sterownik karty graficznej;</li><li>plan zasilania;</li><li>wersja Windows.</li></ul>"
         "<p>Zmiana poniżej 3% jest nazwana po imieniu: szum. O tyle dwa testy różnią się bez żadnego powodu.</p>"),
        ("fair", "Why the points are fair", "Dlaczego punkty są uczciwe",
         "<ul><li><b>Always the same measurement.</b> The points come from the same short windows, whether you chose 1 minute or 15. The rest of the time keeps the parts at work and checks how much speed is left once everything is warm.</li>"
         "<li><b>Background noticed.</b> If a game or another program was busy, the result says so and is never used for a comparison.</li>"
         "<li><b>One scale.</b> 1000 points is about what the PC that PC Workman was built on gives. Between two computers the number means nothing, and the page says that too.</li></ul>",
         "<ul><li><b>Zawsze ten sam pomiar.</b> Punkty pochodzą z tych samych krótkich okien, niezależnie od tego, czy wybierzesz 1 minutę, czy 15. Reszta czasu trzyma części przy pracy i sprawdza, ile szybkości zostaje, gdy wszystko jest ciepłe.</li>"
         "<li><b>Tło jest zauważone.</b> Gdy pracowała gra albo inny program, wynik o tym mówi i nigdy nie służy do porównań.</li>"
         "<li><b>Jedna skala.</b> 1000 punktów to mniej więcej tyle, ile daje komputer, na którym powstał PC Workman. Między dwoma komputerami ta liczba nic nie znaczy i strona mówi to wprost.</li></ul>"),
        ("safe", "It stops by itself", "Sam się zatrzyma",
         "<p>The test ends at 95 °C on the processor or 90 °C on the graphics card. On a PC without a processor sensor it watches the clock instead, because a processor that gets too hot slows down. You can stop it at any moment. It never writes clocks, voltages or power limits, and hck_GPT can explain the test but never starts it.</p>"
         "<p>The minutes of a test are left out of everything PC Workman learns, so a hard run does not become this PC's \"normal\".</p>",
         "<p>Test kończy się przy 95 °C na procesorze albo 90 °C na karcie. Na komputerze bez czujnika procesora pilnuje zegara, bo zbyt gorący procesor zwalnia. Możesz go przerwać w każdej chwili. Nie zapisuje zegarów, napięć ani limitów mocy, a hck_GPT potrafi o nim opowiedzieć, ale nigdy sam go nie włączy.</p>"
         "<p>Minuty testu nie liczą się do tego, czego PC Workman się uczy, więc ciężka próba nie stanie się „normą” tego komputera.</p>"),
        ("others", "3DMark, Cinebench, Superposition", "3DMark, Cinebench, Superposition",
         "<p>They are better at one thing: comparing your part with thousands of the same parts, and testing a card much deeper. When you want that, the page sends you to them. This benchmark is for the other question: is my PC as fast as it was?</p>",
         "<p>W jednym są lepsze: porównają Twoją część z tysiącami takich samych i dużo głębiej sprawdzą kartę. Gdy tego potrzebujesz, strona sama tam odsyła. Ten benchmark jest od innego pytania: czy mój komputer jest tak szybki, jak był?</p>"),
    ],
    faq=[("How long should I run it?", "Three minutes for a normal result. Take 10 or 15 when you want to know whether the cooling keeps up.",
          "Jak długi test wybrać?", "Trzy minuty na zwykły wynik. 10 albo 15, gdy chcesz wiedzieć, czy chłodzenie nadąża."),
         ("Can I compare my points with a friend's?", "Better not. The points were made to compare one PC with itself. For two computers use 3DMark or Cinebench.",
          "Czy mogę porównać punkty z kolegą?", "Lepiej nie. Te punkty powstały po to, żeby porównać jeden komputer z nim samym. Do dwóch użyj 3DMarka albo Cinebencha."),
         ("Is the result uploaded?", "No. It stays in a list on your PC, and you can remove any result from it.",
          "Czy wynik jest gdzieś wysyłany?", "Nie. Zostaje na liście na Twoim komputerze i każdy wynik możesz z niej usunąć."),
         ("Does it find memory errors?", "It writes and reads patterns while the test runs, and any mismatch is reported. A clean run is a good sign. For a real suspicion leave MemTest86 running overnight.",
          "Czy znajdzie błędy pamięci?", "W trakcie testu zapisuje i odczytuje wzorce, a każda niezgodność jest zgłoszona. Czysty wynik to dobry znak. Przy prawdziwym podejrzeniu zostaw na noc MemTest86.")],
    open=("Benchmark in the sidebar, or the Benchmark button in My PC", "Benchmark na pasku z lewej albo przycisk Benchmark w Mój PC"),
    related=["stability-tests", "overclock", "whats-changed"],
    quote=("I do not need to know that somebody has a faster PC. I need to know whether mine got slower.",
           "Nie muszę wiedzieć, że ktoś ma szybszy komputer. Muszę wiedzieć, czy mój nie zwolnił."),
    img=("benchmark/benchmark", 1104, 664))

# ── guides ────────────────────────────────────────────────────────────────
NEW["guides"] = dict(
    crumb=("Step-by-step guides", "Poradniki krok po kroku"),
    badge=("Feature &middot; Optimization", "Funkcja &middot; Optymalizacja"),
    title=("PC Optimization Steps That Check Themselves", "Optymalizacja komputera krok po kroku, sama się odhacza"),
    h1=("Optimization guides that tick the steps you have already done", "Poradniki optymalizacji, które same odhaczają zrobione kroki"),
    desc=("Five step-by-step guides for RAM, processor, graphics card, drive and XMP. The program checks 56 of 76 steps on your PC and shows before and after.",
          "Pięć poradników krok po kroku: RAM, procesor, karta, dysk i XMP. Program sprawdza 56 z 76 kroków na Twoim komputerze i pokazuje przed i po."),
    keywords=("how to optimize Windows 11 step by step, PC optimization checklist, lower RAM usage guide, free up memory Windows, make PC faster without cleaner, XMP guide",
              "optymalizacja Windows 11 krok po kroku, jak przyspieszyć komputer, jak zmniejszyć zużycie RAM, lista kroków optymalizacji, jak włączyć XMP"),
    tagline=("Guides on the internet tell everyone the same. Here the program looks at this PC first, ticks what is already right, leaves out what does not apply, and starts you with three steps.",
             "Poradniki w internecie mówią wszystkim to samo. Tutaj program najpierw patrzy na ten komputer, odhacza to, co już jest w porządku, pomija to, co go nie dotyczy, i zaczyna od trzech kroków."),
    facts=[("5", "guides: RAM, processor, graphics, drive, XMP", "poradników: RAM, procesor, karta, dysk, XMP"), ("76", "steps, each with a reason", "kroków, każdy z powodem"),
           ("56", "of them checked by the program", "z nich sprawdza sam program"), ("0", "things changed without you", "rzeczy zmienionych bez Ciebie")],
    shot=("guides/guides", 1104, 664,
          "Optimization steps center, guide RAM: 14 of 20 done, 7 checked by the program, 7 ticked by you, 3 to do. Start with this: restart and write the result down, uninstall what you do not use, check speed and slots. Before and after: usual RAM use outside games 77.4%, now 74.5%. Below, the first group of steps with the state of each.",
          "Centrum kroków optymalizacyjnych, poradnik RAM: 14 z 20 gotowe, 7 sprawdzonych przez program, 7 odhaczonych przez Ciebie, 3 do zrobienia. Zacznij od tego: zrestartuj i zapisz wynik, odinstaluj to, czego nie używasz, sprawdź prędkość i gniazda. Przed i po: zwykłe użycie RAM poza grami 77,4%, teraz 74,5%. Niżej pierwsza grupa kroków i stan każdego.",
          "My 8 GB PC: 14 of 20 steps, and the usual RAM use went from 77.4% to 74.5%.", "Mój komputer z 8 GB: 14 z 20 kroków, a zwykłe użycie RAM spadło z 77,4% do 74,5%."),
    sections=[
        ("how", "How a guide works", "Jak działa poradnik",
         "<ol><li><b>It checks first.</b> Memory speed and slots, startup, drivers, free space, power plan and more: 56 steps are read from your PC each time you open the page.</li>"
         "<li><b>It shows where to start.</b> Three steps, not the whole list at once.</li>"
         "<li><b>You do the step.</b> A button takes you to the right place in Windows or in PC Workman. When you come back, the step is checked again.</li>"
         "<li><b>It shows the difference.</b> \"Before and after\" keeps the number from the day you began next to the one from now.</li></ol>",
         "<ol><li><b>Najpierw sprawdza.</b> Prędkość i gniazda pamięci, autostart, sterowniki, wolne miejsce, plan zasilania i więcej: 56 kroków odczytuje z Twojego komputera za każdym razem, gdy otwierasz stronę.</li>"
         "<li><b>Mówi, od czego zacząć.</b> Trzy kroki, a nie cała lista naraz.</li>"
         "<li><b>Krok robisz Ty.</b> Przycisk prowadzi we właściwe miejsce w Windows albo w PC Workmanie. Gdy wrócisz, krok zostanie sprawdzony jeszcze raz.</li>"
         "<li><b>Pokazuje różnicę.</b> „Przed i po” trzyma liczbę z dnia, w którym zacząłeś, obok tej z teraz.</li></ol>"),
        ("five", "The five guides", "Pięć poradników",
         "<ul><li><b>RAM, 20 steps:</b> what takes memory every day, what may leave the startup, when one more stick is the honest answer.</li>"
         "<li><b>Processor, 20 steps:</b> background work, power plan, heat and dust.</li>"
         "<li><b>Graphics card, 20 steps:</b> driver, frame limits, textures and memory, temperature.</li>"
         "<li><b>Drive, 7 steps:</b> what takes the space, and what is safe to remove.</li>"
         "<li><b>XMP, 9 steps:</b> your memory may run slower than the speed you paid for. How to see it, switch it on in the BIOS, and check it after.</li></ul>"
         "<p>The steps are also in <a href=\"{P:/guides/}\">the guides on this site</a>, free to read without the program. The program adds the checking.</p>",
         "<ul><li><b>RAM, 20 kroków:</b> co codziennie zajmuje pamięć, co może wypaść z autostartu i kiedy uczciwą odpowiedzią jest druga kość.</li>"
         "<li><b>Procesor, 20 kroków:</b> praca w tle, plan zasilania, temperatura i kurz.</li>"
         "<li><b>Karta graficzna, 20 kroków:</b> sterownik, limity klatek, tekstury i pamięć, temperatura.</li>"
         "<li><b>Dysk, 7 kroków:</b> co zajmuje miejsce i co można bezpiecznie usunąć.</li>"
         "<li><b>XMP, 9 kroków:</b> pamięć może chodzić wolniej niż prędkość, za którą zapłaciłeś. Jak to zobaczyć, włączyć w BIOS-ie i potem sprawdzić.</li></ul>"
         "<p>Te kroki są też w <a href=\"{P:/guides/}\">poradnikach na tej stronie</a>, do przeczytania za darmo bez programu. Program dokłada sprawdzanie.</p>"),
        ("honest", "No secret list of tweaks", "Żadnych sztuczek z tajnej listy",
         "<p>There are no registry packs and no \"debloat everything\" button. Every step says why it is there. If your PC does not need a step, it is left out. And if the PC is fine, the guide says you can stop.</p>"
         "<p>A program you want to keep gets a \"Keep\" and is not suggested again.</p>",
         "<p>Nie ma tu paczek do rejestru ani przycisku „usuń wszystko”. Każdy krok mówi, po co jest. Jeśli Twój komputer jakiegoś kroku nie potrzebuje, poradnik go pomija. A gdy wszystko jest w porządku, mówi, że możesz skończyć.</p>"
         "<p>Program, który chcesz zatrzymać, dostaje „Zostaw” i nie wraca jako propozycja.</p>"),
    ],
    faq=[("Does the program change anything by itself?", "No. It checks and shows. Every change is a click of yours, and the steps in Windows are done in Windows.",
          "Czy program sam coś zmienia?", "Nie. Sprawdza i pokazuje. Każda zmiana to Twoje kliknięcie, a kroki w Windows robisz w Windows."),
         ("Where are my ticks kept?", "On your PC, with the date of each. You can stop today and come back in a week.",
          "Gdzie są zapisane moje postępy?", "Na Twoim komputerze, z datą przy każdym kroku. Możesz przerwać dziś i wrócić za tydzień."),
         ("Which guide should I start with?", "RAM, if you are not sure. Or write \"optimization\" to hck_GPT and choose what you want to speed up.",
          "Od którego poradnika zacząć?", "Od RAM-u, jeśli nie wiesz. Możesz też napisać do hck_GPT „optymalizacja” i wybrać, co chcesz przyspieszyć.")],
    open=("Optimization, \"Optimization steps center\", or the step-by-step button in My PC", "Optymalizacja, „Centrum kroków optymalizacyjnych”, albo przycisk poradników w Mój PC"),
    related=["optimization-guide", "upgrade-readiness", "cleanup"],
    quote=("These guides were made for concrete problems, with thorough research and tests. I hope you will find something for yours :)",
           "Te poradniki powstały pod konkretne problemy, z pełnym researchem i testami. Mam nadzieję, że znajdziesz coś dla siebie :)"),
    img=("guides/guides", 1104, 664))

# ── my pc ─────────────────────────────────────────────────────────────────
NEW["my-pc"] = dict(
    crumb=("My PC", "Mój PC"),
    badge=("Feature &middot; Overview", "Funkcja &middot; Przegląd"),
    title=("My PC: Your Whole Computer on One Screen", "Mój PC: cały komputer na jednym ekranie | PC Workman"),
    h1=("Your whole PC on one screen", "Cały komputer na jednym ekranie"),
    desc=("Thirteen places in colour, each with a line that is true for your PC right now, live temperatures, and a computer that fills with light as the program learns it.",
          "Trzynaście kolorowych miejsc, każde ze zdaniem prawdziwym dla Twojego komputera, temperatury na żywo i komputer, który wypełnia się światłem w miarę nauki."),
    keywords=("PC overview Windows, see all PC information in one place, computer health and temperature dashboard, PC specs and status app",
              "przegląd komputera Windows, informacje o komputerze w jednym miejscu, stan komputera i temperatury, program parametry komputera"),
    tagline=("My PC opens with thirteen buttons, and each of them already says the thing you would have gone there to check.",
             "Mój PC wita trzynastoma przyciskami, a każdy z nich od razu mówi to, po co byś tam wszedł."),
    facts=[("13", "places on one screen", "miejsc na jednym ekranie"), ("6", "tabs: from health to the map of the PC", "zakładek: od zdrowia po mapę komputera"),
           ("180 h", "until the picture of your PC is full", "do pełnego poznania komputera"), ("1", "place to look first", "miejsce, od którego warto zacząć")],
    shot=("my-pc/my-pc", 1104, 664,
          "My PC, tab Center: quick actions Health report, Cleanup, Process Center and Turbo Boost, wide colour buttons for Gaming and overlay, Statistics and alerts, Optimization, Startup, Windows Services, Setup and drivers, step-by-step guides, Benchmark and Your profile, each with one current line. On the right a computer filled with light, 134 hours of work, and live temperatures, clocks, power and use of the processor and the graphics card.",
          "Mój PC, zakładka Centrum: szybkie akcje Raport zdrowia, Oczyszczanie, Centrum procesów i Turbo Boost, szerokie kolorowe przyciski Gaming i nakładka, Statystyki i alerty, Centrum optymalizacji, Autostart, Usługi Windows, Sterowniki i start, poradniki krok po kroku, Benchmark i Twój profil, każdy z jednym aktualnym zdaniem. Po prawej komputer wypełniony światłem, 134 godziny pracy, oraz temperatury, zegary, moc i użycie procesora i karty na żywo.",
          "The smallest window of the program, and everything still fits.", "Najmniejsze okno programu i nadal wszystko się mieści."),
    sections=[
        ("line", "A button that already answers", "Przycisk, który od razu odpowiada",
         "<p>\"Startup\" does not just say Startup. It says how many programs start with Windows here. \"Statistics and alerts\" says whether the last day was quiet, \"Cleanup\" how much space can come back, \"Benchmark\" what your last result was. Often you read it and do not need to click.</p>",
         "<p>„Autostart” nie mówi tylko Autostart. Mówi, ile programów startuje tu z Windows. „Statystyki i alerty” mówią, czy ostatnia doba była spokojna, „Oczyszczanie”, ile miejsca może wrócić, a „Benchmark”, jaki był ostatni wynik. Często wystarczy przeczytać, bez klikania.</p>"),
        ("fills", "A computer that fills with light", "Komputer, który wypełnia się światłem",
         "<p>PC Workman <a href=\"{P:/features/learning/}\">learns what is normal on your PC</a>, and that takes hours of real use. In the corner of My PC stands a monitor and a tower that fill up as it learns. Everyday work is known first; rare work, such as hard load, takes longer, up to 180 hours. A glance tells you how well it knows this PC today.</p>",
         "<p>PC Workman <a href=\"{P:/features/learning/}\">uczy się, co jest normalne na Twoim komputerze</a>, a to wymaga godzin prawdziwej pracy. W rogu Mojego PC stoją monitor i obudowa, które wypełniają się w miarę nauki. Najpierw poznaje codzienną pracę, a rzadkie sytuacje, jak ciężkie obciążenie, dochodzą dłużej, aż do 180 godzin. Jedno spojrzenie mówi, jak dobrze zna dziś ten komputer.</p>"),
        ("tabs", "What is behind the tabs", "Co kryją zakładki",
         "<ul><li><b>Efficiency:</b> what is busy now, live.</li><li><b>Health:</b> one score with its reasons, and a <a href=\"{P:/features/health-report/}\">report</a> you can save.</li>"
         "<li><b>Components:</b> your parts by their real names.</li><li><b>Startup:</b> what starts with Windows, as in <a href=\"{P:/features/startup-manager/}\">Startup Manager</a>.</li><li><b><a href=\"{P:/features/pc-map/}\">PC Map</a>:</b> the parts drawn, each clickable.</li></ul>",
         "<ul><li><b>Wydajność:</b> co jest teraz zajęte, na żywo.</li><li><b>Stan zdrowia:</b> jedna ocena z powodami i <a href=\"{P:/features/health-report/}\">raport</a> do zapisania.</li>"
         "<li><b>Komponenty:</b> Twoje części pod prawdziwymi nazwami.</li><li><b>Autostart:</b> co startuje z Windows, tak jak w <a href=\"{P:/features/startup-manager/}\">Menedżerze autostartu</a>.</li><li><b><a href=\"{P:/features/pc-map/}\">Mapa PC</a>:</b> narysowane podzespoły, każdy do kliknięcia.</li></ul>"),
        ("chat", "The assistant can stand beside it", "Asystent może stać obok",
         "<p>In 2.0.0 the chat with <a href=\"{P:/features/hck-gpt/}\">hck_GPT</a> can be placed on the right of any page. The page stays whole, so you can ask about the thing you are looking at.</p>",
         "<p>W 2.0.0 czat z <a href=\"{P:/features/hck-gpt/}\">hck_GPT</a> można postawić z prawej strony dowolnej strony programu. Strona zostaje cała, więc pytasz o to, na co właśnie patrzysz.</p>"),
    ],
    faq=[("Are the temperatures real?", "They come from the sensors your PC gives to Windows and to the graphics driver. An estimate is marked as an estimate, and a missing sensor as missing.",
          "Czy te temperatury są prawdziwe?", "Pochodzą z czujników, które komputer udostępnia systemowi i sterownikowi karty. Szacunek jest oznaczony jako szacunek, a brak czujnika jako brak."),
         ("Can I have more on the screen in a big window?", "Yes. The buttons and the words in them grow with the window, and the live tables show more rows.",
          "Czy w dużym oknie zobaczę więcej?", "Tak. Przyciski i napisy rosną razem z oknem, a tabele na żywo pokazują więcej wierszy."),
         ("Does it cost anything?", "No. PC Workman is free and open source, without an account.",
          "Czy to coś kosztuje?", "Nie. PC Workman jest darmowy i otwarty, bez konta.")],
    open=("\"My PC\" in the sidebar", "„Mój PC” na pasku z lewej"),
    related=["pc-map", "health-report", "learning"],
    quote=("The answer should be on the button. If you have to open five pages to learn that everything is fine, the program did not help.",
           "Odpowiedź ma być na przycisku. Jeśli trzeba otworzyć pięć stron, żeby się dowiedzieć, że wszystko gra, to program nie pomógł."),
    img=("my-pc/my-pc", 1104, 664))

# ── what changed ──────────────────────────────────────────────────────────
NEW["whats-changed"] = dict(
    crumb=("What changed since yesterday", "Co się zmieniło od wczoraj"),
    badge=("Feature &middot; Diagnosis", "Funkcja &middot; Diagnoza"),
    title=("What Changed on My PC Since Yesterday?", "Co się zmieniło w komputerze od wczoraj?"),
    h1=("What changed on my PC since yesterday?", "Co się zmieniło w komputerze od wczoraj?"),
    desc=("It worked yesterday, today it does not. PC Workman compares the last 24 hours with your PC's normal: drivers, Windows, startup, new programs, heat, disk.",
          "Wczoraj działało, dziś nie. PC Workman porównuje ostatnią dobę z normą komputera: sterowniki, Windows, autostart, nowe programy, temperatury, dysk."),
    keywords=("what changed on my PC, PC suddenly slow since yesterday, PC worked fine yesterday, new startup program, PC hotter than usual, what was installed recently Windows",
              "co się zmieniło w komputerze, komputer nagle wolny, wczoraj działał dziś nie, nowy program w autostarcie, komputer cieplejszy niż zwykle, co zostało zainstalowane"),
    tagline=("The first question of every repair is \"what did you change?\", and the honest answer is often \"nothing\". Now the PC can answer it itself.",
             "Pierwsze pytanie przy każdej naprawie brzmi „co zmieniałeś?”, a szczera odpowiedź to często „nic”. Teraz może odpowiedzieć sam komputer."),
    facts=[("24 h", "looked at in one answer", "sprawdzone w jednej odpowiedzi"), ("14", "days before them are this PC's normal", "wcześniejszych dni to norma komputera"),
           ("9", "kinds of change it looks for", "rodzajów zmian, których szuka"), ("1", "question to ask", "pytanie do zadania")],
    shot=("whats-changed/whats-changed", 1079, 217,
          "hck_GPT asked what changed since yesterday, against this PC's own normal: graphics card in games 74 °C, usually 67 °C. New in startup: Discord. Installed: OBS Studio. Drive C 38 GB less, 61 GB left. A different, heavier game also runs warmer.",
          "hck_GPT zapytany, co się zmieniło od wczoraj, względem normy tego komputera: karta graficzna w grach 74 °C, zwykle 67 °C. Nowe w autostarcie: Discord. Doinstalowane: OBS Studio. Dysk C o 38 GB mniej, zostaje 61 GB. Inna, cięższa gra też daje wyższą temperaturę.",
          "One question, one screen (demo data).", "Jedno pytanie, jeden ekran (dane pokazowe)."),
    sections=[
        ("looks", "What it looks for", "Czego szuka",
         "<ul><li><b>A sudden shutdown</b> since yesterday. <a href=\"{P:/features/why-it-turned-off/}\">Why it turned off</a> has its own page.</li>"
         "<li><b>A warmer graphics card</b> at the same kind of work, by 4 °C or more.</li>"
         "<li><b>More memory or processor in use</b> at the same kind of work, by 10 points or more.</li>"
         "<li><b>A new version</b> of Windows or of the graphics driver, or Memory Integrity switched.</li>"
         "<li><b>A new program in startup,</b> a newly installed one, and one seen here for the first time.</li>"
         "<li><b>A program that runs every day</b> and today does not.</li>"
         "<li><b>5 GB or more</b> of difference in free space on a drive.</li></ul>",
         "<ul><li><b>Nagłe wyłączenie</b> od wczoraj. <a href=\"{P:/features/why-it-turned-off/}\">Dlaczego się wyłączył</a> ma własną stronę.</li>"
         "<li><b>Cieplejsza karta</b> przy takiej samej pracy, o 4 °C lub więcej.</li>"
         "<li><b>Więcej zajętej pamięci albo procesora</b> przy takiej samej pracy, o 10 punktów lub więcej.</li>"
         "<li><b>Nowa wersja</b> Windows albo sterownika karty, a także przełączona integralność pamięci.</li>"
         "<li><b>Nowy program w autostarcie,</b> świeżo zainstalowany i taki, który działa tu pierwszy raz.</li>"
         "<li><b>Program, który działa codziennie,</b> a dziś go nie ma.</li>"
         "<li><b>5 GB lub więcej</b> różnicy w wolnym miejscu na dysku.</li></ul>"),
        ("same", "Work against the same work", "Praca z taką samą pracą",
         "<p>\"Warmer than yesterday\" means nothing if yesterday was e-mail and today is a game. That is why games are compared with games, and quiet hours with quiet hours, over the two weeks before. A heavier game can still be the reason, and then the answer says that too.</p>",
         "<p>„Cieplej niż wczoraj” nic nie znaczy, jeśli wczoraj była poczta, a dziś gra. Dlatego gry są porównane z grami, a spokojne godziny ze spokojnymi, z dwóch poprzednich tygodni. Powodem nadal może być cięższa gra i wtedy odpowiedź też to mówi.</p>"),
        ("nothing", "When nothing changed", "Gdy nic się nie zmieniło",
         "<p>Then it says so, and lists what was checked, so you know the quiet is real. With too little recorded, for example on the first day, it tells you that instead of guessing.</p>",
         "<p>Wtedy mówi to wprost i wymienia, co sprawdził, więc wiadomo, że cisza jest prawdziwa. Gdy zapisów jest za mało, na przykład pierwszego dnia, powie o tym zamiast zgadywać.</p>"),
    ],
    faq=[("Can it tell me what broke my PC?", "It gives you the short list of what is different, and that is where a repair starts. A change on the list is a hint, not proof.",
          "Czy powie mi, co zepsuło komputer?", "Da Ci krótką listę tego, co jest inne, a od tego zaczyna się naprawa. Zmiana na liście to wskazówka, nie dowód."),
         ("Can I look further back?", "Yes. Ask \"what changed in performance\", or open Activity Memory and look at an earlier day.",
          "Czy mogę spojrzeć dalej wstecz?", "Tak. Zapytaj „co się zmieniło w wydajności” albo otwórz Pamięć aktywności i obejrzyj wcześniejszy dzień."),
         ("Does it need the internet?", "No. It compares records kept on your PC.",
          "Czy potrzebuje internetu?", "Nie. Porównuje zapisy z Twojego komputera.")],
    open=("ask hck_GPT \"what changed since yesterday\"", "zapytaj hck_GPT „co się zmieniło od wczoraj”"),
    related=["why-it-turned-off", "time-travel", "learning"],
    quote=("A PC cannot tell you about yesterday unless somebody wrote yesterday down. So PC Workman writes it down.",
           "Komputer nie opowie o wczoraj, jeśli nikt tego wczoraj nie zapisał. Dlatego PC Workman zapisuje."),
    img=("whats-changed/whats-changed", 1079, 217))

# ── is it stable (at the address of the earlier Stability Tests page) ─────
NEW["stability-tests"] = dict(
    crumb=("Is my PC stable", "Czy komputer jest stabilny"),
    badge=("Feature &middot; Performance", "Funkcja &middot; Wydajność"),
    title=("Is My PC Stable? A Test With a Verdict | PC Workman", "Czy mój komputer jest stabilny? Test z werdyktem"),
    h1=("Is my PC stable?", "Czy mój komputer jest stabilny?"),
    desc=("Load the processor, memory and graphics card for up to 15 minutes and read one verdict: did they keep their speed once warm, and was the memory free of errors.",
          "Obciąż procesor, pamięć i kartę do 15 minut i przeczytaj jeden werdykt: czy na ciepło trzymają szybkość i czy pamięć działa bez błędów."),
    keywords=("is my PC stable, PC stability test free, CPU stress test with temperature, RAM error check Windows, stress test verdict, OCCT alternative",
              "czy komputer jest stabilny, test stabilności komputera, stress test procesora z temperaturą, sprawdzenie błędów RAM, alternatywa OCCT"),
    tagline=("Since 2.0.0 the stability test is part of the Benchmark: the points say how fast the PC is, and the rest of the time says whether it stays that way.",
             "Od 2.0.0 test stabilności jest częścią Benchmarku: punkty mówią, jak szybki jest komputer, a reszta czasu, czy taki pozostaje."),
    facts=[("10-15 min", "for this question", "na to pytanie"), ("95 °C", "on the processor ends the test", "na procesorze kończy test"),
           ("90 °C", "on the graphics card ends it too", "na karcie też go kończy"), ("1", "verdict in plain words", "werdykt zwykłymi słowami")],
    shot=("benchmark/benchmark", 1104, 664,
          "Benchmark result with the stability part: the processor ends at 97% of its starting speed, the graphics card at 99% at 65 °C, so the cooling keeps up. Memory checked with patterns of 512 MB, no errors. A chart of the temperature during the test.",
          "Wynik Benchmarku z częścią o stabilności: procesor kończy z 97% szybkości z początku, karta z 99% przy 65 °C, więc chłodzenie nadąża. Pamięć sprawdzona wzorcami 512 MB, bez błędów. Wykres temperatury w czasie testu.",
          "Three lines answer the question: processor 97%, card 99%, memory without errors.", "Trzy linie odpowiadają na pytanie: procesor 97%, karta 99%, pamięć bez błędów."),
    sections=[
        ("what", "What it checks", "Co sprawdza",
         "<ul><li><b>Speed once warm.</b> A PC that ends at 97% of its starting speed cools itself well. One that ends at 70% is slowing down to protect itself.</li>"
         "<li><b>Memory.</b> Patterns are written and read back during the test. Any mismatch is an error, not a guess.</li>"
         "<li><b>Temperature.</b> The whole run is drawn, and the test ends by itself at the limits above. Without a processor sensor it watches the clock.</li></ul>",
         "<ul><li><b>Szybkość na ciepło.</b> Komputer, który kończy z 97% początkowej szybkości, dobrze się chłodzi. Taki, który kończy z 70%, zwalnia, żeby się chronić.</li>"
         "<li><b>Pamięć.</b> W czasie testu zapisywane i odczytywane są wzorce. Każda niezgodność to błąd, a nie zgadywanie.</li>"
         "<li><b>Temperatura.</b> Cały przebieg jest narysowany, a test sam kończy się przy granicach podanych wyżej. Bez czujnika procesora pilnuje zegara.</li></ul>"),
        ("run", "How to run it", "Jak go zrobić",
         "<ol><li>Close games and heavy programs.</li><li>Open <a href=\"{P:/features/benchmark/}\">Benchmark</a>, choose Overall and 10 or 15 minutes.</li><li>Read the verdict next to the points.</li></ol>"
         "<p>If the PC goes out during the test, that is an answer too. The next start of PC Workman shows <a href=\"{P:/features/why-it-turned-off/}\">what most likely happened</a>.</p>",
         "<ol><li>Zamknij gry i ciężkie programy.</li><li>Otwórz <a href=\"{P:/features/benchmark/}\">Benchmark</a>, wybierz Ogólny i 10 albo 15 minut.</li><li>Przeczytaj werdykt obok punktów.</li></ol>"
         "<p>Jeśli komputer zgaśnie w czasie testu, to też jest odpowiedź. Następny start PC Workmana pokaże, <a href=\"{P:/features/why-it-turned-off/}\">co się najpewniej stało</a>.</p>"),
        ("others", "Prime95, OCCT, MemTest86", "Prime95, OCCT, MemTest86",
         "<p>For an overclock, Prime95 and OCCT push harder and longer and find the last unstable millivolt. For memory you really suspect, MemTest86 overnight is the right tool. This test answers the everyday question: is this PC fine under a load I would give it?</p>",
         "<p>Przy podkręcaniu Prime95 i OCCT męczą mocniej i dłużej i znajdą ostatni niestabilny miliwolt. Do pamięci, którą naprawdę podejrzewasz, właściwym narzędziem jest MemTest86 zostawiony na noc. Ten test odpowiada na codzienne pytanie: czy ten komputer da sobie radę z pracą, jaką mu daję?</p>"),
    ],
    faq=[("How long should a stability test run?", "For everyday use 10 to 15 minutes show whether the cooling keeps up. For an overclock, hours, with a dedicated tool.",
          "Jak długo powinien trwać test stabilności?", "Do codziennego użytku 10 do 15 minut pokaże, czy chłodzenie nadąża. Przy podkręcaniu godziny, w osobnym narzędziu."),
         ("Where did the Stability Tests page go?", "Its place in the sidebar is now Benchmark, which does the same and adds points you can compare later. The check of PC Workman's own files is at the bottom of that page.",
          "Gdzie zniknęła strona Testy stabilności?", "Jej miejsce na pasku zajął Benchmark, który robi to samo i dokłada punkty do późniejszego porównania. Sprawdzenie własnych plików PC Workmana jest na dole tej strony."),
         ("Is a stress test dangerous for a PC?", "A healthy PC protects itself by slowing down, and this test has its own temperature limits. On a laptop plug in the charger first.",
          "Czy taki test może zaszkodzić komputerowi?", "Zdrowy komputer sam się chroni, zwalniając, a ten test ma własne granice temperatury. Na laptopie najpierw podłącz zasilacz.")],
    open=("Benchmark in the sidebar", "Benchmark na pasku z lewej"),
    related=["benchmark", "why-it-turned-off", "health-report"],
    quote=("A test should end with a sentence, not with a log.",
           "Test powinien kończyć się zdaniem, a nie dziennikiem."),
    img=("benchmark/benchmark", 1104, 664))
