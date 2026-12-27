"""Feature subpages of PC Workman Central built from the feature registry: one page per pearl.

Three sources, all in this repository, so the pages build the same on any machine:
  * registry/features.json      the registry Central itself uses (status, demo view, tests, guide);
                                copied in by scripts/central_material.py, never edited by hand;
  * registry/shots/<slug>.json  the annotated screenshots of a feature (numbered callouts),
                                images in docs/assets/images/central/features/<slug>/;
  * pearl_texts.py              the words of each page, written by hand from the builder's facts.

A feature gets a page only when all three exist, so a half-ready feature never goes live.
The status badge and its sentence come only from the registry: the site and the app say the same."""

from __future__ import annotations

import html
import json
import os

from . import sources
from .common import APP, DATE, taught_cta, try_demo, u

HERE = os.path.dirname(os.path.abspath(__file__))
REG_DIR = os.environ.get("CENTRAL_REGISTRY_DIR") or os.path.join(HERE, "registry")
IMG_FEAT = "/assets/images/central/features/"

W = {
    "en": dict(view_demo="Open this view in the demo", more_views="More views", status_h="Status", status_more="What the statuses mean", shots_h="On the screen", what_h="What it does",
               how_h="How it works", sec_h="Security measures", limits_h="Limits, said plainly", tests_h="Tests that cover it",
               tests_p="From the test suite of PC Workman Central, run on simulated fleets.",
               tests_file="Test file", tests_names="What they check", tests_n="Tests", tests_total="tests in total",
               guide_h="Guide", guide_soon="Coming to Central: <b>Start this guide in the app</b>, so the same steps open on your own screen.",
               guide_app="In Central: <b>Start this guide in the app</b> ({where}).",
               demo_what="Opens the demo at exactly this view. It runs in your browser on simulated PCs: nothing to install, nothing is sent.",
               legend="Numbers on the screenshot", badge="Feature &middot; Central Preview",
               facts_h="Key facts", f_status="Status", f_tests="Tests that cover it", f_files="in {n} test files", f_demo="In the demo",
               f_demo_v="yes, this exact view", f_guide="Guide", f_guide_v="{n} steps", f_module="Code", f_since="Since",
               tech_h="Technical details", steps_h="Step by step", flow_h="Data flow", stored_h="What is stored, and where",
               leaves_h="What leaves the machine", why_h="Why this matters", src_h="Sources", taught_h="What PC Workman taught us",
               cite_h="Cite this page", cite_upd="updated"),
    "pl": dict(view_demo="Otwórz ten widok w demie", more_views="Więcej widoków", status_h="Status", status_more="Co znaczą statusy", shots_h="Na ekranie", what_h="Co robi",
               how_h="Jak to działa", sec_h="Zabezpieczenia", limits_h="Ograniczenia, wprost", tests_h="Testy, które to sprawdzają",
               tests_p="Z zestawu testów PC Workman Central, uruchamianych na symulowanych flotach.",
               tests_file="Plik testów", tests_names="Co sprawdzają", tests_n="Testy", tests_total="testów razem",
               guide_h="Poradnik", guide_soon="Wkrótce w Centralu: <b>Uruchom ten poradnik w aplikacji</b>, żeby te same kroki otworzyły się na Twoim ekranie.",
               guide_app="W Centralu: <b>Uruchom ten poradnik w aplikacji</b> ({where}).",
               demo_what="Otwiera demo dokładnie w tym widoku. Działa w Twojej przeglądarce na symulowanych komputerach: nic do instalowania, nic nie jest wysyłane.",
               legend="Numery na zrzucie", badge="Funkcja &middot; Central Preview",
               facts_h="Najważniejsze fakty", f_status="Status", f_tests="Testy, które to sprawdzają", f_files="w {n} plikach testów", f_demo="W demie",
               f_demo_v="tak, dokładnie ten widok", f_guide="Poradnik", f_guide_v="{n} kroków", f_module="Kod", f_since="Od wersji",
               tech_h="Szczegóły techniczne", steps_h="Krok po kroku", flow_h="Przepływ danych", stored_h="Co jest zapisywane i gdzie",
               leaves_h="Co wychodzi poza komputer", why_h="Dlaczego to ważne", src_h="Źródła", taught_h="Czego nauczył nas PC Workman",
               cite_h="Jak cytować tę stronę", cite_upd="aktualizacja"),
}


def _load(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


REGISTRY = _load(os.path.join(REG_DIR, "features.json"))
FEATURES = {f["slug"]: f for f in (REGISTRY or {}).get("features", [])}


def shots_of(slug: str) -> list:
    return _load(os.path.join(REG_DIR, "shots", slug + ".json")) or []


# ── pieces ────────────────────────────────────────────────────────────────

# The status of Central as a whole, said the same way on every page (agreed 25.12.2026).
CENTRAL_STATUS = {
    "en": "Central as a whole: built and tested on simulated fleets. The real-hardware path is written and covered by tests. Waiting for first tests on real PCs in classrooms.",
    "pl": "Central jako całość: zbudowany i przetestowany na symulowanych flotach. Ścieżka dla prawdziwego sprzętu jest napisana i pokryta testami. Czeka na pierwsze testy na prawdziwych komputerach w pracowniach.",
}


# The pilot as an invitation (Marcin's words, 26.12.2026): he installs and configures on site himself.
PILOT_INVITE = {
    "en": 'First tests on real PCs: for the pilot, Marcin installs and configures Central on site. Schools and companies with more than 20 PCs are welcome to <a href="/central/#pilot">write</a>.',
    "pl": 'Pierwsze testy na prawdziwych komputerach: na pilotaż Marcin sam instaluje i konfiguruje Centrala na miejscu. Szkoły i firmy z ponad 20 komputerami mogą śmiało <a href="/central/index_pl.html#pilot">napisać</a>.',
}


def status_badge(key: str, lang: str, full: bool = False, feat: dict | None = None) -> str:
    """The one status badge of the site, in the registry's words, so the site and the app say the same."""
    st = REGISTRY["statuses"][key]
    sentence = st[lang]
    short = (st.get("short") or {}).get(lang) or sentence.split(". ")[0].split("; ")[0].rstrip(".")
    badge = f'<span class="ct-badge ct-badge--{html.escape(key)}">{short}</span>'
    if not full:
        return badge
    why = f' {feat["why"][lang]}' if feat and feat.get("why") else ""
    lines = [f"<p><b>{sentence.rstrip('.')}.</b></p>" if sentence != short else "<p>" + why + "</p>"]
    if feat and feat.get("needs"):
        lines.append(f'<p>{"Works for real" if lang == "en" else "Zadziała naprawdę"}: {feat["needs"][lang]}.</p>')
    if not sentence.startswith(CENTRAL_STATUS[lang].split(": ", 1)[1][:40]):
        lines.append(f'<p class="ct-status__all">{CENTRAL_STATUS[lang]}</p>')
    lines.append(f'<p class="ct-status__pilot">{PILOT_INVITE[lang]}</p>')
    return f'<div class="ct-status">{badge}<div>{"".join(lines)}</div><a href="{u("features", lang)}#status">{W[lang]["status_more"]}</a></div>'


def annotated(slug: str, shot: dict, lang: str, first: bool = False) -> str:
    """A screenshot with numbered callouts drawn over it (HTML, so they stay sharp and translated) and a legend below."""
    w, h = shot.get("size", [1280, 720])
    src = IMG_FEAT + slug + "/" + shot["files"][lang]
    load = ' fetchpriority="high"' if first else ' loading="lazy" decoding="async"'
    pins = ""
    if not shot.get("baked"):
        xy = lambda c: c["xy_pl"] if lang == "pl" and c.get("xy_pl") else (c["x"], c["y"])
        pins = "".join(f'<span class="ct-pin" style="left:{xy(c)[0] * 100:.1f}%;top:{xy(c)[1] * 100:.1f}%" aria-hidden="true">{c["n"]}</span>'
                       for c in shot.get("callouts", []))
    legend = ""
    if shot.get("callouts"):
        legend = (f'<ol class="ct-legend" aria-label="{W[lang]["legend"]}">'
                  + "".join(f'<li><b class="ct-pin">{c["n"]}</b><span>{c[lang]}</span></li>' for c in shot["callouts"]) + "</ol>")
    cls = "ct-ann ct-ann--phone" if shot.get("kind") == "phone" else "ct-ann"
    alt = shot["alt"][lang] if len(shot["alt"][lang]) > 40 else shot["caption"][lang]
    view = ""
    if shot.get("url", "").startswith("#/"):
        href = APP + ("?lang=pl" if lang == "pl" else "?lang=en") + shot["url"]
        view = f' <a href="{html.escape(href)}">{W[lang]["view_demo"]}</a>'
    return (f'<figure class="{cls}"><div class="ct-ann__img"><img src="{src}" alt="{html.escape(alt)}" width="{w}" height="{h}"{load}>{pins}</div>'
            f'<figcaption>{shot["caption"][lang]}{view}</figcaption>{legend}</figure>')


# Code that is not in the public Preview package (Marcin, 25.12.2026): named on the site only in words.
NOT_PUBLIC = ("pcw_central/real/", "tests/test_real_", "tools/packaging/")
PRIVATE_WORDS = {
    "module": {"en": "the real-hardware code (not in the Preview package)", "pl": "kod dla prawdziwego sprzętu (poza paczką Preview)"},
    "tests": {"en": "Tests of the real-hardware code", "pl": "Testy kodu dla prawdziwego sprzętu"},
}


def is_private(path: str) -> bool:
    return any(path.startswith(x) for x in NOT_PUBLIC)


def tests_block(feat: dict, lang: str) -> str:
    t = W[lang]
    rows, total = [], 0
    for x in feat.get("tests", []):
        n = int(x.get("count") or len(x.get("names", [])))
        total += n
        names = ", ".join(f"<code>{html.escape(s)}</code>" for s in x.get("names", [])[:6])
        where = PRIVATE_WORDS["tests"][lang] if is_private(x["file"]) else f'<code>{html.escape(x["file"])}</code>'
        rows.append(f'<tr><td>{where}</td><td>{names}</td><td>{n}</td></tr>')
    if not rows:
        return ""
    return (f'<h2 id="tests">{t["tests_h"]}</h2>\n<p>{t["tests_p"]} <b>{total} {t["tests_total"]}.</b></p>\n'
            f'<div class="ft-table-wrap"><table class="ct-tests"><thead><tr><th>{t["tests_file"]}</th><th>{t["tests_names"]}</th><th>{t["tests_n"]}</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def guide_block(feat: dict, lang: str) -> str:
    g = feat.get("guide")
    if not g or not g.get("steps", {}).get(lang):
        return ""
    t = W[lang]
    steps = "".join(f"<li>{s}</li>" for s in g["steps"][lang])
    where = (g.get("where") or {}).get(lang)
    note = t["guide_app"].format(where=where) if g.get("in_app") and where else t["guide_soon"]
    return f'<h2 id="guide">{t["guide_h"]}</h2>\n<ol class="ct-steps">{steps}</ol>\n<p class="ct-guide-note">{note}</p>'


def ul(items) -> str:
    return "<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>"


# ── pages ─────────────────────────────────────────────────────────────────

def tests_total(feat: dict) -> tuple[int, int]:
    xs = feat.get("tests", [])
    return sum(int(x.get("count") or len(x.get("names", []))) for x in xs), len(xs)


def facts_box(feat: dict, T: dict, lang: str) -> str:
    """Numbers only from the registry, plus the page's own facts (each one checked against code or tests)."""
    t = W[lang]
    rows = [(t["f_status"], status_badge(feat["status"], lang))]
    n, files = tests_total(feat)
    if n:
        rows.append((t["f_tests"], f'<a href="#tests">{n}</a> {t["f_files"].format(n=files)}'))
    if feat.get("demo"):
        rows.append((t["f_demo"], f'<a href="#demo">{t["f_demo_v"]}</a>'))
    g = (feat.get("guide") or {}).get("steps", {}).get(lang)
    if g:
        rows.append((t["f_guide"], f'<a href="#guide">{t["f_guide_v"].format(n=len(g))}</a>'))
    rows += [(k, v) for k, v in T.get("facts", [])]
    if feat.get("module"):
        rows.append((t["f_module"], PRIVATE_WORDS["module"][lang] if is_private(feat["module"]) else f'<code>{html.escape(feat["module"])}</code>'))
    if feat.get("since"):
        rows.append((t["f_since"], html.escape(feat["since"])))
    return (f'<section class="ct-facts" id="key-facts" aria-labelledby="key-facts-h"><h2 id="key-facts-h">{t["facts_h"]}</h2><dl>'
            + "".join(f"<div><dt>{k}</dt><dd>{v}</dd></div>" for k, v in rows) + "</dl></section>")


def why_block(T: dict, lang: str) -> str:
    if not T.get("why"):
        return ""
    t = W[lang]
    src = sources.items(T.get("sources", []), lang)
    return f'<h2 id="why">{t["why_h"]}</h2>\n{T["why"]}' + (f'\n<h3 id="sources">{t["src_h"]}</h3>\n{src}' if src else "")


def tech_block(T: dict, lang: str) -> str:
    t = W[lang]
    out = [f'<h2 id="technical">{t["tech_h"]}</h2>']
    if T.get("steps"):
        out.append(f'<h3 id="step-by-step">{t["steps_h"]}</h3>\n<ol class="ct-steps">' + "".join(f"<li>{x}</li>" for x in T["steps"]) + "</ol>")
    if T.get("flow"):
        out.append(f'<h3 id="data-flow">{t["flow_h"]}</h3>\n{T["flow"]}')
    if T.get("stored"):
        out.append(f'<h3 id="stored">{t["stored_h"]}</h3>\n' + ul(T["stored"]))
    if T.get("leaves"):
        out.append(f'<h3 id="leaves">{t["leaves_h"]}</h3>\n' + ul(T["leaves"]))
    return "\n".join(out) if len(out) > 1 else ""


def cite_line(T: dict, lang: str, url: str, date: str) -> str:
    t = W[lang]
    title = html.escape(T["title"])
    return (f'<p class="ct-cite" id="cite"><b>{t["cite_h"]}:</b> Marcin Firmuga, &ldquo;{title}&rdquo;, HCK Labs, '
            f'<a href="{url}">{url}</a>, {t["cite_upd"]} {date}.</p>')


def page(slug: str, text: dict) -> dict:
    feat = FEATURES[slug]
    shots = shots_of(slug)
    date = (REGISTRY or {}).get("date", DATE)
    out = {"slug": "features/" + slug, "parents": ["features"], "date": date,
           "published": text.get("published", date)}
    for lang in ("en", "pl"):
        T, t = text[lang], W[lang]
        url = "https://pcworkman.dev" + u("features/" + slug, lang).removesuffix(".html")
        body = [status_badge(feat["status"], lang, full=True, feat=feat), facts_box(feat, T, lang)]
        if shots:
            body.append(annotated(slug, shots[0], lang, first=True))
        body.append(f'<h2 id="what">{t["what_h"]}</h2>\n' + ul(T["what"]))
        if feat.get("demo"):
            body.append('<div id="demo">' + try_demo(lang, feat["demo"].lstrip("#/"), t["demo_what"]) + "</div>")
        body.append(f'<h2 id="how">{t["how_h"]}</h2>\n{T["how"]}')
        if shots[1:]:
            body.append(f'<h3 id="more-views">{t["more_views"]}</h3>\n<div class="ct-shots">' + "".join(annotated(slug, s, lang) for s in shots[1:]) + "</div>")
        body.append(tech_block(T, lang))
        body.append(f'<h2 id="security">{t["sec_h"]}</h2>\n' + ul(T["security"]))
        body.append(why_block(T, lang))
        if T.get("taught"):
            body.append(f'<h2 id="pc-workman">{t["taught_h"]}</h2>\n<p class="ct-taught">{T["taught"]}</p>\n'
                        + taught_cta(lang, T.get("taught_lesson", "")))
        if T.get("limits"):
            body.append(f'<h2 id="limits">{t["limits_h"]}</h2>\n' + ul(T["limits"]))
        body.append(tests_block(feat, lang))
        body.append(guide_block(feat, lang))
        body.append(cite_line(T, lang, url, date))
        toc = [("what", t["what_h"]), ("how", t["how_h"])]
        toc += [("technical", t["tech_h"])] if tech_block(T, lang) else []
        toc += [("security", t["sec_h"])]
        toc += [("why", t["why_h"])] if T.get("why") else []
        toc += [("pc-workman", t["taught_h"])] if T.get("taught") else []
        toc += [("limits", t["limits_h"])] if T.get("limits") else []
        toc += [("tests", t["tests_h"])] if feat.get("tests") else []
        toc += [("guide", t["guide_h"])] if guide_block(feat, lang) else []
        toc += [("faq", "FAQ" if lang == "en" else "Pytania")] if T.get("faq") else []
        ld = {"citation": sources.ld(T.get("sources", [])), "keywords": T.get("keywords", ""),
              "isAccessibleForFree": True, "proficiencyLevel": "Beginner"}
        if shots:
            ld["image"] = "https://pcworkman.dev" + og_path(slug, shots[0], lang)
        out[lang] = {
            "title": T["title"], "crumb": T.get("crumb") or feat["name"][lang], "desc": T["desc"],
            "badge": t["badge"], "h1": T["h1"], "tagline": T["tagline"], "summary": T["summary"],
            "toc": toc, "body": "\n".join(b for b in body if b), "faq": T.get("faq", []),
            "related": T.get("related", []), "ld": {k: v for k, v in ld.items() if v},
            "og": og_path(slug, shots[0], lang) if shots else None,
        }
    import json as _json, re as _re
    dump = _json.dumps(out, ensure_ascii=False)
    bad = [x for x in NOT_PUBLIC if x in dump] + _re.findall(r"<code>real/[^<]*</code>", dump)
    if bad:
        raise ValueError(f"{slug}: names code that is not in the Preview package: {bad[:3]}")
    return out


def og_path(slug: str, shot: dict, lang: str) -> str:
    """The share picture: the first screenshot with its numbers drawn in, 1200x630 (made by central_material.py)."""
    return IMG_FEAT + slug + "/" + shot.get("og", {}).get(lang, shot["files"][lang])


def llms_lines() -> list[str]:
    """One line per feature page for docs/llms.txt, from the registry."""
    out = []
    for slug, f in FEATURES.items():
        st = REGISTRY["statuses"][f["status"]]
        short = (st.get("short") or {}).get("en") or st["en"].split(". ")[0]
        out.append(f'  - {f["name"]["en"]} ({short.lower()}): {f["line"]["en"]} '
                   f'[English](https://pcworkman.dev/central/features/{slug}/) | [Polski](https://pcworkman.dev/central/features/{slug}/index_pl)')
    return out


def build(texts: dict) -> list:
    """Pages for every feature that has registry entry, screenshots data (may be empty) and words."""
    if not REGISTRY:
        return []
    return [page(slug, texts[slug]) for slug in FEATURES if slug in texts]


def hub_cards(lang: str, texts: dict, skip: tuple = ()) -> str:
    """Cards for /central/features/: screenshot, name, one line and the same status badge."""
    out = []
    for slug, f in FEATURES.items():
        if slug not in texts or slug in skip:
            continue
        shots = shots_of(slug)
        w, h = (shots[0].get("size") or (1600, 900)) if shots else (0, 0)
        img = (f'<img src="{IMG_FEAT}{slug}/{shots[0]["files"][lang]}" alt="" width="{w}" height="{h}" loading="lazy" decoding="async">' if shots else "")
        out.append(f'<a class="ct-gem" href="{u("features/" + slug, lang)}">{img}<div><b>{f["name"][lang]}</b>'
                   f'<span>{f["line"][lang]}</span>{status_badge(f["status"], lang)}</div></a>')
    return '<div class="ct-gems">' + "".join(out) + "</div>" if out else ""


def status_section(lang: str, texts: dict) -> str:
    """/central/features/#status: what each badge means, then every registry feature with its badge."""
    st_ = REGISTRY["statuses"]
    used = {f["status"] for f in FEATURES.values()}
    head = ("How to read the status" if lang == "en" else "Jak czytać status")
    intro = ("Every feature carries one of these badges. The words come from the same registry the program reads, so the site and Central say the same."
             if lang == "en" else "Każda funkcja ma jedną z tych plakietek. Słowa pochodzą z tego samego rejestru, który czyta program, więc strona i Central mówią to samo.")
    plain = {"built": {"en": "The demo fleet is simulated; the feature itself works as shown.", "pl": "Flota w demie jest symulowana; sama funkcja działa tak, jak widać."}}
    rows = "".join(f"<li>{status_badge(k, lang)} " + (plain.get(k, {}).get(lang, "") if status_badge(k, lang).endswith(f">{st_[k][lang]}</span>") else st_[k][lang] + ".") + "</li>"
                   for k in st_ if k in used)
    allh = ("Every feature in the registry" if lang == "en" else "Każda funkcja z rejestru")
    items = []
    for slug, f in FEATURES.items():
        name = f'<a href="{u("features/" + slug, lang)}">{f["name"][lang]}</a>' if slug in texts else f["name"][lang]
        items.append(f'<tr><td>{name}</td><td>{status_badge(f["status"], lang)}</td><td>{f["line"][lang]}</td></tr>')
    th = ("<tr><th>Feature</th><th>Status</th><th>What it does</th></tr>" if lang == "en"
          else "<tr><th>Funkcja</th><th>Status</th><th>Co robi</th></tr>")
    return (f'<h2 id="status">{head}</h2>\n<p>{intro}</p>\n<ul class="ct-status-list">{rows}</ul>\n<p class="ct-status__all">{CENTRAL_STATUS[lang]}</p>\n'
            f'<h3 id="registry">{allh}</h3>\n<div class="ft-table-wrap"><table class="ct-registry">{th}{"".join(items)}</table></div>')
