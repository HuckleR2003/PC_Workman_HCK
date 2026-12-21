"""ui.pages.health_report - the health report (2026-11-20).

My PC's "Health report" button led to the Health tab. This is a report to
read or keep: the score and its parts (core/health_score), what changed
since the last snapshot, the three things most worth doing, and every
finding in the words hck_GPT uses.

2026-11-28 (Marcin's list for the next version):
  - "Save in PC Workman" keeps a snapshot inside the program; the HTML file
    is a second button for those who want a file to send. The comparison
    used to work only through the HTML file on the Desktop.
  - automatic snapshots: every 1/2/3/5/7/14/30 days, on the first start of a
    month, or every N days typed in (core/health_snapshots runs them), plus
    one right after Windows or the graphics driver changes;
  - "since the last report" is half as wide, and the free room shows the
    factors that moved the score as bars (core.health_score factors), the
    same ones the Health centre lists.

build_report(data, previous, lang) is plain Python; the page and the HTML
are drawn from it.
"""
from __future__ import annotations

import html
import os
import threading
import time
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR

BG = "#0a0e14"
PANEL = "#0f141c"
PANEL2 = "#131a24"
LINE = "#1f2937"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"
GREEN = "#34d399"
AMBER = "#fbbf24"
RED = "#f87171"
CHIP = "#1a2230"
CHIP_ON = "#065f46"

_TX = {
    "title": {"pl": "Raport zdrowia", "en": "Health report"},
    "sub": {"pl": "Wszystko, co PC Workman wie o stanie tego komputera, na jednej stronie. Zapisz migawkę, żeby później zobaczyć zmiany.",
            "en": "Everything PC Workman knows about this PC's health, on one page. Keep a snapshot to see the changes later."},
    "forum": {"pl": "Raport na forum", "en": "Report for a forum"},
    "save": {"pl": "Zapisz w PC Workmanie", "en": "Save in PC Workman"},
    "html": {"pl": "Eksportuj HTML", "en": "Export HTML"},
    "center": {"pl": "Centrum zdrowia", "en": "Health centre"},
    "checking": {"pl": "Zbieram dane: dziennik Windows, dyski, historia…", "en": "Gathering: the Windows log, drives, history…"},
    "score": {"pl": "WYNIK ZDROWIA", "en": "HEALTH SCORE"},
    "of100": {"pl": "na 100", "en": "out of 100"},
    "v_good": {"pl": "dobrze", "en": "good"},
    "v_fair": {"pl": "do poprawy", "en": "room to improve"},
    "v_poor": {"pl": "wymaga uwagi", "en": "needs attention"},
    "v_good_hint": {"pl": "Nic pilnego. Migawka raz w miesiącu wystarczy.",
                    "en": "Nothing urgent. A snapshot a month is enough."},
    "v_fair_hint": {"pl": "Najwięcej da pierwsza rzecz z listy „Co zrobić najpierw”.",
                    "en": "The first item under “What to do first” helps the most."},
    "v_poor_hint": {"pl": "Zacznij od listy „Co zrobić najpierw”, po kolei.",
                    "en": "Start with “What to do first”, in order."},
    "changes": {"pl": "OD OSTATNIEJ MIGAWKI", "en": "SINCE THE LAST SNAPSHOT"},
    "factors": {"pl": "CO WPŁYWA NA WYNIK", "en": "WHAT MOVES THE SCORE"},
    "first": {"pl": "Pierwsza migawka: zapisz ją, a następna pokaże zmiany.",
              "en": "The first snapshot: save it and the next one shows the changes."},
    "same": {"pl": "Bez zmian od {d}.", "en": "No change since {d}."},
    "moved": {"pl": "{p}: {a} → {b}", "en": "{p}: {a} → {b}"},
    "total_moved": {"pl": "Wynik: {a} → {b} ({d})", "en": "Score: {a} → {b} ({d})"},
    "by_ignoring": {"pl": "Część tej zmiany to zignorowane zdarzenie, nie naprawa.",
                    "en": "Part of that change is an ignored event, not a repair."},
    "trend": {"pl": "Trend 30 dni: {a} → {b}", "en": "30-day trend: {a} → {b}"},
    "reason": {"manual": {"pl": "migawka", "en": "snapshot"},
               "html": {"pl": "raport HTML", "en": "HTML report"},
               "auto": {"pl": "migawka automatyczna", "en": "automatic snapshot"},
               "change": {"pl": "po aktualizacji", "en": "after an update"}},
    "todo": {"pl": "CO ZROBIĆ NAJPIERW", "en": "WHAT TO DO FIRST"},
    "guide": {"pl": "Poradnik →", "en": "Guide →"},
    "nothing": {"pl": "Nic pilnego: komputer jest w dobrym stanie.", "en": "Nothing urgent: the PC is in good shape."},
    "all": {"pl": "WSZYSTKIE WNIOSKI", "en": "ALL FINDINGS"},
    "saved": {"pl": "✓ Zapisano migawkę ({t}). Następny raport pokaże zmiany względem niej.",
              "en": "✓ Snapshot kept ({t}). The next report shows the changes against it."},
    "saved_html": {"pl": "✓ Zapisano: {p}", "en": "✓ Saved: {p}"},
    "auto": {"pl": "Automatyczne migawki:", "en": "Automatic snapshots:"},
    "off": {"pl": "wył.", "en": "off"},
    "days_unit": {"pl": "dni", "en": "days"},
    "monthly": {"pl": "1. dnia miesiąca", "en": "1st of the month"},
    "custom": {"pl": "własne:", "en": "custom:"},
    "auto_note": {"pl": "Migawka powstaje też sama po aktualizacji Windows albo sterownika grafiki.",
                  "en": "A snapshot is also kept by itself after a Windows or graphics driver update."},
    "html_title": {"pl": "PC Workman · Raport zdrowia", "en": "PC Workman · Health report"},
    "made": {"pl": "Utworzono {d} przez PC Workman. Dane zbierane lokalnie na tym komputerze.",
             "en": "Made {d} by PC Workman. Data collected locally on this PC."},
}
_ACTION = {
    "stability": {"pl": "Sprawdź zasilanie i przegrzewanie: restarty bez czystego zamknięcia to zwykle zasilacz, temperatura albo sterownik.",
                  "en": "Check power and overheating: restarts without a clean shutdown are usually the PSU, heat or a driver."},
    "drives": {"pl": "Zrób kopię ważnych plików i zwolnij miejsce (Oczyszczanie).",
               "en": "Back up what matters and free some room (Cleanup)."},
    "temps": {"pl": "Wyczyść kurz z wentylatorów i sprawdź przepływ powietrza w obudowie.",
              "en": "Clean the dust off the fans and check the airflow in the case."},
    "memory": {"pl": "Zamknij w tle to, czego nie używasz, włącz XMP w BIOS-ie i rozważ dołożenie RAM-u (Upgrade Readiness podpowie, jaki pasuje).",
               "en": "Close what you do not use in the background, turn on XMP in the BIOS and consider more RAM (Upgrade Readiness says what fits)."},
    "drivers": {"pl": "Zaktualizuj sterownik karty graficznej (NVIDIA App / AMD Adrenalin).",
                "en": "Update the graphics driver (NVIDIA App / AMD Adrenalin)."},
    "startup": {"pl": "Wyłącz z autostartu to, czego nie potrzebujesz od razu po starcie.",
                "en": "Take out of startup what you do not need right after boot."},
    "software": {"pl": "Odinstaluj nieużywane programy; przy bardzo starym, zarośniętym systemie zapytaj hck_GPT, czy reinstalacja ma sens.",
                 "en": "Uninstall unused programs; on a very old, overgrown system ask hck_GPT whether a reinstall makes sense."},
}


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _tx(k, lang, **kw):
    s = _TX[k][lang]
    return s.format(**kw) if kw else s


def load_previous():
    """The newest snapshot (core/health_snapshots), or None."""
    try:
        from core.health_snapshots import latest
        return latest()
    except Exception:
        return None


def _scored_of(report) -> dict:
    return report.get("scored") or {"total": report.get("total"), "parts": [
        {"key": p["key"], "score": p["score"]} for p in report.get("parts") or []]}


def remember(report, reason: str = "manual") -> dict:
    """Keep this report's score as a snapshot."""
    try:
        from core.health_snapshots import save
        return save(_scored_of(report), reason, now=report.get("ts"))
    except Exception:
        return {}


def build_report(scored: dict, findings_text: list, previous, lang: str, now=None,
                 trend=None, found=None) -> dict:
    """scored: core.health_score.score(); findings_text: [(sev, text)];
    previous: load_previous() or None; trend: health_snapshots.trend();
    found: the findings themselves, in the order of findings_text."""
    from ui.components.health_center import part_text, factor_text
    now = now or time.time()
    parts = []
    for p in scored.get("parts") or []:
        name, why = part_text(p, lang)
        parts.append({"key": p["key"], "name": name, "why": why, "score": p["score"], "left": p["why"] == "ignored"})
    changes = []
    if previous:
        d = time.strftime("%d.%m.%Y", time.localtime(previous["ts"]))
        rs = _TX["reason"].get(previous.get("reason") or "html", _TX["reason"]["html"])[lang]
        if previous.get("total") is not None and scored.get("total") is not None \
                and previous["total"] != scored["total"]:
            changes.append(_tx("total_moved", lang, a=previous["total"], b=scored["total"],
                               d=f"{rs}, {d}"))
            if len(scored.get("ignored") or []) > (previous.get("ignored") or 0):
                changes.append(_tx("by_ignoring", lang))
        for p in parts:
            old = (previous.get("parts") or {}).get(p["key"])
            if old is not None and old != p["score"]:
                changes.append(_tx("moved", lang, p=p["name"], a=old, b=p["score"]))
        if not changes:
            changes.append(_tx("same", lang, d=d))
    else:
        changes.append(_tx("first", lang))
    if trend and trend.get("delta") is not None and len(trend.get("points") or []) >= 3:
        changes.append(_tx("trend", lang, a=trend["first"], b=trend["last"]))
    todo = [{"name": p["name"], "do": _ACTION[p["key"]][lang], "score": p["score"], "key": p["key"]}
            for p in sorted(parts, key=lambda x: x["score"]) if p["score"] < 100 and not p["left"]][:3]
    factors = []
    try:
        from core.health_score import worst_factors
        for fc in worst_factors(scored, 6):
            label, val = factor_text(fc, lang)
            factors.append({"label": label, "value": val, "fill": fc["fill"],
                            "state": fc["state"], "part": fc["part"]})
    except Exception:
        pass
    return {"ts": now, "total": scored.get("total"), "parts": parts, "changes": changes,
            "todo": todo, "findings": findings_text, "factors": factors, "scored": scored, "found": found or []}


def to_html(r: dict, lang: str) -> str:
    def esc(x):
        return html.escape(str(x))

    def col(s):
        return "#16a34a" if s >= 80 else "#d97706" if s >= 55 else "#dc2626"
    rows = "".join(
        f"<tr><td>{esc(p['name'])}</td><td>{esc(p['why'])}</td>"
        f"<td style='color:{col(p['score'])};font-weight:700'>{p['score']}</td></tr>" for p in r["parts"])
    todo = "".join(f"<li><b>{esc(t['name'])}</b>: {esc(t['do'])}</li>" for t in r["todo"]) \
        or f"<li>{esc(_tx('nothing', lang))}</li>"
    ch = "".join(f"<li>{esc(c)}</li>" for c in r["changes"])
    fc = "".join(f"<tr><td>{esc(f['label'])}</td><td>{esc(f['value'])}</td>"
                 f"<td style='color:{col(f['fill'] * 100)}'>{'●' if f['state'] != 'ok' else '✓'}</td></tr>"
                 for f in r.get("factors") or [])
    fi = "".join(f"<li>{'⚠ ' if s >= 1 else '✓ '}{esc(t)}</li>" for s, t in r["findings"])
    total = "--" if r["total"] is None else r["total"]
    from ui.components.finding_window import count_text
    n = sum(bool(f.get("ignored")) for f in r.get("found") or [])
    gone = f"<p>{esc(count_text(n, lang))}</p>" if n else ""
    date = time.strftime("%d.%m.%Y %H:%M", time.localtime(r["ts"]))
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(_tx('html_title', lang))}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:32px auto;padding:0 16px;color:#111827}}
h1{{margin:0 0 4px}}.score{{font-size:56px;font-weight:800;color:{col(r['total'] or 0)}}}
table{{border-collapse:collapse;width:100%}}td{{padding:6px 8px;border-bottom:1px solid #e5e7eb}}
h2{{font-size:13px;letter-spacing:.06em;color:#6b7280;margin-top:28px}}small{{color:#6b7280}}</style></head><body>
<h1>{esc(_tx('html_title', lang))}</h1><small>{esc(_tx('made', lang, d=date))}</small>
<h2>{esc(_tx('score', lang))}</h2><div class="score">{total}</div>{gone}<table>{rows}</table>
<h2>{esc(_tx('factors', lang))}</h2><table>{fc}</table>
<h2>{esc(_tx('todo', lang))}</h2><ol>{todo}</ol>
<h2>{esc(_tx('changes', lang))}</h2><ul>{ch}</ul>
<h2>{esc(_tx('all', lang))}</h2><ul>{fi}</ul></body></html>"""


def save_html(r: dict, lang: str) -> str:
    from utils.paths import APP_DIR
    folder = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.environ.get("PCW_APP_DIR") or not os.path.isdir(folder):
        folder = APP_DIR          # tests and probes never write to the Desktop
    name = time.strftime("PC_Workman_health_%Y-%m-%d_%H%M.html", time.localtime(r["ts"]))
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(to_html(r, lang))
    remember(r, "html")
    return path


class _Box:
    def __init__(self):
        self.data = None


def _work(box, lang):
    try:
        from core.health_score import collect, score
        from hck_gpt.responses.builder import response_builder
        data = collect()
        texts, found = [], []
        for f in data.get("findings") or []:
            try:
                texts.append((f["sev"], response_builder._finding_text(f, lang)))
                found.append(f)
            except Exception:
                pass
        try:
            from core.health_snapshots import trend
            tr = trend(30)
        except Exception:
            tr = None
        box.data = build_report(score(data), texts, load_previous(), lang, trend=tr, found=found)
    except Exception as e:
        print(f"[HealthReport] {e}")
        box.data = {"ts": time.time(), "total": None, "parts": [], "changes": [], "todo": [],
                    "findings": [], "factors": []}


def build_health_report(app, parent):
    lang = _lang()
    root = tk.Frame(parent, bg=BG)
    root.pack(fill="both", expand=True)
    box = _Box()
    status = {"lbl": None}

    def _say(text, color=GREEN):
        try:
            status["lbl"].config(text=text, fg=color)
        except Exception:
            pass

    def _save():
        if box.data is None or box.data.get("total") is None:
            return
        remember(box.data, "manual")
        _say(_tx("saved", lang, t=time.strftime("%d.%m %H:%M", time.localtime(box.data["ts"]))))

    def _html():
        if box.data is None:
            return
        try:
            path = save_html(box.data, lang)
            _say(_tx("saved_html", lang, p=path))
            try:
                os.startfile(path)
            except Exception:
                pass
        except Exception as e:
            _say(str(e), RED)

    def _center():
        try:
            app._yourpc_initial_tab = "health"
            app._handle_sidebar_navigation("my_pc")
        except Exception:
            pass

    from ui.components.hero_banner import hero_banner, nav_crumbs
    hero_banner(root, _tx("title", lang), _tx("sub", lang), stops=["#10b981", "#0ea5e9", "#6366f1"],
                height=112, crumbs=nav_crumbs(app, _tx("title", lang)),
                buttons=[(_tx("save", lang), _save, True), (_tx("html", lang), _html, False),
                         (_tx("center", lang), _center, False)])
    _schedule_row(root, lang)
    status["lbl"] = tk.Label(root, text="", font=(_BODY, 8, "bold"), bg=BG, fg=GREEN, anchor="w")
    status["lbl"].pack(fill="x", padx=16, pady=(2, 0))
    # the list of findings ran under the window's edge with no way to reach it
    # (2026-12-18): the report scrolls now
    from ui.components.slim_scroll import SlimScroll
    mid = tk.Frame(root, bg=BG)
    mid.pack(fill="both", expand=True, padx=(16, 4), pady=(4, 6))
    cv = tk.Canvas(mid, bg=BG, highlightthickness=0)
    bar = SlimScroll(mid, cv.yview, bg=BG)
    bar.pack(side="right", fill="y", padx=(2, 0))
    cv.pack(side="left", fill="both", expand=True)
    cv.configure(yscrollcommand=bar.set)
    body = tk.Frame(cv, bg=BG)
    item = cv.create_window(0, 0, window=body, anchor="nw")
    cv.bind("<Configure>", lambda e=None: cv.itemconfigure(item, width=max(1, cv.winfo_width())))
    body.bind("<Configure>", lambda e=None: cv.configure(scrollregion=(0, 0, 1, body.winfo_reqheight())))

    def _wheel(e=None):
        if e is not None and cv.winfo_exists() and cv.winfo_viewable() and body.winfo_reqheight() > cv.winfo_height():
            cv.yview_scroll(int(-e.delta / 120) * 2, "units")
    cv.bind_all("<MouseWheel>", _wheel)         # like the other pages: the last one built has the wheel
    root.report_canvas = cv
    wait = tk.Label(body, text=_tx("checking", lang), font=(_BODY, 9), bg=BG, fg=MUTED)
    wait.pack(anchor="w", pady=8)

    def _read():
        """Once now, and again when something was ignored or brought back."""
        box.data = None
        threading.Thread(target=_work, args=(box, lang), daemon=True, name="health-report").start()
        _poll()

    def _poll():
        try:
            if not root.winfo_exists():
                return
        except Exception:
            return
        if box.data is None:
            root.after(150, _poll)
            return
        for w in body.winfo_children():
            w.destroy()
        _draw(body, box.data, lang, app, _read)
    _read()
    root.report_box = box           # tests read the result
    return root


# ── automatic snapshots: one row of chips ────────────────────────────────────

def _schedule_row(root, lang):
    try:
        from core.health_snapshots import get_schedule, set_schedule, QUICK_DAYS
    except Exception:
        return None
    row = tk.Frame(root, bg=BG)
    row.pack(fill="x", padx=16, pady=(6, 0))
    tk.Label(row, text=_tx("auto", lang), font=(_BODY, 8, "bold"), bg=BG, fg=TEXT).pack(side="left")
    # on the second line: next to the chips it covered the last of them in a
    # narrow window (2026-12-18)
    under = tk.Frame(root, bg=BG)
    under.pack(fill="x", padx=16, pady=(3, 0))
    forum = tk.Label(under, text=_tx("forum", lang), font=(_BODY, 9, "bold"), bg=CHIP, fg="#93c5fd",
                     padx=10, pady=2, cursor="hand2")
    forum.pack(side="right")

    def _forum(e=None):
        from ui.components.forum_window import open_forum_report
        open_forum_report(root.winfo_toplevel())
    forum.bind("<Button-1>", _forum)
    chips = {}

    def _paint():
        s = get_schedule()
        on = "off" if s["mode"] == "off" else "monthly" if s["mode"] == "monthly" else \
            (s["days"] if s["days"] in QUICK_DAYS else "custom")
        for k, w in chips.items():
            w.config(bg=CHIP_ON if k == on else CHIP, fg=TEXT if k == on else MUTED)
        if s["mode"] == "days" and s["days"] not in QUICK_DAYS:
            custom.delete(0, "end")
            custom.insert(0, str(s["days"]))

    def _chip(key, text, cmd):
        w = tk.Label(row, text=text, font=(_BODY, 8, "bold"), bg=CHIP, fg=MUTED,
                     padx=7, pady=2, cursor="hand2")
        w.pack(side="left", padx=(5, 0))
        w.bind("<Button-1>", lambda e=None: (cmd(), _paint()))
        chips[key] = w

    _chip("off", _tx("off", lang), lambda: set_schedule("off"))
    for d in QUICK_DAYS:
        _chip(d, str(d), lambda d=d: set_schedule("days", d))
    tk.Label(row, text=_tx("days_unit", lang), font=(_BODY, 8), bg=BG, fg=MUTED).pack(side="left", padx=(4, 0))
    _chip("monthly", _tx("monthly", lang), lambda: set_schedule("monthly"))
    tk.Label(row, text=_tx("custom", lang), font=(_BODY, 8), bg=BG, fg=MUTED).pack(side="left", padx=(10, 2))
    custom = tk.Entry(row, width=4, font=(_BODY, 8), bg=CHIP, fg=TEXT, insertbackground=TEXT,
                      relief="flat", justify="center")
    custom.pack(side="left")
    chips["custom"] = tk.Label(row, text=_tx("days_unit", lang), font=(_BODY, 8, "bold"), bg=CHIP,
                               fg=MUTED, padx=5, pady=2)
    chips["custom"].pack(side="left", padx=(2, 0))

    def _custom(e=None):
        try:
            n = int(custom.get().strip())
        except Exception:
            return
        if 1 <= n <= 365:
            set_schedule("days", n)
            _paint()
    custom.bind("<Return>", _custom)
    custom.bind("<FocusOut>", _custom)
    tk.Label(under, text=_tx("auto_note", lang), font=(_BODY, 7), bg=BG, fg=MUTED,
             anchor="w").pack(side="left")
    _paint()
    row.chips = chips
    return row


def _wrapped(row, text):
    """A line that takes the room left in the row and wraps to it. The fixed
    760 px ran under "Ask hck_GPT" in a narrow window (2026-12-18)."""
    from ui.components.fit import wrap_to_width
    cell = tk.Frame(row, bg=PANEL)
    cell.pack(side="left", fill="x", expand=True, padx=(6, 0))
    lbl = tk.Label(cell, text=text, font=(_BODY, 9), bg=PANEL, fg=TEXT, anchor="w", width=1)
    lbl.pack(fill="x")
    wrap_to_width(lbl, cell)


def _section(parent, title):
    f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=LINE)
    f.pack(fill="x", pady=(0, 8))
    tk.Label(f, text=title, font=(_BODY, 7, "bold"), bg=PANEL, fg=MUTED, anchor="w").pack(fill="x", padx=12, pady=(8, 4))
    return f


def _state_col(state):
    return GREEN if state == "ok" else AMBER if state == "warn" else RED


GUIDE = {"memory": "ram", "temps": "cpu", "stability": "gpu", "drives": "disk"}


def fix_question(name: str) -> tuple[str, str]:
    """(pl, en) question "Ask hck_GPT" sends for one part (hck_gpt routes it
    to health_fix: steps for that part with this PC's numbers)."""
    q = {"pl": f"Jak poprawić: {name.lower()}? Prowadź mnie krok po kroku.",
         "en": f"How do I improve {name.lower()}? Walk me through it step by step."}
    return q["pl"], q["en"]


def _draw(body, r, lang, app=None, again=None):
    from ui.components.finding_window import finding_row, ignored_line
    top = tk.Frame(body, bg=BG)
    top.pack(fill="x")
    sc = _section(top, _tx("score", lang))
    sc.pack_configure(side="left", fill="y", padx=(0, 8))
    total = r["total"]
    col = GREEN if (total or 0) >= 80 else AMBER if (total or 0) >= 55 else RED
    tk.Label(sc, text="--" if total is None else str(total), font=(_HDR, 34, "bold"), bg=PANEL,
             fg=col if total is not None else MUTED).pack(padx=24, pady=(0, 0))
    # a number alone says nothing (2.0.0): the scale and what it means
    if total is not None:
        verdict = "good" if total >= 80 else "fair" if total >= 55 else "poor"
        tk.Label(sc, text=_tx("of100", lang) + "  ·  " + _tx("v_" + verdict, lang), font=(_BODY, 8, "bold"),
                 bg=PANEL, fg=col).pack(padx=12)
        tk.Label(sc, text=_tx("v_" + verdict + "_hint", lang), font=(_BODY, 8), bg=PANEL, fg=MUTED,
                 wraplength=150, justify="center").pack(padx=12, pady=(2, 10))
        left = ignored_line(sc, r.get("found"), app, again, PANEL)
        if left is not None:
            left.pack(pady=(0, 8))
    else:
        tk.Frame(sc, bg=PANEL, height=10).pack()

    # since the last snapshot: half the old width (fixed), the factors take the rest
    ch = _section(top, _tx("changes", lang))
    ch.pack_configure(side="left", fill="y", padx=(0, 8))
    ch.config(width=300)
    for c in r["changes"]:
        tk.Label(ch, text="·  " + c, font=(_BODY, 9), bg=PANEL, fg=TEXT, anchor="w", justify="left",
                 wraplength=280).pack(fill="x", padx=12)
    tk.Frame(ch, bg=PANEL, height=8, width=300).pack()

    fx = _section(top, _tx("factors", lang))
    fx.pack_configure(side="left", fill="both", expand=True)
    for f in r.get("factors") or []:
        row = tk.Frame(fx, bg=PANEL)
        row.pack(fill="x", padx=12, pady=(0, 3))
        head = tk.Frame(row, bg=PANEL)
        head.pack(fill="x")
        tk.Label(head, text=f["label"], font=(_BODY, 8), bg=PANEL, fg=TEXT, anchor="w").pack(side="left")
        tk.Label(head, text=f["value"], font=(_HDR, 8, "bold"), bg=PANEL,
                 fg=_state_col(f["state"])).pack(side="right")
        track = tk.Frame(row, bg=PANEL2, height=5)
        track.pack(fill="x", pady=(1, 0))
        tk.Frame(track, bg=_state_col(f["state"]), height=5).place(
            relwidth=max(0.03, f["fill"]), relheight=1)
    tk.Frame(fx, bg=PANEL, height=6).pack()

    td = _section(body, _tx("todo", lang))
    if r["todo"]:
        for i, t in enumerate(r["todo"], 1):
            row = tk.Frame(td, bg=PANEL)
            row.pack(fill="x", padx=12, pady=1)
            tk.Label(row, text=f"{i}.", font=(_HDR, 10, "bold"), bg=PANEL, fg=AMBER).pack(side="left", anchor="n")
            # "Ask hck_GPT" at the end of each line: the chat walks through
            # this part step by step (2026-11-28)
            if app is not None:
                from ui.components.ask_gpt import ask_label
                q_pl, q_en = fix_question(t["name"])
                ask_label(row, app, q_pl, q_en, PANEL).pack(side="right", anchor="n", padx=(8, 0))
                if t.get("key") in GUIDE:
                    # the guide with ticking for this part (2026-12-18)
                    from ui.pages.guides_page import open_guide
                    g = tk.Label(row, text=_tx("guide", lang), font=(_BODY, 8, "bold"), bg=PANEL, fg=GREEN, cursor="hand2")
                    g.bind("<Button-1>", lambda e=None, k=GUIDE[t["key"]]: open_guide(app, k))
                    g.pack(side="right", anchor="n", padx=(8, 0))
            _wrapped(row, f"{t['name']}: {t['do']}")
    else:
        tk.Label(td, text=_tx("nothing", lang), font=(_BODY, 9), bg=PANEL, fg=GREEN, anchor="w").pack(fill="x", padx=12)
    tk.Frame(td, bg=PANEL, height=8).pack()

    al = _section(body, _tx("all", lang))
    found = r.get("found") or []
    for i, (sev, text) in enumerate(r["findings"]):
        if i < len(found):                  # lights up and opens its details (2026-12-18)
            finding_row(al, app, found[i], text, again, 9, PANEL, 6)
            continue
        row = tk.Frame(al, bg=PANEL)
        row.pack(fill="x", padx=12)
        tk.Label(row, text="●", font=(_BODY, 8), bg=PANEL,
                 fg=RED if sev >= 2 else AMBER if sev == 1 else GREEN).pack(side="left", anchor="n")
        _wrapped(row, text)
    tk.Frame(al, bg=PANEL, height=8).pack()
    if (total or 0) >= 80:
        from ui.components import review_line
        review_line.add(body, BG)
