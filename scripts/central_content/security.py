"""Security of PC Workman Central: the overview and five topic pages, English and Polish.

Every claim is either true in the demo (label "works in the demo"), decided and written down with a date
(label "decided"), written and tested for real PCs but simulated in the demo (label "written and tested"),
or planned (label "planned"). Sources: the demo package (pcw_central: server.py,
licence_check.py, config.py, accounts.py), /central/plan/, issues #108 to #113, SECURITY.md."""

from .common import DATE, IMG, shot, st, try_demo, u

D = DATE


def sec_links(lang: str, skip: str = "") -> str:
    items = [
        ("security/licence-check", ("The licence check", "Sprawdzenie licencji"),
         ("The licence check: once a month, one line, only with the admin's consent.", "Sprawdzenie licencji: raz w miesiącu, jedna linia, tylko za zgodą admina.")),
        ("security/agent", ("PC Workman on 100 PCs", "PC Workman na 100 komputerach"),
         ("The agent: no window, no open port, version 1 only looks.", "Agent: bez okna, bez otwartego portu, wersja 1 tylko patrzy.")),
        ("security/network", ("Network and firewall", "Sieć i zapora"),
         ("127.0.0.1 by default, the LAN only after pairing, one firewall rule.", "Domyślnie 127.0.0.1, sieć lokalna dopiero po parowaniu, jedna reguła zapory.")),
        ("security/data", ("Data, GDPR and the DPO", "Dane, RODO i IOD"),
         ("What is kept, for how long, who sees it, and the pack for the data protection officer.", "Co jest przechowywane, jak długo, kto to widzi i pakiet dla inspektora ochrony danych.")),
        ("security/report", ("Report a vulnerability", "Zgłoś podatność"),
         ("Where to write, what happens next, and how fast.", "Gdzie pisać, co dzieje się dalej i jak szybko.")),
    ]
    i = 0 if lang == "en" else 1
    return '<div class="ct-sec">' + "".join(
        f'<a href="{u(s, lang)}"><b>{t[i]}</b><span>{d[i]}</span></a>' for s, t, d in items if s != skip) + "</div>"


LINE_EN = """<div class="ct-line"><span class="c"># the whole line, once every 30 days, only if the admin allowed it</span>
{<span class="k">"licence"</span>:<span class="v">"L-3F9A21C07E"</span>,<span class="k">"pcs_in_plan"</span>:<span class="v">40</span>,<span class="k">"version"</span>:<span class="v">"1.0.0"</span>}</div>"""
LINE_PL = LINE_EN.replace("# the whole line, once every 30 days, only if the admin allowed it",
                          "# cała linia, raz na 30 dni, tylko jeśli admin się zgodził")

FLOW = {
    "en": """<div class="ct-flow" role="img" aria-label="Agents on the PCs send hardware readings to Central inside your network. Central alone may send one licence line a month, with consent.">
  <div class="box"><b>Agents on the PCs</b>PC Workman without a window. Reads the hardware, keeps its own history. Listens on no port.</div>
  <div class="arr"><i>&rarr;</i>readings<br>inside your network</div>
  <div class="box net"><b>Central on the admin PC</b>The room view, problems, reports, the access log. All data stays here.</div>
  <div class="arr"><i>&rarr;</i>1 line a month<br>only with consent</div>
  <div class="box out"><b>HCK Labs licence server</b>Receives the licence identifier, the number of PCs in the plan and the Central version. Nothing else.</div>
</div>""",
    "pl": """<div class="ct-flow" role="img" aria-label="Agenci na komputerach wysyłają odczyty sprzętu do Centrala w Twojej sieci. Tylko Central może wysłać jedną linię licencji w miesiącu, za zgodą.">
  <div class="box"><b>Agenci na komputerach</b>PC Workman bez okna. Czyta sprzęt, trzyma własną historię. Nie nasłuchuje na żadnym porcie.</div>
  <div class="arr"><i>&rarr;</i>odczyty<br>w Twojej sieci</div>
  <div class="box net"><b>Central na komputerze admina</b>Widok sali, problemy, raporty, dziennik dostępu. Wszystkie dane zostają tutaj.</div>
  <div class="arr"><i>&rarr;</i>1 linia w miesiącu<br>tylko za zgodą</div>
  <div class="box out"><b>Serwer licencji HCK Labs</b>Dostaje identyfikator licencji, liczbę komputerów w planie i wersję Centrala. Nic więcej.</div>
</div>""",
}


# ── /central/security/ ──────────────────────────────────────────────────────

HUB = {
    "slug": "security", "date": D, "type": "TechArticle", "legend": True,
    "en": {
        "title": "PC Workman Central Security: What Leaves Your Network",
        "crumb": "Security",
        "desc": "How PC Workman Central keeps a school or office safe: one optional licence line a month, agents with no open port, view only, hardware data only.",
        "badge": "Security &middot; Preview",
        "h1": "PC Workman Central security: what it does, and how to check it yourself",
        "tagline": "A program on forty computers of a school or a company is trusted with the whole building. This page says exactly what Central sends, keeps and touches, and how you can verify each claim without trusting us.",
        "applies": "the Central preview (the demo) and the decisions for version 1",
        "summary": ("PC Workman Central keeps all fleet data inside your own network: the agents on the PCs report only to Central on the admin's computer, and nothing collected from them is ever sent outside. "
                    "The only connection Central makes to the internet on its own is a licence check once a month, a single line with three fields, and only with the admin's consent. E-mail alerts leave only if the admin turns them on, through the mail server the admin sets up (SMTP, Microsoft 365 or Google). "
                    "The agents listen on no network port and version 1 only looks: it cannot restart, change or install anything on a PC. "
                    "Central collects hardware readings only, never screens, keystrokes, websites, names of your files or Windows user names."),
        "toc": [("check", "What we do, and how to check it"), ("flow", "Where data goes"), ("topics", "The five topics in detail"),
                ("rules", "The rules, with their status"), ("honest", "What is not built yet"), ("who", "Who stands behind it"), ("faq", "Questions")],
        "check": [
            ("Fleet data stays in your network. Agents report only to your Central.", "In the demo, open <b>Network settings</b>: it says where data goes. In the product, watch the agent PC with Wireshark or <code>Get-NetTCPConnection</code>: the only peer is your Central's address."),
            ("One licence line a month, only with consent. You see the exact line first.", "In the demo: <b>Your account</b> &gt; Licence check shows the line, field by field, before you decide. The <a href=\"" + u("security/licence-check", "en") + "\">licence page</a> lists the three fields."),
            ("Agents listen on no port. Nothing can connect to a PC in the fleet.", "On an agent PC run <code>Get-NetTCPConnection -State Listen</code> before and after installing: no new listening port. Decided on 22 Nov 2026, issue #109."),
            ("Version 1 only looks: no remote restart, kill, install or script.", "The demo has no such button anywhere. The <a href=\"/central/plan/\">plan</a> and issue #109 say so in writing; remote actions are not planned for version 1."),
            ("Central's own server listens on 127.0.0.1 unless you choose the LAN.", "With the preview package running on a PC: <code>netstat -ano | findstr LISTEN</code> shows Central on 127.0.0.1 only. Its tests check the bind, the allowed host names and that the code has no network client."),
            ("Hardware only: no screens, keystrokes, websites, names of your files, user names.", "The <a href=\"" + u("security/data", "en") + "\">data page</a> has the full list of fields. The CSV export in the demo shows every field Central keeps about a PC."),
        ],
        "body": f"""
<h2 id="flow">Where data goes</h2>
<p>Three places, two arrows. Everything the agents read stays on the left and in the middle: inside the network you choose, the room's LAN or your own secured network between sites. The arrow to the right is optional and carries one line a month.</p>
{FLOW["en"]}
<p class="ct-note">The agent and the other parts that talk to real PCs are written and tested, waiting for first tests on real PCs in classrooms; what you can open today is Central itself, as a demo on simulated data.</p>

<h2 id="topics">The five topics in detail</h2>
<p>Each topic has its own page with a short summary, a table of checks and the full explanation.</p>
{sec_links("en")}

<h2 id="rules">The rules, with their status</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Rule</th><th>Status</th><th>Written down</th></tr></thead>
<tbody>
<tr><td>Hardware only: never screens, keystrokes, websites, names of your files or Windows user names</td><td>{st("now", "en")}</td><td>22 Nov 2026, <a href="/central/#not">overview</a></td></tr>
<tr><td>Version 1 only looks: no remote actions</td><td>{st("now", "en")}</td><td>22 Nov 2026, <a href="/central/#not">overview</a>; issue #109 since 5 Dec 2026</td></tr>
<tr><td>Agents connect to Central and listen on no port</td><td>{st("now", "en")} {st("written", "en")}</td><td>22 Nov 2026, <a href="/central/#not">overview</a>; issue #109 since 5 Dec 2026; the agent is written and tested</td></tr>
<tr><td>Agents never connect outside the network</td><td>{st("now", "en")}</td><td>5 Dec 2026, <a href="/central/plan/#licence">plan</a></td></tr>
<tr><td>The licence check: once a month, one line, only with the admin's consent</td><td>{st("now", "en")} {st("demo", "en")}</td><td>24 Dec 2026; the consent screen is in the demo</td></tr>
<tr><td>Central's server on 127.0.0.1 by default; allowed host names only; no network client in the Preview package</td><td>{st("demo", "en")}</td><td>the demo and its tests</td></tr>
<tr><td>Pairing with a one-time code, an encrypted connection (mutual TLS)</td><td>{st("demo", "en")} {st("written", "en")}</td><td>the pairing queue is in the demo; the encrypted connection is written and tested (<a href="/central/features/pairing/">pairing</a>)</td></tr>
<tr><td>https with Central's own certificate on the LAN</td><td>{st("written", "en")}</td><td><a href="/central/features/https/">https</a></td></tr>
<tr><td>A signed installer (MSI) with parameters for Group Policy or Intune</td><td>{st("written", "en")}</td><td>the scripts are written; the package is built and signed at the first release of the agent</td></tr>
<tr><td>Roles: admin and viewer limited to rooms, a log of settings changes and sign-ins</td><td>{st("demo", "en")}</td><td>the demo: Your account</td></tr>
<tr><td>Screenshots, keystrokes, browsing history, hidden mode</td><td>{st("never", "en")}</td><td>22 Nov 2026</td></tr>
</tbody></table></div>

<h2 id="honest">What is not built yet</h2>
<p>Central is a preview. The demo runs on simulated PCs, so the parts that talk to real PCs are shown simulated: the agent, the encrypted pairing, the https certificate, Windows Hello and the scheduled backup. Their code is written and covered by tests, so they carry the label {st("written", "en")} on these pages, and each will get a "how to check it" line after the first tests on real PCs in classrooms. The signed installer is built at the first release of the agent. The real licence server is not live yet: the licence check in the demo is simulated and sends nothing, and a school that does not allow the check can activate with a signed licence file instead.</p>

<h2 id="who">Who stands behind it</h2>
<p>Central is built by Marcin Firmuga (HCK Labs, Poland), the author of <a href="/index_en.html">PC Workman</a>, identifiable by full name and <a href="https://orcid.org/0009-0005-4138-587X" rel="noopener" target="_blank">ORCID iD 0009-0005-4138-587X</a>. PC Workman releases are signed with Sigstore and recorded in a public log, scanned on VirusTotal and analysed by CodeQL every week and on every pull request; the details are on the <a href="/trust/">trust page</a> and in the <a href="/SECURITY_report.html">security centre</a>. Central inherits the same practice. There are no certifications such as SOC 2 or ISO 27001, and we do not claim any: what we offer instead is a design you can verify yourself. Whether HCK Labs is active and how fast it answers is on the <a href="/hck-labs/status/">status report</a>, computed from public GitHub data, with signed reports anyone can check.</p>
""",
        "faq": [
            ("Does PC Workman Central send our data to the cloud?", "No. Fleet data stays in your network: agents report only to Central on the admin's PC. The only connection Central makes outside on its own is a licence check once a month, one line with the licence identifier, the number of PCs in the plan and the Central version, and only if the admin allows it. E-mail alerts leave only if the admin turns them on, through the mail server the admin sets up (SMTP, Microsoft 365 or Google)."),
            ("Can Central restart or change a PC remotely?", "No. Version 1 only looks. There is no remote restart, process kill, install or script, so a mistake on the admin PC cannot reach forty computers."),
            ("Can anything connect to the computers in the fleet?", "No. The agent opens the connection to Central; it listens on no network port, so there is nothing on the PCs to connect to. The rule is decided, and the agent is written and tested."),
            ("Is PC Workman Central certified (SOC 2, ISO 27001)?", "No, and we do not claim it. Central is built by one identifiable author. Instead of a certificate, every rule on this page comes with a way to check it yourself."),
            ("What does not work yet?", "The parts that talk to real PCs (the agent, the encrypted pairing, the https certificate) are written and tested and wait for first tests on real PCs in classrooms; the signed installer comes with the first release of the agent, and the real licence server is not live yet. The demo shows Central itself on simulated PCs."),
        ],
        "related": [("/central/", "PC Workman Central: overview"), ("/central/demo/", "Try the demo in your browser"),
                    ("/guides/monitor-school-office-pcs-without-spying/", "Monitoring school and office PCs without spying"),
                    ("/trust/", "Trust and transparency: how PC Workman is signed and checked")],
    },
    "pl": {
        "title": "Bezpieczeństwo PC Workman Central: co wychodzi z sieci",
        "crumb": "Bezpieczeństwo",
        "desc": "Jak PC Workman Central chroni szkołę albo firmę: jedna linia licencji w miesiącu za zgodą, agenci bez otwartego portu, tylko podgląd, tylko dane sprzętu.",
        "badge": "Bezpieczeństwo &middot; Podgląd",
        "h1": "Bezpieczeństwo PC Workman Central: co robi i jak to sprawdzić samemu",
        "tagline": "Program na czterdziestu komputerach szkoły albo firmy dostaje zaufanie do całego budynku. Ta strona mówi dokładnie, co Central wysyła, przechowuje i czego dotyka, oraz jak sprawdzić każde zdanie bez wierzenia nam na słowo.",
        "applies": "podgląd Centrala (demo) i decyzje dla wersji 1",
        "summary": ("PC Workman Central trzyma wszystkie dane floty w Twojej sieci: agenci na komputerach raportują tylko do Centrala na komputerze admina i nic, co od nich zebrano, nie jest wysyłane na zewnątrz. "
                    "Jedyne połączenie z internetem, które Central wykonuje sam, to sprawdzenie licencji raz w miesiącu, jedna linia z trzema polami, i tylko za zgodą admina. Maile z alertami wychodzą tylko wtedy, gdy admin je włączy, przez serwer poczty, który sam ustawi (SMTP, Microsoft 365 albo Google). "
                    "Agenci nie nasłuchują na żadnym porcie sieciowym, a wersja 1 tylko patrzy: nie może zrestartować, zmienić ani zainstalować niczego na komputerze. "
                    "Central zbiera wyłącznie odczyty sprzętu, nigdy ekrany, naciśnięcia klawiszy, strony internetowe, nazwy Twoich plików ani nazwy użytkowników Windows."),
        "toc": [("check", "Co robimy i jak to sprawdzić"), ("flow", "Dokąd płyną dane"), ("topics", "Pięć tematów w szczegółach"),
                ("rules", "Zasady i ich stan"), ("honest", "Czego jeszcze nie ma"), ("who", "Kto za tym stoi"), ("faq", "Pytania")],
        "check": [
            ("Dane floty zostają w Twojej sieci. Agenci raportują tylko do Twojego Centrala.", "W demie otwórz <b>Ustawienia sieciowe</b>: tam jest napisane, dokąd płyną dane. W produkcie podejrzyj komputer z agentem w Wiresharku albo poleceniem <code>Get-NetTCPConnection</code>: jedynym rozmówcą jest adres Twojego Centrala."),
            ("Jedna linia licencji w miesiącu, tylko za zgodą. Najpierw widzisz dokładną linię.", "W demie: <b>Twoje konto</b> &gt; Sprawdzanie licencji pokazuje linię pole po polu, zanim zdecydujesz. <a href=\"" + u("security/licence-check", "pl") + "\">Strona o licencji</a> wypisuje trzy pola."),
            ("Agenci nie nasłuchują na żadnym porcie. Nic nie połączy się z komputerem floty.", "Na komputerze z agentem uruchom <code>Get-NetTCPConnection -State Listen</code> przed instalacją i po niej: nie ma nowego portu nasłuchu. Postanowione 22.11.2026, issue #109."),
            ("Wersja 1 tylko patrzy: bez zdalnego restartu, zabijania procesów, instalacji i skryptów.", "W demie nie ma takiego przycisku nigdzie. <a href=\"/central/plan/index_pl.html\">Plan</a> i issue #109 mówią to na piśmie; zdalne akcje nie są planowane w wersji 1."),
            ("Serwer Centrala nasłuchuje na 127.0.0.1, dopóki nie wybierzesz sieci lokalnej.", "Przy paczce podglądu uruchomionej na komputerze: <code>netstat -ano | findstr LISTEN</code> pokazuje Central tylko na 127.0.0.1. Testy sprawdzają adres, dozwolone nazwy hosta i to, że w kodzie nie ma klienta sieci."),
            ("Tylko sprzęt: bez ekranów, klawiszy, stron, nazw Twoich plików i nazw użytkowników.", "<a href=\"" + u("security/data", "pl") + "\">Strona o danych</a> ma pełną listę pól. Eksport CSV w demie pokazuje każde pole, które Central trzyma o komputerze."),
        ],
        "body": f"""
<h2 id="flow">Dokąd płyną dane</h2>
<p>Trzy miejsca, dwie strzałki. Wszystko, co czytają agenci, zostaje po lewej i w środku: w sieci, którą wybierasz, czyli w sieci lokalnej sali albo we własnej zabezpieczonej sieci między placówkami. Strzałka w prawo jest opcjonalna i niesie jedną linię w miesiącu.</p>
{FLOW["pl"]}
<p class="ct-note">Agent i pozostałe części, które rozmawiają z prawdziwymi komputerami, są napisane i przetestowane, czekają na pierwsze testy na prawdziwych komputerach w salach; dziś możesz otworzyć sam Central, jako demo na danych symulowanych.</p>

<h2 id="topics">Pięć tematów w szczegółach</h2>
<p>Każdy temat ma własną stronę ze streszczeniem, tabelą sprawdzeń i pełnym wyjaśnieniem.</p>
{sec_links("pl")}

<h2 id="rules">Zasady i ich stan</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Zasada</th><th>Stan</th><th>Zapisane</th></tr></thead>
<tbody>
<tr><td>Tylko sprzęt: nigdy ekrany, klawisze, strony, nazwy Twoich plików ani nazwy użytkowników Windows</td><td>{st("now", "pl")}</td><td>22.11.2026, <a href="/central/index_pl.html#not">przegląd</a></td></tr>
<tr><td>Wersja 1 tylko patrzy: żadnych zdalnych akcji</td><td>{st("now", "pl")}</td><td>22.11.2026, <a href="/central/index_pl.html#not">przegląd</a>; issue #109 od 05.12.2026</td></tr>
<tr><td>Agenci łączą się z Centralem i nie nasłuchują na żadnym porcie</td><td>{st("now", "pl")} {st("written", "pl")}</td><td>22.11.2026, <a href="/central/index_pl.html#not">przegląd</a>; issue #109 od 05.12.2026; agent jest napisany i przetestowany</td></tr>
<tr><td>Agenci nigdy nie łączą się poza sieć</td><td>{st("now", "pl")}</td><td>05.12.2026, <a href="/central/plan/index_pl.html#licence">plan</a></td></tr>
<tr><td>Sprawdzenie licencji: raz w miesiącu, jedna linia, tylko za zgodą admina</td><td>{st("now", "pl")} {st("demo", "pl")}</td><td>24.12.2026; ekran zgody jest w demie</td></tr>
<tr><td>Serwer Centrala domyślnie na 127.0.0.1; tylko dozwolone nazwy hosta; brak klienta sieci w paczce Preview</td><td>{st("demo", "pl")}</td><td>demo i jego testy</td></tr>
<tr><td>Parowanie jednorazowym kodem, szyfrowane połączenie (wzajemny TLS)</td><td>{st("demo", "pl")} {st("written", "pl")}</td><td>kolejka parowania jest w demie; szyfrowane połączenie jest napisane i przetestowane (<a href="/central/features/pairing/index_pl.html">parowanie</a>)</td></tr>
<tr><td>https z własnym certyfikatem Centrala w sieci lokalnej</td><td>{st("written", "pl")}</td><td><a href="/central/features/https/index_pl.html">https</a></td></tr>
<tr><td>Podpisany instalator (MSI) z parametrami dla zasad grupy albo Intune</td><td>{st("written", "pl")}</td><td>skrypty są napisane; paczka jest budowana i podpisywana przy pierwszym wydaniu agenta</td></tr>
<tr><td>Role: admin i podgląd ograniczony do sal, dziennik zmian ustawień i logowań</td><td>{st("demo", "pl")}</td><td>demo: Twoje konto</td></tr>
<tr><td>Zrzuty ekranu, klawisze, historia przeglądania, tryb ukryty</td><td>{st("never", "pl")}</td><td>22.11.2026</td></tr>
</tbody></table></div>

<h2 id="honest">Czego jeszcze nie ma</h2>
<p>Central to podgląd. Demo działa na symulowanych komputerach, więc części, które rozmawiają z prawdziwymi komputerami, są pokazane jako symulowane: agent, szyfrowane parowanie, certyfikat https, Windows Hello i kopia według harmonogramu. Ich kod jest napisany i pokryty testami, więc mają na tych stronach oznaczenie {st("written", "pl")}, a każda dostanie linijkę „jak to sprawdzić” po pierwszych testach na prawdziwych komputerach w salach. Podpisany instalator powstaje przy pierwszym wydaniu agenta. Prawdziwy serwer licencji jeszcze nie działa: sprawdzenie licencji w demie jest symulowane i nic nie wysyła, a szkoła, która nie zgodzi się na sprawdzenie, może aktywować licencję podpisanym plikiem.</p>

<h2 id="who">Kto za tym stoi</h2>
<p>Centrala tworzy Marcin Firmuga (HCK Labs, Polska), autor <a href="/">PC Workmana</a>, rozpoznawalny po imieniu i nazwisku oraz <a href="https://orcid.org/0009-0005-4138-587X" rel="noopener" target="_blank">ORCID iD 0009-0005-4138-587X</a>. Wydania PC Workmana są podpisywane Sigstore i zapisywane w publicznym rejestrze, skanowane w VirusTotal i analizowane przez CodeQL co tydzień oraz przy każdym pull requeście; szczegóły są na <a href="/trust/index_pl.html">stronie zaufania</a> i w <a href="/SECURITY_report_pl.html">centrum bezpieczeństwa</a>. Central dziedziczy te same praktyki. Nie ma certyfikatów takich jak SOC 2 czy ISO 27001 i nie twierdzimy, że są: w zamian dajemy projekt, który możesz sprawdzić sam. Czy HCK Labs działa i jak szybko odpowiada, pokazuje <a href="/hck-labs/status/index_pl.html">raport działania</a>, liczony z publicznych danych GitHuba, z podpisanymi raportami, które każdy może sprawdzić.</p>
""",
        "faq": [
            ("Czy PC Workman Central wysyła nasze dane do chmury?", "Nie. Dane floty zostają w Twojej sieci: agenci raportują tylko do Centrala na komputerze admina. Jedyne połączenie, które Central sam wykonuje na zewnątrz, to sprawdzenie licencji raz w miesiącu, jedna linia z identyfikatorem licencji, liczbą komputerów w planie i wersją Centrala, i tylko jeśli admin się zgodzi. Maile z alertami wychodzą tylko wtedy, gdy admin je włączy, przez serwer poczty, który sam ustawi (SMTP, Microsoft 365 albo Google)."),
            ("Czy Central może zdalnie zrestartować albo zmienić komputer?", "Nie. Wersja 1 tylko patrzy. Nie ma zdalnego restartu, zabijania procesów, instalacji ani skryptów, więc pomyłka na komputerze admina nie dosięgnie czterdziestu komputerów."),
            ("Czy coś może połączyć się z komputerami floty?", "Nie. Agent sam otwiera połączenie do Centrala i nie nasłuchuje na żadnym porcie sieciowym, więc na komputerach nie ma do czego się połączyć. Zasada jest postanowiona, a agent jest napisany i przetestowany."),
            ("Czy PC Workman Central ma certyfikaty (SOC 2, ISO 27001)?", "Nie i nie twierdzimy, że ma. Central tworzy jeden rozpoznawalny autor. Zamiast certyfikatu każda zasada na tej stronie ma sposób, żeby sprawdzić ją samemu."),
            ("Co jeszcze nie działa?", "Części, które rozmawiają z prawdziwymi komputerami (agent, szyfrowane parowanie, certyfikat https), są napisane i przetestowane i czekają na pierwsze testy na prawdziwych komputerach w salach; podpisany instalator przyjdzie z pierwszym wydaniem agenta, a prawdziwy serwer licencji jeszcze nie działa. Demo pokazuje sam Central na symulowanych komputerach."),
        ],
        "related": [("/central/index_pl.html", "PC Workman Central: przegląd"), ("/central/demo/index_pl.html", "Wypróbuj demo w przeglądarce"),
                    ("/guides/monitor-school-office-pcs-without-spying/index_pl.html", "Monitoring komputerów w szkole i biurze bez szpiegowania"),
                    ("/trust/index_pl.html", "Zaufanie i jawność: jak PC Workman jest podpisywany i sprawdzany")],
    },
}


# ── /central/security/licence-check/ ───────────────────────────────────────

LICENCE = {
    "slug": "security/licence-check", "parents": ["security"], "date": D, "legend": True,
    "en": {
        "title": "Central Licence Check: One Line a Month, With Consent",
        "crumb": "The licence check",
        "desc": "The only connection PC Workman Central makes outside your network on its own: one line every 30 days, three fields, only if the admin allows it.",
        "badge": "Security &middot; The licence check",
        "h1": "The licence check: one line a month, and only with your consent",
        "tagline": "The only connection Central makes outside your network on its own, field by field: what goes, what never goes, how to see it before it is sent, and how to do without it.",
        "applies": "the consent screen in the demo, and the decision of 24 Dec 2026",
        "summary": ("The only connection PC Workman Central makes outside your network on its own is a licence check, at most once every 30 days; e-mail alerts go out only if the admin turns them on, through the admin's own mail server. "
                    "It sends one line with three fields: a short licence identifier (not the key), the number of PCs the plan covers and the Central version. "
                    "It runs only after the admin allows it, the admin sees the exact line first and can withdraw consent at any time. "
                    "The agents on the PCs never connect outside the network, and no reading, name, room or file is ever part of the line."),
        "toc": [("check", "What we do, and how to check it"), ("line", "The line, field by field"), ("never", "What never goes"),
                ("consent", "How consent works"), ("open", "Without the check"), ("why", "Why a check at all"), ("faq", "Questions")],
        "check": [
            ("The line has exactly three fields.", "In the demo: <b>Your account</b> &gt; Licence check shows the line as it would be sent, with each field explained."),
            ("Nothing is sent without consent.", "In the demo, choose <b>Do not allow</b>: the next check reads \"none: no consent\" and <b>Check now</b> needs your consent first."),
            ("Consent can be withdrawn at any time.", "In the demo, change the choice in Your account; the decision and its date are kept with the check history."),
            ("Only Central connects; the agents never do.", "On an agent PC (after the first tests on real PCs), a packet capture shows traffic only to your Central's address."),
            ("Each check is written down: date, line, result.", "In the demo, <b>Check now (simulated)</b> adds an entry with the date and the exact line. Nothing leaves the computer in the demo."),
        ],
        "body": f"""
<h2 id="line">The line, field by field</h2>
<p>This is the whole message. There is no second request, no header with an identifier of the computer, no list of PCs.</p>
{LINE_EN}
<div class="ft-table-wrap"><table>
<thead><tr><th>Field</th><th>What it is</th><th>Why it is needed</th></tr></thead>
<tbody>
<tr><td><code>licence</code></td><td>A short identifier derived from the licence, for example <code>L-3F9A21C07E</code>. Not the key: the key stays in Central.</td><td>To find the licence and keep it active.</td></tr>
<tr><td><code>pcs_in_plan</code></td><td>How many PCs the plan covers, for example 40. Not how many are paired and not which ones.</td><td>To check that the plan matches the licence.</td></tr>
<tr><td><code>version</code></td><td>The Central version, for example 1.0.0.</td><td>To know which versions are still in use, and to warn about one with a known problem.</td></tr>
</tbody></table></div>
{shot("25_zgoda_na_sprawdzanie_licencji_pl.webp", "The licence check consent screen in the PC Workman Central demo, in Polish: the exact line, the three fields and the Allow and Do not allow choices", "The consent screen in the demo (Polish screen). The line is shown before the admin decides. Sample data.")}

<h2 id="never">What never goes</h2>
<ul>
<li>names of people, e-mail addresses, Windows user names;</li>
<li>names, addresses or the number of the paired PCs, rooms or sites;</li>
<li>readings of any kind: temperatures, drives, problems, history;</li>
<li>files, logs, screenshots, settings;</li>
<li>anything from the agents: they never connect outside the network.</li>
</ul>
<p>The demo screen says it in one sentence: "Never sent: names, e-mails, PC names, readings, rooms, files or anything about people."</p>

<h2 id="consent">How consent works</h2>
<ol class="ct-steps">
<li><b>Asked once, plainly.</b> In the first setup and in Your account, Central shows the line and asks: allow the check once a month, or do not allow it. "Not decided yet" is a valid state too.</li>
<li><b>Allowed:</b> one line every 30 days, the one shown. The next date is visible, and each check is recorded with its date and line.</li>
<li><b>Not allowed:</b> Central makes no connection outside your network. You can allow it later.</li>
<li><b>Withdrawn:</b> one click in Your account. From then on nothing is sent.</li>
</ol>
<p>This is a decision of 24 December 2026 and it is already on screen in the demo {st("demo", "en")}. In the demo nothing is really sent: a check only writes down the date and the line.</p>
{try_demo("en", "account", "Open Your account in the demo and scroll to the licence check. Simulated: nothing leaves your browser.")}

<h2 id="open">Without the check: a signed licence file</h2>
<p>A school that does not allow the check activates offline instead. Central shows a request code made from this installation, with nothing personal in it; the school sends it to HCK Labs and gets back a licence file signed for that code. Central checks the signature (Ed25519) with a public key it carries, so an edited file or a copy from another installation is refused. {st("demo", "en")} In the demo the file is signed with a demo key and marked as demo, and nothing is sent anywhere.</p>
<p>What is written down already: if a licence ends, data collection continues for three weeks and then stops; nothing is deleted and the history stays with you (<a href="/central/plan/#licence">plan, 5 Dec 2026</a>). The real licence server is not live yet {st("plan", "en")}.</p>

<h2 id="why">Why a check at all</h2>
<p>Central is a paid product for fleets, and a licence has to be renewable without a person posting files back and forth. A monthly check is the smallest connection that does this. Making it one visible line, and making it optional, means a school or a company can decide with full knowledge, and a firewall rule can confirm the decision.</p>
""",
        "faq": [
            ("Which editions of Central are there?", "Central FREE covers up to 10 devices and you install it yourself; the paid licence comes with an on-site visit, installation and configuration by Marcin Firmuga, who builds Central. The licence, also the offline file, names the edition and the number of devices. A device over the limit waits in the pairing queue with a calm message, and nothing collected is locked."),
            ("What exactly does PC Workman Central send to HCK Labs?", "One line at most every 30 days: a short licence identifier (not the key), the number of PCs in the plan and the Central version. Only if the admin allowed it."),
            ("Do the agents on student or employee PCs connect to the internet?", "No. Agents report only to Central inside your network. Only Central may make the licence check."),
            ("Can we block the licence check with a firewall?", "Yes. Do not allow it in Central, or block it in your firewall. Without the check, the licence comes as a signed file instead (offline activation)."),
            ("Is the licence key sent?", "No. The key stays in Central. The line carries a short identifier derived from the licence."),
        ],
        "related": [("/central/security/", "Central security: the overview"), ("/central/security/network/", "Network and firewall"),
                    ("/central/plan/#licence", "The plan: the licence and the three weeks after it ends")],
    },
    "pl": {
        "title": "Sprawdzenie licencji Centrala: jedna linia w miesiącu, za zgodą",
        "crumb": "Sprawdzenie licencji",
        "desc": "Jedyne połączenie, które PC Workman Central sam wykonuje poza Twoją sieć: jedna linia raz na 30 dni, trzy pola, tylko jeśli admin się zgodzi.",
        "badge": "Bezpieczeństwo &middot; Sprawdzenie licencji",
        "h1": "Sprawdzenie licencji: jedna linia w miesiącu i tylko za Twoją zgodą",
        "tagline": "Jedyne połączenie, które Central sam wykonuje poza Twoją sieć, pole po polu: co idzie, co nigdy nie idzie, jak to zobaczyć przed wysłaniem i jak obejść się bez niego.",
        "applies": "ekran zgody w demie i decyzja z 24.12.2026",
        "summary": ("Jedyne połączenie, jakie PC Workman Central sam wykonuje poza Twoją sieć, to sprawdzenie licencji, najwyżej raz na 30 dni; maile z alertami wychodzą tylko wtedy, gdy admin je włączy, przez jego własny serwer poczty. "
                    "Wysyła jedną linię z trzema polami: krótki identyfikator licencji (nie klucz), liczbę komputerów objętych planem i wersję Centrala. "
                    "Działa dopiero po zgodzie admina, admin najpierw widzi dokładną linię i może wycofać zgodę w każdej chwili. "
                    "Agenci na komputerach nigdy nie łączą się poza sieć, a żaden odczyt, nazwa, sala ani plik nigdy nie trafia do tej linii."),
        "toc": [("check", "Co robimy i jak to sprawdzić"), ("line", "Linia pole po polu"), ("never", "Co nigdy nie idzie"),
                ("consent", "Jak działa zgoda"), ("open", "Bez sprawdzania"), ("why", "Po co w ogóle sprawdzać"), ("faq", "Pytania")],
        "check": [
            ("Linia ma dokładnie trzy pola.", "W demie: <b>Twoje konto</b> &gt; Sprawdzanie licencji pokazuje linię tak, jak zostałaby wysłana, z opisem każdego pola."),
            ("Bez zgody nic nie jest wysyłane.", "W demie wybierz <b>Nie pozwalaj</b>: następne sprawdzenie to „brak: bez zgody”, a <b>Sprawdź teraz</b> czeka na Twoją zgodę."),
            ("Zgodę można wycofać w każdej chwili.", "W demie zmień wybór w Twoim koncie; decyzja i jej data zostają w historii sprawdzeń."),
            ("Łączy się tylko Central; agenci nigdy.", "Na komputerze z agentem (po pierwszych testach na prawdziwych komputerach) przechwycony ruch pokazuje połączenia tylko do adresu Twojego Centrala."),
            ("Każde sprawdzenie jest zapisane: data, linia, wynik.", "W demie <b>Sprawdź teraz (symulacja)</b> dodaje wpis z datą i dokładną linią. W demie nic nie wychodzi z komputera."),
        ],
        "body": f"""
<h2 id="line">Linia pole po polu</h2>
<p>To cała wiadomość. Nie ma drugiego zapytania, nagłówka z identyfikatorem komputera ani listy komputerów.</p>
{LINE_PL}
<div class="ft-table-wrap"><table>
<thead><tr><th>Pole</th><th>Co to jest</th><th>Po co</th></tr></thead>
<tbody>
<tr><td><code>licence</code></td><td>Krótki identyfikator wyliczony z licencji, na przykład <code>L-3F9A21C07E</code>. Nie klucz: klucz zostaje w Centralu.</td><td>Żeby znaleźć licencję i utrzymać ją aktywną.</td></tr>
<tr><td><code>pcs_in_plan</code></td><td>Ile komputerów obejmuje plan, na przykład 40. Nie to, ile jest sparowanych, i nie które.</td><td>Żeby sprawdzić, czy plan zgadza się z licencją.</td></tr>
<tr><td><code>version</code></td><td>Wersja Centrala, na przykład 1.0.0.</td><td>Żeby wiedzieć, które wersje są w użyciu, i ostrzec przed wersją ze znanym problemem.</td></tr>
</tbody></table></div>
{shot("25_zgoda_na_sprawdzanie_licencji_pl.webp", "Ekran zgody na sprawdzanie licencji w demie PC Workman Central: dokładna linia, trzy pola i wybór, czy pozwolić", "Ekran zgody w demie. Linia jest widoczna, zanim admin zdecyduje. Dane przykładowe.")}

<h2 id="never">Co nigdy nie idzie</h2>
<ul>
<li>imiona i nazwiska, adresy e-mail, nazwy użytkowników Windows;</li>
<li>nazwy, adresy ani liczba sparowanych komputerów, sal czy placówek;</li>
<li>jakiekolwiek odczyty: temperatury, dyski, problemy, historia;</li>
<li>pliki, logi, zrzuty ekranu, ustawienia;</li>
<li>cokolwiek od agentów: oni nigdy nie łączą się poza sieć.</li>
</ul>
<p>Ekran dema mówi to jednym zdaniem: „Nigdy nie jest wysyłane: imiona, e-maile, nazwy komputerów, odczyty, sale, pliki ani nic o ludziach.”</p>

<h2 id="consent">Jak działa zgoda</h2>
<ol class="ct-steps">
<li><b>Pytanie raz, wprost.</b> W pierwszej konfiguracji i w Twoim koncie Central pokazuje linię i pyta: zezwolić na sprawdzenie raz w miesiącu czy nie. „Jeszcze nie zdecydowano” to też poprawny stan.</li>
<li><b>Zgoda:</b> jedna linia co 30 dni, ta pokazana. Następna data jest widoczna, a każde sprawdzenie zapisuje się z datą i linią.</li>
<li><b>Brak zgody:</b> Central nie łączy się z niczym poza Twoją siecią. Zgodę możesz dać później.</li>
<li><b>Wycofanie:</b> jedno kliknięcie w Twoim koncie. Od tej chwili nic nie jest wysyłane.</li>
</ol>
<p>To decyzja z 24 grudnia 2026 i już jest na ekranie w demie {st("demo", "pl")}. W demie nic naprawdę nie wychodzi: sprawdzenie tylko zapisuje datę i linię.</p>
{try_demo("pl", "account", "Otwórz Twoje konto w demie i przewiń do sprawdzania licencji. Symulacja: nic nie opuszcza Twojej przeglądarki.")}

<h2 id="open">Bez sprawdzania: podpisany plik licencji</h2>
<p>Szkoła, która nie zgodzi się na sprawdzenie, aktywuje licencję offline. Central pokazuje kod prośby zrobiony z tej instalacji, bez niczego osobistego; szkoła wysyła go do HCK Labs i dostaje z powrotem plik licencji podpisany dla tego kodu. Central sprawdza podpis (Ed25519) kluczem publicznym, który ma w sobie, więc zmieniony plik albo kopia z innej instalacji jest odrzucana. {st("demo", "pl")} W demie plik jest podpisany kluczem demo i oznaczony jako demo, a nic nie jest nigdzie wysyłane.</p>
<p>Co już jest zapisane: gdy licencja się kończy, zbieranie danych trwa jeszcze trzy tygodnie i się zatrzymuje; nic nie jest usuwane, a historia zostaje u Ciebie (<a href="/central/plan/index_pl.html#licence">plan, 05.12.2026</a>). Prawdziwy serwer licencji jeszcze nie działa {st("plan", "pl")}.</p>

<h2 id="why">Po co w ogóle sprawdzać</h2>
<p>Central to płatny produkt dla flot, a licencję trzeba móc odnowić bez przesyłania plików tam i z powrotem przez człowieka. Comiesięczne sprawdzenie to najmniejsze połączenie, które to załatwia. Jedna widoczna linia i dobrowolność oznaczają, że szkoła albo firma decyduje z pełną wiedzą, a reguła zapory może tę decyzję potwierdzić.</p>
""",
        "faq": [
            ("Jakie są edycje Centrala?", "Central FREE obejmuje do 10 urządzeń i instalujesz go sam; płatna licencja przychodzi z wizytą na miejscu, instalacją i konfiguracją przez Marcina Firmugę, który buduje Centrala. Licencja, także plik offline, podaje edycję i liczbę urządzeń. Urządzenie ponad limit czeka w kolejce parowania ze spokojnym komunikatem, a nic zebranego nie zostaje zablokowane."),
            ("Co dokładnie PC Workman Central wysyła do HCK Labs?", "Jedną linię najwyżej co 30 dni: krótki identyfikator licencji (nie klucz), liczbę komputerów w planie i wersję Centrala. Tylko jeśli admin się zgodził."),
            ("Czy agenci na komputerach uczniów albo pracowników łączą się z internetem?", "Nie. Agenci raportują tylko do Centrala w Twojej sieci. Sprawdzenie licencji może wykonać wyłącznie Central."),
            ("Czy możemy zablokować sprawdzanie licencji zaporą?", "Tak. Nie zezwalaj na nie w Centralu albo zablokuj je w zaporze. Bez sprawdzenia licencja przychodzi jako podpisany plik (aktywacja offline)."),
            ("Czy wysyłany jest klucz licencji?", "Nie. Klucz zostaje w Centralu. Linia niesie krótki identyfikator wyliczony z licencji."),
        ],
        "related": [("/central/security/index_pl.html", "Bezpieczeństwo Centrala: przegląd"), ("/central/security/network/index_pl.html", "Sieć i zapora"),
                    ("/central/plan/index_pl.html#licence", "Plan: licencja i trzy tygodnie po jej końcu")],
    },
}


# ── /central/security/agent/ ───────────────────────────────────────────────

AGENT = {
    "slug": "security/agent", "parents": ["security"], "date": D, "legend": True,
    "en": {
        "title": "PC Workman on 100 Fleet PCs: The Central Agent Explained",
        "crumb": "The agent on the PCs",
        "desc": "What the PC Workman Central agent does on each school or office PC: no window, no open port, view only, hardware readings only. Status of every part.",
        "badge": "Security &middot; On every PC of the fleet",
        "h1": "PC Workman on 100 PCs: what the agent does, and what it never does",
        "tagline": "The agent is the part that runs on every computer of the fleet, so it carries the most trust. Here is what it reads, how it talks to Central, how it is installed and updated, and which parts wait for real PCs.",
        "applies": "the agent for version 1, written and tested, waiting for first tests on real PCs",
        "summary": ("On every computer of the fleet, Central uses an agent: PC Workman running without a window, which reads the hardware and keeps that PC's own history. "
                    "The agent opens the connection to Central inside your network and listens on no port, so nothing can connect to the PC through it. "
                    "Version 1 only looks: the agent cannot restart, kill processes, install or run scripts, and it never connects outside your network. "
                    "It reads hardware data only, and the agent is written and tested: the rules on this page are in its code, and it waits for first tests on real PCs in classrooms."),
        "toc": [("check", "What we do, and how to check it"), ("reads", "What the agent reads"), ("talks", "How it talks to Central"),
                ("seat", "Quiet at the seat"), ("install", "Install and updates"), ("system", "SYSTEM rights"), ("base", "What it inherits from PC Workman"), ("open", "Open questions"), ("faq", "Questions")],
        "check": [
            ("The agent listens on no port.", "<code>Get-NetTCPConnection -State Listen</code> on a PC before and after installing the agent: the list does not grow."),
            ("It talks only to your Central, inside your network.", "A packet capture (Wireshark, or <code>pktmon</code> built into Windows) shows one peer: your Central's address."),
            ("It never connects outside the network, not even for statistics.", "Block outbound internet for the agent in the firewall: nothing breaks, because it needs none."),
            ("Version 1 has no remote actions.", "The agent's settings and Central's screens have no restart, kill, install or script command. The demo shows the whole interface."),
            ("It is visible, never hidden.", "The PC shows a note that it belongs to a fleet watched by PC Workman Central; the program is listed in installed apps."),
        ],
        "body": f"""
<h2 id="reads">What the agent reads</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Reads</th><th>Never reads</th></tr></thead>
<tbody>
<tr><td>Temperatures, load and clocks of CPU and GPU</td><td class="n">Screens or screenshots</td></tr>
<tr><td>Memory use, drives: free space and health</td><td class="n">Keystrokes</td></tr>
<tr><td>Unexpected restarts and hardware errors (for example WHEA)</td><td class="n">Websites and browsing history</td></tr>
<tr><td>Drivers and their age</td><td class="n">Document contents and the names of your files</td></tr>
<tr><td>Programs as names with average use; in school mode, as groups</td><td class="n">Windows user names</td></tr>
</tbody></table></div>
<p>This list was written down on 22 November 2026, before the first line of Central, and it is a rule, not a setting: there is no switch that turns on screenshots. One exception, from the Windows System log: for a planned restart the agent takes the name of the program that scheduled it (event 1074), so you can see whether it was Windows Update or a person's shutdown. The names of your files and documents are never read.</p>

<h2 id="talks">How it talks to Central</h2>
<ul>
<li><b>Outbound only.</b> The agent connects to Central; Central never connects to the agent. One firewall rule on the admin PC instead of forty on the seats. {st("now", "en")}</li>
<li><b>Paired with a one-time code.</b> A new PC waits in Central's pairing queue until the admin compares the code and lets it in. {st("demo", "en")} (the queue) {st("written", "en")} (the real exchange)</li>
<li><b>Encrypted with a key from the pairing</b>, so another device on the network cannot read or pretend to be a PC. {st("written", "en")}</li>
<li><b>Works without Central.</b> When the admin PC is off or the network is down, the agent keeps collecting and fills in the history later. A gap in a chart never reads as a failure. {st("now", "en")}</li>
</ul>

<h2 id="seat">Quiet at the seat</h2>
<p>A student or an employee sees no balloons and no windows. The agent has a budget: the target is under 1% of the CPU on the weakest PC of the room, and an error ends with a log entry and a restart of the agent, never with a message in front of someone (<a href="/central/plan/#scale">plan, stage 1 criteria</a>). These are targets, and each scale stage passes a seven-day test before the next one starts.</p>

<h2 id="install">Install and updates</h2>
<ul>
<li>A signed installer (MSI) with parameters, for a silent install with Central's address, through Group Policy or Intune. {st("written", "en")} (built and signed at the first release)</li>
<li>Updates in stages: one PC first, then the rest of the room; Central reads agents at least one version older. {st("plan", "en")}</li>
<li>The agent checklist in Central shows each PC's agent version, clock drift and whether its readings are complete. {st("demo", "en")}</li>
</ul>
{try_demo("en", "tests", "Open Tests and quality in the demo: the pairing queue and the agent checklist, on simulated PCs.")}

<h2 id="system">SYSTEM rights, and what they are for</h2>
<p>The agent runs in the background with the SYSTEM account of Windows. The installer registers it in Task Scheduler as the task <code>PC Workman Agent</code>, started at every boot and restarted if it stops, so it reads and reports while nobody is signed in, and it opens no window at the seat. {st("written", "en")}</p>
<ul>
<li><b>What the rights are used for:</b> reading what Windows shows only to an administrator: drive health counters (temperature, wear, power-on hours, read errors), the ACPI temperature sensors and the System event log (unexpected shutdowns, restarts and who asked for a planned one). Without the rights these readings come back empty.</li>
<li><b>What the agent does not do with them:</b> it only reads, through one read-only script, and changes nothing on the PC. It installs, deletes and runs nothing on Central's request, opens no network port, does not look at screens, keystrokes, documents or user folders, and connects only to your Central. Version 1 only looks.</li>
<li><b>How an admin can check it:</b> Task Scheduler shows the task <code>PC Workman Agent</code> with the account SYSTEM; the program is in <code>C:&#92;Program Files&#92;PC Workman Agent</code> and its key and settings in <code>%ProgramData%&#92;PC Workman Agent</code>; <code>Get-NetTCPConnection -State Listen</code> lists no port of the agent.</li>
<li><b>How to remove it:</b> uninstall <b>PC Workman Agent</b> in Settings, Apps, or with the same MSI through Group Policy or Intune. The uninstall removes the task first and then the program.</li>
</ul>

<h2 id="base">What it inherits from PC Workman</h2>
<p>The agent is mostly a program that already exists. PC Workman, the free monitor for one PC, has been public since 2025 and does on one machine what the agent needs: it collects in the background, learns the normal of each workload and keeps months of history. Its releases are signed with Sigstore and recorded in a public log, scanned on VirusTotal and analysed by CodeQL (<a href="/trust/">trust page</a>). One difference matters: the free PC Workman sends anonymous hardware statistics by default, as its <a href="/privacy_en.html">privacy policy</a> describes. The Central agent does not connect outside your network at all.</p>

<h2 id="open">Open questions</h2>
<ul>
<li>How often Central corrects the drift of the PCs' clocks.</li>
</ul>
""",
        "faq": [
            ("Does the PC Workman Central agent slow down student PCs?", "It must not. The target is under 1% CPU on the weakest PC of the room, measured in a seven-day test at each scale stage before the next one starts."),
            ("Can the agent take screenshots or log keystrokes?", "No. The agent reads hardware only. Screens, keystrokes, websites, names of your files and Windows user names are never collected, and there is no setting that changes it."),
            ("Does the agent open a port on each PC?", "No. The agent connects to Central and listens on no port, so a scan of a fleet PC finds nothing new."),
            ("Is the agent available now?", "Not yet to download. The agent is written and covered by tests, and waits for first tests on real PCs in classrooms. The demo shows Central with simulated PCs."),
        ],
        "related": [("/central/security/", "Central security: the overview"), ("/central/security/network/", "Network and firewall"),
                    ("/features/deepmonitor/", "DeepMonitor: the normal of one PC, learned per workload")],
    },
    "pl": {
        "title": "PC Workman na 100 komputerach floty: agent Centrala",
        "crumb": "Agent na komputerach",
        "desc": "Co agent PC Workman Central robi na każdym komputerze szkoły albo biura: bez okna, bez otwartego portu, tylko podgląd, tylko odczyty sprzętu.",
        "badge": "Bezpieczeństwo &middot; Na każdym komputerze floty",
        "h1": "PC Workman na 100 komputerach: co robi agent, a czego nigdy nie robi",
        "tagline": "Agent działa na każdym komputerze floty, więc niesie najwięcej zaufania. Tu jest to, co czyta, jak rozmawia z Centralem, jak się go instaluje i aktualizuje oraz które części czekają na prawdziwe komputery.",
        "applies": "agent dla wersji 1, napisany i przetestowany, czeka na pierwsze testy na prawdziwych komputerach",
        "summary": ("Na każdym komputerze floty Central korzysta z agenta: PC Workmana działającego bez okna, który czyta sprzęt i trzyma własną historię tego komputera. "
                    "Agent sam otwiera połączenie do Centrala w Twojej sieci i nie nasłuchuje na żadnym porcie, więc nic nie połączy się przez niego z komputerem. "
                    "Wersja 1 tylko patrzy: agent nie restartuje, nie zabija procesów, nie instaluje ani nie uruchamia skryptów i nigdy nie łączy się poza Twoją sieć. "
                    "Czyta wyłącznie dane sprzętu, a agent jest napisany i przetestowany: zasady z tej strony są w jego kodzie, a on czeka na pierwsze testy na prawdziwych komputerach w salach."),
        "toc": [("check", "Co robimy i jak to sprawdzić"), ("reads", "Co czyta agent"), ("talks", "Jak rozmawia z Centralem"),
                ("seat", "Cisza przy stanowisku"), ("install", "Instalacja i aktualizacje"), ("system", "Uprawnienia SYSTEM"), ("base", "Co dziedziczy po PC Workmanie"), ("open", "Otwarte pytania"), ("faq", "Pytania")],
        "check": [
            ("Agent nie nasłuchuje na żadnym porcie.", "<code>Get-NetTCPConnection -State Listen</code> na komputerze przed instalacją agenta i po niej: lista się nie wydłuża."),
            ("Rozmawia tylko z Twoim Centralem, w Twojej sieci.", "Przechwycony ruch (Wireshark albo wbudowany w Windows <code>pktmon</code>) pokazuje jednego rozmówcę: adres Twojego Centrala."),
            ("Nigdy nie łączy się poza sieć, nawet po statystyki.", "Zablokuj agentowi wyjście do internetu w zaporze: nic się nie psuje, bo go nie potrzebuje."),
            ("Wersja 1 nie ma zdalnych akcji.", "Ani ustawienia agenta, ani ekrany Centrala nie mają polecenia restartu, zabicia procesu, instalacji czy skryptu. Demo pokazuje cały interfejs."),
            ("Jest widoczny, nigdy ukryty.", "Komputer pokazuje informację, że należy do floty pod opieką PC Workman Central; program jest na liście zainstalowanych aplikacji."),
        ],
        "body": f"""
<h2 id="reads">Co czyta agent</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Czyta</th><th>Nigdy nie czyta</th></tr></thead>
<tbody>
<tr><td>Temperatury, obciążenie i taktowanie CPU i GPU</td><td class="n">Ekranów ani zrzutów ekranu</td></tr>
<tr><td>Użycie pamięci, dyski: wolne miejsce i zdrowie</td><td class="n">Naciśnięć klawiszy</td></tr>
<tr><td>Nieoczekiwane restarty i błędy sprzętu (na przykład WHEA)</td><td class="n">Stron internetowych i historii przeglądania</td></tr>
<tr><td>Sterowniki i ich wiek</td><td class="n">Treści dokumentów i nazw Twoich plików</td></tr>
<tr><td>Programy jako nazwy ze średnim użyciem; w trybie szkolnym jako grupy</td><td class="n">Nazw użytkowników Windows</td></tr>
</tbody></table></div>
<p>Ta lista została zapisana 22 listopada 2026, przed pierwszą linijką Centrala, i jest zasadą, nie ustawieniem: nie ma przełącznika, który włącza zrzuty ekranu. Jeden wyjątek, z dziennika System Windows: przy zaplanowanym restarcie agent bierze nazwę programu, który go zlecił (zdarzenie 1074), żeby było widać, czy to Windows Update, czy czyjeś wyłączenie. Nazw Twoich plików i dokumentów nigdy nie czyta.</p>

<h2 id="talks">Jak rozmawia z Centralem</h2>
<ul>
<li><b>Tylko połączenia wychodzące.</b> Agent łączy się z Centralem; Central nigdy nie łączy się z agentem. Jedna reguła zapory na komputerze admina zamiast czterdziestu na stanowiskach. {st("now", "pl")}</li>
<li><b>Parowanie jednorazowym kodem.</b> Nowy komputer czeka w kolejce parowania, aż admin porówna kod i go wpuści. {st("demo", "pl")} (kolejka) {st("written", "pl")} (prawdziwa wymiana)</li>
<li><b>Szyfrowanie kluczem z parowania</b>, więc inne urządzenie w sieci nie odczyta danych komputera ani się pod niego nie podszyje. {st("written", "pl")}</li>
<li><b>Działa bez Centrala.</b> Gdy komputer admina jest wyłączony albo sieć leży, agent dalej zbiera dane i uzupełnia historię później. Dziura na wykresie nigdy nie wygląda jak awaria. {st("now", "pl")}</li>
</ul>

<h2 id="seat">Cisza przy stanowisku</h2>
<p>Uczeń ani pracownik nie widzi dymków ani okien. Agent ma budżet: celem jest poniżej 1% procesora na najsłabszym komputerze w sali, a błąd kończy się wpisem w logu i restartem agenta, nigdy komunikatem przed kimś (<a href="/central/plan/index_pl.html#scale">plan, kryteria etapu 1</a>). To cele, a każdy etap skali przechodzi siedmiodniowy test, zanim ruszy następny.</p>

<h2 id="install">Instalacja i aktualizacje</h2>
<ul>
<li>Podpisany instalator (MSI) z parametrami, do cichej instalacji z adresem Centrala, przez zasady grupy albo Intune. {st("written", "pl")} (budowany i podpisywany przy pierwszym wydaniu)</li>
<li>Aktualizacje etapami: najpierw jeden komputer, potem reszta sali; Central czyta agentów co najmniej o jedną wersję starszych. {st("plan", "pl")}</li>
<li>Lista kontrolna agentów w Centralu pokazuje wersję agenta, przesunięcie zegara i kompletność odczytów każdego komputera. {st("demo", "pl")}</li>
</ul>
{try_demo("pl", "tests", "Otwórz w demie Testy i jakość: kolejka parowania i lista kontrolna agentów, na symulowanych komputerach.")}

<h2 id="system">Uprawnienia SYSTEM i do czego służą</h2>
<p>Agent działa w tle na koncie SYSTEM systemu Windows. Instalator rejestruje go w Harmonogramie zadań jako zadanie <code>PC Workman Agent</code>, uruchamiane przy każdym starcie i wznawiane, gdy się zatrzyma, więc czyta i raportuje także wtedy, gdy nikt nie jest zalogowany, i nie otwiera żadnego okna przy stanowisku. {st("written", "pl")}</p>
<ul>
<li><b>Do czego służą uprawnienia:</b> do odczytu tego, co Windows pokazuje tylko administratorowi: liczników zdrowia dysków (temperatura, zużycie, godziny pracy, błędy odczytu), czujników temperatury ACPI i dziennika System (nieoczekiwane wyłączenia, restarty i to, kto zlecił zaplanowany). Bez tych uprawnień te odczyty wracają puste.</li>
<li><b>Czego agent z nimi nie robi:</b> tylko czyta, jednym skryptem tylko do odczytu, i niczego na komputerze nie zmienia. Na życzenie Centrala niczego nie instaluje, nie usuwa ani nie uruchamia, nie otwiera portu sieciowego, nie patrzy na ekran, klawiaturę, dokumenty ani foldery użytkowników i łączy się tylko z Twoim Centralem. Wersja 1 tylko patrzy.</li>
<li><b>Jak admin może to sprawdzić:</b> Harmonogram zadań pokazuje zadanie <code>PC Workman Agent</code> z kontem SYSTEM; program jest w <code>C:&#92;Program Files&#92;PC Workman Agent</code>, a jego klucz i ustawienia w <code>%ProgramData%&#92;PC Workman Agent</code>; <code>Get-NetTCPConnection -State Listen</code> nie pokazuje żadnego portu agenta.</li>
<li><b>Jak go usunąć:</b> odinstaluj <b>PC Workman Agent</b> w Ustawieniach, w Aplikacjach, albo tym samym MSI przez zasady grupy lub Intune. Odinstalowanie najpierw usuwa zadanie, potem program.</li>
</ul>

<h2 id="base">Co dziedziczy po PC Workmanie</h2>
<p>Agent to w dużej mierze program, który już istnieje. PC Workman, darmowy monitor dla jednego komputera, jest publiczny od 2025 roku i robi na jednej maszynie to, czego agent potrzebuje: zbiera w tle, uczy się normy każdego obciążenia i trzyma miesiące historii. Jego wydania są podpisywane Sigstore i zapisywane w publicznym rejestrze, skanowane w VirusTotal i analizowane przez CodeQL (<a href="/trust/index_pl.html">strona zaufania</a>). Jedna różnica jest ważna: darmowy PC Workman domyślnie wysyła anonimowe statystyki sprzętu, co opisuje jego <a href="/privacy.html">polityka prywatności</a>. Agent Centrala w ogóle nie łączy się poza Twoją sieć.</p>

<h2 id="open">Otwarte pytania</h2>
<ul>
<li>Jak często Central koryguje przesunięcie zegarów komputerów.</li>
</ul>
""",
        "faq": [
            ("Czy agent PC Workman Central spowalnia komputery uczniów?", "Nie może. Celem jest poniżej 1% procesora na najsłabszym komputerze w sali, mierzone w siedmiodniowym teście na każdym etapie skali, zanim ruszy następny."),
            ("Czy agent może robić zrzuty ekranu albo zapisywać klawisze?", "Nie. Agent czyta tylko sprzęt. Ekrany, klawisze, strony, nazwy Twoich plików i nazwy użytkowników Windows nigdy nie są zbierane i żadne ustawienie tego nie zmienia."),
            ("Czy agent otwiera port na każdym komputerze?", "Nie. Agent łączy się z Centralem i nie nasłuchuje na żadnym porcie, więc skan komputera floty nie znajdzie niczego nowego."),
            ("Czy agent jest już dostępny?", "Jeszcze nie do pobrania. Agent jest napisany i pokryty testami, czeka na pierwsze testy na prawdziwych komputerach w salach. Demo pokazuje Central z symulowanymi komputerami."),
        ],
        "related": [("/central/security/index_pl.html", "Bezpieczeństwo Centrala: przegląd"), ("/central/security/network/index_pl.html", "Sieć i zapora"),
                    ("/features/deepmonitor/index_pl.html", "DeepMonitor: norma jednego komputera dla każdego obciążenia")],
    },
}


# ── /central/security/network/ ─────────────────────────────────────────────

NETWORK = {
    "slug": "security/network", "parents": ["security"], "date": D, "legend": True,
    "en": {
        "title": "Central Network Security: 127.0.0.1, Pairing, Two Ports",
        "crumb": "Network and firewall",
        "desc": "PC Workman Central listens on 127.0.0.1 by default, opens to the LAN only when you choose it, with an access list, two TCP ports and https written.",
        "badge": "Security &middot; Network",
        "h1": "Network security: 127.0.0.1 by default, the LAN only when you choose it",
        "tagline": "Which address Central listens on, which port, who may connect, what the one firewall rule looks like, and what you would see in the network traffic.",
        "applies": "Central's server in the demo, and the network settings for version 1",
        "summary": ("PC Workman Central runs a small web server on the admin PC, and by default it listens on 127.0.0.1 only, so nothing else on the network can reach it. "
                    "Opening it to the local network is a deliberate choice in Network settings, with an access list of allowed addresses; the page uses TCP 8740 by default. The address list is saved only after the admin password is set, and it takes only the school's private addresses, never 0.0.0.0/0 or a public address. "
                    "The agents connect to Central, so the PCs of the fleet need no open port, and the admin PC needs one inbound firewall rule for the agents' port, TCP 8744, on the Domain and Private profiles, never Public. "
                    "https with Central's own certificate and the encrypted pairing are written and tested, waiting for real PCs; in the preview package the server always stays on 127.0.0.1."),
        "toc": [("check", "What we do, and how to check it"), ("bind", "127.0.0.1 first"), ("lan", "Opening it to the LAN"),
                ("fw", "Ports and the firewall"), ("traffic", "What you see in the traffic"), ("web", "Protections of the local page"), ("faq", "Questions")],
        "check": [
            ("By default Central listens on 127.0.0.1 only.", "<code>netstat -ano | findstr :8740</code> shows <code>127.0.0.1:8740</code>, never <code>0.0.0.0:8740</code>, until you choose the LAN."),
            ("Requests for other host names are refused.", "Central answers only for <code>127.0.0.1</code> and <code>localhost</code>; a page on another name gets <code>403 host_not_allowed</code>. This blocks DNS rebinding."),
            ("Changes need Central's own header.", "Every request that changes something must carry <code>X-Central: 1</code>, which another website cannot add, so a link elsewhere cannot change your settings."),
            ("The demo's code has no network client.", "Its tests check that no module opens connections outside; the support window and the outbox say so on screen, and delivery there is simulated."),
            ("One firewall rule, private profile only.", "Network settings show the exact command (below). Nothing else needs opening, and nothing on the fleet PCs."),
        ],
        "body": f"""
<h2 id="bind">127.0.0.1 first</h2>
<p>Central is a program on the admin's PC with a page you open in a window. That page is served by a small server, and the server starts on 127.0.0.1: the computer talking to itself. A deliberate decision, kept in the demo: Central opens to the school network only after the admin password is set, and only for the school's private addresses. {st("demo", "en")}</p>

<h2 id="lan">Opening it to the LAN</h2>
<ul>
<li><b>A choice, not a default.</b> Network settings: "this PC only" or "the local network", with the PC's LAN address and the port. {st("demo", "en")} (settings) {st("written", "en")} (really listening on the LAN)</li>
<li><b>An access list</b> of single addresses or networks, for example <code>10.0.1.0/24</code>, up to 20 entries; 127.0.0.1 is always allowed. {st("demo", "en")}</li>
<li><b>https with Central's own certificate</b>, so the address works over https inside the school network. {st("written", "en")}</li>
<li><b>Pairing</b>: a PC is let in only after the admin compares its one-time code. {st("demo", "en")} (the queue) {st("written", "en")} (encryption)</li>
<li><b>"Why don't I see a PC"</b>: eight checks one by one (known, agent reported, switched on, reachable, firewall, paired, fresh data, room in the licence), stopping at the first thing to fix. {st("demo", "en")}</li>
</ul>
{try_demo("en", "network", "Open Network settings in the demo: the access list, the firewall line and the step-by-step check.")}

<h2 id="fw">Ports and the firewall</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Where</th><th>Direction</th><th>Port</th><th>Why</th></tr></thead>
<tbody>
<tr><td>Admin PC (Central)</td><td>inbound, Domain and Private profiles, never Public, local subnet only</td><td>TCP 8744</td><td>reports from paired PCs, mutual TLS</td></tr>
<tr><td>Admin PC (Central)</td><td>by default none: the page listens on 127.0.0.1</td><td>TCP 8740 (you can change it, 1024 to 65535)</td><td>the console in the admin's browser; reachable from other PCs only if you open the page to the LAN</td></tr>
<tr><td>Fleet PCs (agents)</td><td>none inbound</td><td>no listening port</td><td>agents connect out to Central</td></tr>
<tr><td>Admin PC (Central)</td><td>outbound, optional</td><td>https to the licence server</td><td>one line a month, only with consent</td></tr>
<tr><td>Admin PC (Central)</td><td>outbound, optional</td><td>your mail server (SMTP, Microsoft 365 or Google)</td><td>e-mail alerts, only if the admin turns them on</td></tr>
</tbody></table></div>
<p>The rule Central shows you to run as administrator, exactly as in the demo:</p>
<div class="ct-line">New-NetFirewallRule -DisplayName 'PC Workman Central (agents)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8744 -Profile Domain,Private -RemoteAddress LocalSubnet</div>
<p>The demo opens nothing: it shows the line and explains it.</p>

<h2 id="traffic">What you see in the traffic</h2>
<ul>
<li>From each fleet PC: connections to one address, your Central, on port 8744.</li>
<li>From the admin PC: answers to the agents inside your network, at most one https connection a month to the licence server, if you allowed it, and e-mails through your mail server, if you turn e-mail alerts on.</li>
<li>From the fleet PCs to the internet: nothing caused by Central.</li>
</ul>

<h2 id="web">Protections of the local page</h2>
<p>A page served on 127.0.0.1 can still be attacked from a website in the same browser. Central's server, already in the demo, answers only for its own host names, demands its own header on every change, limits the size of a request (16 KB, larger only for imported files) and serves only its own files. {st("demo", "en")}</p>
""",
        "faq": [
            ("Which port does PC Workman Central use?", "Two, both on the admin PC only. TCP 8744 receives reports from paired PCs over mutual TLS, and its firewall rule covers the Domain and Private profiles, never Public. TCP 8740 (you can change it) is the console page, which listens on 127.0.0.1 until you open it to the LAN. The fleet PCs need no open port."),
            ("Can other computers open the Central page?", "Not by default: Central listens on 127.0.0.1. Opening it to the school network is a choice in Network settings, possible only after the admin password is set, with an access list of the school's private addresses (never 0.0.0.0/0). Each browser then signs in on its own; https and pairing are written and tested and wait for first tests on real PCs."),
            ("Does Central need an internet connection?", "No. It works inside your network. It makes one optional connection on its own, the monthly licence line, with consent; e-mail alerts go out only if the admin turns them on, through the school's mail server."),
            ("Is the connection between agents and Central encrypted?", "Yes, in the written code: each PC gets a client certificate from the school's own CA when it pairs, and Central serves https with its own certificate. Both are written and tested and wait for first tests on real PCs; in the demo they are simulated."),
        ],
        "related": [("/central/security/", "Central security: the overview"), ("/central/security/agent/", "The agent on the PCs"),
                    ("/central/security/licence-check/", "The licence check")],
    },
    "pl": {
        "title": "Bezpieczeństwo sieci Centrala: 127.0.0.1, parowanie, dwa porty",
        "crumb": "Sieć i zapora",
        "desc": "PC Workman Central domyślnie nasłuchuje na 127.0.0.1, sieć lokalną otwiera dopiero na Twoje życzenie, z listą adresów, dwoma portami TCP i napisanym https.",
        "badge": "Bezpieczeństwo &middot; Sieć",
        "h1": "Bezpieczeństwo sieci: domyślnie 127.0.0.1, sieć lokalna tylko z wyboru",
        "tagline": "Na jakim adresie nasłuchuje Central, na jakim porcie, kto może się połączyć, jak wygląda jedyna reguła zapory i co zobaczysz w ruchu sieciowym.",
        "applies": "serwer Centrala w demie i ustawienia sieci dla wersji 1",
        "summary": ("PC Workman Central uruchamia na komputerze admina mały serwer stron i domyślnie nasłuchuje on tylko na 127.0.0.1, więc nic innego w sieci go nie dosięgnie. "
                    "Otwarcie na sieć lokalną to świadomy wybór w Ustawieniach sieciowych, z listą dozwolonych adresów; strona używa domyślnie portu TCP 8740. Lista adresów zapisuje się dopiero po ustawieniu hasła administratora i przyjmuje tylko prywatne adresy szkoły, nigdy 0.0.0.0/0 ani adresu publicznego. "
                    "Agenci łączą się z Centralem, więc komputery floty nie potrzebują żadnego otwartego portu, a komputer admina potrzebuje jednej reguły przychodzącej dla portu agentów, TCP 8744, w profilach Domena i Prywatny, nigdy Publiczny. "
                    "https z własnym certyfikatem Centrala i szyfrowane parowanie są napisane i przetestowane, czekają na prawdziwe komputery; w paczce podglądu serwer zawsze zostaje na 127.0.0.1."),
        "toc": [("check", "Co robimy i jak to sprawdzić"), ("bind", "Najpierw 127.0.0.1"), ("lan", "Otwarcie na sieć lokalną"),
                ("fw", "Porty i zapora"), ("traffic", "Co widać w ruchu"), ("web", "Ochrona lokalnej strony"), ("faq", "Pytania")],
        "check": [
            ("Domyślnie Central nasłuchuje tylko na 127.0.0.1.", "<code>netstat -ano | findstr :8740</code> pokazuje <code>127.0.0.1:8740</code>, nigdy <code>0.0.0.0:8740</code>, dopóki nie wybierzesz sieci lokalnej."),
            ("Zapytania z innymi nazwami hosta są odrzucane.", "Central odpowiada tylko dla <code>127.0.0.1</code> i <code>localhost</code>; strona pod inną nazwą dostaje <code>403 host_not_allowed</code>. To blokuje DNS rebinding."),
            ("Zmiany wymagają własnego nagłówka Centrala.", "Każde zapytanie, które coś zmienia, musi mieć <code>X-Central: 1</code>, którego inna strona internetowa nie doda, więc link gdzie indziej nie zmieni Twoich ustawień."),
            ("Kod dema nie ma klienta sieci.", "Testy sprawdzają, że żaden moduł nie otwiera połączeń na zewnątrz; okno pomocy i skrzynka nadawcza mówią to na ekranie, a doręczenie jest tam symulowane."),
            ("Jedna reguła zapory, tylko profil prywatny.", "Ustawienia sieciowe pokazują dokładne polecenie (niżej). Nic więcej nie trzeba otwierać, a na komputerach floty niczego."),
        ],
        "body": f"""
<h2 id="bind">Najpierw 127.0.0.1</h2>
<p>Central to program na komputerze admina ze stroną otwieraną w oknie. Tę stronę podaje mały serwer, a serwer startuje na 127.0.0.1: komputer rozmawia sam ze sobą. To świadoma decyzja, zachowana w demie: Central otwiera się na sieć szkoły dopiero po ustawieniu hasła administratora i tylko dla prywatnych adresów szkoły. {st("demo", "pl")}</p>

<h2 id="lan">Otwarcie na sieć lokalną</h2>
<ul>
<li><b>Wybór, nie domyślne ustawienie.</b> Ustawienia sieciowe: „tylko ten komputer” albo „sieć lokalna”, z adresem komputera w sieci i portem. {st("demo", "pl")} (ustawienia) {st("written", "pl")} (prawdziwe nasłuchiwanie w sieci)</li>
<li><b>Lista dostępu</b> z pojedynczych adresów albo sieci, na przykład <code>10.0.1.0/24</code>, do 20 wpisów; 127.0.0.1 jest zawsze dozwolony. {st("demo", "pl")}</li>
<li><b>https z własnym certyfikatem Centrala</b>, żeby adres działał przez https w sieci szkoły. {st("written", "pl")}</li>
<li><b>Parowanie</b>: komputer wchodzi dopiero, gdy admin porówna jego jednorazowy kod. {st("demo", "pl")} (kolejka) {st("written", "pl")} (szyfrowanie)</li>
<li><b>„Dlaczego nie widzę komputera”</b>: osiem sprawdzeń po kolei (znany, agent się zgłosił, włączony, osiągalny, zapora, sparowany, świeże dane, miejsce w licencji), z zatrzymaniem na pierwszej rzeczy do naprawy. {st("demo", "pl")}</li>
</ul>
{try_demo("pl", "network", "Otwórz w demie Ustawienia sieciowe: lista dostępu, linia zapory i sprawdzanie krok po kroku.")}

<h2 id="fw">Porty i zapora</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Gdzie</th><th>Kierunek</th><th>Port</th><th>Po co</th></tr></thead>
<tbody>
<tr><td>Komputer admina (Central)</td><td>przychodzący, profile Domena i Prywatny, nigdy Publiczny, tylko podsieć lokalna</td><td>TCP 8744</td><td>raporty od sparowanych komputerów, wzajemny TLS</td></tr>
<tr><td>Komputer admina (Central)</td><td>domyślnie żaden: strona nasłuchuje na 127.0.0.1</td><td>TCP 8740 (można zmienić, od 1024 do 65535)</td><td>konsola w przeglądarce admina; z innych komputerów dostępna tylko, gdy otworzysz stronę na sieć lokalną</td></tr>
<tr><td>Komputery floty (agenci)</td><td>żaden przychodzący</td><td>brak portu nasłuchu</td><td>agenci sami łączą się z Centralem</td></tr>
<tr><td>Komputer admina (Central)</td><td>wychodzący, opcjonalny</td><td>https do serwera licencji</td><td>jedna linia w miesiącu, tylko za zgodą</td></tr>
<tr><td>Komputer admina (Central)</td><td>wychodzący, opcjonalny</td><td>Twój serwer poczty (SMTP, Microsoft 365 albo Google)</td><td>maile z alertami, tylko gdy admin je włączy</td></tr>
</tbody></table></div>
<p>Reguła, którą Central podaje do uruchomienia jako administrator, dokładnie jak w demie:</p>
<div class="ct-line">New-NetFirewallRule -DisplayName 'PC Workman Central (agents)' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 8744 -Profile Domain,Private -RemoteAddress LocalSubnet</div>
<p>Demo niczego nie otwiera: pokazuje linię i ją objaśnia.</p>

<h2 id="traffic">Co widać w ruchu</h2>
<ul>
<li>Z każdego komputera floty: połączenia do jednego adresu, Twojego Centrala, na porcie 8744.</li>
<li>Z komputera admina: odpowiedzi do agentów w Twojej sieci, najwyżej jedno połączenie https w miesiącu do serwera licencji, jeśli się zgodziłeś, i maile przez Twój serwer poczty, jeśli włączysz alerty e-mail.</li>
<li>Z komputerów floty do internetu: nic, co pochodzi od Centrala.</li>
</ul>

<h2 id="web">Ochrona lokalnej strony</h2>
<p>Strona podawana na 127.0.0.1 wciąż może zostać zaatakowana ze strony internetowej otwartej w tej samej przeglądarce. Serwer Centrala, już w demie, odpowiada tylko dla własnych nazw hosta, wymaga własnego nagłówka przy każdej zmianie, ogranicza rozmiar zapytania (16 KB, więcej tylko dla importowanych plików) i podaje wyłącznie własne pliki. {st("demo", "pl")}</p>
""",
        "faq": [
            ("Jakiego portu używa PC Workman Central?", "Dwóch, obu tylko na komputerze admina. TCP 8744 przyjmuje raporty od sparowanych komputerów przez wzajemny TLS, a jego reguła zapory obejmuje profile Domena i Prywatny, nigdy Publiczny. TCP 8740 (można go zmienić) to strona konsoli, która nasłuchuje na 127.0.0.1, dopóki nie otworzysz jej na sieć lokalną. Komputery floty nie potrzebują otwartego portu."),
            ("Czy inne komputery mogą otworzyć stronę Centrala?", "Domyślnie nie: Central nasłuchuje na 127.0.0.1. Otwarcie na sieć szkoły to wybór w Ustawieniach sieciowych, możliwy dopiero po ustawieniu hasła administratora, z listą prywatnych adresów szkoły (nigdy 0.0.0.0/0). Każda przeglądarka loguje się wtedy osobno; https i parowanie są napisane i przetestowane i czekają na pierwsze testy na prawdziwych komputerach."),
            ("Czy Central potrzebuje internetu?", "Nie. Działa w Twojej sieci. Sam wykonuje jedno opcjonalne połączenie, comiesięczną linię licencji, za zgodą; maile z alertami wychodzą tylko wtedy, gdy admin je włączy, przez serwer poczty szkoły."),
            ("Czy połączenie agentów z Centralem jest szyfrowane?", "Tak, w napisanym kodzie: każdy komputer dostaje przy parowaniu certyfikat klienta z własnego CA szkoły, a Central podaje https z własnym certyfikatem. Oba są napisane i przetestowane i czekają na pierwsze testy na prawdziwych komputerach; w demie są symulowane."),
        ],
        "related": [("/central/security/index_pl.html", "Bezpieczeństwo Centrala: przegląd"), ("/central/security/agent/index_pl.html", "Agent na komputerach"),
                    ("/central/security/licence-check/index_pl.html", "Sprawdzenie licencji")],
    },
}


# ── /central/security/data/ ────────────────────────────────────────────────

DATA = {
    "slug": "security/data", "parents": ["security"], "date": D, "legend": True,
    "en": {
        "title": "Central Data, GDPR and the DPO: What Is Kept, How Long",
        "crumb": "Data, GDPR and the DPO",
        "desc": "What PC Workman Central keeps about each PC, for how long (7 to 365 days), who can see it, and what a school's data protection officer gets.",
        "badge": "Security &middot; Data and GDPR",
        "h1": "Data, GDPR and the DPO: what Central keeps, for how long, and who sees it",
        "tagline": "Written for the head of a school, the owner of a company and the data protection officer: the list of data, the retention period, roles and the logs, and what stays the school's decision.",
        "applies": "the demo (retention, roles, logs) and the DPO pack planned for version 1",
        "summary": ("PC Workman Central keeps hardware data about each PC on the admin's computer inside your network: readings, problems, history and an inventory of the hardware. "
                    "The retention period is the admin's choice, from 7 to 365 days, with 90 days as the default and an estimate of the disk space it takes. "
                    "Access is split into roles held by the server: administrators, and teachers who get only their own rooms from every part of Central (a viewer reads, a room caretaker may also take problems and answer messages); pairing, settings and the logs are refused to them. Settings changes and sign-ins are logged. "
                    "The school or company remains the controller and decides on the legal basis; Central gives its DPO the list of data and templates, and never collects anything about people's activity."),
        "toc": [("check", "What we do, and how to check it"), ("list", "The data, field by field"), ("people", "Is it personal data?"),
                ("keep", "Retention and deletion"), ("roles", "Roles and logs"), ("dpo", "The pack for the DPO"), ("not", "What we do not claim"), ("faq", "Questions")],
        "check": [
            ("All fleet data stays on the admin PC.", "Central's data folder is on the admin PC (in the preview package: <code>%LOCALAPPDATA%\\HCK_Labs\\PC Workman Central Preview</code>); there is no cloud copy."),
            ("The retention period is yours: 7, 30, 90, 180 or 365 days.", "In the demo: Central and fleet settings &gt; Retention, with an estimate in MB for your number of PCs."),
            ("A teacher sees only their room and changes nothing.", "In the demo: the avatar menu &gt; View as a teacher. Every change answers \"read only\"."),
            ("Settings changes are logged: who, when, old value, new value.", "In the demo: the settings keep a change log (the last 200 changes)."),
            ("Exports contain only what is on screen.", "The CSV export of Fleet Center lists every field Central keeps about a PC; nothing is hidden from the admin."),
        ],
        "body": f"""
<h2 id="list">The data, field by field</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Group</th><th>What Central keeps</th><th>Never</th></tr></thead>
<tbody>
<tr><td>Identification</td><td>PC name, room and seat, model, hardware tags given by the admin</td><td class="n">Windows user names, who sits at the PC</td></tr>
<tr><td>Readings</td><td>temperatures, load, memory, drives, uptime, unexpected restarts (for a planned one, the name of the program that scheduled it), hardware errors</td><td class="n">screens, keystrokes, websites</td></tr>
<tr><td>Programs</td><td>names with average use; in school mode only groups (browsers, games, office)</td><td class="n">window titles, documents, names of your files</td></tr>
<tr><td>Inventory</td><td>CPU, RAM, drive type and size, year</td><td class="n">nothing about the people who use the PC</td></tr>
<tr><td>Work of the admins</td><td>problems taken and comments, reviews, settings changes, sign-ins</td><td class="n">anything about pupils or staff</td></tr>
</tbody></table></div>

<h2 id="people">Is it personal data?</h2>
<p>Hardware readings are about machines. Still, a PC that belongs to one person, a PC name such as "Anna-laptop" or a network address can make a record relate to someone, and the admins' own comments and sign-ins are personal data of the admins. We do not pretend otherwise. That is why Central keeps the list short, lets you shorten the retention, offers school mode for programs and logs access, and why the decision on the legal basis stays with the school or the company.</p>

<h2 id="keep">Retention and deletion</h2>
<ul>
<li>Retention of 7, 30, 90 (default), 180 or 365 days, with an estimate of the space it takes. {st("demo", "en")}</li>
<li>Deleted dashboards wait 30 days in a bin, so a mistake can be undone; then they are gone. {st("demo", "en")}</li>
<li>When a licence ends, nothing is deleted: the history stays on your PC (<a href="/central/plan/#licence">plan</a>). {st("now", "en")}</li>
</ul>

<h2 id="roles">Roles and logs</h2>
<ul>
<li><b>Admin</b>: pairs PCs, changes settings, sees everything. Password with at least 10 characters, stored as PBKDF2. {st("demo", "en")}</li>
<li><b>Viewer</b>, for example a teacher: only the rooms given to them, nothing to change; up to 20 users. {st("demo", "en")} Each user signs in with their own name {st("demo", "en")}; from another PC over https it is {st("written", "en")}.</li>
<li><b>Logs</b>: settings changes (who, when, old and new value), sign-ins, and problems with who took them. {st("demo", "en")} An access log of who looked at which PC is {st("plan", "en")}.</li>
<li><b>Windows Hello</b> or a security key for the admin: {st("written", "en")} (<a href="/central/features/hello/">sign-in with Windows Hello</a>)</li>
</ul>
{try_demo("en", "account", "Open Your account in the demo: users and roles, the session log, and \"View as\".")}

<h2 id="dpo">The pack for the DPO</h2>
<p><b>Central's privacy policy and the DPO pack will be ready before the pilot on real PCs.</b> The privacy policy on this site covers PC Workman for one PC only.</p>
<p>Planned for version 1 {st("plan", "en")}, written for the head and the data protection officer: the list of collected data (the table above), an information notice template for pupils, parents and staff, a template of the data protection impact assessment under GDPR article 35, and the default retention period that can be shortened. Whether a school needs an assessment or a data processing agreement depends on its situation; the pack gives the facts, the school decides.</p>
<p>Why this matters: in 2026 the Polish data protection authority fined a school 52,511 PLN for cameras in classrooms without a legal basis and without a risk analysis (<a href="https://www.prawo.pl/szkoly-i-uczelnie/uodo-szkola-ukarana-za-monitoring-w-salach-lekcyjnych,1557823.html" target="_blank" rel="noopener">Prawo.pl</a>). Central watches hardware, not people, and gives the DPO the paperwork up front.</p>

<h2 id="not">What we do not claim</h2>
<p>We do not write "GDPR compliant" or "certified": compliance is a result of how a school or a company uses a tool, not a property of a program. We also do not claim anything about the Polish act on the national cybersecurity system or NIS2 until we have checked how they apply to schools.</p>
""",
        "faq": [
            ("Is PC Workman Central GDPR compliant?", "We do not use that phrase: compliance depends on how the school or company uses a tool. Central is designed for it: hardware data only, kept in your network, a retention period you choose, roles and logs, and a DPO pack (planned) with the data list and templates."),
            ("How long does Central keep data?", "As long as the admin chooses: 7, 30, 90, 180 or 365 days; 90 is the default. Central shows an estimate of the disk space."),
            ("Can teachers see each other's rooms?", "No. A viewer sees only the rooms the admin gave them and cannot change anything."),
            ("Who is the controller of the data?", "The school or the company that runs Central. HCK Labs receives no fleet data; the only connection Central makes outside on its own is the optional monthly licence line, and e-mail alerts go through the school's own mail server only if the admin turns them on."),
        ],
        "related": [("/central/security/", "Central security: the overview"), ("/guides/monitor-school-office-pcs-without-spying/", "Monitoring school and office PCs without spying"),
                    ("/central/features/teacher-view/", "The teacher's view: one room, read only")],
    },
    "pl": {
        "title": "Dane, RODO i IOD w Centralu: co jest trzymane i jak długo",
        "crumb": "Dane, RODO i IOD",
        "desc": "Co PC Workman Central trzyma o każdym komputerze, jak długo (7 do 365 dni), kto to widzi i co dostaje inspektor ochrony danych szkoły.",
        "badge": "Bezpieczeństwo &middot; Dane i RODO",
        "h1": "Dane, RODO i IOD: co Central trzyma, jak długo i kto to widzi",
        "tagline": "Dla dyrektora szkoły, właściciela firmy i inspektora ochrony danych: lista danych, okres przechowywania, role i dzienniki oraz to, co zostaje decyzją szkoły.",
        "applies": "demo (przechowywanie, role, dzienniki) i pakiet dla IOD planowany w wersji 1",
        "summary": ("PC Workman Central trzyma dane sprzętu każdego komputera na komputerze admina w Twojej sieci: odczyty, problemy, historię i inwentarz sprzętu. "
                    "Okres przechowywania wybiera admin, od 7 do 365 dni, domyślnie 90 dni, z szacunkiem zajętego miejsca na dysku. "
                    "Dostęp jest podzielony na role pilnowane przez serwer: administratorów i nauczycieli, którzy z każdej części Centrala dostają tylko swoje sale (podgląd czyta, opiekun sali może też brać problemy i odpowiadać na wiadomości); parowania, ustawień i dzienników serwer im odmawia. Zmiany ustawień i logowania trafiają do dziennika. "
                    "Szkoła albo firma pozostaje administratorem i decyduje o podstawie prawnej; Central daje jej IOD listę danych i wzory, a nigdy nie zbiera niczego o aktywności ludzi."),
        "toc": [("check", "Co robimy i jak to sprawdzić"), ("list", "Dane pole po polu"), ("people", "Czy to dane osobowe?"),
                ("keep", "Przechowywanie i usuwanie"), ("roles", "Role i dzienniki"), ("dpo", "Pakiet dla IOD"), ("not", "Czego nie twierdzimy"), ("faq", "Pytania")],
        "check": [
            ("Wszystkie dane floty zostają na komputerze admina.", "Folder danych Centrala jest na komputerze admina (w paczce podglądu: <code>%LOCALAPPDATA%\\HCK_Labs\\PC Workman Central Preview</code>); nie ma kopii w chmurze."),
            ("Okres przechowywania wybierasz Ty: 7, 30, 90, 180 albo 365 dni.", "W demie: Ustawienia Centrala i floty &gt; Przechowywanie, z szacunkiem w MB dla Twojej liczby komputerów."),
            ("Nauczyciel widzi tylko swoją salę i niczego nie zmienia.", "W demie: menu avatara &gt; Zobacz jako nauczyciel. Każda zmiana kończy się odpowiedzią „tylko do odczytu”."),
            ("Zmiany ustawień są zapisywane: kto, kiedy, stara i nowa wartość.", "W demie: ustawienia mają dziennik zmian (ostatnie 200 zmian)."),
            ("Eksporty zawierają tylko to, co widać na ekranie.", "Eksport CSV z Centrum floty wypisuje każde pole, które Central trzyma o komputerze; nic nie jest ukryte przed adminem."),
        ],
        "body": f"""
<h2 id="list">Dane pole po polu</h2>
<div class="ft-table-wrap"><table>
<thead><tr><th>Grupa</th><th>Co trzyma Central</th><th>Nigdy</th></tr></thead>
<tbody>
<tr><td>Identyfikacja</td><td>nazwa komputera, sala i stanowisko, model, znaczniki sprzętu nadane przez admina</td><td class="n">nazwy użytkowników Windows, kto siedzi przy komputerze</td></tr>
<tr><td>Odczyty</td><td>temperatury, obciążenie, pamięć, dyski, czas pracy, nieoczekiwane restarty (przy zaplanowanym nazwa programu, który go zlecił), błędy sprzętu</td><td class="n">ekrany, klawisze, strony internetowe</td></tr>
<tr><td>Programy</td><td>nazwy ze średnim użyciem; w trybie szkolnym tylko grupy (przeglądarki, gry, biuro)</td><td class="n">tytuły okien, dokumenty, nazwy Twoich plików</td></tr>
<tr><td>Inwentarz</td><td>procesor, RAM, rodzaj i rozmiar dysku, rocznik</td><td class="n">nic o ludziach, którzy używają komputera</td></tr>
<tr><td>Praca adminów</td><td>wzięte problemy i komentarze, przeglądy, zmiany ustawień, logowania</td><td class="n">cokolwiek o uczniach czy pracownikach</td></tr>
</tbody></table></div>

<h2 id="people">Czy to dane osobowe?</h2>
<p>Odczyty sprzętu dotyczą maszyn. Mimo to komputer należący do jednej osoby, nazwa w rodzaju „Anna-laptop” albo adres w sieci mogą sprawić, że wpis odnosi się do kogoś, a komentarze i logowania samych adminów są ich danymi osobowymi. Nie udajemy, że jest inaczej. Dlatego Central trzyma krótką listę, pozwala skrócić przechowywanie, ma tryb szkolny dla programów i zapisuje dostęp, a decyzja o podstawie prawnej zostaje przy szkole albo firmie.</p>

<h2 id="keep">Przechowywanie i usuwanie</h2>
<ul>
<li>Przechowywanie przez 7, 30, 90 (domyślnie), 180 albo 365 dni, z szacunkiem zajętego miejsca. {st("demo", "pl")}</li>
<li>Usunięte dashboardy czekają 30 dni w koszu, żeby pomyłkę dało się cofnąć; potem znikają. {st("demo", "pl")}</li>
<li>Gdy licencja się kończy, nic nie jest usuwane: historia zostaje na Twoim komputerze (<a href="/central/plan/index_pl.html#licence">plan</a>). {st("now", "pl")}</li>
</ul>

<h2 id="roles">Role i dzienniki</h2>
<ul>
<li><b>Admin</b>: paruje komputery, zmienia ustawienia, widzi wszystko. Hasło co najmniej 10 znaków, zapisane jako PBKDF2. {st("demo", "pl")}</li>
<li><b>Podgląd</b>, na przykład nauczyciel: tylko przydzielone sale, nic do zmiany; do 20 użytkowników. {st("demo", "pl")} Każdy użytkownik loguje się swoją nazwą {st("demo", "pl")}; z innego komputera przez https jest to {st("written", "pl")}.</li>
<li><b>Dzienniki</b>: zmiany ustawień (kto, kiedy, stara i nowa wartość), logowania oraz problemy z tym, kto je wziął. {st("demo", "pl")} Dziennik dostępu, kto oglądał który komputer, jest {st("plan", "pl")}.</li>
<li><b>Windows Hello</b> albo klucz bezpieczeństwa dla admina: {st("written", "pl")} (<a href="/central/features/hello/index_pl.html">logowanie przez Windows Hello</a>)</li>
</ul>
{try_demo("pl", "account", "Otwórz w demie Twoje konto: użytkownicy i role, dziennik sesji i „Zobacz jako”.")}

<h2 id="dpo">Pakiet dla IOD</h2>
<p><b>Polityka prywatności Centrala i pakiet dla IOD powstaną przed pilotażem na prawdziwych komputerach.</b> Polityka prywatności na tej stronie dotyczy tylko PC Workmana dla jednego komputera.</p>
<p>Planowany w wersji 1 {st("plan", "pl")}, pisany dla dyrektora i inspektora ochrony danych: lista zbieranych danych (tabela wyżej), wzór klauzuli informacyjnej dla uczniów, rodziców i pracowników, szablon oceny skutków dla ochrony danych z art. 35 RODO oraz domyślny okres przechowywania do skrócenia. Czy szkoła potrzebuje oceny skutków albo umowy powierzenia, zależy od jej sytuacji; pakiet daje fakty, decyduje szkoła.</p>
<p>Dlaczego to ważne: w 2026 roku UODO ukarał szkołę na 52 511 zł za kamery w salach lekcyjnych bez podstawy prawnej i bez analizy ryzyka (<a href="https://www.prawo.pl/szkoly-i-uczelnie/uodo-szkola-ukarana-za-monitoring-w-salach-lekcyjnych,1557823.html" target="_blank" rel="noopener">Prawo.pl</a>). Central patrzy na sprzęt, nie na ludzi, i daje IOD dokumenty od razu.</p>

<h2 id="not">Czego nie twierdzimy</h2>
<p>Nie piszemy „zgodny z RODO” ani „certyfikowany”: zgodność wynika ze sposobu, w jaki szkoła albo firma używa narzędzia, a nie jest cechą programu. Nie twierdzimy też niczego o ustawie o krajowym systemie cyberbezpieczeństwa ani o NIS2, dopóki nie sprawdzimy, jak dotyczą szkół.</p>
""",
        "faq": [
            ("Czy PC Workman Central jest zgodny z RODO?", "Nie używamy tego sformułowania: zgodność zależy od tego, jak szkoła albo firma korzysta z narzędzia. Central jest do tego zaprojektowany: tylko dane sprzętu, trzymane w Twojej sieci, okres przechowywania do wyboru, role i dzienniki oraz pakiet dla IOD (planowany) z listą danych i wzorami."),
            ("Jak długo Central trzyma dane?", "Tak długo, jak wybierze admin: 7, 30, 90, 180 albo 365 dni; domyślnie 90. Central pokazuje szacunek zajętego miejsca."),
            ("Czy nauczyciele widzą nawzajem swoje sale?", "Nie. Osoba z podglądem widzi tylko sale przydzielone przez admina i niczego nie zmienia."),
            ("Kto jest administratorem danych?", "Szkoła albo firma, która uruchamia Central. HCK Labs nie dostaje żadnych danych floty; jedyne połączenie, które Central sam wykonuje na zewnątrz, to opcjonalna comiesięczna linia licencji, a maile z alertami idą przez serwer poczty szkoły tylko wtedy, gdy admin je włączy."),
        ],
        "related": [("/central/security/index_pl.html", "Bezpieczeństwo Centrala: przegląd"), ("/guides/monitor-school-office-pcs-without-spying/index_pl.html", "Monitoring komputerów w szkole i biurze bez szpiegowania"),
                    ("/central/features/teacher-view/index_pl.html", "Widok nauczyciela: jedna sala, tylko podgląd")],
    },
}


# ── /central/security/report/ ──────────────────────────────────────────────

REPORT = {
    "slug": "security/report", "parents": ["security"], "date": D,
    "en": {
        "title": "Report a Vulnerability in PC Workman Central",
        "crumb": "Report a vulnerability",
        "desc": "How to report a security problem in PC Workman Central or PC Workman: GitHub private reporting or e-mail, an answer within 72 hours, credit for the finder.",
        "badge": "Security &middot; Reporting",
        "h1": "Report a vulnerability in PC Workman Central",
        "tagline": "Found a way to make Central or PC Workman do something it should not? Here is where to write and what happens next.",
        "applies": "PC Workman Central (the preview) and PC Workman",
        "summary": ("Security problems in PC Workman Central and PC Workman are reported the same way: through GitHub's private vulnerability reporting or by e-mail to firmuga.marcin.s@gmail.com. "
                    "You get an acknowledgement within 72 hours, from the author himself, because the project is run by one person. "
                    "Please give us a reasonable time to fix the problem before you publish it; you are credited unless you ask not to be. "
                    "The contact is also in the security.txt file of this site, as RFC 9116 describes."),
        "body": """
<h2 id="where">Where to write</h2>
<ul>
<li><b>GitHub private vulnerability reporting</b> (preferred): <a href="https://github.com/HuckleR2003/PC_Workman_HCK/security/advisories/new" target="_blank" rel="noopener">report a vulnerability</a>. Only the author sees it.</li>
<li><b>E-mail:</b> <a href="mailto:firmuga.marcin.s@gmail.com?subject=%5BSECURITY%5D%20PC%20Workman%20Central">firmuga.marcin.s@gmail.com</a>, subject starting with <code>[SECURITY]</code>.</li>
<li><b>Machine-readable:</b> <a href="/.well-known/security.txt">/.well-known/security.txt</a> (RFC 9116).</li>
</ul>

<h2 id="scope">What is in scope</h2>
<ul>
<li>the Central demo and its code: the local server, the pages, import of files;</li>
<li>this website, including <a href="/central/demo/">the demo in the browser</a>;</li>
<li>PC Workman releases, as described in its <a href="https://github.com/HuckleR2003/PC_Workman_HCK/blob/main/SECURITY.md" target="_blank" rel="noopener">SECURITY.md</a>.</li>
</ul>
<p>The demo runs on simulated data and has a test licence key on purpose: finding the key is not a vulnerability.</p>

<h2 id="next">What happens next</h2>
<ol class="ct-steps">
<li><b>Within 72 hours:</b> an acknowledgement, and a first view of how serious it is.</li>
<li><b>A fix</b>, as soon as the author can make it safely; you hear when it is ready.</li>
<li><b>Credit</b> in the release notes, unless you prefer to stay anonymous.</li>
</ol>
<p>There is no bug bounty: Central is built by one person. There is gratitude, a public thank you, and a fix.</p>
""",
        "related": [("/central/security/", "Central security: the overview"), ("/SECURITY_report.html", "PC Workman security centre"), ("/trust/", "Trust and transparency")],
    },
    "pl": {
        "title": "Zgłoś podatność w PC Workman Central",
        "crumb": "Zgłoś podatność",
        "desc": "Jak zgłosić problem bezpieczeństwa w PC Workman Central albo PC Workmanie: prywatne zgłoszenie na GitHubie lub e-mail, odpowiedź w 72 godziny.",
        "badge": "Bezpieczeństwo &middot; Zgłoszenia",
        "h1": "Zgłoś podatność w PC Workman Central",
        "tagline": "Znalazłeś sposób, żeby Central albo PC Workman zrobił coś, czego nie powinien? Tu jest to, gdzie pisać i co dzieje się dalej.",
        "applies": "PC Workman Central (podgląd) i PC Workman",
        "summary": ("Problemy bezpieczeństwa w PC Workman Central i PC Workmanie zgłasza się tak samo: przez prywatne zgłaszanie podatności na GitHubie albo e-mailem na firmuga.marcin.s@gmail.com. "
                    "Potwierdzenie dostajesz w ciągu 72 godzin, od samego autora, bo projekt prowadzi jedna osoba. "
                    "Daj nam rozsądny czas na poprawkę, zanim opublikujesz problem; zostaniesz wymieniony z nazwy, chyba że wolisz inaczej. "
                    "Kontakt jest też w pliku security.txt tej strony, zgodnie z RFC 9116."),
        "body": """
<h2 id="where">Gdzie pisać</h2>
<ul>
<li><b>Prywatne zgłaszanie podatności na GitHubie</b> (preferowane): <a href="https://github.com/HuckleR2003/PC_Workman_HCK/security/advisories/new" target="_blank" rel="noopener">zgłoś podatność</a>. Widzi je tylko autor.</li>
<li><b>E-mail:</b> <a href="mailto:firmuga.marcin.s@gmail.com?subject=%5BSECURITY%5D%20PC%20Workman%20Central">firmuga.marcin.s@gmail.com</a>, temat zaczynający się od <code>[SECURITY]</code>.</li>
<li><b>Dla maszyn:</b> <a href="/.well-known/security.txt">/.well-known/security.txt</a> (RFC 9116).</li>
</ul>

<h2 id="scope">Czego to dotyczy</h2>
<ul>
<li>demo Centrala i jego kod: lokalny serwer, strony, import plików;</li>
<li>ta strona internetowa, w tym <a href="/central/demo/index_pl.html">demo w przeglądarce</a>;</li>
<li>wydania PC Workmana, opisane w jego <a href="https://github.com/HuckleR2003/PC_Workman_HCK/blob/main/SECURITY.md" target="_blank" rel="noopener">SECURITY.md</a>.</li>
</ul>
<p>Demo działa na danych symulowanych i celowo ma testowy klucz licencji: znalezienie klucza nie jest podatnością.</p>

<h2 id="next">Co dzieje się dalej</h2>
<ol class="ct-steps">
<li><b>W ciągu 72 godzin:</b> potwierdzenie i pierwsza ocena, jak poważny jest problem.</li>
<li><b>Poprawka</b>, tak szybko, jak autor może ją bezpiecznie zrobić; dostajesz informację, gdy jest gotowa.</li>
<li><b>Podziękowanie z nazwy</b> w opisie wydania, chyba że wolisz zostać anonimowy.</li>
</ol>
<p>Nie ma programu nagród za błędy: Central tworzy jedna osoba. Jest wdzięczność, publiczne podziękowanie i poprawka.</p>
""",
        "related": [("/central/security/index_pl.html", "Bezpieczeństwo Centrala: przegląd"), ("/SECURITY_report_pl.html", "Centrum bezpieczeństwa PC Workmana"), ("/trust/index_pl.html", "Zaufanie i jawność")],
    },
}

PAGES = [HUB, LICENCE, AGENT, NETWORK, DATA, REPORT]
