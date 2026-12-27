"""The middle of the home page, from "Something wrong right now?" to the blog, in English and Polish.

Both languages are written here side by side, so one can never miss a part the other has.
scripts/home_page.py puts the result between HOME:START and HOME:END. Order and length on purpose (12 Dec 2026):
a visitor with a problem first, then what the program answers, what it never touches, one download button,
the assistant, every tool in one line, the comparison, the story, the blog."""

import json

from home_history import gems, history
from home_stories import stories

F = "/assets/images/features"


def home(lang, fresh):
    i = 0 if lang == "en" else 1
    pl = i == 1
    t = lambda *x: x[i]
    ix = "index_pl.html" if pl else ""
    guide = lambda s: f"/guides/{s}/{ix}"
    feat = lambda s: f"/features/{s}/{ix}"
    more = t("How it works", "Zobacz, jak to działa")

    pills = "\n".join(f'                    <a href="{guide(s)}">{t(*n)}</a>' for s, n in (
        ("why-is-my-disk-at-100-percent", ("Disk stuck at 100%", "Dysk na 100%")),
        ("why-is-my-ram-usage-so-high", ("RAM always full", "RAM ciągle pełny")),
        ("why-are-my-pc-fans-so-loud", ("Fans too loud", "Za głośne wentylatory")),
        ("pc-restarts-while-gaming-kernel-power-41", ("Restarts while gaming", "Restarty podczas grania")),
        ("pc-freezes-for-a-few-seconds", ("Freezes for a few seconds", "Zawiesza się na kilka sekund")),
        ("what-is-this-process", ("What is this process", "Co to za proces"))))

    rows = ""
    for k, (slug, img, w, h, q, a, alt) in enumerate((
        ("health-report", "health-report/health-report", 1095, 520,
         ("Is my PC healthy?", "Czy mój komputer jest zdrowy?"),
         ("One score from 0 to 100, what pulls it down, and what to do first. This is my own PC: the memory runs slower than it could, and the report says so before I ask.",
          "Jedna ocena od 0 do 100, co ją obniża i co zrobić najpierw. Na zrzucie mój własny komputer: pamięć działa wolniej, niż może, i raport mówi to, zanim zapytam."),
         ("Health report with a score, what to do first and all findings", "Raport zdrowia z oceną, kolejnością działań i listą ustaleń")),
        ("turbo", "turbo/turbo", 1200, 628,
         ("Why is it so slow?", "Dlaczego działa tak wolno?"),
         ("See what takes your memory, disk and startup time. Before a game, one switch frees memory, changes the power plan and stops services you do not need. Switch it off and everything comes back. You get the numbers from before and after.",
          "Zobacz, co zabiera pamięć, dysk i czas startu. Przed grą jeden przełącznik zwalnia pamięć, zmienia plan zasilania i zatrzymuje zbędne usługi. Wyłączasz i wszystko wraca. Dostajesz liczby sprzed i po."),
         ("Optimization Center with TURBO and before-and-after receipts", "Centrum optymalizacji z TURBO i paragonami przed i po")),
        ("learning", "learning/learning", 1095, 530,
         ("Is 82 °C a lot?", "82 °C to dużo?"),
         ("It depends on what the PC is doing. The program learns the usual range separately for idle, light, medium and heavy work and for games. 82 °C can be normal in a game and a warning on an empty desktop.",
          "Zależy, co komputer akurat robi. Program uczy się zwykłego zakresu osobno dla spoczynku, lekkiej, średniej i ciężkiej pracy oraz gier. 82 °C może być normą w grze i ostrzeżeniem na pustym pulpicie."),
         ("What PC Workman has learned: temperature ranges for every kind of load", "Czego PC Workman się nauczył: zakresy temperatur dla każdego obciążenia")),
        ("upgrade-readiness", "upgrade-readiness/upgrade-readiness", 1095, 520,
         ("Will this part fit?", "Czy ta część będzie pasować?"),
         ("Type the part before you buy it. The answer is short: it fits, it needs a BIOS update, or it is the wrong socket. 345 processors and 175 graphics cards, checked without the internet.",
          "Wpisz część, zanim ją kupisz. Odpowiedź jest krótka: pasuje, wymaga aktualizacji BIOS-u albo to zła podstawka. 345 procesorów i 175 kart graficznych, sprawdzane bez internetu."),
         ("Upgrade Readiness: type a part and see whether it fits", "Upgrade Readiness: wpisz część i sprawdź, czy pasuje")))):
        src = f"{F}/{img}-{lang}"
        rows += f'''
                    <article class="hp-row{" is-flip" if k % 2 else ""}">
                        <div class="hp-row__t">
                            <h3>{t(*q)}</h3>
                            <p>{t(*a)}</p>
                            <a class="hp-more" href="{feat(slug)}">{more} &rarr;</a>
                        </div>
                        <a class="hp-shot" href="{feat(slug)}" tabindex="-1"><img src="{src}-{w}.webp" srcset="{src}-600.webp 600w, {src}-{w}.webp {w}w" sizes="(max-width: 900px) 92vw, 600px" width="{w}" height="{h}" alt="{t(*alt)}" loading="lazy" decoding="async"></a>
                    </article>'''

    rules = "".join(f'''
                        <li><b>{t(*a)}</b><span>{t(*b)}</span></li>''' for a, b in (
        (("Anti-cheat is never touched", "Anty-cheatu nie rusza nigdy"),
         ("Vanguard, EasyAntiCheat, BattlEye and FACEIT are left out of every optimization. It is a rule in the code, not a setting you have to find.",
          "Vanguard, EasyAntiCheat, BattlEye i FACEIT są wyłączone z każdej optymalizacji. To reguła w kodzie, a nie opcja do znalezienia.")),
        (("You can go back", "Zawsze możesz wrócić"),
         ("Services, startup entries and the power plan return with one click. Before a cleanup you see every file.",
          "Usługi, autostart i plan zasilania wracają jednym kliknięciem. Przed czyszczeniem widzisz każdy plik.")),
        (("Your conversations stay home", "Rozmowy zostają u ciebie"),
         ("The assistant works on your PC. No account, no API key, no cloud model.",
          "Asystent działa na twoim komputerze. Bez konta, bez klucza API i bez modelu w chmurze."))))

    layers = "".join(f"<li><b>{t(*a)}</b> {t(*b)}</li>" for a, b in (
        (("Understands the question.", "Rozumie pytanie."), ("335 kinds of question in Polish and English, through written rules and a small classifier trained for this job.", "335 rodzajów pytań po polsku i angielsku, z pisanych reguł i małego klasyfikatora wytrenowanego do tego zadania.")),
        (("Checks what the PC is doing.", "Sprawdza, co robi komputer."), ("A game, work or idle.", "Gra, praca czy spoczynek.")),
        (("Reads live values.", "Czyta wartości na żywo."), ("Temperatures, load, memory and processes.", "Temperatury, obciążenie, pamięć i procesy.")),
        (("Compares with history.", "Porównuje z historią."), ("This session, earlier anomalies and the range learned on this PC.", "Ta sesja, wcześniejsze anomalie i zakres wyuczony na tym komputerze.")),
        (("Adds the limits of your parts.", "Dokłada limity twoich części."), ("The rated power and the maximum temperature of your processor and card.", "Moc znamionowa i maksymalna temperatura twojego procesora i karty.")),
        (("Answers with numbers.", "Odpowiada liczbami."), ("If something needs doing, it proposes one step and waits for your yes.", "Jeśli coś trzeba zrobić, proponuje jeden krok i czeka na twoje tak."))))

    vs = "".join(f'''
                        <a class="hp-vs" href="/alternatives/{s}/{ix}"><h3>{n}</h3><p><i>{t("Better at", "Lepszy w")}</i> {t(*a)}</p><p class="is-us"><i>PC Workman</i> {t(*b)}</p></a>''' for s, n, a, b in (
        ("hwinfo", "HWiNFO", ("the most sensors on Windows, logging and alerts", "najwięcej czujników w Windowsie, zapis i alerty"), ("one temperature to trust, your own normal, months of history", "jedna temperatura, której można ufać, twoja norma, miesiące historii")),
        ("msi-afterburner", "MSI Afterburner", ("overclocking, card fan curves and the RTSS overlay", "podkręcanie, krzywe wentylatorów karty i nakładka RTSS"), ("the whole PC, and whether heat or power holds your clocks", "cały komputer i odpowiedź, czy zegary trzyma ciepło, czy moc")),
        ("ccleaner", "CCleaner", ("many supported apps and scheduled cleaning", "długa lista programów i czyszczenie według harmonogramu"), ("every file shown first, no registry, what fills the rest of the disk", "najpierw każdy plik, bez rejestru, i co zajmuje resztę dysku")),
        ("hwmonitor", "HWMonitor", ("tiny, instant, wide sensor support", "malutki, natychmiastowy, szerokie wsparcie czujników"), ("the same readings with an explanation and history", "te same odczyty z wyjaśnieniem i historią"))))

    rel = "".join(f'<li><a href="{u}"><b>{v}</b> {t(*x)}</a></li>' for v, u, x in (
        ("2.0.0", feat("pc-workman-2-0"), ("It tells you why: the largest step so far, with a way back from every change", "Mówi dlaczego: największy krok do tej pory, z drogą powrotną z każdej zmiany")),
        ("1.9.8", f"/blog/pc-workman-1-9-8-what-it-learned/{ix}", ("What it learned: your day, your games and your normal in one panel", "Czego się nauczył: twój dzień, gry i twoja norma w jednym panelu")),
        ("1.9.7", f"/blog/pc-workman-1-9-7-know-your-pc/{ix}", ("Know Your PC: one health score, and parts read from their numbers", "Know Your PC: jedna ocena zdrowia i części odczytane z numerów"))))

    return f'''<!-- HOME:START (written by scripts/home_page.py from scripts/home_sections.py, do not edit here) -->
        <section id="fix-now" class="fixnow-section">
            <div class="container fixnow-wrap">
                <div class="fixnow-head">
                    <h2 class="fixnow-title">{t('Something wrong with your PC <span>right now</span>?', 'Coś się dzieje z komputerem <span>właśnie teraz</span>?')}</h2>
                    <p class="fixnow-sub">{t("Describe it in your own words. More than 60 free guides, no signup, and typos are fine.", "Opisz to po swojemu. Ponad 60 darmowych poradników, bez konta, a literówki nie przeszkadzają.")}</p>
                </div>
                <form class="fixnow-search" action="/guides/{ix}" method="get" role="search">
                    <input type="search" name="q" id="fixnowInput" data-site-search="{lang}" data-into="fixnowResults" autocomplete="off" spellcheck="false"
                           placeholder="{t("PC is slow, loud fans, svchost.exe, black screen...", "komputer muli, głośny wentylator, svchost.exe, czarny ekran...")}"
                           aria-label="{t("Describe your PC problem", "Opisz problem z komputerem")}">
                    <button type="submit">{t("Find the answer", "Znajdź odpowiedź")} &rarr;</button>
                </form>
                <div id="fixnowResults" class="ssr" aria-live="polite"></div>
                <div class="fixnow-pills">
{pills}
                    <a class="fixnow-all" href="/guides/{ix}">{t("All guides", "Wszystkie poradniki")} &rarr;</a>
                </div>
            </div>
        </section>

        <section id="modules" class="hp">
            <div class="container">
                <header class="hp-head">
                    <h2>{t('Four questions it <span class="highlight-green">answers for you</span>', 'Cztery pytania, na które <span class="highlight-green">odpowie za ciebie</span>')}</h2>
                    <p>{t("Most monitors show numbers. PC Workman says what they mean on your PC.", "Większość monitorów pokazuje liczby. PC Workman mówi, co znaczą na twoim komputerze.")}</p>
                </header>
                <div class="hp-rows">{rows}
                </div>
            </div>
        </section>

        <section id="respect" class="hp hp-tight">
            <div class="container">
                <div class="hp-safe">
                    <div>
                        <h2>{t("What it will never do to your PC", "Czego nigdy nie zrobi twojemu komputerowi")}</h2>
                        <ul>{rules}
                        </ul>
                    </div>
                    <div class="hp-get">
                        <strong>{t("Check your own PC", "Sprawdź swój komputer")}</strong>
                        <a href="/download/{ix}" class="cta-button primary"><span class="cta-icon-shape"></span>{t("Download v2.0.0, free", "Pobierz v2.0.0 za darmo")}</a>
                        <p>{t("Microsoft Store or ZIP. Windows 10 and 11, about 100 MB, no account.", "Microsoft Store albo ZIP. Windows 10 i 11, około 100 MB, bez konta.")}</p>
                        <a class="hp-more" href="/SECURITY_report{"_pl" if pl else ""}.html">{t("Is it safe? Check it yourself", "Czy to bezpieczne? Sprawdź sam")} &rarr;</a>
                    </div>
                </div>
            </div>
        </section>

        <section id="hckgpt" class="hp">
            <div class="container hp-gpt">
                <div>
                    <p class="hp-eyebrow">hck_GPT</p>
                    <h2>{t('Ask normally. It answers with <span class="highlight-neon">your numbers</span>', 'Zapytaj normalnie. Odpowie <span class="highlight-neon">twoimi liczbami</span>')}</h2>
                    <p>{t("“Should I buy more RAM or a new card?” is a question about your PC, not about the internet. hck_GPT reads your last days of use and answers from them. Ask “why” and it shows where the answer came from.",
                          "„Dokupić RAM czy nową kartę?” to pytanie o twój komputer, a nie o internet. hck_GPT czyta twoje ostatnie dni i odpowiada na ich podstawie. Zapytaj „dlaczego”, a pokaże, skąd to wie.")}</p>
                    <details class="hp-details"><summary>{t("How it gets to an answer", "Jak dochodzi do odpowiedzi")}</summary><ol>{layers}</ol></details>
                    <a class="hp-more" href="{feat("hck-gpt")}">{t("More real conversations", "Więcej prawdziwych rozmów")} &rarr;</a>
                </div>
                <a class="hp-shot" href="{feat("hck-gpt")}" tabindex="-1"><img src="{F}/hck-gpt/ans/{lang}-ram-or-gpu.webp" width="996" height="279" alt="{t("hck_GPT answering: more RAM or a new graphics card, from six days of real use", "hck_GPT odpowiada: więcej RAM czy nowa karta, na podstawie sześciu dni użycia")}" loading="lazy" decoding="async"></a>
            </div>
        </section>

        {gems(lang)}

        {stories(lang)}

        <section id="comparison" class="hp">
            <div class="container">
                <header class="hp-head">
                    <h2>{t("Already using something else?", "Używasz już czegoś innego?")}</h2>
                    <p>{t("Start with what the other tool does better. You can also use both.", "Zacznij od tego, w czym tamten program jest lepszy. Możesz też używać obu.")}</p>
                </header>
                <div class="hp-vss">{vs}
                </div>
                <p class="hp-center"><a class="hp-more" href="/alternatives/{ix}">{t("All eight comparisons", "Wszystkie osiem porównań")} &rarr;</a></p>
            </div>
        </section>

        <section id="story" class="hp">
            <div class="container">
                <div class="hp-story">
                    <a class="hp-photo" href="/blog/from-taxi-to-developer/{ix}" tabindex="-1"><img src="/assets/images/marcin/warsaw-after-signing-thumb.webp" alt="{t("Marcin Firmuga in Warsaw after signing the first developer contract", "Marcin Firmuga w Warszawie po podpisaniu pierwszej umowy programisty")}" width="220" height="220" loading="lazy" decoding="async"></a>
                    <div>
                        <p class="hp-eyebrow">{t("Who makes it", "Kto to robi")}</p>
                        <h2>{t('One person, <span class="highlight-neon">in the evenings</span>', 'Jedna osoba, <span class="highlight-neon">wieczorami</span>')}</h2>
                        <p>{t("No team and no investors. There was a laptop from 2014 that reached 94 °C, a warehouse, a shop, a repair shop and a taxi, and one rule: every number is measured, marked as an estimate, or not there at all.",
                              "Nie ma zespołu ani inwestorów. Był laptop z 2014 roku, który dochodził do 94 °C, magazyn, sklep, zakład napraw i taksówka, i jedna zasada: każda liczba jest zmierzona, oznaczona jako szacunek albo jej nie ma.")}</p>
                        <p>{t("I am Marcin, I am 23. On 1 December 2026 I signed my first contract as a junior developer. PC Workman goes on, in the evenings, as before.",
                              "Mam na imię Marcin, mam 23 lata. 1 grudnia 2026 podpisałem pierwszą umowę jako programista. PC Workman powstaje dalej, wieczorami, jak wcześniej.")}</p>
                        <a class="hp-more" href="/blog/from-taxi-to-developer/{ix}">{t("From a taxi to a developer contract", "Z taksówki do umowy programisty")} &rarr;</a>
                    </div>
                </div>
            </div>
        </section>

        {history(lang)}

        <section id="blog" class="hp hp-tight">
            <div class="container">
                <header class="hp-head">
                    <h2>{t("What is new", "Co nowego")}</h2>
                    <p>{t("Three posts a week and every release, with the real numbers.", "Trzy wpisy w tygodniu i każde wydanie, z prawdziwymi liczbami.")}</p>
                </header>
                {fresh}
                <ul class="hp-rel">{rel}</ul>
                <p class="hp-center"><a class="hp-more" href="https://github.com/HuckleR2003/PC_Workman_HCK/blob/main/CHANGELOG.md" target="_blank" rel="noopener">{t("Every release in the changelog", "Wszystkie wydania w dzienniku zmian")} &rarr;</a></p>
            </div>
        </section>
        <!-- HOME:END -->'''


FAQ = (
    (("What can I ask hck_GPT?", "O co mogę zapytać hck_GPT?"),
     ("Anything about this PC, in Polish or English: why it is slow, what is loading the processor, whether a temperature is fine, what to upgrade. It has its own answer to 335 kinds of question and reads the answer from your PC and its history. For open questions you can add a local Ollama model. No cloud and no API key.",
      "O wszystko, co dotyczy tego komputera, po polsku albo po angielsku: czemu działa wolno, co obciąża procesor, czy temperatura jest w porządku, co warto wymienić. Ma własną odpowiedź na 335 rodzajów pytań i czyta odpowiedź z twojego komputera i jego historii. Do pytań otwartych możesz dołożyć lokalny model Ollama. Bez chmury i bez klucza API.")),
    (("What exactly does TURBO do?", "Co dokładnie robi TURBO?"),
     ("Four things, and you choose which: frees memory (with your exclusions), switches to a faster power plan, stops services you do not need (Gaming, Economy or your own list) and calms idle background programs. All of it can be undone, and anti-cheat processes are never suspended or trimmed.",
      "Cztery rzeczy, a ty wybierasz które: zwalnia pamięć (z twoimi wyjątkami), włącza szybszy plan zasilania, zatrzymuje zbędne usługi (Gaming, Economy albo własna lista) i uspokaja bezczynne programy w tle. Wszystko da się cofnąć, a procesów anty-cheat nigdy nie zawiesza ani nie przycina.")),
    (("How long does it take to learn my PC?", "Jak długo uczy się mojego komputera?"),
     ("It starts with the first readings. Each of five kinds of load is useful after 20 samples and fully calibrated at 200. Until then it uses careful general limits. What you rarely do, it learns more slowly.",
      "Zaczyna od pierwszych odczytów. Każdy z pięciu rodzajów obciążenia jest przydatny po 20 próbkach, a w pełni skalibrowany przy 200. Do tego czasu używa ostrożnych, ogólnych progów. Tego, co robisz rzadko, uczy się wolniej.")),
    (("I have MSI Afterburner. Do I need this?", "Mam MSI Afterburner. Czy to mi potrzebne?"),
     ("They do different jobs and work together. Afterburner is the one for overclocking. PC Workman does not overclock: it explains what the readings mean on your PC, keeps the history, and looks after the rest, such as startup, services and disk space.",
      "To programy do różnych zadań i działają razem. Do podkręcania lepszy jest Afterburner. PC Workman nie podkręca: wyjaśnia, co odczyty znaczą na twoim komputerze, trzyma historię i pilnuje reszty, na przykład autostartu, usług i miejsca na dysku.")),
    (("Will it run on an old PC?", "Czy zadziała na starym komputerze?"),
     ("It was written on a laptop from 2014 with an i7-4710HQ. You need 64-bit Windows 10 or 11 and about 100 MB. Which temperatures, voltages and fan speeds you see depends on the sensors in your PC; the optional LibreHardwareMonitor adds more.",
      "Powstał na laptopie z 2014 roku z i7-4710HQ. Potrzebujesz 64-bitowego Windows 10 albo 11 i około 100 MB. To, jakie temperatury, napięcia i obroty zobaczysz, zależy od czujników w komputerze; opcjonalny LibreHardwareMonitor dodaje kolejne.")),
    (("Does it need administrator rights?", "Czy wymaga uprawnień administratora?"),
     ("Not for watching load, memory and temperatures. Stopping services, changing the power plan or suspending programs are system operations, so those do. The source code is public, so you can check what happens then.",
      "Do obserwowania obciążenia, pamięci i temperatur nie. Zatrzymywanie usług, zmiana planu zasilania i zawieszanie programów to operacje systemowe, więc one tak. Kod źródłowy jest publiczny, możesz sprawdzić, co się wtedy dzieje.")),
    (("Does it speak Polish?", "Czy działa po polsku?"),
     ("Yes, the whole program and hck_GPT speak Polish and English. You choose the language in Settings, and hck_GPT recognises it in every message.",
      "Tak, cały program i hck_GPT działają po polsku i po angielsku. Język wybierasz w Ustawieniach, a hck_GPT rozpoznaje go w każdej wiadomości.")))


def faq(lang):
    """the visible questions and the same text for search engines"""
    i = 0 if lang == "en" else 1
    items = "\n".join(f'''                    <div class="faq-item">
                        <button class="faq-question"><span>{q[i]}</span><span class="faq-icon">+</span></button>
                        <div class="faq-answer"><p>{a[i]}</p></div>
                    </div>''' for q, a in FAQ)
    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q[i], "acceptedAnswer": {"@type": "Answer", "text": a[i]}} for q, a in FAQ]}
    return f'''<section id="faq" class="faq-section">
            <div class="container">
                <div class="section-header">
                    <h2 class="section-title">{("Before you download", "Zanim pobierzesz")[i]}</h2>
                </div>

                <div class="faq-container">
{items}
                </div>
            </div>
        </section>''', json.dumps(data, ensure_ascii=False, indent=2)
