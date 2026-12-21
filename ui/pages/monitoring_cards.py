"""
ui/pages/monitoring_cards.py - the cards under the two charts (2026-12-18).

    HeadroomCard   how far each part is from its limit, now and at the worst
                   hour of the week: not one more chart, an answer to "am I safe"
    CalendarCard   the month as tiles; a click tells what that day was
    SidePanel      beside the calendar: what keeps putting this PC under load,
                   or the clicked day in detail. One place for both, so a
                   click never pushes the page down

Every number comes from core.monitor_facts on a worker thread.
"""
from __future__ import annotations

import calendar
import time
import tkinter as tk
from datetime import datetime

from utils.fonts import UI as _BODY, HDR as _HDR, HEAVY as _HEAVY
from utils.i18n import t
from ui import bg as _bg
from ui.components.fit import wrap_to_width
from ui.components.multi_timeline import SPIKE_COL
from ui.pages.activity_memory import ACCENT, GAME_COL, PANEL, WINE, _blend, _num, _sc, fmt_minutes, fmt_short
from ui.pages.monitoring_deck import (CRIT_C, DIM, MUTED, OK_C, PART, SOFT, TEXT, TILE, VIOLET, WARN_C, Tiles, card,
                                      head, k, link)

CAL_C = "#7c3aed"


def power(days: int) -> list:
    """Sleeps and shutdowns from the Windows log (worker thread)."""
    try:
        from core.power_timeline import spans
        now = time.time()
        return spans(now - days * 86400, now, days=days + 2)
    except Exception:
        return []


# ── headroom ──────────────────────────────────────────────────────────────────
def room_color(left: float) -> str:
    """left: the share of the limit that is still free."""
    return CRIT_C if left < 0.10 else WARN_C if left < 0.22 else OK_C


class HeadroomCard:

    def __init__(self, parent, app):
        from ui.components.arc_gauge import ArcGauge
        self.app = app
        self.frame = card(parent, "#14b8a6")
        head(self.frame, k("room_title"), "#5eead4", k("room_note"))
        row = tk.Frame(self.frame, bg=PANEL)
        row.pack(fill="x", padx=8, pady=(4, 0))
        self.g = {}
        for i, c in enumerate(("cpu", "ram", "gpu")):
            f = tk.Frame(row, bg=PANEL)
            f.grid(row=0, column=i, sticky="nsew")
            row.grid_columnconfigure(i, weight=1, uniform="g")
            a = ArcGauge(f, _sc(108), PANEL)
            a.cv.pack(pady=(2, 0))
            tk.Label(f, text=PART[c], font=(_HDR, 10, "bold"), bg=PANEL, fg=TEXT).pack()
            now = tk.Label(f, text="", font=(_BODY, 8), bg=PANEL, fg=SOFT)
            now.pack()
            worst = tk.Label(f, text="", font=(_BODY, 7), bg=PANEL, fg=DIM)
            worst.pack(fill="x")
            wrap_to_width(worst, f, pad=8)
            worst.config(justify="center")
            a.set(None, OK_C)                      # the empty ring until the first reading
            self.g[c] = (a, now, worst)
        foot = tk.Frame(self.frame, bg=PANEL)
        foot.pack(side="bottom", fill="x", padx=12, pady=(2, 8))
        link(foot, k("room_go") + "  ›", self._go, color="#5eead4").pack(side="right")
        self.line = tk.Label(foot, text="", font=(_BODY, 9), bg=PANEL, fg=SOFT, anchor="w")
        self.line.config(width=1, justify="left")      # the row decides the width, the text wraps
        self.line.pack(side="left", fill="x", expand=True)
        wrap_to_width(self.line, self.line, pad=6)
        self._least = "ram"

    def _go(self):
        if hasattr(self.app, "open_upgrade_readiness"):
            self.app.open_upgrade_readiness(self._least)

    def set(self, rows: list):
        least = None
        for r in rows or []:
            a, now, worst = self.g[r["part"]]
            v, lim = r["value"], r["limit"]
            unit = "°" if r["kind"] == "temp" else "%"
            if v is None:
                a.set(None, DIM, None, "--", "")
                continue
            left = max(0.0, lim - v)
            a.set(v / lim, room_color(left / lim), r["worst"] / lim if r["worst"] is not None else None,
                  f"{left:.0f}{unit}", k("room_left"))
            now.config(text=k("room_now_" + r["kind"], v=f"{v:.0f}", l=f"{lim:.0f}"))
            if r["worst"] is not None:
                worst.config(text=k("room_worst", v=f"{r['worst']:.0f}{unit}",
                                    w=f"{datetime.fromtimestamp(r['worst_ts']):%d.%m, %H:00}"))
            # the worst hour of the week decides, not the calm moment of looking
            top = max(r["worst"] or 0, v)
            low = (lim - top) / lim
            if least is None or low < least[0]:
                least = (low, r["part"], f"{top:.0f}" + (" °C" if r["kind"] == "temp" else "%"))
        if least:
            self._least = least[1]
            self.line.config(text=k("room_ok" if least[0] >= 0.22 else "room_least", p=PART[least[1]], v=least[2]))


# ── calendar ──────────────────────────────────────────────────────────────────
LEVEL = {"none": ("#0c1118", "#3f4c60"), "calm": ("#10291f", "#6ee7b7"), "some": ("#3a2a0a", "#fcd34d"),
         "many": ("#3f1218", "#fda4af")}


class CalendarCard:
    """One month. A tile's colour says how much broke the pattern that day; a
    violet dot marks a day with a game."""

    def __init__(self, parent, on_day):
        self.on_day = on_day
        n = datetime.now()
        self.year, self.mon = n.year, n.month
        self.first, self.last = (n.year, n.month), (n.year, n.month)
        self.sel = self.hot = None
        self.days = {}
        self.frame = card(parent, CAL_C)
        head(self.frame, k("cal_title"), "#a78bfa")
        nav = tk.Frame(self.frame, bg=PANEL)
        nav.pack(fill="x", padx=12, pady=(0, 2))
        self.prev_b = tk.Label(nav, text="◀", font=(_BODY, 9, "bold"), bg=PANEL, fg=MUTED, cursor="hand2", padx=4)
        self.prev_b.pack(side="left")
        self.next_b = tk.Label(nav, text="▶", font=(_BODY, 9, "bold"), bg=PANEL, fg=MUTED, cursor="hand2", padx=4)
        self.next_b.pack(side="right")
        self.name = tk.Label(nav, text="", font=(_BODY, 9, "bold"), bg=PANEL, fg=TEXT)
        self.name.pack(side="left", expand=True)
        self.prev_b.bind("<Button-1>", lambda e=None: self.move(-1))
        self.next_b.bind("<Button-1>", lambda e=None: self.move(1))
        self.cw, self.ch, self.top = _sc(37), _sc(25), _sc(17)
        self.cv = tk.Canvas(self.frame, width=7 * self.cw, height=self.top + 6 * self.ch, bg=PANEL,
                            highlightthickness=0)
        self.cv.pack(padx=12)
        self.cv.bind("<Motion>", lambda e=None: e and self._hover(self._at(e.x, e.y)))
        self.cv.bind("<Leave>", lambda e=None: self._hover(None))
        self.cv.bind("<Button-1>", self._click)
        lg = tk.Frame(self.frame, bg=PANEL)
        lg.pack(fill="x", padx=12, pady=(2, 8))
        for col, sign, text in [(LEVEL[lv][1], "■", k("cal_" + lv)) for lv in ("calm", "some", "many")] + [
                (GAME_COL, "●", k("lg_game"))]:
            tk.Label(lg, text=sign, font=(_BODY, 8), bg=PANEL, fg=col).pack(side="left")
            tk.Label(lg, text=text, font=(_BODY, 7), bg=PANEL, fg=MUTED).pack(side="left", padx=(1, 6))
        self.load()

    def move(self, step):
        y, m = self.year + (self.mon - 1 + step) // 12, (self.mon - 1 + step) % 12 + 1
        if self.first <= (y, m) <= self.last:
            self.year, self.mon = y, m
            if self.sel is not None:
                self.select(None)
            self.load()

    def load(self):
        y, m = self.year, self.mon

        def work():
            from core import monitor_facts as mf
            return mf.months_recorded(), mf.month(y, m, power(92))

        def done(r):
            if (y, m) == (self.year, self.mon):
                (self.first, self.last), self.days = r
                self.draw()
        _bg.run(self.frame, work, done, name="monitoring-month")
        self.days = {}
        self.draw()

    def cells(self) -> dict:
        """{day: (x, y)} of every tile."""
        lead, n = calendar.monthrange(self.year, self.mon)
        return {d: ((lead + d - 1) % 7 * self.cw, self.top + (lead + d - 1) // 7 * self.ch) for d in range(1, n + 1)}

    def _at(self, x, y):
        return next((d for d, (cx, cy) in self.cells().items()
                     if cx <= x < cx + self.cw - 3 and cy <= y < cy + self.ch - 3), None)

    def draw(self):
        cv = self.cv
        cv.delete("all")
        self.name.config(text=f"{k('months').split(',')[self.mon - 1]} {self.year}")
        self.prev_b.config(fg=SOFT if (self.year, self.mon) > self.first else "#273244")
        self.next_b.config(fg=SOFT if (self.year, self.mon) < self.last else "#273244")
        for i, nm in enumerate(t("monitoring.ui.weekdays").split(",")[:7]):
            cv.create_text(i * self.cw + self.cw / 2 - 1, 7, text=nm, font=(_BODY, 7), fill=DIM)
        n = datetime.now()
        for d, (x, y) in self.cells().items():
            info = self.days.get(d) or {}
            fill, fg = LEVEL[info.get("level", "none")]
            if d == self.hot and d != self.sel:
                fill = _blend("#ffffff", fill, 0.10)
            x1, y1 = x + self.cw - 4, y + self.ch - 4
            now = (n.year, n.month, n.day) == (self.year, self.mon, d)
            cv.create_rectangle(x, y, x1, y1, fill=fill,
                                outline="#f8fafc" if d == self.sel else VIOLET if now else fill)
            cv.create_text((x + x1) / 2, (y + y1) / 2, text=str(d), font=(_BODY, 8, "bold" if now else "normal"), fill=fg)
            if info.get("games"):
                cv.create_oval(x1 - 6, y + 3, x1 - 3, y + 6, fill=GAME_COL, outline="")

    def _hover(self, d):
        if d != self.hot:
            self.hot = d
            self.cv.config(cursor="hand2" if d else "")
            self.draw()

    def _click(self, e):
        d = self._at(e.x, e.y)
        if d:
            self.select(None if d == self.sel else d)

    def mark(self, d):
        """Show a day as chosen without opening it."""
        self.sel = d
        self.draw()

    def select(self, d):
        self.mark(d)
        self.on_day(None if d is None else (self.year, self.mon, d))


# ── beside the calendar ───────────────────────────────────────────────────────
class SidePanel:

    def __init__(self, parent, app, on_chart=None, on_games=None, on_back=None):
        self.app, self.on_chart, self.on_games, self.on_back = app, on_chart, on_games, on_back
        self.frame = card(parent, "#6366f1")
        self.body = tk.Frame(self.frame, bg=PANEL)
        self.body.pack(fill="both", expand=True)
        self._want = None
        self.rows = None
        self.show_repeats()

    def _clear(self):
        for w in self.body.winfo_children():
            w.destroy()

    # what keeps coming back
    def show_repeats(self):
        self._want = None
        if self.rows is None:
            def work():
                from core.monitor_facts import repeats
                return repeats()

            def done(r):
                self.rows = r
                if self._want is None:
                    self._repeats()
            _bg.run(self.frame, work, done, name="monitoring-repeats")
        self._repeats()

    def _repeats(self):
        self._clear()
        head(self.body, k("rep_title"), "#a5b4fc", t("monitoring.known.last_30"))
        if not self.rows:
            tk.Label(self.body, text=t("activity.loading") if self.rows is None else k("rep_none"), font=(_BODY, 9),
                     bg=PANEL, fg=MUTED, anchor="w").pack(fill="x", padx=12, pady=12)
            return
        tk.Label(self.body, text=k("rep_sub"), font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w").pack(fill="x", padx=12)
        most = max(r["minutes"] for r in self.rows) or 1
        for i, r in enumerate(self.rows, start=1):
            self._repeat_row(i, r, most)
        tk.Frame(self.body, bg=PANEL, height=10).pack()

    def _repeat_row(self, i, r, most):
        row = tk.Frame(self.body, bg=TILE)
        row.pack(fill="x", padx=12, pady=(6, 0))
        col = GAME_COL if r["game"] else SPIKE_COL
        tk.Frame(row, bg=col, width=3).pack(side="left", fill="y")
        tk.Label(row, text=str(i), font=(_HEAVY, 15), bg=TILE, fg=_blend(col, TEXT, 0.5), width=2).pack(side="left",
                                                                                                  padx=(4, 0))
        go = tk.Label(row, text=k("rep_game" if r["game"] else "rep_proc") + "  ›", font=(_BODY, 8, "bold"), bg=TILE,
                      fg="#93c5fd")
        go.pack(side="right", padx=10)
        mid = tk.Frame(row, bg=TILE)
        mid.pack(side="left", fill="x", expand=True, padx=(4, 0), pady=5)
        tk.Label(mid, text=r["name"], font=(_BODY, 10, "bold"), bg=TILE, fg=TEXT, anchor="w").pack(fill="x")
        txt = k("rep_line", n=r["times"], d=r["days"], t=fmt_minutes(r["minutes"]),
                h=f"{r['hour']:02d}:00" if r["hour"] is not None else "--")
        if r["peak"] >= 50:
            txt += " " + k("rep_press_" + r["press"], v=f"{r['peak']:.0f}")
        lb = tk.Label(mid, text=txt, font=(_BODY, 8), bg=TILE, fg=MUTED, anchor="w")
        lb.pack(fill="x")
        wrap_to_width(lb, mid)
        bar = tk.Frame(mid, bg="#1e2736", height=3)
        bar.pack(fill="x", pady=(3, 0))
        tk.Frame(bar, bg=col, height=3).place(x=0, y=0, relwidth=max(0.03, r["minutes"] / most), relheight=1)

        def click(e=None):
            if r["game"] and self.on_games:
                self.on_games()
            elif hasattr(self.app, "open_process_center"):
                self.app.open_process_center(r["name"])
        todo = [row]
        while todo:
            w = todo.pop()
            todo += w.winfo_children()
            w.config(cursor="hand2")
            w.bind("<Button-1>", click)
        row.bind("<Enter>", lambda e=None: go.config(fg="#ffffff"))
        row.bind("<Leave>", lambda e=None: go.config(fg="#93c5fd"))

    # one day
    def show_day(self, ymd):
        if ymd is None:
            self.show_repeats()
            return
        self._want = ymd

        def work():
            from core.monitor_facts import day
            return day(*ymd, power=power(92))

        def done(d):
            if self._want == ymd:
                self._day(ymd, d)
        _bg.run(self.frame, work, done, name="monitoring-day")

    def _day(self, ymd, d):
        self._clear()
        dt = datetime(*ymd)
        bg_c, fg_c = LEVEL[d["level"]]
        if d["level"] == "none":
            bg_c, fg_c = TILE, MUTED
        top = tk.Frame(self.body, bg=bg_c)
        top.pack(fill="x")
        link(top, "‹  " + k("rep_back"), self._back, color=fg_c, bg=bg_c).pack(side="right", padx=12)
        tk.Label(top, text=k("weekdays").split(",")[dt.weekday()], font=(_HDR, 13, "bold"), bg=bg_c,
                 fg="#f8fafc").pack(side="left", padx=(12, 6), pady=6)
        tk.Label(top, text=k("date").format(d=dt.day, m=k("months_gen").split(",")[dt.month - 1], y=dt.year),
                 font=(_BODY, 10), bg=bg_c, fg=SOFT).pack(side="left")
        tk.Label(top, text=k("day_" + d["level"]), font=(_BODY, 8, "bold"), bg=_blend(fg_c, bg_c, 0.22), fg=fg_c, padx=8,
                 pady=2).pack(side="left", padx=10)
        if not d["hours"]:
            tk.Label(self.body, text=k("day_empty"), font=(_BODY, 9), bg=PANEL, fg=MUTED, anchor="w", justify="left",
                     wraplength=_sc(460)).pack(fill="x", padx=12, pady=14)
            return
        tiles = Tiles(self.body, 4)
        tiles.set(0, t("activity.recorded").upper(), fmt_short(d["hours"] * 60),
                  k("day_sleep", v=_num(d["sleep_h"])) if d["sleep_h"] else "")
        for i, c in enumerate(("cpu", "ram", "gpu"), start=1):
            st = d["stats"][c]
            sub = k("peak", v=_num(st["max"], 0), w=f"{datetime.fromtimestamp(st['max_ts']):%H:%M}")
            if st.get("temp_max") is not None:
                sub += " · " + t("activity.temp_sub", v=_num(st["temp_max"], 0))
            tiles.set(i, f"{PART[c]} · {t('activity.avg').upper()}", f"{_num(st['avg'], 0)}%", sub, ACCENT[c])
        cols = tk.Frame(self.body, bg=PANEL)
        cols.pack(fill="x", padx=12)
        sides = []
        for i in range(2):
            cols.grid_columnconfigure(i, weight=1, uniform="d")
            f = tk.Frame(cols, bg=PANEL)
            f.grid(row=0, column=i, sticky="nsew", padx=(0, 8) if i == 0 else (8, 0))
            sides.append(f)
        self._list(sides[0], k("day_ran"), [(GAME_COL, n, fmt_minutes(m)) for n, m in d["games"][:4]]
                   + [(WINE, n, k("day_heavy")) for n in d["heavy"][:2]], k("day_ran_none"))
        odd = [(CRIT_C, k("day_crash"), f"{datetime.fromtimestamp(ts):%H:%M}") for ts in d["crashes"]]
        odd += [(SPIKE_COL, k("day_spike", p=PART.get(s["metric"], str(s["metric"]).upper()), v=f"{s['value'] or 0:.0f}",
                              b=f"{s['base'] or 0:.0f}"), f"{datetime.fromtimestamp(s['ts']):%H:%M}")
                for s in d["spikes"][:4]]
        odd += [("#a78bfa", k("day_update"), "") for _x in d["changes"][:1]]
        self._list(sides[1], k("day_odd"), odd[:4], k("day_odd_none"))
        foot = tk.Frame(self.body, bg=PANEL)
        foot.pack(fill="x", padx=12, pady=(6, 8))
        if self.on_chart:
            link(foot, k("day_chart") + "  ›", lambda: self.on_chart(d["start"], d["end"])).pack(side="left")
        if d["crashes"]:
            def why():
                from ui.components.shutdown_window import open_shutdowns
                open_shutdowns(self.frame.winfo_toplevel(), d["crashes"][-1])
            link(foot, t("activity.why_off") + "  ›", why, color="#fca5a5").pack(side="left", padx=(16, 0))

    def _list(self, parent, title, rows, none):
        tk.Label(parent, text=title.upper(), font=(_BODY, 7, "bold"), bg=PANEL, fg=MUTED, anchor="w").pack(fill="x")
        if not rows:
            tk.Label(parent, text=none, font=(_BODY, 9), bg=PANEL, fg=DIM, anchor="w").pack(fill="x", pady=(2, 0))
        for col, name, val in rows:
            r = tk.Frame(parent, bg=PANEL)
            r.pack(fill="x", pady=(2, 0))
            tk.Frame(r, bg=col, width=3, height=12).pack(side="left", padx=(0, 6))
            tk.Label(r, text=val, font=(_BODY, 8), bg=PANEL, fg=MUTED).pack(side="right")
            tk.Label(r, text=name, font=(_BODY, 9), bg=PANEL, fg=SOFT, anchor="w").pack(side="left", fill="x")

    def _back(self):
        if self.on_back:
            self.on_back()
        self.show_repeats()
