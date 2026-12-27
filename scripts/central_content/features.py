"""The gems of PC Workman Central: one page each, plus /central/features/ that lists them.

Everything described as working is in the demo (simulated PCs); parts for real PCs say "written and tested".
Screenshots: docs/assets/images/central/ (from the demo package, and demo_* taken from the demo on this site)."""

from . import pearl_texts, pearls
from .common import DATE, IMG, shot, st, taught_cta, try_demo, u

D = DATE

# slug, route in the demo, card image, (en title, pl title), (en line, pl line)
GEMS = [
    ("honeycomb", "dashboard", "03_main_dashboard_en.webp",
     ("The honeycomb, each PC's normal and its twins", "Plaster miodu, norma każdego PC i jego bliźniaki"),
     ("One hexagon per PC, judged against itself and against identical machines.", "Jeden sześciokąt na komputer, oceniany względem siebie i identycznych maszyn.")),
    ("dashboards", "dashboards", "demo_dash_en.webp",
     ("Dashboards and your own categories", "Dashboardy i własne kategorie"),
     ("Built-in views, your own groups of PCs, and categories in the sidebar.", "Wbudowane widoki, własne grupy komputerów i kategorie w menu.")),
    ("templates", "templates", "15_templates_en.webp",
     ("Templates and Duplicate", "Szablony i Duplikuj"),
     ("Six ready layouts; built-in items never change, Duplicate makes them yours.", "Sześć gotowych układów; wbudowane elementy się nie zmieniają, Duplikuj robi z nich Twoje.")),
    ("reports", "reports", "09_reports_en.webp",
     ("Reviews, reports and Auto Report", "Przeglądy, raporty i Auto Report"),
     ("A regular look with one click, a 120-day map and a one-page report for the head.", "Regularny przegląd jednym kliknięciem, mapa 120 dni i raport na jedną stronę dla dyrekcji.")),
    ("problems", "problems", "08_problems_en.webp",
     ("Problems that do not flap", "Problemy, które nie migają"),
     ("A problem opens only when it lasts and closes only when it stays fixed.", "Problem otwiera się, gdy trwa, i zamyka, gdy naprawa się trzyma.")),
    ("maintenance", "rooms", "demo_rooms_en.webp",
     ("Maintenance windows", "Okna serwisowe"),
     ("Holidays, repairs and exam days without a flood of false alarms.", "Ferie, remonty i dni egzaminów bez lawiny fałszywych alarmów.")),
    ("fleet-center", "fleet", "05_fleet_center_en.webp",
     ("Fleet Center and the inventory", "Centrum floty i inwentarz"),
     ("The list behind every colour, an inventory in one table, CSV for the office.", "Lista za każdym kolorem, inwentarz w jednej tabeli, CSV dla sekretariatu.")),
    ("teacher-view", "dashboard", "24_nauczyciel_widok_pl.webp",
     ("The teacher's view", "Widok nauczyciela"),
     ("One room, read only: a teacher sees their PCs and cannot change anything.", "Jedna sala, tylko podgląd: nauczyciel widzi swoje komputery i niczego nie zmienia.")),
    ("support", "support", "demo_support_en.webp",
     ("HCK Labs support inside Central", "Wsparcie HCK Labs w Centralu"),
     ("Write from the program, with diagnostics you see in full before sending.", "Pisz z programu, z diagnostyką, którą widzisz w całości przed wysłaniem.")),
]


def cards(lang: str, skip: str = "") -> str:
    i = 0 if lang == "en" else 1
    out = []
    for slug, _, img, title, line in GEMS:
        if slug == skip:
            continue
        if lang == "pl":
            img = img.replace("_en.webp", "_pl.webp").replace("03_main_dashboard_pl", "12_main_dashboard_pl").replace("15_templates_pl", "18_szablony_pl") \
                     .replace("09_reports_pl", "17_raporty_pl").replace("08_problems_pl", "demo_problems_pl").replace("05_fleet_center_pl", "14_centrum_floty_pl")
        out.append(f'<a class="ct-gem" href="{u("features/" + slug, lang)}"><img src="{IMG}{img}" alt="" width="1280" height="720" loading="lazy" decoding="async">'
                   f'<div><b>{title[i]}</b><span>{line[i]}</span></div></a>')
    return '<div class="ct-gems">' + "".join(out) + "</div>"


# which lesson of /central/what-pc-workman-taught-us/ each page links to ("" = the whole page)
LESSON_OF = {"honeycomb": "lesson-normal", "dashboards": "evolution", "templates": "evolution", "reports": "",
             "problems": "lesson-alerts", "maintenance": "lesson-alerts", "fleet-center": "lesson-measured",
             "teacher-view": "lesson-looks-only", "support": "lesson-honesty"}


def gem(slug, en, pl, parents=("features",)):
    for lang, L in (("en", en), ("pl", pl)):
        L["body"] = L["body"].rstrip() + "\n" + taught_cta(lang, LESSON_OF.get(slug, "")) + "\n"
    return {"slug": "features/" + slug, "parents": list(parents), "date": D, "legend": True, "en": en, "pl": pl}


REL_EN = lambda *x: [(u("features", "en"), "All features of PC Workman Central"), (u("demo", "en"), "Try the demo in your browser")] + list(x)
REL_PL = lambda *x: [(u("features", "pl"), "Wszystkie funkcje PC Workman Central"), (u("demo", "pl"), "Wypróbuj demo w przeglądarce")] + list(x)

# ── /central/features/ ─────────────────────────────────────────────────────

HUB = {
    "slug": "features", "date": D, "type": "CollectionPage",
    "en": {
        "title": "PC Workman Central Features: What the Preview Can Do",
        "crumb": "Features",
        "desc": "The features of PC Workman Central, each with a screenshot and a link into the demo: the honeycomb, dashboards, templates, reports, problems and more.",
        "badge": "Features &middot; Preview",
        "h1": "PC Workman Central features, one by one",
        "tagline": "Nine parts of Central worth a closer look, each with a screenshot, an honest status and a link straight into that page of the demo.",
        "summary": ("PC Workman Central shows the hardware health of a whole school or office on one screen and turns it into a short list of things to do. "
                    "The preview already has the honeycomb of PCs, dashboards and categories, templates, regular reviews with reports, problems that do not flap, maintenance windows, Fleet Center with an inventory, the teacher's view and a support window. "
                    "All of it runs in the demo on simulated PCs, in your browser. "
                    "What depends on real PCs, such as the agent, pairing, https and real e-mail, is marked as simulated in the demo, with the real code written and tested."),
        "body": f"""
<h2 id="gems">Nine parts worth a closer look</h2>
{cards("en")}
{try_demo("en", "dashboard", "Or start with the Main Dashboard and click around. Simulated data, nothing to install.")}
<h2 id="more">Also in the preview</h2>
<ul>
<li><b>Sites:</b> this school and four simulated sites, each with its own fleet, rooms and problems, on one map. {st("demo", "en")}</li>
<li><b>The outbox:</b> every e-mail Central would send, with its way: queued, sending, delivered, or failed with a Retry. Delivery is simulated. {st("demo", "en")}</li>
<li><b>Thresholds that inherit:</b> the whole fleet, then a room, then one PC; the PC page says where each threshold comes from. {st("demo", "en")}</li>
<li><b>First setup:</b> Quick (three questions) or Step by step, with a summary before saving. {st("demo", "en")}</li>
<li><b>Search</b> with Ctrl K across PCs, problems, pages, dashboards, rooms and sites; English and Polish everywhere. {st("demo", "en")}</li>
</ul>
<h2 id="pages">Every feature page</h2>
{pearls.hub_cards("en", pearl_texts.TEXT, skip=("dashboards", "problems", "reports"))}
<h2 id="planned">Written, waiting for real PCs</h2>
<p>The agent on each PC, pairing, the installer package (MSI), the https certificate, Windows Hello and real e-mail. Their real code is written and covered by tests, but it cannot be shown honestly with simulated data, so the demo simulates them and says so.</p>
{pearls.status_section("en", pearl_texts.TEXT)}
""",
        "related": [(u("", "en"), "PC Workman Central: overview"), (u("security", "en"), "Central security"), (u("history", "en"), "Where Central comes from")],
    },
    "pl": {
        "title": "Funkcje PC Workman Central: co potrafi podgląd",
        "crumb": "Funkcje",
        "desc": "Funkcje PC Workman Central, każda ze zrzutem i linkiem do dema: plaster miodu, dashboardy, szablony, raporty, problemy i więcej.",
        "badge": "Funkcje &middot; Podgląd",
        "h1": "Funkcje PC Workman Central, jedna po drugiej",
        "tagline": "Dziewięć części Centrala wartych bliższego spojrzenia, każda ze zrzutem, uczciwym stanem i linkiem prosto do tej strony dema.",
        "summary": ("PC Workman Central pokazuje zdrowie sprzętu całej szkoły albo biura na jednym ekranie i zamienia je w krótką listę rzeczy do zrobienia. "
                    "Podgląd ma już plaster miodu komputerów, dashboardy i kategorie, szablony, regularne przeglądy z raportami, problemy, które nie migają, okna serwisowe, Centrum floty z inwentarzem, widok nauczyciela i okno wsparcia. "
                    "Wszystko to działa w demie na symulowanych komputerach, w Twojej przeglądarce. "
                    "To, co zależy od prawdziwych komputerów, jak agent, parowanie, https i prawdziwa poczta, jest oznaczone jako symulacja w demie, z prawdziwym kodem napisanym i przetestowanym."),
        "body": f"""
<h2 id="gems">Dziewięć części wartych bliższego spojrzenia</h2>
{cards("pl")}
{try_demo("pl", "dashboard", "Albo zacznij od Przeglądu i poklikaj. Dane symulowane, nic do instalowania.")}
<h2 id="more">Też w podglądzie</h2>
<ul>
<li><b>Lokalizacje:</b> ta szkoła i cztery symulowane placówki, każda z własną flotą, salami i problemami, na jednej mapie. {st("demo", "pl")}</li>
<li><b>Skrzynka nadawcza:</b> każdy e-mail, który Central by wysłał, z jego drogą: w kolejce, wysyłanie, doręczony albo błąd z przyciskiem Ponów. Doręczenie jest symulowane. {st("demo", "pl")}</li>
<li><b>Progi, które się dziedziczą:</b> cała flota, potem sala, potem jeden komputer; strona komputera mówi, skąd pochodzi każdy próg. {st("demo", "pl")}</li>
<li><b>Pierwsza konfiguracja:</b> Szybko (trzy pytania) albo Krok po kroku, z podsumowaniem przed zapisem. {st("demo", "pl")}</li>
<li><b>Wyszukiwarka</b> pod Ctrl K po komputerach, problemach, stronach, dashboardach, salach i placówkach; polski i angielski wszędzie. {st("demo", "pl")}</li>
</ul>
<h2 id="pages">Każda strona funkcji</h2>
{pearls.hub_cards("pl", pearl_texts.TEXT, skip=("dashboards", "problems", "reports"))}
<h2 id="planned">Napisane, czekają na prawdziwe komputery</h2>
<p>Agent na każdym komputerze, parowanie, paczka instalacyjna (MSI), certyfikat https, Windows Hello i prawdziwa poczta. Ich prawdziwy kod jest napisany i pokryty testami, ale nie da się go uczciwie pokazać na danych symulowanych, więc demo je symuluje i o tym mówi.</p>
{pearls.status_section("pl", pearl_texts.TEXT)}
""",
        "related": [(u("", "pl"), "PC Workman Central: przegląd"), (u("security", "pl"), "Bezpieczeństwo Centrala"), (u("history", "pl"), "Skąd się wziął Central")],
    },
}

# ── the nine gems ──────────────────────────────────────────────────────────

HONEYCOMB = gem("honeycomb", {
    "title": "The Honeycomb: Each PC Against Its Own Normal and Its Twins",
    "crumb": "The honeycomb and the normal",
    "desc": "PC Workman Central draws every PC as one hexagon and judges it against its own normal and against identical PCs in the same room, not one fixed limit.",
    "badge": "Feature &middot; Main Dashboard",
    "h1": "The honeycomb: every PC against its own normal, and against its twins",
    "tagline": "The Main Dashboard shows the whole fleet as a honeycomb. The colour of each hexagon does not come from one fixed limit for everyone, but from that PC's own normal and from the identical machines next to it.",
    "summary": ("The Main Dashboard of PC Workman Central draws every PC as one hexagon, coloured by its hardware health and refreshed every two seconds. "
                "Each PC is compared with its own normal, what is usual for that one machine, so an old warm PC is not red just for being old. "
                "It is also compared with its twins, PCs of the same model in the same room, because one that runs much hotter than identical machines doing the same work is worth a look. "
                "In the demo the normal and the readings are simulated. The agent that brings the real readings is written and tested, waiting for first tests on real PCs."),
    "body": f"""
{shot("03_main_dashboard_en.webp", "The Main Dashboard of PC Workman Central: a honeycomb of 42 PCs coloured green, amber and red, with Needs you today and a map", "The Main Dashboard in the demo. Every hexagon is one PC. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>One hexagon per PC</b>, green, amber or red, grey when switched off; a click opens the reason. {st("demo", "en")}</li>
<li><b>Next to it:</b> what needs you today, what changed since your last visit, highlighted reports and a small map of your sites. {st("demo", "en")}</li>
<li><b>Learning the normal:</b> a newly paired PC learns for seven days, and alarms that depend on its normal stay silent until then. {st("demo", "en")}</li>
<li><b>Twins:</b> DeepMonitor compares models side by side (from five PCs of a model), and Fleet Center has a tab with the PCs that stand out from their room. {st("demo", "en")}</li>
<li><b>The agent</b> that reports each PC's real readings to Central. {st("written", "en")} The real normal of each PC, calculated from that history: {st("plan", "en")}</li>
</ul>
{try_demo("en", "dashboard")}
<h2 id="why">Why it matters</h2>
<p>A computer lab usually has twenty identical PCs. If one of them runs 12 &deg;C hotter than the rest during the same lesson, that is not a hot day: it is dust or dried paste, and no fixed threshold catches it as early. The opposite is also true: an old PC that has always been warm should not be red every morning. Comparing each PC with itself and with its twins removes most false alarms before they reach you.</p>
<h2 id="origin">Where it comes from</h2>
<p>The idea of a normal per machine was built and tested first in <a href="/features/deepmonitor/">DeepMonitor</a> and <a href="/features/learning/">Monitoring &amp; Learning</a> in PC Workman: normal temperatures learned per workload, readings from broken sensors rejected. Central applies the same idea to every seat, and adds the one thing a single PC cannot do: compare itself with its twins.</p>
""",
    "faq": [
        ("How does PC Workman Central decide that a PC needs attention?", "It compares the PC with its own normal and with its twins (same model, same room), and with the thresholds you set. A reading must last a few minutes before it becomes a problem."),
        ("Does a new PC trigger alarms on day one?", "No. A new PC learns its normal for seven days, and alarms based on the normal stay silent during that time."),
    ],
    "related": REL_EN((u("features/problems", "en"), "Problems that do not flap"), ("/features/deepmonitor/", "DeepMonitor in PC Workman")),
}, {
    "title": "Plaster miodu: każdy PC względem własnej normy i bliźniaków",
    "crumb": "Plaster miodu i norma",
    "desc": "PC Workman Central rysuje każdy komputer jako jeden sześciokąt i ocenia go względem jego własnej normy i identycznych komputerów w tej samej sali.",
    "badge": "Funkcja &middot; Przegląd",
    "h1": "Plaster miodu: każdy komputer względem własnej normy i swoich bliźniaków",
    "tagline": "Przegląd pokazuje całą flotę jako plaster miodu. Kolor sześciokąta nie wynika z jednego progu dla wszystkich, tylko z normy tego komputera i z identycznych maszyn obok.",
    "summary": ("Przegląd w PC Workman Central rysuje każdy komputer jako jeden sześciokąt w kolorze zdrowia jego sprzętu, odświeżany co dwie sekundy. "
                "Każdy komputer jest porównywany z własną normą, czyli tym, co zwykłe dla tej jednej maszyny, więc stary, ciepły komputer nie świeci na czerwono tylko dlatego, że jest stary. "
                "Jest też porównywany z bliźniakami, komputerami tego samego modelu w tej samej sali, bo ten, który przy tej samej pracy grzeje się dużo bardziej od identycznych maszyn, jest wart uwagi. "
                "W demie norma i odczyty są symulowane. Agent, który przyniesie prawdziwe odczyty, jest napisany i przetestowany, czeka na pierwsze testy na prawdziwych komputerach."),
    "body": f"""
{shot("12_main_dashboard_pl.webp", "Przegląd PC Workman Central: plaster miodu 42 komputerów w kolorach zielonym, żółtym i czerwonym, z listą Na dziś i mapą", "Przegląd w demie. Każdy sześciokąt to jeden komputer. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Jeden sześciokąt na komputer</b>, zielony, żółty albo czerwony, szary, gdy wyłączony; kliknięcie pokazuje powód. {st("demo", "pl")}</li>
<li><b>Obok:</b> co czeka na Ciebie dziś, co zmieniło się od ostatniej wizyty, wyróżnione raporty i mała mapa placówek. {st("demo", "pl")}</li>
<li><b>Nauka normy:</b> nowo sparowany komputer uczy się przez siedem dni, a alarmy zależne od normy do tego czasu milczą. {st("demo", "pl")}</li>
<li><b>Bliźniaki:</b> DeepMonitor zestawia modele obok siebie (od pięciu komputerów modelu), a Centrum floty ma zakładkę z komputerami, które odstają od swojej sali. {st("demo", "pl")}</li>
<li><b>Agent</b>, który wysyła do Centrala prawdziwe odczyty każdego komputera. {st("written", "pl")} Prawdziwa norma każdego komputera, liczona z tej historii: {st("plan", "pl")}</li>
</ul>
{try_demo("pl", "dashboard")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Pracownia komputerowa ma zwykle dwadzieścia identycznych komputerów. Jeśli jeden z nich na tej samej lekcji jest o 12 &deg;C cieplejszy od reszty, to nie upał: to kurz albo zaschnięta pasta, i żaden stały próg nie złapie tego tak wcześnie. Działa to też w drugą stronę: stary komputer, który zawsze był ciepły, nie powinien świecić na czerwono każdego ranka. Porównanie każdego komputera z nim samym i z bliźniakami usuwa większość fałszywych alarmów, zanim do Ciebie dotrą.</p>
<h2 id="origin">Skąd to się wzięło</h2>
<p>Pomysł normy dla każdej maszyny powstał i był sprawdzany najpierw w <a href="/features/deepmonitor/index_pl.html">DeepMonitorze</a> i w <a href="/features/learning/index_pl.html">Monitorowaniu i nauce</a> w PC Workmanie: normalne temperatury uczone dla każdego obciążenia, odczyty z popsutych czujników odrzucane. Central stosuje ten sam pomysł na każdym stanowisku i dodaje jedyną rzecz, której pojedynczy komputer nie zrobi: porównanie z bliźniakami.</p>
""",
    "faq": [
        ("Jak PC Workman Central decyduje, że komputer wymaga uwagi?", "Porównuje komputer z jego własną normą i z bliźniakami (ten sam model, ta sama sala) oraz z progami, które ustawisz. Odczyt musi potrwać kilka minut, zanim stanie się problemem."),
        ("Czy nowy komputer wywołuje alarmy pierwszego dnia?", "Nie. Nowy komputer uczy się normy przez siedem dni, a alarmy oparte na normie w tym czasie milczą."),
    ],
    "related": REL_PL((u("features/problems", "pl"), "Problemy, które nie migają"), ("/features/deepmonitor/index_pl.html", "DeepMonitor w PC Workmanie")),
})

DASHBOARDS = gem("dashboards", {
    "title": "Central Dashboards and Your Own Categories",
    "crumb": "Dashboards and categories",
    "desc": "Five built-in dashboards, your own groups of PCs by room, model, tag or rule, eleven widgets, and categories that live in the sidebar of PC Workman Central.",
    "badge": "Feature &middot; Dashboards",
    "h1": "Dashboards and your own categories",
    "tagline": "A school wants temperatures and drives; an office wants uptime and problems. Central has five ready dashboards, and you make your own from any group of PCs.",
    "summary": ("PC Workman Central has five built-in dashboards (fleet quality, performance, temperatures, problems, availability), which stay as they are, and dashboards of your own. "
                "Your own dashboard is a group of PCs picked by room, type, model, tag, name or a rule such as \"drive 80% full\", with the widgets you choose out of eleven. "
                "A dashboard can become a category of its own in the sidebar, with an icon and an optional regular review. "
                "All of it works in the demo, and a deleted dashboard waits 30 days in a bin."),
    "body": f"""
{shot("demo_dash_en.webp", "Dashboards in the PC Workman Central demo: five built-in dashboard types, My dashboards and the Fleet quality widgets", "Dashboards in the demo on this site. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>Five built-in dashboards</b>, read only: fleet quality (the default), performance, temperatures, problems, availability. {st("demo", "en")}</li>
<li><b>Your own dashboards:</b> pick PCs in five ways (by hand, by room, by type or model, by tag, by a rule) with a live preview map, and the widgets in your order. {st("demo", "en")}</li>
<li><b>Categories:</b> a dashboard placed in the sidebar with its own icon, up to eight, optionally with a review rhythm. {st("demo", "en")}</li>
<li><b>Safe changes:</b> deleting asks first, and deleted or replaced dashboards wait 30 days in a bin with Restore. {st("demo", "en")}</li>
</ul>
{try_demo("en", "dashboards")}
<h2 id="why">Why it matters</h2>
<p>Nobody needs everything on one screen. A teacher responsible for Lab 2 wants Lab 2. An office manager wants the PCs with HDD drives that will soon slow everyone down. A category in the sidebar turns such a question into one click every morning.</p>
<h2 id="origin">Where it comes from</h2>
<p>PC Workman has had a dashboard and charts for one PC for a long time (<a href="/features/time-travel/">Activity Memory</a>, the main dashboard rebuilt in <a href="/features/pc-workman-2-0/">2.0.0</a>). Central takes the same habit, a few clear widgets instead of a wall of numbers, to a group of PCs.</p>
""",
    "faq": [
        ("Can I change the built-in dashboards?", "No, they stay as they are. Duplicate makes your own copy that you can change freely."),
        ("How do I make a dashboard for one room?", "New dashboard, pick the PCs by room, choose widgets, save. You can also put it in the sidebar as a category."),
    ],
    "related": REL_EN((u("features/templates", "en"), "Templates and Duplicate")),
}, {
    "title": "Dashboardy i własne kategorie w Centralu",
    "crumb": "Dashboardy i kategorie",
    "desc": "Pięć wbudowanych dashboardów, własne grupy komputerów według sali, modelu, znacznika albo reguły, jedenaście widgetów i kategorie w menu PC Workman Central.",
    "badge": "Funkcja &middot; Dashboardy",
    "h1": "Dashboardy i własne kategorie",
    "tagline": "Szkoła chce temperatur i dysków, biuro chce czasu pracy i problemów. Central ma pięć gotowych dashboardów, a własne robisz z dowolnej grupy komputerów.",
    "summary": ("PC Workman Central ma pięć wbudowanych dashboardów (jakość floty, wydajność, temperatury, problemy, dostępność), które się nie zmieniają, oraz dashboardy Twoje. "
                "Własny dashboard to grupa komputerów wybrana według sali, rodzaju, modelu, znacznika, nazwy albo reguły w rodzaju „dysk zajęty w 80%”, z widgetami wybranymi spośród jedenastu. "
                "Dashboard może stać się osobną kategorią w menu, z ikoną i opcjonalnym regularnym przeglądem. "
                "Wszystko to działa w demie, a usunięty dashboard czeka 30 dni w koszu."),
    "body": f"""
{shot("demo_dash_pl.webp", "Dashboardy w demie PC Workman Central: pięć rodzajów wbudowanych dashboardów, Moje dashboardy i widgety jakości floty", "Dashboardy w demie na tej stronie. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Pięć wbudowanych dashboardów</b>, tylko do odczytu: jakość floty (domyślny), wydajność, temperatury, problemy, dostępność. {st("demo", "pl")}</li>
<li><b>Własne dashboardy:</b> wybór komputerów na pięć sposobów (ręcznie, według sali, rodzaju albo modelu, znacznika, reguły) z mapą podglądu na żywo i widgetami w Twojej kolejności. {st("demo", "pl")}</li>
<li><b>Kategorie:</b> dashboard umieszczony w menu z własną ikoną, do ośmiu, opcjonalnie z rytmem przeglądu. {st("demo", "pl")}</li>
<li><b>Bezpieczne zmiany:</b> usuwanie pyta najpierw, a usunięte albo zastąpione dashboardy czekają 30 dni w koszu z przyciskiem Przywróć. {st("demo", "pl")}</li>
</ul>
{try_demo("pl", "dashboards")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Nikt nie potrzebuje wszystkiego na jednym ekranie. Nauczyciel odpowiedzialny za salę 2 chce salę 2. Kierownik biura chce komputery z dyskami HDD, które zaraz wszystkich spowolnią. Kategoria w menu zamienia takie pytanie w jedno kliknięcie każdego ranka.</p>
<h2 id="origin">Skąd to się wzięło</h2>
<p>PC Workman od dawna ma dashboard i wykresy dla jednego komputera (<a href="/features/time-travel/index_pl.html">Pamięć aktywności</a>, główny dashboard przebudowany w <a href="/features/pc-workman-2-0/index_pl.html">2.0.0</a>). Central przenosi ten sam nawyk, kilka czytelnych widgetów zamiast ściany liczb, na grupę komputerów.</p>
""",
    "faq": [
        ("Czy mogę zmienić wbudowane dashboardy?", "Nie, zostają takie, jakie są. Duplikuj robi Twoją kopię, którą zmienisz dowolnie."),
        ("Jak zrobić dashboard dla jednej sali?", "Nowy dashboard, wybierz komputery według sali, wybierz widgety, zapisz. Możesz go też umieścić w menu jako kategorię."),
    ],
    "related": REL_PL((u("features/templates", "pl"), "Szablony i Duplikuj")),
})

TEMPLATES = gem("templates", {
    "title": "Central Templates, Duplicate, Import and Export",
    "crumb": "Templates and Duplicate",
    "desc": "Six ready templates with a live preview, Duplicate for every built-in item, and import and export of dashboards as checked JSON files in PC Workman Central.",
    "badge": "Feature &middot; Templates",
    "h1": "Templates and Duplicate: start from something good, never break the original",
    "tagline": "Six ready layouts for common situations, a Duplicate button on everything built in, and files you can pass to another school, checked before anything is added.",
    "summary": ("PC Workman Central has six templates for common situations: server room, computer lab, office and teachers, exam day, hardware age and disks running out. "
                "Each one has a live preview with your own PCs before you use it. "
                "Built-in items never change: Duplicate makes your own copy, so an experiment never breaks the original. "
                "Export saves dashboards and categories as a JSON file, and Import checks a file, shows what it would add and asks about every conflict; a file is only data and Central never runs anything from it."),
    "body": f"""
{shot("15_templates_en.webp", "Templates in PC Workman Central: six template cards with previews", "Templates in the demo. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>Six templates</b>: Server room, Computer lab, Office and teachers, Exam day, Hardware age, Disks running out. {st("demo", "en")}</li>
<li><b>A focus window</b>: a template, a widget or the map, big, with your own PCs; Esc or Back closes it. {st("demo", "en")}</li>
<li><b>Duplicate</b> on every built-in dashboard, page and template: the original stays, the copy is yours. {st("demo", "en")}</li>
<li><b>Import and export</b> of dashboards and categories, with a preview and a choice per conflict: keep both, replace or skip; rooms the file names but your school does not have can be matched to yours. {st("demo", "en")}</li>
<li><b>Safe files:</b> at most 256 KB and 50 items, unknown fields dropped and listed, nothing from a file is ever run. {st("demo", "en")}</li>
</ul>
{shot("16_template_preview_en.webp", "The focus window of a template in PC Workman Central, showing the template with the school's own PCs", "The focus window: a template shown big with your own PCs.")}
{try_demo("en", "templates")}
<h2 id="why">Why it matters</h2>
<p>The first hour with a new tool decides whether it stays. A template gives a good start in one click, and Duplicate removes the fear of breaking something. Files make it possible for one admin to prepare a layout and share it with the next school, without sharing any data about PCs.</p>
""",
    "faq": [
        ("Does an exported file contain data about our PCs?", "It contains the layout: dashboards, categories, groups and widgets. Import checks every file and shows what it would add before anything changes."),
        ("Can an imported file run code?", "No. A file is only data. Central checks its size, depth and fields and never runs anything from it."),
    ],
    "related": REL_EN((u("features/dashboards", "en"), "Dashboards and your own categories")),
}, {
    "title": "Szablony, Duplikuj, import i eksport w Centralu",
    "crumb": "Szablony i Duplikuj",
    "desc": "Sześć gotowych szablonów z podglądem na żywo, Duplikuj przy każdym elemencie wbudowanym oraz import i eksport dashboardów jako sprawdzane pliki JSON.",
    "badge": "Funkcja &middot; Szablony",
    "h1": "Szablony i Duplikuj: zacznij od czegoś dobrego i nigdy nie psuj oryginału",
    "tagline": "Sześć gotowych układów na typowe sytuacje, przycisk Duplikuj przy wszystkim, co wbudowane, i pliki, które przekażesz innej szkole, sprawdzane przed dodaniem czegokolwiek.",
    "summary": ("PC Workman Central ma sześć szablonów na typowe sytuacje: serwerownia, pracownia komputerowa, biuro i pokój nauczycielski, dzień egzaminu, wiek sprzętu i kończące się dyski. "
                "Każdy ma podgląd na żywo z Twoimi komputerami, zanim go użyjesz. "
                "Elementy wbudowane nigdy się nie zmieniają: Duplikuj robi Twoją kopię, więc eksperyment nigdy nie psuje oryginału. "
                "Eksport zapisuje dashboardy i kategorie do pliku JSON, a Import sprawdza plik, pokazuje, co doda, i pyta o każdy konflikt; plik to tylko dane i Central nigdy niczego z niego nie uruchamia."),
    "body": f"""
{shot("18_szablony_pl.webp", "Szablony w PC Workman Central: sześć kart szablonów z podglądem", "Szablony w demie. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Sześć szablonów</b>: Serwerownia, Pracownia komputerowa, Biuro i nauczyciele, Dzień egzaminu, Wiek sprzętu, Kończące się dyski. {st("demo", "pl")}</li>
<li><b>Okno skupienia</b>: szablon, widget albo mapa, w dużym rozmiarze, z Twoimi komputerami; Esc albo Wstecz zamyka. {st("demo", "pl")}</li>
<li><b>Duplikuj</b> przy każdym wbudowanym dashboardzie, stronie i szablonie: oryginał zostaje, kopia jest Twoja. {st("demo", "pl")}</li>
<li><b>Import i eksport</b> dashboardów i kategorii, z podglądem i wyborem przy każdym konflikcie: zostaw oba, zastąp albo pomiń; sale, których Twoja szkoła nie ma, można dopasować do swoich. {st("demo", "pl")}</li>
<li><b>Bezpieczne pliki:</b> najwyżej 256 KB i 50 pozycji, nieznane pola pomijane i wypisane, nic z pliku nie jest uruchamiane. {st("demo", "pl")}</li>
</ul>
{shot("16_template_preview_en.webp", "Okno skupienia szablonu w PC Workman Central, z szablonem na komputerach szkoły (ekran angielski)", "Okno skupienia: szablon w dużym rozmiarze z Twoimi komputerami (ekran po angielsku).")}
{try_demo("pl", "templates")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Pierwsza godzina z nowym narzędziem decyduje, czy zostanie. Szablon daje dobry start jednym kliknięciem, a Duplikuj usuwa strach przed zepsuciem czegoś. Pliki pozwalają jednemu adminowi przygotować układ i przekazać go następnej szkole bez przekazywania jakichkolwiek danych o komputerach.</p>
""",
    "faq": [
        ("Czy wyeksportowany plik zawiera dane o naszych komputerach?", "Zawiera układ: dashboardy, kategorie, grupy i widgety. Import sprawdza każdy plik i pokazuje, co doda, zanim cokolwiek się zmieni."),
        ("Czy importowany plik może uruchomić kod?", "Nie. Plik to tylko dane. Central sprawdza jego rozmiar, głębokość i pola i nigdy niczego z niego nie uruchamia."),
    ],
    "related": REL_PL((u("features/dashboards", "pl"), "Dashboardy i własne kategorie")),
})

REPORTS = gem("reports", {
    "title": "Central Reviews, Reports and Auto Report",
    "crumb": "Reviews and reports",
    "desc": "Regular reviews with one click, a 120-day map of decisions, notification rules with quiet hours and a one-page management report in PC Workman Central.",
    "badge": "Feature &middot; Reports",
    "h1": "Reviews, reports and Auto Report: a regular look that takes seconds",
    "tagline": "Monitoring helps only if someone looks. Central asks for a look at the rhythm you choose, records the decision in one click, and turns a week or a month into one page for the head.",
    "summary": ("PC Workman Central lets you set a review rhythm per page: every 24 hours, every few days, every N hours or on a day of the month. "
                "When a review is due, a bar on the page records the decision in one click: OK, Problem, or with a note that can be highlighted and kept. "
                "Auto Report Support can mark a due review as OK when nothing is wrong, and says so in the history; it can be turned off per page. "
                "Reports show a 120-day map of decisions and a one-page management report, weekly or monthly, for the whole school or one room, to print or save as CSV."),
    "body": f"""
{shot("09_reports_en.webp", "Reports in PC Workman Central: review status, a 120-day map of decisions and the review history", "Reports in the demo. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>A rhythm per page</b>: off, 24 hours, 2, 3 or 7 days, custom hours, or a day of the month; your own dashboards too. {st("demo", "en")}</li>
<li><b>The decision bar</b> on the page: OK, Problem, or With a note; a note can be highlighted and kept for later. {st("demo", "en")}</li>
<li><b>Auto Report Support:</b> when a review is due and nothing is wrong, Central can mark it OK for you, and the history says it did. {st("demo", "en")}</li>
<li><b>A 120-day map</b> with the details of each day, and a history with filters. {st("demo", "en")}</li>
<li><b>Notification rules</b> with quiet hours; messages wait in the outbox. {st("demo", "en")} Real e-mail: {st("written", "en")}</li>
<li><b>The management report</b>: health, what went wrong most often, what was fixed (on its own or by someone), drives near full, PCs worth replacing, regular looks. Print or CSV. {st("demo", "en")}</li>
</ul>
{shot("10_management_report_en.webp", "The management report of PC Workman Central: one page with health, top problems, drives near full and PCs worth replacing", "The management report: one page for the head of the school.", h=867)}
{try_demo("en", "reports")}
<h2 id="why">Why it matters</h2>
<p>A head of a school does not read dashboards. They read one page once a month, and they decide on the budget. A record of regular looks also answers the question every auditor asks: who checked the hardware, and when.</p>
""",
    "faq": [
        ("Can PC Workman Central send a weekly report by e-mail?", "In the demo, reports and notifications go to the outbox with a simulated delivery. Sending through the school's mail server, Microsoft 365 or Google is written and tested, always over TLS, and waits for the school's mail server to be set."),
        ("What is Auto Report Support?", "When a review is due and nothing is wrong, Central can mark it OK for you and say so in the history. You can turn it off per page."),
    ],
    "related": REL_EN((u("features/problems", "en"), "Problems that do not flap")),
}, {
    "title": "Przeglądy, raporty i Auto Report w Centralu",
    "crumb": "Przeglądy i raporty",
    "desc": "Regularne przeglądy jednym kliknięciem, mapa decyzji z 120 dni, reguły powiadomień z ciszą nocną i raport dla dyrekcji na jedną stronę w PC Workman Central.",
    "badge": "Funkcja &middot; Raporty",
    "h1": "Przeglądy, raporty i Auto Report: regularne spojrzenie, które zajmuje sekundy",
    "tagline": "Monitoring pomaga tylko wtedy, gdy ktoś patrzy. Central prosi o przegląd w wybranym rytmie, zapisuje decyzję jednym kliknięciem i zamienia tydzień albo miesiąc w jedną stronę dla dyrekcji.",
    "summary": ("PC Workman Central pozwala ustawić rytm przeglądu dla każdej strony: co 24 godziny, co kilka dni, co N godzin albo w wybranym dniu miesiąca. "
                "Gdy przegląd jest należny, pasek na stronie zapisuje decyzję jednym kliknięciem: OK, Problem albo z notatką, którą można wyróżnić i zachować. "
                "Auto Report Support może oznaczyć należny przegląd jako OK, gdy nic się nie dzieje, i mówi o tym w historii; można go wyłączyć dla każdej strony. "
                "Raporty pokazują mapę decyzji z 120 dni i raport dla dyrekcji na jedną stronę, tygodniowy albo miesięczny, dla całej szkoły albo jednej sali, do druku albo jako CSV."),
    "body": f"""
{shot("17_raporty_pl.webp", "Raporty w PC Workman Central: stan przeglądów, mapa decyzji z 120 dni i historia przeglądów", "Raporty w demie. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Rytm dla każdej strony</b>: wyłączony, 24 godziny, 2, 3 albo 7 dni, własna liczba godzin albo dzień miesiąca; także dla Twoich dashboardów. {st("demo", "pl")}</li>
<li><b>Pasek decyzji</b> na stronie: OK, Problem albo Z notatką; notatkę można wyróżnić i zachować na później. {st("demo", "pl")}</li>
<li><b>Auto Report Support:</b> gdy przegląd jest należny, a nic się nie dzieje, Central może oznaczyć go za Ciebie jako OK, a historia mówi, że to zrobił. {st("demo", "pl")}</li>
<li><b>Mapa 120 dni</b> ze szczegółami każdego dnia i historia z filtrami. {st("demo", "pl")}</li>
<li><b>Reguły powiadomień</b> z ciszą nocną; wiadomości czekają w skrzynce nadawczej. {st("demo", "pl")} Prawdziwa poczta: {st("written", "pl")}</li>
<li><b>Raport dla dyrekcji</b>: zdrowie, co psuło się najczęściej, co naprawiono (samo albo przez kogoś), dyski bliskie zapełnienia, komputery warte wymiany, regularne przeglądy. Druk albo CSV. {st("demo", "pl")}</li>
</ul>
{shot("10_management_report_en.webp", "Raport dla dyrekcji w PC Workman Central: jedna strona ze zdrowiem, najczęstszymi problemami, dyskami i komputerami do wymiany (ekran angielski)", "Raport dla dyrekcji: jedna strona dla dyrektora szkoły (ekran po angielsku).", h=867)}
{try_demo("pl", "reports")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Dyrektor szkoły nie czyta dashboardów. Czyta jedną stronę raz w miesiącu i decyduje o budżecie. Zapis regularnych przeglądów odpowiada też na pytanie, które zadaje każdy kontroler: kto sprawdzał sprzęt i kiedy.</p>
""",
    "faq": [
        ("Czy PC Workman Central wyśle tygodniowy raport e-mailem?", "W demie raporty i powiadomienia trafiają do skrzynki nadawczej z symulowanym doręczeniem. Wysyłka przez serwer poczty szkoły, Microsoft 365 albo Google jest napisana i przetestowana, zawsze przez TLS, i czeka na ustawienie serwera poczty szkoły."),
        ("Czym jest Auto Report Support?", "Gdy przegląd jest należny, a nic się nie dzieje, Central może oznaczyć go za Ciebie jako OK i zapisać to w historii. Możesz to wyłączyć dla każdej strony."),
    ],
    "related": REL_PL((u("features/problems", "pl"), "Problemy, które nie migają")),
})

PROBLEMS = gem("problems", {
    "title": "Central Problems That Do Not Flap: Confirm, Take, Snooze",
    "crumb": "Problems without flapping",
    "desc": "In PC Workman Central a reading must last before it becomes a problem and stay fixed before it closes. Take, snooze, comment, and one problem for a dead switch.",
    "badge": "Feature &middot; Problems",
    "h1": "Problems that do not flap: open when it lasts, close when it stays fixed",
    "tagline": "A PC hovering at 89% full should not send thirty alerts a day. Central waits before opening and before closing a problem, and gives every problem an owner.",
    "summary": ("In PC Workman Central a reading must stay over the limit for a few minutes before it becomes a problem, five minutes by default, and back to normal for a while before the problem closes, ten minutes by default. "
                "A small margin on top keeps a PC near the limit from going back and forth: 3% for drives and 5 &deg;C for temperatures. "
                "Every problem can be taken with a comment, snoozed until a chosen time, or worked on in bulk, and a switch that fails becomes one problem for the room instead of twenty. "
                "All of it works in the demo, at demo pace: one minute of a setting lasts one second."),
    "body": f"""
{shot("08_problems_en.webp", "Problems in PC Workman Central: the To do list, the selected problem with what to do, and the history", "Problems in the demo. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>Waiting before opening</b> (default 5 minutes) and <b>before closing</b> (default 10 minutes); a strip shows readings waiting to be confirmed. {st("demo", "en")}</li>
<li><b>Hysteresis</b>: 3% for drives, 5 &deg;C for temperatures, so a value near the limit does not flap. {st("demo", "en")}</li>
<li><b>Owners</b>: take a problem with a comment, give it back, comment; bulk take. {st("demo", "en")}</li>
<li><b>Snooze</b> until 1 hour, tomorrow 8:00, Friday 8:00, Monday 8:00 or your own time; it comes back on its own. {st("demo", "en")}</li>
<li><b>Came back</b>: a problem that returns while closing keeps its key and gets a note, instead of becoming a new one. {st("demo", "en")}</li>
<li><b>Dependencies</b>: when a switch fails, the PCs behind it go grey "No data" and Central opens one problem for the room with the list of PCs. {st("demo", "en")}</li>
</ul>
{try_demo("en", "problems", "Open Problems in the demo. In Tests and quality, \"Simulate a switch failure\" shows one problem for the room instead of one per PC.")}
<h2 id="why">Why it matters</h2>
<p>Alert fatigue kills monitoring. After a week of flapping messages nobody reads them, and the one that matters is missed. Waiting, margins and dependencies are what make a short list believable.</p>
<h2 id="origin">Where it comes from</h2>
<p>PC Workman learned this on one PC first: its alerts turned into "standing issues", a constant load shown as something to improve instead of an alarm every few minutes, and its assistant hck_GPT keeps to a daily limit of messages.</p>
""",
    "faq": [
        ("How does PC Workman Central avoid alert spam?", "A reading must last before it becomes a problem and stay fixed before it closes, with a margin on top, and a failed switch makes one problem instead of twenty."),
        ("Can I silence a problem for the weekend?", "Yes. Snooze until Monday 8:00, or use a maintenance window for a whole room."),
    ],
    "related": REL_EN((u("features/maintenance", "en"), "Maintenance windows")),
}, {
    "title": "Problemy w Centralu, które nie migają: potwierdź, weź, odłóż",
    "crumb": "Problemy bez migania",
    "desc": "W PC Workman Central odczyt musi potrwać, zanim stanie się problemem, a naprawa trzymać się, zanim się zamknie. Weź, odłóż, skomentuj.",
    "badge": "Funkcja &middot; Problemy",
    "h1": "Problemy, które nie migają: otwórz, gdy trwa, zamknij, gdy naprawa się trzyma",
    "tagline": "Komputer, który waha się przy 89% zajętego dysku, nie powinien wysyłać trzydziestu alertów dziennie. Central czeka przed otwarciem i przed zamknięciem problemu i daje każdemu problemowi właściciela.",
    "summary": ("W PC Workman Central odczyt musi utrzymać się ponad progiem przez kilka minut, zanim stanie się problemem, domyślnie pięć minut, i wrócić do normy na dłuższą chwilę, zanim problem się zamknie, domyślnie dziesięć minut. "
                "Mały zapas powyżej progu sprawia, że komputer przy granicy nie skacze tam i z powrotem: 3% dla dysków i 5 &deg;C dla temperatur. "
                "Każdy problem można wziąć z komentarzem, odłożyć do wybranej godziny albo obsłużyć hurtem, a padnięty przełącznik staje się jednym problemem sali zamiast dwudziestu. "
                "Wszystko to działa w demie, w tempie dema: minuta ustawienia trwa sekundę."),
    "body": f"""
{shot("demo_problems_pl.webp", "Problemy w PC Workman Central: lista Do zrobienia, wybrany problem z opisem, co zrobić, i historia", "Problemy w demie na tej stronie. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Czekanie przed otwarciem</b> (domyślnie 5 minut) i <b>przed zamknięciem</b> (domyślnie 10 minut); pasek pokazuje odczyty czekające na potwierdzenie. {st("demo", "pl")}</li>
<li><b>Histereza</b>: 3% dla dysków, 5 &deg;C dla temperatur, więc wartość przy granicy nie miga. {st("demo", "pl")}</li>
<li><b>Właściciele</b>: weź problem z komentarzem, oddaj, skomentuj; branie hurtem. {st("demo", "pl")}</li>
<li><b>Odłóż</b> na godzinę, do jutra 8:00, do piątku 8:00, do poniedziałku 8:00 albo do własnej godziny; problem wraca sam. {st("demo", "pl")}</li>
<li><b>Powrót</b>: problem, który wraca w trakcie zamykania, zachowuje swój klucz i dostaje notatkę, zamiast stać się nowym. {st("demo", "pl")}</li>
<li><b>Zależności</b>: gdy padnie przełącznik, komputery za nim robią się szare „Brak danych”, a Central otwiera jeden problem sali z listą komputerów. {st("demo", "pl")}</li>
</ul>
{try_demo("pl", "problems", "Otwórz Problemy w demie. W Testach i jakości „Zasymuluj awarię przełącznika” pokazuje jeden problem sali zamiast jednego na każdy komputer.")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Zmęczenie alertami zabija monitoring. Po tygodniu migających wiadomości nikt ich nie czyta, a ta jedna ważna umyka. Czekanie, zapas i zależności sprawiają, że krótka lista jest wiarygodna.</p>
<h2 id="origin">Skąd to się wzięło</h2>
<p>PC Workman nauczył się tego najpierw na jednym komputerze: jego alerty zamieniły się w „stałe elementy do poprawy”, czyli stałe obciążenie pokazane jako coś do poprawienia zamiast alarmu co kilka minut, a jego asystent hck_GPT trzyma się dziennego limitu wiadomości.</p>
""",
    "faq": [
        ("Jak PC Workman Central unika zalewu alertów?", "Odczyt musi potrwać, zanim stanie się problemem, i trzymać się, zanim problem się zamknie, z zapasem ponad progiem, a padnięty przełącznik to jeden problem zamiast dwudziestu."),
        ("Czy mogę wyciszyć problem na weekend?", "Tak. Odłóż go do poniedziałku 8:00 albo użyj okna serwisowego dla całej sali."),
    ],
    "related": REL_PL((u("features/maintenance", "pl"), "Okna serwisowe")),
})

MAINT = gem("maintenance", {
    "title": "Central Maintenance Windows: Holidays, Repairs, Exam Days",
    "crumb": "Maintenance windows",
    "desc": "Maintenance windows in PC Workman Central: once, a range of days or every week, for a room, a tag or all PCs, always with a reason, up to 60 days.",
    "badge": "Feature &middot; Maintenance windows",
    "h1": "Maintenance windows: holidays and repairs without false alarms",
    "tagline": "During the winter break the lab is off, during a renovation half the PCs are unplugged, and on exam day nobody wants a reminder. A maintenance window tells Central so, with a reason.",
    "summary": ("A maintenance window tells PC Workman Central that a room is being worked on, so its PCs are not counted as problems and carry a spanner icon. "
                "A window can be once, a range of whole days or every week, for one room, a tag or all PCs, and it can last up to 60 days. "
                "Every window needs a reason, and ready templates cover the common cases: winter break, renovation and an exam every week. "
                "A window can also pause the regular reviews of the pages it covers; all of this works in the demo."),
    "body": f"""
{shot("demo_rooms_en.webp", "Rooms and seats in the PC Workman Central demo: the seat plan of Lab 1 and the Maintenance window panel with quick choices", "Rooms and seats in the demo on this site, with the maintenance window panel. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>Kinds</b>: once, a range of whole days, or weekly. {st("demo", "en")}</li>
<li><b>Scope</b>: one room, a tag (for example all PCs of one model), or all PCs. {st("demo", "en")}</li>
<li><b>Templates</b>: Winter break, Renovation, Exam every week. {st("demo", "en")}</li>
<li><b>Always with a reason</b>, up to 60 days; the room plan shows a spanner on the seats. {st("demo", "en")}</li>
<li><b>Pauses reviews</b> of the pages it covers, if you choose so. {st("demo", "en")}</li>
</ul>
{try_demo("en", "rooms")}
<h2 id="why">Why it matters</h2>
<p>Without windows, every holiday ends with forty red hexagons and a habit of ignoring red. With a window, red keeps its meaning. The required reason also leaves a trace: three months later you still know why the lab was quiet.</p>
""",
    "faq": [
        ("Do maintenance windows delete data?", "No. PCs in a window still report; their problems are just not counted, and the history stays."),
        ("Can a maintenance window repeat every week?", "Yes, a weekly window, for example for an exam every Wednesday."),
    ],
    "related": REL_EN((u("features/problems", "en"), "Problems that do not flap")),
}, {
    "title": "Okna serwisowe w Centralu: ferie, remonty, dni egzaminów",
    "crumb": "Okna serwisowe",
    "desc": "Okna serwisowe w PC Workman Central: jednorazowe, na zakres dni albo co tydzień, dla sali, znacznika albo wszystkich komputerów, zawsze z powodem, do 60 dni.",
    "badge": "Funkcja &middot; Okna serwisowe",
    "h1": "Okna serwisowe: ferie i remonty bez fałszywych alarmów",
    "tagline": "W ferie pracownia jest wyłączona, w remont połowa komputerów odpięta, a w dniu egzaminu nikt nie chce przypomnień. Okno serwisowe mówi to Centralowi, z powodem.",
    "summary": ("Okno serwisowe mówi PC Workman Central, że w sali trwają prace, więc jej komputery nie liczą się jako problemy i mają ikonę klucza. "
                "Okno może być jednorazowe, na zakres całych dni albo co tydzień, dla jednej sali, znacznika albo wszystkich komputerów, i może trwać do 60 dni. "
                "Każde okno wymaga powodu, a gotowe szablony obejmują typowe przypadki: ferie zimowe, remont i egzamin co tydzień. "
                "Okno może też wstrzymać regularne przeglądy stron, które obejmuje; wszystko to działa w demie."),
    "body": f"""
{shot("demo_rooms_pl.webp", "Sale i stanowiska w demie PC Workman Central: plan stanowisk sali 1 i panel okna serwisowego z szybkim wyborem", "Sale i stanowiska w demie na tej stronie, z panelem okna serwisowego. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Rodzaje</b>: jednorazowe, zakres całych dni albo co tydzień. {st("demo", "pl")}</li>
<li><b>Zakres</b>: jedna sala, znacznik (na przykład wszystkie komputery jednego modelu) albo wszystkie komputery. {st("demo", "pl")}</li>
<li><b>Szablony</b>: Ferie zimowe, Remont, Egzamin co tydzień. {st("demo", "pl")}</li>
<li><b>Zawsze z powodem</b>, do 60 dni; plan sali pokazuje klucz na stanowiskach. {st("demo", "pl")}</li>
<li><b>Wstrzymuje przeglądy</b> stron, które obejmuje, jeśli tak wybierzesz. {st("demo", "pl")}</li>
</ul>
{try_demo("pl", "rooms")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Bez okien każde ferie kończą się czterdziestoma czerwonymi sześciokątami i nawykiem ignorowania czerwieni. Z oknem czerwony zachowuje znaczenie. Wymagany powód zostawia też ślad: po trzech miesiącach wciąż wiesz, dlaczego pracownia milczała.</p>
""",
    "faq": [
        ("Czy okna serwisowe usuwają dane?", "Nie. Komputery w oknie dalej raportują; ich problemy po prostu się nie liczą, a historia zostaje."),
        ("Czy okno serwisowe może powtarzać się co tydzień?", "Tak, okno cotygodniowe, na przykład na egzamin w każdą środę."),
    ],
    "related": REL_PL((u("features/problems", "pl"), "Problemy, które nie migają")),
})

FLEET = gem("fleet-center", {
    "title": "Central Fleet Center and Hardware Inventory",
    "crumb": "Fleet Center and inventory",
    "desc": "Fleet Center in PC Workman Central: every PC with its state, normal and reason, sorting, search, columns, CSV, an inventory tab and the PCs that stand out.",
    "badge": "Feature &middot; Fleet Center",
    "h1": "Fleet Center and the inventory: the list behind every colour",
    "tagline": "The honeycomb says that something is wrong; Fleet Center says what, where and since when. And once a year, when the office asks for an inventory, it is already a table.",
    "summary": ("Fleet Center in PC Workman Central is the list behind every colour: each PC with its state, its normal, the reason and what to do. "
                "It sorts by any column, searches by PC, model, room, tag, problem text, drive type or memory, and lets you choose the columns. "
                "The Inventory tab shows model, CPU, memory, drive and year for every seat, flags HDD drives, 8 GB of memory and old machines, and saves it all as CSV. "
                "The Outliers tab lists the PCs that stand out from their room; all of it works in the demo."),
    "body": f"""
{shot("05_fleet_center_en.webp", "Fleet Center in PC Workman Central: the list of PCs with state, reason, its normal and now, and the details of one PC", "Fleet Center in the demo. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>Every PC in one list</b> with state, reason, its normal and now, sortable by any column, empty cells last. {st("demo", "en")}</li>
<li><b>Search</b> across PC, model, room, tag, problem text, HDD or SSD, RAM; room chips and a Columns menu. {st("demo", "en")}</li>
<li><b>Inventory</b>: model, CPU, RAM, drive and year, with flags for HDD, 8 GB RAM and old PCs. {st("demo", "en")}</li>
<li><b>Outliers</b>: PCs that stand out from their room, models side by side, low availability in school hours. {st("demo", "en")}</li>
<li><b>Share</b>: CSV export that opens in Excel or LibreOffice (with a guard against formulas in cells), Copy link to the exact view, Save view. {st("demo", "en")}</li>
<li><b>The PC page</b>: history for 1 hour, 24 hours, 7 or 30 days, restarts by kind, and where each threshold comes from. {st("demo", "en")}</li>
</ul>
{shot("23_pc_page_en.webp", "The PC page in PC Workman Central: history chart, restarts in the last 30 days and the thresholds with their source", "The page of one PC: history, restarts and thresholds.", h=1000)}
{try_demo("en", "fleet")}
<h2 id="why">Why it matters</h2>
<p>Schools often keep the inventory in a spreadsheet, typed by hand once a year. Here it is always current, because it comes from the same readings as the health. And "which PCs still have HDD drives" is the first question before any budget for upgrades.</p>
""",
    "faq": [
        ("Can I export the hardware inventory to Excel?", "Yes. The Inventory tab saves a CSV with model, CPU, RAM, drive and year for every PC; Polish CSV uses semicolons."),
        ("How do I find PCs with HDD drives?", "Search for HDD in Fleet Center, use the HDD flag in the Inventory tab, or make a category with the HDD rule."),
    ],
    "related": REL_EN((u("features/honeycomb", "en"), "The honeycomb and each PC's normal")),
}, {
    "title": "Centrum floty i inwentarz sprzętu w Centralu",
    "crumb": "Centrum floty i inwentarz",
    "desc": "Centrum floty w PC Workman Central: każdy komputer ze stanem, normą i powodem, sortowanie, wyszukiwanie, CSV, inwentarz i komputery, które odstają.",
    "badge": "Funkcja &middot; Centrum floty",
    "h1": "Centrum floty i inwentarz: lista za każdym kolorem",
    "tagline": "Plaster miodu mówi, że coś jest nie tak; Centrum floty mówi co, gdzie i od kiedy. A raz w roku, gdy sekretariat prosi o inwentarz, ten już jest tabelą.",
    "summary": ("Centrum floty w PC Workman Central to lista za każdym kolorem: każdy komputer ze stanem, normą, powodem i tym, co zrobić. "
                "Sortuje po każdej kolumnie, szuka po komputerze, modelu, sali, znaczniku, treści problemu, rodzaju dysku albo pamięci i pozwala wybrać kolumny. "
                "Zakładka Inwentarz pokazuje model, procesor, pamięć, dysk i rocznik każdego stanowiska, oznacza dyski HDD, 8 GB pamięci i stare maszyny oraz zapisuje wszystko jako CSV. "
                "Zakładka Odstające wypisuje komputery, które odstają od swojej sali; wszystko to działa w demie."),
    "body": f"""
{shot("14_centrum_floty_pl.webp", "Centrum floty w PC Workman Central: lista komputerów ze stanem, powodem, normą i bieżącą wartością oraz szczegóły jednego komputera", "Centrum floty w demie. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Każdy komputer na jednej liście</b> ze stanem, powodem, normą i bieżącą wartością, sortowanie po każdej kolumnie, puste komórki na końcu. {st("demo", "pl")}</li>
<li><b>Wyszukiwanie</b> po komputerze, modelu, sali, znaczniku, treści problemu, HDD albo SSD, RAM; przyciski sal i menu Kolumny. {st("demo", "pl")}</li>
<li><b>Inwentarz</b>: model, procesor, RAM, dysk i rocznik, z oznaczeniami HDD, 8 GB RAM i starych komputerów. {st("demo", "pl")}</li>
<li><b>Odstające</b>: komputery, które odstają od swojej sali, modele obok siebie, niska dostępność w godzinach lekcji. {st("demo", "pl")}</li>
<li><b>Udostępnianie</b>: eksport CSV otwierany w Excelu albo LibreOffice (z ochroną przed formułami w komórkach), Kopiuj link do dokładnego widoku, Zapisz widok. {st("demo", "pl")}</li>
<li><b>Strona komputera</b>: historia z 1 godziny, 24 godzin, 7 albo 30 dni, restarty według rodzaju i to, skąd pochodzi każdy próg. {st("demo", "pl")}</li>
</ul>
{shot("23_pc_page_en.webp", "Strona komputera w PC Workman Central: wykres historii, restarty z 30 dni i progi z ich źródłem (ekran angielski)", "Strona jednego komputera: historia, restarty i progi (ekran po angielsku).", h=1000)}
{try_demo("pl", "fleet")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Szkoły często prowadzą inwentarz w arkuszu, przepisywanym ręcznie raz w roku. Tutaj jest zawsze aktualny, bo pochodzi z tych samych odczytów co zdrowie. A pytanie „które komputery mają jeszcze dyski HDD” jest pierwsze przed każdym budżetem na modernizację.</p>
""",
    "faq": [
        ("Czy mogę wyeksportować inwentarz sprzętu do Excela?", "Tak. Zakładka Inwentarz zapisuje CSV z modelem, procesorem, RAM, dyskiem i rocznikiem każdego komputera; polski CSV używa średników."),
        ("Jak znaleźć komputery z dyskami HDD?", "Wpisz HDD w wyszukiwarce Centrum floty, użyj oznaczenia HDD w zakładce Inwentarz albo zrób kategorię z regułą HDD."),
    ],
    "related": REL_PL((u("features/honeycomb", "pl"), "Plaster miodu i norma każdego komputera")),
})

TEACHER = gem("teacher-view", {
    "title": "The Teacher's View in Central: One Room, Read Only",
    "crumb": "The teacher's view",
    "desc": "In PC Workman Central a teacher signs in as a viewer: only their room, nothing to change, and a green bar back to the admin. Up to 20 users.",
    "badge": "Feature &middot; Roles",
    "h1": "The teacher's view: one room, read only",
    "tagline": "The IT teacher looks after the whole school; the teacher of Lab 2 only wants to know whether Lab 2 is ready for the next lesson. Central gives each of them the right view.",
    "summary": ("PC Workman Central has the admin, who pairs PCs and changes settings, and limited users, for example teachers, who see only the rooms given to them: a viewer only reads, a room caretaker may also take problems and answer messages there. "
                "The server holds the roles: it refuses a teacher every part of Central by default and cuts the allowed ones down to their rooms, from history and restarts to reports and the wall display. A viewer cannot change anything, and a green bar leads back to the admin. "
                "Up to 20 users can be created, each with their rooms, and the admin can check exactly what a teacher sees with View as. "
                "Each user signs in with their own name on the welcome screen; from another PC that comes over https, which is written and tested and waits for first tests on real PCs."),
    "body": f"""
{shot("24_nauczyciel_widok_pl.webp", "The teacher's view in PC Workman Central (Polish screen): only Lab 1 is visible, with a green bar to return to the admin", "View as a teacher in the demo (Polish screen). Only their room, nothing to change. Sample data.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>Roles</b>: admin and viewer; a viewer must have at least one room. {st("demo", "en")}</li>
<li><b>Read only</b>: pages that change Central are closed to a viewer; any change is refused. {st("demo", "en")}</li>
<li><b>View as</b>: the admin sees exactly what a teacher sees, with a green bar back. {st("demo", "en")}</li>
<li><b>Up to 20 users</b>, each with their rooms; the session log records sign-ins. {st("demo", "en")}</li>
<li><b>Signing in as a teacher on another PC</b>, over https. {st("written", "en")}</li>
</ul>
{try_demo("en", "account", "Open Your account in the demo and choose View as next to the teacher, or use the avatar menu.")}
<h2 id="why">Why it matters</h2>
<p>Giving every teacher the admin password is how settings get changed by accident. Giving nobody access means the IT teacher answers every "is my lab OK?" by hand. A read-only view of one room solves both, and the data protection officer sees the principle of least access in practice.</p>
""",
    "faq": [
        ("Can a teacher change thresholds or pair PCs?", "No. A viewer sees only their rooms and cannot change anything."),
        ("How many teacher accounts can Central have?", "Up to 20 users besides the admin, each limited to the rooms the admin gives them."),
    ],
    "related": REL_EN((u("security/data", "en"), "Data, GDPR and the DPO")),
}, {
    "title": "Widok nauczyciela w Centralu: jedna sala, tylko podgląd",
    "crumb": "Widok nauczyciela",
    "desc": "W PC Workman Central nauczyciel loguje się z rolą podglądu: tylko jego sala, nic do zmiany i zielony pasek powrotu do admina. Do 20 użytkowników.",
    "badge": "Funkcja &middot; Role",
    "h1": "Widok nauczyciela: jedna sala, tylko podgląd",
    "tagline": "Informatyk opiekuje się całą szkołą; nauczyciel z sali 2 chce tylko wiedzieć, czy sala 2 jest gotowa na następną lekcję. Central daje każdemu z nich właściwy widok.",
    "summary": ("PC Workman Central ma admina, który paruje komputery i zmienia ustawienia, oraz użytkowników z ograniczonym dostępem, na przykład nauczycieli, którzy widzą tylko przydzielone im sale: podgląd tylko czyta, opiekun sali może też brać problemy i odpowiadać na wiadomości. "
                "Role pilnuje serwer: domyślnie odmawia nauczycielowi każdej części Centrala, a dozwolone przycina do jego sal, od historii i restartów po raporty i ekran na ścianę. Osoba z podglądem niczego nie zmieni, a zielony pasek prowadzi z powrotem do admina. "
                "Można utworzyć do 20 użytkowników, każdego z jego salami, a admin może sprawdzić dokładnie, co widzi nauczyciel, przyciskiem Zobacz jako. "
                "Każdy użytkownik loguje się swoją nazwą na ekranie powitalnym; z innego komputera przyjdzie to przez https, które jest napisane i przetestowane i czeka na pierwsze testy na prawdziwych komputerach."),
    "body": f"""
{shot("24_nauczyciel_widok_pl.webp", "Widok nauczyciela w PC Workman Central: widoczna tylko sala 1, z zielonym paskiem powrotu do admina", "Zobacz jako nauczyciel w demie. Tylko jego sala, nic do zmiany. Dane przykładowe.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Role</b>: admin i podgląd; osoba z podglądem musi mieć co najmniej jedną salę. {st("demo", "pl")}</li>
<li><b>Tylko do odczytu</b>: strony zmieniające Central są dla podglądu zamknięte; każda zmiana jest odrzucana. {st("demo", "pl")}</li>
<li><b>Zobacz jako</b>: admin widzi dokładnie to, co nauczyciel, z zielonym paskiem powrotu. {st("demo", "pl")}</li>
<li><b>Do 20 użytkowników</b>, każdy ze swoimi salami; dziennik sesji zapisuje logowania. {st("demo", "pl")}</li>
<li><b>Logowanie nauczyciela na innym komputerze</b>, przez https. {st("written", "pl")}</li>
</ul>
{try_demo("pl", "account", "Otwórz w demie Twoje konto i wybierz Zobacz jako przy nauczycielu albo użyj menu avatara.")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Danie każdemu nauczycielowi hasła admina to prosta droga do przypadkowej zmiany ustawień. Niedanie nikomu dostępu oznacza, że informatyk odpowiada ręcznie na każde „czy moja sala jest OK?”. Podgląd jednej sali rozwiązuje oba problemy, a inspektor ochrony danych widzi zasadę minimalnego dostępu w praktyce.</p>
""",
    "faq": [
        ("Czy nauczyciel może zmienić progi albo sparować komputery?", "Nie. Osoba z podglądem widzi tylko swoje sale i niczego nie zmienia."),
        ("Ile kont nauczycieli może mieć Central?", "Do 20 użytkowników poza adminem, każdy ograniczony do sal, które przydzieli mu admin."),
    ],
    "related": REL_PL((u("security/data", "pl"), "Dane, RODO i IOD")),
})

SUPPORT = gem("support", {
    "title": "HCK Labs Support Inside PC Workman Central",
    "crumb": "HCK Labs support",
    "desc": "Write to HCK Labs from inside PC Workman Central: categories, optional diagnostics shown in full before sending, and no names or keys in them.",
    "badge": "Feature &middot; Support",
    "h1": "HCK Labs support inside Central",
    "tagline": "When something is wrong, the worst moment is describing it. Central's support window collects the facts for you, shows them in full, and lets you decide what goes.",
    "summary": ("PC Workman Central has a support window for writing to HCK Labs from inside the program, reachable even before the licence is active. "
                "You choose a category (general, licence, install, agent, bug, idea, billing) and may attach diagnostics: versions, counts and problem codes, without names or keys. "
                "The diagnostics are shown in full before sending, and exactly what you saw is what would be attached. "
                "In the demo the message stays in the outbox with a simulated delivery and an automatic reply marked as such; writing by e-mail opens your own mail program."),
    "body": f"""
{shot("demo_support_en.webp", "The Contact HCK Labs window in the PC Workman Central demo: the message field, e-mail option and documentation links", "The support window in the demo on this site. In the demo nothing leaves the computer.", lazy=False)}
<h2 id="what">What it does</h2>
<ul>
<li><b>Seven categories</b>, the subject and the text; a field that grows when you need it. {st("demo", "en")}</li>
<li><b>Diagnostics on request</b>: versions, counts and problem codes, never names or keys, with the exact preview of what would be attached. {st("demo", "en")}</li>
<li><b>Available before the licence</b>: "I cannot activate" is a reason to write. {st("demo", "en")}</li>
<li><b>E-mail instead</b>: opens your own mail program with the message ready; Central does not send it. {st("demo", "en")}</li>
<li><b>An expected reply time</b>: within 24 h on working days, shown in the window. {st("demo", "en")}</li>
<li><b>A real person behind it</b>: with the paid licence, Marcin Firmuga, who builds Central, comes on site, installs and configures it. Central FREE you set up yourself with the guides.</li>
<li><b>Real delivery to HCK Labs</b>. {st("plan", "en")}</li>
</ul>
{try_demo("en", "support")}
<h2 id="why">Why it matters</h2>
<p>A small vendor is judged by how it answers. Diagnostics you can see in full mean a faster answer without trusting a black box, and the same rule as everywhere in Central applies: nothing about people goes anywhere.</p>
""",
    "faq": [
        ("What do the diagnostics contain?", "Versions, counts and problem codes. Never names, e-mails, licence keys or readings of a particular person's PC. You see the full preview before sending."),
        ("Is the support message sent in the demo?", "No. In the demo it goes to the outbox on your computer with a simulated delivery status, and the reply is automatic and marked so."),
    ],
    "related": REL_EN((u("security", "en"), "Central security: the overview")),
}, {
    "title": "Wsparcie HCK Labs w PC Workman Central",
    "crumb": "Wsparcie HCK Labs",
    "desc": "Napisz do HCK Labs z wnętrza PC Workman Central: kategorie, opcjonalna diagnostyka pokazana w całości przed wysłaniem, bez nazwisk i kluczy.",
    "badge": "Funkcja &middot; Wsparcie",
    "h1": "Wsparcie HCK Labs w Centralu",
    "tagline": "Gdy coś nie działa, najgorszy moment to opisanie problemu. Okno wsparcia w Centralu zbiera fakty za Ciebie, pokazuje je w całości i pozwala zdecydować, co idzie.",
    "summary": ("PC Workman Central ma okno wsparcia do pisania do HCK Labs z wnętrza programu, dostępne nawet przed aktywacją licencji. "
                "Wybierasz kategorię (ogólne, licencja, instalacja, agent, błąd, pomysł, płatności) i możesz dołączyć diagnostykę: wersje, liczby i kody problemów, bez nazwisk i kluczy. "
                "Diagnostyka jest pokazana w całości przed wysłaniem, a dołączone zostaje dokładnie to, co widziałeś. "
                "W demie wiadomość zostaje w skrzynce nadawczej z symulowanym doręczeniem i automatyczną odpowiedzią tak oznaczoną; pisanie e-mailem otwiera Twój program pocztowy."),
    "body": f"""
{shot("demo_support_pl.webp", "Okno Kontakt z HCK Labs w demie PC Workman Central: pole wiadomości, opcja e-mail i linki do dokumentacji", "Okno wsparcia w demie na tej stronie. W demie nic nie wychodzi z komputera.", lazy=False)}
<h2 id="what">Co robi</h2>
<ul>
<li><b>Siedem kategorii</b>, temat i treść; pole, które rośnie, gdy go potrzebujesz. {st("demo", "pl")}</li>
<li><b>Diagnostyka na życzenie</b>: wersje, liczby i kody problemów, nigdy nazwiska ani klucze, z dokładnym podglądem tego, co zostanie dołączone. {st("demo", "pl")}</li>
<li><b>Dostępne przed licencją</b>: „nie mogę aktywować” to powód, żeby napisać. {st("demo", "pl")}</li>
<li><b>E-mail zamiast tego</b>: otwiera Twój program pocztowy z gotową wiadomością; Central jej nie wysyła. {st("demo", "pl")}</li>
<li><b>Czas odpowiedzi</b>: do 24 h w dni robocze, pokazany w oknie. {st("demo", "pl")}</li>
<li><b>Za tym stoi człowiek</b>: przy płatnej licencji Marcin Firmuga, który buduje Centrala, przyjeżdża na miejsce, instaluje go i konfiguruje. Central FREE ustawiasz sam, z przewodnikami.</li>
<li><b>Prawdziwe doręczenie do HCK Labs</b>. {st("plan", "pl")}</li>
</ul>
{try_demo("pl", "support")}
<h2 id="why">Dlaczego to ważne</h2>
<p>Małego dostawcę ocenia się po tym, jak odpowiada. Diagnostyka widoczna w całości to szybsza odpowiedź bez ufania czarnej skrzynce, a obowiązuje ta sama zasada co wszędzie w Centralu: nic o ludziach nigdzie nie idzie.</p>
""",
    "faq": [
        ("Co zawiera diagnostyka?", "Wersje, liczby i kody problemów. Nigdy nazwiska, e-maile, klucze licencji ani odczyty komputera konkretnej osoby. Przed wysłaniem widzisz pełny podgląd."),
        ("Czy w demie wiadomość do wsparcia jest wysyłana?", "Nie. W demie trafia do skrzynki nadawczej na Twoim komputerze z symulowanym stanem doręczenia, a odpowiedź jest automatyczna i tak oznaczona."),
    ],
    "related": REL_PL((u("security", "pl"), "Bezpieczeństwo Centrala: przegląd")),
})

PAGES = [HUB, HONEYCOMB, DASHBOARDS, TEMPLATES, REPORTS, PROBLEMS, MAINT, FLEET, TEACHER, SUPPORT]
