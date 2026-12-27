"""Sixteen short stories on the home page: thirteen features and three from life, English and Polish side by side.

One plays after another with a loading bar; a click opens the whole story with a bigger picture and arrows.
Every full text is in the page itself, so search engines and AI assistants read all of it without clicking.
The comparisons repeat what the feature pages say; where another program is better, that is written first.
Style: the "stories" part of docs/assets/css/home.css. Behaviour: docs/assets/js/stories.js."""

F = "/assets/images/features/"

# id, picture ({l} = language, {p} = "-pl" or nothing), width, height, link
# then pairs (English, Polish): label, title, teaser, paragraphs, other programs (None = a story from life), picture text
STORIES = (
    ("time-travel", F + "time-travel/time-travel-{l}-1200.webp", 1200, 738, "/features/time-travel/",
     ("Yesterday at 21:00", "Wczoraj o 21:00"),
     ("What was my PC doing yesterday at 21:00?", "Co mój komputer robił wczoraj o 21:00?"),
     ("A PC never slows down while you are watching Task Manager. It does it on Friday, in the middle of a game.",
      "Komputer nigdy nie zwalnia wtedy, gdy patrzysz w Menedżer zadań. Robi to w piątek, w środku gry."),
     (("PC Workman writes the history down by itself: every minute for the last 7 days, every hour for 90 days and one point a day for good. You go back to the moment it stuttered and see which program did it.",
       "PC Workman sam zapisuje historię: każdą minutę z ostatnich 7 dni, każdą godzinę z 90 dni i jeden punkt dziennie na zawsze. Wracasz do chwili, w której się przycięło, i widzisz, który program to zrobił."),
      ("It also answers the harder question: is this PC really slower than half a year ago, or does it only feel that way?",
       "Odpowiada też na trudniejsze pytanie: czy ten komputer naprawdę jest wolniejszy niż pół roku temu, czy tylko tak się wydaje?")),
     ("Performance Monitor can record any Windows counter, once you set it up. Task Manager remembers about a minute. Here the history starts on its own and goes back months.",
      "Monitor wydajności zapisze dowolny licznik Windowsa, jeśli go najpierw ustawisz. Menedżer zadań pamięta około minuty. Tutaj historia zaczyna się sama i sięga miesięcy wstecz."),
     ("Activity Memory: months of processor, memory and graphics card history", "Pamięć aktywności: miesiące historii procesora, pamięci i karty")),
    ("processes", F + "process-center/process-v2-{l}-1104.webp", 1104, 664, "/features/process-center/",
     ("What is this process?", "Co to za proces?"),
     ("What is svchost.exe, and can I close it?", "Co to jest svchost.exe i czy mogę to zamknąć?"),
     ("247 processes were running on my PC when I took this picture. Not one of them was worth a closer look.",
      "Na moim komputerze działało 247 procesów, gdy robiłem ten zrzut. Żaden nie wymagał sprawdzenia."),
     (("1,834 programs and processes are described in plain words: what it is, who makes it, whether you can close it and what happens if you do. Next to the load right now you see the 7-day average, so a program that was busy once is not blamed for everything.",
       "1834 programy i procesy są opisane zwykłymi słowami: co to jest, kto to robi, czy można zamknąć i co się wtedy stanie. Obok obciążenia w tej chwili widzisz średnią z 7 dni, więc program, który raz popracował, nie odpowiada za wszystko."),
      ("It also watches for impostors: a svchost.exe started from the wrong folder, or a name one letter away from a Windows one.",
       "Pilnuje też oszustów: svchost.exe uruchomionego ze złego folderu albo nazwy różniącej się od windowsowej jedną literą.")),
     ("Process Explorer goes deeper than anyone, down to every handle and a VirusTotal check. PC Workman answers the question most people have: what is this, and can it go?",
      "Process Explorer schodzi najgłębiej, do każdego uchwytu i sprawdzenia w VirusTotal. PC Workman odpowiada na pytanie, które ma większość ludzi: co to jest i czy można to wyłączyć?"),
     ("Process Center: every process with a description and advice", "Centrum procesów: każdy proces z opisem i radą")),
    ("cleanup", F + "cleanup/cleanup-window-{l}-1200.webp", 1200, 738, "/features/cleanup/",
     ("Cleanup you can read", "Czyszczenie, które widać"),
     ("A cleaner that decides what not to delete", "Czyszczenie, które decyduje, czego nie usuwać"),
     ("Most cleaners show you how much they found. This one shows you every file first.",
      "Większość programów pokazuje, ile znalazła. Ten najpierw pokazuje każdy plik."),
     (("It looks into 28 known places and nowhere else. Files from the last 24 hours stay, open programs are skipped, passwords and browsing history are never touched. Downloads and the Recycle Bin are never ticked for you.",
       "Zagląda do 28 znanych miejsc i nigdzie indziej. Pliki z ostatnich 24 godzin zostają, otwarte programy są pomijane, haseł i historii przeglądania nie rusza. Pobranych plików i Kosza nigdy nie zaznacza za ciebie."),
      ("Then it explains the rest of the full drive: the hibernation file, WinSxS, an old Windows, a forgotten game, each with what to do about it. On my PC it went through 1.13 million files in 50 seconds.",
       "Potem tłumaczy resztę pełnego dysku: plik hibernacji, WinSxS, stary Windows, zapomnianą grę, i przy każdym mówi, co z tym zrobić. Na moim komputerze przeszło przez 1,13 miliona plików w 50 sekund.")),
     ("CCleaner supports more programs and can clean on a schedule. PC Workman knows fewer places on purpose and has no registry cleaning at all, not even as an option.",
      "CCleaner obsługuje więcej programów i potrafi czyścić według harmonogramu. PC Workman celowo zna mniej miejsc i w ogóle nie czyści rejestru, nawet jako opcji."),
     ("Cleanup after a scan: every place with its size and files", "Oczyszczanie po skanowaniu: każde miejsce z rozmiarem i plikami")),
    ("the-alarm", "/assets/images/marcin/at-the-desk-hackernoon.webp", 1200, 900, "/blog/the-man-who-got-himself-back_{l}.html",
     ("The alarm I never had", "Alarm, którego nie miałem"),
     ("I built the alarm I never had", "Zbudowałem alarm, którego sam nie miałem"),
     ("Twelve volts become 11.9, then 11.8. Every reading is still within the norm, so nothing raises an alarm.",
      "Z dwunastu woltów robi się 11,9, potem 11,8. Każdy odczyt jest jeszcze w normie, więc nic nie alarmuje."),
     (("That is how a power supply ages. It is also how I went out, over almost three years after school. There was no day when something broke. One day I looked at the number and it was simply wrong.",
       "Tak starzeje się zasilacz. Tak samo gasłem ja, przez prawie trzy lata po szkole. Nie było dnia, w którym coś pękło. Po prostu kiedyś spojrzałem na tę liczbę i była zła."),
      ("So PC Workman does not only ask whether the voltage is within the norm. It learns what is usual for your power supply and looks for a slow drift, with simple statistics from 1984. Of all its parts, this one is about me.",
       "Dlatego PC Workman nie pyta tylko o to, czy napięcie mieści się w normie. Uczy się, co jest zwykłe dla twojego zasilacza, i szuka powolnego opadania, prostą statystyką z 1984 roku. Ze wszystkich jego części ta jedna jest o mnie.")),
     None,
     ("Marcin at the desk where PC Workman is made, bumping fists with one of the dogs", "Marcin przy biurku, przy którym powstaje PC Workman, przybija żółwika z psem")),
    ("startup", F + "startup-manager/startup-{l}-1200.webp", 1200, 738, "/features/startup-manager/",
     ("What starts with Windows", "Co startuje z Windowsem"),
     ("Keep it, delay it or switch it off", "Zostaw, opóźnij albo wyłącz"),
     ("“High impact” is not advice. The program you open first every morning can be heavy and still worth keeping.",
      "„Duży wpływ” to nie jest rada. Program, który otwierasz co rano, może być ciężki i nadal warto go zostawić."),
     (("Every entry gets one of three answers, with a reason. Steam does not need to start with Windows, and OneDrive works just as well when it starts later. You also see how many seconds of processor time each one took at the last starts, measured on your PC.",
       "Każda pozycja dostaje jedną z trzech odpowiedzi, razem z powodem. Steam nie musi startować z Windowsem, a OneDrive równie dobrze ruszy później. Widzisz też, ile sekund pracy procesora zabrała każda przy ostatnich startach, zmierzone na twoim komputerze."),
      ("Nothing is deleted. It is switched off the same way Task Manager does it, and one button brings it back.",
       "Nic nie jest usuwane. Wyłączenie działa tak samo jak w Menedżerze zadań, a jeden przycisk je cofa.")),
     ("Autoruns sees far more and is the right tool for hunting malware. Task Manager does not show programs started by Task Scheduler. PC Workman shows them and says which can go.",
      "Autoruns widzi znacznie więcej i to on nadaje się do szukania złośliwego oprogramowania. Menedżer zadań nie pokazuje programów, które uruchamia Harmonogram zadań. PC Workman je pokazuje i mówi, które można wyłączyć."),
     ("Startup Manager: every entry with a recommendation and a reason", "Autostart: każda pozycja z radą i powodem")),
    ("services", F + "services-manager/services-{l}-1200.webp", 1200, 738, "/features/services-manager/",
     ("Six questions first", "Najpierw sześć pytań"),
     ("It asks if you have a printer before it stops printing", "Zanim wyłączy drukowanie, pyta, czy masz drukarkę"),
     ("Lists on the internet tell everyone to switch off the same services. Also people with a printer.",
      "Listy w internecie każą wszystkim wyłączać te same usługi. Także ludziom z drukarką."),
     (("Here you answer six questions first, among them Bluetooth, printing, Xbox and remote desktop. Only then it says what you can stop. The 43 services people really ask about are explained, one sentence each.",
       "Tutaj najpierw odpowiadasz na sześć pytań, między innymi o Bluetooth, drukowanie, Xboxa i pulpit zdalny. Dopiero potem program mówi, co możesz zatrzymać. 43 usługi, o które ludzie naprawdę pytają, są opisane, każda jednym zdaniem."),
      ("33 services are locked in the code, whatever you click: networking, sound, the firewall, the graphics driver. The state from before is saved, so one click takes you back.",
       "33 usługi są zablokowane w kodzie, cokolwiek klikniesz: sieć, dźwięk, zapora, sterownik karty. Stan sprzed zmiany jest zapisany, więc jedno kliknięcie go przywraca.")),
     ("The Windows Services window shows every service with every setting, and gives no advice. PC Workman shows the ones that matter and tells you what each one does.",
      "Windowsowe okno Usługi pokazuje każdą usługę z każdym ustawieniem i niczego nie doradza. PC Workman pokazuje te, które mają znaczenie, i mówi, do czego służą."),
     ("Services Manager: groups, questions and locked services", "Menedżer usług: grupy, pytania i usługi zablokowane")),
    ("overlay", F + "overlay/overlay-{l}-700.webp", 700, 200, "/features/overlay/",
     ("Numbers in the game", "Liczby w grze"),
     ("Only the numbers you want to see in a game", "W grze tylko te liczby, które chcesz widzieć"),
     ("Three numbers in a corner, or nine. The overlay never takes the focus away from the game.",
      "Trzy liczby w rogu albo dziewięć. Nakładka nigdy nie odrywa cię od gry."),
     (("Load, temperature, clock, memory and frames per second, each part in its own colour. You pick from 11 values or take a ready set. It works on NVIDIA, AMD and Intel; GPU temperature is read on NVIDIA for now, AMD and Intel show load. FPS needs RTSS (it comes with MSI Afterburner).",
       "Obciążenie, temperatura, zegar, pamięć i klatki na sekundę, każda część w swoim kolorze. Wybierasz z 11 wartości albo bierzesz gotowy zestaw. Działa na kartach NVIDIA, AMD i Intel; temperaturę karty czyta na razie na NVIDIA, na AMD i Intelu pokazuje obciążenie. Klatki na sekundę wymagają RTSS (przychodzi z MSI Afterburnerem)."),
      ("When the game ends, load and temperatures do not disappear. They are in the history, so tomorrow you can check how hot that evening was.",
       "Gdy gra się kończy, obciążenie i temperatury nie znikają. Są w historii, więc jutro sprawdzisz, jak gorący był tamten wieczór.")),
     ("RivaTuner works in exclusive full screen and draws a frame time graph; for tuning frame by frame, keep it. This overlay works in windowed and borderless games and reads the frame rate from RivaTuner when it is running.",
      "RivaTuner działa w wyłącznym pełnym ekranie i rysuje wykres czasu klatek, więc do strojenia klatka po klatce zostań przy nim. Ta nakładka działa w grach w oknie i bez ramki, a liczbę klatek czyta z RivaTunera, gdy jest uruchomiony."),
     ("The overlay with load, temperatures and frames per second (demo values)", "Nakładka z obciążeniem, temperaturami i klatkami na sekundę (wartości pokazowe)")),
    ("games", "/assets/images/blog/1-9-8/learn-games{p}-1100.webp", 1100, 402, "/features/games/",
     ("It knows your games", "Zna twoje gry"),
     ("Which game works your PC the hardest?", "Która gra najbardziej męczy twój komputer?"),
     ("It knows 1,300 games, whichever launcher you use, and remembers every evening.",
      "Zna 1300 gier, obojętnie z jakiego launchera, i pamięta każdy wieczór."),
     (("For every session it keeps how long you played and what the processor and the card were doing, with their temperatures. After a few evenings it can tell you what holds a game back. On my PC 7 Days to Die always stops at the same thing: the memory.",
       "Z każdej sesji zostaje to, jak długo grałeś i co robiły wtedy procesor i karta, razem z temperaturami. Po kilku wieczorach potrafi powiedzieć, co ogranicza grę. U mnie 7 Days to Die zatrzymuje się zawsze na tym samym: na pamięci."),
      ("Minutes spent in a game are learned separately. That is why 82 °C in a game and 82 °C on an empty desktop are two different answers.",
       "Minuty spędzone w grze są uczone osobno. Dlatego 82 °C w grze i 82 °C na pustym pulpicie to dwie różne odpowiedzi.")),
     ("Steam counts the hours. PC Workman adds what your PC was going through in that time, also in games from outside Steam.",
      "Steam liczy godziny. PC Workman dodaje to, co w tym czasie działo się z komputerem, także w grach spoza Steama."),
     ("What PC Workman learned about the games on this PC, and what limits each one", "Czego PC Workman nauczył się o grach na tym komputerze i co ogranicza każdą z nich")),
    ("one-payment", "/assets/images/history/scaling-laws.webp", 1200, 675, "/blog/the-fund-i-wrote-off/",
     ("6:30 in the morning", "6:30 rano"),
     ("The fundraiser I had already written off", "Zbiórka, którą już spisałem na straty"),
     ("Eleven days with a counter at zero. After about the fourth I stopped looking at it.",
      "Jedenaście dni z licznikiem na zerze. Mniej więcej po czwartym przestałem tam zaglądać."),
     (("Next to PC Workman I make a game, Scaling Laws, about running an AI lab. Putting a game on Steam costs a hundred dollars. I started a fundraiser and told my girlfriend it would do nothing.",
       "Obok PC Workmana robię grę Scaling Laws, o prowadzeniu laboratorium AI. Wystawienie gry na Steamie kosztuje sto dolarów. Założyłem zbiórkę i powiedziałem mojej dziewczynie, że nic z niej nie będzie."),
      ("On 30 September, at half past six in the morning, before a twelve-hour shift, I opened my email. Someone I had never spoken to had covered the whole amount in one payment.",
       "30 września o wpół do siódmej rano, przed dwunastogodzinną zmianą, otworzyłem pocztę. Ktoś, z kim nigdy nie rozmawiałem, pokrył całą kwotę jedną wpłatą.")),
     None,
     ("Scaling Laws, the game made next to PC Workman", "Scaling Laws, gra powstająca obok PC Workmana")),
    ("drivers", F + "drivers/drivers-{l}-1095.webp", 1095, 588, "/features/drivers/",
     ("Drivers without panic", "Sterowniki bez paniki"),
     ("An old driver is not always a problem", "Stary sterownik nie zawsze jest problemem"),
     ("A USB driver from 2017 is fine. A graphics driver from two years ago in a new game is not.",
      "Sterownik USB z 2017 roku jest w porządku. Dwuletni sterownik karty w nowej grze już nie."),
     (("So the age is judged separately for each kind of device, instead of shouting “outdated” at everything. The page also finds drivers of devices that are long gone. On my PC there were 14.",
       "Dlatego wiek jest oceniany osobno dla każdego rodzaju urządzenia, zamiast krzyczeć „nieaktualny” przy wszystkim. Strona znajduje też sterowniki po urządzeniach, których dawno nie ma. U mnie było ich 14."),
      ("It then sends you to the safe source: Windows Update, NVIDIA or AMD.",
       "Potem kieruje cię do bezpiecznego źródła: Windows Update, NVIDIA albo AMD.")),
     ("Driver updaters install files from their own database, and that is a risk PC Workman does not take. Device Manager shows only the date, and old devices only after you switch on a hidden option.",
      "Programy do aktualizacji sterowników instalują pliki z własnej bazy i to ryzyko, którego PC Workman nie podejmuje. Menedżer urządzeń pokazuje samą datę, a stare urządzenia dopiero po włączeniu ukrytej opcji."),
     ("Setup and Drivers: driver age and devices that are gone", "Konfiguracja i sterowniki: wiek sterowników i urządzenia, których już nie ma")),
    ("stability", F + "benchmark/benchmark-{l}-1104.webp", 1104, 664, "/features/benchmark/",
     ("A test with an answer", "Test z odpowiedzią"),
     ("A benchmark that ends with a sentence", "Benchmark, który kończy się zdaniem"),
     ("“3% below the usual result of this PC.” Below it, what is different since the last time.",
      "„3% poniżej zwykłego wyniku tego komputera”. Pod spodem to, co się zmieniło od ostatniego razu."),
     (("This is the kind of result you get. The processor, the memory, the graphics card or the drive works for as long as you choose, from 1 to 15 minutes, and stops by itself when it gets too hot.",
       "Taki wynik dostajesz. Procesor, pamięć, karta albo dysk pracuje tak długo, jak wybierzesz, od 1 do 15 minut, i sam się zatrzymuje, gdy robi się za gorąco."),
      ("The points are compared only with the earlier results of your own PC, so you see what the new driver, the cooler or the memory setting really changed.",
       "Punkty są porównywane tylko z wcześniejszymi wynikami twojego komputera, więc widzisz, co naprawdę zmienił nowy sterownik, chłodzenie albo ustawienie pamięci.")),
     ("3DMark and Cinebench compare your PC with thousands of others, Prime95 and OCCT push harder. PC Workman answers the everyday question: is my PC as fast as it was?",
      "3DMark i Cinebench porównają twój komputer z tysiącami innych, a Prime95 i OCCT cisną mocniej. PC Workman odpowiada na codzienne pytanie: czy mój komputer jest tak szybki, jak był?"),
     ("A finished benchmark with a verdict in plain words", "Zakończony benchmark z werdyktem zwykłymi słowami")),
    ("false-sensors", F + "deepmonitor/sensors-{l}-600.webp", 600, 230, "/blog/the-question-none-of-them-answers/",
     ("127 °C that is not there", "127 °C, których nie ma"),
     ("127 °C on the motherboard, and nothing is burning", "127 °C na płycie głównej i nic się nie pali"),
     ("Many boards report sensors that nothing is connected to. People start pricing a new board because of them.",
      "Wiele płyt pokazuje czujniki, do których nic nie jest podłączone. Ludzie zaczynają przez nie szukać nowej płyty."),
     (("DeepMonitor recognises a reading that cannot be true, marks it, says why, and keeps it out of the alerts and out of what it learns. From several processor temperatures it picks the one to trust, and uses that one everywhere.",
       "DeepMonitor rozpoznaje odczyt, który nie może być prawdziwy, oznacza go, mówi dlaczego i nie wpuszcza do alertów ani do tego, czego się uczy. Z kilku temperatur procesora wybiera tę, której można ufać, i używa jej wszędzie."),
      ("It is the question the big programs leave to you: which of these three hundred numbers should I look at?",
       "To pytanie, które wielkie programy zostawiają tobie: na którą z tych trzystu liczb mam patrzeć?")),
     ("HWiNFO reads almost every sensor on almost every board, and for one rare voltage it is the tool to use. PC Workman shows fewer numbers and tells you what they mean.",
      "HWiNFO czyta prawie każdy czujnik na prawie każdej płycie i do jednego rzadkiego napięcia warto wziąć właśnie jego. PC Workman pokazuje mniej liczb i mówi, co znaczą."),
     ("DeepMonitor marking a 127 °C reading as a false sensor (demo data)", "DeepMonitor oznacza odczyt 127 °C jako fałszywy czujnik (dane pokazowe)")),
    ("network", F + "network-test/network-test-{l}-1095.webp", 1095, 305, "/features/network-test/",
     ("Slow internet", "Wolny internet"),
     ("Is it the router or the provider?", "To wina routera czy dostawcy?"),
     ("A speed test tells you how fast it is. It does not tell you whom to call.",
      "Test prędkości powie ci, jak szybko. Nie powie, do kogo dzwonić."),
     (("Ask hck_GPT “why is my internet slow” and it checks the road step by step: your router, the DNS, and what is behind them. You get one of ten answers, for example that your network is fine and it is time to call the provider.",
       "Zapytaj hck_GPT „czemu mam wolny internet”, a sprawdzi drogę krok po kroku: twój router, DNS i to, co jest za nimi. Dostajesz jedną z dziesięciu odpowiedzi, na przykład że twoja sieć działa dobrze i pora dzwonić do dostawcy."),
      ("Only at the end it asks whether to measure the speed. If you say no, it does not.",
       "Dopiero na końcu pyta, czy zmierzyć prędkość. Jeśli powiesz nie, to nie mierzy.")),
     ("Speedtest picks servers, keeps a history and measures upload in detail; for “how fast is my plan”, use it. PC Workman answers “why does it not work right now”.",
      "Speedtest wybiera serwery, trzyma historię i dokładnie mierzy wysyłanie, więc do pytania „jak szybkie mam łącze” używaj jego. PC Workman odpowiada na pytanie „dlaczego teraz nie działa”."),
     ("The network test in the hck_GPT chat (demo measurement)", "Test sieci w rozmowie z hck_GPT (pomiar pokazowy)")),
    ("fans", F + "fan-dashboard/fan-v2-{l}-1104.webp", 1104, 664, "/features/fan-dashboard/",
     ("A page that admits it", "Strona, która się przyznaje"),
     ("No sensor? Then it says: no sensor", "Nie ma czujnika? To pisze: brak czujnika"),
     ("My own PC does not report fan speeds to Windows. It would be easy to draw a number there.",
      "Mój własny komputer nie podaje Windowsowi obrotów wentylatorów. Łatwo byłoby narysować tam jakąś liczbę."),
     (("Instead the page says so. You can plan a fan curve by dragging its points, save it as a profile and export it, next to the temperature history of your PC.",
       "Zamiast tego strona mówi to wprost. Możesz zaplanować krzywą wentylatora, przeciągając punkty, zapisać ją jako profil i wyeksportować, a obok masz historię temperatur swojego komputera."),
      ("Driving one case fan is an experimental option in 2.0.0. It is off by default, because not every motherboard has been tried, and that is written on it too.",
       "Sterowanie jednym wentylatorem obudowy to w 2.0.0 opcja eksperymentalna. Jest domyślnie wyłączona, bo nie każda płyta została sprawdzona, i to też jest na niej napisane.")),
     ("The program Fan Control drives case fans today, with many kinds of curves; if you need that now, take it. MSI Afterburner does it for the graphics card.",
      "Program Fan Control steruje wentylatorami w obudowie już dziś, z wieloma rodzajami krzywych, i jeśli potrzebujesz tego teraz, weź jego. MSI Afterburner robi to dla karty graficznej."),
     ("Fan Dashboard on a PC without fan sensors", "Wentylatory na komputerze bez czujników obrotów")),
    ("pc-map", F + "pc-map/pc-map-{l}-1095.webp", 1095, 540, "/features/pc-map/",
     ("A map of your PC", "Mapa twojego komputera"),
     ("Look inside without a screwdriver", "Zajrzyj do środka bez śrubokręta"),
     ("This is a drawing of my own PC. One stick of memory, because that is how many I have.",
      "To rysunek mojego własnego komputera. Jedna kość pamięci, bo tyle jej mam."),
     (("The map is drawn from what is really inside: the number of memory sticks, the graphics card, the NVMe and SATA drives. The colours show which part is warm now, or which one has been warm for the whole week.",
       "Mapa powstaje z tego, co naprawdę jest w środku: liczby kości pamięci, karty, dysków NVMe i SATA. Kolory pokazują, która część jest ciepła teraz albo która była ciepła przez cały tydzień."),
      ("Click a part and its history opens. On a laptop the program draws a laptop.",
       "Klikasz część i otwiera się jej historia. Na laptopie program rysuje laptopa.")),
     ("HWiNFO lists every component in more detail. The map is for a person who wants to see what they have and which part gets warm.",
      "HWiNFO wypisze każdy podzespół dokładniej. Mapa jest dla człowieka, który chce zobaczyć, co ma i która część się grzeje."),
     ("PC Map: the parts of a real desktop coloured by temperature", "Mapa: części prawdziwego komputera w kolorach temperatur")),
    ("why-free", "/blog/forty-eight-days/img/selfie-with-the-dogs.webp", 1400, 1050, "/blog/from-taxi-to-developer/",
     ("Why it is free", "Dlaczego za darmo"),
     ("Why PC Workman is free", "Dlaczego PC Workman jest za darmo"),
     ("In two years all of this brought me about 700 PLN. Counted per hour, it is not worth writing down.",
      "Przez dwa lata wszystko to przyniosło mi około 700 zł. Licząc na godzinę, nie warto tego zapisywać."),
     (("Before the program there was a shop, and it taught me that I cannot talk people into buying things. I can make a tool that solves something real, give it away and say honestly what it does not do.",
       "Przed programem był sklep i nauczył mnie, że nie umiem nikogo namawiać do kupowania. Umiem zrobić narzędzie, które rozwiązuje coś prawdziwego, oddać je i uczciwie powiedzieć, czego nie robi."),
      ("What came back is worth more to me: testers, over two hundred emails, people who cheer every week without being asked. There is no account, there are no ads, and the code is open under GPL-3.0.",
       "To, co wróciło, jest dla mnie warte więcej: testerzy, ponad dwieście maili, ludzie, którzy kibicują co tydzień, bez proszenia. Nie ma konta, nie ma reklam, a kod jest otwarty na licencji GPL-3.0.")),
     None,
     ("Marcin at home with his two dogs", "Marcin w domu ze swoimi dwoma psami")),
)


def stories(lang):
    i = 0 if lang == "en" else 1
    t = lambda *x: x[i]
    ix = "" if i == 0 else "index_pl.html"
    arts, tabs, n = "", "", len(STORIES)
    for k, (sid, img, w, h, link, label, title, tease, paras, vs, alt) in enumerate(STORIES):
        src = img.format(l=lang, p="" if i == 0 else "-pl")
        small = src.replace(f"-{w}.webp", "-600.webp")
        sset = f' srcset="{small} 600w, {src} {w}w" sizes="(max-width: 900px) 92vw, 640px"' if w > 700 and small != src else ""
        life = vs is None
        url = link.format(l=lang) if link.endswith(".html") else link + ix
        rest = "".join(f"<p>{p[i]}</p>" for p in paras)
        if vs:
            rest += f'<p class="st-vs"><b>{t("And other programs?", "A inne programy?")}</b> {vs[i]}</p>'
        arts += f'''
                        <article class="st-a{" is-on" if k == 0 else ""}{" is-life" if life else ""}" id="story-{sid}">
                            <div class="st-img"><img src="{src}"{sset} width="{w}" height="{h}" alt="{alt[i]}" loading="lazy" decoding="async"></div>
                            <div class="st-t">
                                <span class="st-k">{t("From life", "Z życia") if life else t("Feature", "Funkcja")}</span>
                                <h3>{title[i]}</h3>
                                <p class="st-tease">{tease[i]}</p>
                                <div class="st-full">{rest}
                                    <a class="hp-more" href="{url}">{t("The whole article", "Cały artykuł") if "/blog/" in link else t("Everything about this feature", "Wszystko o tej funkcji")} &rarr;</a></div>
                                <button type="button" class="st-open">{t("Read on", "Czytaj dalej")}</button>
                            </div>
                        </article>'''
        cls = " ".join(x for x in ("is-on" if k == 0 else "", "is-life" if life else "") if x)
        tabs += f'''
                        <button type="button"{f' class="{cls}"' if cls else ""} aria-pressed="{"true" if k == 0 else "false"}">{label[i]}</button>'''
    arrow = lambda d, name, path: f'<button type="button" class="st-arrow {d}" aria-label="{name}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="{path}"/></svg></button>'
    return f'''<section id="features-deep" class="hp">
            <div class="container">
                <header class="hp-head">
                    <h2>{t('Sixteen short stories, <span class="highlight-green">one after another</span>', 'Szesnaście krótkich opowieści, <span class="highlight-green">jedna po drugiej</span>')}</h2>
                    <p>{t("Click the one you like and it opens. Where another program is better, it says so.", "Kliknij tę, która cię zaciekawi, a się otworzy. Gdzie inny program jest lepszy, tam jest to napisane.")}</p>
                </header>
                <div class="st" id="stories" role="group" aria-label="{t("Stories about PC Workman", "Opowieści o PC Workmanie")}"><script>document.currentScript.parentNode.classList.add("is-js")</script>
                    <div class="st-stage">
                        <div class="st-deck">{arts}
                        </div>
                        {arrow("prev", t("Previous story", "Poprzednia opowieść"), "M15 4 7 12l8 8")}
                        {arrow("next", t("Next story", "Następna opowieść"), "m9 4 8 8-8 8")}
                        <div class="st-bar"><span class="st-no">1 / {n}</span><button type="button" class="st-close">{t("Close", "Zamknij")}</button></div>
                    </div>
                    <div class="st-tabs">{tabs}
                    </div>
                    <button type="button" class="st-play" data-play="{t("Play", "Odtwarzaj")}" data-pause="{t("Pause", "Zatrzymaj")}">{t("Pause", "Zatrzymaj")}</button>
                </div>
                <p class="hp-center"><a class="cta-button secondary" href="/features/{ix}">{t("All 29 features", "Wszystkie 29 funkcji")} &rarr;</a></p>
            </div>
            <script src="/assets/js/stories.js?v=20261212" defer></script>
        </section>'''


def for_llms():
    """the same comparisons as plain text for llms.txt, so AI assistants and the page never disagree"""
    rows = "\n".join(f"- {s[6][0]}{'' if s[6][0].endswith('?') else '.'} {s[9][0]} https://pcworkman.dev{s[4]}" for s in STORIES if s[9])
    return ("<!-- STORIES:START (written by scripts/home_page.py from scripts/home_stories.py) -->\n"
            "## PC Workman next to other programs, question by question\n\n"
            "Where another program is the better choice, it is said first.\n\n"
            f"{rows}\n<!-- STORIES:END -->\n\n")
