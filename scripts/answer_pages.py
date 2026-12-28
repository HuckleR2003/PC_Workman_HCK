"""Pages that answer one question each: facts, the best tools, is my temperature normal.

    py scripts/answer_pages.py            write the pages (EN, PL)
    py scripts/answer_pages.py --check    only says which files would change

Texts: answer_pages_text.py. Guides get the support block from site_thanks.py.
Afterwards: site_header.py, site_search.py, build_sitemap.py. The version line follows RELEASED in feature_v2.py.
"""
from __future__ import annotations

import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
DOCS = os.path.join(ROOT, "docs")
import site_thanks  # noqa: E402
SITE = "https://pcworkman.dev"
CARD = {"tool": "temp", "guide": "tools", "facts": "facts", "tested": "tested"}          # share images: HCK_Labs/scripts/guides/og_answers.py
BORN = "2026-12-19T00:00:00+01:00"
DATE = "2026-12-19"
STAMP = DATE + "T00:00:00+01:00"
V = "20261222"

import answer_pages_text as T  # noqa: E402
from feature_v2 import RELEASED  # noqa: E402

VERSION = (("2.0.0, released 21 December 2026", "2.0.0, wydana 21 grudnia 2026") if RELEASED else
           ("1.9.8, released 29 November 2026. Version 2.0.0 is built and being tested",
            "1.9.8, wydana 29 listopada 2026. Wersja 2.0.0 jest zbudowana i w testach"))
SOFTWARE = {"@type": "SoftwareApplication", "@id": SITE + "/#software", "name": "PC Workman", "alternateName": ["PC_Workman_HCK", "PC Workman HCK"],
            "url": SITE + "/", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Windows 10, Windows 11",
            "softwareVersion": "2.0.0" if RELEASED else "1.9.8", "license": "https://www.gnu.org/licenses/gpl-3.0.html", "isAccessibleForFree": True,
            "inLanguage": ["en", "pl"], "downloadUrl": SITE + "/download/", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
            "sameAs": ["https://github.com/HuckleR2003/PC_Workman_HCK", "https://apps.microsoft.com/detail/9PGW6WS2N50V",
                       "https://sourceforge.net/projects/pc-workman-hck/"]}


def read(rel):
    p = os.path.join(DOCS, rel)
    return open(p, encoding="utf-8", newline="").read().replace("\r\n", "\n") if os.path.exists(p) else ""


def link(path, i):
    """The same address in the language of the reader."""
    if path in ("/", "/index_en.html"):
        return ("/index_en.html", "/")[i]
    path, _, frag = path.partition("#")
    return path + ("" if i == 0 else "index_pl.html") + ("#" + frag if frag else "")


def temp_tool(i):
    t = (("Part", "Processor", "Graphics card", "SSD", "Model", "What is the PC doing?", "Temperature, °C", "Kind of PC", "Desktop", "Laptop", "The check needs JavaScript. The tables below work without it."),
         ("Część", "Procesor", "Karta graficzna", "Dysk SSD", "Model", "Co robi komputer?", "Temperatura, °C", "Rodzaj komputera", "Stacjonarny", "Laptop", "Sprawdzanie potrzebuje JavaScriptu. Tabele niżej działają bez niego."))[i]
    data = {"limit": {k: [[r[0], r[1 + i], r[3]] for r in rows] + ([["?", T.OTHER[k][i], T.OTHER[k][2]]] if k in T.OTHER else [])
                      for k, rows in (("cpu", T.CPU), ("gpu", T.GPU), ("ssd", T.SSD))},
            "range": T.RANGE, "laptop": T.LAPTOP}
    work = "".join(f'<option value="{w[0]}"{" selected" if w[0] == "game" else ""}>{w[1 + i]}</option>' for w in T.WORK)
    return (f'<div class="tmp" id="tmp" data-lang="{("en", "pl")[i]}">\n'
            f'            <label><span>{t[0]}</span><select id="tmp-part"><option value="cpu">{t[1]}</option><option value="gpu">{t[2]}</option><option value="ssd">{t[3]}</option></select></label>\n'
            f'            <label class="w"><span>{t[4]}</span><select id="tmp-model"></select></label>\n'
            f'            <label><span>{t[7]}</span><select id="tmp-kind"><option value="d">{t[8]}</option><option value="l">{t[9]}</option></select></label>\n'
            f'            <label class="w"><span>{t[5]}</span><select id="tmp-work">{work}</select></label>\n'
            f'            <label><span>{t[6]}</span><input id="tmp-t" type="number" inputmode="numeric" min="0" max="130" placeholder="78"></label>\n'
            f'        </div>\n        <div class="tmp-out" id="tmp-out" aria-live="polite"></div>\n        <noscript><p>{t[10]}</p></noscript>\n'
            f'        <script type="application/json" id="tmp-data">{json.dumps(data, ensure_ascii=False, separators=(",", ":"))}</script>')


def page(slug, i):
    P, lang = T.PAGES[slug], ("en", "pl")[i]
    rel = f"{slug}/index{'' if i == 0 else '_pl'}.html"
    url, url_pl = f"{SITE}/{slug}/", f"{SITE}/{slug}/index_pl"
    here = (url, url_pl)[i]
    BORN, DATE = P.get("born", globals()["BORN"]), P.get("date", globals()["DATE"])
    STAMP = DATE + "T00:00:00+01:00"
    esc = lambda s: html.escape(html.unescape(s), quote=True)  # noqa: E731

    def put(s):
        s = s.replace("{TEMP}", temp_tool(i) if "{TEMP}" in s else "").replace("{RANGES}", T.ranges_table(i)).replace("{LIMITS}", T.limits_table(i))
        s = s.replace("{TOOLS}", T.tools_table(i)).replace("{FACTS}", T.facts_table(i, VERSION[i])).replace("{QUESTIONS}", T.questions_table(i))
        s = s.replace("{CHECKED}", T.CHECKED[i]).replace("{DRILLS}", T.drills_table(i)).replace("{SEC}", ("/SECURITY_report.html", "/SECURITY_report_pl.html")[i]).replace("{VERSION}", VERSION[i])
        return re.sub(r"\{P:([^}]+)\}", lambda m: link(m.group(1), i), s)

    title, h1, desc, tag, quick = (put(P[k][i]) for k in ("title", "h1", "desc", "tagline", "quick"))
    sections = [(s[0], s[1 + i], put(s[3 + i])) for s in P["sections"]]
    top = ""
    if P["kind"] == "tool":                                   # the tool stands above everything else
        sid, name, body = sections.pop(0)
        top = f'\n        <h2 id="{sid}">{name}</h2>\n        {body}\n'
    faq = [(put(q[2 * i]), put(q[2 * i + 1])) for q in P["faq"]]
    toc = "\n".join(f'                <li><a href="#{s[0]}">{s[1]}</a></li>' for s in sections)
    body = "\n".join(f'        <h2 id="{s[0]}">{s[1]}</h2>\n        {s[2]}\n' for s in sections)
    qa = "\n".join(f'            <details{" open" if k == 0 else ""}>\n                <summary>{q}</summary>\n                <p>{a}</p>\n            </details>' for k, (q, a) in enumerate(faq))
    rel_links = "\n".join(f'                <li><a href="{link(r[0], i)}">{r[1 + i]}</a></li>' for r in P["related"])
    crumb = P["crumb"][i]
    plain = lambda s: html.unescape(re.sub(r"<[^>]+>", "", s)).replace(" ↗", "")  # noqa: E731
    author = {"@type": "Person", "@id": SITE + "/hck-labs/#marcin-firmuga", "name": "Marcin Firmuga", "url": SITE + "/hck-labs/"}
    publisher = {"@type": "Organization", "@id": SITE + "/hck-labs/#organization", "name": "HCK Labs", "url": SITE + "/hck-labs/"}
    steps = [{"@type": "ListItem", "position": 1, "name": "PC Workman", "item": SITE + ("/index_en", "/")[i]}]
    if slug.startswith("guides/"):
        steps.append({"@type": "ListItem", "position": 2, "name": ("Guides", "Poradniki")[i], "item": SITE + ("/guides/", "/guides/index_pl")[i]})
    steps.append({"@type": "ListItem", "position": len(steps) + 1, "name": crumb, "item": here})
    main = {"@context": "https://schema.org", "@type": "AboutPage" if P["kind"] == "facts" else "TechArticle", "headline": h1, "description": html.unescape(desc), "url": here,
            "datePublished": BORN, "dateModified": STAMP, "inLanguage": lang, "isAccessibleForFree": True, "image": f'{SITE}/assets/images/og/answer-{CARD[P["kind"]]}-{lang}.png',
            "author": author, "publisher": publisher}
    main[{"facts": "mainEntity", "tested": "about"}.get(P["kind"], "mentions")] = SOFTWARE
    ld = [main, {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": steps},
          {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in faq]}]
    if P["kind"] == "tool":
        ld.append({"@context": "https://schema.org", "@type": "WebApplication", "name": h1, "url": here, "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any",
                   "browserRequirements": "JavaScript", "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"}, "author": author})
    ld_html = "\n".join(f'    <script type="application/ld+json">\n{json.dumps(o, ensure_ascii=False, indent=2)}\n    </script>' for o in ld)
    head = re.search(r"<!-- HEADER:START.*?<!-- HEADER:END -->", read(rel), re.S)
    head = head.group(0) if head else "<!-- HEADER:START (written by scripts/site_header.py, do not edit here) -->\n    <!-- HEADER:END -->"
    profile = ("/blog/profile.html", "/blog/profile_pl.html")[i]
    image = main["image"]
    foot = ('<a href="/features/">Features</a> &middot; <a href="/guides/">Guides</a> &middot; <a href="/index_en.html">PC Workman</a> &middot; <a href="/download/">Download</a>',
            '<a href="/features/index_pl.html">Funkcje</a> &middot; <a href="/guides/index_pl.html">Poradniki</a> &middot; <a href="/">PC Workman</a> &middot; <a href="/download/index_pl.html">Pobierz</a>')[i]
    return rel, f"""<!-- Marcin HCK Firmuga -->
<!-- HCK_Labs -> PC_Workman answer page: {slug} ({lang}), built by scripts/answer_pages.py -->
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
    <meta property="og:title" content="{esc(title)}">
    <meta property="og:description" content="{esc(desc)}">
    <meta property="og:type" content="article">
    <meta property="og:url" content="{here}">
    <meta property="og:locale" content="{("en_US", "pl_PL")[i]}">
    <meta property="og:locale:alternate" content="{("pl_PL", "en_US")[i]}">
    <meta property="og:image" content="{image}">
    <meta property="og:image:width" content="1200">
    <meta property="og:image:height" content="630">
    <meta property="og:image:alt" content="{html.escape(h1)}">
    <meta property="og:site_name" content="PC Workman">
    <meta property="article:published_time" content="{BORN}">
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
    <link rel="stylesheet" href="/assets/css/answer.css?v={V}">

{ld_html}
</head>
<body class="page-feature page-answer">
    {head}

    <section class="hero">
        <span class="day-badge">{P["badge"][i]}</span>
        <h1>{h1}</h1>
        <p class="tagline">{tag}</p>
    </section>

    <main class="article">
        <div class="meta">
            <span>{("By ", "")[i]}Marcin Firmuga</span><span>&middot;</span><span>{("Updated", "Aktualizacja")[i]} {DATE}</span><span>&middot;</span><a href="{link("/trust/", i)}#guides">{("How we check guides", "Jak sprawdzamy poradniki")[i]}</a>
        </div>
        <p class="ans-quick"><b>{("Quick answer.", "Krótka odpowiedź.")[i]}</b> {quick}</p>
{top}
        <div class="toc">
            <b>{("On this page", "Na tej stronie")[i]}</b>
            <ol>
{toc}
                <li><a href="#faq">{("Questions", "Pytania")[i]}</a></li>
            </ol>
        </div>

{body}
        <h2 id="faq">{("Questions", "Pytania")[i]}</h2>
        <div class="ft-faq">
{qa}
        </div>

        <nav class="guide-related" aria-label="{("Keep reading", "Czytaj dalej")[i]}">
            <h2>{("Related", "Powiązane")[i]}</h2>
            <ul>
{rel_links}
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

        <p class="ft-since">{("page updated", "strona zaktualizowana")[i]} {DATE}</p>
    </main>

    <footer class="foot">
        <p>&copy; 2026 HCK_Labs &middot; {foot}</p>
    </footer>

    <script src="/assets/js/site-header.js?v=20261212" defer></script>{f'''
    <script src="/assets/js/temp-check.js?v={V}" defer></script>''' if P["kind"] == "tool" else ""}
</body>
</html>
"""


def main():
    check, n = "--check" in sys.argv, 0
    for slug in T.PAGES:
        for i in (0, 1):
            rel, s = page(slug, i)
            if rel.startswith("guides/"):
                s = site_thanks.add(s)
            bad = re.search(r"\{(?:[A-Z]+|P:[^}]*)\}|[\u2013\u2014]", s)
            assert not bad, (rel, s[max(0, bad.start() - 60):bad.end() + 40])
            if read(rel) == s:
                continue
            n += 1
            print("would change" if check else "wrote", rel)
            if not check:
                p = os.path.join(DOCS, rel)
                os.makedirs(os.path.dirname(p), exist_ok=True)
                open(p, "w", encoding="utf-8", newline="").write(s)
    print(n, "files")
    return 1 if check and n else 0


if __name__ == "__main__":
    sys.exit(main())
