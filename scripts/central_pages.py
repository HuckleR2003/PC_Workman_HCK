"""scripts/central_pages.py - the PC Workman Central section of pcworkman.dev, English and Polish.

Writes every page of /central/ except /central/plan/ (hand-written) and /central/demo/app/
(the program itself, from scripts/build_central_demo.py). The words live in scripts/central_content/,
one module per group: hub, security, demo, history, features. This file holds the frame:
<head>, JSON-LD, the summary box, the "what we do / how to check" table, FAQ, related links.

    py scripts/central_pages.py            write the pages
    py scripts/central_pages.py --check    change nothing, exit 1 if a page is out of date

After it: py scripts/site_header.py, py scripts/site_search.py, py scripts/build_sitemap.py.

Rules the checks below enforce, so nobody has to remember them:
  * no em dash or en dash anywhere in the text;
  * never the word "subscription" (or the Polish word for it);
  * meta description at most 160 characters, title at most 70;
  * every page has a summary of 3 to 5 sentences, and its FAQ is the same in the HTML and the JSON-LD.
"""

from __future__ import annotations

import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from central_content import common, demo, features, history, hub, pearl_texts, pearls, security, taught  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SITE = "https://pcworkman.dev"
CSS_V = "20261226"
FORBIDDEN = ("\u2014", "\u2013", "subscription", "subskrypc", "Zabbix")


def url(slug: str, lang: str) -> str:
    base = "/central/" + (slug + "/" if slug else "")
    return base if lang == "en" else base + "index_pl.html"


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def plain(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def sentences(s: str) -> int:
    return len([x for x in re.split(r"(?<=[.!?])\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ0-9])", plain(s)) if x.strip()])


def jsonld(obj) -> str:
    return '    <script type="application/ld+json">\n' + json.dumps(obj, ensure_ascii=False, indent=2) + "\n    </script>"


def render(page: dict, lang: str) -> str:
    L = page[lang]
    slug = page["slug"]
    me = url(slug, lang)
    # canonical addresses of Polish pages have no ".html", like the rest of the site (Cloudflare serves both)
    en_url, pl_url = SITE + url(slug, "en"), SITE + url(slug, "pl").removesuffix(".html")
    canon = en_url if lang == "en" else pl_url
    t = common.T[lang]
    og_img = SITE + (L.get("og") or page.get("og") or ("/assets/images/og-central-en.png" if lang == "en" else "/assets/images/og-central-pl.png"))

    crumbs = [("PC Workman", SITE + ("/index_en.html" if lang == "en" else "/")), ("PC Workman Central", SITE + url("", lang).removesuffix(".html"))]
    for c_slug in page.get("parents", []):
        crumbs.append((common.TITLES[c_slug][lang], SITE + url(c_slug, lang).removesuffix(".html")))
    if slug:
        crumbs.append((L["crumb"], canon))

    graph = []
    if page.get("software"):
        graph.append(page["software"](lang))
    graph.append({
        "@context": "https://schema.org",
        "@type": page.get("type", "TechArticle"),
        "@id": canon + "#article",
        "headline": plain(L["h1"]),
        "name": L["title"],
        "description": L["desc"],
        "url": canon,
        "inLanguage": lang,
        "datePublished": page.get("published", page["date"]),
        "dateModified": page["date"],
        "image": og_img,
        "author": {"@id": SITE + "/hck-labs/#marcin-firmuga"},
        "publisher": {"@id": SITE + "/hck-labs/#organization"},
        "about": {"@id": SITE + "/central/#software"},
        "isPartOf": {"@type": "WebSite", "name": "PC Workman", "url": SITE + "/"},
        "abstract": plain(L["summary"]),
        **L.get("ld", {}),   # feature pages: citation (sources), image, keywords
    })
    graph.append({"@context": "https://schema.org", "@type": "BreadcrumbList",
                  "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]})
    if L.get("faq"):
        graph.append({"@context": "https://schema.org", "@type": "FAQPage", "@id": canon + "#faq",
                      "mainEntity": [{"@type": "Question", "name": plain(q),
                                      "acceptedAnswer": {"@type": "Answer", "text": plain(a)}} for q, a in L["faq"]]})

    # body parts
    parts = []
    if L.get("lead"):   # shown before the summary: the product itself, on the hub
        parts.append(L["lead"].strip())
    parts.append(f'<div class="ct-sum" id="summary"><b class="ct-sum__t">{t["summary"]}</b><p>{L["summary"]}</p></div>')
    meta = [f'<span><b>{t["updated"]}</b> {page["date"]}</span>']
    if L.get("applies"):
        meta.append(f'<span><b>{t["applies"]}</b> {L["applies"]}</span>')
    meta.append(f'<span><b>{t["status"]}</b> <span class="ct-st demo">{t["st_demo"]}</span> <span class="ct-st plan">{t["st_plan"]}</span> <span class="ct-st never">{t["st_never"]}</span></span>' if page.get("legend") else "")
    parts.append('<div class="ct-meta">' + "".join(m for m in meta if m) + "</div>")
    if L.get("toc"):
        parts.append(f'<div class="toc"><b>{t["toc"]}</b><ol>' + "".join(f'<li><a href="#{a}">{x}</a></li>' for a, x in L["toc"]) + "</ol></div>")
    if L.get("check"):
        rows = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in L["check"])
        parts.append(f'<h2 id="check">{t["check_h"]}</h2>\n<p>{t["check_p"]}</p>\n<div class="ft-table-wrap"><table class="ct-check"><thead><tr><th>{t["check_what"]}</th><th>{t["check_how"]}</th></tr></thead><tbody>{rows}</tbody></table></div>')
    parts.append(L["body"].strip())
    if L.get("faq"):
        qa = "".join(f"<details{' open' if i == 0 else ''}><summary>{q}</summary><p>{a}</p></details>" for i, (q, a) in enumerate(L["faq"]))
        parts.append(f'<h2 id="faq">{t["faq"]}</h2>\n<div class="ft-faq">{qa}</div>')
    rel = L.get("related") or []
    if rel:
        parts.append(f'<nav class="guide-related" aria-label="{t["keep"]}"><h2>{t["related"]}</h2><ul>' + "".join(f'<li><a href="{h}">{x}</a></li>' for h, x in rel) + "</ul></nav>")
    parts.append(common.author(lang))
    parts.append(f'<p class="ft-since"><b>{L.get("since_b", t["since_b"])}</b> &middot; {t["page_upd"]} {page["date"]} &middot; Windows 10 {t["also"]} 11</p>')
    body = "\n\n        ".join(parts)

    badge = f'<span class="day-badge">{L["badge"]}</span>' if L.get("badge") else ""
    extra_head = page.get("head", "")
    robots = page.get("robots", "index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1")
    return f"""<!-- Marcin HCK Firmuga -->
<!-- HCK_Labs -> PC Workman Central: written by scripts/central_pages.py, edit the words in scripts/central_content/ -->
<!DOCTYPE html>
<html lang="{lang}">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <meta name="robots" content="{robots}">
    <meta name="theme-color" content="#0a0a0a">
    <meta name="description" content="{esc(L["desc"])}">
    <meta name="author" content="Marcin Firmuga">
    <link rel="canonical" href="{canon}">
    <link rel="alternate" hreflang="en" href="{en_url}">
    <link rel="alternate" hreflang="pl" href="{pl_url}">
    <link rel="alternate" hreflang="x-default" href="{en_url}">
    <meta property="og:title" content="{esc(L.get("og_title", L["title"]))}">
    <meta property="og:description" content="{esc(L["desc"])}">
    <meta property="og:type" content="article">
    <meta property="og:url" content="{canon}">
    <meta property="og:locale" content="{"en_US" if lang == "en" else "pl_PL"}">
    <meta property="og:locale:alternate" content="{"pl_PL" if lang == "en" else "en_US"}">
    <meta property="og:image" content="{og_img}">
    <meta property="og:site_name" content="PC Workman">
    <meta property="article:modified_time" content="{page["date"]}T12:00:00+01:00">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:site" content="@hck_lab">
    <meta name="twitter:image" content="{og_img}">

    <title>{esc(L["title"])}</title>

    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;900&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="/blog/series.css">
    <link rel="stylesheet" href="/assets/css/site-header.css?v=20261212">
    <link rel="stylesheet" href="/assets/css/feature.css">
    <link rel="stylesheet" href="/assets/css/central.css?v={CSS_V}">
{chr(10).join(jsonld(g) for g in graph)}{extra_head}
</head>
<body class="page-feature">
    <section class="hero">
        {badge}
        <h1>{L["h1"]}</h1>
        <p class="tagline">{L["tagline"]}</p>
    </section>

    <main class="article">
        {body}
    </main>

    <footer class="foot">
        <p>&copy; 2026 HCK_Labs &middot; {common.footer(lang)}</p>
    </footer>

    <script src="/assets/js/site-header.js?v=20261212" defer></script>
</body>
</html>
"""


def check_page(page: dict, lang: str, out: str, new: frozenset = frozenset()) -> list[str]:
    L, errs, where = page[lang], [], f"{page['slug'] or 'hub'} [{lang}]"
    text = out.split("<body", 1)[1]
    for bad in FORBIDDEN:
        if bad.lower() in out.lower():
            errs.append(f"{where}: forbidden text {bad!r}")
    if len(L["desc"]) > 160:
        errs.append(f"{where}: description {len(L['desc'])} > 160 characters")
    if len(L["title"]) > 70:
        errs.append(f"{where}: title {len(L['title'])} > 70 characters")
    n = sentences(L["summary"])
    if not 3 <= n <= 5:
        errs.append(f"{where}: summary has {n} sentences, needs 3 to 5")
    ids = re.findall(r'\sid="([^"]+)"', text)
    if len(ids) != len(set(ids)):
        errs.append(f"{where}: repeated id {sorted({i for i in ids if ids.count(i) > 1})}")
    for a, _ in L.get("toc", []):
        if f'id="{a}"' not in text:
            errs.append(f"{where}: table of contents points to missing #{a}")
    for href in re.findall(r'(?:href|src)="(/[^"#?]*)', text):
        h = href.lstrip("/")
        full = os.path.join(DOCS, h + "index.html" if h == "" or h.endswith("/") else h)
        if not os.path.exists(full) and os.path.relpath(full, DOCS).replace(os.sep, "/") not in new:
            errs.append(f"{where}: link to a missing file {href}")
    return errs


def main(argv: list[str]) -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    check = "--check" in argv
    pages = hub.PAGES + security.PAGES + demo.PAGES + history.PAGES + taught.PAGES + features.PAGES
    pearl = pearls.build(pearl_texts.TEXT)  # a registry page replaces an old hand-written one at the same address
    pages = [p for p in pages if p["slug"] not in {q["slug"] for q in pearl}] + pearl
    errs, stale, written = [], [], 0
    outs = {}
    for page in pages:
        for lang in ("en", "pl"):
            rel = url(page["slug"], lang).lstrip("/")
            rel = rel + "index.html" if rel.endswith("/") else rel
            outs[rel] = (page, lang, render(page, lang))
    for rel, (page, lang, out) in outs.items():
        errs += check_page(page, lang, out, frozenset(outs))
    if errs:
        print("\n".join(errs))
        return 1
    for rel, (page, lang, out) in outs.items():
        full = os.path.join(DOCS, rel)
        # keep the header site_header.py wrote, so a second run changes nothing
        if os.path.exists(full):
            old = open(full, encoding="utf-8").read()
            m = re.search(r"\n?[ \t]*<!-- HEADER:START.*?<!-- HEADER:END -->", old, re.S)
            if m:
                out = out.replace('<body class="page-feature">', '<body class="page-feature">' + m.group(0), 1)
        else:
            old = ""
        if old != out:
            stale.append(rel)
            if not check:
                os.makedirs(os.path.dirname(full), exist_ok=True)
                with open(full, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(out)
                written += 1
    print(f"{len(outs)} central pages, {len(stale)} {'out of date' if check else 'written'}")
    for s in stale:
        print("  ", s)
    return 1 if check and stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
