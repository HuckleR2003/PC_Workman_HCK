"""Small support block at the end of every guide, on the download pages and on the
profile: Marcin's photo, one warm sentence and one button. PC Workman stays free;
this is a kind ask, never a banner or a popup. Plain links, no tracking.

    py scripts/site_thanks.py           write every page that needs it
    py scripts/site_thanks.py --check   only list the pages that would change

The block sits between THANKS markers and is rewritten on every run, so change
the text here, never in the pages. scripts/answer_pages.py calls add() so the
guides it generates keep the block. A new guide gets it by running this script
after the page exists (like scripts/site_header.py).
"""
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
HUBS = ("guides/index.html", "guides/index_pl.html", "guides/security/index.html", "guides/security/index_pl.html")
PAGES = (("download/index.html", "download"), ("download/index_pl.html", "download"),
         ("blog/profile.html", "profile"), ("blog/profile_pl.html", "profile"))
CSS = '<link rel="stylesheet" href="/assets/css/thanks.css?v=20261228">'
START = "<!-- THANKS:START (written by scripts/site_thanks.py, do not edit here) -->"
END = "<!-- THANKS:END -->"
IMG = "/assets/images/marcin/at-the-desk-thumb.webp"
WHERE = "https://linktr.ee/marcin_firmuga"   # Marcin's own links page, same tab

TEXT = {
    "pl": dict(
        label="Wesprzyj PC Workman",
        alt="Marcin Firmuga przy biurku po godzinach",
        where="Gdzie mnie znaleźć",
        before='<section id="stan">',
        text="<b>Hejka!</b> PC Workman powstaje po godzinach od prawie dwóch lat, z myślą o Was. "
             "Jeśli chcesz i możesz, postaw mi Monsterka na kolejną noc, w którą zrobię go lepszym "
             "i działającym na jeszcze większej liczbie komputerów :)",
        btn="Postaw Monsterka",
        url="https://buycoffee.to/hcklabs",
    ),
    "en": dict(
        label="Support PC Workman",
        alt="Marcin Firmuga at his desk after hours",
        where="Where to find me",
        before='<section id="state">',
        text="<b>Hey!</b> I've been building PC Workman after hours for almost two years. "
             "If you want to and can, buy me a Monster for the next night of making it better "
             "and making it work on even more PCs :)",
        btn="Sponsor on GitHub",
        url="https://github.com/sponsors/HuckleR2003",
    ),
}


def block(lang, on_profile=False):
    t = TEXT[lang]
    return f"""        {START}
        <aside class="pcw-thanks" aria-label="{t['label']}">
            <div class="pcw-thanks__me">
                <img src="{IMG}" width="84" height="84" alt="{t['alt']}" loading="lazy" decoding="async">
                <a href="{WHERE}" rel="me">{t['where']}</a>
            </div>
            <div class="pcw-thanks__body">
                <p>{t['text']}</p>
                <a class="pcw-thanks__btn" href="{t['url']}" target="_blank" rel="noopener">{t['btn']}</a>
            </div>
        </aside>
        {END}
"""


def _line_start(t, i):
    return t.rfind("\n", 0, i) + 1


def add(html, kind="guide"):
    """Return html with exactly one current block (kind: guide, download or profile)."""
    crlf = "\r\n" in html
    t = html.replace("\r\n", "\n")
    lang = re.search(r'<html[^>]*\blang="([a-z]{2})"', t).group(1)
    if lang not in TEXT:
        return html
    s = t.find(START)
    if s >= 0:                                    # drop the old block, the exact inverse of the insert below
        e = t.index(END, s) + len(END) + 1
        t = t[:_line_start(t, s)] + t[e:]
    if CSS not in t:
        t = t.replace("</head>", "    " + CSS + "\n</head>", 1)
    if kind == "profile":
        at = t.index(TEXT[lang]["before"])
    else:
        at = t.rfind("</main>")
        if at < 0:
            return html
        foot = t.rfind("<footer")
        if foot > at and len(re.sub(r"<[^>]+>|\s", "", t[at + 7:foot])) > 200:
            at = foot                             # text after </main> (the process list): the block goes after it
    at = _line_start(t, at)
    t = t[:at] + block(lang, kind == "profile") + t[at:]
    return t.replace("\n", "\r\n") if crlf else t


def targets(skip=()):
    out = []
    for p in sorted(glob.glob(os.path.join(ROOT, "guides", "**", "*.html"), recursive=True)):
        rel = os.path.relpath(p, ROOT).replace("\\", "/")
        if rel not in HUBS and not rel.startswith(tuple(skip)):
            out.append((rel, "guide"))
    return out + list(PAGES)


def main(write=True, skip=()):
    changed = []
    for rel, kind in targets(skip):
        p = os.path.join(ROOT, rel)
        old = open(p, encoding="utf-8", newline="").read()
        new = add(old, kind)
        if new != old:
            changed.append(rel)
            if write:
                open(p, "w", encoding="utf-8", newline="").write(new)
    for rel in changed:
        print(("would change " if not write else "wrote ") + rel)
    print(len(targets(skip)), "pages,", len(changed), "changed" if write else "would change")
    return changed


if __name__ == "__main__":
    main(write="--check" not in sys.argv)
