"""Texts of the 2.0.0 strips on the feature pages (EN, PL). Used by scripts/feature_v2.py.

NEXT[slug]    the strip under the screenshot: what 2.0.0 brings to this feature
SECTION[slug] a longer part before the questions: title, html (or None)
"""


def img(path, w, h, alt, cap):
    return (f'<figure class="ft-shot"><img src="/assets/images/features/{path}" width="{w}" height="{h}" loading="lazy" '
            f'alt="{alt}"><figcaption>{cap}</figcaption></figure>')


NEXT = {
    "cleanup": (
        "<b>What can I uninstall:</b> installed programs and games with their measured size and the last time you used them, the ones untouched for three months first. PC Workman uninstalls nothing by itself: the button opens the list in Windows.",
        "<b>Co mogę odinstalować:</b> programy i gry ze zmierzonym rozmiarem i datą ostatniego użycia, na górze te nietknięte od trzech miesięcy. PC Workman sam niczego nie odinstalowuje: przycisk otwiera listę w Windows."),
    "deepmonitor": (
        "DeepMonitor reads its own half-year history: switch the table to 3 days, 7 days, a month or everything for min, max and average, and click any reading for a graph of that period. It shows CPU and GPU power, drive health and temperature without admin rights, and what holds a clock back right now.",
        "DeepMonitor czyta własną półroczną historię: przełącz tabelę na 3 dni, 7 dni, miesiąc albo całość i zobacz min, maks i średnią, a kliknięcie odczytu otwiera wykres z tego okresu. Pokazuje pobór mocy procesora i karty, zdrowie i temperaturę dysków bez uprawnień administratora oraz to, co w tej chwili trzyma zegar w dół."),
    "drivers": (
        "A new Driver Center: one PLAY searches Windows Update for drivers matched to your hardware and installs the ones you tick. The restore point made first is looked up on Windows' own list and shown with its date. It compares your NVIDIA driver with the newest one for your exact card, shows the BIOS age, and on a laptop running low on battery asks for the charger before it starts. Offline stays the default: it asks once before going online and logs every search and install.",
        "Nowe Centrum sterowników: jeden PLAY szuka w Windows Update sterowników do Twojego sprzętu i instaluje te, które zaznaczysz. Utworzony wcześniej punkt przywracania jest odszukany na liście samego Windows i pokazany z datą. Centrum porównuje sterownik NVIDIA z najnowszym dla Twojej dokładnej karty, pokazuje wiek BIOS-u, a na laptopie ze słabą baterią prosi przed instalacją o zasilacz. Offline pozostaje domyślne: program pyta raz, zanim połączy się z siecią, i zapisuje każde szukanie i instalację."),
    "fan-dashboard": (
        "One tile per fan: the temperature it follows, one big number, a 2-minute chart and a line saying where the number comes from, measured or the curve's target. The graphics card shows what its driver reports, including a fan stopped in 0 dB mode. A guide says how to get real fan speeds on your PC, and an old LibreHardwareMonitor with the unsafe WinRing0 driver gets four steps to the newer version. Nothing on this page controls a fan yet.",
        "Jeden kafelek na wentylator: temperatura, za którą idzie, jedna duża liczba, wykres z 2 minut i zdanie, skąd ta liczba pochodzi, ze zmierzenia czy z celu krzywej. Karta graficzna pokazuje to, co podaje jej sterownik, także wentylator zatrzymany w trybie 0 dB. Przewodnik mówi, jak zobaczyć prawdziwe obroty na Twoim komputerze, a stary LibreHardwareMonitor z niebezpiecznym sterownikiem WinRing0 dostaje cztery kroki do nowszej wersji. Ta strona jeszcze nie steruje wentylatorem."),
    "games": (
        "The library grows from 313 to <b>773 games</b>. After you play, one sentence says <a href=\"{P:/features/game-verdict/}\">what held the game back</a>, and before you buy, <a href=\"{P:/features/can-i-run-it/}\">778 games can be checked against your PC</a>.",
        "Biblioteka rośnie z 313 do <b>773 gier</b>. Po graniu jedno zdanie mówi, <a href=\"{P:/features/game-verdict/}\">co hamowało grę</a>, a przed zakupem <a href=\"{P:/features/can-i-run-it/}\">778 gier sprawdzisz ze swoim komputerem</a>."),
    "hck-gpt": (
        "hck_GPT answers what was asked: one program by name, a moment in the past (\"how hot was it last night\"), two questions in one message, and corrections. It also knows things that need no measurement: <b>409 short answers</b> to general questions, 42 Windows error codes, 22 keyboard shortcuts and 26 places in Settings with a link that opens them. And it talks less on its own: about 20 messages a day, urgent ones always.",
        "hck_GPT odpowiada na to, o co pytasz: o jeden program z nazwy, o chwilę z przeszłości („jak gorąco było wczoraj wieczorem”), na dwa pytania naraz i po poprawce. Zna też rzeczy, które nie wymagają pomiaru: <b>409 krótkich odpowiedzi</b> na ogólne pytania, 42 kody błędów Windows, 22 skróty klawiszowe i 26 miejsc w Ustawieniach z linkiem, który je otwiera. Sam z siebie mówi mniej: około 20 wiadomości dziennie, pilne zawsze."),
    "health-report": (
        "<b>A report for a forum:</b> one click and the post is on your clipboard, with parts, driver and BIOS versions, the last 24 hours, what looks wrong and what changed this week. Without your name, computer name, serial numbers or folders. The health score now also leaves out power that was cut while Windows was already shutting down.",
        "<b>Raport na forum:</b> jedno kliknięcie i post czeka w schowku: podzespoły, wersje sterownika i BIOS-u, ostatnie 24 godziny, co wygląda źle i co zmieniło się w tym tygodniu. Bez Twojego imienia, nazwy komputera, numerów seryjnych i folderów. Ocena zdrowia pomija też prąd odcięty, gdy Windows już się zamykał."),
    "learning": (
        "The dashboard tiles use what was learned: instead of \"all good\" they say \"normal, usually up to 64%\" for this PC. Every sudden shutdown gets <a href=\"{P:/features/why-it-turned-off/}\">its own story</a>, hours of sleep no longer count as idle time, and the history <a href=\"{P:/features/safety-net/}\">keeps daily copies of itself</a>.",
        "Kafelki na panelu korzystają z tego, czego program się nauczył: zamiast „wszystko dobrze” piszą „w normie, zwykle do 64%” dla tego komputera. Każde nagłe wyłączenie dostaje <a href=\"{P:/features/why-it-turned-off/}\">własne wyjaśnienie</a>, godziny uśpienia nie liczą się już jako bezczynność, a historia <a href=\"{P:/features/safety-net/}\">sama robi codzienne kopie</a>."),
    "network-test": (
        "Ask the short way: \"why is the internet slow\" starts this test straight away instead of a check of the whole PC. With Network Access switched off, hck_GPT says so and shows how to test the connection by hand.",
        "Wystarczy krótkie pytanie: „czemu internet jest wolny” od razu uruchamia ten test, a nie sprawdzanie całego komputera. Przy wyłączonym dostępie do sieci hck_GPT mówi o tym wprost i pokazuje, jak sprawdzić połączenie ręcznie."),
    "optimization-guide": (
        "Every temporary change is written down before it happens, and one button, <b>Undo everything</b>, puts it all back. Where a step needs administrator rights there is a button for exactly that moment. The whole <a href=\"{P:/features/safety-net/}\">safety net</a> has its own page.",
        "Każda chwilowa zmiana jest zapisana, zanim się wydarzy, a jeden przycisk, <b>Cofnij wszystko</b>, przywraca całość. Gdy krok wymaga uprawnień administratora, jest przycisk dokładnie na tę chwilę. Cała <a href=\"{P:/features/safety-net/}\">siatka bezpieczeństwa</a> ma własną stronę."),
    "overclock": (
        "The reason a clock is held back is now also in DeepMonitor, live: power, heat, or nothing. And after a game, <a href=\"{P:/features/game-verdict/}\">the verdict</a> says whether heat slowed the card or the processor while you played.",
        "Powód, dla którego zegar jest trzymany w dół, widać teraz także w DeepMonitorze, na żywo: moc, temperatura albo nic. A po grze <a href=\"{P:/features/game-verdict/}\">werdykt</a> mówi, czy w trakcie grania kartę lub procesor spowolniło ciepło."),
    "overlay": (
        "The overlay gets a builder: switch sections on, pick readings with chips and drag them into your order, with a live preview. New readings: disk read and write, the hottest drive, Vcore, network and ping (one small packet every 2 s, only while ping is shown). A reading without a sensor shows \"--\", never a guess.",
        "Nakładka dostaje kreator: włączasz sekcje, wybierasz odczyty i przeciągasz je w swojej kolejności, z podglądem na żywo. Nowe odczyty: odczyt i zapis dysku, najgorętszy dysk, Vcore, sieć i ping (jeden mały pakiet co 2 s, tylko gdy ping jest widoczny). Odczyt bez czujnika pokazuje „--”, nigdy zgadywanie."),
    "pc-map": (
        "My PC keeps its strong colours and gains depth: tiles with a lit edge, glass chips, and numbers that explain themselves when you point at them. Any program name on the page opens the same card as in <a href=\"{P:/features/process-center/}\">Process Center</a>.",
        "Mój PC zachowuje mocne kolory i dostaje głębię: kafelki z podświetloną krawędzią, szklane etykiety i liczby, które same się tłumaczą po najechaniu. Nazwa programu na tej stronie otwiera tę samą kartę co w <a href=\"{P:/features/process-center/}\">Centrum procesów</a>."),
    "privacy-data": (
        "The welcome window shows the hardware snapshot switch before anything is sent, with the full list of fields one click away. The report for a forum leaves out names, folders and serial numbers on purpose. \"Delete my data\" also removes the daily copies of your history, and models that run on Ollama's servers are never used.",
        "Okno powitania pokazuje przełącznik migawki sprzętu, zanim cokolwiek zostanie wysłane, a pełna lista pól jest o jedno kliknięcie dalej. Raport na forum celowo pomija nazwy, foldery i numery seryjne. „Usuń moje dane” kasuje też codzienne kopie historii, a modele działające na serwerach Ollamy nigdy nie są używane."),
    "process-center": (
        "The library grows from 648 to <b>1,368 programs</b>, all described in English and Polish. One card everywhere says who made it, what it does, whether you need it and how often it runs on this PC. A file that borrows the name of a Windows part but runs from another folder gets a red warning.",
        "Biblioteka rośnie z 648 do <b>1368 programów</b>, wszystkie opisane po polsku i angielsku. Jedna karta, wszędzie taka sama, mówi: kto to zrobił, co robi, czy jest potrzebne i jak często działa na tym komputerze. Plik, który podszywa się pod część Windows, ale działa z innego folderu, dostaje czerwone ostrzeżenie."),
    "services-manager": (
        "One published list of services that are never stopped, shared by TURBO, this page and hck_GPT. Search works across every name and description, in the Polish interface services carry the names Windows shows, and TURBO leaves Remote Desktop running while you work over it. Limited mode gets an <b>Allow as administrator</b> button, only until you close the program.",
        "Jedna opublikowana lista usług, których nic nie zatrzyma, wspólna dla TURBO, tej strony i hck_GPT. Wyszukiwarka przegląda wszystkie nazwy i opisy, w polskim interfejsie usługi mają nazwy takie jak w Windows, a TURBO nie rusza Pulpitu zdalnego, gdy przez niego pracujesz. Tryb ograniczony dostaje przycisk <b>Zezwól jako administrator</b>, tylko do zamknięcia programu."),
    "stability-tests": (
        "If the PC does go out under load, the next start tells you why: <a href=\"{P:/features/why-it-turned-off/}\">the shutdown story</a> puts the Windows log next to the last recorded minutes, with temperatures and load.",
        "Jeśli komputer jednak zgaśnie pod obciążeniem, następny start powie dlaczego: <a href=\"{P:/features/why-it-turned-off/}\">historia wyłączenia</a> zestawia dziennik Windows z ostatnimi zapisanymi minutami, temperaturą i obciążeniem."),
    "startup-manager": (
        "Point at any entry and the card says who made it, what it does, whether you need it and how often it runs here, with the reason in English or Polish. It works for the registry, folders, the scheduler, Store apps and the entries already off. Entries of all users get an <b>Allow as administrator</b> button.",
        "Najedź na dowolny wpis, a karta powie, kto to zrobił, co robi, czy jest potrzebne i jak często tu działa, z powodem po polsku lub angielsku. Działa dla rejestru, folderów, harmonogramu, aplikacji ze Sklepu i wpisów już wyłączonych. Wpisy wszystkich użytkowników dostają przycisk <b>Zezwól jako administrator</b>."),
    "time-travel": (
        "Click the red band of a sudden shutdown and read <a href=\"{P:/features/why-it-turned-off/}\">what most likely happened</a>. Days with a clock change have 23 or 25 hours, a wrong clock no longer clears old history, and the history file checks itself and <a href=\"{P:/features/safety-net/}\">keeps its last three daily copies</a>.",
        "Kliknij czerwony pas nagłego wyłączenia i przeczytaj, <a href=\"{P:/features/why-it-turned-off/}\">co się najpewniej stało</a>. Dni ze zmianą czasu mają 23 albo 25 godzin, zły zegar nie skasuje już starej historii, a plik historii sam się sprawdza i <a href=\"{P:/features/safety-net/}\">trzyma trzy ostatnie codzienne kopie</a>."),
    "turbo": (
        "TURBO gets its own tab with one big PLAY. It measures RAM, CPU load and active processes right before it acts and again 30 s later, and says \"No measurable change\" when nothing moved more than normal noise. Background apps are <b>slowed down first</b>, paused only if you choose it, and never while they play sound, use the microphone or camera, move files or hold an unsaved document. If PC Workman disappears, <a href=\"{P:/features/safety-net/}\">a small guardian wakes them</a>.",
        "TURBO dostaje własną zakładkę z jednym dużym PLAY. Mierzy RAM, procesor i aktywne procesy tuż przed działaniem i 30 s później, a gdy nic nie ruszyło się bardziej niż zwykły szum, mówi „Brak mierzalnej zmiany”. Programy w tle są <b>najpierw spowalniane</b>, wstrzymane tylko na Twój wybór i nigdy wtedy, gdy grają dźwięk, używają mikrofonu lub kamery, przesyłają pliki albo mają niezapisany dokument. Gdyby PC Workman zniknął, <a href=\"{P:/features/safety-net/}\">mały strażnik je obudzi</a>."),
    "upgrade-readiness": (
        "The offline library grows to <b>345 processors, 175 graphics cards, 342 motherboards and 111 memory kits</b>. Two parts can be named in one question: \"3070 or 5060\" compares them, and \"will a Ryzen 5 1600 keep up with an RTX 5070\" judges the pair.",
        "Biblioteka offline rośnie do <b>345 procesorów, 175 kart graficznych, 342 płyt głównych i 111 zestawów pamięci</b>. W jednym pytaniu możesz nazwać dwie części: „3070 czy 5060” je porówna, a „czy Ryzen 5 1600 uciągnie RTX 5070” oceni parę."),
}

SECTION = {
    "cleanup": ("What can I uninstall", "Co mogę odinstalować",
        "<p>Games and programs you stopped using take far more space than any cache. This window lists them with the size measured in the folder, because the number Windows keeps is often wrong, and with the last day they were used. That day comes from Steam, from Windows' own records and from PC Workman's history, all read on your PC.</p>"
        + img("cleanup/unused-programs-en-780.webp", 780, 631, "Window What can I uninstall: not used for 3 months 7 programs, together 288.2 GB, with size bars and the last use: Baldur's Gate 3 148.2 GB 4 months ago, Battlefield V 92.4 GB 7 months ago, LibreOffice not seen since 26.06.2026.", "Unused programs (demo list): the biggest ones untouched for three months first.")
        + "<ul><li>A program none of the records saw is \"not seen since\" a date, never \"never used\".</li><li>Drivers, libraries and parts of Windows are not on the list. Tools other programs call, such as Git or Java, get no advice.</li><li>PC Workman removes nothing: the button opens the list of apps in Windows.</li></ul>",
        "<p>Gry i programy, których już nie używasz, zajmują dużo więcej niż jakakolwiek pamięć podręczna. To okno pokazuje je z rozmiarem zmierzonym w folderze, bo liczba zapisana w Windows często się myli, i z ostatnim dniem użycia. Ten dzień pochodzi ze Steama, z zapisów Windows i z historii PC Workmana, a wszystko jest czytane na Twoim komputerze.</p>"
        + img("cleanup/unused-programs-pl-780.webp", 780, 631, "Okno Co mogę odinstalować: nieużywane od 3 miesięcy 7 programów, razem 288,2 GB, z paskami rozmiaru i ostatnim użyciem: Baldur's Gate 3 148,2 GB 4 miesiące temu, Battlefield V 92,4 GB 7 miesięcy temu, LibreOffice nie widziany od 26.06.2026.", "Nieużywane programy (lista pokazowa): na górze największe z tych, których nikt nie ruszał od trzech miesięcy.")
        + "<ul><li>Program, którego nie widział żaden z zapisów, jest „nie widziany od” daty, nigdy „nigdy nieużywany”.</li><li>Sterowników, bibliotek i części Windows na liście nie ma. Narzędzia wołane przez inne programy, jak Git czy Java, nie dostają porady.</li><li>PC Workman niczego nie usuwa: przycisk otwiera listę aplikacji w Windows.</li></ul>"),
    "health-report": ("A report you can paste on a forum", "Raport, który wkleisz na forum",
        "<p>\"Post your specs\" is the first answer to every question on Reddit, Discord or a hardware board. One click writes that post for you, in English or Polish, whatever language PC Workman itself uses.</p>"
        + img("health-report/forum-report-en-720.webp", 720, 631, "Window Report for a forum, copied: processor, graphics card with driver version, memory with part number, board with BIOS version, drives, Windows build, and a section What looks wrong: RAM usually 75% full and running without XMP.", "The window shows exactly what was copied, and you can change it. Nothing is sent.")
        + "<ul><li><b>Inside:</b> parts with driver and BIOS versions, the last 24 hours, what looks wrong, sudden shutdowns, the last game verdict, Windows and driver changes of the week.</li><li><b>Left out on purpose:</b> your user and computer name, folders, serial numbers, addresses, and the names of your programs and games.</li></ul>",
        "<p>„Podaj specyfikację” to pierwsza odpowiedź na każde pytanie na Reddicie, Discordzie i forum sprzętowym. Jedno kliknięcie pisze ten post za Ciebie, po polsku lub angielsku, niezależnie od języka samego programu.</p>"
        + img("health-report/forum-report-pl-720.webp", 720, 631, "Okno Raport na forum, skopiowane: procesor, karta graficzna z wersją sterownika, pamięć z numerem części, płyta z wersją BIOS-u, dyski, wersja Windows i część Co wygląda źle: RAM zwykle zajęty w 75% i bez XMP.", "Okno pokazuje dokładnie to, co zostało skopiowane, i możesz to zmienić. Nic nie jest wysyłane.")
        + "<ul><li><b>W środku:</b> podzespoły z wersjami sterownika i BIOS-u, ostatnie 24 godziny, co wygląda źle, nagłe wyłączenia, ostatni werdykt po grze, zmiany Windows i sterowników z tygodnia.</li><li><b>Celowo pominięte:</b> nazwa użytkownika i komputera, foldery, numery seryjne, adresy oraz nazwy Twoich programów i gier.</li></ul>"),
    "upgrade-readiness": ("Two parts in one question", "Dwie części w jednym pytaniu",
        "<p>Most people do not ask about one part. They stand in front of two.</p>"
        + img("upgrade-readiness/two-cards-en-1102.webp", 1102, 120, "hck_GPT asked 3070 or 5060: almost equally fast, within 3%. The better pick is the RTX 5060, because it is newer and draws 75 W less. If you already own one of them, keep it.", "\"3070 or 5060\": the difference, the pick, the reason, and when to keep what you have.")
        + "<p>Ask about a processor and a card together and it says which one will hold the other back, at which resolution, and what power supply the pair needs. It compares classes from the offline library and says so: a single game can differ.</p>",
        "<p>Mało kto pyta o jedną część. Zwykle stoisz przed dwiema.</p>"
        + img("upgrade-readiness/two-cards-pl-1102.webp", 1102, 120, "hck_GPT zapytany 3070 czy 5060: prawie tak samo szybkie, różnica do 3%. Lepszy wybór to RTX 5060, bo jest nowsza i bierze 75 W mniej. Jeśli masz już jedną z nich, zostaw ją.", "„3070 czy 5060”: różnica, wybór, powód i kiedy zostać przy tym, co masz.")
        + "<p>Zapytaj o procesor i kartę naraz, a dowiesz się, co będzie hamować co, w jakiej rozdzielczości i jakiego zasilacza potrzebuje ta para. Porównuje klasy z biblioteki offline i mówi o tym: w konkretnej grze różnica bywa inna.</p>"),
    "hck-gpt": ("Questions that need no measurement", "Pytania, które nie wymagają pomiaru",
        "<p>Most questions about a PC are not about this second. In 2.0.0 hck_GPT also answers the general ones, offline, from texts written for it and shipped with the program:</p>"
        "<ul><li><b>409 short answers:</b> buying a used PC or a monitor, one memory stick or two, OLED burn-in, moving games to another drive, a lost Windows key, a child's account, what to do with a swollen battery.</li>"
        "<li><b>42 Windows error codes,</b> 22 keyboard shortcuts and 26 places in Settings with a link that opens them.</li>"
        "<li><b>Windows by its names:</b> services, folders such as WinSxS and windows.old, and blue screen codes: what it is, what is true on this PC, and whether it may go.</li>"
        "<li><b>Small repairs in order:</b> printer, sound, microphone, camera, Bluetooth, a stuck Windows Update.</li>"
        "<li><b>Your games:</b> <a href=\"{P:/features/can-i-run-it/}\">will it run</a> for 778 games, and <a href=\"{P:/features/game-verdict/}\">what held the last one back</a>.</li></ul>"
        "<p>Where it can be checked, the answer says what is true on your PC. A card that does not exist in its list is not guessed.</p>",
        "<p>Większość pytań o komputer nie dotyczy tej sekundy. W 2.0.0 hck_GPT odpowiada też na ogólne, offline, z tekstów napisanych dla niego i dołączonych do programu:</p>"
        "<ul><li><b>409 krótkich odpowiedzi:</b> zakup używanego komputera albo monitora, jedna kość pamięci czy dwie, wypalanie OLED-a, przenoszenie gier na inny dysk, zgubiony klucz Windows, konto dziecka, co zrobić ze spuchniętą baterią.</li>"
        "<li><b>42 kody błędów Windows,</b> 22 skróty klawiszowe i 26 miejsc w Ustawieniach z linkiem, który je otwiera.</li>"
        "<li><b>Windows po imieniu:</b> usługi, foldery takie jak WinSxS i windows.old oraz kody niebieskich ekranów: co to jest, jak jest na tym komputerze i czy może zniknąć.</li>"
        "<li><b>Drobne naprawy po kolei:</b> drukarka, dźwięk, mikrofon, kamera, Bluetooth, zacięte Windows Update.</li>"
        "<li><b>Twoje gry:</b> <a href=\"{P:/features/can-i-run-it/}\">czy pójdzie</a> dla 778 gier i <a href=\"{P:/features/game-verdict/}\">co hamowało ostatnią</a>.</li></ul>"
        "<p>Gdzie da się to sprawdzić, odpowiedź mówi, jak jest na Twoim komputerze. Tego, czego nie ma na liście, nie zgaduje.</p>"),
}
