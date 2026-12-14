"""scripts/home_page.py - the two parts of the home page that change often.

1. The show next to the headline: six short clips of the program (docs/assets/video/tour-*.mp4).
   To add or swap a clip: put tour-<name>.mp4 and tour-<name>.webp (first frame) there, edit CLIPS, run.
2. "Fresh from the blog": the newest post of each weekly series, read from the series pages.

    py scripts/home_page.py
"""
import html
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
from home_sections import faq, home
from home_stories import for_llms

DOCS = os.path.join(ROOT, "docs")
V = "20261212"
APP = "PC Workman HCK"
VER = "v1.9.8"

# file, tab, headline, one sentence, page of the feature
CLIPS = [
    ("dashboard", ("Dashboard", "Everything at a glance", "CPU, GPU, RAM and the programs using them right now. Point at a name and it tells you what it is.", "/features/"),
                  ("Pulpit", "Wszystko na jednym ekranie", "Procesor, karta, pamięć i programy, które z nich korzystają. Najedź na nazwę, a dowiesz się, co to jest.", "/features/index_pl.html")),
    ("health", ("Health report", "One score, and what to do first", "It shows what pulls the score down. One click and hck_GPT walks you through it step by step.", "/features/health-report/"),
               ("Raport zdrowia", "Jedna ocena i co zrobić najpierw", "Widzisz, co obniża wynik. Jedno kliknięcie i hck_GPT prowadzi cię krok po kroku.", "/features/health-report/index_pl.html")),
    ("process", ("Processes", "What is this process?", "Who signed it, where it lives and whether you can trust it. hck_GPT answers on your PC, without a cloud.", "/features/process-center/"),
                ("Procesy", "Co to za proces?", "Kto go podpisał, gdzie leży i czy można mu ufać. hck_GPT odpowiada na twoim komputerze, bez chmury.", "/features/process-center/index_pl.html")),
    ("overlay", ("Game overlay", "Your stats in the game", "Pick a ready layout or build your own. It shows exactly what you choose, in borderless and windowed games.", "/features/overlay/"),
                ("Nakładka w grze", "Twoje statystyki w grze", "Wybierz gotowy układ albo złóż własny. Pokazuje dokładnie to, co wybierzesz, w grach w oknie i bez ramki.", "/features/overlay/index_pl.html")),
    ("learning", ("Learning", "It learns what is normal for your PC", "It remembers your usual temperatures for every kind of load, so a warning means something.", "/features/learning/"),
                 ("Nauka", "Uczy się, co jest normalne u ciebie", "Pamięta zwykłe temperatury przy każdym rodzaju obciążenia, więc ostrzeżenie naprawdę coś znaczy.", "/features/learning/index_pl.html")),
    ("startup", ("Startup", "Everything that starts with Windows", "See each entry and who added it, turn off what you do not need and turn it back on when you change your mind.", "/features/startup-manager/"),
                ("Autostart", "Wszystko, co startuje z Windows", "Widzisz każdy wpis i kto go dodał. Wyłączasz zbędne, a gdy zmienisz zdanie, włączasz z powrotem.", "/features/startup-manager/index_pl.html")),
]
WORDS = {"en": dict(label="PC Workman in action, six short clips", more="See how it works", play="Play the clips", pause="Pause the clips", tabs="Choose a clip", fresh="Fresh from the blog", blog="/blog/", alt="clip of the program"),
         "pl": dict(label="PC Workman w akcji, sześć krótkich filmów", more="Zobacz, jak działa", play="Odtwarzaj filmy", pause="Zatrzymaj filmy", tabs="Wybierz film", fresh="Świeżo z bloga", blog="/blog/index_pl.html", alt="film z programu")}
SERIES = [("monday-grind-blueprint", "fresh-mon", ("MON", "PON"), "Monday Grind Blueprint"),
          ("wednesday-code-autopsy", "fresh-wed", ("WED", "ŚR"), "Wednesday Code Autopsy"),
          ("friday-shipped-scarred", "fresh-fri", ("FRI", "PT"), "Friday Shipped &amp; Scarred")]


def tour(lang):
    w, i = WORDS[lang], 1 if lang == "en" else 2
    e = html.escape
    wins, caps, tabs = [], [], []
    for k, c in enumerate(CLIPS):
        name, (tab, head, text, href) = c[0], c[i]
        for ext in ("mp4", "webp"):
            assert os.path.exists(os.path.join(DOCS, "assets", "video", f"tour-{name}.{ext}")), name
        assert os.path.exists(os.path.join(DOCS, *(href.strip("/") + ("/index.html" if href.endswith("/") else "")).split("/"))), href
        on = " is-on" if k == 0 else " is-next" if k == 1 else ""
        src = f"/assets/video/tour-{name}.mp4?v={V}"
        wins.append(f'<div class="tour__win{on}"><div class="tour__bar" aria-hidden="true"><i></i><i></i><i></i><span>{APP}</span><em>{VER}</em></div>'
                    f'<video muted playsinline disablepictureinpicture preload="none" width="1296" height="640" {"poster" if k < 2 else "data-poster"}="/assets/video/tour-{name}.webp?v={V}" data-src="{src}" aria-label="{e(tab)}, {w["alt"]}"></video></div>')
        caps.append(f'<div class="{"is-on" if k == 0 else ""}"><h2>{e(head)}</h2><p>{e(text)} <a href="{href}">{w["more"]} &rarr;</a></p></div>')
        tabs.append(f'<button type="button" class="{"is-on" if k == 0 else ""}" aria-pressed="{"true" if k == 0 else "false"}">{e(tab)}</button>')
    nl = "\n                        "
    return f'''<!-- TOUR:START (written by scripts/home_page.py) -->
                <div class="hero-image tour" id="tour" role="group" aria-label="{w["label"]}">
                    <div class="tour__deck">
                        {nl.join(wins)}
                    </div>
                    <div class="tour__cap">
                        {nl.join(caps)}
                        <button type="button" class="tour__play" data-play="{w["play"]}" data-pause="{w["pause"]}" aria-label="{w["pause"]}"><svg class="p-pause" viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 2h3v12h-3zM9.5 2h3v12h-3z"/></svg><svg class="p-play" viewBox="0 0 16 16" aria-hidden="true"><path d="M4 1.8v12.4L14 8z"/></svg></button>
                    </div>
                    <div class="tour__tabs" role="group" aria-label="{w["tabs"]}">
                        {nl.join(tabs)}
                    </div>
                </div>
                <!-- TOUR:END -->'''


def newest(slug, lang):
    """newest post of a series: number, date, title and address, in the page's language when it exists"""
    def cards(page):
        t = open(os.path.join(DOCS, "blog", slug, page), encoding="utf-8").read()
        out = []
        for c in re.findall(r'<article class="post-list-card">(.*?)</article>', t, re.S):
            num = re.search(r'plc-num">(#?[^<]*)<', c)
            date = re.search(r"(\d{4})-(\d{2})-(\d{2})", c)
            out.append((date.group(0), num.group(1) if num else "", re.search(r"<h3[^>]*>(.*?)</h3>", c, re.S).group(1).strip(), re.search(r'class="fade-banner"[^>]*href="([^"]+)"', c).group(1)))
        return max(out)
    en = cards("index.html")
    pl = cards("index_pl.html") if lang == "pl" else None
    return pl if pl and pl[0] >= en[0] else en


def fresh(lang):
    w, i = WORDS[lang], 0 if lang == "en" else 1
    cells = []
    for slug, cls, day, name in SERIES:
        date, num, title, href = newest(slug, lang)
        y, m, d = date.split("-")
        href = href if href.startswith("/") else f"/blog/{slug}/{href}"
        cells.append(f'''                <a class="fresh-cell {cls}" href="{href}">
                    <span class="fc-top"><span class="fc-dot"></span><span class="fc-day">{day[i]}</span><span class="fc-fresh">{d}.{m}</span></span>
                    <h4>{title}</h4>
                    <p>{name}</p>
                </a>''')
        print(lang, date, title)
    return f'''<!-- FRESH:START (written by scripts/home_page.py) -->
        <div class="fresh-wrap">
            <a class="fresh-eyebrow" href="{w["blog"]}">{w["fresh"]} &rarr;</a>
            <div class="fresh-strip">
{chr(10).join(cells)}
            </div>
        </div>
        <!-- FRESH:END -->'''


def put(t, name, block, first):
    rx = re.compile(rf"<!-- {name}:START.*?<!-- {name}:END -->", re.S)
    if rx.search(t):
        return rx.sub(lambda _: block, t, count=1)
    new, n = re.subn(first, lambda _: block, t, count=1, flags=re.S)
    assert n == 1, name
    return new


def middle(t, lang):
    """everything between the trust bar and the footer: home_sections.py and home_history.py"""
    block = home(lang, fresh(lang))
    t = re.sub(r"<!-- HOME:START.*?<!-- HOME:END -->", lambda m: block, t, flags=re.S)
    shown, data = faq(lang)
    t = re.sub(r'<section id="faq".*?</section>', lambda m: shown, t, flags=re.S)
    return re.sub(r'(<script type="application/ld\+json">\n)(?:(?!</script>).)*?"@type": "FAQPage".*?(\n\s*</script>)', lambda m: m[1] + data + m[2], t, count=1, flags=re.S)


def main():
    for page, lang in (("index_en.html", "en"), ("index.html", "pl")):
        p = os.path.join(DOCS, page)
        raw = open(p, encoding="utf-8", newline="").read()
        crlf = "\r\n" in raw
        t = raw.replace("\r\n", "\n")
        t = put(t, "TOUR", tour(lang), r'<div class="hero-image">.*?9(?:-layer logic| warstw logiki)</span>\s*</div>\s*</div>\s*</div>')
        t = middle(t, lang)
        css = f'<link rel="stylesheet" href="/assets/css/tour.css?v={V}">'
        js = f'<script src="/assets/js/tour.js?v={V}" defer></script>'
        pre = f'<link rel="preload" as="image" href="/assets/video/tour-{CLIPS[0][0]}.webp?v={V}" fetchpriority="high">'
        if "/assets/css/tour.css" in t:
            t = re.sub(r'<link rel="preload" as="image" href="/assets/video/tour-[^>]*>', pre, t)
            t = re.sub(r'<link rel="stylesheet" href="/assets/css/tour\.css[^>]*>', css, t)
            t = re.sub(r'<script src="/assets/js/tour\.js[^>]*></script>', js, t)
        else:
            t = t.replace("</head>", f"    {pre}\n    {css}\n</head>", 1)
            k = t.rindex("</body>")
            t = t[:k] + f"    {js}\n" + t[k:]
        t = t.replace("\n", "\r\n") if crlf else t
        if t != raw:
            open(p, "w", encoding="utf-8", newline="").write(t)
            print("written", page)


def llms():
    p = os.path.join(DOCS, "llms.txt")
    raw = open(p, encoding="utf-8", newline="").read()
    t = re.sub(r"<!-- STORIES:START.*?<!-- STORIES:END -->\n\n", "", raw.replace("\r\n", "\n"), flags=re.S)
    assert t.count("\n## Privacy\n") == 1
    t = t.replace("\n## Privacy\n", "\n" + for_llms() + "## Privacy\n")
    t = t.replace("\n", "\r\n") if "\r\n" in raw else t
    if t != raw:
        open(p, "w", encoding="utf-8", newline="").write(t)
        print("written llms.txt")


if __name__ == "__main__":
    main()
    llms()
