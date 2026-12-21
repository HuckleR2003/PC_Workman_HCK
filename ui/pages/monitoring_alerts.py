"""
ui/pages/monitoring_alerts.py - Monitoring & Learning, the whole page (2.0.0, 2026-12-18).

From the top:

    status line      active, data points, health, spikes of the last 24 h
    learned          what PC Workman knows about this PC (monitoring_learn.py)
    time deck        temperature and load side by side (monitoring_deck.py)
    rails, headroom  the voltages, and how far each part is from its limit
    calendar         the month as tiles, beside it what keeps coming back or
                     the clicked day (monitoring_cards.py)
    events           the last ten, in two columns

The page used to be three and a half screens of full-width sections. Every
figure it had is still here; the two charts became the time travel of the
Dashboard's CPU / RAM / GPU cards.
"""
from __future__ import annotations

import time
import tkinter as tk
from datetime import datetime

from utils.fonts import UI as _BODY, MONO as _MONO, HDR as _HDR
from utils.i18n import t as _t
from ui import bg as _bg
from ui.components.fit import wrap_to_width

BG = "#060911"
PANEL = "#0c1018"
PANEL2 = "#10151e"
BORDER = "#1a2030"
TEXT = "#e2e8f0"
MUTED = "#8d97a8"
DIM = "#74839a"
TEMP_C = "#f59e0b"
LOAD_C = "#3b82f6"
ALERT_C = "#ef4444"
OK_C = "#22c55e"
WARN_C = "#f59e0b"
CRIT_C = "#ef4444"

REFRESH_MS = 30_000


def build_monitoring_alerts_page(self, parent, in_overlay: bool = False):
    """in_overlay: the page sits under the overlay's own header (the Dashboard's
    MONITORING tile); title and status then go into that header instead of a
    second, larger one on the page (2026-11-28)."""
    main = tk.Frame(parent, bg=BG)
    main.pack(fill="both", expand=True)

    canvas = tk.Canvas(main, bg=BG, highlightthickness=0)
    from ui.components.slim_scroll import SlimScroll
    sb = SlimScroll(main, canvas.yview, bg=canvas.cget("bg"))
    sf = tk.Frame(canvas, bg=BG)
    sf.bind("<Configure>", lambda e=None: canvas.configure(scrollregion=canvas.bbox("all")))
    win_id = canvas.create_window((0, 0), window=sf, anchor="nw")
    canvas.configure(yscrollcommand=sb.set)
    canvas.bind("<Configure>", lambda e=None: canvas.itemconfig(win_id, width=e.width))

    def _wheel(event):
        try:
            # The charts zoom on the wheel via their own binding, and bind_all
            # fires in addition to it: the page must not scroll under them.
            w = event.widget
            if isinstance(w, tk.Canvas) and w.bind("<MouseWheel>"):
                return
            if canvas.winfo_exists():
                canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass
    # No add="+": overwrite the previous page's global wheel handler instead
    # of stacking a dead one per page visit.
    canvas.bind_all("<MouseWheel>", _wheel)
    canvas.pack(side="left", fill="both", expand=True)
    sb.pack(side="right", fill="y")

    from ui.pages.monitoring_cards import CalendarCard, HeadroomCard, SidePanel
    from ui.pages.monitoring_deck import TimeDeck, side_by_side
    from ui.pages.monitoring_learn import build_learn_panel
    from ui.pages.monitoring_volts import VoltsCard

    status = _StatusLine(self, sf, in_overlay)
    learn = build_learn_panel(sf, app=self)
    deck = TimeDeck(sf, self)

    def to(widget):
        """Bring a part of the page into view."""
        canvas.update_idletasks()
        room = max(1, sf.winfo_height() - canvas.winfo_height())
        canvas.yview_moveto(max(0.0, min(widget.winfo_rooty() - sf.winfo_rooty() - 6, room)) / max(1, sf.winfo_height()))

    def day_on_charts(start, end):
        deck.show_day(start, end)
        to(deck.root)

    def to_games():
        learn.show_view("games")
        to(learn)

    row1 = _pair(sf)
    volts, room = VoltsCard(row1), HeadroomCard(row1, self)
    side_by_side(row1, volts.frame, room.frame)
    row2 = _pair(sf)
    side = SidePanel(row2, self, on_chart=day_on_charts, on_games=to_games, on_back=lambda: cal.mark(None))
    cal = CalendarCard(row2, side.show_day)
    side_by_side(row2, cal.frame, side.frame, stretch=False)
    events = _build_events(sf)

    parts = {"status": status, "learn": learn, "deck": deck, "volts": volts, "room": room, "calendar": cal, "side": side}
    main.parts = parts              # for tests and for the links between the parts
    _start_refresh(main, status, deck, volts, room, events)
    return main


def _pair(parent) -> tk.Frame:
    f = tk.Frame(parent, bg=BG)
    f.pack(fill="x", padx=15, pady=(0, 10))
    return f


class _StatusLine:
    """The page's title and status: ● active · data points · health · anomalies.

    In the overlay ("sensors", the Dashboard's MONITORING tile) it is drawn in
    the overlay's header (app._ov_status_by / app._ov_hdr_redraws, kept by
    main_window_expanded per overlay page); otherwise in a slim bar on top of
    the page."""

    def __init__(self, app, parent, in_overlay: bool):
        self.app = app
        self.in_overlay = bool(in_overlay and "sensors" in (getattr(app, "_ov_hdr_redraws", None) or {}))
        self.points = 0
        self.ok = False
        try:
            from hck_stats_engine.db_manager import db_manager
            self.ok = bool(db_manager.is_ready)
            con = db_manager.get_connection() if self.ok else None
            if con:
                self.points = con.execute("SELECT COUNT(*) FROM minute_stats").fetchone()[0]
        except Exception:
            pass
        self.score = None
        self.anom = None
        self.labels = []
        if not self.in_overlay:
            bar = tk.Frame(parent, bg=PANEL)
            bar.pack(fill="x")
            tk.Frame(bar, bg=TEMP_C, height=2).pack(fill="x")
            row = tk.Frame(bar, bg=PANEL)
            row.pack(fill="x", padx=16, pady=8)
            tk.Label(row, text="◈  MONITORING & LEARNING", font=(_HDR, 12, "bold"), bg=PANEL,
                     fg=TEXT).pack(side="left")
            self.row = tk.Frame(row, bg=PANEL)
            self.row.pack(side="left", padx=(16, 0))
            lnk = tk.Label(row, text="UPGRADE READINESS ›", font=(_MONO, 7, "bold"), bg=PANEL,
                           fg="#10b981", cursor="hand2")
            lnk.pack(side="right")
            lnk.bind("<Button-1>", lambda e=None: app.open_upgrade_readiness("cpu")
                     if hasattr(app, "open_upgrade_readiness") else None)
            tk.Frame(parent, bg=BORDER, height=1).pack(fill="x")
        self.draw()

    def segments(self) -> list:
        segs = [(("● " + _t("monitoring.ui.active", default="ACTIVE")) if self.ok
                 else ("● " + _t("monitoring.ui.offline", default="OFFLINE")), OK_C if self.ok else CRIT_C)]
        if self.points:
            segs.append((_t("monitoring.ui.points", default="{n} data points",
                            n=f"{self.points:,}".replace(",", " ")), MUTED))
        if self.score is not None:
            col = OK_C if self.score >= 75 else WARN_C if self.score >= 55 else CRIT_C
            segs.append((_t("monitoring.ui.health", default="Health {s}", s=self.score), col))
        if self.anom is not None:
            # CPU minutes above the day's own mean + 2 sigma: ordinary spikes, not
            # faults, so never red (2026-11-28: "Anomalies 11" in red scared more than it said)
            col = MUTED if self.anom < 10 else WARN_C
            segs.append((_t("monitoring.ui.spikes", default="Spikes {n}", n=self.anom), col))
        return segs

    def update(self, score=None, anomalies=None):
        if score is not None:
            self.score = score
        if anomalies is not None:
            self.anom = anomalies
        self.draw()

    def draw(self):
        segs = self.segments()
        if self.in_overlay:
            try:
                self.app._ov_status_by["sensors"] = segs
                self.app._ov_hdr_redraws["sensors"]()
            except Exception:
                pass
            return
        try:
            if not self.row.winfo_exists():
                return
        except Exception:
            return
        for w in self.row.winfo_children():
            w.destroy()
        for i, (txt, col) in enumerate(segs):
            if i:
                tk.Label(self.row, text="·", font=(_BODY, 9), bg=PANEL, fg=DIM).pack(side="left", padx=6)
            tk.Label(self.row, text=txt, font=(_BODY, 9, "bold") if i == 0 else (_BODY, 9), bg=PANEL,
                     fg=col).pack(side="left")


# ── events: their words ───────────────────────────────────────────────────────
_EVT_METRIC_LBL = {"cpu": "CPU", "ram": "RAM", "gpu": "GPU",
                   "cpu_temp": "CPU temp", "gpu_temp": "GPU temp",
                   "disk": "Disk", "network": "Network"}


def _event_message(evt: dict) -> str:
    """Human-readable line for an event row.

    The DB column is `description` - the old code read a non-existent
    `message` key, so every event rendered as "Unknown event" while the
    full type/metric/value/baseline sat unused in the dict.
    """
    etype  = (evt.get("event_type") or "").strip().lower()
    metric = (evt.get("metric") or "").strip().lower()
    val    = evt.get("value")
    base   = evt.get("baseline")
    m_lbl  = _EVT_METRIC_LBL.get(metric, metric.upper())
    unit   = "°C" if "temp" in metric else "%"

    # Spikes: compose a clean line from the structured columns
    if etype == "spike" and metric and val is not None:
        if base is None:
            return _t("monitoring.ui.event_spike", default="{m} spike: {v}", m=m_lbl, v=f"{val:.0f}{unit}")
        return _t("monitoring.ui.event_spike_base", default="{m} spike: {v} (usual {b})", m=m_lbl, v=f"{val:.0f}{unit}",
                  b=f"{base:.0f}{unit}")

    desc = (evt.get("description") or "").strip()
    # a sleep read "INFO 526 min" with no word of what it was (2026-11-28)
    if etype == "sleep":
        return _t("monitoring.ui.event_sleep", default="PC asleep · {d}", d=desc or "?")
    # a game session or busy stretch said only "26 min": name what ran
    if etype in ("game_session", "load_period"):
        who = (evt.get("process_name") or "").strip()
        icon = "🎮 " if etype == "game_session" else ""
        if who:
            return f"{icon}{who} · {desc}" if desc else f"{icon}{who}"
    if desc:
        return desc
    if etype:
        nice = etype.replace("_", " ").capitalize()
        return f"{nice} · {m_lbl}" if metric else nice
    return "System event"


def _weekday_short(i: int) -> str:
    """Mon..Sun in the interface language (strftime("%a") gave English on a Polish UI)."""
    names = _t("monitoring.ui.weekdays", default="Mon,Tue,Wed,Thu,Fri,Sat,Sun").split(",")
    return names[i] if 0 <= i < len(names) else "---"


# ── the last events ───────────────────────────────────────────────────────────
def _build_events(parent) -> tk.Frame:
    """The last ten, newest first, in two columns."""
    section = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
    section.pack(fill="x", padx=15, pady=(0, 16))
    tk.Frame(section, bg=ALERT_C, height=2).pack(fill="x")
    hdr = tk.Frame(section, bg=PANEL)
    hdr.pack(fill="x", padx=12, pady=(8, 2))
    tk.Label(hdr, text=_t("monitoring.ui.events_header", default="RECENT EVENTS"), font=(_HDR, 10, "bold"), bg=PANEL,
             fg="#fca5a5").pack(side="left")
    tk.Label(hdr, text=_t("monitoring.ui.events_last", default="last 10 entries"), font=(_BODY, 8), bg=PANEL,
             fg=DIM).pack(side="right")
    box = tk.Frame(section, bg=PANEL)
    box.pack(fill="x", padx=10, pady=(2, 10))
    for c in (0, 1):
        box.grid_columnconfigure(c, weight=1, uniform="e")
    box.shown = None
    return box


def _read_events() -> list:
    from hck_stats_engine.query_api import query_api
    # program shutdowns are bookkeeping, not events of the PC: six of thirteen
    # entries in the fifth long test were "PC Workman shutdown"
    ev = [e for e in query_api.get_events(limit=60) if e.get("event_type") != "shutdown"]

    def span(e):
        return e.get("timestamp") or 0, e.get("resolved_at") or e.get("timestamp") or 0
    games = [(e.get("process_name"), *span(e)) for e in ev if e.get("event_type") == "game_session"]

    def said(e):
        """High load of a game, when its session is on the list: one evening, one line."""
        a, b = span(e)
        return e.get("event_type") == "load_period" and any(
            n == e.get("process_name") and a < y + 600 and b > x - 600 for n, x, y in games)
    return [e for e in ev if not said(e)][:10]


def _show_events(box, events: list) -> None:
    key = [(e.get("timestamp"), e.get("description"), e.get("resolved_at")) for e in events]
    if box.shown == key:
        return
    box.shown = key
    for w in box.winfo_children():
        w.destroy()
    if not events:
        tk.Label(box, text=_t("monitoring.ui.events_none", default="No events recorded yet."), font=(_BODY, 9), bg=PANEL,
                 fg=MUTED, anchor="w").grid(row=0, column=0, columnspan=2, sticky="w", padx=2, pady=6)
        return
    half = (len(events) + 1) // 2
    for i, evt in enumerate(events):
        _event_row(box, evt, i % half, i // half)


def _event_row(box, evt: dict, r: int, c: int) -> None:
    sev = evt.get("severity", "info")
    col = {"info": LOAD_C, "warning": WARN_C, "critical": CRIT_C}.get(sev, MUTED)
    ts = evt.get("timestamp", 0)
    row = tk.Frame(box, bg=PANEL2)
    row.grid(row=r, column=c, sticky="nsew", pady=1, padx=(0, 4) if c == 0 else (4, 0))
    tk.Frame(row, bg=col, width=3).pack(side="left", fill="y")
    d = datetime.fromtimestamp(ts) if ts else None
    tk.Label(row, text=f"{_weekday_short(d.weekday())} {d:%H:%M}" if d else "--", font=(_MONO, 8), bg=PANEL2, fg=MUTED,
             width=10, anchor="w").pack(side="left", padx=(8, 2), anchor="n", pady=4)
    lb = tk.Label(row, text=_event_message(evt)[:90], font=(_BODY, 9), bg=PANEL2, fg="#c4cfdf", anchor="w", justify="left")
    lb.pack(side="left", fill="x", expand=True, padx=(0, 8), pady=4)
    wrap_to_width(lb, lb)


# ── refresh ───────────────────────────────────────────────────────────────────
def _facts() -> dict:
    """What the page asks for every 30 s besides the charts (worker thread)."""
    from core import monitor_facts as mf
    from hck_stats_engine import history as h
    out = {"room": mf.headroom(), "events": _read_events()}
    now = time.time()
    out["spikes"] = mf.load_spikes(h.series("cpu", now - 86400, now)["points"])["n"]
    return out


def _score():
    """The health score and the learning's own upkeep, on their own: the first
    one reads the Windows log and the rest of the page must not wait for it."""
    score = None
    try:
        from core.health_score import cached_score
        score = (cached_score() or {}).get("total")
    except Exception:
        pass
    for name, attr in (("core.thermal_baseline", "thermal_baseline"), ("core.voltage_analyzer", "voltage_analyzer")):
        try:
            import importlib
            getattr(importlib.import_module(name), attr).maybe_rebuild(300.0)       # throttles itself
        except Exception:
            pass
    return score


def _start_refresh(page, status, deck, volts, room, events) -> None:
    """Every 30 s while the page lives. Tied to the page's own frame: the area
    it is put in lives as long as the window, so each visit used to leave one
    more refresh running for a page that was gone (2026-12-13)."""
    def got(d):
        room.set(d["room"])
        status.update(anomalies=d["spikes"])
        _show_events(events, d["events"])

    def tick(first=False):
        if not page.winfo_exists():
            return
        if not first:               # the parts load themselves when they are built
            deck.refresh()
            volts.refresh()
        _bg.run(page, _facts, got, lambda e=None: print(f"[Monitoring] refresh: {e}"), name="monitoring-facts")
        _bg.run(page, _score, lambda v: status.update(score=v), None, name="monitoring-score")
        page.after(REFRESH_MS, tick)
    page.after(150, lambda: tick(True))
