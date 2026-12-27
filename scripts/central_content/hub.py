"""/central/: the overview of PC Workman Central.

New on top: the demo, what the preview already does, security, history. Below it, the design written on
21 and 22 November 2026 (hub_legacy_en.html / hub_legacy_pl.html, kept with its anchors: #who, #sees, #not,
#how, #why, #already, #first, #plan, #rules, #risks, #compare, #pilot), corrected where facts changed."""

import os

from .common import APP, DATE, IMG, shot, taught_cta, try_demo, u
from .features import cards
from .security import sec_links

D = DATE
HERE = os.path.dirname(os.path.abspath(__file__))
SITE = "https://pcworkman.dev"


def legacy(lang: str) -> str:
    with open(os.path.join(HERE, f"hub_legacy_{lang}.html"), encoding="utf-8") as fh:
        return fh.read()


def software(lang: str) -> dict:
    en = lang == "en"
    return {
        "@context": "https://schema.org",
        "@type": "SoftwareApplication",
        "@id": SITE + "/central/#software",
        "name": "PC Workman Central",
        "applicationCategory": "UtilitiesApplication",
        "applicationSubCategory": "Computer lab and fleet hardware monitoring",
        "operatingSystem": "Windows 10, Windows 11",
        "url": SITE + "/central/",
        "inLanguage": ["en", "pl"],
        "description": ("Shows the hardware health of every PC in a computer lab or an office on one screen: temperatures against each machine's own normal, "
                        "drives, drivers and warnings in plain words. Works inside the local network without a cloud account and collects hardware data only, "
                        "never screens, keystrokes, websites, names of your files or user names. The only connection it makes on its own is a licence check once a month, one line, "
                        "only with the admin's consent; e-mail alerts go out only if the admin turns them on."),
        "releaseNotes": "Preview. An interactive demo on simulated data runs in the browser. Pilot for schools and small businesses.",
        "softwareHelp": SITE + "/central/demo/",
        "image": SITE + "/assets/images/central/03_main_dashboard_en.webp",
        "screenshot": [SITE + IMG + n for n in ("03_main_dashboard_en.webp", "05_fleet_center_en.webp", "09_reports_en.webp", "08_problems_en.webp")],
        "isBasedOn": {"@id": SITE + "/#software"},
        "author": {"@id": SITE + "/hck-labs/#marcin-firmuga"},
        "publisher": {"@id": SITE + "/hck-labs/#organization"},
        "featureList": [
            "One hexagon per PC, each judged against its own normal and against identical PCs in the same room",
            "Fleet Center: every PC with its reason, an inventory tab and CSV export",
            "Problems that wait before opening and closing, with owners, snooze and one problem for a failed switch",
            "Dashboards, categories and six templates, with Duplicate, import and export",
            "Regular reviews, a 120-day map and a one-page management report",
            "Maintenance windows for holidays, repairs and exam days",
            "Roles: admin and viewer limited to rooms, logs of settings changes and sign-ins",
            "Server on 127.0.0.1 by default, the LAN only by choice with an access list",
            "Hardware data only: no screens, keystrokes, websites, names of your files or user names",
            "Version 1 is view only: no remote actions",
            "Licence check once a month, one line, only with the admin's consent",
        ],
        "offers": [
            {"@type": "Offer", "name": "Central FREE",
             "description": "Up to 10 devices, installed by the school or office itself." if en else "Do 10 urządzeń, instalowany samodzielnie przez szkołę albo biuro.",
             "seller": {"@id": SITE + "/hck-labs/#organization"}},
            {"@type": "Offer", "name": "Central licence with installation" if en else "Licencja Central z instalacją",
             "description": ("For more than 10 devices. Includes an on-site visit, installation and configuration by Marcin Firmuga, who builds Central." if en else
                             "Powyżej 10 urządzeń. Obejmuje wizytę na miejscu, instalację i konfigurację przez Marcina Firmugę, który buduje Centrala."),
             "seller": {"@id": SITE + "/hck-labs/#organization"}},
        ],
    }


FACTS = {
    "en": """<div class="ct-status"><span class="ct-badge ct-badge--sim">Status today</span><div>
    <p><b>Console:</b> a demo in your browser on 42 simulated PCs.</p>
    <p><b>Agent for real PCs:</b> written and covered by tests, not downloadable yet.</p>
    <p><b>Version 1:</b> after the pilot, no date yet.</p>
</div></div>""",
    "pl": """<div class="ct-status"><span class="ct-badge ct-badge--sim">Stan na dziś</span><div>
    <p><b>Konsola:</b> demo w przeglądarce na 42 symulowanych komputerach.</p>
    <p><b>Agent na prawdziwe komputery:</b> napisany i pokryty testami, jeszcze nie do pobrania.</p>
    <p><b>Wersja 1:</b> po pilotażu, bez daty.</p>
</div></div>""",
}


def big(lang: str) -> str:
    if lang == "en":
        return (f'<div class="ct-big"><a class="btn" href="{APP}?lang=en">Try the demo in your browser</a>'
                f'<small>A school with 42 simulated PCs. Nothing to install, nothing sent. <a href="{u("demo", "en")}">About the demo</a></small></div>')
    return (f'<div class="ct-big"><a class="btn" href="{APP}?lang=pl">Wypróbuj demo w przeglądarce</a>'
            f'<small>Szkoła z 42 symulowanymi komputerami. Nic do instalowania, nic nie jest wysyłane. <a href="{u("demo", "pl")}">O demie</a></small></div>')


PAGE = {
    "slug": "", "date": D, "type": "WebPage", "published": "2026-11-21", "software": software, "legend": True,
    "en": {
        "title": "PC Workman Central: Hardware Health of a Whole Computer Lab",
        "og_title": "PC Workman Central: the hardware health of a whole computer lab on one screen",
        "desc": "PC Workman Central shows the hardware health of a whole computer lab or office on one screen and says which PC needs attention and why. Try the demo.",
        "badge": "Preview &middot; The demo works &middot; Waiting for first tests on real PCs",
        "h1": "PC Workman Central: the hardware health of a whole lab on one screen",
        "tagline": "PC Workman Central shows the state of every PC in a computer lab or an office on one screen and says in plain words which one needs attention and why. On your own network, without a cloud account, and without watching people.",
        "applies": "the Central preview; the design for version 1",
        "summary": ("PC Workman Central shows the hardware health of every PC in a school computer lab or an office on one screen and says in plain words which one needs attention and why. "
                    "It works inside your own network without a cloud account, collects hardware data only and never screens, keystrokes, websites, names of your files or user names. "
                    "The only connection Central makes on its own outside your network is a licence check once a month, one line, and only with the admin's consent; e-mail alerts leave only if the admin turns them on, through the mail server the admin sets up (SMTP, Microsoft 365 or Google). "
                    "Central is a preview today: an interactive demo with 42 simulated PCs runs in your browser, and a pilot for one school lab and one office is open. "
                    "Version 1 comes in two editions: Central FREE for up to 10 devices, which you install yourself, and a paid licence that comes with a visit: Marcin Firmuga, who builds Central, comes on site, installs and configures it."),
        "toc": [("preview", "What the preview does today"), ("security", "Security in short"), ("history", "Almost two years of PC Workman behind it"),
                ("editions", "Two editions: FREE and with installation"), ("design", "The design for version 1"), ("who", "Who it is for"), ("not", "What it never collects"), ("how", "How it works"),
                ("plan", "The plan, step by step"), ("compare", "Central, Veyon, NetSupport School, NinjaOne"), ("faq", "Questions"), ("pilot", "Join the pilot")],
        "lead": f"""
{FACTS["en"]}
{shot("03_main_dashboard_en.webp", "The Main Dashboard of PC Workman Central: a honeycomb of 42 PCs coloured by hardware health, with what needs attention today and a map of sites", "The Main Dashboard of the preview. Every hexagon is one PC. Simulated data.", lazy=False)}
{big("en")}
""",
        "body": f"""

<h2 id="preview">What the preview does today</h2>
<p>Since 23 December 2026 Central runs, on simulated PCs. Nine parts worth a closer look, each with its own page and a link straight into the demo:</p>
{cards("en")}
<p><a href="{u("features", "en")}">All features, with the status of each &rarr;</a></p>

<h2 id="security">Security in short</h2>
<p>Fleet data stays in your network. The agents will listen on no port and only look. Central's own server listens on 127.0.0.1 unless you choose the LAN. One line a month may leave, with three fields, and only if the admin allows it; e-mail alerts leave only if the admin turns them on. Every claim comes with a way to check it yourself.</p>
{sec_links("en")}
<p><a href="{u("security", "en")}">Central security: the overview &rarr;</a></p>

<h2 id="history">Almost two years of PC Workman behind it</h2>
<p>Central is the fruit of almost two years of work on <a href="/index_en.html">PC Workman</a>, the free monitor for one PC: first line of code in June 2025, on GitHub since November 2025. One would not exist without the other: each PC's normal, the history, the plain-word explanations and the reports all started there. Central was announced on 21 November 2026, its rules were written the next day, the plan followed on 5 December, and the first working Central ran on 23 December 2026.</p>
<p><a href="{u("history", "en")}">The full history, with dates &rarr;</a></p>
{taught_cta("en")}

<h2 id="editions">Two editions: FREE and with installation</h2>
<p>Version 1 comes in two editions: Central FREE for up to 10 devices, which you install yourself, and a paid licence that comes with a visit: Marcin Firmuga, who builds Central, comes on site, installs and configures it.</p>
<ul>
<li><b>Central FREE:</b> up to 10 devices, for example one small lab or an office. You install it yourself, with the setup guides inside Central.</li>
<li><b>Paid licence:</b> for more devices. It comes with Marcin's visit: he installs Central on your admin PC, configures it, installs the agents and leaves it working.</li>
<li><b>When the plan is full:</b> the licence file names the edition and the number of devices. The next PC waits in the pairing queue with a calm message, PCs already paired keep working, and nothing collected is locked: a PC outside the plan keeps its history readable up to the moment it left, with CSV.</li>
</ul>
<p>Prices are not published yet. Both editions follow the same rules: hardware data only, everything in your network, version 1 only looks.</p>

<h2 id="design">The design for version 1</h2>
<div class="ct-design">The sections below are the design written on 21 and 22 November 2026, before the first line of Central, with the facts updated since. The demo shows how much of it already works; the <a href="/central/plan/">plan</a> has the scale, the licence and the decisions.</div>
{legacy("en")}
""",
        "faq": [
            ("Does it watch what pupils or employees do?", "No. Hardware state only: temperatures, load, drives, drivers, and programs as names with average use. Never screens, keystrokes, websites, file contents or names, or Windows user names. In school mode programs are shown as groups."),
            ("What does the admin PC need?", "Windows 10 or 11 (or Windows Server 2016 or newer). The preview runs with Python, tested on 3.14 with one package, cryptography, and opens in a Microsoft Edge app window; an installer is planned. History is one file kept for 31 days, about 200 MB for a school of 60 PCs. Agents report on TCP 8744 over a Domain or Private network; Active Directory is not needed. Memory requirements will be published after the pilot."),
            ("I have 120 PCs. What now?", "Write to me. The pilot is open to schools and offices of that size, and the price for more than 10 devices will be set after the pilot. The paid licence includes installation and configuration on site, done by me, Marcin Firmuga, who builds Central."),
            ("What licence does Central have?", "Central is source-available under the PolyForm Strict License 1.0.0: you can read the code, not reuse it. It is not open source. PC Workman for one PC stays free and open source under GPL-3.0."),
            ("Can I try PC Workman Central now?", "Yes, as a demo in your browser: a school with 42 simulated PCs and every page of the preview. Nothing to install and nothing is sent anywhere."),
            ("Is it compatible with GDPR in a school?", "It is built for it: hardware data only, on the school's own network, a visible agent, roles and logs, a retention period you choose, and a pack for the head and the data protection officer. The school stays the controller and decides on the legal basis."),
            ("Does it need the internet or a cloud account?", "Not for the data. Local network or your own secured network; the data does not leave the building. Central alone may check its licence once a month, one line, and only if the admin allows it."),
            ("Can it restart or fix PCs remotely?", "Not in version 1, on purpose. It shows and explains. Remote actions may come later, behind permissions and with a log."),
            ("How much will it cost?", "Up to 10 devices Central is free (Central FREE), and you install it yourself. For more devices there is a paid licence that comes with an on-site visit: Marcin Firmuga, who builds Central, comes, installs and configures it. Prices are not published yet, and pilot places are free."),
            ("Who installs PC Workman Central?", "Central FREE, up to 10 devices, you install yourself. With the paid licence the person who builds Central, Marcin Firmuga, comes on site, installs and configures it. The visit is by arrangement."),
            ("What happens with the 11th device on Central FREE?", "It waits in the pairing queue with a calm message about the paid licence. The 10 PCs already paired keep working, and nothing collected is locked."),
            ("When will it be available?", "The preview and its demo are here now. The next steps are the agent for real PCs and a pilot in one school lab or one small office. For the pilot, Marcin installs and configures Central on site, and schools or companies with more than 20 PCs are welcome to write."),
        ],
        "related": [(u("demo", "en"), "Try the demo in your browser"), (u("security", "en"), "Central security"), (u("history", "en"), "Where Central comes from"),
                    ("/central/plan/", "The plan: scale, licence, decisions"), ("/features/deepmonitor/", "DeepMonitor: the normal of one PC, learned per workload"),
                    ("/guides/monitor-school-office-pcs-without-spying/", "Monitoring school and office PCs without spying")],
    },
    "pl": {
        "title": "PC Workman Central: zdrowie sprzętu całej pracowni",
        "og_title": "PC Workman Central: zdrowie sprzętu całej pracowni na jednym ekranie",
        "desc": "PC Workman Central pokazuje zdrowie sprzętu całej pracowni albo biura na jednym ekranie i mówi, który komputer wymaga uwagi i dlaczego. Wypróbuj demo.",
        "badge": "Podgląd &middot; Demo działa &middot; Czeka na pierwsze testy na prawdziwych komputerach",
        "h1": "PC Workman Central: zdrowie sprzętu całej pracowni na jednym ekranie",
        "tagline": "PC Workman Central pokazuje stan każdego komputera w pracowni albo biurze na jednym ekranie i mówi ludzkim językiem, który wymaga uwagi i dlaczego. W Twojej sieci, bez konta w chmurze i bez patrzenia na ludzi.",
        "applies": "podgląd Centrala; projekt wersji 1",
        "summary": ("PC Workman Central pokazuje zdrowie sprzętu każdego komputera w szkolnej pracowni albo biurze na jednym ekranie i mówi ludzkim językiem, który wymaga uwagi i dlaczego. "
                    "Działa w Twojej sieci bez konta w chmurze, zbiera tylko dane sprzętu i nigdy ekranów, klawiszy, stron, nazw Twoich plików ani nazw użytkowników. "
                    "Jedyne połączenie, które Central sam wykonuje poza Twoją sieć, to sprawdzenie licencji raz w miesiącu, jedna linia, i tylko za zgodą admina; maile z alertami wychodzą tylko wtedy, gdy admin je włączy, przez serwer poczty, który sam ustawi (SMTP, Microsoft 365 albo Google). "
                    "Central jest dziś podglądem: interaktywne demo z 42 symulowanymi komputerami działa w Twojej przeglądarce, a pilotaż dla jednej pracowni szkolnej i jednego biura jest otwarty. "
                    "Wersja 1 będzie w dwóch edycjach: Central FREE do 10 urządzeń, który instalujesz sam, i płatna licencja z wizytą: Marcin Firmuga, który buduje Centrala, przyjeżdża na miejsce, instaluje go i konfiguruje."),
        "toc": [("preview", "Co podgląd potrafi dziś"), ("security", "Bezpieczeństwo w skrócie"), ("history", "Prawie dwa lata PC Workmana za nim"),
                ("editions", "Dwie edycje: FREE i z instalacją"), ("design", "Projekt wersji 1"), ("who", "Dla kogo"), ("not", "Czego nigdy nie zbiera"), ("how", "Jak to działa"),
                ("plan", "Plan krok po kroku"), ("compare", "Central, Veyon, NetSupport School, NinjaOne"), ("faq", "Pytania"), ("pilot", "Dołącz do pilotażu")],
        "lead": f"""
{FACTS["pl"]}
{shot("12_main_dashboard_pl.webp", "Przegląd PC Workman Central: plaster miodu 42 komputerów w kolorach zdrowia sprzętu, z tym, co wymaga uwagi dziś, i mapą placówek", "Przegląd w podglądzie. Każdy sześciokąt to jeden komputer. Dane symulowane.", lazy=False)}
{big("pl")}
""",
        "body": f"""

<h2 id="preview">Co podgląd potrafi dziś</h2>
<p>Od 23 grudnia 2026 Central działa, na symulowanych komputerach. Dziewięć części wartych bliższego spojrzenia, każda z własną stroną i linkiem prosto do dema:</p>
{cards("pl")}
<p><a href="{u("features", "pl")}">Wszystkie funkcje, ze statusem każdej &rarr;</a></p>

<h2 id="security">Bezpieczeństwo w skrócie</h2>
<p>Dane floty zostają w Twojej sieci. Agenci nie będą nasłuchiwać na żadnym porcie i będą tylko patrzeć. Serwer Centrala nasłuchuje na 127.0.0.1, dopóki nie wybierzesz sieci lokalnej. Na zewnątrz może wyjść jedna linia w miesiącu, z trzema polami, i tylko za zgodą admina; maile z alertami wychodzą tylko wtedy, gdy admin je włączy. Każde zdanie ma sposób, żeby sprawdzić je samemu.</p>
{sec_links("pl")}
<p><a href="{u("security", "pl")}">Bezpieczeństwo Centrala: przegląd &rarr;</a></p>

<h2 id="history">Prawie dwa lata PC Workmana za nim</h2>
<p>Central to owoc prawie dwóch lat pracy nad <a href="/">PC Workmanem</a>, darmowym monitorem dla jednego komputera: pierwsza linijka kodu w czerwcu 2025, na GitHubie od listopada 2025. Jedno nie istniałoby bez drugiego: norma każdego komputera, historia, wyjaśnienia ludzkim językiem i raporty zaczęły się właśnie tam. Central został zapowiedziany 21 listopada 2026, jego zasady spisano następnego dnia, plan przyszedł 5 grudnia, a pierwszy działający Central ruszył 23 grudnia 2026.</p>
<p><a href="{u("history", "pl")}">Pełna historia z datami &rarr;</a></p>
{taught_cta("pl")}

<h2 id="editions">Dwie edycje: FREE i z instalacją</h2>
<p>Wersja 1 będzie w dwóch edycjach: Central FREE do 10 urządzeń, który instalujesz sam, i płatna licencja z wizytą: Marcin Firmuga, który buduje Centrala, przyjeżdża na miejsce, instaluje go i konfiguruje.</p>
<ul>
<li><b>Central FREE:</b> do 10 urządzeń, na przykład jedna mała pracownia albo biuro. Instalujesz go sam, z przewodnikami konfiguracji wbudowanymi w Centrala.</li>
<li><b>Płatna licencja:</b> dla większej liczby urządzeń. Przychodzi z wizytą Marcina: instaluje Centrala na komputerze admina, konfiguruje go, instaluje agentów i zostawia go działającego.</li>
<li><b>Gdy plan jest pełny:</b> plik licencji podaje edycję i liczbę urządzeń. Następny komputer czeka w kolejce parowania ze spokojnym komunikatem, już sparowane działają dalej, a nic zebranego nie zostaje zablokowane: komputer poza planem zachowuje czytelną historię do chwili, w której z niego wypadł, z CSV.</li>
</ul>
<p>Ceny nie są jeszcze opublikowane. Obie edycje trzymają się tych samych zasad: tylko dane sprzętu, wszystko w Twojej sieci, wersja 1 tylko patrzy.</p>

<h2 id="design">Projekt wersji 1</h2>
<div class="ct-design">Sekcje poniżej to projekt spisany 21 i 22 listopada 2026, przed pierwszą linijką Centrala, z faktami uzupełnionymi od tamtej pory. Demo pokazuje, ile z niego już działa; <a href="/central/plan/index_pl.html">plan</a> ma skalę, licencję i decyzje.</div>
{legacy("pl")}
""",
        "faq": [
            ("Czy podgląda, co robią uczniowie albo pracownicy?", "Nie. Tylko stan sprzętu: temperatury, obciążenie, dyski, sterowniki oraz programy jako nazwy ze średnim zużyciem. Nigdy ekrany, klawiatura, strony WWW, treść i nazwy Twoich plików ani nazwy użytkowników Windows. W trybie szkolnym programy są pokazane w grupach."),
            ("Czego potrzebuje komputer admina?", "Windows 10 albo 11 (albo Windows Server 2016 lub nowszy). Podgląd działa z Pythonem, testowany na 3.14 z jednym pakietem, cryptography, i otwiera się w oknie aplikacji Microsoft Edge; instalator jest w planach. Historia to jeden plik trzymany 31 dni, około 200 MB dla szkoły z 60 komputerami. Agenci raportują na porcie TCP 8744 w sieci domenowej albo prywatnej; Active Directory nie jest potrzebne. Wymagania pamięci podam po pilotażu."),
            ("Mam 120 komputerów. Co teraz?", "Napisz do mnie. Pilotaż jest otwarty dla szkół i firm tej wielkości, a cenę powyżej 10 urządzeń ustalę po pilotażu. Płatna licencja obejmuje instalację i konfigurację na miejscu, które robię ja, Marcin Firmuga, twórca Centrala."),
            ("Jaką licencję ma Central?", "Kod Centrala jest do wglądu na licencji PolyForm Strict 1.0.0: można go czytać, nie można go używać ponownie. To nie jest open source. PC Workman dla jednego komputera zostaje darmowy i otwarty na licencji GPL-3.0."),
            ("Czy mogę wypróbować PC Workman Central już teraz?", "Tak, jako demo w przeglądarce: szkoła z 42 symulowanymi komputerami i każda strona podglądu. Nic do instalowania i nic nie jest wysyłane."),
            ("Czy to jest zgodne z RODO w szkole?", "Jest do tego zaprojektowane: tylko dane o sprzęcie, w sieci szkoły, widoczny agent, role i dzienniki, okres przechowywania do wyboru i pakiet dla dyrektora i inspektora ochrony danych. Szkoła pozostaje administratorem i decyduje o podstawie prawnej."),
            ("Czy potrzebny jest internet albo konto w chmurze?", "Nie do danych. Sieć lokalna albo Twoja zabezpieczona sieć; dane nie wychodzą z budynku. Tylko Central może sprawdzić licencję raz w miesiącu, jedną linią, i tylko jeśli admin się zgodzi."),
            ("Czy może zdalnie restartować albo naprawiać komputery?", "W wersji 1 celowo nie. Pokazuje i wyjaśnia. Zdalne akcje mogą przyjść później, za uprawnieniami i z dziennikiem."),
            ("Ile będzie kosztować?", "Do 10 urządzeń Central jest darmowy (Central FREE) i instalujesz go sam. Przy większej liczbie urządzeń jest płatna licencja z wizytą na miejscu: Marcin Firmuga, który buduje Centrala, przyjeżdża, instaluje go i konfiguruje. Ceny nie są jeszcze opublikowane, a miejsca w pilotażu są bezpłatne."),
            ("Kto instaluje PC Workman Central?", "Central FREE, do 10 urządzeń, instalujesz sam. Przy płatnej licencji na miejsce przyjeżdża ten, kto buduje Centrala, Marcin Firmuga, instaluje go i konfiguruje. Termin wizyty ustalamy wspólnie."),
            ("Co dzieje się z 11. urządzeniem w Central FREE?", "Czeka w kolejce parowania ze spokojnym komunikatem o płatnej licencji. 10 już sparowanych komputerów działa dalej, a nic zebranego nie zostaje zablokowane."),
            ("Kiedy będzie dostępny?", "Podgląd i jego demo są już dostępne. Następne kroki to agent dla prawdziwych komputerów i pilotaż w jednej pracowni szkolnej albo jednym małym biurze. Na pilotaż Marcin sam instaluje i konfiguruje Centrala na miejscu, a szkoły i firmy z ponad 20 komputerami mogą śmiało napisać."),
        ],
        "related": [(u("demo", "pl"), "Wypróbuj demo w przeglądarce"), (u("security", "pl"), "Bezpieczeństwo Centrala"), (u("history", "pl"), "Skąd się wziął Central"),
                    ("/central/plan/index_pl.html", "Plan: skala, licencja, decyzje"), ("/features/deepmonitor/index_pl.html", "DeepMonitor: norma jednego komputera dla każdego obciążenia"),
                    ("/guides/monitor-school-office-pcs-without-spying/index_pl.html", "Monitoring komputerów w szkole i biurze bez szpiegowania")],
    },
}

PAGES = [PAGE]
