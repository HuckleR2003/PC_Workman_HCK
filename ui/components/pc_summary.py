"""ui.components.pc_summary - PC Workman on this PC, in one card (2026-11-20).

It replaces the "SESJA: 4h 47m" bar of My PC (the time since Windows
started, which says nothing about PC Workman). Marcin: "in the learning
ring, the number of hours PC Workman has been working, and something nice
for the user".

    figure    a computer that fills with light as PC Workman learns
              (ui/components/pc_figure.py, until 2026-12-19 a ring); on its
              screen the hours recorded on this PC
    stage     how far the long learning is, out of 180 hours
    facts     a few lines from the history, one at a time, every 6 s:
              the game played longest, the quietest day of the week,
              what the RAM flushes gave, since when it learns

compute_facts() is plain Python (tests call it); the card only draws it.
Facts that have no data behind them are left out, never invented.
"""
from __future__ import annotations

import threading
import time
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR

BG = "#0d1220"
EDGE = "#1e2a44"
TEXT = "#e5e7eb"
MUTED = "#8d97a8"
RING_BG = "#1e2440"
PIC_W, PIC_H = 150, 104

ROTATE_MS = 6000
# My PC stays alive for the whole session: the facts are computed again
# every REFRESH_S (2026-11-22: "Learning since 20 min" after 5 hours)
REFRESH_S = 300

_TX = {
    "title": {"pl": "PC Workman na tym komputerze", "en": "PC Workman on this PC"},
    "hours_word": {"pl": "h pracy", "en": "h on duty"},
    "stages": {"pl": ("Poznaję ten komputer", "Znam jego zwykły dzień", "Wiem, co jest u niego normą", "Dopracowuję rzadkie sytuacje",
                      "Znam ten komputer bardzo dobrze"),
               "en": ("Getting to know this PC", "I know its usual day", "I know what is normal for it", "Working out the rare moments",
                      "I know this PC very well")},
    "of": {"pl": "{h} z {a} h pełnej nauki", "en": "{h} of {a} h of full learning"},
    "done": {"pl": "pełna nauka: {a} h za nami", "en": "full learning: {a} h behind us"},
    "learned": {"pl": "Typowe obciążenia znam w {p}%.", "en": "I know your typical workloads {p}%."},
    "game": {"pl": "Najdłużej grałeś w {g}: {h} h.", "en": "Your longest-played game: {g}, {h} h."},
    "quiet": {"pl": "Najspokojniejszy dzień tygodnia: {d}.", "en": "The quietest day of the week: {d}."},
    "busy": {"pl": "Najbardziej pracowity dzień: {d}.", "en": "The busiest day of the week: {d}."},
    "flush": {"pl": "Ostatnie {n} {w} RAM obniżyły zajętość średnio o {pp} pp.",
              "en": "The last {n} RAM flushes lowered the use by {pp} points on average."},
    "since": {"pl": "Uczę się od {s}.", "en": "Learning since {s}."},
    "flush_few": {"pl": "czyszczenia", "en": "RAM"},
    "flush_many": {"pl": "czyszczeń", "en": "RAM"},
    "norm": {"pl": "Twoja norma ({m}) {b}: {lo}–{hi} °C.",
             "en": "Your normal {m} {b}: {lo}–{hi} °C."},
    "cpu_week": {"pl": "Przez ostatnie 7 dni procesor pracował średnio na {a}%, w najcięższej godzinie {m}%.",
                 "en": "Over the last 7 days the CPU averaged {a}%, {m}% in its busiest hour."},
    "top_proc": {"pl": "Najwięcej procesora w tym tygodniu brał {p}.",
                 "en": "The program that used the most CPU this week: {p}."},
    "hour": {"pl": "Najczęściej pracujesz na komputerze około {h}:00.",
             "en": "You use this PC most around {h}:00."},
    "none": {"pl": "Zbieram pierwsze dane. Za godzinę będzie tu więcej.",
             "en": "Collecting the first data. More here in an hour."},
}
_BUCKET = {"pl": {"idle": "w spoczynku", "light": "przy lekkim obciążeniu", "medium": "przy średnim obciążeniu",
                  "heavy": "przy ciężkim obciążeniu", "gaming": "w grach"},
           "en": {"idle": "at idle", "light": "under light load", "medium": "under medium load",
                  "heavy": "under heavy load", "gaming": "in games"}}
_DAYS = {"pl": ["niedziela", "poniedziałek", "wtorek", "środa", "czwartek", "piątek", "sobota"],
         "en": ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]}


def _lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _num(v, d=1, lang="pl"):
    s = f"{v:.{d}f}"
    return s.replace(".", ",") if lang == "pl" else s


def compute_facts(lang: str | None = None) -> dict:
    """{"pct", "hours", "facts": [str, ...]} from what is recorded."""
    lang = lang or _lang()
    tx = lambda k, **kw: _TX[k][lang].format(**kw)  # noqa: E731
    out = {"pct": 0, "hours": 0.0, "deep": None, "facts": []}
    try:
        from core.thermal_baseline import thermal_baseline as tb
        out["pct"] = int(tb.overall_training_pct())
        out["hours"] = float(tb.total_observed_hours())
        out["deep"] = tb.deep_learning()
        out["facts"].append(tx("learned", p=out["pct"]))
        since = tb.learning_since_str(lang)
        if since:
            out["facts"].append(tx("since", s=since))
        # the learned normal of the workload seen most, once it is usable
        metric = tb.primary_metric()
        if str(metric).endswith("temp"):
            best = None
            for b in ("gaming", "heavy", "medium", "light", "idle"):
                r = tb.get_range(b, metric)
                if r.is_usable and (best is None or r.n > best.n):
                    best = r
            if best is not None:
                out["facts"].append(tx("norm", m=tb.metric_label(metric, lang),
                                       b=_BUCKET[lang].get(best.bucket, best.bucket),
                                       lo=f"{best.p5:.0f}", hi=f"{best.p95:.0f}"))
    except Exception:
        pass
    try:
        from hck_stats_engine.db_manager import db_manager
        conn = db_manager.get_connection() if db_manager.is_ready else None
    except Exception:
        conn = None
    if conn is not None:
        try:
            row = conn.execute(
                "SELECT process_name, SUM(COALESCE(resolved_at, timestamp) - timestamp) s "
                "FROM events WHERE event_type IN ('game_session', 'load_period') "
                "AND metric IN ('game', 'gpu') AND process_name IS NOT NULL AND process_name != '' "
                "GROUP BY lower(process_name) ORDER BY s DESC LIMIT 20").fetchall()
            from core.game_detect import is_helper
            row = next((r for r in row if not is_helper(r[0])), None)
            if row and row[1] and row[1] >= 1800:
                out["facts"].insert(1, tx("game", g=row[0], h=_num(row[1] / 3600, 1, lang)))
        except Exception:
            pass
        import time as _time
        week = _time.time() - 7 * 86400
        try:
            row = conn.execute("SELECT AVG(cpu_avg), MAX(cpu_avg), COUNT(*) FROM hourly_stats "
                               "WHERE timestamp >= ?", (week,)).fetchone()
            if row and row[2] and row[2] >= 3:
                out["facts"].append(tx("cpu_week", a=f"{row[0]:.0f}", m=f"{row[1]:.0f}"))
        except Exception:
            pass
        try:
            row = conn.execute(
                "SELECT COALESCE(NULLIF(display_name, ''), process_name) n, "
                "SUM(cpu_avg * active_seconds) w FROM process_hourly_stats WHERE timestamp >= ? "
                "AND lower(process_name) NOT IN ('system idle process', 'idle', 'system', "
                "'pc workman hck.exe', 'python.exe', 'pythonw.exe') "
                "GROUP BY lower(process_name) ORDER BY w DESC LIMIT 1", (week,)).fetchone()
            if row and row[0] and row[1]:
                name = row[0]
                if name.lower().endswith(".exe"):
                    try:
                        from core.game_detect import display_name
                        name = display_name(name) or name
                    except Exception:
                        pass
                    if name.lower().endswith(".exe"):
                        name = name[:-4]
                out["facts"].append(tx("top_proc", p=name))
        except Exception:
            pass
        try:
            rows = conn.execute(
                "SELECT strftime('%H', timestamp, 'unixepoch', 'localtime') h, COUNT(*), "
                "COUNT(DISTINCT date(timestamp, 'unixepoch', 'localtime')) "
                "FROM hourly_stats GROUP BY h ORDER BY 2 DESC").fetchall()
            days = conn.execute("SELECT COUNT(DISTINCT date(timestamp, 'unixepoch', 'localtime')) "
                                "FROM hourly_stats").fetchone()[0]
            if rows and days and days >= 3:
                out["facts"].append(tx("hour", h=int(rows[0][0])))
        except Exception:
            pass
        try:
            rows = conn.execute(
                "SELECT strftime('%w', timestamp, 'unixepoch', 'localtime') d, AVG(cpu_avg), COUNT(*) "
                "FROM hourly_stats GROUP BY d").fetchall()
            rows = [r for r in rows if r[2] >= 3]
            if len(rows) >= 4:
                quiet = min(rows, key=lambda r: r[1])
                busy = max(rows, key=lambda r: r[1])
                out["facts"].append(tx("quiet", d=_DAYS[lang][int(quiet[0])]))
                if busy[0] != quiet[0]:
                    out["facts"].append(tx("busy", d=_DAYS[lang][int(busy[0])]))
        except Exception:
            pass
    try:
        from core.opt_receipts import get_receipts
        drops = [r["before"]["ram_pct"] - r["after"]["ram_pct"] for r in get_receipts()
                 if "ram" in str(r.get("action", "")).lower() and r.get("after")
                 and r.get("before")]
        if len(drops) >= 2:
            n = len(drops)
            few = 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14
            w = _TX["flush_few" if few else "flush_many"][lang]
            out["facts"].append(_TX["flush"][lang].format(n=n, w=w, pp=_num(sum(drops) / n, 0, lang)))
    except Exception:
        pass
    try:
        from core.benchmark import last_line
        said = last_line(lang)
        if said:
            out["facts"].append(said)
    except Exception:
        pass
    if not out["facts"]:
        out["facts"].append(tx("none"))
    return out


class _Box:
    """What the worker thread hands over: plain data, no Tk object."""
    def __init__(self):
        self.data = None


def _work(box: _Box, lang: str) -> None:
    try:
        box.data = compute_facts(lang)
    except Exception:
        box.data = {"pct": 0, "hours": 0.0, "facts": []}


def build_summary_card(parent, on_click=None) -> tk.Frame:
    """The card; on_click (optional) opens the Learning Center."""
    lang = _lang()
    card = tk.Frame(parent, bg=BG, highlightthickness=1, highlightbackground=EDGE)
    card.pack(fill="x", pady=(0, 4))
    ring = tk.Canvas(card, width=PIC_W, height=PIC_H, bg=BG, highlightthickness=0)
    ring.pack(side="left", padx=(10, 12), pady=9)
    col = tk.Frame(card, bg=BG)
    col.pack(side="left", fill="both", expand=True, pady=(11, 8), padx=(0, 8))
    tk.Label(col, text=_TX["title"][lang], font=(_HDR, 9, "bold"), bg=BG, fg=TEXT,
             anchor="w").pack(fill="x")
    stage = tk.Label(col, text="", font=(_BODY, 8, "bold"), bg=BG, fg="#cbd5e1", anchor="w")
    stage.pack(fill="x", pady=(3, 0))
    far = tk.Label(col, text="", font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w")
    far.pack(fill="x")
    fact = tk.Label(col, text="", font=(_BODY, 8), bg=BG, fg="#a9b6ca", anchor="nw",
                    justify="left", wraplength=240, height=2)
    fact.pack(fill="x", pady=(5, 0))
    col.bind("<Configure>", lambda e=None: e and fact.config(wraplength=max(160, e.width - 4)))
    dots = tk.Frame(col, bg=BG)
    dots.pack(anchor="w", pady=(3, 0))
    state = {"i": 0, "facts": []}

    def _figure(data):
        """The picture and the words about the long learning."""
        hours, deep = data["hours"], data.get("deep") or {"share": min(1.0, data["hours"] / 180), "of": 180, "stage": 0}
        h = f"{hours:.0f}" if hours >= 10 else _num(hours, 1, lang)
        ring.delete("all")
        try:
            from PIL import ImageTk
            from ui.components.pc_figure import picture
            ring.img = ImageTk.PhotoImage(picture(deep["share"], h, _TX["hours_word"][lang], PIC_W), master=ring)
            ring.create_image(0, 0, image=ring.img, anchor="nw")
        except Exception:                       # without Pillow: the number alone
            ring.create_text(PIC_W // 2, 46, text=h, font=(_HDR, 20, "bold"), fill=TEXT)
            ring.create_text(PIC_W // 2, 72, text=_TX["hours_word"][lang], font=(_BODY, 8), fill=MUTED)
        stage.config(text=_TX["stages"][lang][deep["stage"]])
        far.config(text=_TX["done"][lang].format(a=deep["of"]) if deep["share"] >= 1 else
                   _TX["of"][lang].format(h=h, a=deep["of"]))

    def _show(i):
        facts = state["facts"]
        if not facts:
            return
        state["i"] = i % len(facts)
        fact.config(text=facts[state["i"]])
        for w in dots.winfo_children():
            w.destroy()
        for k in range(len(facts)):
            tk.Frame(dots, bg=TEXT if k == state["i"] else RING_BG, width=6, height=6
                     ).pack(side="left", padx=(0, 4))

    def _rotate():
        try:
            if not card.winfo_exists():
                return
        except Exception:
            return
        if time.time() - state.get("computed", 0) >= REFRESH_S and not state.get("busy"):
            _refresh()
        _show(state["i"] + 1)
        card.after(ROTATE_MS, _rotate)

    def _refresh():
        state["busy"] = True
        nb = _Box()
        threading.Thread(target=_work, args=(nb, lang), daemon=True, name="pc-summary").start()

        def _poll():
            try:
                if not card.winfo_exists():
                    return
            except Exception:
                return
            if nb.data is None:
                card.after(200, _poll)
                return
            state["busy"] = False
            state["computed"] = time.time()
            _figure(nb.data)
            state["facts"] = nb.data["facts"]
        _poll()

    box = _Box()
    threading.Thread(target=_work, args=(box, lang), daemon=True, name="pc-summary").start()

    def _wait():
        try:
            if not card.winfo_exists():
                return
        except Exception:
            return
        if box.data is None:
            card.after(120, _wait)
            return
        _figure(box.data)
        state["facts"] = box.data["facts"]
        state["computed"] = time.time()
        _show(0)
        card.after(ROTATE_MS, _rotate)
    _figure({"hours": 0.0})
    _wait()

    if on_click is not None:
        for w in (card, ring, col, fact, stage, far):
            w.config(cursor="hand2")
            w.bind("<Button-1>", lambda e=None: on_click())
    return card
