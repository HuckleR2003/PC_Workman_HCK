"""/central/what-pc-workman-taught-us/: what building PC Workman changed in Central.

Every number was counted on 25 December 2026 from the public repository (commit d3511f8 of
HuckleR2003/PC_Workman_HCK) and the GitHub API; the method sits next to each number on the page.
Every lesson is a dated entry of the public CHANGELOG, and every Central answer names its file.
Recount before changing a number: scratchpad script count.py logic is described in METHOD below."""

from . import pearls, sources
from .common import IMG, try_demo, u

SITE = "https://pcworkman.dev"
DATE = "2026-12-25"
H = "/assets/images/history/"

# (number, en label, pl label, en method, pl method)
SCALE = [
    ("172,640", "lines of Python in 560 files", "linii Pythona w 560 plikach",
     "All lines of every .py file tracked by git (151,504 not empty): the app 134,464 in 348 files, tests 29,464 in 182, scripts 8,712 in 30.",
     "Wszystkie linie plików .py śledzonych przez git (151 504 niepustych): aplikacja 134 464 w 348 plikach, testy 29 464 w 182, skrypty 8 712 w 30."),
    ("198,653", "lines of this website in 564 files", "linie tej strony w 564 plikach",
     "Files under docs/ tracked by git: HTML 166,256 lines in 457 files, CSS 11,178, JavaScript 10,157, the rest XML, JSON and text. Most pages are written by Python scripts.",
     "Pliki w docs/ śledzone przez git: HTML 166 256 linii w 457 plikach, CSS 11 178, JavaScript 10 157, reszta to XML, JSON i tekst. Większość stron piszą skrypty w Pythonie."),
    ("1,973", "automated tests in 177 files", "testy automatyczne w 177 plikach",
     "Functions named test_ in tests/. Release notes: 1,003 in 1.9.8, more than 1,900 in 2.0.0.",
     "Funkcje o nazwie test_ w tests/. Notatki wydań: 1 003 w 1.9.8, ponad 1 900 w 2.0.0."),
    ("1,924", "commits on main", "commity na main",
     "GitHub API, the commit list of the main branch.", "GitHub API, lista commitów gałęzi main."),
    ("38", "dated entries in the changelog", "wpisów z datą w dzienniku zmian",
     "Headings of CHANGELOG.md, from v1.0.0 (27 October 2025) to 2.0.0 (21 December 2026), 3,372 lines. 19 of them are releases on GitHub.",
     "Nagłówki CHANGELOG.md, od v1.0.0 (27 października 2025) do 2.0.0 (21 grudnia 2026), 3 372 linie. 19 z nich to wydania na GitHubie."),
    ("97", "GitHub issues, 75 closed", "zgłoszeń na GitHubie, 75 zamkniętych",
     "GitHub API, pull requests left out. 91 written by the author as a public to-do list, 6 by five other people.",
     "GitHub API, bez pull requestów. 91 napisał autor jako publiczną listę zadań, 6 pięć innych osób."),
    ("1,834", "programs in the offline process library", "programy w bibliotece procesów offline",
     "Entries of data/process_library.json: what a process is and whether it is safe to close, with no internet.",
     "Wpisy data/process_library.json: czym jest proces i czy można go zamknąć, bez internetu."),
    ("1,300", "games in the offline game library", "gier w bibliotece gier offline",
     "Entries of data/games.json; 778 of them with hardware requirements in data/game_requirements.json.",
     "Wpisy data/games.json; 778 z nich z wymaganiami sprzętowymi w data/game_requirements.json."),
    ("4,010", "example phrases for the 119 intents hck_GPT's classifier tells apart", "przykładowych fraz dla 119 intencji, które rozróżnia klasyfikator hck_GPT",
     "INTENT_PATTERNS in hck_gpt/intents/vocabulary.py, plus 495 knowledge cards in data/knowledge_cards.txt. All of it runs offline.",
     "INTENT_PATTERNS w hck_gpt/intents/vocabulary.py, do tego 495 kart wiedzy w data/knowledge_cards.txt. Wszystko działa offline."),
    ("320", "starts in one night on a virtual machine", "uruchomień w jedną noc na maszynie wirtualnej",
     "The trials before 2.0.0, with two days of work on two clean Windows 11 virtual machines, described on the testing page.",
     "Próby przed 2.0.0, razem z dwoma dniami pracy na dwóch czystych maszynach wirtualnych z Windows 11, opisane na stronie o testach."),
]

# timeline: (iso date, label, kind) kind: v = version, m = milestone, c = Central; only labelled points get text
TIMELINE = [
    ("2025-06-15", "First line of code", "m", "u1"), ("2025-10-27", "1.0.0", "v", "d1"), ("2025-10-31", "", "v"), ("2025-11-08", "Public repo", "m", "u1"),
    ("2025-12-06", "", "v"), ("2025-12-07", "1.5.0", "v", "d1"), ("2025-12-17", "", "v"), ("2026-01-10", "", "v"), ("2026-01-12", "", "v"),
    ("2026-01-19", "", "v"), ("2026-02-17", "", "v"), ("2026-04-10", "1.7.1", "v", "u1"), ("2026-04-13", "", "v"), ("2026-04-20", "", "v"),
    ("2026-04-21", "", "v"), ("2026-04-22", "", "v"), ("2026-04-27", "", "v"), ("2026-05-02", "", "v"), ("2026-05-14", "", "v"),
    ("2026-05-25", "", "v"), ("2026-05-29", "1.7.6", "v", "d1"), ("2026-06-02", "", "v"), ("2026-06-03", "", "v"), ("2026-06-05", "", "v"),
    ("2026-06-11", "", "v"), ("2026-06-22", "1.8.0", "v", "u1"), ("2026-07-01", "Microsoft Store", "m", "d2"), ("2026-07-05", "", "v"),
    ("2026-07-09", "", "v"), ("2026-07-21", "", "v"), ("2026-08-08", "", "v"), ("2026-11-16", "1.8.8", "v", "u1"), ("2026-11-17", "", "v"),
    ("2026-11-21", "Central announced", "c", "d1"), ("2026-11-22", "", "v"), ("2026-11-28", "", "v"), ("2026-11-29", "1.9.8", "v", "u2"),
    ("2026-12-21", "2.0.0", "v", "d2"), ("2026-12-23", "First Central", "c", "u3"),
]
TL_PL = {"First line of code": "Pierwsza linijka kodu", "Public repo": "Publiczne repo", "Microsoft Store": "Microsoft Store",
         "Central announced": "Ogłoszenie Centrala", "First Central": "Pierwszy Central"}


def timeline_svg(lang: str) -> str:
    from datetime import date
    d0, d1 = date(2025, 6, 1), date(2026, 12, 31)
    span = (d1 - d0).days
    W, X0, X1, Y = 1000, 30, 970, 90
    x = lambda iso: X0 + (date.fromisoformat(iso) - d0).days / span * (X1 - X0)
    parts = [f'<line x1="{X0}" y1="{Y}" x2="{X1}" y2="{Y}" class="tl-axis"/>']
    for yr, iso in (("2025", "2025-06-01"), ("2026", "2026-01-01")):
        parts.append(f'<text x="{x(iso):.0f}" y="{Y + 80}" class="tl-year">{yr}</text>')
    LANE = {"u1": -18, "u2": -40, "u3": -62, "d1": 30, "d2": 52}
    for iso, label, kind, *lane in TIMELINE:
        cx = x(iso)
        parts.append(f'<circle cx="{cx:.1f}" cy="{Y}" r="{6 if label else 3.5}" class="tl-{kind}"/>')
        if label:
            text = TL_PL.get(label, label) if lang == "pl" else label
            dy = LANE[lane[0]]
            anchor = "end" if cx > 900 else "start" if cx < 90 else "middle"
            parts.append(f'<line x1="{cx:.1f}" y1="{Y}" x2="{cx:.1f}" y2="{Y + dy + (8 if dy < 0 else -14)}" class="tl-tick"/>')
            parts.append(f'<text x="{cx:.1f}" y="{Y + dy}" text-anchor="{anchor}" class="tl-l tl-l-{kind}">{text}</text>')
    title = "Timeline of PC Workman releases and Central milestones, June 2025 to December 2026" if lang == "en" else \
        "Oś czasu wydań PC Workmana i kroków Centrala, od czerwca 2025 do grudnia 2026"
    legend = ("<span class='v'>PC Workman release</span><span class='m'>milestone</span><span class='c'>PC Workman Central</span>" if lang == "en" else
              "<span class='v'>wydanie PC Workmana</span><span class='m'>kamień milowy</span><span class='c'>PC Workman Central</span>")
    return (f'<figure class="tl" id="timeline-graphic"><div class="tl-scroll"><svg viewBox="0 0 {W} 180" role="img" aria-label="{title}">'
            f'<title>{title}</title>{"".join(parts)}</svg></div><figcaption><span class="tl-legend">{legend}</span> '
            + ("Every small dot is a dated entry of the changelog." if lang == "en" else "Każda mała kropka to wpis z datą w dzienniku zmian.")
            + "</figcaption></figure>")


def scale_table(lang: str) -> str:
    i = 0 if lang == "en" else 1
    head = ("Number", "What", "How it was counted") if lang == "en" else ("Liczba", "Co", "Jak policzone")
    rows = "".join(f"<tr><td><b>{n if lang == 'en' else n.replace(',', '&nbsp;')}</b></td><td>{(en, pl)[i]}</td><td>{(me, mp)[i]}</td></tr>"
                   for n, en, pl, me, mp in SCALE)
    return f'<div class="ft-table-wrap"><table class="ct-scale"><thead><tr>{"".join(f"<th>{h}</th>" for h in head)}</tr></thead><tbody>{rows}</tbody></table></div>'


def evolution(lang: str) -> str:
    shots = [("pcw-1-5-0.webp", 977, 574, "1.5.0, December 2025", "1.5.0, grudzień 2025"),
             ("pcw-1-7-1.webp", 1160, 574, "1.7.1, April 2026", "1.7.1, kwiecień 2026"),
             ("pcw-1-8-0.webp", 1160, 574, "1.8.0, June 2026", "1.8.0, czerwiec 2026"),
             ("pcw-1-9-8.webp", 1296, 640, "1.9.8, November 2026", "1.9.8, listopad 2026"),
             ("pcw-2-0-0-en.webp" if lang == "en" else "pcw-2-0-0-pl.webp", 1296, 662, "2.0.0, December 2026", "2.0.0, grudzień 2026")]
    i = 0 if lang == "en" else 1
    alt = "PC Workman main window, version " if lang == "en" else "Główne okno PC Workmana, wersja "
    cards = "".join(f'<figure><img src="{H}{f}" alt="{alt}{c[i].split(",")[0]}" width="{w}" height="{h}" loading="lazy" decoding="async"><figcaption>{c[i]}</figcaption></figure>'
                    for f, w, h, *c in shots)
    central = ("03_main_dashboard_en.webp", "PC Workman Central, December 2026: the same ideas for a whole lab",
               "PC Workman Central Main Dashboard with a honeycomb of 42 simulated PCs") if lang == "en" else \
        ("12_main_dashboard_pl.webp", "PC Workman Central, grudzień 2026: te same pomysły dla całej pracowni",
         "Przegląd PC Workman Central z plastrem miodu 42 symulowanych komputerów")
    return (f'<div class="ct-evo">{cards}</div>'
            f'<figure class="ft-shot"><img src="{IMG}{central[0]}" alt="{central[2]}" width="1280" height="720" loading="lazy" decoding="async"><figcaption>{central[1]}</figcaption></figure>')


# (anchor, version and date, en title, pl title, en PC Workman, pl PC Workman, en Central, pl Central)
LESSONS = [
    ("lesson-measured", "2.0.0",
     "Measured, or nothing", "Zmierzone albo nic",
     "In 2.0.0 (21 December 2026) a fan card shows a speed only when a sensor measures it, and otherwise says &ldquo;plan&rdquo; or &ldquo;no sensor&rdquo; instead of a number; hck_GPT answers about a sensor with its minimum, maximum and average and says how many samples the answer rests on.",
     "W 2.0.0 (21 grudnia 2026) karta wentylatora pokazuje obroty tylko wtedy, gdy mierzy je czujnik, a inaczej mówi &bdquo;plan&rdquo; albo &bdquo;brak czujnika&rdquo; zamiast liczby; hck_GPT odpowiada o czujniku minimum, maksimum i średnią i mówi, na ilu próbkach opiera odpowiedź.",
     "No data is not good news. A PC that stops reporting keeps its problems open, marked &ldquo;last known&rdquo;, until it reports again (<code>lifecycle.py</code>). A PC switched off is grey, never red (<code>fleet/model.py</code>). The demo shows &ldquo;Demo: simulated data&rdquo; at the top of the screen.",
     "Brak danych to nie dobra wiadomość. Komputer, który przestał raportować, zachowuje otwarte problemy z dopiskiem &bdquo;ostatni znany stan&rdquo;, aż znowu się odezwie (<code>lifecycle.py</code>). Wyłączony komputer jest szary, nigdy czerwony (<code>fleet/model.py</code>). Demo pokazuje u góry ekranu, że dane są symulowane."),
    ("lesson-normal", "1.8.0",
     "Each PC has its own normal", "Każdy komputer ma własną normę",
     "Smart Learning in 1.8.0 (22 June 2026) judged temperatures against a normal learned for each kind of work, not one fixed limit for every PC.",
     "Smart Learning w 1.8.0 (22 czerwca 2026) oceniał temperatury względem normy wyuczonej dla każdego rodzaju pracy, a nie jednego stałego progu dla każdego komputera.",
     "A newly paired PC learns its normal for seven days, and alarms that depend on the normal stay silent until then (<code>learning_day</code> in <code>fleet/model.py</code>). Each PC is also compared with its twins: the same model in the same room.",
     "Nowo sparowany komputer uczy się swojej normy przez siedem dni, a alarmy zależne od normy do tego czasu milczą (<code>learning_day</code> w <code>fleet/model.py</code>). Każdy komputer jest też porównywany z bliźniakami: tym samym modelem w tej samej sali."),
    ("lesson-alerts", "1.7.6",
     "An alert says it once", "Alarm mówi raz",
     "The HOT strip of hck_GPT in 1.7.6 (29 May 2026) appears once when a threshold is crossed and stays silent until the readings are back to normal, with no repeated pop-ins while the condition holds.",
     "Pasek HOT w hck_GPT w 1.7.6 (29 maja 2026) pojawia się raz, gdy próg zostanie przekroczony, i milczy, aż odczyty wrócą do normy, bez ponownego wyskakiwania, dopóki stan trwa.",
     "A reading must last before it becomes a problem, and a fixed problem waits before it closes; if the reading comes back in that time it is the same problem with one note &ldquo;came back&rdquo;. A disk has to drop 3 points below the threshold before it counts as recovering (<code>lifecycle.py</code>).",
     "Odczyt musi potrwać, zanim stanie się problemem, a naprawiony problem czeka, zanim się zamknie; jeśli odczyt wróci w tym czasie, to ten sam problem z jedną notatką &bdquo;wrócił&rdquo;. Dysk musi spaść 3 punkty poniżej progu, zanim liczy się jako naprawiany (<code>lifecycle.py</code>)."),
    ("lesson-freezes", "2.0.0",
     "Never make the window wait", "Okno nigdy nie czeka",
     "In 2.0.0 the window never waits for a sensor. It gets the last known reading at once, and the check runs in the background: a 0.25 s port test, and after a miss a 20 s pause before the next try. A probe that pings the window every 50 ms is how this is measured.",
     "W 2.0.0 okno nigdy nie czeka na czujnik. Dostaje od razu ostatni znany odczyt, a sprawdzenie idzie w tle: test portu w 0,25 s, a po nieudanej próbie 20 s przerwy przed następną. Mierzy to sonda, która co 50 ms sprawdza, czy okno odpowiada.",
     "The disk-full forecast takes about a second for 60 PCs, so it never runs on a request: a background thread works it out every ten minutes and the page shows the last result (<code>server.py</code>).",
     "Prognoza zapełnienia dysków zajmuje około sekundy dla 60 komputerów, więc nigdy nie liczy się na żądanie: wątek w tle robi ją co dziesięć minut, a strona pokazuje ostatni wynik (<code>server.py</code>)."),
    ("lesson-honesty", "1.8.8",
     "Say exactly what leaves the PC", "Mów dokładnie, co wychodzi z komputera",
     "Since 1.8.8 (16 November 2026) the privacy answers of hck_GPT say what anonymous telemetry sends, whether it is on, and where the switch is. In 2.0.0 the welcome window lists the fields of the hardware snapshot, and a test checks that list against the real report, so it can never drift from what is sent.",
     "Od 1.8.8 (16 listopada 2026) odpowiedzi hck_GPT o prywatności mówią, co wysyła anonimowa telemetria, czy jest włączona i gdzie jest przełącznik. W 2.0.0 okno powitania wymienia pola migawki sprzętu, a test porównuje tę listę z prawdziwym raportem, więc nigdy nie rozjedzie się z tym, co jest wysyłane.",
     "Central lists its one connection to the outside, a licence line once a month, sent only with the admin's consent, and the security pages show how to check it. The demo on this site sends nothing.",
     "Central wymienia jedyne połączenie, które sam wykonuje na zewnątrz, linijkę licencji raz w miesiącu, wysyłaną tylko za zgodą administratora, a strony bezpieczeństwa pokazują, jak to sprawdzić. Demo na tej stronie nie wysyła niczego."),
    ("lesson-looks-only", "2.0.0",
     "A change needs a way back", "Zmiana potrzebuje drogi powrotu",
     "In 2.0.0 every change PC Workman makes is written down before it is made, and one place takes it back, also after a crash or a power cut. UNDO reads Windows back and says &ldquo;undone&rdquo; only when it really is as before.",
     "W 2.0.0 każda zmiana, którą robi PC Workman, jest zapisywana, zanim zostanie zrobiona, a jedno miejsce ją cofa, także po awarii albo zaniku prądu. UNDO odczytuje Windows z powrotem i mówi &bdquo;cofnięte&rdquo; tylko wtedy, gdy naprawdę jest jak przedtem.",
     "Central version 1 only looks: nothing in it changes anything on a PC (<code>operations.py</code>). That rule was written on 22 November 2026, a month before the first line of Central ran.",
     "Central w wersji 1 tylko patrzy: nic w nim niczego nie zmienia na komputerze (<code>operations.py</code>). Tę zasadę zapisano 22 listopada 2026, miesiąc przed uruchomieniem pierwszej linii Centrala."),
    ("lesson-languages", "2.0.0",
     "Two languages, every text", "Dwa języki, każdy tekst",
     "PC Workman 2.0.0 is Polish all the way and English all the way. In the Polish interface services carry the names Windows itself shows, and a test checks that every text the window uses exists in both language files, with exactly the same keys.",
     "PC Workman 2.0.0 jest w całości po polsku i w całości po angielsku. W polskim interfejsie usługi mają nazwy, które pokazuje sam Windows, a test sprawdza, że każdy tekst okna istnieje w obu plikach językowych i że oba mają dokładnie te same klucze.",
     "Every text in Central exists in English and Polish, and tests check it (<code>tests/test_operations.py</code>, <code>tests/test_details.py</code>). The demo on this site opens in either language.",
     "Każdy tekst w Centralu istnieje po angielsku i po polsku, a testy to sprawdzają (<code>tests/test_operations.py</code>, <code>tests/test_details.py</code>). Demo na tej stronie otwiera się w obu językach."),
    ("lesson-vm", "2.0.0",
     "Clean machines, then real ones", "Czyste maszyny, potem prawdziwe",
     "Before 2.0.0 went out, PC Workman ran two days on two clean Windows 11 virtual machines, with 320 starts in one night, and only then on a real PC. The tests can also show what a 1024x768 screen would cut (<code>tests/run_all.py --screen 1024x768</code>).",
     "Zanim 2.0.0 wyszedł, PC Workman pracował dwa dni na dwóch czystych maszynach wirtualnych z Windows 11, z 320 uruchomieniami w jedną noc, a dopiero potem na prawdziwym komputerze. Testy pokazują też, co ucięłoby się na ekranie 1024x768 (<code>tests/run_all.py --screen 1024x768</code>).",
     "Central is built and tested on simulated fleets. The real-hardware path is written and covered by tests. It waits for first tests on real PCs in classrooms, and this site will not say otherwise until they happen.",
     "Central jest zbudowany i przetestowany na symulowanych flotach. Ścieżka dla prawdziwego sprzętu jest napisana i pokryta testami. Czeka na pierwsze testy na prawdziwych komputerach w pracowniach, a ta strona nie powie nic innego, dopóki się nie odbędą."),
]


def lessons_html(lang: str) -> str:
    i = 0 if lang == "en" else 1
    a, b = ("In PC Workman", "In Central") if lang == "en" else ("W PC Workmanie", "W Centralu")
    out = []
    for n, (anchor, ver, ten, tpl, pen, ppl, cen, cpl) in enumerate(LESSONS, 1):
        out.append(f'<section class="ct-lesson" id="{anchor}"><h3><span class="n">{n}</span>{(ten, tpl)[i]} <small>{ver}</small></h3>'
                   f'<div class="ct-lesson__two"><div><b>{a}</b><p>{(pen, ppl)[i]}</p></div><div><b>{b}</b><p>{(cen, cpl)[i]}</p></div></div></section>')
    return "\n".join(out)


def facts(lang: str) -> str:
    rows = [("172,640", "lines of Python", "linii Pythona"), ("1,973", "automated tests", "testy automatyczne"),
            ("1,924", "commits on main", "commity na main"), ("38", "changelog entries", "wpisów w dzienniku zmian"),
            ("8", "lessons on this page", "lekcji na tej stronie"), ("22 Nov 2026", "Central's rules written, before its code", "zasady Centrala spisane, przed kodem")]
    i = 1 if lang == "en" else 2
    h = "Key facts" if lang == "en" else "Najważniejsze fakty"
    fix = (lambda s: s) if lang == "en" else (lambda s: s.replace(",", "&nbsp;").replace("22 Nov 2026", "22.11.2026"))
    return (f'<section class="ct-facts" id="key-facts" aria-labelledby="key-facts-h"><h2 id="key-facts-h">{h}</h2><dl>'
            + "".join(f"<div><dt>{r[i]}</dt><dd>{fix(r[0])}</dd></div>" for r in rows) + "</dl></section>")


def body(lang: str) -> str:
    en = lang == "en"
    T = {"title": PAGE[lang]["title"]}
    url = SITE + u("what-pc-workman-taught-us", lang).removesuffix(".html")
    why = ("<p>Monitoring tools are known for noise. The Google SRE book puts the rule in four words, &ldquo;every page should be actionable&rdquo;, "
           "and the Nagios documentation calls the opposite flapping: a state that changes so often it causes a storm of problem and recovery notifications. "
           "PC Workman answered it on one PC with an alert that speaks once, and lesson 3 is how Central answers it for forty.</p>") if en else \
          ("<p>Narzędzia do monitorowania słyną z szumu. Książka Google o SRE zamyka zasadę w czterech słowach: &bdquo;every page should be actionable&rdquo;, czyli każde powiadomienie ma wymagać działania, "
           "a dokumentacja Nagiosa nazywa przeciwieństwo flappingiem: stanem, który zmienia się tak często, że wywołuje burzę powiadomień o problemie i powrocie. "
           "PC Workman odpowiedział na to na jednym komputerze alarmem, który mówi raz, a lekcja 3 pokazuje, jak Central odpowiada na to dla czterdziestu.</p>")
    return f"""
{facts(lang)}
<h2 id="scale">{"The scale, counted" if en else "Skala, policzona"}</h2>
<p>{"Counted on 25 December 2026 from the public repository of PC Workman (commit d3511f8) and the GitHub API. Only files tracked by git, so no build folders, installers or third-party packages." if en else
"Policzone 25 grudnia 2026 z publicznego repozytorium PC Workmana (commit d3511f8) i z API GitHuba. Tylko pliki śledzone przez git, więc bez folderów kompilacji, instalatorów i pakietów innych autorów."}</p>
{scale_table(lang)}
<p class="ct-note">{"Not counted here: messages by email, Game Jolt and Bluesky, which are not kept in one place. Almost two years of PC Workman, from the first idea; the first line of code was written in June 2025, and the first public commit on GitHub is from 8 November 2025." if en else
"Tu niepoliczone: wiadomości przez e-mail, Game Jolt i Bluesky, które nie są zebrane w jednym miejscu. Prawie dwa lata PC Workmana, licząc od pierwszego pomysłu; pierwsza linijka kodu powstała w czerwcu 2025, a pierwszy publiczny commit na GitHubie jest z 8 listopada 2025."}</p>
<h2 id="timeline">{"Timeline, version by version" if en else "Oś czasu, wersja po wersji"}</h2>
{timeline_svg(lang)}
<h2 id="lessons">{"Eight lessons, and what Central does about each" if en else "Osiem lekcji i co Central robi z każdą"}</h2>
<p>{"Each lesson starts with what PC Workman does, dated by its public changelog, then says why Central does it the same way, with the file where that rule lives." if en else
"Każda lekcja zaczyna się od tego, co robi PC Workman, z datą z publicznego dziennika zmian, a potem mówi, dlaczego Central robi to tak samo, z plikiem, w którym ta zasada żyje."}</p>
{lessons_html(lang)}
<h2 id="evolution">{"From one window to a whole room" if en else "Od jednego okna do całej sali"}</h2>
<p>{"The main window of PC Workman across five versions, then Central. 1.9.8 dropped the matplotlib chart to make the window lighter, the hours a PC was off became a short banner in 1.9.7, and in 2.0.0 the chat opens with 48 hours of processor, memory and graphics card with breaks where the PC was off. Central's dashboards start from there." if en else
"Główne okno PC Workmana w pięciu wersjach, a potem Central. 1.9.8 porzucił wykres z matplotlib, żeby okno było lżejsze, godziny, gdy komputer był wyłączony, stały się krótkim paskiem w 1.9.7, a w 2.0.0 czat otwiera się wykresem 48 godzin procesora, pamięci i karty graficznej z przerwami tam, gdzie komputer był wyłączony. Dashboardy Centrala zaczynają od tego miejsca."}</p>
{evolution(lang)}
<h2 id="why">{"Why this matters" if en else "Dlaczego to ważne"}</h2>
{why}
<h3 id="sources">{"Sources" if en else "Źródła"}</h3>
{sources.items(["sre_monitoring", "nagios_flap"], lang)}
<h2 id="other-way">{"It also works the other way" if en else "Działa to też w drugą stronę"}</h2>
<p>{"Building the view for forty PCs showed what a single PC needs too: an activity log of what the program did and why, now in tests for the next PC Workman release." if en else
"Budowa widoku dla czterdziestu komputerów pokazała, czego potrzebuje też pojedynczy komputer: dziennika tego, co program zrobił i dlaczego, który jest już w testach na następne wydanie PC Workmana."}</p>
{try_demo(lang, "dashboard")}
{pearls.cite_line(T, lang, url, DATE)}
"""


PAGE = {
    "slug": "what-pc-workman-taught-us", "date": DATE, "published": DATE, "type": "TechArticle", "og": "/assets/images/central/03_main_dashboard_en.webp",
    "en": {
        "title": "What PC Workman Taught Us: 8 Lessons Built into Central",
        "crumb": "What PC Workman taught us",
        "desc": "Almost two years of PC Workman, counted: 172,640 lines of Python, 1,973 tests, and eight dated lessons that became rules in PC Workman Central.",
        "badge": "Central &middot; Where it comes from",
        "h1": "What PC Workman taught us, and what Central does with it",
        "tagline": "Almost two years of a free monitor for one Windows PC, counted and dated, and the rules it gave a monitor for a whole computer lab.",
        "summary": ("&ldquo;What PC Workman taught us&rdquo; is the record of what almost two years of building PC Workman, a free monitor for one Windows PC, changed in PC Workman Central, the version for a whole computer lab or office. "
                    "Each of the eight lessons starts with a dated entry of PC Workman's public changelog and ends with the rule Central follows because of it, with the file where that rule lives. "
                    "The numbers were counted from the public repository on 25 December 2026, and the method is written next to each one."),
        "toc": [("scale", "The scale, counted"), ("timeline", "Timeline"), ("lessons", "Eight lessons"), ("evolution", "From one window to a whole room"),
                ("why", "Why this matters"), ("other-way", "It also works the other way"), ("faq", "Questions")],
        "faq": [
            ("How big is PC Workman?", "On 25 December 2026 its public repository had 172,640 lines of Python in 560 files, 1,973 automated tests, 1,924 commits on main and 38 dated changelog entries, all counted from the files tracked by git."),
            ("Is PC Workman Central built on PC Workman's code?", "Central is a separate program, but its rules come from what PC Workman taught: each PC judged against its own normal, only measured readings, alerts that do not repeat, and saying exactly what leaves the computer."),
            ("Has Central been tested on real school PCs?", "Not yet. It is built and tested on simulated fleets, the real-hardware path is written and covered by tests, and it waits for first tests on real PCs in classrooms."),
        ],
        "related": [(u("history", "en"), "The history of Central, dated"), (u("features", "en"), "All features of PC Workman Central"),
                    ("/how-pc-workman-is-tested/", "How PC Workman is tested"), ("/blog/profile.html", "About the author")],
    },
    "pl": {
        "title": "Czego nauczył nas PC Workman: 8 lekcji wbudowanych w Central",
        "crumb": "Czego nauczył nas PC Workman",
        "desc": "Prawie dwa lata PC Workmana, policzone: 172 640 linii Pythona, 1973 testy i osiem lekcji z datami, które stały się zasadami Centrala.",
        "badge": "Central &middot; Skąd się wziął",
        "h1": "Czego nauczył nas PC Workman i co Central z tym robi",
        "tagline": "Prawie dwa lata darmowego monitora dla jednego komputera z Windows, policzone i opisane z datami, oraz zasady, które dał monitorowi całej pracowni.",
        "summary": ("&bdquo;Czego nauczył nas PC Workman&rdquo; to zapis tego, co prawie dwa lata budowy PC Workmana, darmowego monitora dla jednego komputera z Windows, zmieniło w PC Workman Central, wersji dla całej pracowni komputerowej albo biura. "
                    "Każda z ośmiu lekcji zaczyna się od wpisu z datą w publicznym dzienniku zmian PC Workmana i kończy zasadą, którą Central stosuje z tego powodu, z plikiem, w którym ta zasada żyje. "
                    "Liczby policzono z publicznego repozytorium 25 grudnia 2026, a metoda stoi obok każdej z nich."),
        "toc": [("scale", "Skala, policzona"), ("timeline", "Oś czasu"), ("lessons", "Osiem lekcji"), ("evolution", "Od jednego okna do całej sali"),
                ("why", "Dlaczego to ważne"), ("other-way", "Działa to też w drugą stronę"), ("faq", "Pytania")],
        "faq": [
            ("Jak duży jest PC Workman?", "25 grudnia 2026 jego publiczne repozytorium miało 172 640 linii Pythona w 560 plikach, 1973 testy automatyczne, 1924 commity na main i 38 wpisów z datą w dzienniku zmian, policzone z plików śledzonych przez git."),
            ("Czy PC Workman Central jest zbudowany na kodzie PC Workmana?", "Central to osobny program, ale jego zasady pochodzą z tego, czego nauczył PC Workman: każdy komputer oceniany względem własnej normy, tylko zmierzone odczyty, alarmy, które się nie powtarzają, i mówienie dokładnie, co wychodzi z komputera."),
            ("Czy Central był testowany na prawdziwych komputerach w szkole?", "Jeszcze nie. Jest zbudowany i przetestowany na symulowanych flotach, ścieżka dla prawdziwego sprzętu jest napisana i pokryta testami, a on czeka na pierwsze testy na prawdziwych komputerach w pracowniach."),
        ],
        "related": [(u("history", "pl"), "Historia Centrala, z datami"), (u("features", "pl"), "Wszystkie funkcje PC Workman Central"),
                    ("/how-pc-workman-is-tested/index_pl.html", "Jak testowany jest PC Workman"), ("/blog/profile_pl.html", "O autorze")],
    },
}
for _lang in ("en", "pl"):
    PAGE[_lang]["body"] = body(_lang)
    PAGE[_lang]["ld"] = {
        "about": [{"@id": SITE + "/central/#software"}, {"@id": SITE + "/#software"}],
        "citation": sources.ld(["sre_monitoring", "nagios_flap"]),
        "keywords": "PC Workman, PC Workman Central, lessons, monitoring, computer lab, alert fatigue" if _lang == "en" else
                    "PC Workman, PC Workman Central, lekcje, monitorowanie, pracownia komputerowa, zmęczenie alarmami",
        "image": SITE + ("/assets/images/central/03_main_dashboard_en.webp" if _lang == "en" else "/assets/images/central/12_main_dashboard_pl.webp"),
    }
PAGE["pl"]["og"] = "/assets/images/central/12_main_dashboard_pl.webp"

PAGES = [PAGE]
