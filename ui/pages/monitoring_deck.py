"""
ui/pages/monitoring_deck.py - the two charts of Monitoring & Learning (2026-12-18).

Temperature and load side by side on one time axis, drawn by the same chart
as the time travel behind the Dashboard's CPU / RAM / GPU cards: ranges,
dragging, zooming and the crosshair move both. Games and heavy programs are
marked softly behind the data, and the figures sit in big tiles underneath.

The figures mean what they always meant here: now, average, the learned
normal, highest, spikes, the change against the time before. Two things are
judged better: a hot minute is compared with the normal of its OWN workload,
and a temperature that was never measured is not drawn.

Numbers come from core.monitor_facts on a worker thread.
"""
from __future__ import annotations

import time
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR
from utils.i18n import t
from ui import bg as _bg
from ui.components.fit import wrap_to_width
from ui.components.multi_timeline import MultiTimeline, SeriesPicker, SPIKE_COL
from ui.pages.activity_memory import (ACCENT, GAME_COL, PANEL, WINE, TimeNav, _blend, _num, _sc, fmt_moment,
                                      fmt_period, fmt_short)

BG = "#060911"
EDGE = "#1a2230"
TEXT = "#e2e8f0"
SOFT = "#c4cfdf"
MUTED = "#8d97a8"
DIM = "#74839a"
TILE = "#141b26"
OK_C, WARN_C, CRIT_C = "#22c55e", "#f59e0b", "#ef4444"
TEMP_C, LOAD_C, VIOLET = "#f59e0b", "#3b82f6", "#818cf8"
CHIPS = ("1H", "24H", "7D", "30D", "90D", "ALL")
SETTING = "monitoring_range"
PART = {"cpu": "CPU", "ram": "RAM", "gpu": "GPU"}


def k(key, **kw) -> str:
    return t("monitoring.deck." + key, **kw)


# ── small parts, shared with the cards under the charts ───────────────────────
def card(parent, accent: str) -> tk.Frame:
    f = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=EDGE)
    tk.Frame(f, bg=accent, height=2).pack(fill="x")
    return f


def head(parent, title: str, color: str, note: str = "") -> tk.Frame:
    row = tk.Frame(parent, bg=PANEL)
    row.pack(fill="x", padx=12, pady=(8, 2))
    tk.Label(row, text=title, font=(_HDR, 10, "bold"), bg=PANEL, fg=color).pack(side="left")
    if note:
        from ui.components.fit import show_only_if_fits
        need, lb = row.pack_slaves(), tk.Label(row, text=note, font=(_BODY, 8), bg=PANEL, fg=DIM)
        lb.pack(side="right")
        show_only_if_fits(lb, row, need, side="right")
    return row


def link(parent, text: str, cmd, color="#93c5fd", bg=PANEL, font=None) -> tk.Label:
    lb = tk.Label(parent, text=text, font=font or (_BODY, 8, "bold"), bg=bg, fg=color, cursor="hand2")
    lb.bind("<Button-1>", lambda e=None: cmd())
    lb.bind("<Enter>", lambda e=None: lb.config(fg="#ffffff"))
    lb.bind("<Leave>", lambda e=None: lb.config(fg=color))
    return lb


def soft_button(parent, text: str, cmd, color=VIOLET) -> tk.Label:
    """A quiet button: a tinted plate that lights up under the mouse."""
    rest, hot = _blend(color, PANEL, 0.16), _blend(color, PANEL, 0.34)
    lb = tk.Label(parent, text=text, font=(_HDR, 9, "bold"), bg=rest, fg=_blend(color, "#ffffff", 0.55), padx=16,
                  pady=6, cursor="hand2")
    lb.bind("<Button-1>", lambda e=None: cmd())
    lb.bind("<Enter>", lambda e=None: lb.config(bg=hot))
    lb.bind("<Leave>", lambda e=None: lb.config(bg=rest))
    return lb


class Tiles:
    """A row of figures: what, how much, and what it means. clicks: {index:
    where it leads}; such a tile lights up under the mouse."""

    def __init__(self, parent, n: int, clicks=None):
        box = tk.Frame(parent, bg=PANEL)
        box.pack(fill="x", padx=10, pady=(4, 10))
        self.cells = []
        for i in range(n):
            f = tk.Frame(box, bg=TILE)
            f.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            box.grid_columnconfigure(i, weight=1, uniform="t")
            cap = tk.Label(f, text="", font=(_BODY, 7, "bold"), bg=TILE, fg=MUTED, anchor="w", width=1)
            cap.pack(fill="x", padx=9, pady=(6, 0))
            val = tk.Label(f, text="--", font=(_HDR, 15), bg=TILE, fg=TEXT, anchor="w", width=1)
            val.pack(fill="x", padx=9)
            sub = tk.Label(f, text="", font=(_BODY, 7), bg=TILE, fg=DIM, anchor="w", justify="left", width=1)
            sub.pack(fill="x", padx=9, pady=(0, 6))
            wrap_to_width(sub, f, pad=20)
            self.cells.append((cap, val, sub))
            if clicks and i in clicks:
                self._lead(f, (cap, val, sub), clicks[i])

    def _lead(self, f, parts, cmd):
        arrow = tk.Label(f, text="›", font=(_HDR, 11), bg=TILE, fg=DIM)
        arrow.place(relx=1.0, x=-7, y=20, anchor="ne")

        def paint(on):
            for w in (f, arrow) + parts:
                w.config(bg="#1d2738" if on else TILE)
            arrow.config(fg="#ffffff" if on else DIM)
        for w in (f, arrow) + parts:
            w.config(cursor="hand2")
            w.bind("<Enter>", lambda e=None: paint(True))
            w.bind("<Leave>", lambda e=None: paint(False))
            w.bind("<Button-1>", lambda e=None: cmd())

    def set(self, i, cap, val, sub="", color=TEXT):
        c, v, s = self.cells[i]
        c.config(text=cap)
        v.config(text=val, fg=color)
        s.config(text=sub)


def side_by_side(box, left, right, stretch: bool = True, at: int = 620) -> None:
    """Two cards in a row; one under the other when the window is narrow.
    stretch=False: the left one keeps its own width."""
    state = {"wide": None}

    def place(e=None):
        wide = e is None or e.width >= _sc(at)
        if wide == state["wide"]:
            return
        state["wide"] = wide
        uni = "p" if wide and stretch else ""
        box.grid_columnconfigure(0, weight=0 if wide and not stretch else 1, uniform=uni)
        box.grid_columnconfigure(1, weight=1 if wide else 0, uniform=uni)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 5) if wide else 0, pady=0 if wide else (0, 10))
        right.grid(row=0 if wide else 1, column=1 if wide else 0, sticky="nsew", padx=(5, 0) if wide else 0)
    place()
    box.bind("<Configure>", place)


def temp_color(cls: str) -> str:
    return {"elevated": WARN_C, "high": CRIT_C, "critical": CRIT_C}.get(cls, TEXT)


# ── the two charts ────────────────────────────────────────────────────────────
class TimeDeck(TimeNav):
    """Temperature and load side by side on one time axis."""

    def __init__(self, parent, app, on_data=None):
        from hck_stats_engine import history
        self.h = history
        self.app = app
        self.on_data = on_data
        self.span_label = self._saved()
        self.end = None
        self._first_ts = None
        self._gen = 0
        self._chips, self._plain = {}, []
        self._next = None
        self.data = None

        self.root = tk.Frame(parent, bg=BG)
        self.root.pack(fill="x", padx=15, pady=(0, 10))
        self._toolbar()
        self.grid = tk.Frame(self.root, bg=BG)
        self.grid.pack(fill="x")
        self.temp_card, self.temp, self.temp_pick, self.temp_tiles = self._chart_card(
            t("monitoring.ui.temp_header"), TEMP_C, ("cpu", "gpu"), "temp", k("no_temp"))
        self.load_card, self.load_chart, self.load_pick, self.load_tiles = self._chart_card(
            t("monitoring.ui.load_header"), LOAD_C, ("cpu", "ram", "gpu"), "avg", "")
        self.temp.link(self.load_chart)
        side_by_side(self.grid, self.temp_card, self.load_card)
        self._legend()
        self.load()

    def _toolbar(self):
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", pady=(2, 6))
        link(bar, k("full") + "  ›", self._full, color="#c4b5fd", bg=BG).pack(side="right")
        name = tk.Label(bar, text=k("title"), font=(_HDR, 12, "bold"), bg=BG, fg=TEXT)
        name.pack(side="left", padx=(0, 14))
        for lab in CHIPS:
            self._chip(bar, t(f"activity.r_{lab.lower()}"), lambda lab=lab: self._set_span(lab), lab)
        self._chip(bar, "◀", lambda: self._step(-1)).pack_configure(padx=(10, 4))
        self._next = self._chip(bar, "▶", lambda: self._step(1))
        self._chip(bar, t("activity.back_now"), self._to_now)
        self.period = tk.Label(bar, text="", font=(_BODY, 9), bg=BG, fg=SOFT)
        self.period.pack(side="left", padx=6)
        # on a narrow screen the dates matter more than the title
        from ui.components.fit import show_only_if_fits
        need = [w for w in bar.pack_slaves() if w is not name]
        show_only_if_fits(name, bar, need, margin=14 + 12 + 4 * len(need), side="left", padx=(0, 14), before=self._chips["1H"])
        self._paint_chips()

    def _chip(self, parent, text, cmd, key=None):
        lb = tk.Label(parent, text=text, font=(_BODY, 9, "bold"), bg=PANEL, fg=MUTED, padx=9, pady=3, cursor="hand2")
        lb.pack(side="left", padx=(0, 4))
        lb.bind("<Button-1>", lambda e=None: cmd())
        lb.bind("<Enter>", lambda e=None: lb.config(fg="#ffffff"))
        lb.bind("<Leave>", lambda e=None: self._paint_chips())
        if key:
            self._chips[key] = lb
        else:
            self._plain.append(lb)
        return lb

    def _paint_chips(self):
        for lab, lb in self._chips.items():
            on = lab == self.span_label
            lb.config(bg="#4c1d95" if on else PANEL, fg="#ffffff" if on else MUTED)
        for lb in self._plain:
            lb.config(fg="#3b4758" if lb is self._next and self.end is None else MUTED)

    def _chart_card(self, title, accent, comps, field, empty):
        c = card(self.grid, accent)
        top = head(c, title, accent)
        lines = [(x, PART[x], ACCENT[x]) for x in comps]
        box = tk.Frame(c, bg=PANEL, height=_sc(184))
        box.pack(fill="x", padx=2)
        box.pack_propagate(False)
        chart = MultiTimeline(box, lines, self._pan, self._zoom, self._drill, field=field, empty=empty)
        right = tk.Frame(top, bg=PANEL)
        right.pack(side="right")
        pick = SeriesPicker(right, lines, chart.show)
        # CPU, RAM and GPU lead to their own history, on the same stretch of time
        leads = {i: (lambda x=x: self._full(x)) for i, x in enumerate(comps)} if field == "avg" else None
        return c, chart, pick, Tiles(c, 4, leads)

    def _legend(self):
        row = tk.Frame(self.root, bg=BG)
        row.pack(fill="x", pady=(5, 0))
        for col, text in ((_blend(GAME_COL, PANEL, 0.6), k("lg_game")), (WINE, k("lg_heavy")), (SPIKE_COL, k("lg_spike")),
                          (_blend("#34d399", PANEL, 0.55), k("lg_norm"))):
            tk.Frame(row, bg=col, width=10, height=10).pack(side="left", padx=(0, 4))
            tk.Label(row, text=text, font=(_BODY, 8), bg=BG, fg=MUTED).pack(side="left", padx=(0, 12))
        need = row.pack_slaves()
        hint = tk.Label(row, text=t("activity.hint"), font=(_BODY, 7), bg=BG, fg=DIM)
        hint.pack(side="right")
        from ui.components.fit import show_only_if_fits
        show_only_if_fits(hint, row, need, side="right")

    # the chosen range, kept apart from Activity Memory's own
    def _saved(self):
        try:
            from utils.prefs_io import load_json
            v = (load_json(self.app._app_settings_file(), {}) or {}).get(SETTING)
            return v if v in CHIPS else "24H"
        except Exception:
            return "24H"

    def _remember(self, label):
        try:
            from utils.prefs_io import update_json
            update_json(self.app._app_settings_file(), **{SETTING: label})
        except Exception:
            pass

    def _full(self, comp="hardware"):
        """The full time travel, on the stretch of time that is on screen."""
        if hasattr(self.app, "open_activity_memory"):
            self.app.open_activity_memory(comp, span=self.span_label, end=self.end)

    def show_day(self, start, end):
        """Both charts on one day (from the calendar)."""
        self.span_label = "24H"
        self.end = None if end >= time.time() else end
        self.load()

    # data
    def load(self, quiet=False):
        self._gen += 1
        gen = self._gen
        start, end = self._window()
        self.period.config(text=fmt_period(start, end))
        self._paint_chips()
        if not quiet:
            self.temp.set_loading()
            self.load_chart.set_loading()
        first = self._first_ts

        def work():
            from core.monitor_facts import deck
            from hck_stats_engine.history import available_since
            try:
                from core.thermal_baseline import thermal_baseline as tb
            except Exception:
                tb = None
            d = deck(start, end, tb)
            d["first"] = first or available_since()
            d["tb"] = tb
            return d

        def done(d):
            if gen != self._gen:
                return
            known, self._first_ts = self._first_ts, d.get("first")
            if known is None and self.span_label == "ALL" and abs(self._window()[0] - d["start"]) > 3600:
                self.load()             # "everything" was measured before the first record was known
                return
            self.data = d
            self._apply(d)
            if self.on_data is not None:
                self.on_data(d)

        def fail(e):
            print(f"[Monitoring] charts: {e}")
            if gen == self._gen:
                for c in (self.temp, self.load_chart):
                    c.loading = False
                    c.draw()
        _bg.run(self.root, work, done, fail, name="monitoring-deck")

    def refresh(self):
        """Follow the present while the latest period is on screen and no one drags it."""
        if self.end is None and self.temp._drag_x0 is None and self.load_chart._drag_x0 is None:
            self.load(quiet=True)

    def _apply(self, d):
        bands = {b: d.get(b) or [] for b in ("sessions", "periods", "sleeps", "power")}
        of, now_, tb = d.get("temp_of"), d.get("now") or {}, d.get("tb")
        # what is usual for what the PC does now (the learned 5-95 % range)
        norm = rng = None
        bucket = ""
        if of and tb is not None:
            bucket = now_.get("workload") or "idle"
            rng = tb.get_range(bucket, f"{of}_temp")
            bucket = t(f"monitoring.learn.bucket.{bucket}").lower()
            if rng.is_usable:
                norm = (rng.p5, rng.p95, k("norm_line", p=PART[of], b=bucket))
            else:
                rng = None
        self.temp.set_series(d["series"], d["start"], d["end"], d["resolution"], norm=norm,
                             spikes=[(ts, v, of) for ts, v in d["temp_spikes"]["marks"]], **bands)
        self.load_chart.set_series(d["series"], d["start"], d["end"], d["resolution"],
                                   spikes=[(ts, v, "cpu") for ts, v in d["spikes"]["marks"]], **bands)
        for c in ("cpu", "gpu"):
            v = now_.get(f"{c}_temp")
            self.temp_pick.set_value(c, f"{v:.0f}°" if v is not None else k("no_sensor"))
        for c in ("cpu", "ram", "gpu"):
            v = now_.get(c)
            self.load_pick.set_value(c, f"{v:.0f}%" if v is not None else "")
        self._temp_figures(d, of, now_, rng, bucket)
        self._load_figures(d)

    def _temp_figures(self, d, of, now_, rng, bucket):
        put = self.temp_tiles.set
        if not of:
            for i, cap in enumerate((k("now"), t("activity.avg"), t("activity.max"), k("hot_moments"))):
                put(i, cap.upper(), "--", "", DIM)
            return
        st = d["stats"][of]
        v = now_.get(f"{of}_temp")
        cls = rng.classify_temp(v) if rng is not None and v is not None else "normal"
        put(0, (k("now") if now_.get("fresh") else k("last")).upper() + f" · {PART[of]}",
            f"{v:.0f} °C" if v is not None else "--",
            k("norm", lo=f"{rng.p5:.0f}", hi=f"{rng.p95:.0f}", b=bucket) if rng else k("norm_wait"), temp_color(cls))
        put(1, t("activity.avg").upper(), f"{_num(st['temp_avg'], 0)} °C",
            k("learned", v=f"{rng.mean:.0f}", s=f"{rng.sigma:.0f}") if rng else "")
        put(2, t("activity.max").upper(), f"{_num(st['temp_max'], 0)} °C",
            f"{fmt_moment(st['temp_max_ts'], d['resolution'])} · " + k("limit"),
            CRIT_C if st["temp_max"] >= 85 else TEXT)
        prev = (d.get("prev") or {}).get("temp_avg")
        diff = st["temp_avg"] - prev if prev is not None else None
        sub = (k("prev_none") if diff is None else k("prev_same") if abs(diff) < 0.5 else
               k("prev_up" if diff > 0 else "prev_down", v=_num(abs(diff), 0 if abs(diff) >= 10 else 1)))
        n = d["temp_spikes"]["n"]
        put(3, k("hot_moments").upper(), str(n), sub, WARN_C if n else OK_C)

    def _load_figures(self, d):
        put = self.load_tiles.set
        for i, c in enumerate(("cpu", "ram", "gpu")):
            st = d["stats"][c]
            cap = f"{PART[c]} · {t('activity.avg').upper()}"
            if st.get("has_data"):
                put(i, cap, f"{_num(st['avg'], 0)}%",
                    k("peak", v=_num(st["max"], 0), w=fmt_moment(st["max_ts"], d["resolution"])))
            else:
                put(i, cap, "--", t("activity.recorded_none"), DIM)
        rec = d["stats"]["cpu"].get("recorded_hours")
        put(3, k("jumps").upper(), str(d["spikes"]["n"]),
            k("recorded", v=fmt_short(rec * 60)) if rec else t("activity.recorded_none"))
