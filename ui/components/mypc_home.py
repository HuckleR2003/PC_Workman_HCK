"""
ui/components/mypc_home.py - the Centre of My PC (2.0.0, 2026-12-19).

The arrangement My PC has had since 1.x, which Marcin asked to have back:
four quick actions in one row, under them the wide colour buttons, Optimization with
Startup and Services beside it. Larger, with a ground of their own
(ui/components/banner_tile.py), and each one says something true about this PC.

facts() is plain Python and runs in a worker thread; a fact that cannot be read
is left out and the button keeps its quiet line.
"""
from __future__ import annotations

import os
import tkinter as tk

from ui import bg
from ui.components.banner_tile import Banner
from utils.fonts import UI as _BODY

BG, SOFT = "#0a0e14", "#8fa0b8"


def _t(pl, en):
    from utils.i18n import get_lang
    return pl if get_lang() == "pl" else en


def _lang():
    from utils.i18n import get_lang
    return "pl" if get_lang() == "pl" else "en"


# (id, icon, colours, drawing, where) in reading order
TILES = (("health_report", "receipt", ("#38bdf8",), "", "quick"), ("cleanup", "broom", ("#f43f5e",), "", "quick"),
         ("process_center", "processes", ("#a3e635",), "", "quick"), ("turbo_boost", "gauge", ("#fb7185",), "", "quick"),
         ("gaming", "pad", ("#7f1239", "#a8741a", "#6d28d9"), "hex", "wide"),
         ("alerts", "pulse", ("#8a5a06", "#c98a0c", "#eab308"), "wave", "wide"),
         ("optimization", "bolt", ("#a16207", "#a5321c", "#6b1420"), "arcs", "centre"),
         ("startup_manager", "up", ("#12326e", "#1d4ed8", "#3b82f6"), "bars", "side"),
         ("services_manager", "stack", ("#064535", "#0b7a56", "#10b981"), "rings", "side"),
         ("first_setup", "drivers", ("#c62828", "#b02a66", "#5b21b6"), "traces", "wide"),
         ("step_guides", "steps", ("#22c55e",), "", "low"), ("benchmark", "bench", ("#a78bfa",), "", "low"),
         ("profile", "user", ("#22d3ee",), "", "low"))


def names() -> dict:
    """id -> (title, the quiet line until the facts are here)"""
    return {"gaming": (_t("Gaming i nakładka", "Gaming and overlay"), _t("FPS i temperatury w grze, historia Twoich gier", "FPS and temperatures in game, the history of your games")),
            "optimization": (_t("Centrum optymalizacji", "Optimization Center"), _t("TURBO, czyszczenie RAM-u, pliki tymczasowe", "TURBO, RAM cleaning, temporary files")),
            "alerts": (_t("Statystyki i alerty", "Statistics and alerts"), _t("Co jest normą dla tego komputera", "What is normal for this PC")),
            "cleanup": (_t("Oczyszczanie", "Cleanup"), _t("Miejsce na dysku", "Space on the disk")),
            "process_center": (_t("Centrum procesów", "Process Center"), _t("Co teraz działa", "What runs now")),
            "turbo_boost": ("Turbo Boost", _t("Pełna moc od razu", "Full power at once")),
            "startup_manager": ("Autostart" if _lang() == "pl" else "Startup", _t("Co rusza z Windows", "What starts with Windows")),
            "services_manager": (_t("Usługi Windows", "Windows services"), _t("Które są zbędne", "Which are not needed")),
            "step_guides": (_t("Poradniki krok po kroku", "Step-by-step guides"), _t("RAM, procesor, karta, dysk", "RAM, processor, card, disk")),
            "benchmark": ("Benchmark", _t("Wynik tego komputera", "This PC against itself")),
            "first_setup": (_t("Sterowniki i start", "Setup and drivers"), _t("Wersje i wiek sterowników", "Driver versions and age")),
            "health_report": (_t("Raport zdrowia", "Health report"), _t("Na jednej stronie", "All on one page")),
            "profile": (_t("Twój profil", "Your profile"), _t("Lokalnie, bez konta", "On this PC, no account"))}


def facts(lang: str) -> dict:
    """id -> one true line about this PC."""
    import time
    t = (lambda pl, en: pl) if lang == "pl" else (lambda pl, en: en)
    num = lambda v, d=0: f"{v:.{d}f}".replace(".", ",") if lang == "pl" else f"{v:.{d}f}"
    out = {}

    def add(key, make):
        try:
            line = make()
        except Exception:
            line = ""
        if line:
            out[key] = line

    def gaming():
        from hck_stats_engine.db_manager import db_manager
        r = db_manager.get_connection().execute(
            "SELECT process_name, SUM(COALESCE(resolved_at, timestamp) - timestamp) s FROM events WHERE event_type IN "
            "('game_session', 'load_period') AND metric IN ('game', 'gpu') AND process_name != '' AND timestamp > ? "
            "GROUP BY lower(process_name) ORDER BY s DESC LIMIT 1", (time.time() - 30 * 86400,)).fetchone()
        if not r or not r[1] or r[1] < 1800:
            return ""
        from core.game_detect import display_name, is_helper
        return "" if is_helper(r[0]) else f"{display_name(r[0]) or r[0]}: {num(r[1] / 3600)} h"

    def alerts():
        from hck_stats_engine.db_manager import db_manager
        n = db_manager.get_connection().execute("SELECT COUNT(*) FROM events WHERE severity IN ('warning', 'critical') AND timestamp > ?",
                                                (time.time() - 86400,)).fetchone()[0]
        return t("ostatnia doba bez alertów", "no alerts in the last day") if not n else t(f"alerty z ostatniej doby: {n}", f"alerts in the last day: {n}")

    def cleanup():
        import psutil
        d = os.environ.get("SystemDrive", "C:")
        u = psutil.disk_usage(d + "\\")
        return t(f"{d} {num(u.free / 1024 ** 3)} GB wolne", f"{d} {num(u.free / 1024 ** 3)} GB free")

    def processes():
        import psutil
        return t(f"teraz działa {len(psutil.pids())}", f"{len(psutil.pids())} running now")

    def turbo():
        from ui.pages.optimization_services import turbo_armed_summary
        a = turbo_armed_summary()
        return t(f"uzbrojone: {sum(1 for _, on in a if on)} z {len(a)}", f"armed: {sum(1 for _, on in a if on)} of {len(a)}")

    def startup():
        from ui.components.yourpc_page import _get_startup_metrics
        return t(f"z Windows startuje: {_get_startup_metrics()}", f"start with Windows: {_get_startup_metrics()}")

    def services():
        from ui.components.yourpc_page import _get_services_metrics
        n = _get_services_metrics()
        return t("nic zbędnego nie działa", "nothing needless is running") if not n else t(f"działa zbędnych: {n}", f"needless ones running: {n}")

    def guides():
        from core.guides import counts
        c = counts("ram")
        return t(f"RAM: {c['done']} z {c['total']} gotowe", f"RAM: {c['done']} of {c['total']} done") if c else ""

    def bench():
        from core.benchmark import results
        r = next((x for x in results() if x.get("score")), None)
        return t(f"ostatni wynik: {r['score']} pkt", f"last result: {r['score']} pts") if r else ""

    def drivers():
        from ui.pages.first_setup_drivers import _CHECKLIST, _load_checklist
        c = _load_checklist()
        n, all_ = sum(1 for k, _ in _CHECKLIST if c.get(k, False)), len(_CHECKLIST)
        return t(f"lista startowa: {n} z {all_}", f"first steps: {n} of {all_}")

    def report():
        from core.health_score import cached_score
        n = (cached_score() or {}).get("total")
        return "" if n is None else t(f"zdrowie: {n} na 100", f"health: {n} of 100")

    for key, make in (("gaming", gaming), ("alerts", alerts), ("cleanup", cleanup), ("process_center", processes), ("turbo_boost", turbo),
                      ("startup_manager", startup), ("services_manager", services), ("step_guides", guides), ("benchmark", bench),
                      ("first_setup", drivers), ("health_report", report)):
        add(key, make)
    return out


def first_things(lang: str) -> dict:
    """The score and the findings, worst first, with their words."""
    from core.health_score import cached_score, verdict
    from core.pc_insight import findings
    from hck_gpt.responses.builder import response_builder
    total = (cached_score() or {}).get("total")
    rows = []
    for f in findings(deep=True):
        if f.get("sev") and not f.get("ignored"):
            try:
                rows.append((f, response_builder._finding_text(f, lang)))
            except Exception:
                continue
    return {"total": total, "grade": verdict(total), "rows": rows}


# the line of these goes to the badge at the right, the words stay
BADGED = ("gaming", "alerts", "first_setup")
H = {"quick": 46, "wide": 72, "centre": 126, "side": 60, "low": 46}
GAP, LABEL = 6, 21


def heights(room: int) -> dict:
    """{kind: height} for a column this high: the buttons take all of it."""
    k = max(0.8, min(1.9, (room - LABEL - 6 * GAP) / (H["quick"] + 3 * H["wide"] + H["centre"] + H["low"])))
    out = {kind: int(v * k) for kind, v in H.items()}
    out["side"] = (out["centre"] - GAP) // 2
    out["centre"] = 2 * out["side"] + GAP
    return out


class Home:
    def __init__(self, app, left, go):
        self.app, self.left, self.go = app, left, go
        self._room = 0
        tk.Label(left, text=_t("SZYBKIE AKCJE", "QUICK ACTIONS"), font=(_BODY, 8, "bold"), bg=BG, fg=SOFT).pack(anchor="w", pady=(0, 3))
        self.tiles, words, kinds = {}, names(), {}
        for t in TILES:
            kinds.setdefault(t[4], []).append(t)
        self.kind = {t[0]: t[4] for t in TILES}

        def tile(parent, t):
            b = Banner(parent, words[t[0]][0], words[t[0]][1], t[1], t[2], t[3], lambda k=t[0]: go(k), H[t[4]],
                       quiet=t[4] in ("quick", "low"), big=t[4] == "centre")
            self.tiles[t[0]] = b
            return b

        def row(items, each, first=1):
            f = tk.Frame(left, bg=BG)
            f.pack(fill="x", pady=(0, GAP))
            for i, t in enumerate(items):
                f.grid_columnconfigure(i, weight=first if i == 0 else 10 if first > 1 else 1, uniform="row")
                tile(f, t).grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else GAP // 2, 0 if i == each - 1 else GAP // 2))
        row(kinds["quick"], 4)
        wide = {t[0]: t for t in kinds["wide"]}
        row([wide["gaming"]], 1)
        row([wide["alerts"]], 1)
        hub = tk.Frame(left, bg=BG)
        hub.pack(fill="x", pady=(0, GAP))
        hub.grid_columnconfigure(0, weight=57, uniform="hub")
        hub.grid_columnconfigure(1, weight=43, uniform="hub")
        tile(hub, kinds["centre"][0]).grid(row=0, column=0, rowspan=2, sticky="nsew", padx=(0, GAP))
        for i, t in enumerate(kinds["side"]):
            tile(hub, t).grid(row=i, column=1, sticky="ew", pady=(0, GAP if i == 0 else 0))
        row([wide["first_setup"]], 1)
        row(kinds["low"], 3, first=13)
        left.bind("<Configure>", self._size, add="+")
        self.read()
        self._again = left.after(60000, self._tick)
        left.bind("<Destroy>", self._gone, add="+")

    def _size(self, e=None):
        if e is not None and e.widget is not self.left:
            return
        room = self.left.winfo_height()
        if room < 60 or room == self._room:
            return
        self._room = room
        high = heights(room)
        for key, b in self.tiles.items():
            h = high[self.kind[key]]
            if int(float(b.cget("height"))) != h:
                b.configure(height=h)

    def _gone(self, e=None):
        if e is None or e.widget is self.left:
            try:
                self.left.after_cancel(self._again)
            except Exception:
                pass

    def _tick(self):
        """Once a minute, and only while somebody looks at it."""
        try:
            if self.left.winfo_viewable():
                self.read()
            self._again = self.left.after(60000, self._tick)
        except tk.TclError:
            pass

    def read(self):
        lang = _lang()
        bg.run(self.left, lambda: facts(lang), self._facts)

    def _facts(self, d):
        d = d or {}
        for key, line in d.items():
            b = self.tiles.get(key)
            if b is None:
                continue
            line = line[:1].upper() + line[1:]
            if key in BADGED:
                b.badge(line)
            else:
                b.say(line)
        if "turbo_boost" in d and "optimization" in self.tiles:
            self.tiles["optimization"].say(more="TURBO BOOST: " + d["turbo_boost"])
