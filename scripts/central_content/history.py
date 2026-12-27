"""/central/history/: where Central comes from. Only dated, checkable facts: releases (CHANGELOG, GitHub),
the pages of this site (their dates), issues #108 to #113. Never why the idea came, never a workplace."""

from .common import DATE, taught_cta, u

D = DATE


def timeline(lang: str) -> str:
    en = [
        ("", "June 2025", "The first line of PC Workman", "Written locally, months before the code went to GitHub."),
        ("", "27 Oct 2025", "PC Workman 1.0.0", "The first release."),
        ("", "8 Nov 2025", "PC Workman on GitHub", "The first public commit: code, history and issues open to everyone."),
        ("", "7 Dec 2025", "PC Workman 1.5.0", "A new dashboard with real-time hardware health."),
        ("", "22 Jun 2026", "PC Workman 1.8.0", "Smart Learning: temperatures judged against a normal learned per workload, not a fixed limit. The root of each PC's normal in Central."),
        ("", "1 Jul 2026", "In the Microsoft Store", "PC Workman passes Microsoft's certification."),
        ("", "17 Nov 2026", "PC Workman 1.9.0", "hck_GPT draws conclusions from what PC Workman recorded: the root of the plain-word explanations in Central."),
        ("c", "21 Nov 2026", "PC Workman Central announced", "A page on this site: the hardware health of a whole lab on one screen."),
        ("c", "22 Nov 2026", "The rules written down first", "Hardware only, never screens or keystrokes; version 1 only looks; agents listen on no port."),
        ("", "29 Nov 2026", "PC Workman 1.9.8, signed with Sigstore", "Every release from here on carries a signature recorded in a public log."),
        ("c", "5 Dec 2026", "The plan and six public issues", "Scale in four stages (10, 20, 40, 60 PCs), the licence check once a month for Central only, issues #108 to #113 on GitHub."),
        ("", "21 Dec 2026", "PC Workman 2.0.0", "The largest rebuild of the program: new monitoring, dashboard and sidebar."),
        ("c", "23 Dec 2026", "The first working Central", "A prototype on simulated PCs: the honeycomb, Fleet Center, problems, reports."),
        ("c", "24 Dec 2026", "The demo on this site, and consent for the licence check", "The preview runs in the browser; the monthly licence line goes only with the admin's consent."),
    ]
    pl = [
        ("", "czerwiec 2025", "Pierwsza linijka PC Workmana", "Napisana lokalnie, kilka miesięcy przed tym, jak kod trafił na GitHuba."),
        ("", "27.10.2025", "PC Workman 1.0.0", "Pierwsze wydanie."),
        ("", "08.11.2025", "Repozytorium staje się publiczne", "Kod, historia i zgłoszenia otwarte dla wszystkich."),
        ("", "07.12.2025", "PC Workman 1.5.0", "Nowy dashboard ze zdrowiem sprzętu na żywo."),
        ("", "22.06.2026", "PC Workman 1.8.0", "Smart Learning: temperatury oceniane względem normy uczonej dla każdego obciążenia, nie stałego progu. Korzeń normy każdego komputera w Centralu."),
        ("", "01.07.2026", "W Microsoft Store", "PC Workman przechodzi certyfikację Microsoftu."),
        ("", "17.11.2026", "PC Workman 1.9.0", "hck_GPT wyciąga wnioski z tego, co zapisał PC Workman: korzeń wyjaśnień ludzkim językiem w Centralu."),
        ("c", "21.11.2026", "Zapowiedź PC Workman Central", "Strona na tej domenie: zdrowie sprzętu całej pracowni na jednym ekranie."),
        ("c", "22.11.2026", "Najpierw spisane zasady", "Tylko sprzęt, nigdy ekrany ani klawisze; wersja 1 tylko patrzy; agenci nie nasłuchują na żadnym porcie."),
        ("", "29.11.2026", "PC Workman 1.9.8, podpisany Sigstore", "Od tej pory każde wydanie ma podpis zapisany w publicznym rejestrze."),
        ("c", "05.12.2026", "Plan i sześć publicznych zgłoszeń", "Skala w czterech etapach (10, 20, 40, 60 komputerów), sprawdzenie licencji raz w miesiącu tylko w Centralu, zgłoszenia od #108 do #113 na GitHubie."),
        ("", "21.12.2026", "PC Workman 2.0.0", "Największa przebudowa programu: nowe monitorowanie, dashboard i menu boczne."),
        ("c", "23.12.2026", "Pierwszy działający Central", "Prototyp na symulowanych komputerach: plaster miodu, Centrum floty, problemy, raporty."),
        ("c", "24.12.2026", "Demo na tej stronie i zgoda na sprawdzanie licencji", "Podgląd działa w przeglądarce; comiesięczna linia licencji idzie tylko za zgodą admina."),
    ]
    rows = en if lang == "en" else pl
    return '<ol class="ct-time">' + "".join(f'<li{" class=\"c\"" if c else ""}><time>{d}</time><b>{t}</b><br>{x}</li>' for c, d, t, x in rows) + "</ol>"


PAGE = {
    "slug": "history", "date": D, "type": "Article", "published": "2026-12-24",
    "en": {
        "title": "Where PC Workman Central Comes From: Almost Two Years of PC Workman",
        "crumb": "History",
        "desc": "Central grew out of almost two years of PC Workman, first line of code in June 2025. Central itself was announced on 21 Nov 2026 and first ran on 23 Dec 2026.",
        "badge": "History &middot; 2025 to 2026",
        "h1": "Where Central comes from: almost two years of PC Workman",
        "tagline": "Central did not start from an empty file. It is what a monitor for one PC became after almost two years of work, most of it in public, when the question changed from \"how is my PC\" to \"how is the whole room\".",
        "summary": ("PC Workman Central is the fruit of almost two years of work on PC Workman, the free hardware monitor for one Windows PC: first line of code in June 2025, on GitHub since 8 November 2025. "
                    "Central was announced on 21 November 2026, its rules were written down the next day, and the plan with six public issues followed on 5 December 2026. "
                    "The first working Central ran on simulated PCs on 23 December 2026, and the demo went live on this site a day later. "
                    "One would not exist without the other: each PC's normal, the history, the explanations and the reports in Central all started as features of PC Workman."),
        "toc": [("time", "The timeline"), ("from", "What Central took from PC Workman"), ("rules", "Rules before code"), ("next", "What comes next"), ("faq", "Questions")],
        "body": f"""
<h2 id="time">The timeline</h2>
<p>Purple: PC Workman. Red: Central. Every date can be checked in the <a href="https://github.com/HuckleR2003/PC_Workman_HCK/blob/main/CHANGELOG.md" target="_blank" rel="noopener">changelog</a>, the <a href="https://github.com/HuckleR2003/PC_Workman_HCK/releases" target="_blank" rel="noopener">releases</a> or the <a href="https://github.com/HuckleR2003/PC_Workman_HCK/issues/108" target="_blank" rel="noopener">issues</a> on GitHub.</p>
{timeline("en")}

<h2 id="from">What Central took from PC Workman</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>In Central</th><th>Where it started in PC Workman</th></tr></thead>
<tbody>
<tr><td>Each PC judged against its own normal</td><td><a href="/features/deepmonitor/">DeepMonitor</a> and <a href="/features/learning/">Monitoring &amp; Learning</a>: a normal learned per workload, false sensors rejected</td></tr>
<tr><td>History of every PC, charts over days</td><td><a href="/features/time-travel/">Activity Memory</a> and the time travel of DeepMonitor</td></tr>
<tr><td>Explanations in plain words</td><td><a href="/features/hck-gpt/">hck_GPT</a>, the local assistant that explains readings</td></tr>
<tr><td>Dashboards with a few clear widgets</td><td>the dashboard of <a href="/features/pc-workman-2-0/">PC Workman 2.0.0</a></td></tr>
<tr><td>Driver age, drives filling up</td><td><a href="/features/drivers/">Setup &amp; Drivers</a> and <a href="/features/cleanup/">Cleanup</a> with its free space forecast</td></tr>
<tr><td>The management report</td><td>the <a href="/features/health-report/">Health report</a> of one PC</td></tr>
<tr><td>Signed, scanned, analysed releases</td><td>Sigstore, VirusTotal and CodeQL, described on the <a href="/trust/">trust page</a></td></tr>
</tbody></table></div>
{taught_cta("en")}
<p>It also works the other way. Building the view for forty PCs showed what a single PC needs too: an activity log of what the program did and why, now in tests for the next PC Workman release.</p>

<h2 id="rules">Rules before code</h2>
<p>The order matters. The list of what Central never collects (screens, keystrokes, websites, names of your files, Windows user names) and the decision that version 1 only looks were written on 22 November 2026, a month before the first line of Central ran. While PC Workman was being built, three companies asked, independently, whether it could watch a whole room of computers. The answer to each was the same: first the rules, then a demo anyone can open, then a pilot.</p>

<h2 id="next">What comes next</h2>
<ul>
<li>The agent: PC Workman without a window on each PC, reporting only to Central (<a href="https://github.com/HuckleR2003/PC_Workman_HCK/issues/109" target="_blank" rel="noopener">issue #109</a>).</li>
<li>A pilot in one school lab and one small office, at stage 1, ten PCs (<a href="https://github.com/HuckleR2003/PC_Workman_HCK/issues/108" target="_blank" rel="noopener">issue #108</a>). For the pilot, Marcin installs and configures Central on site, and schools or companies with more than 20 PCs are welcome to write.</li>
<li>The price, set only after the pilot.</li>
</ul>
<p>Until then: <a href="{u("demo", "en")}">try the demo</a>, read <a href="{u("security", "en")}">how Central handles security</a>, or <a href="/central/#pilot">ask about the pilot</a>.</p>
""",
        "faq": [
            ("When did work on PC Workman Central start?", "Central was announced on 21 November 2026 and its rules were written on 22 November 2026. It builds on PC Workman: first line of code in June 2025, on GitHub since 8 November 2025."),
            ("Is PC Workman Central a separate program from PC Workman?", "Yes. Central runs on the admin's PC and shows a whole fleet; on each PC it will use PC Workman without a window as its agent. PC Workman for one PC stays a separate free program."),
            ("Is PC Workman still free?", "Yes. PC Workman for one PC is free and open source under GPL-3.0. Central is a separate product, source-available under the PolyForm Strict License 1.0.0: you can read it, not reuse it, and it is not open source. Central FREE covers up to 10 devices and you install it yourself; the paid licence comes with an on-site visit, installation and configuration by Marcin Firmuga, who builds Central."),
        ],
        "related": [(u("", "en"), "PC Workman Central: overview"), ("/central/plan/", "The plan: scale, licence, decisions"),
                    ("/what-is-pc-workman/", "What is PC Workman")],
    },
    "pl": {
        "title": "Skąd się wziął PC Workman Central: prawie dwa lata PC Workmana",
        "crumb": "Historia",
        "desc": "Central wyrósł z prawie dwóch lat PC Workmana, pierwsza linijka kodu w czerwcu 2025. Sam Central ogłosiłem 21.11.2026, pierwszy raz zadziałał 23.12.2026.",
        "badge": "Historia &middot; 2025 do 2026",
        "h1": "Skąd się wziął Central: prawie dwa lata PC Workmana",
        "tagline": "Central nie zaczął się od pustego pliku. To tym stał się monitor dla jednego komputera po prawie dwóch latach pracy, w większości publicznej, gdy pytanie zmieniło się z „jak się ma mój komputer” na „jak się ma cała sala”.",
        "summary": ("PC Workman Central to owoc prawie dwóch lat pracy nad PC Workmanem, darmowym monitorem sprzętu dla jednego komputera z Windows: pierwsza linijka kodu w czerwcu 2025, na GitHubie od 8 listopada 2025. "
                    "Central został zapowiedziany 21 listopada 2026, jego zasady spisano następnego dnia, a plan z sześcioma publicznymi zgłoszeniami przyszedł 5 grudnia 2026. "
                    "Pierwszy działający Central ruszył na symulowanych komputerach 23 grudnia 2026, a dzień później demo pojawiło się na tej stronie. "
                    "Jedno nie istniałoby bez drugiego: norma każdego komputera, historia, wyjaśnienia i raporty w Centralu zaczęły się jako funkcje PC Workmana."),
        "toc": [("time", "Oś czasu"), ("from", "Co Central wziął z PC Workmana"), ("rules", "Zasady przed kodem"), ("next", "Co dalej"), ("faq", "Pytania")],
        "body": f"""
<h2 id="time">Oś czasu</h2>
<p>Fiolet: PC Workman. Czerwień: Central. Każdą datę można sprawdzić w <a href="https://github.com/HuckleR2003/PC_Workman_HCK/blob/main/CHANGELOG.md" target="_blank" rel="noopener">dzienniku zmian</a>, w <a href="https://github.com/HuckleR2003/PC_Workman_HCK/releases" target="_blank" rel="noopener">wydaniach</a> albo w <a href="https://github.com/HuckleR2003/PC_Workman_HCK/issues/108" target="_blank" rel="noopener">zgłoszeniach</a> na GitHubie.</p>
{timeline("pl")}

<h2 id="from">Co Central wziął z PC Workmana</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>W Centralu</th><th>Gdzie zaczęło się w PC Workmanie</th></tr></thead>
<tbody>
<tr><td>Każdy komputer oceniany względem własnej normy</td><td><a href="/features/deepmonitor/index_pl.html">DeepMonitor</a> i <a href="/features/learning/index_pl.html">Monitorowanie i nauka</a>: norma uczona dla każdego obciążenia, fałszywe czujniki odrzucane</td></tr>
<tr><td>Historia każdego komputera, wykresy z wielu dni</td><td><a href="/features/time-travel/index_pl.html">Pamięć aktywności</a> i podróż w czasie DeepMonitora</td></tr>
<tr><td>Wyjaśnienia ludzkim językiem</td><td><a href="/features/hck-gpt/index_pl.html">hck_GPT</a>, lokalny asystent, który tłumaczy odczyty</td></tr>
<tr><td>Dashboardy z kilkoma czytelnymi widgetami</td><td>dashboard <a href="/features/pc-workman-2-0/index_pl.html">PC Workmana 2.0.0</a></td></tr>
<tr><td>Wiek sterowników, zapełniające się dyski</td><td><a href="/features/drivers/index_pl.html">Konfiguracja i sterowniki</a> oraz <a href="/features/cleanup/index_pl.html">Czyszczenie</a> z prognozą wolnego miejsca</td></tr>
<tr><td>Raport dla dyrekcji</td><td><a href="/features/health-report/index_pl.html">Raport zdrowia</a> jednego komputera</td></tr>
<tr><td>Podpisane, skanowane, analizowane wydania</td><td>Sigstore, VirusTotal i CodeQL, opisane na <a href="/trust/index_pl.html">stronie zaufania</a></td></tr>
</tbody></table></div>
{taught_cta("pl")}
<p>Działa to też w drugą stronę. Budowa widoku dla czterdziestu komputerów pokazała, czego potrzebuje także pojedynczy komputer: dziennika aktywności, czyli tego, co program zrobił i dlaczego; jest teraz w testach do następnego wydania PC Workmana.</p>

<h2 id="rules">Zasady przed kodem</h2>
<p>Kolejność ma znaczenie. Lista tego, czego Central nigdy nie zbiera (ekrany, klawisze, strony, nazwy Twoich plików, nazwy użytkowników Windows), i decyzja, że wersja 1 tylko patrzy, zostały spisane 22 listopada 2026, miesiąc przed uruchomieniem pierwszej linijki Centrala. W czasie budowania PC Workmana trzy firmy niezależnie zapytały, czy mógłby pilnować całej sali komputerów. Każda dostała tę samą odpowiedź: najpierw zasady, potem demo, które każdy może otworzyć, potem pilotaż.</p>

<h2 id="next">Co dalej</h2>
<ul>
<li>Agent: PC Workman bez okna na każdym komputerze, raportujący tylko do Centrala (<a href="https://github.com/HuckleR2003/PC_Workman_HCK/issues/109" target="_blank" rel="noopener">zgłoszenie #109</a>).</li>
<li>Pilotaż w jednej pracowni szkolnej i jednym małym biurze, na etapie 1, dziesięć komputerów (<a href="https://github.com/HuckleR2003/PC_Workman_HCK/issues/108" target="_blank" rel="noopener">zgłoszenie #108</a>). Na pilotaż Marcin sam instaluje i konfiguruje Centrala na miejscu, a szkoły i firmy z ponad 20 komputerami mogą śmiało napisać.</li>
<li>Cena, ustalona dopiero po pilotażu.</li>
</ul>
<p>Do tego czasu: <a href="{u("demo", "pl")}">wypróbuj demo</a>, przeczytaj, <a href="{u("security", "pl")}">jak Central dba o bezpieczeństwo</a>, albo <a href="/central/index_pl.html#pilot">zapytaj o pilotaż</a>.</p>
""",
        "faq": [
            ("Kiedy zaczęła się praca nad PC Workman Central?", "Central został zapowiedziany 21 listopada 2026, a jego zasady spisano 22 listopada 2026. Opiera się na PC Workmanie: pierwsza linijka kodu w czerwcu 2025, na GitHubie od 8 listopada 2025."),
            ("Czy PC Workman Central to osobny program?", "Tak. Central działa na komputerze admina i pokazuje całą flotę; na każdym komputerze będzie używał PC Workmana bez okna jako agenta. PC Workman dla jednego komputera zostaje osobnym darmowym programem."),
            ("Czy PC Workman jest nadal darmowy?", "Tak. PC Workman dla jednego komputera jest darmowy i otwarty na licencji GPL-3.0. Central to osobny produkt z kodem do wglądu na licencji PolyForm Strict 1.0.0: można go czytać, nie można go używać ponownie, i to nie jest open source. Central FREE obejmuje do 10 urządzeń i instalujesz go sam; płatna licencja przychodzi z wizytą na miejscu, instalacją i konfiguracją przez Marcina Firmugę, który buduje Centrala."),
        ],
        "related": [(u("", "pl"), "PC Workman Central: przegląd"), ("/central/plan/index_pl.html", "Plan: skala, licencja, decyzje"),
                    ("/what-is-pc-workman/index_pl.html", "Czym jest PC Workman")],
    },
}

PAGES = [PAGE]
