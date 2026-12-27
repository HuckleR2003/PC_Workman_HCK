"""/central/demo/: the page about the demo (indexed). The demo itself is /central/demo/app/ (noindex),
built by scripts/build_central_demo.py from the public preview package."""

from .common import APP, DATE, DEMO_REPO, IMG, shot, u

D = DATE


def big(lang: str) -> str:
    if lang == "en":
        return (f'<div class="ct-big"><a class="btn" href="{APP}?lang=en">Start the demo</a>'
                "<small>About 15 MB on the first visit, then from your browser's cache. Made for a computer screen.</small></div>")
    return (f'<div class="ct-big"><a class="btn" href="{APP}?lang=pl">Uruchom demo</a>'
            "<small>Około 15 MB przy pierwszej wizycie, potem z pamięci przeglądarki. Zrobione na ekran komputera.</small></div>")


def routes(lang: str) -> str:
    rows_en = [("dashboard", "Main Dashboard", "the honeycomb of 42 PCs, what needs you today, the map"),
               ("fleet", "Fleet Center", "every PC with its reason, the inventory, CSV"),
               ("problems", "Problems", "take, snooze, comment, and the switch failure test"),
               ("dashboards", "Dashboards", "built-in ones and your own, categories in the sidebar"),
               ("templates", "Templates", "six layouts, Duplicate, import and export"),
               ("reports", "Reports", "reviews, the 120-day map, the management report"),
               ("rooms", "Rooms and seats", "the seat plan and maintenance windows"),
               ("network", "Network settings", "the access list, the firewall line, why a PC is missing"),
               ("account", "Your account", "users and roles, View as a teacher, the licence check consent"),
               ("support", "Contact HCK Labs", "the support window with diagnostics you see in full")]
    rows_pl = [("dashboard", "Przegląd", "plaster miodu 42 komputerów, co czeka dziś, mapa"),
               ("fleet", "Centrum floty", "każdy komputer z powodem, inwentarz, CSV"),
               ("problems", "Problemy", "weź, odłóż, skomentuj i test awarii przełącznika"),
               ("dashboards", "Dashboardy", "wbudowane i Twoje, kategorie w menu"),
               ("templates", "Szablony", "sześć układów, Duplikuj, import i eksport"),
               ("reports", "Raporty", "przeglądy, mapa 120 dni, raport dla dyrekcji"),
               ("rooms", "Sale i stanowiska", "plan stanowisk i okna serwisowe"),
               ("network", "Ustawienia sieciowe", "lista dostępu, linia zapory, dlaczego nie widać komputera"),
               ("account", "Twoje konto", "użytkownicy i role, Zobacz jako nauczyciel, zgoda na sprawdzanie licencji"),
               ("support", "Kontakt z HCK Labs", "okno wsparcia z diagnostyką widoczną w całości")]
    rows = rows_en if lang == "en" else rows_pl
    q = "?lang=en" if lang == "en" else "?lang=pl"
    return "<ul>" + "".join(f'<li><a href="{APP}{q}#/{r}"><b>{t}</b></a>: {d}</li>' for r, t, d in rows) + "</ul>"


def repo(lang: str) -> str:
    if DEMO_REPO:
        return (f' The code is public: <a href="{DEMO_REPO}" target="_blank" rel="noopener">the preview repository</a>.' if lang == "en"
                else f' Kod jest publiczny: <a href="{DEMO_REPO}" target="_blank" rel="noopener">repozytorium podglądu</a>.')
    return ""


PAGE = {
    "slug": "demo", "date": D, "type": "WebPage", "legend": True,
    "en": {
        "title": "PC Workman Central Demo: Try It in Your Browser",
        "crumb": "Demo",
        "desc": "Try PC Workman Central in your browser: a school with 42 simulated PCs, every page of the preview, nothing to install and nothing sent anywhere.",
        "badge": "Demo &middot; Simulated data",
        "h1": "Try PC Workman Central in your browser",
        "tagline": "A school with 42 simulated PCs, four more sites and every page of the preview. Click around, break things, change settings: it all stays in your browser tab.",
        "applies": "the Central preview, the same code as the public preview package",
        "summary": ("The PC Workman Central demo runs the real preview in your browser, on a simulated school with 42 PCs and four more sites. "
                    "It is the same Python code as the preview package, started with Pyodide, a version of Python made for web browsers, so nothing is installed and no server takes part. "
                    "Pyodide has no cryptography library, so for licence signatures and backups the demo uses a small stand-in written in pure Python; the installed preview uses the library. "
                    "The demo makes no network connections of its own, sends nothing anywhere and forgets everything when you close the tab. "
                    "The first visit loads about 15 MB, and the demo is made for a computer screen."),
        "toc": [("check", "What the demo does, and how to check it"), ("try", "What to try"), ("how", "How it works"),
                ("limits", "What the demo is not"), ("faq", "Questions")],
        "check": [
            ("No network connections of its own: no server, no analytics, no fonts from elsewhere.", "Open the browser's developer tools, tab Network, then start the demo: every file comes from pcworkman.dev, and once it runs, clicking around adds no requests."),
            ("The page forbids itself from talking to other sites.", "Its Content Security Policy allows connections only to its own address. You can read it in the page source: <code>connect-src 'self'</code>."),
            ("Nothing is sent: e-mails, support messages and licence checks are simulated.", "They land in the outbox inside the demo, marked as simulated, with a delivery status that never reaches a real mail server."),
            ("Nothing is kept: closing the tab starts a fresh school next time.", "Change something, close the tab, open the demo again: the change is gone. Your browser remembers only the language and whether help hints are shown."),
            ("The same code as the preview package.", "The Python code is in one file the demo downloads, <code>central_py.zip</code>; its contents match the files of the preview package." ),
        ],
        "body": f"""
{big("en")}
{shot("demo_dash_en.webp", "The PC Workman Central demo running in a browser: Dashboards with the fleet quality widgets, the honeycomb and the sidebar", "The demo on this site, running in the browser. Simulated data.", lazy=False)}

<h2 id="try">What to try</h2>
<p>Each link opens that page of the demo directly.</p>
{routes("en")}
<p>A good first minute: open <b>Problems</b>, take one with a comment, then go to <b>Tests and quality</b> and simulate a switch failure. The PCs of that room go grey and Central opens one problem for the room, not one per PC.</p>

<h2 id="how">How it works</h2>
<ul>
<li><b>The real program, not a video.</b> Central is a Python program with a web interface. On a real PC its small server runs on 127.0.0.1; here that server runs inside your browser tab instead.</li>
<li><b>Pyodide</b> is CPython compiled for the web (the version used here is in the <a href="{APP}NOTICE.txt">licence notice</a>). It starts in a background worker, loads the Central code and answers the interface's requests, with no network in between.</li>
<li><b>A simulated school:</b> 42 PCs in two labs (24 and 18 seats), two of them still waiting for pairing, with drives filling, warm PCs and a few problems, plus four more sites on the map. The numbers move as you watch.</li>
<li><b>Cached after the first visit.</b> About 13.5 MB is Python itself and 0.1 MB is Central. The rest of pcworkman.dev does not load any of it.</li>
</ul>
<p>Central's security on real PCs is described on the <a href="{u("security", "en")}">security pages</a>.{repo("en")}</p>

<h2 id="limits">What the demo is not</h2>
<ul>
<li>It does not read your computer: every PC in it is simulated, including "this PC".</li>
<li>It has no real agent, pairing, https or e-mail: their code for real PCs is written and tested, and the demo simulates them and says so on screen.</li>
<li>Time runs faster: in the demo one minute of a setting lasts one second, so you can see problems open and close.</li>
<li>It works on a computer, a tablet and a phone: below 1280 pixels the layout changes and nothing is cut (<a href="/central/features/narrow-layout/">narrow windows and phones</a>).</li>
</ul>
""",
        "faq": [
            ("Do I need to install anything to try PC Workman Central?", "No. The demo runs in a modern browser (Chrome, Edge, Firefox or Safari). The first visit downloads about 15 MB; later visits use the browser's cache."),
            ("Does the demo send data anywhere?", "No. It makes no network connections of its own, its page forbids connections to other sites, and e-mails, support messages and licence checks inside it are simulated."),
            ("Is the demo the real program?", "Yes, the same Python code as the preview package, running in your browser with Pyodide. Only the PCs are simulated."),
            ("What comes after the demo?", "The demo school has 42 PCs. Central FREE covers up to 10 devices and you install it yourself; the paid licence comes with an on-site visit, installation and configuration by Marcin Firmuga, who builds Central."),
            ("Why do my changes disappear?", "The demo keeps everything in memory and forgets it when you close the tab, so every visitor starts with the same school. Only the language and the help hints setting are remembered."),
        ],
        "related": [(u("", "en"), "PC Workman Central: overview"), (u("features", "en"), "All features, one by one"),
                    (u("security", "en"), "Central security")],
    },
    "pl": {
        "title": "Demo PC Workman Central: wypróbuj w przeglądarce",
        "crumb": "Demo",
        "desc": "Wypróbuj PC Workman Central w przeglądarce: szkoła z 42 symulowanymi komputerami, każda strona podglądu, nic do instalowania i nic nie jest wysyłane.",
        "badge": "Demo &middot; Dane symulowane",
        "h1": "Wypróbuj PC Workman Central w przeglądarce",
        "tagline": "Szkoła z 42 symulowanymi komputerami, cztery kolejne placówki i każda strona podglądu. Klikaj, psuj, zmieniaj ustawienia: wszystko zostaje w karcie przeglądarki.",
        "applies": "podgląd Centrala, ten sam kod co w publicznej paczce podglądu",
        "summary": ("Demo PC Workman Central uruchamia prawdziwy podgląd w Twojej przeglądarce, na symulowanej szkole z 42 komputerami i czterema kolejnymi placówkami. "
                    "To ten sam kod w Pythonie co w paczce podglądu, uruchomiony przez Pyodide, czyli wersję Pythona dla przeglądarek, więc nic się nie instaluje i żaden serwer nie bierze w tym udziału. "
                    "Pyodide nie ma biblioteki cryptography, więc do podpisów licencji i kopii zapasowych demo używa małego zastępstwa napisanego w czystym Pythonie; zainstalowana paczka podglądu używa biblioteki. "
                    "Demo nie nawiązuje własnych połączeń sieciowych, niczego nie wysyła i zapomina wszystko po zamknięciu karty. "
                    "Pierwsza wizyta pobiera około 15 MB, a demo jest zrobione na ekran komputera."),
        "toc": [("check", "Co robi demo i jak to sprawdzić"), ("try", "Co wypróbować"), ("how", "Jak to działa"),
                ("limits", "Czym demo nie jest"), ("faq", "Pytania")],
        "check": [
            ("Żadnych własnych połączeń sieciowych: bez serwera, bez analityki, bez czcionek z innych stron.", "Otwórz narzędzia deweloperskie przeglądarki, zakładkę Sieć, i uruchom demo: każdy plik pochodzi z pcworkman.dev, a po starcie klikanie nie dodaje żadnych zapytań."),
            ("Strona sama zabrania sobie rozmowy z innymi stronami.", "Jej Content Security Policy pozwala łączyć się tylko z własnym adresem. Widać to w źródle strony: <code>connect-src 'self'</code>."),
            ("Nic nie jest wysyłane: e-maile, wiadomości do wsparcia i sprawdzenia licencji są symulowane.", "Trafiają do skrzynki nadawczej w demie, oznaczone jako symulacja, ze stanem doręczenia, który nigdy nie dociera do prawdziwego serwera poczty."),
            ("Nic nie jest zachowywane: zamknięcie karty to następnym razem świeża szkoła.", "Zmień coś, zamknij kartę, otwórz demo znowu: zmiany nie ma. Przeglądarka pamięta tylko język i to, czy pokazywać podpowiedzi."),
            ("Ten sam kod co w paczce podglądu.", "Kod w Pythonie jest w jednym pliku, który pobiera demo, <code>central_py.zip</code>; jego zawartość zgadza się z plikami paczki podglądu."),
        ],
        "body": f"""
{big("pl")}
{shot("demo_dash_pl.webp", "Demo PC Workman Central w przeglądarce: Dashboardy z widgetami jakości floty, plaster miodu i menu boczne", "Demo na tej stronie, działające w przeglądarce. Dane symulowane.", lazy=False)}

<h2 id="try">Co wypróbować</h2>
<p>Każdy link otwiera od razu tę stronę dema.</p>
{routes("pl")}
<p>Dobra pierwsza minuta: otwórz <b>Problemy</b>, weź jeden z komentarzem, potem przejdź do <b>Testów i jakości</b> i zasymuluj awarię przełącznika. Komputery tej sali robią się szare, a Central otwiera jeden problem sali, nie po jednym na komputer.</p>

<h2 id="how">Jak to działa</h2>
<ul>
<li><b>Prawdziwy program, nie film.</b> Central to program w Pythonie z interfejsem w przeglądarce. Na prawdziwym komputerze jego mały serwer działa na 127.0.0.1; tutaj ten serwer działa w karcie Twojej przeglądarki.</li>
<li><b>Pyodide</b> to CPython skompilowany dla przeglądarek (wersja jest w <a href="{APP}NOTICE.txt">informacji o licencjach</a>). Startuje w tle, wczytuje kod Centrala i odpowiada na zapytania interfejsu, bez sieci po drodze.</li>
<li><b>Symulowana szkoła:</b> 42 komputery w dwóch pracowniach (24 i 18 stanowisk), w tym dwa czekające na parowanie, z zapełniającymi się dyskami, ciepłymi komputerami i kilkoma problemami, plus cztery kolejne placówki na mapie. Liczby zmieniają się na Twoich oczach.</li>
<li><b>Po pierwszej wizycie z pamięci przeglądarki.</b> Około 13,5 MB to sam Python, a 0,1 MB to Central. Reszta pcworkman.dev niczego z tego nie wczytuje.</li>
</ul>
<p>Bezpieczeństwo Centrala na prawdziwych komputerach opisują <a href="{u("security", "pl")}">strony o bezpieczeństwie</a>.{repo("pl")}</p>

<h2 id="limits">Czym demo nie jest</h2>
<ul>
<li>Nie czyta Twojego komputera: każdy komputer w nim jest symulowany, także „ten komputer”.</li>
<li>Nie ma prawdziwego agenta, parowania, https ani poczty: ich kod dla prawdziwych komputerów jest napisany i przetestowany, a demo je symuluje i mówi to na ekranie.</li>
<li>Czas płynie szybciej: w demie minuta ustawienia trwa sekundę, więc widać, jak problemy się otwierają i zamykają.</li>
<li>Działa na komputerze, tablecie i telefonie: poniżej 1280 pikseli układ się zmienia i nic nie jest ucięte (<a href="/central/features/narrow-layout/index_pl.html">wąskie okna i telefony</a>).</li>
</ul>
""",
        "faq": [
            ("Czy muszę coś instalować, żeby wypróbować PC Workman Central?", "Nie. Demo działa w nowoczesnej przeglądarce (Chrome, Edge, Firefox albo Safari). Pierwsza wizyta pobiera około 15 MB, kolejne korzystają z pamięci przeglądarki."),
            ("Czy demo gdzieś wysyła dane?", "Nie. Nie nawiązuje własnych połączeń sieciowych, jego strona zabrania połączeń z innymi stronami, a e-maile, wiadomości do wsparcia i sprawdzenia licencji są w nim symulowane."),
            ("Czy demo to prawdziwy program?", "Tak, ten sam kod w Pythonie co w paczce podglądu, uruchomiony w Twojej przeglądarce przez Pyodide. Symulowane są tylko komputery."),
            ("Co po demie?", "Szkoła w demie ma 42 komputery. Central FREE obejmuje do 10 urządzeń i instalujesz go sam; płatna licencja przychodzi z wizytą na miejscu, instalacją i konfiguracją przez Marcina Firmugę, który buduje Centrala."),
            ("Dlaczego moje zmiany znikają?", "Demo trzyma wszystko w pamięci i zapomina po zamknięciu karty, więc każdy odwiedzający zaczyna z tą samą szkołą. Zapamiętany jest tylko język i ustawienie podpowiedzi."),
        ],
        "related": [(u("", "pl"), "PC Workman Central: przegląd"), (u("features", "pl"), "Wszystkie funkcje, jedna po drugiej"),
                    (u("security", "pl"), "Bezpieczeństwo Centrala")],
    },
}

PAGES = [PAGE]
