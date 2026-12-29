"""Build the search index of the site from the pages themselves.

py scripts/site_search.py            write docs/assets/data/search-en.json and search-pl.json, and put the search box in the pages
py scripts/site_search.py --check    say whether the index is up to date, write nothing

Run it after adding or renaming a page. The search itself: docs/assets/js/site-search.js (no server, nothing is sent)."""
import glob, html, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from search_words import EN, PL, SAME, STOP

DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs")
V = "20261212"
KIND = {"guides": ("Guide", "Poradnik"), "features": ("Feature", "Funkcja"), "alternatives": ("Comparison", "Porównanie"), "blog": ("Article", "Artykuł"), "page": ("Page", "Strona"),
        "central": ("PC Workman Central", "PC Workman Central")}
SINGLE = {"download": ("download/index.html", "download/index_pl.html"), "security": ("SECURITY_report.html", "SECURITY_report_pl.html"),
          "privacy": ("privacy_en.html", "privacy.html"), "central": ("central/index.html", "central/index_pl.html"),
          "feedback": ("feedback/index.html", "feedback/index_pl.html"),
          "hck-status": ("hck-labs/status/index.html", "hck-labs/status/index_pl.html"),
          "hckgpt-demo": ("features/hck-gpt/demo/index.html", "features/hck-gpt/demo/index_pl.html")}
# about making games, not about a broken PC: shown lower
GAMEDEV = {"ai-accelerator-depreciation", "bug-reports-that-mean-something", "game-balance-tests", "godot-to-unity", "indie-game-release-cadence", "save-migration-without-breaking-saves",
           "tycoon-game-economy", "unity-deterministic-random", "unity-screenshot-tests", "unity-testable-game-logic", "unity-ui-toolkit-uss-limitations", "unreachable-code-in-games",
           "why-solo-game-projects-die", "breaking-up-the-monolith", "silent-failure-catalogue", "silent-failures-that-pass-every-test"}
BLOG_SKIP = {"friday-shipped-scarred", "monday-grind-blueprint", "wednesday-code-autopsy"}


def text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def one(p, t):
    m = re.search(p, t, re.S | re.I)
    return text(m.group(1)) if m else ""


def fold(s):
    s = s.lower().replace("ł", "l")
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def read(rel):
    return open(os.path.join(DOCS, rel), encoding="utf-8").read()


def entry(key, rel, lang):
    t = read(rel)
    body = t.split("<!-- HEADER:END -->", 1)[-1]
    title = re.sub(r"\s*[|].*$", "", one(r"<title>(.*?)</title>", t))
    h1 = one(r"<h1[^>]*>(.*?)</h1>", body)
    desc = one(r'<meta name="description" content="(.*?)"', t)
    heads = " ".join(text(x) for x in re.findall(r"<h2[^>]*>(.*?)</h2>", body, re.S))
    words = (EN if lang == "en" else PL).get(key, "")
    if lang == "pl" and key in EN:
        words += " " + EN[key]
    url = "/" + re.sub(r"index\.html$", "", rel.replace("\\", "/"))
    kind = key.split("/")[0] if "/" in key else "page"
    short = desc if len(desc) <= 130 else desc[:127].rsplit(" ", 1)[0].rstrip(",.;:") + "..."
    have = set(re.findall(r"[a-z0-9%]+", fold(title + " " + h1 + " " + words)))
    extra = " ".join(sorted({w for w in re.findall(r"[a-z0-9%]+", fold(desc + " " + heads)) if len(w) > 2 and w not in have and w not in STOP[lang].split()}))
    return {"t": title, "u": url, "c": KIND[kind][0 if lang == "en" else 1], "g": "d" if key.split("/")[-1] in GAMEDEV else kind[0], "d": short, "k": fold(h1 + " " + words), "x": extra}


def build(lang):
    out = []
    for d in ("guides", "features", "alternatives", "blog"):
        for folder in sorted(glob.glob(os.path.join(DOCS, d, "*", ""))):
            slug = os.path.basename(os.path.dirname(folder))
            if slug in BLOG_SKIP:
                continue
            for f in sorted(glob.glob(os.path.join(folder, "index*.html"))):
                rel = os.path.relpath(f, DOCS).replace("\\", "/")
                t = read(rel)
                if re.search(r'<meta name="robots" content="noindex', t) or one(r'<html[^>]*lang="(\w\w)', t) != lang:
                    continue
                out.append(entry(f"{d}/{slug}", rel, lang))
    # the Central section: demo, security, features, history (not the demo app itself, which is noindex)
    for f in sorted(glob.glob(os.path.join(DOCS, "central", "**", "index*.html"), recursive=True)):
        rel = os.path.relpath(f, DOCS).replace("\\", "/")
        if rel.count("/") < 2 or rel.startswith(("central/demo/app/", "central/plan/")):
            continue
        t = read(rel)
        if re.search(r'<meta name="robots" content="noindex', t) or one(r'<html[^>]*lang="(\w\w)', t) != lang:
            continue
        out.append(entry("central/" + rel[len("central/"):].rsplit("/", 1)[0], rel, lang))
    for key, pair in SINGLE.items():
        out.append(entry(key, pair[0 if lang == "en" else 1], lang))
    # every process of the list, so "svchost.exe" goes straight to its card
    rel = "guides/windows-processes/index%s.html" % ("" if lang == "en" else "_pl")
    procs = []
    for pid, block in re.findall(r'<article class="proc" id="([^"]+)"(.*?)</article>', read(rel), re.S):
        name = one(r"<code>(.*?)</code>", block)
        what = one(r'<p class="proc__who"><b>(.*?)</b>', block)
        procs.append([name, pid, what[:60]])
    return {"same": [g.split() for g in SAME[lang]], "stop": fold(STOP[lang]).split(), "pages": out, "procs": procs}


def box(lang):
    """the box on the two guides pages; the home page has its own markup"""
    en = lang == "en"
    return f'''<!-- SEARCH:START (written by scripts/site_search.py) -->
    <section class="find" aria-label="{"Search guides by problem" if en else "Szukaj poradnika po problemie"}">
        <div class="find-inner">
            <label class="find-label" for="guideSearch">{"Have a problem <b>right now?</b>" if en else "Masz problem <b>właśnie teraz?</b>"}</label>
            <input id="guideSearch" data-site-search="{lang}" data-into="guideResults" type="search" autocomplete="off" spellcheck="false" placeholder="{"high RAM, loud fans, unknown process, will this CPU fit..." if en else "pełny RAM, głośny wentylator, nieznany proces, czy procesor pasuje..."}">
            <div id="guideResults" class="ssr" aria-live="polite"></div>
            <div class="find-hint">{"Type a symptom, not a title. Typos are fine. The search runs in your browser, nothing is sent." if en else "Wpisz objaw, nie tytuł. Literówki nie przeszkadzają. Szukanie działa w twojej przeglądarce, niczego nie wysyła."}</div>
        </div>
    </section>
    <!-- SEARCH:END -->'''


def main():
    check, stale = "--check" in sys.argv, 0
    for lang in ("en", "pl"):
        data = build(lang)
        s = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        p = os.path.join(DOCS, "assets", "data", f"search-{lang}.json")
        old = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        stale += old != s
        if not check and old != s:
            open(p, "w", encoding="utf-8", newline="\n").write(s)
        print(lang, len(data["pages"]), "pages,", len(data["procs"]), "processes,", len(s.encode()) // 1024, "KB", "" if old == s else ("OUT OF DATE" if check else "written"))
        p = os.path.join(DOCS, "guides", "index.html" if lang == "en" else "index_pl.html")
        raw = open(p, encoding="utf-8", newline="").read()
        t = raw.replace("\r\n", "\n")
        t = re.sub(r"<!-- SEARCH:START.*?<!-- SEARCH:END -->", lambda m: box(lang), t, flags=re.S)
        new = t.replace("\n", "\r\n") if "\r\n" in raw else t
        if new != raw:
            stale += 1
            if not check:
                open(p, "w", encoding="utf-8", newline="").write(new)
    if check:
        sys.exit(1 if stale else 0)


if __name__ == "__main__":
    main()
