"""scripts/site_header.py - one header for the whole domain.

Writes the header into every page under docs/. Links, labels and sections live in this file,
the looks in docs/assets/css/site-header.css, the behaviour in docs/assets/js/site-header.js.
Safe to run again at any time: a page that is already right is not touched.

    py scripts/site_header.py            # write all pages
    py scripts/site_header.py --check    # change nothing, exit 1 if a page is out of date
    py scripts/site_header.py --list     # show which page gets which header

Run it after any generator that writes new pages (security series, weekly series, articles).
"""
import os
import posixpath
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
VERSION = "20261212"

# Where the words "HCK Labs" in the logo lead. Today: the front page of the domain. Change these two
# lines to /hck-labs/ the day that page tells the whole story.
HCK_HOME = {"en": "/index_en.html", "pl": "/"}

SKIP_DIRS = ("backup", "1.5.0_official_annouce_screens", "kierowca", "hire")
SKIP_FILES = ("google9bc8246e2e876106.html",)
# The Central and hck_GPT demo apps are the programs themselves (noindex, their own header): only their landing pages get ours.
SKIP_PREFIXES = ("central/demo/app/", "features/hck-gpt/demo/app/")

# Guides about making the game. They wear the Scaling Laws header, not the PC Workman one.
GAME_GUIDES = {
    "ai-accelerator-depreciation", "bug-reports-that-mean-something", "game-balance-tests", "godot-to-unity",
    "indie-game-release-cadence", "save-migration-without-breaking-saves", "tycoon-game-economy",
    "unity-deterministic-random", "unity-screenshot-tests", "unity-testable-game-logic",
    "unity-ui-toolkit-uss-limitations", "unreachable-code-in-games", "why-solo-game-projects-die",
}
GAME_POSTS = {"scaling-laws-first-build", "forty-eight-days", "the-fund-i-wrote-off"}
SECURITY_GUIDES = {"security", "verify-a-windows-app-before-you-run-it", "pc-workman-fully-offline",
                   "monitor-school-office-pcs-without-spying", "what-every-button-does",
                   "deep-windows-access-safely"}
ABOUT_POSTS = {"profile.html", "profile_pl.html"}


def p(en, pl=None):
    """Both language versions of a folder page: /x/ and /x/index_pl.html."""
    return {"en": en, "pl": pl or en + "index_pl.html"}


URL = {
    "home": {"en": "/index_en.html", "pl": "/"},
    "features": p("/features/"), "roadmap": p("/roadmap/"), "blog": p("/blog/"), "guides": p("/guides/"),
    "security": {"en": "/SECURITY_report.html", "pl": "/SECURITY_report_pl.html"},
    "privacy": {"en": "/privacy_en.html", "pl": "/privacy.html"},
    "trust": p("/trust/"), "download": p("/download/"), "alternatives": p("/alternatives/"),
    "central": p("/central/"), "central-plan": p("/central/plan/"), "central-demo": p("/central/demo/"),
    "central-sec": p("/central/security/"), "central-hist": p("/central/history/"), "central-feat": p("/central/features/"),
    "central-app": {"en": "/central/demo/app/?lang=en", "pl": "/central/demo/app/?lang=pl"},
    "me": {"en": "/blog/profile.html", "pl": "/blog/profile_pl.html"}, "cv": p("/cv/"),
    "hck": p("/hck-labs/"), "sl": p("/hck-labs/scaling-laws/"),
    "sl-dev": p("/hck-labs/scaling-laws/development/"), "sl-road": p("/hck-labs/scaling-laws/roadmap/"),
    "sl-log": p("/hck-labs/scaling-laws/devlog/"), "sl-media": p("/hck-labs/scaling-laws/media/"),
    "sl-feed": p("/hck-labs/scaling-laws/feedback/"),
    "mon": p("/blog/monday-grind-blueprint/"), "wed": p("/blog/wednesday-code-autopsy/"),
    "fri": p("/blog/friday-shipped-scarred/"),
    "taxi": p("/blog/from-taxi-to-developer/"), "fourteen": p("/blog/fourteen-months/"),
    "r198": p("/blog/pc-workman-1-9-8-what-it-learned/"),
}


def g(slug):
    return p(f"/guides/{slug}/")


def f(slug):
    return p(f"/features/{slug}/")


T = {
    "en": dict(nav="Primary navigation", apps="HCK Labs projects", ctx="In this section", open="Open the menu",
               close="Close the menu", lang="Language", home="HCK Labs / PC Workman, home page", hck="HCK Labs, home page",
               tag="free monitor for Windows", features="Features", roadmap="Roadmap", articles="Articles", guides="Guides",
               security="Security", privacy="Privacy", me="About me", compare="Compare", trust="Trust", dl="Download", dl2="free, no account",
               pcw2="Free Windows monitor", cen2="For schools and offices, demo online", sl2="AI lab tycoon game",
               game="The game", how="How it works", devlog="Devlog", media="Media", feedback="Feedback", source="Source code",
               play="Play now", play2="free build 0.8.0", projects="Projects", about="About", cv="CV",
               demo="Try the demo", demo2="in your browser",
               story="My story", story2="from a taxi to IT"),
    "pl": dict(nav="Nawigacja główna", apps="Projekty HCK Labs", ctx="W tym dziale", open="Otwórz menu",
               close="Zamknij menu", lang="Język", home="HCK Labs / PC Workman, strona główna", hck="HCK Labs, strona główna",
               tag="darmowy monitor dla Windows", features="Funkcje", roadmap="Roadmapa", articles="Artykuły", guides="Poradniki",
               security="Bezpieczeństwo", privacy="Prywatność", me="O mnie", compare="Porównaj", trust="Zaufanie", dl="Pobierz", dl2="za darmo, bez konta",
               pcw2="Darmowy monitor Windows", cen2="Dla szkół i firm, demo online", sl2="Gra o laboratorium AI",
               game="O grze", how="Jak to działa", devlog="Devlog", media="Media", feedback="Opinie", source="Kod źródłowy",
               play="Zagraj", play2="darmowa wersja 0.8.0", projects="Projekty", about="O HCK Labs", cv="CV",
               demo="Wypróbuj demo", demo2="w przeglądarce",
               story="Moja historia", story2="z taksówki do IT"),
}

# section -> (words after the slash, key of the hub, which link in the header is "here", third row)
SECTION = {
    "home": (None, None, None, None),
    "404": (("page not found", "nie ma takiej strony"), None, None, None),
    "features": (("features", "funkcje"), "features", "features", "features"),
    "alternatives": (("alternatives", "alternatywy"), "alternatives", "alternatives", "alternatives"),
    "roadmap": (("roadmap", "roadmapa"), "roadmap", "roadmap", None),
    "download": (("download", "pobierz"), "download", "download", None),
    "blog": (("blog", "blog"), "blog", "blog", "blog"),
    "guides": (("guides", "poradniki"), "guides", "guides", "guides"),
    "what-is-pc-workman": (("facts", "fakty"), None, None, None),
    "how-pc-workman-is-tested": (("tests", "testy"), "trust", "trust", "security"),
    "feedback": (("contact", "kontakt"), None, None, None),
    "security": (("security", "bezpieczeństwo"), "security", "security", "security"),
    "privacy": (("privacy", "prywatność"), "privacy", "privacy", "security"),
    "trust": (("trust", "zaufanie"), "trust", "trust", "security"),
    "central": (("central", "central"), "central", None, "central"),
    "about": (("about me", "o mnie"), "me", "me", "about"),
    "cv": (("cv", "cv"), "cv", None, "about"),
    "sl": (("the game", "gra"), "sl", "sl", "sl-home"),
    "sl-dev": (("how it works", "jak to działa"), "sl-dev", "sl-dev", "sl"),
    "sl-road": (("roadmap", "roadmapa"), "sl-road", "sl-road", None),
    "sl-log": (("devlog", "devlog"), "sl-log", "sl-log", "sl"),
    "sl-media": (("media", "media"), "sl-media", "sl-media", "sl"),
    "sl-feed": (("feedback", "opinie"), "sl-feed", "sl-feed", "sl"),
    "sl-make": (("making of", "kulisy"), "sl-log", None, "sl"),
    "hck": (("software and games", "programy i gry"), None, None, None),
}

# third row: (english, polish, address, extra class)
CTX = {
    "blog": [("Monday Grind", "Poniedziałki: Grind", URL["mon"], "s-mon"), ("Wednesday Code Autopsy", "Środy: Code Autopsy", URL["wed"], "s-wed"),
             ("Friday Shipped & Scarred", "Piątki: Shipped & Scarred", URL["fri"], "s-fri"),
             ("From a taxi to my first contract", "Z taksówki do umowy", URL["taxi"], ""),
             ("Fourteen months", "Czternaście miesięcy", URL["fourteen"], ""),
             ("What 1.9.8 learned", "Czego nauczyła się 1.9.8", URL["r198"], "")],
    "guides": [("Step by step", "Krok po kroku", p("/guides/#steps", "/guides/index_pl.html#steps"), "s-steps"), ("Windows errors", "Błędy Windows", g("windows-errors"), ""), ("High RAM usage", "Wysokie użycie RAM", g("why-is-my-ram-usage-so-high"), ""),
               ("Kernel-Power 41", "Kernel-Power 41", g("pc-restarts-while-gaming-kernel-power-41"), ""),
               ("What is this process?", "Co to za proces?", g("what-is-this-process"), ""),
               ("522 processes, one list", "Lista 522 procesów", g("windows-processes"), ""),
               ("Slow after an update", "Wolny po aktualizacji", g("windows-11-slow-after-update"), ""),
               ("Are cleaners safe?", "Czy cleanery są bezpieczne?", g("are-pc-cleaners-safe"), ""),
               ("Security series", "Seria o bezpieczeństwie", g("security"), "")],
    "features": [("New in 2.0.0", "Nowe w 2.0.0", f("pc-workman-2-0"), ""), ("Can I run it", "Czy pójdzie gra", f("can-i-run-it"), ""),
                 ("hck_GPT", "hck_GPT", f("hck-gpt"), ""), ("In-game overlay", "Nakładka w grze", f("overlay"), ""),
                 ("Learning centre", "Centrum nauki", f("learning"), ""), ("Startup manager", "Autostart", f("startup-manager"), ""),
                 ("Services", "Usługi", f("services-manager"), ""), ("TURBO", "TURBO", f("turbo"), ""),
                 ("Health report", "Raport zdrowia", f("health-report"), ""), ("Fan dashboard", "Wentylatory", f("fan-dashboard"), ""),
                 ("Compare with others", "Porównaj z innymi", URL["alternatives"], "")],
    "alternatives": [("HWiNFO", "HWiNFO", p("/alternatives/hwinfo/"), ""), ("CCleaner", "CCleaner", p("/alternatives/ccleaner/"), ""),
                     ("AIDA64", "AIDA64", p("/alternatives/aida64/"), ""),
                     ("Glary Utilities", "Glary Utilities", p("/alternatives/glary-utilities/"), ""),
                     ("ASUS GPU Tweak", "ASUS GPU Tweak", p("/alternatives/asus-gpu-tweak/"), ""),
                     ("All comparisons", "Wszystkie porównania", URL["alternatives"], "")],
    "security": [("Security centre", "Centrum bezpieczeństwa", URL["security"], ""), ("Trust and transparency", "Zaufanie i jawność", URL["trust"], ""),
                 ("Privacy policy", "Polityka prywatności", URL["privacy"], ""), ("Works fully offline", "Pełny offline", g("pc-workman-fully-offline"), ""),
                 ("Verify an app yourself", "Sprawdź program sam", g("verify-a-windows-app-before-you-run-it"), ""),
                 ("What every button does", "Co robi każdy przycisk", g("what-every-button-does"), "")],
    "central": [("Overview", "Przegląd", URL["central"], ""), ("Demo", "Demo", URL["central-demo"], ""),
                ("Features", "Funkcje", URL["central-feat"], ""), ("Security", "Bezpieczeństwo", URL["central-sec"], ""),
                ("History", "Historia", URL["central-hist"], ""), ("The plan", "Plan", URL["central-plan"], ""),
                ("Monitoring without spying", "Monitoring bez szpiegowania", g("monitor-school-office-pcs-without-spying"), "")],
    "about": [("Who I am", "Kim jestem", URL["me"], ""), ("From a taxi to my first contract", "Z taksówki do umowy", URL["taxi"], ""),
              ("Fourteen months", "Czternaście miesięcy", URL["fourteen"], ""), ("CV", "CV", URL["cv"], "")],
    "sl-home": [("What you do", "Co robisz", "#features", ""), ("Rivals", "Rywale", "#rivals", ""), ("What's new", "Co nowego", "#next-build", ""),
                ("Author", "Autor", "#author", "")],
    "sl": [("Proving a game is winnable", "Czy grę da się wygrać", g("game-balance-tests"), ""),
           ("Economy design", "Projekt ekonomii", g("tycoon-game-economy"), ""),
           ("Godot or Unity", "Godot czy Unity", g("godot-to-unity"), ""),
           ("42 save formats, no broken saves", "42 formaty zapisu", g("save-migration-without-breaking-saves"), ""),
           ("Deterministic random", "Losowość z ziarna", g("unity-deterministic-random"), ""),
           ("Why solo games die", "Dlaczego gry solo umierają", g("why-solo-game-projects-die"), "")],
}

ICON = {
    "pcw": '<svg class="i-bar" viewBox="0 0 24 24" aria-hidden="true"><rect class="b1" x="2.5" y="10" width="5" height="11.5" rx="1.6"/><rect class="b2" x="9.5" y="5.5" width="5" height="16" rx="1.6"/><rect class="b3" x="16.5" y="2.5" width="5" height="19" rx="1.6"/></svg>',
    "central": '<svg class="i-room" viewBox="0 0 24 24" aria-hidden="true"><rect x="1" y="4" width="6.2" height="6.4" rx="1.6"/><rect x="8.9" y="4" width="6.2" height="6.4" rx="1.6"/><rect x="16.8" y="4" width="6.2" height="6.4" rx="1.6"/><rect x="1" y="13.6" width="6.2" height="6.4" rx="1.6"/><rect x="8.9" y="13.6" width="6.2" height="6.4" rx="1.6"/><rect x="16.8" y="13.6" width="6.2" height="6.4" rx="1.6"/></svg>',
    "sl": '<svg class="i-law" viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 20.5C11 20 16.5 14.5 20.6 4.4"/><circle cx="2.8" cy="20.4" r="2"/><circle cx="13" cy="15.9" r="2"/><circle cx="20.8" cy="4" r="2.5"/></svg>',
    "dl": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path class="ar" d="M12 3v11m-4.6-4.4L12 14.2l4.6-4.6"/><path d="M4 20.2h16"/></svg>',
    "play": '<svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true"><path d="M7 4.2c0-1 1-1.6 1.9-1.1l12 7.1c.9.5.9 1.8 0 2.3l-12 7.1c-.8.5-1.9-.1-1.9-1.1z"/></svg>',
    "story": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 6.6C9.8 4.9 6.9 4.3 3.5 4.5v13.6c3.4-.2 6.3.4 8.5 2.1 2.2-1.7 5.1-2.3 8.5-2.1V4.5c-3.4-.2-6.3.4-8.5 2.1z"/><path d="M12 6.6v13.2"/></svg>',
}
FACE = '<img src="/assets/images/marcin/marcin-avatar-nav.webp" width="19" height="19" alt="">'

START = "<!-- HEADER:START (written by scripts/site_header.py, do not edit here) -->"
END = "<!-- HEADER:END -->"
CSS = f'<link rel="stylesheet" href="/assets/css/site-header.css?v={VERSION}">'
JS = f'<script src="/assets/js/site-header.js?v={VERSION}" defer></script>'
FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">\n'
         '    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
         '    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;900&family=JetBrains+Mono:wght@400;700&display=swap">')


def esc(s):
    return s.replace("&", "&amp;")


def classify(path):
    """docs-relative path -> (product, section)."""
    parts = path.split("/")
    top, sub = parts[0], (parts[1] if len(parts) > 2 else "")
    if path in ("index.html", "index_en.html"):
        return "pcw", "home"
    if path == "404.html":
        return "pcw", "404"
    if top.startswith("SECURITY_report"):
        return "pcw", "security"
    if top.startswith("privacy"):
        return "pcw", "privacy"
    if top == "hck-labs":
        if sub != "scaling-laws":
            return "hck", "hck"
        page = parts[2] if len(parts) > 3 else ""
        return "sl", {"development": "sl-dev", "roadmap": "sl-road", "devlog": "sl-log", "media": "sl-media", "feedback": "sl-feed"}.get(page, "sl")
    if top == "guides" and sub in GAME_GUIDES or top == "blog" and sub in GAME_POSTS:
        return "sl", "sl-make"
    if top == "guides" and sub in SECURITY_GUIDES:
        return "pcw", "security"
    if top == "blog" and parts[-1] in ABOUT_POSTS:
        return "pcw", "about"
    if top == "central":
        return "central", "central"
    if top in SECTION:
        return "pcw", top
    raise SystemExit(f"no section for {path}: add it to classify()")


def here(path):
    """The address a page is reached at, as written in links."""
    if path == "index.html":
        return "/"
    return "/" + (path[:-len("index.html")] if path.endswith("/index.html") else path)


# Links that get a small strip of colour under them (colours: site-header.css, data-b)
BARS = ("blog", "guides", "me", "hck", "alternatives", "trust", "sl-log", "sl-media", "sl-feed", "cv")


def link(href, text, current, cls="", extra=""):
    c = f' class="{cls}"' if cls else ""
    a = ' aria-current="page"' if current else ""
    return f'<a{c} href="{href}"{a}{extra}>{text}</a>'


def header(path, lang, langs):
    product, section = classify(path)
    t, me = T[lang], here(path)
    i = 0 if lang == "en" else 1
    words, hub, active, ctx = SECTION[section]
    u = {k: v[lang] for k, v in URL.items()}

    # logo
    hck = 'HCK<i class="hdr__us"> </i>Labs'
    slash = '<span class="hdr__sl">/</span>'
    if product in ("pcw", "central"):
        line1 = f'<a href="{u["home"]}" aria-label="{t["home"]}">{hck}{slash}PC Workman</a>'
    elif product == "sl":
        line1 = f'<a href="{HCK_HOME[lang]}" aria-label="{t["hck"]}">{hck}</a>{slash}<a href="{u["sl"]}">Scaling Laws</a>'
    else:
        line1 = f'<a href="{HCK_HOME[lang]}" aria-label="{t["hck"]}">{hck}</a>'
    if words is None:
        line2 = f'<span class="hdr__l2 is-tag"><b>/</b>{t["tag"]}</span>'
    elif hub is None:
        line2 = f'<span class="hdr__l2 is-tag"><b>/</b>{words[i]}</span>'
    else:
        line2 = f'<a class="hdr__l2" href="{u[hub]}"><b>/</b>{words[i]}</a>'

    # pairs
    def pair(*items, extra=False):
        out = []
        for key, href, text in items:
            ext = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
            if key in BARS:
                ext += f' data-b="{key}"'
            out.append(link(href, (FACE if key == "me" else "") + text, key is not None and key == active, extra=ext))
        return f'<div class="hdr__pair{" is-extra" if extra else ""}">' + "".join(out) + "</div>"

    if product in ("pcw", "central"):
        pairs = [pair(("features", u["features"], t["features"]), ("roadmap", u["roadmap"], t["roadmap"])),
                 pair(("blog", u["blog"], t["articles"]), ("guides", u["guides"], t["guides"])),
                 pair(("security", u["security"], t["security"]), ("privacy", u["privacy"], t["privacy"])),
                 pair(("me", u["me"], t["me"]), ("hck", u["hck"], "HCK Labs")),
                 pair(("alternatives", u["alternatives"], t["compare"]), ("trust", u["trust"], t["trust"]), extra=True)]
        cta = (u["download"], ICON["dl"], t["dl"], t["dl2"], active == "download")
        if product == "central":
            cta = (u["central-app"], ICON["play"], t["demo"], t["demo2"], False)
    elif product == "sl":
        pairs = [pair(("sl", u["sl"], t["game"]), ("sl-road", u["sl-road"], t["roadmap"])),
                 pair(("sl-dev", u["sl-dev"], t["how"]), ("sl-log", u["sl-log"], t["devlog"])),
                 pair(("sl-media", u["sl-media"], t["media"]), ("sl-feed", u["sl-feed"], t["feedback"])),
                 pair(("me", u["me"], t["me"]), (None, "https://github.com/HuckleR2003/ScalingLaws-AI", t["source"]))]
        cta = (("" if section == "sl" else u["sl"]) + "#get", ICON["play"], t["play"], t["play2"], False)
    else:
        hub = "" if path in ("hck-labs/index.html", "hck-labs/index_pl.html") else u["hck"]   # subpages link back to the hub
        pairs = [pair((None, hub + "#projects", t["projects"]), (None, hub + "#about", t["about"])),
                 pair(("blog", u["blog"], t["articles"]), ("guides", u["guides"], t["guides"])),
                 pair(("me", u["me"], t["me"]), ("cv", u["cv"], t["cv"])),
                 pair((None, "https://github.com/HuckleR2003", "GitHub"), (None, "https://linkedin.com/in/marcinfirmuga", "LinkedIn"))]
        cta = (u["taxi"], ICON["story"], t["story"], t["story2"], False)

    # products
    def app(key, href, name, small):
        a = ' aria-current="true"' if key == product else ""
        return f'<a class="hdr__app" href="{href}"{a}>{ICON[key]}<span><strong>{name}</strong><small>{small}</small></span></a>'
    apps = app("pcw", u["home"], "PC Workman", t["pcw2"]) + app("central", u["central"], "Central", t["cen2"]) + app("sl", u["sl"], "Scaling Laws", t["sl2"])

    # language
    ls = "".join(f'<a href="{h}" data-lang="{l}" lang="{l}" hreflang="{l}"' + (' class="active" aria-current="true"' if l == lang and path != "404.html" else "") + f">{l.upper()}</a>"
                 for l, h in (("pl", langs["pl"]), ("en", langs["en"])))

    # third row
    row = ""
    if ctx:
        chips = []
        for en, pl, href, cls in CTX[ctx]:
            h = href if isinstance(href, str) else href[lang]
            chips.append(link(h, esc(pl if i else en), h == me, cls))
        row = f'\n        <nav class="hdr__ctx" aria-label="{t["ctx"]}"><div>{"".join(chips)}</div></nav>'

    return f"""{START}
    <header class="hdr" id="siteHeader" data-p="{product}">
        <div class="hdr__bar">
            <div class="hdr__brand">
                <span class="hdr__mark" aria-hidden="true"></span>
                <div class="hdr__names"><div class="hdr__l1">{line1}</div>{line2}</div>
            </div>
            {link(cta[0], f"{cta[1]}<span><strong>{cta[2]}</strong><small>{cta[3]}</small></span>", cta[4], "hdr__cta")}
            <button class="hdr__burger" type="button" aria-expanded="false" aria-controls="hdrMenu" aria-label="{t["open"]}" data-open="{t["open"]}" data-close="{t["close"]}"><span></span></button>
            <div class="hdr__menu" id="hdrMenu">
                <nav class="hdr__nav" aria-label="{t["nav"]}">{"".join(pairs)}</nav>
                <nav class="hdr__apps" aria-label="{t["apps"]}">{apps}</nav>
                <div class="hdr__lang" role="group" aria-label="{t["lang"]}">{ls}</div>
            </div>
        </div>{row}
    </header>
    {END}"""


# ── reading and writing pages ────────────────────────────────────────────────

BLOCK = re.compile(re.escape(START) + r".*?" + re.escape(END), re.S)
OLD_TOP = re.compile(r'(?:<!--[^>]*[Tt]op nav[^>]*-->\s*)?<nav class="global-topnav".*?</nav>', re.S)
OLD_HCK = re.compile(r'<header class="hck-site-header">.*?</header>', re.S)


def absolute(href, path):
    if href.startswith(("/", "http")):
        return "/" if href == "/index.html" else href
    a = "/" + posixpath.normpath(posixpath.join(posixpath.dirname(path), href)) + ("/" if href.endswith("/") or href in (".", "./") else "")
    return "/" if a == "/index.html" else a.replace("//", "/")


def find_langs(text, path):
    m = re.search(r'<div class="hdr__lang".*?</div>', text, re.S) or re.search(r'<span class="gt-lang">.*?</span>\s*</nav>', text, re.S)
    out = {}
    if m:
        for a in re.finditer(r'<a href="([^"]*)"[^>]*data-lang="(pl|en)"', m.group(0)):
            out[a.group(2)] = absolute(a.group(1), path)
        for a in re.finditer(r'<a href="([^"]*)"[^>]*>(PL|EN)</a>', m.group(0)):
            out.setdefault(a.group(2).lower(), absolute(a.group(1), path))
    if len(out) == 2:
        return out
    if path.endswith("index.html") or path.endswith("index_pl.html"):
        d = "/" + path.rsplit("/", 1)[0] + "/"
        return {"en": d, "pl": d + "index_pl.html"}
    raise SystemExit(f"cannot find the other language of {path}")


def exists(href):
    h = href.split("#")[0].split("?")[0]
    if not h or h.startswith("http"):
        return True
    h = h.lstrip("/")
    full = os.path.join(DOCS, h + "index.html" if h == "" or h.endswith("/") else h)
    return os.path.exists(full)


def rebuild(text, path):
    lang = "pl" if re.search(r'<html[^>]*lang="pl', text) else "en"
    head = header(path, lang, find_langs(text, path))
    for h in re.findall(r'href="([^"]*)"', head):
        if not exists(h):
            raise SystemExit(f"{path}: the header would link to a missing page: {h}")
    for rx in (BLOCK, OLD_TOP, OLD_HCK):
        new, n = rx.subn(lambda _: head, text, count=1)
        if n:
            break
    else:
        new, n = re.subn(r"(<body[^>]*>)", lambda m: m.group(1) + "\n    " + head, text, count=1)
        if not n:
            raise SystemExit(f"{path}: no <body>")
    # stylesheet: in the place of the old one, otherwise last in <head>
    new = re.sub(r'[ \t]*<link rel="stylesheet" href="/assets/css/site-header\.css[^>]*>\n', "", new) if "/assets/css/topnav.css" in new else new
    if "site-header.css" in new:
        new = re.sub(r'<link rel="stylesheet" href="/assets/css/site-header\.css[^>]*>', CSS, new)
    elif "/assets/css/topnav.css" in new:
        new = re.sub(r'<link[^>]*href="/assets/css/topnav\.css[^>]*>', CSS, new, count=1)
    else:
        new = new.replace("</head>", "    " + CSS + "\n</head>", 1)
    if "JetBrains+Mono" not in new:
        new = new.replace(CSS, FONTS + "\n    " + CSS, 1)
    # script
    if "site-header.js" in new:
        new = re.sub(r'<script src="/assets/js/site-header\.js[^>]*></script>', JS, new)
    elif "/assets/js/topnav.js" in new:
        new = re.sub(r'<script[^>]*src="/assets/js/topnav\.js[^>]*></script>', JS, new, count=1)
    else:
        k = new.rindex("</body>")
        new = new[:k] + "    " + JS + "\n" + new[k:]
    return new


def pages():
    for d, dirs, files in os.walk(DOCS):
        dirs[:] = sorted(x for x in dirs if x not in SKIP_DIRS)
        for name in sorted(files):
            rel = os.path.relpath(os.path.join(d, name), DOCS).replace("\\", "/")
            if name.endswith(".html") and name not in SKIP_FILES and not rel.startswith(SKIP_PREFIXES):
                yield rel


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    stale, total = [], 0
    for path in pages():
        total += 1
        if "--list" in argv:
            print("%-8s %-12s %s" % (*classify(path), path))
            continue
        full = os.path.join(DOCS, path)
        with open(full, encoding="utf-8", newline="") as fh:
            raw = fh.read()
        crlf = raw.count("\r\n") > raw.count("\n") / 2
        new = rebuild(raw.replace("\r\n", "\n"), path)
        new = new.replace("\n", "\r\n") if crlf else new
        if new != raw:
            stale.append(path)
            if "--check" not in argv:
                with open(full, "w", encoding="utf-8", newline="") as fh:
                    fh.write(new)
    if "--list" in argv:
        return 0
    print(f"{total} pages, {len(stale)} {'out of date' if '--check' in argv else 'written'}")
    return 1 if stale and "--check" in argv else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
