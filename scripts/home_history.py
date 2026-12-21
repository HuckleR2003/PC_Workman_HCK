"""Two parts of the home page, English and Polish side by side: the small things nobody expects (gems)
and the time travel through the making of PC Workman, from before the first commit to today (history).

Sources, so nothing here is written from memory: CHANGELOG.md (versions, numbers), the repository dates on GitHub,
and the articles /blog/before-the-app/, /blog/fourteen-months/, /blog/from-taxi-to-developer/.
Pictures: docs/assets/images/history/ (real windows of 1.5.0, 1.7.1, 1.8.0, 1.9.8 and 2.0.0, title bars cut off; {l} = language)."""

IMG = "/assets/images/history"


def gems(lang):
    t = (lambda e, p: e) if lang == "en" else (lambda e, p: p)
    ix = "" if lang == "en" else "index_pl.html"
    f = lambda s: f"/features/{s}/{ix}"
    return f'''<section id="gems" class="hp">
            <div class="container">
                <header class="hp-head">
                    <h2>{t('Small things you <span class="highlight-green">would not expect</span>', 'Drobiazgi, których się <span class="highlight-green">nie spodziewasz</span>')}</h2>
                    <p>{t("These are the parts I am most fond of.", "To te fragmenty programu, które lubię najbardziej.")}</p>
                </header>
                <div class="gm">
                    <a class="gm-c gm-wide" href="{f("drivers")}">
                        <div class="gm-t"><h3>{t("The card you no longer have is still here", "Karta, której już nie masz, dalej tu jest")}</h3>
                        <p>{t("You changed the graphics card years ago. Its driver stayed in Windows, and Device Manager hides it. PC Workman compares what Windows remembers with what is really plugged in.", "Kartę graficzną zmieniłeś lata temu. Jej sterownik został w Windowsie, a Menedżer urządzeń go ukrywa. PC Workman porównuje to, co Windows pamięta, z tym, co naprawdę jest podłączone.")}</p></div>
                        <div class="gm-term" aria-hidden="true"><i>{t("Windows remembers", "Windows pamięta")}</i><span>GeForce RTX 3050</span><span>GeForce GT 1030</span><i>{t("plugged in", "podłączone")}</i><span class="ok">GeForce RTX 3050</span><span class="no">GeForce GT 1030 <b>{t("ghost", "duch")}</b></span></div>
                    </a>
                    <a class="gm-c" href="{f("turbo")}">
                        <div class="gm-rec" aria-hidden="true"><b>{t("RECEIPT", "PARAGON")}</b><span><i>{t("RAM before", "RAM przed")}</i><i>78%</i></span><span><i>{t("RAM after", "RAM po")}</i><i>61%</i></span><em>{t("example", "przykład")}</em></div>
                        <h3>{t("No receipt, no promise", "Nie ma paragonu, nie ma obietnicy")}</h3>
                        <p>{t("Every optimizer says the PC is faster now. This one prints the numbers from both sides and lists what it touched.", "Każdy optymalizator mówi, że komputer jest teraz szybszy. Ten drukuje liczby z obu stron i wypisuje, czego dotknął.")}</p>
                    </a>
                    <a class="gm-c" href="{f("games")}">
                        <div class="gm-toast" aria-hidden="true"><b>{t("Good luck at the tournament!", "Powodzenia na turnieju!")}</b><span>{t("CS2 launched.", "CS2 uruchomione.")}</span></div>
                        <h3>{t("It says hello to your game", "Wita się z twoją grą")}</h3>
                        <p>{t("It knows 1,300 games, and many have a greeting of their own. Planet Zoo asks if you are breeding an albino today.", "Zna 1300 gier, a wiele z nich ma własne powitanie. Planet Zoo pyta, czy wyhodujesz dziś albinoska.")}</p>
                    </a>
                    <a class="gm-c" href="{f("hck-gpt")}">
                        <div class="gm-term" aria-hidden="true"><i>{t("How much RAM does Opera take?", "Ile RAM-u bierze Opera?")}</i><i>{t("what about Discord?", "a Discord?")}</i><i>{t("why?", "czemu?")}</i><span class="ok">{t("can I close it?", "mogę go zamknąć?")}</span></div>
                        <h3>{t("It knows what you were talking about", "Wie, o czym rozmawialiście")}</h3>
                        <p>{t("One word is enough. Each short question belongs to the one before it, and after 20 minutes it lets the subject go.", "Wystarczy jedno słowo. Każde krótkie pytanie należy do poprzedniego, a po 20 minutach asystent odpuszcza temat.")}</p>
                    </a>
                    <a class="gm-c" href="{f("guides")}">
                        <div class="gm-rec" aria-hidden="true"><b>{t("GUIDE: RAM", "PORADNIK: RAM")}</b><span><i>{t("checked by the program", "sprawdził program")}</i><i>7</i></span><span><i>{t("ticked by you", "odhaczone przez Ciebie")}</i><i>7</i></span><span><i>{t("to do", "do zrobienia")}</i><i>3</i></span><em>{t("my PC", "mój PC")}</em></div>
                        <h3>{t("The guide has done part of the work", "Poradnik zrobił już część roboty")}</h3>
                        <p>{t("It looks at your PC first and ticks the steps that are already fine. You start with what is left.", "Najpierw patrzy na Twój komputer i odhacza kroki, które są już w porządku. Zaczynasz od tego, co zostało.")}</p>
                    </a>
                    <a class="gm-c" href="{f("benchmark")}">
                        <div class="gm-zero" aria-hidden="true"><b>0</b><span>{t("strangers to compare with", "obcych do porównania")}</span></div>
                        <h3>{t("A benchmark that refuses to rank you", "Benchmark, który nie robi rankingu")}</h3>
                        <p>{t("Your PC against itself from last month. If the new driver made it slower, you will read it here.", "Twój komputer kontra on sam sprzed miesiąca. Jeśli nowy sterownik go spowolnił, przeczytasz to tutaj.")}</p>
                    </a>
                    <a class="gm-c" href="{f("hck-gpt")}">
                        <div class="gm-toast" aria-hidden="true"><b>{t("Give me a riddle", "Daj zagadkę")}</b><span>{t("How many processes run right now? A, B or C", "Ile procesów działa teraz? A, B czy C")}</span></div>
                        <h3>{t("Ask it for a riddle", "Poproś go o zagadkę")}</h3>
                        <p>{t("Made from the numbers of your own PC. You answer with one letter, and it tells you how close you were.", "Ułożoną z liczb Twojego własnego komputera. Odpowiadasz jedną literą, a on mówi, czy trafiłeś.")}</p>
                    </a>
                    <a class="gm-c" href="{f("overclock")}">
                        <div class="gm-zero" aria-hidden="true"><b>0</b><span>{t("settings written, ever", "zapisanych ustawień, nigdy")}</span></div>
                        <h3>{t("The overclocking tab that refuses to overclock", "Zakładka, która odmawia podkręcania")}</h3>
                        <p>{t("It only measures, and then says what holds your clocks: heat, the power limit, or nothing at all.", "Tylko mierzy, a potem mówi, co trzyma twoje zegary: ciepło, limit mocy czy zupełnie nic.")}</p>
                    </a>
                    <a class="gm-c" href="{f("upgrade-readiness")}">
                        <div class="gm-trap" aria-hidden="true"><span>LGA1200</span><b>=</b><span>LGA1200</span><em>{t("and still no", "a jednak nie")}</em></div>
                        <h3>{t("Same socket, wrong processor", "Ta sama podstawka, zły procesor")}</h3>
                        <p>{t("A B460 board will not take an 11th-generation Intel, although the socket matches. It knows traps like this before you pay.", "Płyta B460 nie przyjmie Intela 11. generacji, choć podstawka pasuje. Zna takie pułapki, zanim zapłacisz.")}</p>
                    </a>
                    <a class="gm-c gm-wide gm-flip" href="{f("time-travel")}">
                        <div class="gm-t"><h3>{t("A gap in the chart also says something", "Dziura na wykresie też coś mówi")}</h3>
                        <p>{t("Most monitors leave an empty space when nothing was recorded. Here you read why: switched off, asleep, or a sudden shutdown you should look into.", "Większość monitorów zostawia puste miejsce, gdy nic nie zapisano. Tutaj przeczytasz dlaczego: komputer był wyłączony, uśpiony albo zgasł nagle i warto to sprawdzić.")}</p></div>
                        <div class="gm-gap" aria-hidden="true"><i style="--h:42%"></i><i style="--h:58%"></i><i style="--h:50%"></i><u class="off">{t("off · 14 h", "wyłączony · 14 h")}</u><i style="--h:38%"></i><i style="--h:62%"></i><i style="--h:70%"></i><u class="cut">{t("sudden shutdown", "nagłe wyłączenie")}</u><i style="--h:34%"></i><i style="--h:48%"></i><i style="--h:44%"></i></div>
                    </a>
                </div>
            </div>
        </section>'''


VERSIONS = (
    ("1.5.0", "pcw-1-5-0", 977, 574, ("7 December 2025", "7 grudnia 2025"),
     ("Big colourful buttons, the first live bars, and a black hole in the middle where the chart was going to be. It called itself Your PC Masterdude.",
      "Wielkie kolorowe przyciski, pierwsze żywe paski i czarna dziura na środku, w której miał być wykres. Mówił o sobie Your PC Masterdude.")),
    ("1.7.1", "pcw-1-7-1", 1160, 574, ("10 April 2026", "10 kwietnia 2026"),
     ("After 52 days without a release, up to three weeks of them on the road with only a phone. The chart came alive, the menu moved to the left and the red hck_GPT bar appeared at the bottom.",
      "Po 52 dniach bez wydania, z tego do trzech tygodni w trasie, z samym telefonem. Wykres ożył, menu przeszło na lewą stronę, a na dole pojawił się czerwony pasek hck_GPT.")),
    ("1.8.0", "pcw-1-8-0", 1160, 574, ("22 June 2026", "22 czerwca 2026"),
     ("It stops judging heat by one fixed limit and compares it with what is normal for your PC. Nine days later it is on the Microsoft Store.",
      "Przestaje oceniać temperaturę jednym sztywnym progiem i porównuje ją z tym, co jest normalne dla twojego komputera. Dziewięć dni później jest w Microsoft Store.")),
    ("1.9.8", "pcw-1-9-8", 1296, 640, ("29 November 2026", "29 listopada 2026"),
     ("The same idea, a different program: 1,003 tests, 313 games, 648 processes explained and an assistant that answers in two languages.",
      "Ten sam pomysł, inny program: 1003 testy, 313 gier, 648 opisanych procesów i asystent, który odpowiada w dwóch językach.")),
    ("2.0.0", "pcw-2-0-0-{l}", 1296, 662, ("22 December 2026", "22 grudnia 2026"),
     ("The largest step so far. The whole PC on one screen, guides that check their own steps, an answer to “why did it turn off?”, and a way back from every change. 1,900 tests, 1,300 games, 1,834 programs described.",
      "Największy krok do tej pory. Cały komputer na jednym ekranie, poradniki, które same sprawdzają kroki, odpowiedź na „dlaczego się wyłączył?” i droga powrotna z każdej zmiany. 1900 testów, 1300 gier, 1834 opisane programy.")),
)

# kind: life (red), code (green), sign (yellow)
ACTS = (
    (("Before there was a program", "Zanim był program"), "2022 - 2025", "warehouse", 438, 664,
     ("The warehouse in the Netherlands, 2025", "Magazyn w Holandii, 2025"), (
        ("life", ("30 November 2022", "30 listopada 2022"), ("My last class", "Ostatnia klasa technikum"),
         ("ChatGPT comes out. The websites that took me five hours at school take it fifteen minutes. I decide it has replaced me before I even started.",
          "Wychodzi ChatGPT. Strony, które w szkole robiłem pięć godzin, ono robi w piętnaście minut. Uznaję, że zastąpiło mnie, zanim w ogóle zacząłem.")),
        ("life", ("After school", "Po szkole"), ("Twelve dead projects", "Dwanaście martwych projektów"),
         ("Almost three years of slowly going out, like a battery. None of them died at the hard start. All of them died at seventy to eighty-five percent, where the thing works on your PC and showing it to anyone feels impossible.",
          "Prawie trzy lata gaśnięcia, jak bateria. Żaden nie umarł na trudnym początku. Wszystkie umierały między siedemdziesiątym a osiemdziesiątym piątym procentem, gdy rzecz działa u ciebie, a pokazanie jej komukolwiek wydaje się niemożliwe.")),
        ("code", ("Early 2025", "Początek 2025"), ("A shop that never opened", "Sklep, który nigdy nie ruszył"),
         ("HuckHub was going to sell very few things, each one checked first. It taught me that I cannot write adverts, and it left one rule: recommend nothing you have not checked. That rule still runs the parts database in PC Workman.",
          "HuckHub miał sprzedawać bardzo mało rzeczy, każdą najpierw sprawdzoną. Nauczył mnie, że nie umiem pisać reklam, i zostawił jedną zasadę: niczego nie polecaj, zanim tego nie sprawdzisz. Ta zasada do dziś rządzi bazą części w PC Workmanie.")),
        ("life", ("Spring 2025", "Wiosna 2025"), ("23,847 steps", "23 847 kroków"),
         ("A warehouse in Venlo. Fifteen to twenty kilometres on foot per shift. That number is from one day, from my phone.",
          "Magazyn w Venlo. Piętnaście do dwudziestu kilometrów pieszo na zmianę. Ta liczba to jeden dzień, z telefonu.")))),
    (("The thirteenth project", "Trzynasty projekt"), "VI - XII 2025", "doors", 700, 520,
     ("Everything I owned, by the door, 22 December 2025", "Wszystko, co miałem, przy drzwiach, 22 grudnia 2025"), (
        ("code", ("June 2025, 11 pm", "Czerwiec 2025, godzina 23"), ("The first lines", "Pierwsze linijki"),
         ("After a ten-hour shift, on my girlfriend's laptop from 2014. It reaches 77 °C before I open the editor. The idea fits in one sentence: do not tell me the processor is at 87%, tell me that Chrome takes 43 of it.",
          "Po dziesięciogodzinnej zmianie, na laptopie mojej dziewczyny z 2014 roku. Ma 77 °C, zanim otworzę edytor. Pomysł mieści się w jednym zdaniu: nie mów mi, że procesor jest na 87 procentach, powiedz, że Chrome bierze z tego 43.")),
        ("code", ("Summer 2025", "Lato 2025"), ("Windows 95 having a panic attack", "Windows 95 podczas ataku paniki"),
         ("That is how the first version looked. Emoji everywhere, endless scrolling. It worked and I was proud of it for two weeks, until I used it like a normal person.",
          "Tak wyglądała pierwsza wersja. Wszędzie emoji i przewijanie bez końca. Działała i byłem z niej dumny przez dwa tygodnie, aż użyłem jej jak normalny człowiek.")),
        ("code", ("Autumn 2025", "Jesień 2025"), ("29 features nobody ever saw", "29 funkcji, których nikt nie zobaczył"),
         ("Built and thrown away. 39,000 lines became 24,000. One of them drove the fans by itself: one bad curve can damage hardware, so I deleted it all. That is why the fan page came back as a planner, and why driving a fan is still off by default.",
          "Zbudowane i wyrzucone. Z 39 000 linii zostało 24 000. Jedna z nich sama sterowała wentylatorami: zła krzywa może uszkodzić sprzęt, więc skasowałem całość. Dlatego Wentylatory wróciły jako planer, a samo sterowanie jest do dziś domyślnie wyłączone.")),
        ("code", ("27 October 2025", "27 października 2025"), ("PC Workman 1.0.0", "PC Workman 1.0.0"),
         ("The first entry in the changelog. The numbers on the screen were still made up, and the changelog says so.",
          "Pierwszy wpis w dzienniku zmian. Liczby na ekranie były jeszcze udawane i dziennik mówi o tym wprost.")),
        ("sign", ("8 November 2025", "8 listopada 2025"), ("The repository goes public", "Repozytorium staje się publiczne"),
         ("Five months after the first lines. Almost everything above happened before anyone could see it.",
          "Pięć miesięcy po pierwszych linijkach. Prawie wszystko powyżej wydarzyło się, zanim ktokolwiek mógł to zobaczyć.")),
        ("life", ("22 December 2025", "22 grudnia 2025"), ("Three days before Christmas", "Trzy dni przed świętami"),
         ("I lose the job, and the flat with it. That night I open the laptop and start rebuild number four. At two there is toast and an energy drink, at three I am deleting whole parts of the program, at five the new core runs.",
          "Tracę pracę, a razem z nią mieszkanie. Tej nocy otwieram laptopa i zaczynam przebudowę numer cztery. O drugiej są tosty i energetyk, o trzeciej kasuję całe części programu, o piątej działa nowy rdzeń.")))),
    (("Out into the world", "W świat"), "I - VII 2026", "welding", 520, 585,
     ("Welding plastics by day, June 2026", "Za dnia spawanie plastików, czerwiec 2026"), (
        ("code", ("January 2026", "Styczeń 2026"), ("The best hours", "Najlepsze godziny"),
         ("Home, no job. The only month when the program got my best hours instead of the last ones, and the commit log shows it.",
          "Dom, bez pracy. Jedyny miesiąc, w którym program dostał moje najlepsze godziny zamiast ostatnich, i widać to w historii zmian.")),
        ("sign", ("April 2026", "Kwiecień 2026"), ("A stranger checks everything", "Nieznajomy sprawdza wszystko"),
         ("Someone downloads the program and, before running it, puts the whole code through a security audit. Then I get the results. Clean. The stranger becomes a tester.",
          "Pobiera program i zanim go uruchomi, przepuszcza cały kod przez audyt bezpieczeństwa. Potem przysyła mi wyniki. Są czyste. Zostaje testerem.")),
        ("life", ("June 2026", "Czerwiec 2026"), ("A good weld is boring", "Dobry zgrzew jest nudny"),
         ("By day I weld plastics in a repair shop. Nobody remembers a good weld because it looked clever, only because half a year later the part still holds. I know no better description of good code.",
          "Za dnia spawam plastiki w zakładzie napraw. Dobrego zgrzewu nikt nie pamięta dlatego, że wyglądał sprytnie, tylko dlatego, że pół roku później część nadal się trzyma. Nie znam lepszego opisu dobrego kodu.")),
        ("sign", ("1 July 2026", "1 lipca 2026"), ("Microsoft Store", "Microsoft Store"),
         ("A year earlier this was the last line of a roadmap, written by someone who did not believe it.",
          "Rok wcześniej to była ostatnia linijka planu, napisana przez kogoś, kto w nią nie wierzył.")))),
    (("Between shifts", "Między zmianami"), "VII - XII 2026", "taxi", 700, 640,
     ("3:37 in the taxi. The code came after.", "3:37 w taksówce. Kod był potem."), (
        ("life", ("28 July 2026", "28 lipca 2026"), ("Behind the wheel", "Za kierownicą"),
         ("A taxi in Radom, ten to twelve hours a day. The program gets what is left of the night.",
          "Taksówka w Radomiu, dziesięć do dwunastu godzin dziennie. Program dostaje to, co zostaje z nocy.")),
        ("code", ("2 August 2026", "2 sierpnia 2026"), ("A second project", "Drugi projekt"),
         ('The first commit of <a href="/hck-labs/scaling-laws/">Scaling Laws</a>, a game about running an AI lab. In September a stranger covers its whole Steam fee in one payment.',
          'Pierwszy commit <a href="/hck-labs/scaling-laws/index_pl.html">Scaling Laws</a>, gry o prowadzeniu laboratorium AI. We wrześniu nieznajomy jedną wpłatą pokrywa całą jej opłatę za Steama.')),
        ("code", ("November 2026", "Listopad 2026"), ("60+ countries", "60+ krajów"),
         ("Cleanup written from scratch, one panel with everything it has learned, one score for the health of the PC. Six releases in two weeks.",
          "Oczyszczanie napisane od nowa, jeden panel z tym, czego się nauczył, jedna ocena zdrowia komputera. Sześć wydań w dwa tygodnie.")),
        ("sign", ("1 December 2026", "1 grudnia 2026"), ("The train to Warsaw", "Pociąg do Warszawy"),
         ("My first contract as a junior developer, signed. I come home with a work laptop in my backpack, and in the evenings I sit down to PC Workman, as always.",
          "Pierwsza umowa programisty, podpisana. Wracam z laptopem służbowym w plecaku, a wieczorami siadam do PC Workmana, jak zawsze.")))),
    (("Today: 2.0.0", "Dziś: 2.0.0"), "XII 2026", "two-zero-{l}", 670, 416,
     ("2.0.0: a guide that has already checked half of its steps", "2.0.0: poradnik, który połowę kroków już sprawdził"), (
        ("code", ("Early December 2026", "Początek grudnia 2026"), ("180 messages in six days", "180 wiadomości w sześć dni"),
         ("I counted how often my own assistant spoke to me without being asked: 180 times in six days, once 47 times in a single day. In 2.0.0 it is about twenty a day, and the urgent ones always get through.",
          "Policzyłem, ile razy mój własny asystent odezwał się do mnie bez pytania: 180 razy w sześć dni, a jednego dnia 47. W 2.0.0 to około dwudziestu dziennie, a pilne zawsze przechodzą.")),
        ("code", ("8 December 2026", "8 grudnia 2026"), ("No small release", "Żadnego małego wydania"),
         ("After six releases in two weeks I stop. The next version will not be another list of fixes. It will be the program I wanted at the beginning, the one that says why.",
          "Po sześciu wydaniach w dwa tygodnie się zatrzymuję. Następna wersja nie będzie kolejną listą poprawek. Ma być programem, którego chciałem na początku: takim, który mówi dlaczego.")),
        ("code", ("18 and 19 December 2026", "18 i 19 grudnia 2026"), ("Ten steps", "Dziesięć kroków"),
         ("Monitoring, the guides, the benchmark, My PC: almost every page is built again. In one of the steps My PC loses its strong colours. I look at it and ask for them back. They are back.",
          "Monitoring, poradniki, benchmark, Mój PC: prawie każda strona powstaje od nowa. W jednym z kroków Mój PC traci swoje mocne kolory. Patrzę na to i proszę, żeby wróciły. Wróciły.")),
        ("sign", ("20 December 2026", "20 grudnia 2026"), ("Two computers to break", "Dwa komputery do psucia"),
         ("Two clean copies of Windows, on virtual machines, run it day and night. They are there so that something can go wrong: I even cut the power in the middle, to see what comes back.",
          "Dwie czyste kopie Windows na maszynach wirtualnych pracują z nim dzień i noc. Są po to, żeby coś mogło pójść źle: odcinam nawet prąd w środku pracy, żeby zobaczyć, co wróci.")),
        ("sign", ("22 December 2026", "22 grudnia 2026"), ("PC Workman 2.0.0", "PC Workman 2.0.0"),
         ('Exactly one year after the night with the toast and the energy drink. The largest step it has ever made: <a href="/features/pc-workman-2-0/">everything new, on one page</a>.',
          'Dokładnie rok po nocy z tostami i energetykiem. Największy krok, jaki ten program zrobił: <a href="/features/pc-workman-2-0/index_pl.html">wszystkie nowości na jednej stronie</a>.')),
        ("life", ("22 December 2026", "22 grudnia 2026"), ("One year since that night", "Rok od tamtej nocy"),
         ('I opened the records and read what I did on the 22nd of every month in between. Some of the dates are empty. <a href="/blog/a-year-after-losing-my-job/">The twelve dates</a>.',
          'Otworzyłem zapisy i sprawdziłem, co robiłem 22. dnia każdego miesiąca po drodze. Niektóre daty są puste. <a href="/blog/a-year-after-losing-my-job/index_pl.html">Dwanaście dat</a>.')))),
)


def history(lang):
    i = 0 if lang == "en" else 1
    t = lambda *x: x[i]
    ix = "" if i == 0 else "index_pl.html"
    last = len(VERSIONS) - 1
    radios = "".join(f'<input type="radio" name="ver" id="ver{k}" class="vr-r"{" checked" if k == last else ""}>' for k in range(len(VERSIONS)))
    stops = "".join(f'<label for="ver{k}"><b>{v[0]}</b><span>{v[4][i]}</span></label>' for k, v in enumerate(VERSIONS))
    shots = "".join(f'''
                        <figure class="vr-s"><img src="{IMG}/{v[1].format(l=lang)}.webp" width="{v[2]}" height="{v[3]}" alt="PC Workman {v[0]}, {v[4][i]}" loading="lazy" decoding="async"><figcaption>{v[5][i]}</figcaption></figure>''' for v in VERSIONS)
    acts = ""
    for (title, years, img, w, h, alt, items) in ACTS:
        li = "".join(f'''
                            <li class="{k}"><time>{d[i]}</time><h4>{n[i]}</h4><p>{x[i]}</p></li>''' for k, d, n, x in items)
        acts += f'''
                    <div class="tv-act">
                        <div class="tv-side"><div class="tv-pin"><span class="tv-y">{years}</span><h3>{title[i]}</h3><figure><img src="{IMG}/{img.format(l=lang)}.webp" width="{w}" height="{h}" alt="{alt[i]}" loading="lazy" decoding="async"><figcaption>{alt[i]}</figcaption></figure></div></div>
                        <ol class="tv-l">{li}
                        </ol>
                    </div>'''
    return f'''<section id="timeline" class="hp tv">
            <div class="container">
                <header class="hp-head">
                    <p class="hp-eyebrow">{t("Time travel", "Podróż w czasie")}</p>
                    <h2>{t('Before the first commit, <span class="highlight-neon">and everything after</span>', 'Przed pierwszym commitem <span class="highlight-neon">i wszystko, co potem</span>')}</h2>
                    <p>{t("PC Workman keeps the history of your computer. This is its own.", "PC Workman zapisuje historię twojego komputera. To jest jego własna.")}</p>
                </header>
                <div class="vr">
                    {radios}
                    <div class="vr-shots">{shots}
                    </div>
                    <div class="vr-stops" role="presentation">{stops}</div>
                </div>
                <p class="tv-legend"><span class="life">{t("life was leading", "prowadziło życie")}</span><span class="code">{t("code was leading", "prowadził kod")}</span><span class="sign">{t("a signal from outside", "sygnał z zewnątrz")}</span></p>
                <div class="tv-acts">{acts}
                </div>
                <div class="tv-end">
                    <p>{t("From October 2025 on, you can check every version in the changelog. The earlier dates are from my memory, and I would rather say so.", "Od października 2025 każdą wersję sprawdzisz w dzienniku zmian. Wcześniejsze daty mam z pamięci i wolę to napisać wprost.")}</p>
                    <p><a class="hp-more" href="/blog/fourteen-months/{ix}">{t("Month by month, with the costs", "Miesiąc po miesiącu, razem z kosztami")} &rarr;</a><a class="hp-more" href="/blog/before-the-app/{ix}">{t("The shop that is gone", "Sklep, którego już nie ma")} &rarr;</a><a class="hp-more" href="/roadmap/{ix}">{t("What comes next: 2.1", "Co dalej: 2.1")} &rarr;</a></p>
                </div>
            </div>
        </section>'''
