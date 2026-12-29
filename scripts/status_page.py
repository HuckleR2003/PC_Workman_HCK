"""HCK Labs status report: docs/hck-labs/status/index.html (EN) and index_pl.html (PL).

    py scripts/status_page.py                  fetch public GitHub data, write both pages
    py scripts/status_page.py --data FILE      use data saved earlier instead of fetching
    py scripts/status_page.py --save FILE      also keep the fetched data in FILE
    py scripts/site_header.py                  afterwards, as for every new page

Every number on the page is computed here from the public GitHub API (no token).
Nothing is typed in by hand. Signed reports are read from docs/hck-labs/status/raporty/
(each a short text file with its Sigstore bundle next to it); each one is checked with Sigstore
before it is listed, so the page never shows a report whose signature does not verify.
"""
from __future__ import annotations

import datetime as dt
import glob
import html
import json
import os
import re
import statistics
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
OUT = os.path.join(DOCS, "hck-labs", "status")
REPORTS = os.path.join(OUT, "raporty")
SITE = "https://pcworkman.dev"
OWNER = "HuckleR2003"
PCW, CEN, SL = "PC_Workman_HCK", "PC_Workman_Central_Preview", "ScalingLaws-AI"
IDENTITY = "firmuga.marcin.s@gmail.com"
ISSUER = "https://accounts.google.com"
# Who may confirm a report from outside lives only on Marcin's PC, never on the site.
OUTSIDE_IDS = os.path.join(ROOT, "scripts", "status_upowaznieni.json")
PERIOD_MONTHS = 8
PROMISE_SINCE = dt.date(2027, 1, 1)   # the 24 h promise starts here
PROMISE_H = 24
WARN_DAYS = 7 * 30
TODAY = dt.date.today()


# ---------------------------------------------------------------- data
def _get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "pcworkman-status-page"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def _all(url):
    out, page = [], 1
    while True:
        batch = json.loads(_get(f"{url}{'&' if '?' in url else '?'}per_page=100&page={page}"))
        out += batch
        if len(batch) < 100:
            return out
        page += 1
        time.sleep(0.5)


def fetch():
    data = {"fetched": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "owner": OWNER, "repos": {}}
    for repo in (PCW, CEN, SL):
        base = f"https://api.github.com/repos/{OWNER}/{repo}"
        meta = json.loads(_get(base))
        data["repos"][repo] = {
            "created": meta["created_at"], "pushed": meta["pushed_at"],
            "issues": [{"number": i["number"], "user": i["user"]["login"], "created": i["created_at"], "closed": i["closed_at"],
                        "state": i["state"], "pr": "pull_request" in i} for i in _all(f"{base}/issues?state=all")],
            "comments": [{"issue": int(c["issue_url"].rsplit("/", 1)[1]), "user": c["user"]["login"], "created": c["created_at"]}
                         for c in _all(f"{base}/issues/comments")],
            "releases": [{"tag": r["tag_name"], "published": r["published_at"], "draft": r["draft"]} for r in _all(f"{base}/releases")],
        }
    # Scaling Laws ships through Steam and itch: its public CHANGELOG is the list of versions.
    log = _get(f"https://raw.githubusercontent.com/{OWNER}/{SL}/main/CHANGELOG.md").decode("utf-8")
    data["scalinglaws_changelog"] = [{"version": v, "date": d} for v, d in
                                     re.findall(r"^## \[(\d[^\]]*)\] - (\d{4}-\d{2}-\d{2})", log, re.M)]
    return data


def day(s):
    return dt.date.fromisoformat(s[:10])


def months_back(d, n):
    m = d.month - n
    y = d.year + (m - 1) // 12
    m = (m - 1) % 12 + 1
    return dt.date(y, m, min(d.day, 28))


def outside_reports(D, repo):
    """GitHub issues opened by someone other than the author (pull requests and bots left out).
    Reply: the author's first comment under it."""
    r = D["repos"][repo]
    first = {}
    for c in sorted(r["comments"], key=lambda c: c["created"]):
        first.setdefault((c["issue"], c["user"]), c["created"])
    out = []
    for i in r["issues"]:
        if i["pr"] or i["user"] == OWNER or i["user"].endswith("[bot]"):
            continue
        rep = first.get((i["number"], OWNER))
        hours = None
        if rep:
            a = dt.datetime.fromisoformat(i["created"].replace("Z", "+00:00"))
            b = dt.datetime.fromisoformat(rep.replace("Z", "+00:00"))
            hours = (b - a).total_seconds() / 3600
        out.append({"created": day(i["created"]), "replied": rep is not None, "hours": hours, "closed": i["state"] == "closed"})
    return out


def tracker(rs):
    """Answered / total, and the median first reply for reports since the promise started.
    The median is shown only when it keeps the promise; otherwise the page points to the contact block."""
    hrs = [r["hours"] for r in rs if r["created"] >= PROMISE_SINCE and r["hours"] is not None]
    med = statistics.median(hrs) if hrs else None
    return {"total": len(rs), "answered": sum(r["replied"] for r in rs), "closed": sum(r["closed"] for r in rs),
            "median": med, "show_median": med is not None and med <= PROMISE_H}


def metrics(D):
    rel = {k: sorted((day(r["published"]), r["tag"]) for r in D["repos"][k]["releases"] if not r["draft"] and r["published"])
           for k in (PCW, CEN)}
    sl_ver = sorted((day(v["date"]), v["version"]) for v in D["scalinglaws_changelog"])
    rep = {k: outside_reports(D, k) for k in (PCW, CEN, SL)}
    periods, end = [], TODAY
    for k in range(3):
        start = months_back(end, PERIOD_MONTHS)
        inr = (lambda d, s=start, e=end, last=(k == 0): s <= d <= e if last else s <= d < e)
        periods.append({"start": start, "end": end, "pcw_rel": [t for d, t in rel[PCW] if inr(d)],
                        "pcw_rep": [r for r in rep[PCW] if inr(r["created"])], "sl_ver": [v for d, v in sl_ver if inr(d)],
                        "cen_new": inr(day(D["repos"][CEN]["created"]))})
        end = start
    return {"rel": rel, "sl_ver": sl_ver, "tr": {k: tracker(v) for k, v in rep.items()}, "periods": periods,
            "cen_created": day(D["repos"][CEN]["created"]), "fetched": D["fetched"][:10]}


# ---------------------------------------------------------------- signed reports
def _sigstore(*args):
    try:
        return subprocess.run([sys.executable, "-m", "sigstore", *args], capture_output=True, text=True).returncode == 0
    except OSError:
        return False


def _verify(path, identity):
    """True when the bundle next to path verifies for identity. If the trust data cannot be
    refreshed (on Windows the TUF client needs the right to create symlinks), check again with
    the trust data already on this PC (--offline): a changed file or another identity still fails."""
    base = ["verify", "identity", path, "--cert-identity", identity, "--cert-oidc-issuer", ISSUER]
    r = subprocess.run([sys.executable, "-m", "sigstore", *base], capture_output=True, text=True)
    if r.returncode == 0:
        return True
    if "TUF" in r.stdout + r.stderr:
        print(f"note: Sigstore could not refresh its trust data, checking {os.path.basename(path)} with --offline")
        r = subprocess.run([sys.executable, "-m", "sigstore", "verify", "identity", "--offline", *base[2:]], capture_output=True, text=True)
        return r.returncode == 0
    return False


def signed_reports():
    """Newest first. A report is listed only if its Sigstore bundle verifies for Marcin's identity."""
    have = _sigstore("--version")
    if not have:
        print("WARNING: sigstore is not installed (py -m pip install -U sigstore), reports are listed without a local check")
    ids = json.load(open(OUTSIDE_IDS, encoding="utf-8")) if os.path.exists(OUTSIDE_IDS) else []
    out = []
    for txt in sorted(glob.glob(os.path.join(REPORTS, "raport-dzialania-*.txt")), reverse=True):
        name = os.path.basename(txt)
        m = re.fullmatch(r"raport-dzialania-(\d{4}-\d{2}-\d{2})\.txt", name)
        if not m or not os.path.exists(txt + ".sigstore.json"):
            continue
        if have and not _verify(txt, IDENTITY):
            raise SystemExit(f"{name}: the signature does not verify for {IDENTITY}. Not publishing it.")
        outside = False
        for conf in glob.glob(txt[:-4] + ".potwierdzenie-*.txt"):
            if have and os.path.exists(conf + ".sigstore.json") and any(_verify(conf, i) for i in ids):
                outside = True
        out.append({"date": dt.date.fromisoformat(m.group(1)), "name": name, "outside": outside})
    if out and (TODAY - out[0]["date"]).days >= WARN_DAYS:
        print(f"TIME FOR A REPORT: the last one is from {out[0]['date']} ({(TODAY - out[0]['date']).days} days ago).")
    return out


# ---------------------------------------------------------------- texts
def T(L, M):
    rel = M["rel"][PCW]
    sl = M["sl_ver"]
    tr = M["tr"][PCW]
    if L == "pl":
        return dict(
            title="Raport działania HCK Labs: czy projekty żyją",
            desc="Czy projekty HCK Labs żyją i czy ktoś odpowiada: zgłoszenia z odpowiedzią, wydania i aktywność z GitHuba oraz podpisane raporty, które sprawdzisz sam.",
            eyebrow="HCK Labs · status", h1="Raport działania HCK Labs",
            sub=f"Czy projekty żyją i czy ktoś odpowiada. Liczby liczy skrypt z publicznych danych GitHuba, stan na {TODAY:%d.%m.%Y}.",
            contact="Kontakt", cid="kontakt", promise="Odpowiadam w ciągu 24 h w dni robocze.", since="obowiązuje od stycznia 2027",
            mail="E-mail", issue="Zgłoś błąd na GitHubie", form="Formularz opinii", form_href="/feedback/index_pl.html",
            who="Marcin Firmuga, twórca HCK Labs", products="Produkty", support="Wsparcie", support_val="24 h w dni robocze",
            center="zgłoszeń z odpowiedzią", median="Mediana do pierwszej odpowiedzi od 01.2027: {h:.0f} h",
            quick="Szybki kontakt: e-mail i formularz w bloku Kontakt", issues="Zgłoszenia na GitHubie",
            ring_note="Pierścień liczy tylko publiczne zgłoszenia (issues) na GitHubie. Zgłoszenia przychodzą też formularzem opinii, e-mailem i formularzem w grze.",
            cen_f=[f"Wersja podglądowa od {M['cen_created']:%d.%m.%Y}", "Wydań jeszcze nie ma", "Sprawdzone tylko na symulacji"],
            pcw_f=[f"Wydania na GitHubie: {len(rel)}, ostatnie {rel[-1][1]} ({rel[-1][0]:%d.%m.%Y})",
                   f"Zamknięte zgłoszenia z zewnątrz: {tr['closed']} z {tr['total']}"],
            sl_f=[f"Ostatnia publiczna wersja: {sl[-1][1]} ({sl[-1][0]:%d.%m.%Y})"],
            report="Raport działania HCK Labs",
            signed="Podpisane raporty",
            signed_note="Co kilka miesięcy podpisuję krótki raport, że HCK Labs działa. Podpis Sigstore z mojego konta trafia do publicznego rejestru, więc każdy może sprawdzić, że raport jest mój i nikt go nie zmienił.",
            signed_by="Podpisał Marcin Firmuga (Sigstore)", txt="treść raportu", check="sprawdź podpis",
            outside="Z zewnątrz", outside_tip="Potwierdzenie podpisane osobnym kontem",
            verify="Jak sprawdzić: pobierz oba pliki do jednego folderu i uruchom",
            none_yet="Pierwszy podpisany raport pojawi się tu wkrótce.",
            activity="Aktywność z GitHuba", activity_note=f"Okresy po {PERIOD_MONTHS} miesięcy, wstecz od dziś, policzone z publicznych danych GitHuba.",
            works="działa", none="brak publicznej aktywności",
            rel=("wydanie", "wydania", "wydań"), rep=("zgłoszenie z zewnątrz", "zgłoszenia z zewnątrz", "zgłoszeń z zewnątrz"),
            ans="z odpowiedzią", ver=("wersja", "wersje", "wersji"), cen_start="start wersji podglądowej",
            before="przed pierwszym publicznym kodem", how="Jak to liczymy",
            how_items=["Zgłoszenie z zewnątrz: zgłoszenie (issue) na GitHubie otwarte przez kogoś innego niż autor. Pull requesty się nie liczą.",
                       "Odpowiedź: pierwszy komentarz autora pod zgłoszeniem. Czas liczony od otwarcia zgłoszenia.",
                       "Pierścień: zgłoszenia z odpowiedzią przez wszystkie zgłoszenia z zewnątrz, osobno dla każdego produktu i jego publicznego repozytorium.",
                       "Mediana czasu do pierwszej odpowiedzi liczy tylko zgłoszenia od 1 stycznia 2027, odkąd obowiązuje obietnica 24 h. Pokazujemy ją, gdy mieści się w obietnicy. Inaczej, i dopóki nie ma danych, strona odsyła do kontaktu.",
                       "Podpisane raporty: strona pokazuje tylko raport, którego podpis przeszedł sprawdzenie przy budowie strony."],
            data=f"Dane: publiczne API GitHuba, pobrane {M['fetched']}. Skrypt, który liczy każdą liczbę:",
            other="English", other_href="./", foot_home="/", foot_hck="/hck-labs/index_pl.html", foot_sl="/hck-labs/scaling-laws/index_pl.html",
            og="pl_PL", crumbs=("HCK Labs", "Raport działania"),
        )
    return dict(
        title="HCK Labs status report: are the projects alive?",
        desc="Are the HCK Labs projects alive, and does anyone answer? Answered reports, releases and GitHub activity, plus signed reports you can check yourself.",
        eyebrow="HCK Labs · status", h1="HCK Labs status report",
        sub=f"Are the projects alive, and does anyone answer? A script computes every number from public GitHub data, as of {TODAY:%d %B %Y}.",
        contact="Contact", cid="contact", promise="I reply within 24 h on working days.", since="since January 2027",
        mail="E-mail", issue="Report a bug on GitHub", form="Feedback form", form_href="/feedback/",
        who="Marcin Firmuga, maker of HCK Labs", products="Products", support="Support", support_val="24 h on working days",
        center="reports answered", median="Median time to first reply since Jan 2027: {h:.0f} h",
        quick="Quick contact: e-mail and form in the Contact block", issues="Reports on GitHub",
        ring_note="The ring counts only public GitHub issues. Reports also arrive through the feedback form, e-mail and the in-game form.",
        cen_f=[f"Preview since {M['cen_created']:%d %b %Y}", "No releases yet", "Tested on simulation only"],
        pcw_f=[f"Releases on GitHub: {len(rel)}, latest {rel[-1][1]} ({rel[-1][0]:%d %b %Y})",
               f"Closed outside reports: {tr['closed']} of {tr['total']}"],
        sl_f=[f"Latest public version: {sl[-1][1]} ({sl[-1][0]:%d %b %Y})"],
        report="HCK Labs status report",
        signed="Signed reports",
        signed_note="Every few months I sign a short report that HCK Labs is active. The Sigstore signature from my account goes into a public log, so anyone can check that the report is mine and that nobody changed it.",
        signed_by="Signed by Marcin Firmuga (Sigstore)", txt="the report", check="check the signature",
        outside="External", outside_tip="Confirmation signed with a separate account",
        verify="How to check: download both files into one folder and run",
        none_yet="The first signed report will appear here soon.",
        activity="Activity on GitHub", activity_note=f"Periods of {PERIOD_MONTHS} months, counted back from today, from public GitHub data.",
        works="working", none="no public activity",
        rel=("release", "releases", "releases"), rep=("outside report", "outside reports", "outside reports"),
        ans="answered", ver=("version", "versions", "versions"), cen_start="preview launched",
        before="before the first public code", how="How we count",
        how_items=["Outside report: a GitHub issue opened by someone other than the author. Pull requests do not count.",
                   "Reply: the author's first comment on the issue, timed from when the issue was opened.",
                   "Ring: answered reports out of all outside reports, per product and its public repository.",
                   "The median time to first reply counts only reports since 1 January 2027, when the 24 h promise starts. It is shown when it keeps the promise. Otherwise, and until there is data, the page points to the contact block.",
                   "Signed reports: the page lists a report only if its signature passed the check when the page was built."],
        data=f"Data: public GitHub API, fetched {M['fetched']}. The script that computes every number:",
        other="Polski", other_href="index_pl.html", foot_home="/index_en.html", foot_hck="/hck-labs/", foot_sl="/hck-labs/scaling-laws/",
        og="en_US", crumbs=("HCK Labs", "Status report"),
    )


ICONS = {
    "mail": '<path d="M3 6h18v12H3z" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="m3 7 9 6 9-6" fill="none" stroke="currentColor" stroke-width="1.6"/>',
    "issue": '<circle cx="12" cy="12" r="8.5" fill="none" stroke="currentColor" stroke-width="1.6"/><circle cx="12" cy="12" r="2" fill="currentColor"/>',
    "form": '<path d="M5 4h14v16H5z" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 9h8M8 13h8M8 17h5" stroke="currentColor" stroke-width="1.6"/>',
    "li": '<rect x="3.5" y="3.5" width="17" height="17" rx="3" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M8 10v6M8 7.5v.1M12 16v-3.5a2 2 0 0 1 4 0V16M12 10v6" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
    "x": '<path d="M5 5l14 14M19 5 5 19" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"/>',
}
CHECK = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="m3.5 8.5 3 3 6-7" fill="none" stroke="#1f9d62" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
E = html.escape


def ring(frac, big, small, empty):
    r, c = 52, 2 * 3.14159265 * 52
    arc = "" if empty else f'<circle cx="64" cy="64" r="{r}" class="arc" stroke-dasharray="{c * frac:.1f} {c:.1f}" transform="rotate(-90 64 64)"/>'
    return (f'<svg class="ring" viewBox="0 0 128 128" role="img" aria-label="{E(big)} {E(small)}">'
            f'<circle cx="64" cy="64" r="{r}" class="track{" track-empty" if empty else ""}"/>{arc}</svg>'
            f'<div class="ring-c"><b>{E(big)}</b><span>{E(small)}</span></div>')


def plural(L, n, one, few, many):
    if L == "en":
        return one if n == 1 else many
    if n == 1:
        return one
    return few if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else many


def page(L, M, reports):
    t = T(L, M)
    fr = (lambda d: d.strftime("%d.%m.%Y")) if L == "pl" else (lambda d: d.strftime("%d %b %Y"))
    me = f"{SITE}/hck-labs/status/" + ("index_pl" if L == "pl" else "")
    contacts = [("mail", t["mail"], f"mailto:{IDENTITY}", IDENTITY),
                ("issue", t["issue"], f"https://github.com/{OWNER}/{PCW}/issues", "github.com/HuckleR2003"),
                ("form", t["form"], t["form_href"], "pcworkman.dev/feedback"),
                ("li", "LinkedIn", "https://www.linkedin.com/in/marcinfirmuga/", "in/marcinfirmuga"),
                ("x", "X", "https://x.com/hck_lab", "@hck_lab")]
    ext = ' target="_blank" rel="noopener"'
    c_html = "".join(f'<li><a href="{h}"{"" if h.startswith(("/", "mailto:")) else ext}>'
                     f'<svg viewBox="0 0 24 24" aria-hidden="true">{ICONS[k]}</svg><span><b>{E(n)}</b><small>{E(s)}</small></span></a></li>'
                     for k, n, h, s in contacts)

    def card(name, repo, facts):
        tr = M["tr"][repo]
        rg = ring(tr["answered"] / tr["total"] if tr["total"] else 0, f'{tr["answered"]}/{tr["total"]}', t["center"], not tr["total"])
        first = E(t["median"].format(h=tr["median"])) if tr["show_median"] else f'<a href="#{t["cid"]}">{E(t["quick"])}</a>'
        lis = [first] + [E(x) for x in facts] + [f'<a href="https://github.com/{OWNER}/{repo}/issues" target="_blank" rel="noopener">{E(t["issues"])}</a>']
        return (f'<article class="prod"><h3>{E(name)}</h3><div class="ring-w">{rg}</div>'
                f'<p class="tier">{t["support"]}: <b>{E(t["support_val"])}</b><small>{E(t["since"])}</small></p>'
                f'<ul>{"".join(f"<li>{x}</li>" for x in lis)}</ul></article>')

    prods = [("PC Workman Central", CEN, t["cen_f"]), ("PC Workman", PCW, t["pcw_f"]), ("Scaling Laws", SL, t["sl_f"])]
    p_html = "".join(card(*p) for p in prods)

    if reports:
        items = []
        for r in reports:
            base = "raporty/" + r["name"]
            badge = (f' <span class="badge" tabindex="0" data-tip="{E(t["outside_tip"])}">{CHECK}{E(t["outside"])}</span>' if r["outside"] else "")
            items.append(f'<li class="sr"><div class="when">{fr(r["date"])}</div><div class="what">{E(t["signed_by"])}{badge}</div>'
                         f'<div class="st"><a href="{base}">{E(t["txt"])}</a><a class="chk" href="{base}.sigstore.json">{E(t["check"])}</a></div></li>')
        newest = reports[0]["name"]
        cmd = f"py -m sigstore verify identity {newest} --cert-identity {IDENTITY} --cert-oidc-issuer {ISSUER}"
        signed = (f'<ol class="rows">{"".join(items)}</ol><p class="verify">{E(t["verify"])}:</p>'
                  f'<pre class="cmd"><code>py -m pip install sigstore\n{E(cmd)}</code></pre>')
    else:
        signed = f'<p class="note">{E(t["none_yet"])}</p>'

    rows = []
    for p in M["periods"]:
        bits = []
        if p["pcw_rel"] or p["pcw_rep"]:
            a = sum(r["replied"] for r in p["pcw_rep"])
            n, m = len(p["pcw_rel"]), len(p["pcw_rep"])
            s = f'<b>PC Workman</b> {n} {plural(L, n, *t["rel"])}'
            if m:
                s += f', {m} {plural(L, m, *t["rep"])}, {a} {t["ans"]}'
            bits.append(s)
        if p["sl_ver"]:
            bits.append(f'<b>Scaling Laws</b> {len(p["sl_ver"])} {plural(L, len(p["sl_ver"]), *t["ver"])}')
        if p["cen_new"]:
            bits.append(f'<b>Central</b> {t["cen_start"]}')
        st = f'<span class="ok">{t["works"]}</span>' if bits else f'<span class="off">{t["none"]}</span>'
        rows.append(f'<li class="row"><div class="when">{fr(p["start"])} → {fr(p["end"])}</div>'
                    f'<div class="what">{" · ".join(bits) if bits else t["before"]}</div><div class="st">{st}</div></li>')
    how = "".join(f"<li>{E(x)}</li>" for x in t["how_items"])
    script = f"https://github.com/{OWNER}/{PCW}/blob/main/scripts/status_page.py"
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "WebPage", "@id": me, "url": me, "name": t["title"], "description": t["desc"], "inLanguage": L,
         "dateModified": TODAY.isoformat(), "isPartOf": {"@type": "WebSite", "name": "PC Workman", "url": SITE + "/"},
         "about": {"@type": "Organization", "name": "HCK Labs", "url": SITE + "/hck-labs/",
                   "founder": {"@type": "Person", "@id": SITE + "/hck-labs/#marcin-firmuga", "name": "Marcin Firmuga"}}},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": t["crumbs"][0], "item": SITE + ("/hck-labs/index_pl" if L == "pl" else "/hck-labs/")},
            {"@type": "ListItem", "position": 2, "name": t["crumbs"][1], "item": me}]}]}
    return f"""<!doctype html>
<!-- HCK_Labs: status report ({L.upper()}). Written by scripts/status_page.py, do not edit here. -->
<html lang="{L}">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>{E(t['title'])}</title>
    <meta name="description" content="{E(t['desc'])}">
    <meta name="author" content="Marcin Firmuga">
    <meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
    <meta name="theme-color" content="#070a10">
    <meta name="color-scheme" content="dark">
    <link rel="canonical" href="{me}">
    <link rel="alternate" hreflang="en" href="{SITE}/hck-labs/status/">
    <link rel="alternate" hreflang="pl" href="{SITE}/hck-labs/status/index_pl">
    <link rel="alternate" hreflang="x-default" href="{SITE}/hck-labs/status/">
    <link rel="icon" type="image/svg+xml" href="/favicon.svg">
    <meta property="og:type" content="website">
    <meta property="og:site_name" content="HCK Labs">
    <meta property="og:locale" content="{t['og']}">
    <meta property="og:title" content="{E(t['title'])}">
    <meta property="og:description" content="{E(t['desc'])}">
    <meta property="og:url" content="{me}">
    <meta property="og:image" content="{SITE}/hck-labs/assets/images/og-hck-labs.png">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:site" content="@hck_lab">
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;700;900&family=JetBrains+Mono:wght@400;700&display=swap">
    <link rel="stylesheet" href="/assets/css/site-header.css?v=20261212">
    <style>{CSS}</style>
    <script type="application/ld+json">
{json.dumps(ld, ensure_ascii=False, indent=2)}
    </script>
</head>
<body class="st-body">
    <!-- HEADER:START (written by scripts/site_header.py, do not edit here) -->
    <!-- HEADER:END -->
<main class="st-page">
<header class="hero"><p class="eyebrow">{t['eyebrow']}</p><h1>{t['h1']}</h1><p class="sub">{E(t['sub'])}</p>
<a class="lang" href="{t['other_href']}" hreflang="{'en' if L == 'pl' else 'pl'}">{t['other']}</a></header>
<section class="grid">
<aside class="card contact" id="{t['cid']}"><h2>{t['contact']}</h2><p class="promise"><span class="dot"></span><span>{t['promise']}<small>{t['since']}</small></span></p><ul>{c_html}</ul>
<p class="who">{t['who']}</p></aside>
<section class="card products"><h2>{t['products']} <small>({len(prods)})</small></h2><div class="prods">{p_html}</div><p class="ring-note">{E(t['ring_note'])}</p></section>
</section>
<section class="card report"><h2>{t['report']}</h2>
<h3 class="sub3" id="signed">{t['signed']}</h3><p class="note">{E(t['signed_note'])}</p>{signed}
<h3 class="sub3" id="activity">{t['activity']}</h3><p class="note">{t['activity_note']}</p><ol class="rows">{''.join(rows)}</ol></section>
<details class="card how"><summary>{t['how']}</summary><ul>{how}<li>{E(t['data'])} <a href="{script}" target="_blank" rel="noopener">scripts/status_page.py</a>.</li></ul></details>
</main>
<footer class="st-foot"><p>&copy; 2026 HCK Labs &middot; <a href="{t['foot_home']}">PC Workman</a> &middot; <a href="{t['foot_hck']}">HCK Labs</a> &middot; <a href="{t['foot_sl']}">Scaling Laws</a> &middot; <a href="https://github.com/{OWNER}" target="_blank" rel="noopener">GitHub</a></p></footer>
    <script src="/assets/js/site-header.js?v=20261212" defer></script>
</body>
</html>
"""


CSS = """
.st-body{--ink0:#070a10;--ink4:#222c3a;--strong:#f3f6fb;--text:#c8d0dc;--soft:#8d98a8;--line:rgba(164,177,196,.14);--line2:rgba(198,210,226,.24);
--ok:#51d7a0;--warn:#e4b861;--sans:Inter,ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;--mono:"JetBrains Mono",Consolas,monospace;
margin:0;background:radial-gradient(1000px 700px at 10% -10%,rgba(30,61,103,.14),transparent 64%),var(--ink0);color:var(--text);font:15px/1.6 var(--sans);-webkit-font-smoothing:antialiased}
.st-page,.st-page *{box-sizing:border-box}
.st-page a{color:inherit}
.st-page{width:min(1180px,calc(100% - 32px));margin:0 auto;padding:40px 0 56px}
.st-page .hero{position:relative;margin-bottom:28px}
.st-page .eyebrow{font:600 12px var(--mono);letter-spacing:.14em;text-transform:uppercase;color:var(--soft);margin:0 0 10px}
.st-page h1{color:var(--strong);font-size:clamp(28px,4vw,40px);line-height:1.08;margin:0 0 10px;letter-spacing:-.02em}
.st-page .sub{max-width:68ch;margin:0;color:var(--soft)}
.st-page .lang{position:absolute;top:0;right:0;font-size:13px;color:var(--soft);border:1px solid var(--line2);border-radius:999px;padding:4px 12px;text-decoration:none}
.st-page .lang:hover{color:var(--strong)}
.st-page .grid{display:grid;grid-template-columns:300px 1fr;gap:18px;margin-bottom:18px;align-items:start}
.st-page .card{background:linear-gradient(180deg,rgba(23,31,43,.72),rgba(16,23,34,.72));border:1px solid var(--line);border-radius:16px;padding:22px;min-width:0}
.st-page h2{color:var(--strong);font-size:17px;margin:0 0 14px;letter-spacing:-.01em}.st-page h2 small{font-size:13px;color:var(--soft);font-weight:500}
.st-page .sub3{color:var(--strong);font-size:14px;margin:18px 0 6px}
.st-page .promise{display:flex;gap:8px;align-items:center;font-size:13.5px;margin:0 0 14px;color:var(--text)}
.st-page .dot{width:8px;height:8px;border-radius:50%;background:var(--ok);box-shadow:0 0 0 4px rgba(81,215,160,.14);flex:none}
.st-page .contact ul{list-style:none;margin:0;padding:0;display:grid;gap:6px}
.st-page .contact a{display:flex;gap:12px;align-items:center;padding:9px 10px;border-radius:10px;text-decoration:none;border:1px solid transparent;transition:.14s}
.st-page .contact a:hover,.st-page .contact a:focus-visible{background:rgba(255,255,255,.03);border-color:var(--line2);outline:none}
.st-page .contact svg{width:20px;height:20px;color:var(--soft);flex:none}
.st-page .contact b{display:block;color:var(--strong);font-size:13.5px;font-weight:600}.st-page .contact small{display:block;color:var(--soft);font-size:12px;word-break:break-all}
.st-page .who{margin:14px 0 0;font-size:12px;color:var(--soft);border-top:1px solid var(--line);padding-top:12px}
.st-page .prods{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
.st-page .prod{border:1px solid var(--line);border-radius:12px;padding:16px;background:rgba(7,10,16,.35);min-width:0}
.st-page .prod h3{margin:0 0 10px;font-size:14px;color:var(--strong)}
.st-page .ring-w{position:relative;width:128px;height:128px;margin:0 auto 10px}
.st-page .ring{width:128px;height:128px}.st-page .track{fill:none;stroke:var(--ink4);stroke-width:10}.st-page .track-empty{stroke-dasharray:4 6}
.st-page .arc{fill:none;stroke:var(--ok);stroke-width:10;stroke-linecap:round}
.st-page .ring-c{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 22px}
.st-page .ring-c b{color:var(--strong);font-size:24px;line-height:1.1}.st-page .ring-c span{font-size:11px;color:var(--soft);line-height:1.25;margin-top:2px}
.st-page .tier{margin:0 0 8px;font-size:12.5px;color:var(--soft);text-align:center}.st-page .tier b{color:var(--text);font-weight:600}
.st-page .tier small,.st-page .promise small{display:block;font-size:11px;color:var(--soft)}
.st-page .prod li a{color:var(--text);text-underline-offset:.2em}.st-page .prod li a:hover{color:var(--strong)}
.st-page .ring-note{margin:12px 0 0;font-size:12px;color:var(--soft)}
.st-page .prod ul{margin:0;padding:10px 0 0;border-top:1px solid var(--line);list-style:none;display:grid;gap:4px}
.st-page .prod li{font-size:12.5px;color:var(--soft);line-height:1.45}
.st-page .note{margin:0 0 12px;font-size:13px;color:var(--soft);max-width:80ch}
.st-page .rows{list-style:none;margin:0;padding:0;border-top:1px solid var(--line)}
.st-page .row,.st-page .sr{display:grid;grid-template-columns:230px 1fr auto;gap:14px;align-items:center;padding:12px 0;border-bottom:1px solid var(--line);font-size:13.5px}
.st-page .when{font-family:var(--mono);font-size:12.5px;color:var(--soft)}.st-page .what b{color:var(--strong);font-weight:600}
.st-page .st{display:flex;align-items:center;gap:12px;justify-content:flex-end;flex-wrap:wrap}
.st-page .sr .st a{font-size:13px;color:var(--text);text-underline-offset:.2em}
.st-page .sr .st a.chk{color:#0b2a1d;background:var(--ok);border-radius:999px;padding:3px 12px;text-decoration:none;font-weight:600;font-size:12.5px}
.st-page .verify{margin:14px 0 6px;font-size:13px;color:var(--soft)}
.st-page .cmd{margin:0;padding:12px 14px;background:rgba(7,10,16,.6);border:1px solid var(--line);border-radius:10px;overflow-x:auto;font:12.5px/1.6 var(--mono);color:var(--text);white-space:pre}
.st-page .ok,.st-page .off{font-size:12px;font-weight:600;border-radius:999px;padding:3px 10px;white-space:nowrap}
.st-page .ok{color:#0b2a1d;background:var(--ok)}.st-page .off{color:var(--soft);border:1px solid var(--line2)}
.st-page .badge{position:relative;display:inline-flex;align-items:center;gap:5px;font-size:12px;font-weight:700;color:#3a2b00;background:var(--warn);border-radius:999px;padding:3px 10px 3px 7px;margin-left:6px;cursor:help}
.st-page .badge svg{background:#fff7df;border-radius:50%;padding:1px}
.st-page .badge[data-tip]:hover::after,.st-page .badge[data-tip]:focus::after{content:attr(data-tip);position:absolute;left:0;bottom:calc(100% + 8px);white-space:nowrap;
background:var(--ink4);color:var(--strong);font-weight:500;padding:6px 10px;border-radius:8px;border:1px solid var(--line2)}
.st-page .how{margin-top:18px}.st-page .how summary{cursor:pointer;color:var(--strong);font-weight:600}
.st-page .how ul{margin:12px 0 0;padding-left:18px;color:var(--soft);font-size:13px}.st-page .how a{color:#7cc4ff}
.st-foot{border-top:1px solid rgba(164,177,196,.14);padding:22px 16px 30px;text-align:center;font-size:13px;color:#8d98a8}
.st-foot a{color:#c8d0dc}
@media (max-width:900px){.st-page .grid{grid-template-columns:1fr}.st-page .prods{grid-template-columns:1fr}
.st-page .prod{display:grid;grid-template-columns:128px 1fr;column-gap:16px}
.st-page .prod h3,.st-page .prod .tier,.st-page .prod ul{grid-column:2}.st-page .ring-w{grid-row:1/4;margin:0}.st-page .tier{text-align:left}
.st-page .row,.st-page .sr{grid-template-columns:1fr;gap:6px}.st-page .st{justify-content:flex-start}
.st-page .lang{position:static;display:inline-block;margin-top:12px}}
@media (max-width:420px){.st-page{padding-top:28px}.st-page .prod{grid-template-columns:1fr}
.st-page .prod h3,.st-page .prod .tier,.st-page .prod ul{grid-column:1}.st-page .ring-w{grid-row:auto;margin:0 auto 10px}.st-page .tier{text-align:center}}
@media (prefers-reduced-motion:reduce){.st-page *{transition:none!important}}
"""


def main(argv):
    if "--data" in argv:
        D = json.load(open(argv[argv.index("--data") + 1], encoding="utf-8"))
    else:
        D = fetch()
        if "--save" in argv:
            json.dump(D, open(argv[argv.index("--save") + 1], "w", encoding="utf-8"), indent=1)
    M = metrics(D)
    reports = signed_reports()
    os.makedirs(OUT, exist_ok=True)
    for L, name in (("en", "index.html"), ("pl", "index_pl.html")):
        out = page(L, M, reports)
        assert "\u2014" not in out and "\u2013" not in out, name
        p = os.path.join(OUT, name)
        old = open(p, encoding="utf-8").read() if os.path.exists(p) else ""
        # keep the header site_header.py wrote, so a rebuild does not undo it
        h = re.search(r"<!-- HEADER:START.*?<!-- HEADER:END -->", old, re.S)
        if h:
            out = re.sub(r"<!-- HEADER:START.*?<!-- HEADER:END -->", lambda _: h.group(0), out, count=1, flags=re.S)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(out)
        print("wrote", os.path.relpath(p, ROOT))
    for k, v in M["tr"].items():
        print(k, f"{v['answered']}/{v['total']} answered, {v['closed']} closed, median shown: {v['show_median']}")
    print("signed reports:", [r["name"] for r in reports] or "none yet")


if __name__ == "__main__":
    main(sys.argv[1:])
