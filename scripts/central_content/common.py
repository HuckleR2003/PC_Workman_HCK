"""Shared words and pieces of the Central pages."""

DATE = "2026-12-24"
DEMO = {"en": "/central/demo/", "pl": "/central/demo/index_pl.html"}
APP = "/central/demo/app/"
IMG = "/assets/images/central/"
# The public repository of the preview. Set the address once it is public, and the pages link it.
DEMO_REPO = None   # e.g. "https://github.com/HuckleR2003/PC_Workman_Central_Preview"

T = {
    "en": dict(summary="In short", updated="Updated", applies="Applies to:", status="Labels:", st_demo="works in the demo",
               st_plan="planned", st_never="never", toc="On this page", check_h="What we do, and how to check it yourself",
               check_p="Every line below is something you can verify without taking our word for it.",
               check_what="What Central does", check_how="How to check it yourself", faq="Questions",
               keep="Keep reading", related="Related", since_b="Preview", page_upd="page updated", also="and"),
    "pl": dict(summary="W skrócie", updated="Aktualizacja", applies="Dotyczy:", status="Oznaczenia:", st_demo="działa w demie",
               st_plan="planowane", st_never="nigdy", toc="Na tej stronie", check_h="Co robimy i jak to sprawdzić samemu",
               check_p="Każdą linijkę poniżej możesz sprawdzić bez wierzenia nam na słowo.",
               check_what="Co robi Central", check_how="Jak to sprawdzić samemu", faq="Pytania",
               keep="Czytaj dalej", related="Powiązane", since_b="Podgląd", page_upd="strona zaktualizowana", also="i"),
}

# names of parent pages in the breadcrumbs
TITLES = {
    "security": {"en": "Security", "pl": "Bezpieczeństwo"},
    "features": {"en": "Features", "pl": "Funkcje"},
}


def st(kind: str, lang: str) -> str:
    words = {"demo": ("works in the demo", "działa w demie"), "plan": ("planned", "planowane"), "written": ("written and tested", "napisane i przetestowane"),
             "never": ("never", "nigdy"), "now": ("decided", "postanowione")}[kind]
    return f'<span class="ct-st {kind}">{words[0] if lang == "en" else words[1]}</span>'


def u(slug: str, lang: str) -> str:
    base = "/central/" + (slug + "/" if slug else "")
    return base if lang == "en" else base + "index_pl.html"


def try_demo(lang: str, route: str = "", what: str = "") -> str:
    href = APP + (("?lang=pl" if lang == "pl" else "?lang=en") + (f"#/{route}" if route else ""))
    if lang == "en":
        txt = what or "Open this page of the demo. It runs in your browser on simulated data: nothing to install, nothing is sent."
        return f'<div class="ct-try"><a class="btn" href="{href}">Try it in the demo</a><span>{txt} <a href="{DEMO["en"]}">About the demo</a></span></div>'
    txt = what or "Otwórz tę stronę dema. Działa w Twojej przeglądarce na danych symulowanych: nic do instalowania, nic nie jest wysyłane."
    return f'<div class="ct-try"><a class="btn" href="{href}">Wypróbuj w demie</a><span>{txt} <a href="{DEMO["pl"]}">O demie</a></span></div>'


def shot(name: str, alt: str, cap: str, w: int = 1280, h: int = 720, lazy: bool = True) -> str:
    load = ' loading="lazy" decoding="async"' if lazy else ' fetchpriority="high"'
    return (f'<figure class="ft-shot"><img src="{IMG}{name}" alt="{alt}" width="{w}" height="{h}"{load}>'
            f"<figcaption>{cap}</figcaption></figure>")


# lesson anchors of /central/what-pc-workman-taught-us/ (taught.py), for links from other pages
LESSON_TITLES = {
    "lesson-measured": ("Lesson 1: measured, or nothing", "Lekcja 1: zmierzone albo nic"),
    "lesson-normal": ("Lesson 2: each PC has its own normal", "Lekcja 2: każdy komputer ma własną normę"),
    "lesson-alerts": ("Lesson 3: an alert says it once", "Lekcja 3: alarm mówi raz"),
    "lesson-freezes": ("Lesson 4: never make the window wait", "Lekcja 4: okno nigdy nie czeka"),
    "lesson-honesty": ("Lesson 5: say exactly what leaves the PC", "Lekcja 5: mów dokładnie, co wychodzi z komputera"),
    "lesson-looks-only": ("Lesson 6: a change needs a way back", "Lekcja 6: zmiana potrzebuje drogi powrotu"),
    "lesson-languages": ("Lesson 7: two languages, every text", "Lekcja 7: dwa języki, każdy tekst"),
    "lesson-vm": ("Lesson 8: clean machines, then real ones", "Lekcja 8: czyste maszyny, potem prawdziwe"),
    "evolution": ("From one window to a whole room", "Od jednego okna do całej sali"),
}


def taught_cta(lang: str, anchor: str = "") -> str:
    """The highlighted link to /central/what-pc-workman-taught-us/, to one lesson when an anchor is given."""
    href = u("what-pc-workman-taught-us", lang) + (f"#{anchor}" if anchor else "")
    if lang == "en":
        head, line = "What PC Workman taught us", (LESSON_TITLES[anchor][0] + ": the dated event in PC Workman, and the rule Central follows because of it."
                                                   if anchor else "Eight dated lessons from almost two years of PC Workman, counted, and the rule Central follows because of each.")
    else:
        head, line = "Czego nauczył nas PC Workman", (LESSON_TITLES[anchor][1] + ": zdarzenie z datą w PC Workmanie i zasada, którą Central stosuje z tego powodu."
                                                      if anchor else "Osiem lekcji z datami z prawie dwóch lat PC Workmana, policzonych, i zasada, którą Central stosuje z powodu każdej.")
    return f'<a class="ct-taught-cta" href="{href}"><b>{head} &rarr;</b><span>{line}</span></a>'


def author(lang: str) -> str:
    if lang == "en":
        bio = ("I build PC Workman and PC Workman Central on my own, in public, under my full name. "
               "Central grew out of PC Workman: what one PC learned about itself, a whole room can now learn together.")
        role = "Developer of PC Workman &middot; HCK_Labs"
    else:
        bio = ("Tworzę PC Workmana i PC Workman Central sam, publicznie, pod imieniem i nazwiskiem. "
               "Central wyrósł z PC Workmana: to, czego jeden komputer nauczył się o sobie, teraz może poznać cała sala.")
        role = "Twórca PC Workmana &middot; HCK_Labs"
    prof = "/blog/profile.html" if lang == "en" else "/blog/profile_pl.html"
    return f"""<div class="author-card">
            <a class="avatar-link" href="{prof}"><div class="avatar">MF</div></a>
            <div>
                <h4><a href="{prof}">Marcin Firmuga</a></h4>
                <div class="role">{role}</div>
                <p>{bio}</p>
                <div class="author-links">
                    <a href="https://github.com/HuckleR2003" target="_blank" rel="me noopener">GitHub</a>
                    <a href="https://orcid.org/0009-0005-4138-587X" target="_blank" rel="me noopener">ORCID</a>
                    <a href="https://linkedin.com/in/marcinfirmuga" target="_blank" rel="me noopener">LinkedIn</a>
                    <a href="https://x.com/hck_lab" target="_blank" rel="me noopener">X</a>
                </div>
            </div>
        </div>"""


def footer(lang: str) -> str:
    if lang == "en":
        return ('<a href="/central/">Central</a> &middot; <a href="/central/demo/">Demo</a> &middot; <a href="/central/security/">Security</a> &middot; '
                '<a href="/central/history/">History</a> &middot; <a href="/index_en.html">PC Workman</a> &middot; <a href="/download/">Download PC Workman</a>')
    return ('<a href="/central/index_pl.html">Central</a> &middot; <a href="/central/demo/index_pl.html">Demo</a> &middot; '
            '<a href="/central/security/index_pl.html">Bezpieczeństwo</a> &middot; <a href="/central/history/index_pl.html">Historia</a> &middot; '
            '<a href="/">PC Workman</a> &middot; <a href="/download/index_pl.html">Pobierz PC Workmana</a>')
