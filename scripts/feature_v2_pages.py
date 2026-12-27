"""Contents of the pages that came with 2.0.0 (EN, PL). Built by scripts/feature_v2.py.

Every text is a pair (English, Polish). {P:/x/} is a link to the same page in
the language of the reader. Numbers come from the code and its tests.
"""

PAGES = {}

# ── can I run it ──────────────────────────────────────────────────────────
PAGES["can-i-run-it"] = dict(
    crumb=("Can I run it", "Czy pójdzie ta gra"),
    badge=("Feature &middot; Games", "Funkcja &middot; Gry"),
    title=("Can I Run It? Check {N} Games, No Download | PC Workman", "Czy pójdzie mi ta gra? Sprawdź {N} gier bez instalacji"),
    h1=("Can I run it? {N} games against your PC", "Czy pójdzie mi ta gra? {N} gier i Twój komputer"),
    desc=("Pick a game, a graphics card and your RAM and see whether it will run. It works in your browser, nothing to install. 2.0.0 knows your PC by itself.",
          "Wybierz grę, kartę graficzną i pamięć, a zobaczysz, czy pójdzie. Działa w przeglądarce, bez instalowania. Wersja 2.0.0 sama zna Twój komputer."),
    keywords=("can I run it, can my PC run this game, system requirements checker, game requirements offline, can I run it without download, will my graphics card run",
              "czy pójdzie mi gra, czy odpalę grę, wymagania sprzętowe gier, sprawdzanie wymagań gry, czy moja karta uciągnie"),
    tagline=("Check any of {N} games here, on this page. In PC Workman you only type the name: it already knows your graphics card, processor, memory and free disk space.",
             "Sprawdź dowolną z {N} gier tutaj, na tej stronie. W PC Workmanie wpisujesz tylko nazwę: program zna już Twoją kartę, procesor, pamięć i wolne miejsce na dysku."),
    facts=[("{N}", "games with their requirements", "gier z wymaganiami"), ("4", "parts compared in the program", "podzespoły porównane w programie"),
           ("0", "programs to install for this check", "programów do zainstalowania na tę próbę"), ("0", "answers sent anywhere", "odpowiedzi wysłanych gdziekolwiek")],
    sections=[
        ("check", "Check a game", "Sprawdź grę", "{CHECKER}", "{CHECKER}"),
        ("popular", "Popular games at a glance", "Popularne gry w skrócie",
         "<p>Minimum and recommended, as the makers publish them (December 2026).</p>{TABLE}",
         "<p>Minimalne i zalecane, tak jak podają je twórcy (grudzień 2026).</p>{TABLE}"),
        ("program", "What PC Workman adds", "Co dodaje PC Workman",
         "<p>On this page you choose the parts. In PC Workman 2.0.0 you type \"can I run Helldivers 2\" and the answer is already about your PC, with the verdict first.</p>"
         "{IMG:can-i-run-it/cyberpunk|1102|292|hck_GPT asked can i run cyberpunk on an rtx 4060: probably not, the RAM is below the minimum. Graphics, RAM, processor and disk each on its own line with minimum and recommended.|A card named in the question is used instead of yours. Here the card is fine and 8 GB of memory is what stops it.}"
         "<ul><li>It names the part that decides, so you know what to upgrade and what to leave.</li><li>\"On an RTX 4060\" checks a card you do not own yet, next to the rest of your PC.</li><li>A game that is not in the list is said to be unknown. It is never guessed.</li><li>It works without internet, because the list ships with the program.</li></ul>",
         "<p>Na tej stronie wybierasz części. W PC Workmanie 2.0.0 piszesz „pójdzie mi Helldivers 2?”, a odpowiedź jest od razu o Twoim komputerze, z werdyktem na początku.</p>"
         "{IMG:can-i-run-it/cyberpunk|1102|292|hck_GPT zapytany, czy pójdzie Cyberpunk na RTX 4060: raczej nie, RAM jest poniżej minimum. Karta, RAM, procesor i dysk, każde w osobnej linii z minimum i zalecanymi.|Karta podana w pytaniu zastępuje Twoją. Tutaj karta wystarcza, a zatrzymuje 8 GB pamięci.}"
         "<ul><li>Wskazuje część, która decyduje, więc wiesz, co wymienić, a co zostawić.</li><li>„Na RTX 4060” sprawdza kartę, której jeszcze nie masz, obok reszty Twojego komputera.</li><li>O grze spoza listy mówi wprost, że jej nie zna. Nie zgaduje.</li><li>Działa bez internetu, bo lista jest w programie.</li></ul>"),
        ("limits", "What this check cannot know", "Czego ta próba nie wie",
         "<p>Published requirements rarely say at what resolution or how many frames per second they were measured, and a patch can change them. Cards are compared on one rough scale, laptop cards are slower than desktop ones with the same number, and this page does not check your processor. Treat \"it will run\" as a good sign, and remember the store's refund window when you are close to the line.</p>",
         "<p>Opublikowane wymagania rzadko mówią, dla jakiej rozdzielczości i ilu klatek powstały, a aktualizacja gry może je zmienić. Karty są porównane na jednej przybliżonej skali, laptopowe są wolniejsze od stacjonarnych o tym samym numerze, a ta strona nie sprawdza procesora. „Pójdzie” to dobry znak, a gdy jesteś blisko granicy, pamiętaj o zwrotach w sklepie.</p>"),
    ],
    faq=[("Do I have to download anything to check a game?", "No. Pick the game, the card and the memory above. The list is loaded once and the comparison runs in your browser.",
          "Czy muszę coś pobrać, żeby sprawdzić grę?", "Nie. Wybierz wyżej grę, kartę i pamięć. Lista wczytuje się raz, a porównanie działa w Twojej przeglądarce."),
         ("Where do the requirements come from?", "From what the makers publish on Steam, and for a few games sold elsewhere from what the maker publishes about them. The list is from December 2026.",
          "Skąd są te wymagania?", "Z tego, co twórcy publikują na Steamie, a dla kilku gier sprzedawanych gdzie indziej z tego, co podaje o nich producent. Lista jest z grudnia 2026."),
         ("How do I find out which graphics card I have?", "Press Ctrl+Shift+Esc, open Performance and choose GPU: the name is in the top right corner. PC Workman reads it by itself.",
          "Jak sprawdzić, jaką mam kartę graficzną?", "Naciśnij Ctrl+Shift+Esc, otwórz Wydajność i wybierz GPU: nazwa jest w prawym górnym rogu. PC Workman odczytuje ją sam."),
         ("The game runs, but badly. What now?", "After you play, PC Workman 2.0.0 says what held the game back: the card, the processor, memory, heat or a frame limit.",
          "Gra działa, ale słabo. Co teraz?", "Po graniu PC Workman 2.0.0 powie, co hamowało grę: karta, procesor, pamięć, ciepło czy limit klatek.")],
    open=("ask hck_GPT \"can I run\" and the name of the game", "zapytaj hck_GPT „czy pójdzie mi” i podaj nazwę gry"),
    related=["game-verdict", "games", "upgrade-readiness"],
    quote=("Comparing two lists of parts should not need an installer. That is why this check also works here, on a page.",
           "Porównanie dwóch list podzespołów nie powinno wymagać instalatora. Dlatego ta próba działa też tutaj, na stronie."),
    img=("can-i-run-it/cyberpunk", 1102, 292))

# ── why it turned off ─────────────────────────────────────────────────────
PAGES["why-it-turned-off"] = dict(
    crumb=("Why did it turn off", "Dlaczego się wyłączył"),
    badge=("Feature &middot; Diagnosis", "Funkcja &middot; Diagnoza"),
    title=("Why Did My PC Turn Off by Itself? A Reason, Not a Code", "Dlaczego komputer sam się wyłączył? Przyczyna, nie kod"),
    h1=("Why did my PC turn off by itself?", "Dlaczego komputer sam się wyłączył?"),
    desc=("The Windows log next to the last recorded minutes: was it a blue screen, heat, power, sleep or hardware, and how sure is that. In PC Workman 2.0.0.",
          "Dziennik Windows obok ostatnich zapisanych minut: niebieski ekran, ciepło, prąd, uśpienie czy sprzęt, i na ile to pewne. W PC Workman 2.0.0."),
    keywords=("why did my PC turn off by itself, PC shuts down randomly while gaming, Kernel-Power 41 meaning, event 41 no bugcheck, sudden shutdown no blue screen",
              "komputer sam się wyłącza, komputer gaśnie podczas gry, Kernel-Power 41 co to, nagłe wyłączenie bez niebieskiego ekranu"),
    tagline=("Windows writes \"Kernel-Power 41\" and leaves you with it. PC Workman adds what your PC was doing in its last minutes and turns it into one sentence, with how sure that sentence is.",
             "Windows zapisuje „Kernel-Power 41” i na tym kończy. PC Workman dokłada to, co komputer robił w ostatnich minutach, i zamienia to w jedno zdanie z informacją, jak bardzo jest pewne."),
    facts=[("9", "kinds of sudden shutdown told apart", "rodzajów nagłego wyłączenia"), ("60", "days back in one window", "dni wstecz w jednym oknie"),
           ("7", "days of changes checked before each one", "dni zmian sprawdzonych przed każdym"), ("0", "admin rights needed", "potrzebnych uprawnień administratora")],
    shot=("why-it-turned-off/why-it-turned-off", 760, 591,
          "Window Why did it turn off, five sudden shutdowns in 60 days: a blue screen of the graphics card or its driver, recorded by Windows, with the error code, the last minutes, a new driver two days earlier and what to do. Below: it went out under load, most likely; the power went before Windows had finished shutting down; most likely heat.",
          "Okno Dlaczego się wyłączył, pięć nagłych wyłączeń w 60 dni: niebieski ekran karty graficznej lub jej sterownika, zapisany przez Windows, z kodem błędu, ostatnimi minutami, nowym sterownikiem dwa dni wcześniej i radą. Niżej: zgasł pod obciążeniem, najpewniej; prąd zniknął, zanim Windows skończył się zamykać; najpewniej przegrzanie.",
          "Every sudden shutdown of the last 60 days, the newest open (demo data).", "Każde nagłe wyłączenie z ostatnich 60 dni, najnowsze rozwinięte (dane pokazowe)."),
    sections=[
        ("kinds", "What it can tell apart", "Co potrafi rozróżnić",
         "<p>The same \"41\" in the log can mean very different things:</p><div class=\"ft-table-wrap\"><table><thead><tr><th>What happened</th><th>What shows it</th><th>How sure</th></tr></thead><tbody>"
         "<tr><td>A blue screen</td><td>the stop code in the Windows log, with its name</td><td>recorded by Windows</td></tr>"
         "<tr><td>A hardware error</td><td>a report from the mainboard at the next start</td><td>recorded by Windows</td></tr>"
         "<tr><td>The power button</td><td>the time it was pressed</td><td>recorded by Windows</td></tr>"
         "<tr><td>Heat</td><td>the last minutes: processor from 95 &deg;C or graphics card from 90 &deg;C</td><td>most likely</td></tr>"
         "<tr><td>Power under load</td><td>the card or processor busy right before, no error</td><td>most likely</td></tr>"
         "<tr><td>Power cut while closing</td><td>Windows was already shutting down</td><td>most likely</td></tr>"
         "<tr><td>Power cut during sleep</td><td>the PC was asleep</td><td>most likely</td></tr>"
         "<tr><td>Quiet</td><td>no load, no error: fits a cut at the wall</td><td>open</td></tr>"
         "<tr><td>Unknown</td><td>no record of the last minutes</td><td>open</td></tr></tbody></table></div>",
         "<p>To samo „41” w dzienniku może oznaczać bardzo różne rzeczy:</p><div class=\"ft-table-wrap\"><table><thead><tr><th>Co się stało</th><th>Po czym to widać</th><th>Jak pewne</th></tr></thead><tbody>"
         "<tr><td>Niebieski ekran</td><td>kod błędu w dzienniku Windows, z nazwą</td><td>zapisane przez Windows</td></tr>"
         "<tr><td>Błąd sprzętu</td><td>zgłoszenie z płyty głównej przy następnym starcie</td><td>zapisane przez Windows</td></tr>"
         "<tr><td>Przycisk zasilania</td><td>godzina wciśnięcia</td><td>zapisane przez Windows</td></tr>"
         "<tr><td>Przegrzanie</td><td>ostatnie minuty: procesor od 95 &deg;C lub karta od 90 &deg;C</td><td>najpewniej</td></tr>"
         "<tr><td>Zasilanie pod obciążeniem</td><td>karta lub procesor zajęte tuż przed, bez błędu</td><td>najpewniej</td></tr>"
         "<tr><td>Prąd odcięty przy zamykaniu</td><td>Windows już się wyłączał</td><td>najpewniej</td></tr>"
         "<tr><td>Prąd odcięty w uśpieniu</td><td>komputer spał</td><td>najpewniej</td></tr>"
         "<tr><td>Cisza</td><td>bez obciążenia i błędu: pasuje do zaniku prądu w gniazdku</td><td>otwarte</td></tr>"
         "<tr><td>Nieznane</td><td>brak zapisu ostatnich minut</td><td>otwarte</td></tr></tbody></table></div>"),
        ("how", "Facts first, then the conclusion", "Najpierw fakty, potem wniosek",
         "<p>Each entry keeps the two apart. First what was recorded: the error code, the load and temperature of the last minutes, and what changed on the PC in the week before, such as a driver or a Windows update. Those changes are marked as a hint, not proof. Then one sentence, and one thing to do about it.</p>"
         "<p>When most of them went the same way, the first line says so.</p>",
         "<p>Każdy wpis trzyma je osobno. Najpierw to, co zapisano: kod błędu, obciążenie i temperatury z ostatnich minut oraz to, co zmieniło się na komputerze w tygodniu wcześniej, jak sterownik albo aktualizacja Windows. Te zmiany są oznaczone jako wskazówka, nie dowód. Potem jedno zdanie i jedna rzecz do zrobienia.</p>"
         "<p>Gdy większość wyłączeń przebiegła tak samo, mówi o tym pierwsza linia.</p>"),
        ("normal", "Not every shutdown is a fault", "Nie każde wyłączenie to awaria",
         "<p>Switch the power strip off too early and Windows writes the same event as for a failing power supply. PC Workman sees that Windows was already closing, says it, and leaves it out of the health score. And when the PC restarted at night in the ordinary way, hck_GPT knows who asked for it: you, Windows Update or a program.</p>",
         "<p>Wyłącz listwę za wcześnie, a Windows zapisze to samo zdarzenie, co przy padającym zasilaczu. PC Workman widzi, że Windows już się zamykał, mówi o tym i nie liczy tego do oceny zdrowia. A gdy komputer w nocy zwyczajnie się zrestartował, hck_GPT wie, kto o to poprosił: Ty, Windows Update czy program.</p>"),
        ("limits", "What it cannot know", "Czego nie wie",
         "<p>No program can measure the voltage in the wall after the light went out. Power and heat are therefore \"most likely\", never certain. The last minutes exist only if PC Workman was running, so let it start with Windows. And a fault that leaves no trace in the log stays open, in plain words.</p>",
         "<p>Żaden program nie zmierzy napięcia w gniazdku, gdy światło już zgasło. Dlatego zasilanie i ciepło są „najpewniej”, nigdy na pewno. Ostatnie minuty istnieją tylko wtedy, gdy PC Workman działał, więc pozwól mu startować z Windowsem. A usterka, która nie zostawiła śladu w dzienniku, pozostaje otwarta i tak jest nazwana.</p>"),
    ],
    faq=[("What does Kernel-Power 41 mean?", "Only that Windows started without having been closed properly. It is the result, not the cause. The cause has to be read from the other records and from what the PC was doing.",
          "Co znaczy Kernel-Power 41?", "Tylko to, że Windows wystartował, choć wcześniej nie został poprawnie zamknięty. To skutek, nie przyczyna. Przyczynę trzeba odczytać z innych zapisów i z tego, co komputer robił."),
         ("My PC turns off only in games. Is it the power supply?", "Often, but heat looks the same from the outside. If the last minutes show high load and normal temperatures, power is the first suspect; with 95 °C on the processor, clean the cooling first.",
          "Komputer gaśnie tylko w grach. Czy to zasilacz?", "Często, ale przegrzanie wygląda z zewnątrz tak samo. Gdy ostatnie minuty pokazują duże obciążenie i normalne temperatury, pierwszym podejrzanym jest zasilanie; przy 95 °C na procesorze najpierw wyczyść chłodzenie."),
         ("Is the log sent anywhere?", "No. It is read on your PC, and reading it changes nothing.",
          "Czy dziennik jest gdzieś wysyłany?", "Nie. Jest czytany na Twoim komputerze, a samo czytanie niczego nie zmienia."),
         ("Can I show it to someone who will help?", "Yes. The window has a \"Report for a forum\" link: your parts, the shutdowns and the changes of the week, without your name or serial numbers.",
          "Czy mogę to pokazać komuś, kto pomoże?", "Tak. W oknie jest link „Raport na forum”: podzespoły, wyłączenia i zmiany z tygodnia, bez Twojego imienia i numerów seryjnych.")],
    open=("click the red band in Activity Memory, or ask hck_GPT \"why did my PC turn off\"", "kliknij czerwony pas w Pamięci aktywności albo zapytaj hck_GPT „czemu komputer się wyłączył”"),
    related=["time-travel", "health-report", "stability-tests"],
    quote=("A code in a log is not an answer. I wanted a window that says what it knows, what it only suspects, and what to do first.",
           "Kod w dzienniku to nie odpowiedź. Chciałem okna, które mówi, co wie, co tylko podejrzewa i od czego zacząć."),
    img=("why-it-turned-off/why-it-turned-off", 760, 591))

# ── game verdict ──────────────────────────────────────────────────────────
PAGES["game-verdict"] = dict(
    crumb=("What held the game back", "Co hamowało grę"),
    badge=("Feature &middot; Games", "Funkcja &middot; Gry"),
    title=("CPU or GPU Bottleneck? What Held Your Game Back", "Procesor czy karta? Sprawdź, co hamowało grę"),
    h1=("What held your game back?", "Co hamowało Twoją grę?"),
    desc=("After a game, one sentence says what the limit was: graphics card, processor, VRAM, RAM, heat or a frame cap, and which setting to change.",
          "Po grze PC Workman 2.0.0 mówi jednym zdaniem, co było granicą: karta, procesor, VRAM, RAM, ciepło czy limit klatek, przez ile czasu i które ustawienie zmienić."),
    keywords=("CPU or GPU bottleneck, how to check bottleneck while gaming, low GPU usage in games, single thread bottleneck, VRAM full stutter, bottleneck checker",
              "wąskie gardło procesor czy karta, jak sprawdzić bottleneck, niskie użycie karty w grach, brakuje VRAM, co hamuje grę"),
    tagline=("Bottleneck calculators guess from two part names. PC Workman watches the game you really played and says what was at its limit, for how long, and what will not help.",
             "Kalkulatory wąskiego gardła zgadują z dwóch nazw. PC Workman patrzy na grę, w którą naprawdę grałeś, i mówi, co było na granicy, jak długo i co nie pomoże."),
    facts=[("6", "possible limits told apart", "możliwych hamulców"), ("3 s", "between two looks at the game", "między kolejnymi spojrzeniami"),
           ("2 min", "of play are enough", "gry wystarczą"), ("0", "contact with the game's process", "kontaktu z procesem gry")],
    shot=("game-verdict/what-held-it-back", 708, 205,
          "What held the game back, Red Dead Redemption 2: the graphics card was the limit, that is how it should be in games. Bar: card at its limit 75%, processor 13%, room to spare 12%, 60 minutes in the game. The card's memory was full for 12% of the time. Advice: lower the resolution or turn on DLSS or FSR, a faster processor will not help here.",
          "Co hamowało grę, Red Dead Redemption 2: granicą była karta graficzna, tak ma być w grach. Pasek: karta na granicy 75%, procesor 13%, zapas 12%, 60 minut gry. Pamięć karty była pełna przez 12% czasu. Rada: obniż rozdzielczość albo włącz DLSS lub FSR, szybszy procesor tu nie pomoże.",
          "The verdict on My PC, GAMING (demo session).", "Werdykt w Mój PC, GAMING (sesja pokazowa)."),
    sections=[
        ("limits", "Six limits, six different fixes", "Sześć hamulców, sześć różnych rad",
         "<div class=\"ft-table-wrap\"><table><thead><tr><th>The limit</th><th>What helps</th><th>What does not</th></tr></thead><tbody>"
         "<tr><td>Graphics card</td><td>lower resolution or shadows, DLSS / FSR</td><td>a faster processor</td></tr>"
         "<tr><td>Processor, often one thread</td><td>fewer people on screen, shorter draw distance, less physics</td><td>a lower resolution</td></tr>"
         "<tr><td>Memory of the card (VRAM)</td><td>textures one step down</td><td>a faster processor</td></tr>"
         "<tr><td>RAM</td><td>closing the browser; more RAM if it repeats</td><td>a new graphics card</td></tr>"
         "<tr><td>Heat</td><td>dust out, better airflow</td><td>a faster part in the same case</td></tr>"
         "<tr><td>A frame limit</td><td>V-Sync, the limit in the game or the driver</td><td>new hardware</td></tr></tbody></table></div>"
         "<p>Sometimes nothing was the limit, and it says that too.</p>",
         "<div class=\"ft-table-wrap\"><table><thead><tr><th>Hamulec</th><th>Co pomaga</th><th>Co nie pomoże</th></tr></thead><tbody>"
         "<tr><td>Karta graficzna</td><td>niższa rozdzielczość lub cienie, DLSS / FSR</td><td>szybszy procesor</td></tr>"
         "<tr><td>Procesor, często jeden wątek</td><td>mniejszy tłum, krótszy zasięg rysowania, mniej fizyki</td><td>niższa rozdzielczość</td></tr>"
         "<tr><td>Pamięć karty (VRAM)</td><td>tekstury o jeden stopień niżej</td><td>szybszy procesor</td></tr>"
         "<tr><td>RAM</td><td>zamknięcie przeglądarki; więcej RAM-u, gdy się powtarza</td><td>nowa karta graficzna</td></tr>"
         "<tr><td>Ciepło</td><td>czyszczenie z kurzu, lepszy przepływ powietrza</td><td>szybsza część w tej samej obudowie</td></tr>"
         "<tr><td>Limit klatek</td><td>V-Sync, limit w grze albo w sterowniku</td><td>nowy sprzęt</td></tr></tbody></table></div>"
         "<p>Czasem nic nie było hamulcem i to też jest powiedziane.</p>"),
        ("thread", "Why \"CPU 35%\" can still be the problem", "Dlaczego „procesor 35%” może być problemem",
         "<p>Many games lean on one thread. On a processor with twelve threads, one of them can be completely full while the average says 35%. Task Manager shows that average by default, and you look for the fault somewhere else. PC Workman looks at the game's busiest thread, so it sees the limit the average hides.</p>",
         "<p>Wiele gier opiera się na jednym wątku. W procesorze z dwunastoma wątkami jeden może być zajęty do końca, a średnia pokaże 35%. Menedżer zadań domyślnie pokazuje tę średnią, więc szukasz winy gdzie indziej. PC Workman patrzy na najbardziej zajęty wątek gry, więc widzi hamulec, który średnia ukrywa.</p>"),
        ("safe", "Safe next to anti-cheat", "Bezpieczne przy anti-cheacie",
         "<p>The game's process is never opened. The numbers come from the system's own list of processes and from the graphics driver. Only the time with the game in front counts, so a pause or a look at Discord does not spoil the verdict. It is saved while you play, so a crash does not lose it.</p>",
         "<p>Proces gry nigdy nie jest otwierany. Liczby pochodzą z systemowej listy procesów i ze sterownika karty. Liczy się tylko czas z grą na wierzchu, więc pauza albo zerknięcie na Discorda nie psuje werdyktu. Zapisuje się w trakcie grania, więc awaria gry go nie zgubi.</p>"),
        ("honest", "What it does not do", "Czego nie robi",
         "<p>It does not measure every single frame. For frame time graphs use CapFrameX or PresentMon. FPS and the frame limit need RivaTuner running; without it the other limits still work. The first two minutes of a game are too little to say anything, and then it says nothing.</p>",
         "<p>Nie mierzy każdej klatki z osobna. Do wykresów czasu klatki użyj CapFrameX albo PresentMon. Do liczby klatek i wykrycia limitu potrzebny jest działający RivaTuner; bez niego reszta działa dalej. Pierwsze dwie minuty gry to za mało, żeby coś powiedzieć, i wtedy program milczy.</p>"),
    ],
    faq=[("Is a GPU at 99% bad?", "No. In a game it means the card gives everything it has. That is how it should be. Look for a problem when the card has room and the game is still slow.",
          "Czy karta na 99% to coś złego?", "Nie. W grze znaczy to, że karta daje z siebie wszystko. Tak ma być. Problemu szukaj wtedy, gdy karta ma zapas, a gra i tak działa wolno."),
         ("Why do bottleneck calculators disagree with my games?", "They know two names and nothing about your game, resolution or settings. The same PC can be limited by the card in one game and by the processor in the next.",
          "Czemu kalkulatory wąskiego gardła nie zgadzają się z moimi grami?", "Znają dwie nazwy i nic więcej: ani gry, ani rozdzielczości, ani ustawień. Ten sam komputer w jednej grze hamuje karta, a w następnej procesor."),
         ("Does it touch the game?", "No. It does not open, change or inject anything into the game. It reads the system's list of processes, as Task Manager does.",
          "Czy to dotyka gry?", "Nie. Program niczego w grze nie otwiera, nie zmienia i nie wstrzykuje. Czyta systemową listę procesów, tak jak Menedżer zadań.")],
    open=("My PC, GAMING, or ask hck_GPT \"what held my game back\"", "Mój PC, GAMING, albo zapytaj hck_GPT „co hamowało grę”"),
    related=["can-i-run-it", "overlay", "upgrade-readiness"],
    quote=("The part I like most is the last column of that table. Knowing what will not help can save you a pointless upgrade.",
           "Najbardziej lubię ostatnią kolumnę tej tabeli. Wiedza, co nie pomoże, potrafi oszczędzić niepotrzebnego zakupu."),
    img=("game-verdict/what-held-it-back", 708, 205))

# ── safety net ────────────────────────────────────────────────────────────
PAGES["safety-net"] = dict(
    crumb=("The safety net", "Siatka bezpieczeństwa"),
    badge=("Feature &middot; Safety", "Funkcja &middot; Bezpieczeństwo"),
    title=("Undo Everything: How PC Workman Takes Changes Back", "Cofnij wszystko: jak PC Workman oddaje zmiany"),
    h1=("Undo everything, even after a crash", "Cofnij wszystko, nawet po awarii"),
    desc=("PC Workman 2.0.0 writes every temporary change down before making it, wakes paused apps if it disappears, has a safe mode and keeps daily copies of your history.",
          "PC Workman 2.0.0 zapisuje każdą chwilową zmianę, zanim ją zrobi, budzi wstrzymane programy, gdyby zniknął, ma tryb bezpieczny i trzyma codzienne kopie historii."),
    keywords=("is PC optimizer safe, undo PC optimization, restore Windows services after optimizer, safe system utility Windows, restore point before drivers",
              "czy optymalizator jest bezpieczny, cofnięcie optymalizacji, przywrócenie usług Windows, bezpieczny program do optymalizacji, punkt przywracania"),
    tagline=("An optimizer is only as good as its way back. This is ours: one button, one list, and a plan for the moment when the program itself is gone.",
             "Optymalizator jest wart tyle, ile jego droga powrotna. Nasza to jeden przycisk, jedna lista i plan na chwilę, w której samego programu już nie ma."),
    facts=[("1", "button that takes it all back", "przycisk, który cofa wszystko"), ("0.3 s|0,3 s", "until a paused app was awake in our test", "i wstrzymany program znów działał w naszej próbie"),
           ("3", "daily copies of your history", "codzienne kopie historii"), ("3", "failed starts switch safe mode on", "nieudane starty włączają tryb bezpieczny")],
    shot=("safety-net/changed-right-now", 820, 591,
          "List of changes, tab Changed right now, with a red button Undo everything: Spotify slowed down, Discord paused, OneDrive slowed down, services SysMain and WSearch stopped, power plan Balanced changed by TURBO, each with its time.",
          "Lista zmian, karta Teraz zmienione, z czerwonym przyciskiem Cofnij wszystko: Spotify spowolniony, Discord wstrzymany, OneDrive spowolniony, usługi SysMain i WSearch zatrzymane, plan zasilania zmieniony przez TURBO, każde z godziną.",
          "Everything that is different right now, in one place (demo data).", "Wszystko, co w tej chwili jest inne, w jednym miejscu (dane pokazowe)."),
    sections=[
        ("first", "Written down first, changed second", "Najpierw zapis, potem zmiana",
         "<p>Before PC Workman slows an app down, pauses it, stops a service for TURBO or switches the power plan, it saves on the disk what was there before. If that note cannot be saved, nothing is changed. If the power goes in the middle of a game, the next start of PC Workman puts your services and power plan back.</p>",
         "<p>Zanim PC Workman spowolni program, wstrzyma go, zatrzyma usługę dla TURBO albo przełączy plan zasilania, zapisuje na dysku, jak było wcześniej. Jeśli zapis się nie uda, nic się nie zmienia. Gdy prąd zniknie w środku gry, następny start PC Workmana przywróci usługi i plan zasilania.</p>"),
        ("guardian", "If PC Workman itself disappears", "Gdy zniknie sam PC Workman",
         "<p>A paused app cannot wake itself. So while one is paused, a second tiny process watches PC Workman, and when PC Workman disappears, it wakes the app and ends. In our test on the built program the app was awake 0.3 seconds later. When nothing is paused, the guardian does not exist.</p>",
         "<p>Wstrzymany program sam się nie obudzi. Dlatego na ten czas powstaje drugi, maleńki proces, który pilnuje PC Workmana, a gdy PC Workman zniknie, budzi program i się kończy. W naszej próbie na gotowym programie trwało to 0,3 sekundy. Gdy nic nie jest wstrzymane, strażnika nie ma.</p>"),
        ("busy", "It checks whether you are using it", "Sprawdza, czy z czegoś korzystasz",
         "<p>An app is left alone, and the card says why, when it</p><ul><li>plays or records sound, so a call is not cut;</li><li>has the microphone or the camera open;</li><li>is moving files;</li><li>has an unsaved document in its window;</li><li>cannot be checked. Not knowing counts as \"leave it\".</li></ul><p>By default apps are only slowed down, with Windows' own efficiency mode. A full pause is your choice.</p>",
         "<p>Program zostaje w spokoju, a karta mówi dlaczego, gdy</p><ul><li>odtwarza lub nagrywa dźwięk, żeby nie urwać rozmowy;</li><li>ma otwarty mikrofon albo kamerę;</li><li>przenosi pliki;</li><li>ma w oknie niezapisany dokument;</li><li>nie da się go sprawdzić. Brak pewności znaczy „zostaw”.</li></ul><p>Domyślnie programy są tylko spowalniane, własnym trybem wydajności Windows. Pełne wstrzymanie to Twój wybór.</p>"),
        ("admin", "Administrator only when you allow it", "Administrator tylko za Twoją zgodą",
         "<p>PC Workman runs as an ordinary user. Where a function needs more, there is a button, <b>Allow as administrator</b>. Windows asks you, the program opens on the same page and says what works now. The next start is an ordinary one again. The Microsoft Store version does not have the button, because Windows does not allow it there.</p>",
         "<p>PC Workman działa jako zwykły użytkownik. Gdzie funkcja potrzebuje więcej, jest przycisk <b>Zezwól jako administrator</b>. Windows pyta Ciebie, program otwiera się na tej samej stronie i mówi, co teraz działa. Następny start jest znów zwykły. W wersji ze Sklepu Microsoft przycisku nie ma, bo Windows tam na to nie pozwala.</p>"),
        ("start", "Safe mode and a history that repairs itself", "Tryb bezpieczny i historia, która się naprawia",
         "<ul><li><b>Safe mode:</b> after three failed starts in a row the next one comes up without TURBO, the overlay and automatic actions, with one button to start normally.</li><li><b>Your history:</b> checked in the background, one copy a day, the last three kept. A damaged file is repaired or replaced, with one sentence about it.</li><li><b>Drivers:</b> the restore point is looked up on Windows' own list and shown with its date. If Windows made none, you hear it before the install. On a laptop with the battery below 40% the program asks for the charger first.</li></ul>",
         "<ul><li><b>Tryb bezpieczny:</b> po trzech nieudanych startach z rzędu następny odbywa się bez TURBO, nakładki i automatów, z jednym przyciskiem do zwykłego startu.</li><li><b>Twoja historia:</b> sprawdzana w tle, jedna kopia dziennie, trzy ostatnie zostają. Uszkodzony plik jest naprawiany albo podmieniany, z jednym zdaniem o tym.</li><li><b>Sterowniki:</b> punkt przywracania jest odszukany na liście samego Windows i pokazany z datą. Jeśli Windows go nie utworzył, dowiesz się przed instalacją. Na laptopie z baterią poniżej 40% program najpierw prosi o zasilacz.</li></ul>"),
        ("limits", "What cannot be taken back", "Czego nie da się cofnąć",
         "<p>Deleted temporary files do not come back, which is why Cleanup shows them first and waits for your yes. The full list of what each button changes is in <a href=\"{P:/guides/what-every-button-does/}\">What every button changes</a>, and the rules behind all of it are in <a href=\"{P:/guides/deep-windows-access-safely/}\">Deep access, safely</a>.</p>",
         "<p>Skasowane pliki tymczasowe nie wrócą, dlatego Czyszczenie najpierw je pokazuje i czeka na Twoje „tak”. Pełna lista tego, co zmienia każdy przycisk, jest w tekście <a href=\"{P:/guides/what-every-button-does/}\">Co zmienia każdy przycisk</a>, a zasady stojące za tym wszystkim w <a href=\"{P:/guides/deep-windows-access-safely/}\">Głęboko i bezpiecznie</a>.</p>"),
    ],
    faq=[("What happens if the power goes while TURBO is on?", "The notes about what was changed are already on the disk. The next start of PC Workman puts the services and the power plan back.",
          "Co, jeśli zniknie prąd przy włączonym TURBO?", "Zapis o tym, co zostało zmienione, jest już na dysku. Następny start PC Workmana przywraca usługi i plan zasilania."),
         ("Will it stop my antivirus or anti-cheat?", "Both are on the list of things PC Workman refuses to touch. The names of anti-cheat and Windows processes are published, and a test checks them.",
          "Czy zatrzyma mi antywirusa albo anti-cheat?", "Jedno i drugie jest na liście rzeczy, których PC Workman nie rusza. Nazwy procesów anti-cheat i Windows są opublikowane, a test je sprawdza."),
         ("Is the guardian always running?", "No. It starts together with a paused app and ends with it.",
          "Czy strażnik działa cały czas?", "Nie. Startuje razem ze wstrzymaniem programu i razem z nim się kończy.")],
    open=("Optimization, \"List of changes\", tab \"Changed right now\"", "Optymalizacja, „Lista zmian”, karta „Teraz zmienione”"),
    related=["turbo", "optimization-guide", "services-manager"],
    quote=("The way back has to work exactly when everything else did not. So that is when we test it.",
           "Droga powrotna musi działać właśnie wtedy, gdy reszta zawiodła. Dlatego wtedy ją sprawdzamy."),
    img=("safety-net/changed-right-now", 820, 591))

# ── 2.0.0 on one page ─────────────────────────────────────────────────────
PAGES["pc-workman-2-0"] = dict(
    crumb=("PC Workman 2.0.0", "PC Workman 2.0.0"),
    badge=("What is new", "Co nowego"),
    title=("PC Workman 2.0.0: What Is New, on One Page", "PC Workman 2.0.0: wszystkie nowości na jednej stronie"),
    h1=("PC Workman 2.0.0: it tells you why", "PC Workman 2.0.0: mówi dlaczego"),
    desc=("What is new in PC Workman 2.0.0: why your PC turned off, what held a game back, 778 games to check, 495 offline answers and one undo button.",
          "Co nowego w PC Workman 2.0.0: dlaczego komputer się wyłączył, co hamowało grę, 778 gier do sprawdzenia, 495 odpowiedzi offline i jeden przycisk cofania."),
    keywords=("PC Workman 2.0.0, PC Workman new version, offline PC assistant Windows, free PC monitor with explanations",
              "PC Workman 2.0.0, nowa wersja PC Workman, asystent komputera offline, darmowy monitor komputera"),
    tagline=("Monitors show numbers. 2.0.0 is about the sentence after the number: why it happened, whether it is normal here, and how to take a change back.",
             "Monitory pokazują liczby. W 2.0.0 chodzi o zdanie po liczbie: dlaczego tak się stało, czy to u Ciebie normalne i jak cofnąć zmianę."),
    facts=[("60%", "less processor time in the background than 1.9.8", "mniej pracy procesora w tle niż w 1.9.8"), ("778", "games checked against your PC", "gier sprawdzanych z Twoim komputerem"),
           ("1,834|1834", "programs described, from 648", "opisanych programów, było 648"), ("495", "offline answers to general questions", "odpowiedzi offline na ogólne pytania")],
    shot=("my-pc/my-pc", 1104, 664,
          "My PC in 2.0.0: thirteen colour buttons, each with one current line, a computer that fills with light as the program learns, and live temperatures.", "Mój PC w 2.0.0: trzynaście kolorowych przycisków, każdy z jednym aktualnym zdaniem, komputer, który wypełnia się światłem w miarę nauki, i temperatury na żywo.",
          "The first screen of 2.0.0: the whole PC, before you open anything.", "Pierwszy ekran 2.0.0: cały komputer, zanim cokolwiek otworzysz."),
    sections=[
        ("answers", "New answers", "Nowe odpowiedzi",
         "<ul><li><b><a href=\"{P:/features/why-it-turned-off/}\">Why did it turn off?</a></b> The Windows log next to the last recorded minutes, in one sentence.</li>"
         "<li><b><a href=\"{P:/features/game-verdict/}\">What held the game back?</a></b> Card, processor, VRAM, RAM, heat or a frame limit, after every game.</li>"
         "<li><b><a href=\"{P:/features/whats-changed/}\">What changed since yesterday?</a></b> The last 24 hours against this PC's own normal.</li>"
         "<li><b><a href=\"{P:/features/upgrade-readiness/}#v2\">What should I do first?</a></b> The free things before the ones you pay for.</li>"
         "<li><b><a href=\"{P:/features/can-i-run-it/}\">Will this game run?</a></b> 778 games, also with a card you do not own yet.</li>"
         "<li><b><a href=\"{P:/features/cleanup/}#v2\">What can I uninstall?</a></b> Programs untouched for three months, with their real size.</li>"
         "<li><b><a href=\"{P:/features/process-center/}\">What is this program, and do I need it?</a></b> One card for 1,834 programs, in English and Polish.</li>"
         "<li><b><a href=\"{P:/features/health-report/}#v2\">Can someone help me?</a></b> A report for a forum in one click, without your name in it.</li></ul>",
         "<ul><li><b><a href=\"{P:/features/why-it-turned-off/}\">Dlaczego się wyłączył?</a></b> Dziennik Windows obok ostatnich zapisanych minut, w jednym zdaniu.</li>"
         "<li><b><a href=\"{P:/features/game-verdict/}\">Co hamowało grę?</a></b> Karta, procesor, VRAM, RAM, ciepło albo limit klatek, po każdej grze.</li>"
         "<li><b><a href=\"{P:/features/whats-changed/}\">Co się zmieniło od wczoraj?</a></b> Ostatnia doba na tle normy tego komputera.</li>"
         "<li><b><a href=\"{P:/features/upgrade-readiness/}#v2\">Od czego zacząć?</a></b> Najpierw to, co za darmo, potem to, za co się płaci.</li>"
         "<li><b><a href=\"{P:/features/can-i-run-it/}\">Czy ta gra pójdzie?</a></b> 778 gier, także z kartą, której jeszcze nie masz.</li>"
         "<li><b><a href=\"{P:/features/cleanup/}#v2\">Co mogę odinstalować?</a></b> Programy nietknięte od trzech miesięcy, z prawdziwym rozmiarem.</li>"
         "<li><b><a href=\"{P:/features/process-center/}\">Co to za program i czy go potrzebuję?</a></b> Jedna karta dla 1834 programów, po polsku i angielsku.</li>"
         "<li><b><a href=\"{P:/features/health-report/}#v2\">Czy ktoś mi pomoże?</a></b> Raport na forum jednym kliknięciem, bez Twojego imienia w środku.</li></ul>"),
        ("assistant", "hck_GPT, the assistant", "hck_GPT, asystent",
         "<p>It stays on the subject: \"what about Discord?\", \"why?\" and \"can I close it?\" belong to the question before them. It also understands a moment in the past, two questions at once and a correction. It answers 495 general questions, explains 42 Windows error codes and opens the right place in Settings. All of it offline, and the chat can stand beside any page. <a href=\"{P:/features/hck-gpt/}#v2\">What it can answer now</a>.</p>",
         "<p>Trzyma temat: „a Discord?”, „czemu?” i „mogę go zamknąć?” należą do poprzedniego pytania. Rozumie też chwilę z przeszłości, dwa pytania naraz i poprawkę. Odpowiada na 495 ogólnych pytań, tłumaczy 42 kody błędów Windows i otwiera właściwe miejsce w Ustawieniach. Wszystko offline, a czat może stać obok dowolnej strony. <a href=\"{P:/features/hck-gpt/}#v2\">Na co odpowiada teraz</a>.</p>"),
        ("places", "New places", "Nowe miejsca",
         "<ul><li><b><a href=\"{P:/features/my-pc/}\">My PC</a>:</b> the whole computer on one screen, thirteen places in colour, each with a line that is true right now.</li>"
         "<li><b><a href=\"{P:/features/guides/}\">Step-by-step guides</a>:</b> five guides, 76 steps, and the program checks 56 of them by itself.</li>"
         "<li><b><a href=\"{P:/features/benchmark/}\">Benchmark</a>:</b> your PC against itself, with what changed since the last run.</li></ul>",
         "<ul><li><b><a href=\"{P:/features/my-pc/}\">Mój PC</a>:</b> cały komputer na jednym ekranie, trzynaście kolorowych miejsc, każde ze zdaniem prawdziwym w tej chwili.</li>"
         "<li><b><a href=\"{P:/features/guides/}\">Poradniki krok po kroku</a>:</b> pięć poradników, 76 kroków, a 56 z nich program sprawdza sam.</li>"
         "<li><b><a href=\"{P:/features/benchmark/}\">Benchmark</a>:</b> komputer na tle samego siebie, z tym, co się zmieniło od ostatniego razu.</li></ul>"),
        ("tools", "Rebuilt tools", "Przebudowane narzędzia",
         "<ul><li><b><a href=\"{P:/features/turbo/}\">TURBO</a>:</b> one PLAY, measured before and after. Nothing moved? It says so.</li>"
         "<li><b><a href=\"{P:/features/drivers/}\">Driver Center</a>:</b> drivers from Windows Update with a checked restore point.</li>"
         "<li><b><a href=\"{P:/features/overlay/}\">Game overlay builder</a>:</b> your sections in your order, with ping, disks and Vcore.</li>"
         "<li><b><a href=\"{P:/features/deepmonitor/}\">DeepMonitor over days</a>:</b> min, max and average for 3 days, a week or a month.</li>"
         "<li><b><a href=\"{P:/features/learning/}\">Monitoring &amp; Learning</a>:</b> temperature and load on one time axis, and the room left to the limit.</li>"
         "<li><b><a href=\"{P:/features/overclock/}#v2\">Clock map</a>:</b> how fast your card and processor really run at each power.</li>"
         "<li><b><a href=\"{P:/features/fan-dashboard/}\">Fan Dashboard</a>:</b> one tile per fan, every number marked measured or planned.</li></ul>",
         "<ul><li><b><a href=\"{P:/features/turbo/}\">TURBO</a>:</b> jeden PLAY, zmierzone przed i po. Nic się nie ruszyło? Tak powie.</li>"
         "<li><b><a href=\"{P:/features/drivers/}\">Centrum sterowników</a>:</b> sterowniki z Windows Update i sprawdzony punkt przywracania.</li>"
         "<li><b><a href=\"{P:/features/overlay/}\">Kreator nakładki w grze</a>:</b> Twoje sekcje w Twojej kolejności, z pingiem, dyskami i Vcore.</li>"
         "<li><b><a href=\"{P:/features/deepmonitor/}\">DeepMonitor na dni</a>:</b> min, maks i średnia z 3 dni, tygodnia albo miesiąca.</li>"
         "<li><b><a href=\"{P:/features/learning/}\">Monitoring i nauka</a>:</b> temperatura i obciążenie na jednej osi czasu oraz zapas do granicy.</li>"
         "<li><b><a href=\"{P:/features/overclock/}#v2\">Mapa zegara</a>:</b> jak szybko naprawdę chodzą Twoja karta i procesor przy danej mocy.</li>"
         "<li><b><a href=\"{P:/features/fan-dashboard/}\">Fan Dashboard</a>:</b> jeden kafelek na wentylator, każda liczba oznaczona jako zmierzona albo planowana.</li></ul>"),
        ("safe", "Safer by design", "Bezpieczniej z założenia",
         "<p>Every temporary change is written down before it happens and one button takes it all back, also after a crash. Administrator rights only when you allow them. <a href=\"{P:/features/safety-net/}\">The safety net</a> has its own page.</p>",
         "<p>Każda chwilowa zmiana jest zapisana, zanim się wydarzy, a jeden przycisk cofa wszystko, także po awarii. Uprawnienia administratora tylko wtedy, gdy na to pozwolisz. <a href=\"{P:/features/safety-net/}\">Siatka bezpieczeństwa</a> ma własną stronę.</p>"),
        ("light", "Lighter", "Lżej",
         "<p>PC Workman used to ask Windows about every running program one by one. Now it asks once for the whole list. Measured on the built program with its window open, on the same PC: 0.65 of one processor core in 1.9.8, 0.26 in 2.0.0.</p>",
         "<p>PC Workman pytał Windows o każdy działający program z osobna. Teraz pyta raz o całą listę. Zmierzone na gotowym programie z otwartym oknem, na tym samym komputerze: 0,65 jednego rdzenia procesora w 1.9.8 i 0,26 w 2.0.0.</p>"),
        ("get", "It is here", "Już jest",
         "<p>PC Workman 2.0.0 came out on 21 December 2026, one year after the night when its first big dashboard was written. It is on the <a href=\"{P:/download/}\">download page</a>, and more than {TESTS} automated tests run on it. It also spent days on virtual machines, where it was broken on purpose, and went to the volunteer testers who have tried every release for months.</p>"
         "<ol><li>Download it and unpack it into a new folder.</li><li>Start it. The welcome window shows where things are and asks before anything is sent.</li><li>Coming from 1.9.8? Close it and copy its <b>data</b> and <b>settings</b> folders into the new one before the first start, and your history goes with you.</li></ol>",
         "<p>PC Workman 2.0.0 wyszedł 21 grudnia 2026, rok po nocy, w której powstał jego pierwszy duży dashboard. Czeka na <a href=\"{P:/download/}\">stronie pobierania</a> i przechodzi ponad {TESTS} automatycznych testów. Spędził też dni na maszynach wirtualnych, gdzie był celowo psuty, i trafił do testerów ochotników, którzy od miesięcy sprawdzają każde wydanie.</p>"
         "<ol><li>Pobierz i rozpakuj do nowego folderu.</li><li>Uruchom. Okno powitania pokaże, gdzie co jest, i zapyta, zanim cokolwiek zostanie wysłane.</li><li>Masz 1.9.8? Zamknij ją i skopiuj jej foldery <b>data</b> i <b>settings</b> do nowego folderu przed pierwszym startem, a historia pójdzie z Tobą.</li></ol>"),
    ],
    faq=[("Is 2.0.0 free?", "Yes. PC Workman is free and open source under GPL-3.0, with no account.",
          "Czy 2.0.0 jest darmowe?", "Tak. PC Workman jest darmowy i otwarty na licencji GPL-3.0, bez konta."),
         ("Will I lose my history when I update?", "No. 2.0.0 reads the history of 1.9.8. The ZIP version keeps it in the data and settings folders next to the program, so copy those two into the new folder; the Microsoft Store version updates in place. From then on it keeps daily copies of the history.",
          "Czy po aktualizacji stracę historię?", "Nie. 2.0.0 czyta historię z 1.9.8. Wersja ZIP trzyma ją w folderach data i settings obok programu, więc skopiuj te dwa do nowego folderu; wersja ze Sklepu Microsoft aktualizuje się w miejscu. Od tej chwili historia ma codzienne kopie."),
         ("Does the assistant need the internet?", "No. The answers, the games and the lists of parts ship with the program.",
          "Czy asystent potrzebuje internetu?", "Nie. Odpowiedzi, gry i listy podzespołów są w programie.")],
    open=None,
    related=["my-pc", "guides", "benchmark", "why-it-turned-off", "safety-net"],
    quote=("This is the version I wanted to have when I started. Your reports helped me get here. Thank you :)",
           "To wersja, którą chciałem mieć, gdy zaczynałem. Dojść tu pomogły mi Wasze zgłoszenia. Dziękuję :)"),
    img=("my-pc/my-pc", 1104, 664))
