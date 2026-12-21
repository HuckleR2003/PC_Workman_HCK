"""Everything pcworkman.dev says about 2.0.0 in Features, from one place.

    py scripts/feature_v2.py            strips + new pages + the game checker's data
    py scripts/feature_v2.py --check    only says which files would change

On the day 2.0.0 is released: RELEASED = True, run it, then site_header.py,
site_search.py and build_sitemap.py.

Texts: feature_v2_text.py (strips on the existing pages), feature_v2_pages.py
(whole new pages). The strips live between V2 markers, so a second run
replaces them.
"""
from __future__ import annotations

import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "scripts")]
DOCS = os.path.join(ROOT, "docs")
RELEASED = True
NOW = "1.9.8"                  # the version people can download today
NEXT_V = "2.0.0"
TESTS = {"en": "1,900", "pl": "1900"}
DATE = "2026-12-22"
STAMP = DATE + "T00:00:00+01:00"
SITE = "https://pcworkman.dev"

from feature_v2_new import NEW  # noqa: E402
from feature_v2_pages import PAGES  # noqa: E402
from feature_v2_text import NEXT, SECTION, SHOTS  # noqa: E402

FIRST = {k: "2026-12-13T00:00:00+01:00" for k in PAGES}        # the day a page was first published
FIRST["stability-tests"] = "2026-11-22T00:00:00+01:00"
PAGES.update(NEW)

LABEL = {"en": "NEW IN 2.0.0" if RELEASED else "READY IN 2.0.0, COMING SOON",
         "pl": "NOWE W 2.0.0" if RELEASED else "GOTOWE W 2.0.0, WKRÓTCE"}
NAMES = {  # existing pages the new ones link to
    "games": ("Games", "Gry"), "upgrade-readiness": ("Upgrade Readiness", "Gotowość do ulepszeń"),
    "time-travel": ("Activity Memory", "Pamięć aktywności"), "health-report": ("Health Report", "Raport zdrowia"),
    "learning": ("Monitoring & Learning", "Monitoring i nauka"), "overclock": ("Overclock Headroom Lab", "Overclock Headroom Lab"),
    "cleanup": ("Cleanup", "Oczyszczanie"), "pc-map": ("PC Map", "Mapa PC"), "overlay": ("Game overlay", "Nakładka w grze"),
    "turbo": ("TURBO", "TURBO"), "optimization-guide": ("Optimization Guide", "Przewodnik optymalizacji"),
    "services-manager": ("Services Manager", "Menedżer usług"),
}
NAMES.update({k: v["crumb"] for k, v in PAGES.items()})


def links(text, lang):
    return re.sub(r"\{P:([^}]+)\}", lambda m: m.group(1) + ("" if lang == "en" else "index_pl.html"), text)


# ── the strips on the existing pages ──────────────────────────────────────
S1, S2 = "<!-- V2:START (scripts/feature_v2.py) -->", "<!-- V2:END -->"


def strip_html(slug, lang):
    en = lang == "en"
    more = links("{P:/features/pc-workman-2-0/}", lang)
    note = "" if RELEASED else (
        f' <span class="ft-now">{"The version to download today is " if en else "Do pobrania jest dziś wersja "}{NOW}.</span>')
    return (f'{S1}\n        <aside class="ft-v2"><b class="h">{LABEL[lang]}</b><p>{links(NEXT[slug][not en], lang)}</p>'
            f'<p class="more"><a href="{more}">{"Everything new in 2.0.0" if en else "Wszystkie nowości 2.0.0"} &rarr;</a>{note}</p></aside>\n        {S2}')


def existing(slug, lang):
    en, rel = lang == "en", f"features/{slug}/index{'' if lang == 'en' else '_pl'}.html"
    s = old = read(rel)
    s = re.sub(r"\s*" + re.escape(S1) + r".*?" + re.escape(S2), "", s, flags=re.S)
    s = re.sub(r'\s*<aside class="ft-next".*?</aside>', "", s, flags=re.S)
    s = re.sub(r'\n\s*<li><a href="#v2">.*?</li>', "", s)
    s = re.sub(r"\n{3,}(?=[ \t]*<(?:div class=\"toc\"|h2 id=\"faq\"))", "\n\n", s)
    toc = re.search(r'[ \t]*<div class="toc">', s)
    s = s[:toc.start()] + "        " + strip_html(slug, lang) + "\n\n" + s[toc.start():]
    if RELEASED:
        s = re.sub(r'("softwareVersion": ")[^"]+', r"\g<1>" + NEXT_V, s)
        s = re.sub(r"(<span>PC Workman )\d+\.\d+\.\d+(</span>)", r"\g<1>" + NEXT_V + r"\2", s)
    if slug in SHOTS and RELEASED:
        path, w, h, a_en, a_pl, c_en, c_pl = SHOTS[slug]
        small = os.path.exists(os.path.join(DOCS, f"assets/images/features/{path}-{lang}-600.webp"))
        base = f"/assets/images/features/{path}-{lang}"
        fig = (f'<figure class="ft-shot wide">\n            <picture>\n                <source type="image/webp" srcset="'
               + (f"{base}-600.webp 600w, " if small else "") + f'{base}-{w}.webp {w}w" sizes="(min-width: 1000px) 1000px, 100vw">\n'
               f'                <img src="{base}-{w}.webp" width="{w}" height="{h}" alt="{html.escape(a_en if en else a_pl, quote=True)}" fetchpriority="high">\n'
               f'            </picture>\n            <figcaption>{c_en if en else c_pl}</figcaption>\n        </figure>')
        s, k = re.subn(r'<figure class="ft-shot[^"]*">.*?</figure>', lambda _: fig, s, count=1, flags=re.S)
        assert k == 1, slug
    if slug in SECTION:
        t_en, t_pl, b_en, b_pl = SECTION[slug]
        title, body = (t_en, b_en) if en else (t_pl, b_pl)
        tag = f' <span class="ft-chip">{NEXT_V}</span>'
        part = f'{S1}\n        <h2 id="v2">{title}{tag}</h2>\n        {links(body, lang)}\n        {S2}\n\n'
        faq = re.search(r'[ \t]*<h2 id="faq">', s)
        s = s[:faq.start()] + "        " + part + s[faq.start():]
        li = re.search(r'(\n\s*)<li><a href="#faq">', s)
        s = s[:li.start()] + f'{li.group(1)}<li><a href="#v2">{title}</a></li>' + s[li.start():]
    if s != old:
        s = dates(s)
    return rel, s


HUB = [  # slug, size, what it answers (EN, PL), instead of (EN, PL)
    ("why-it-turned-off", "why-it-turned-off/why-it-turned-off", 760, 591, "Every sudden shutdown of the last 60 days with a cause, how sure it is, and one thing to do.",
     "Każde nagłe wyłączenie z ostatnich 60 dni z przyczyną, jej pewnością i jedną rzeczą do zrobienia.", "Instead of reading Event Viewer", "Zamiast czytania Podglądu zdarzeń"),
    ("game-verdict", "game-verdict/what-held-it-back", 708, 205, "After a game, one sentence: card, processor, VRAM, RAM, heat or a frame limit, and what will not help.",
     "Po grze jedno zdanie: karta, procesor, VRAM, RAM, ciepło albo limit klatek, i co nie pomoże.", "Instead of bottleneck calculators", "Zamiast kalkulatorów wąskiego gardła"),
    ("benchmark", "benchmark/benchmark", 1104, 664, "Your PC against itself: did the driver, the cooler or XMP change anything? Points, a warm run and what was different last time.",
     "Twój komputer na tle samego siebie: czy coś zmienił sterownik, chłodzenie albo XMP? Punkty, próba na ciepło i to, co ostatnio było inne.", "Next to 3DMark and Cinebench, not instead", "Obok 3DMarka i Cinebencha, nie zamiast"),
    ("guides", "guides/guides", 1104, 664, "Five guides, 76 steps. The program checks 56 of them on your PC, starts you with three and shows before and after.",
     "Pięć poradników, 76 kroków. Program sam sprawdza 56 z nich, zaczyna od trzech i pokazuje przed i po.", "Instead of tweak lists from the internet", "Zamiast list sztuczek z internetu"),
    ("whats-changed", "whats-changed/whats-changed", 1079, 217, "It worked yesterday. One question compares the last 24 hours with this PC's normal: drivers, startup, new programs, heat, space.",
     "Wczoraj działało. Jedno pytanie porównuje ostatnią dobę z normą komputera: sterowniki, autostart, nowe programy, temperatury, miejsce.", "No equivalent in other monitors", "Bez odpowiednika w innych monitorach"),
    ("upgrade-readiness#v2", "upgrade-readiness/gives-the-most", 544, {"en": 194, "pl": 226}, "What to do first on this PC, free things before the ones you pay for, each with a reason and a way to check it.",
     "Od czego zacząć na tym komputerze: najpierw to, co za darmo, potem to, za co się płaci, zawsze z powodem i sposobem sprawdzenia.", "Instead of a shopping list", "Zamiast listy zakupów"),
    ("my-pc", "my-pc/my-pc", 1104, 664, "The whole computer on one screen: thirteen places in colour, each with a line that is true right now.",
     "Cały komputer na jednym ekranie: trzynaście kolorowych miejsc, każde ze zdaniem prawdziwym w tej chwili.", "Instead of a wall of tabs", "Zamiast ściany zakładek"),
    ("can-i-run-it", "can-i-run-it/helldivers", 1102, 270, "{N} games to check on the page today, 778 in the program, where your PC is already known.",
     "{N} gier do sprawdzenia na stronie już dziś, 778 w programie, który zna Twój komputer.", "Instead of Can You RUN It", "Zamiast Can You RUN It"),
    ("safety-net", "safety-net/changed-right-now", 820, 591, "One button takes back everything PC Workman changed, also after a crash or a power cut.",
     "Jeden przycisk cofa wszystko, co zmienił PC Workman, także po awarii albo zaniku prądu.", "Rare in optimizers", "Rzadkość w optymalizatorach"),
    ("cleanup#v2", "cleanup/unused-programs", 780, 631, "Programs and games untouched for three months, with the size measured in their folders and the last day of use.",
     "Programy i gry nietknięte od trzech miesięcy, z rozmiarem zmierzonym w folderach i ostatnim dniem użycia.", "Instead of guessing from the Windows list", "Zamiast zgadywania z listy Windows"),
    ("health-report#v2", "health-report/forum-report", 720, 631, "Your PC described for Reddit, Discord or a forum in one click, without your name or serial numbers.",
     "Twój komputer opisany na forum, Reddita albo Discorda jednym kliknięciem, bez imienia i numerów seryjnych.", "Instead of five screenshots", "Zamiast pięciu zrzutów ekranu"),
]


def hub(lang, n):
    en, rel = lang == "en", f"features/index{'' if lang == 'en' else '_pl'}.html"
    s = old = read(rel)
    s = re.sub(r"[ \t]*" + re.escape(S1) + r".*?" + re.escape(S2) + r"\n*", "", s, flags=re.S)
    i, cards = 0 if en else 1, []
    for slug, img, w, h, e, p, ve, vp in HUB:
        h = h[lang] if isinstance(h, dict) else h
        slug, _, frag = slug.partition("#")
        u = links(f"{{P:/features/{slug}/}}", lang) + ("#" + frag if frag else "")
        name = SECTION[slug][i] if frag else PAGES[slug]["crumb"][i]
        slug += "-" + frag if frag else ""
        cards.append(f"""            <article class="ft-card has-page" id="{slug}">
                <a class="ft-thumb" href="{u}" tabindex="-1" aria-hidden="true"><img src="/assets/images/features/{img}-{lang}-{w}.webp" alt="" width="{w}" height="{h}" loading="lazy"></a>
                <h3><a href="{u}">{name}</a></h3>
                <p>{(e, p)[i].replace("{N}", str(n))}</p>
                <p class="ft-vs">{(ve, vp)[i]}</p>
                <a class="ft-more" href="{u}">{"Learn more" if en else "Dowiedz się więcej"} &rarr;</a>
            </article>""")
    intro = links("The features below work in 1.9.8 today. These six come with 2.0.0, and most of the others grew with it: <a href=\"{P:/features/pc-workman-2-0/}\">everything new in 2.0.0</a>."
                  if en else "Funkcje niżej działają już dziś w 1.9.8. Te sześć wchodzi w 2.0.0, a większość pozostałych z nią urosła: <a href=\"{P:/features/pc-workman-2-0/}\">wszystkie nowości 2.0.0</a>.", lang)
    if RELEASED:
        intro = links("<a href=\"{P:/features/pc-workman-2-0/}\">Everything new in 2.0.0, on one page</a>." if en else "<a href=\"{P:/features/pc-workman-2-0/}\">Wszystkie nowości 2.0.0 na jednej stronie</a>.", lang)
    block = (f'        {S1}\n        <h2 id="g-new">{"New in 2.0.0" if en else "Nowe w 2.0.0"}{"" if RELEASED else " <span class=" + chr(34) + "ft-chip" + chr(34) + ">" + ("COMING SOON" if en else "WKRÓTCE") + "</span>"}</h2>\n'
             f'        <p>{intro}</p>\n        <div class="ft-cards">\n' + "\n".join(cards) + f"\n        </div>\n        {S2}\n\n")
    k = s.index('        <h2 id="g-monitor">')
    s = s[:k] + block + s[k:]
    if 'href="#g-new"' not in s:
        s = s.replace('            <a href="#g-monitor">', f'            <a href="#g-new">{"New in 2.0.0" if en else "Nowe w 2.0.0"}</a>\n            <a href="#g-monitor">', 1)
    # the same pages in the machine-readable list of features
    s = re.sub(r',\n[^\n]*"position": 1\d\d,[^\n]*?(?=,?\n)', "", s)
    rows = [f'          {{ "@type": "ListItem", "position": {101 + j}, "name": "{PAGES[c[0]]["crumb"][i]}", "url": "https://pcworkman.dev/features/{c[0]}/{"" if en else "index_pl"}" }}'
            for j, c in enumerate(c for c in HUB if "#" not in c[0])]
    items = list(re.finditer(r'"@type": "ListItem", "position": \d+, "name": "[^"]+", "url"[^\n]*', s))
    k = items[-1].end()
    s = s[:k].rstrip(",") + ",\n" + ",\n".join(rows) + s[k:]
    return rel, dates(s) if s != old else s


def dates(s):
    s = re.sub(r'("dateModified": ")[^"]+', r"\g<1>" + STAMP, s)
    s = re.sub(r'(article:modified_time" content=")[^"]+', r"\g<1>" + STAMP, s)
    s = re.sub(r"(<span>(?:Updated|Aktualizacja) )\d{4}-\d\d-\d\d", r"\g<1>" + DATE, s)
    return re.sub(r"((?:page updated|strona zaktualizowana) )\d{4}-\d\d-\d\d", r"\g<1>" + DATE, s)


# ── the game checker ──────────────────────────────────────────────────────
def gpu_label(key):
    """"rtx 4060 ti" as it stands on the box, or None for a family."""
    k = key.strip()
    if re.match(r"(rtx|gtx|gts|gt) \d", k):
        num = k.split()
        return "GeForce " + num[0].upper() + " " + num[1] + "".join(" " + {"ti": "Ti", "super": "SUPER"}.get(x, x.upper()) for x in num[2:])
    if re.match(r"mx ?\d", k):
        return "GeForce " + k.upper().replace(" ", "")
    if re.match(r"rx \d|r[579] \w|hd [4-7]\d{3}", k) and k not in _INTEL:
        return "Radeon " + " ".join(x.upper() for x in k.split()).replace("390X", "390X").replace("FURY", "Fury").replace("NANO", "Nano")
    if re.match(r"vega (56|64)|radeon vii", k):
        return "Radeon RX Vega " + k[5:] if k.startswith("vega") else "Radeon VII"
    if re.match(r"arc [ab]\d", k):
        return "Intel Arc " + k[4:].upper()
    if re.match(r"\d{3}m$", k):
        return f"Radeon {k.upper()} (" + "{I})"
    if re.match(r"arc 1\d0", k):
        return f"Intel Arc {k[4:].upper()} (" + "{I})"
    return {"iris xe": "Intel Iris Xe ({I})", "uhd 770": "Intel UHD 770 ({I})", "uhd 730": "Intel UHD 730 ({I})",
            "uhd 630": "Intel UHD 630 ({I})", "uhd 620": "Intel UHD 620 ({I})", "hd 4600": "Intel HD 4600 ({I})",
            "hd 4000": "Intel HD 4000 ({I})", "hd 620": "Intel HD 620 ({I})", "vega 8": "Radeon Vega 8 ({I})",
            "vega 7": "Radeon Vega 7 ({I})", "vega 11": "Radeon Vega 11 ({I})"}.get(k)


_INTEL = {"hd 4600", "hd 4400", "hd 4000", "hd 5000", "hd 5500", "hd 6000"}


# full names of cards the program groups under a shorter one
MORE_CARDS = ("rtx 4080 super", "rtx 4070 ti super", "rtx 4070 super", "rtx 3090 ti", "rtx 3080 ti", "rtx 3070 ti", "rtx 2080 super",
              "rtx 2070 super", "rtx 2060 super", "rx 7900 xtx", "rx 7900 xt", "rx 7800 xt", "rx 7700 xt", "rx 7600 xt", "rx 6950 xt",
              "rx 6900 xt", "rx 6800 xt", "rx 6750 xt", "rx 6700 xt", "rx 6650 xt", "rx 6600 xt", "rx 6500 xt", "rx 5700 xt",
              "rx 5600 xt", "rx 5500 xt")


def game_data():
    from hck_gpt import game_check as gc
    raw = json.load(open(os.path.join(ROOT, "data", "game_requirements.json"), encoding="utf-8"))["games"]
    cards, seen = [], set()
    for key, power in gc._POWER:
        name = gpu_label(key)
        if not name or name in seen:
            continue
        seen.add(name)
        cards.append([name, power])
        if re.match(r"rtx (20[678]0|30[5678]0|3050 ti|40[56789]0|50[56789]0|5070 ti)$", key):
            lap = gc.gpu_power(f"NVIDIA GeForce {key.upper()} Laptop GPU")
            cards.append([name + " ({L})", lap])
    for k in MORE_CARDS:
        name = gpu_label(k)
        if name not in seen:
            cards.append([name, gc.gpu_power(k)])
    cards.sort(key=lambda c: -c[1])
    games = []
    for g in raw:
        if g.get("check"):
            continue
        lo, hi = g.get("min") or {}, g.get("rec") or {}
        need = [lo["power"]] if lo.get("power") else [p for _n, p in gc.gpu_powers(lo.get("gpu", ""))]
        good = [p for _n, p in gc.gpu_powers(hi.get("gpu", ""))]
        if not need and lo.get("vram"):
            need = [gc._from_vram(lo["vram"])]
        if not good and hi.get("vram"):
            good = [gc._from_vram(hi["vram"])]
        games.append([g["name"], lo.get("ram") or 0, hi.get("ram") or 0, min(need) if need else 0, min(good) if good else 0,
                      lo.get("gpu") or "", hi.get("gpu") or "", max(lo.get("disk") or 0, hi.get("disk") or 0),
                      g.get("appid") or 0, (1 if g.get("soon") else 0) + (2 if lo else 0), "|".join(gc.fold_name(a) for a in g.get("aka") or [])])
    games.sort(key=lambda x: x[0].lower())
    return games, cards


def data_text(games, cards):
    rows = ",\n".join(json.dumps(g, ensure_ascii=False, separators=(",", ":")) for g in games).replace("\u2014", "-")
    gpu = ",".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in cards)
    about = ("Minimum and recommended hardware as published by the makers (December 2026). Row: name, RAM min, RAM rec, card class min, "
             "card class rec, card min, card rec, disk GB, Steam id, flags (1 not released yet, 2 has a minimum), short names. 0 = not published. "
             "The classes are our rough 1080p scale, only for comparing two cards.")
    return f'{{"about": {json.dumps(about)},\n"updated": "{DATE}",\n"cards": [{gpu}],\n"games": [\n{rows}\n]}}\n'


POPULAR = ("Counter-Strike 2", "Grand Theft Auto V", "Cyberpunk 2077", "Red Dead Redemption 2", "Elden Ring", "Baldur's Gate 3",
           "HELLDIVERS 2", "Fortnite", "Valorant", "League of Legends", "Minecraft", "Rust", "The Witcher 3: Wild Hunt", "Hogwarts Legacy",
           "Palworld", "Euro Truck Simulator 2", "Stardew Valley", "Black Myth: Wukong", "ARC Raiders", "Kingdom Come: Deliverance II")


def popular_table(games, lang):
    en = lang == "en"
    by = {re.sub(r"[®™]", "", g[0]).lower(): g for g in games}
    rows, missing = [], []
    for name in POPULAR:
        g = by.get(name.lower()) or next((v for k, v in by.items() if k.startswith(name.lower())), None)
        if not g:
            missing.append(name)
            continue
        ram = lambda v: f"{v:g} GB" if v else ("not stated" if en else "brak danych")  # noqa: E731
        e = lambda v: html.escape(v) if v else ("not stated" if en else "brak danych")  # noqa: E731
        rows.append(f"<tr><td>{html.escape(g[0])}</td><td>{e(g[5])}<br>{ram(g[1])}</td><td>{e(g[6])}<br>{ram(g[2])}</td></tr>")
    if missing:
        print("not in the list:", missing)
    head = ("Game", "Minimum: card and RAM", "Recommended: card and RAM") if en else ("Gra", "Minimum: karta i RAM", "Zalecane: karta i RAM")
    return ('<div class="ft-table-wrap"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr></thead><tbody>"
            + "".join(rows) + "</tbody></table></div>")


def checker(lang, n):
    en = lang == "en"
    t = (("Game", f"Type a name, {n} to choose from", "Graphics card", "Type a number, e.g. 4060", "Memory (RAM)",
          "The check needs JavaScript. The table below works without it.") if en else
         ("Gra", f"Wpisz nazwę, {n} do wyboru", "Karta graficzna", "Wpisz numer, np. 4060", "Pamięć (RAM)",
          "Sprawdzarka potrzebuje JavaScriptu. Tabela niżej działa bez niego."))
    opts = "".join(f'<option value="{v}"{" selected" if v == 16 else ""}>{v} GB</option>' for v in (4, 6, 8, 12, 16, 24, 32, 48, 64))
    return f"""<div class="cir" id="cir" data-lang="{lang}">
            <label><span>{t[0]}</span><input type="text" autocomplete="off" id="cir-game" list="cir-games" placeholder="{t[1]}"></label>
            <label><span>{t[2]}</span><input type="text" autocomplete="off" id="cir-gpu" list="cir-cards" placeholder="{t[3]}"></label>
            <label><span>{t[4]}</span><select id="cir-ram">{opts}</select></label>
            <datalist id="cir-games"></datalist><datalist id="cir-cards"></datalist>
        </div>
        <div class="cir-out" id="cir-out" aria-live="polite"></div>
        <noscript><p>{t[5]}</p></noscript>"""


# ── whole pages ───────────────────────────────────────────────────────────
def page(slug, lang, games):
    P, en, i = PAGES[slug], lang == "en", 0 if lang == "en" else 1
    n = str(len(games))
    put = lambda s: links(s.replace("{N}", n).replace("{TESTS}", TESTS[lang]), lang)  # noqa: E731
    esc = lambda s: html.escape(s, quote=True)  # noqa: E731
    url, url_pl = f"{SITE}/features/{slug}/", f"{SITE}/features/{slug}/index_pl"
    here = url if en else url_pl
    title, h1, desc, tag = (put(P[k][i]) for k in ("title", "h1", "desc", "tagline"))
    img, w, h = P["img"]
    image = f"/assets/images/features/{img}-{lang}-{w}.webp"

    def figure(m):
        path, fw, fh, alt, cap = m.group(1).split("|")
        return (f'<figure class="ft-shot"><img src="/assets/images/features/{path}-{lang}-{fw}.webp" width="{fw}" height="{fh}" loading="lazy" '
                f'alt="{esc(alt)}"><figcaption>{cap}</figcaption></figure>')

    body = []
    for sid, t_en, t_pl, b_en, b_pl in P["sections"]:
        b = re.sub(r"\{IMG:([^}]+)\}", figure, put((b_en, b_pl)[i]))
        b = b.replace("{CHECKER}", checker(lang, n)).replace("{TABLE}", popular_table(games, lang) if "{TABLE}" in b else "")
        body.append(f'        <h2 id="{sid}">{(t_en, t_pl)[i]}</h2>\n        {b}\n')
    first = "\n" + body.pop(0) if slug == "can-i-run-it" else ""      # the checker stands on top
    faq = [(put(q[2 * i]), put(q[2 * i + 1])) for q in P["faq"]]
    toc = "\n".join(f'                <li><a href="#{s[0]}">{s[1 + i]}</a></li>' for s in P["sections"])
    facts = "\n".join(f'            <div class="ft-fact"><b>{put(f[0]).split("|")[-1 if i else 0]}</b><span>{f[1 + i]}</span></div>' for f in P["facts"])
    shot = ""
    if P.get("shot"):
        path, fw, fh, a_en, a_pl, c_en, c_pl = P["shot"]
        shot = (f'\n        <figure class="ft-shot"><img src="/assets/images/features/{path}-{lang}-{fw}.webp" width="{fw}" height="{fh}" '
                f'alt="{esc((a_en, a_pl)[i])}" fetchpriority="high"><figcaption>{(c_en, c_pl)[i]}</figcaption></figure>\n')
    dl = "/download/" + ("" if en else "index_pl.html")
    if RELEASED:
        get = ("Download free", "Pobierz za darmo")[i]
        sub = ("Windows 10 and 11, no account", "Windows 10 i 11, bez konta")[i]
        strip = ""
    else:
        get = (f"Download {NOW} free", f"Pobierz {NOW} za darmo")[i]
        sub = (f"this feature comes with {NEXT_V}, soon", f"ta funkcja wejdzie w {NEXT_V}, już wkrótce")[i]
        if slug == "pc-workman-2-0":
            sub = ("2.0.0 is built and being tested", "2.0.0 jest zbudowane i w testach")[i]
        if slug == "can-i-run-it":
            sub = (f"the check on this page works today; in the program with {NEXT_V}", f"próba na tej stronie działa dziś; w programie od {NEXT_V}")[i]
        strip = f'\n        <p class="ft-ready"><b>{LABEL[lang]}</b></p>\n'
    open_html = ""
    if P["open"]:
        open_html = f"""
        <h2 id="open">{("How to open it", "Jak otworzyć")[i]}</h2>
        <p>{("In PC Workman", "W PC Workmanie")[i]} {NEXT_V}: {P["open"][i]}.</p>"""
    rel = "\n".join(f'                <li><a href="{links("{P:/features/" + r + "/}", lang)}">{NAMES[r][i]}</a></li>' for r in P["related"])
    if slug != "pc-workman-2-0":
        rel += f'\n                <li><a href="{links("{P:/features/pc-workman-2-0/}", lang)}">{("Everything new in 2.0.0", "Wszystkie nowości 2.0.0")[i]}</a></li>'
    dump = lambda o: json.dumps(o, ensure_ascii=False, indent=2)  # noqa: E731
    plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s))  # noqa: E731
    ld = [
        {"@context": "https://schema.org", "@type": "TechArticle", "headline": h1, "description": desc, "url": here,
         "datePublished": FIRST.get(slug, STAMP), "dateModified": STAMP, "inLanguage": lang, "isAccessibleForFree": True, "image": SITE + image,
         "about": {"@type": "SoftwareApplication", "@id": SITE + "/#software", "name": "PC Workman", "applicationCategory": "UtilitiesApplication",
                   "operatingSystem": "Windows 10, Windows 11", "softwareVersion": NEXT_V if RELEASED else NOW,
                   "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "downloadUrl": SITE + "/download/"},
         "author": {"@type": "Person", "@id": SITE + "/hck-labs/#marcin-firmuga", "name": "Marcin Firmuga", "url": SITE + "/hck-labs/"},
         "publisher": {"@type": "Organization", "@id": SITE + "/hck-labs/#organization", "name": "HCK Labs", "url": SITE + "/hck-labs/"}},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "PC Workman", "item": SITE + "/" + ("" if not en else "index_en")},
            {"@type": "ListItem", "position": 2, "name": ("Features", "Funkcje")[i], "item": SITE + "/features/" + ("" if en else "index_pl")},
            {"@type": "ListItem", "position": 3, "name": P["crumb"][i], "item": here}]},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in faq]},
    ]
    ld_html = "\n".join(f'    <script type="application/ld+json">\n{dump(o)}\n    </script>' for o in ld)
    qa = "\n".join(f'            <details{" open" if k == 0 else ""}>\n                <summary>{q}</summary>\n                <p>{a}</p>\n            </details>'
                   for k, (q, a) in enumerate(faq))
    profile = "/blog/profile" + ("" if en else "_pl") + ".html"
    if not os.path.exists(DOCS + profile):
        profile = "/blog/profile.html"
    foot = {"en": '<a href="/features/">Features</a> &middot; <a href="/guides/">Guides</a> &middot; <a href="/index_en.html">PC Workman</a> &middot; <a href="/download/">Download</a>',
            "pl": '<a href="/features/index_pl.html">Funkcje</a> &middot; <a href="/guides/index_pl.html">Poradniki</a> &middot; <a href="/">PC Workman</a> &middot; <a href="/download/index_pl.html">Pobierz</a>'}[lang]
    head = re.search(r"<!-- HEADER:START.*?<!-- HEADER:END -->", read(f"features/{slug}/index{'' if en else '_pl'}.html", ""), re.S)
    head = head.group(0) if head else "<!-- HEADER:START (written by scripts/site_header.py, do not edit here) -->\n    <!-- HEADER:END -->"
    since = (f"Part of PC Workman {NEXT_V}", f"Część PC Workman {NEXT_V}")[i]
    return f"""<!-- Marcin HCK Firmuga -->
<!-- HCK_Labs -> PC_Workman feature page: {slug} ({lang}), built by scripts/feature_v2.py -->
<!DOCTYPE html>
<html lang="{lang}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">
    <meta name="theme-color" content="#0a0a0a">
    <meta name="description" content="{esc(desc)}">
    <meta name="keywords" content="{esc(P["keywords"][i])}">
    <meta name="author" content="Marcin Firmuga">
    <link rel="canonical" href="{here}">
    <link rel="alternate" hreflang="en" href="{url}">
    <link rel="alternate" hreflang="pl" href="{url_pl}">
    <link rel="alternate" hreflang="x-default" href="{url}">
    <meta property="og:title" content="{esc(h1)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:type" content="article">
    <meta property="og:url" content="{here}">
    <meta property="og:locale" content="{"en_US" if en else "pl_PL"}">
    <meta property="og:locale:alternate" content="{"pl_PL" if en else "en_US"}">
    <meta property="og:image" content="{SITE}{image}">
    <meta property="og:site_name" content="PC Workman">
    <meta property="article:published_time" content="{FIRST.get(slug, STAMP)}">
    <meta property="article:modified_time" content="{STAMP}">
    <meta property="article:author" content="Marcin Firmuga">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:site" content="@hck_lab">

    <title>{title}</title>

    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;900&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="/blog/series.css">
    <link rel="stylesheet" href="/assets/css/site-header.css?v=20261212">
    <link rel="stylesheet" href="/assets/css/feature.css?v=20261212">

{ld_html}
</head>
<body class="page-feature">
    {head}

    <section class="hero">
        <span class="day-badge">{P["badge"][i]}</span>
        <h1>{h1}</h1>
        <p class="tagline">{tag}</p>
        <p class="ft-get"><a href="{dl}">{get}</a><span>{sub}</span></p>
    </section>

    <main class="article">
        <div class="meta">
            <span>{("By ", "")[i]}Marcin Firmuga</span><span>&middot;</span><span>{("Updated", "Aktualizacja")[i]} {DATE}</span><span>&middot;</span><span>PC Workman {NEXT_V}</span>
        </div>
{strip}{first}
        <div class="ft-facts">
{facts}
        </div>
{shot}
        <div class="toc">
            <b>{("On this page", "Na tej stronie")[i]}</b>
            <ol>
{toc}
                <li><a href="#faq">{("Questions", "Pytania")[i]}</a></li>
            </ol>
        </div>

{chr(10).join(body)}
        <h2 id="faq">{("Questions", "Pytania")[i]}</h2>
        <div class="ft-faq">
{qa}
        </div>
{open_html}
        <div class="ft-open">
            <a class="btn" href="{dl}">{("Download PC Workman", "Pobierz PC Workman")[i]}</a>
            <a class="btn ghost" href="{links("{P:/features/}", lang)}">{("All features", "Wszystkie funkcje")[i]}</a>
        </div>

        <nav class="guide-related" aria-label="{("Keep reading", "Czytaj dalej")[i]}">
            <h2>{("Related", "Powiązane")[i]}</h2>
            <ul>
{rel}
            </ul>
        </nav>

        <div class="author-card">
            <a class="avatar-link" href="{profile}"><div class="avatar">MF</div></a>
            <div>
                <h4><a href="{profile}">Marcin Firmuga</a></h4>
                <div class="role">{("Developer of PC Workman", "Twórca PC Workman")[i]} &middot; HCK_Labs</div>
                <p>{P["quote"][i]}</p>
                <div class="author-links">
                    <a href="https://github.com/HuckleR2003" target="_blank" rel="me noopener">GitHub</a>
                    <a href="https://linkedin.com/in/marcinfirmuga" target="_blank" rel="me noopener">LinkedIn</a>
                    <a href="https://x.com/hck_lab" target="_blank" rel="me noopener">X</a>
                    <a class="support" href="https://linktr.ee/marcin_firmuga" target="_blank" rel="me noopener">Linktree</a>
                </div>
            </div>
        </div>

        <p class="ft-since"><b>{since}</b> &middot; {("page updated", "strona zaktualizowana")[i]} {DATE} &middot; {("Windows 10 and 11", "Windows 10 i 11")[i]}</p>
    </main>

    <footer class="foot">
        <p>&copy; 2026 HCK_Labs &middot; {foot}</p>
    </footer>

    <script src="/assets/js/site-header.js?v=20261212" defer></script>{'''
    <script src="/assets/js/can-i-run.js?v=20261213" defer></script>''' if slug == "can-i-run-it" else ""}
</body>
</html>
"""


# ── files ─────────────────────────────────────────────────────────────────
def read(rel, missing=None):
    p = os.path.join(DOCS, rel)
    if not os.path.exists(p) and missing is not None:
        return missing
    with open(p, encoding="utf-8", newline="") as fh:
        return fh.read().replace("\r\n", "\n")


def main():
    check = "--check" in sys.argv
    games, cards = game_data()
    out = {"assets/data/games.json": data_text(games, cards)}
    for slug in NEXT:
        for lang in ("en", "pl"):
            rel, s = existing(slug, lang)
            out[rel] = s
    for lang in ("en", "pl"):
        rel, s = hub(lang, len(games))
        out[rel] = s
    for slug in PAGES:
        for lang in ("en", "pl"):
            out[f"features/{slug}/index{'' if lang == 'en' else '_pl'}.html"] = page(slug, lang, games)
    n = 0
    for rel, s in out.items():
        bad = re.search(r"\{(?:N|P:|IMG|CHECKER|TABLE|TESTS)|\u2014", s)
        assert not bad, (rel, s[max(0, bad.start() - 60):bad.end() + 40])
        if read(rel, "") == s:
            continue
        n += 1
        print("would change" if check else "wrote", rel)
        if not check:
            p = os.path.join(DOCS, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            crlf = os.path.exists(p) and b"\r\n" in open(p, "rb").read()
            with open(p, "w", encoding="utf-8", newline="") as fh:
                fh.write(s.replace("\n", "\r\n") if crlf else s)
    print(f"{len(games)} games, {len(cards)} cards, {n} files")


if __name__ == "__main__":
    main()
