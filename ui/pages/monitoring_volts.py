"""
ui/pages/monitoring_volts.py - the power rails card of Monitoring & Learning (2026-12-18).

With readings: one compact row per rail with everything the three tall
columns showed (now, median, the learned band, the control limits, the
spread, the number of samples, unusual readings marked), on a chart of 24 h.

Without: Windows gives no voltages by itself, they come from
LibreHardwareMonitor. A button tries for real, right now, and says what it
found: not running, running without its web server, or answering without
voltages. The message stands above the button, the state below it, large.

Nothing is installed or started here: the try only asks 127.0.0.1.
"""
from __future__ import annotations

import tkinter as tk

from utils.fonts import UI as _BODY, MONO as _MONO, HDR as _HDR
from utils.i18n import t
from ui import bg as _bg
from ui.components.fit import wrap_to_width
from ui.pages.activity_memory import PANEL, _blend, _sc
from ui.pages.monitoring_deck import CRIT_C, DIM, MUTED, OK_C, SOFT, TEXT, TILE, WARN_C, card, head, k, link, soft_button

VOLT_C = "#8b5cf6"
SEV = {"ok": OK_C, "watch": OK_C, "warn": WARN_C, "crit": CRIT_C, "none": DIM}


def read_now() -> dict:
    """Ask the sensor programs now, past the 20 s memory of the last failure.
    (worker thread)"""
    from core import live_collector as lc
    lc._MB_CACHE_TS = 0.0
    return lc.fetch_mb_sensors(block=True)


def verdict(data: dict, state=None) -> dict:
    """{"ok", "reason", "volts"} of one try. reason: works, no_volts (a program
    answers but lists none), no_server (it runs, its web server is off), absent."""
    from core.voltage_analyzer import RAILS
    volts = {r: data.get(r.replace("mb_", ""), -1.0) for r in RAILS}
    volts = {r: v for r, v in volts.items() if isinstance(v, (int, float)) and v > 0}
    if volts:
        return {"ok": True, "reason": "works", "volts": volts}
    if data.get("answered"):
        return {"ok": False, "reason": "no_volts", "volts": {}}
    if state is None:
        from core.fan_sensors import diagnose
        state = diagnose(probe=lambda: data).get("state")
    return {"ok": False, "reason": "no_server" if state == "app_no_server" else "absent", "volts": {}}


class VoltsCard:

    def __init__(self, parent):
        self.frame = card(parent, VOLT_C)
        self.head = head(self.frame, t("monitoring.ui.volt_header"), _blend(VOLT_C, "#ffffff", 0.7))
        self.note = tk.Label(self.head, text="", font=(_BODY, 8), bg=PANEL, fg=DIM)
        self.note.pack(side="right")
        self.body = tk.Frame(self.frame, bg=PANEL)
        self.body.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        self.mode = None
        self.rows = {}
        self.busy = False
        self.last = None            # the last try's verdict
        self.refresh()

    # data
    def refresh(self):
        if self.busy:
            return

        def work():
            from core.voltage_analyzer import voltage_analyzer as va
            if not va.is_data_available():
                return None
            timeline, events = va.analyze_history(hours=24)
            return {"stats": va.get_rail_stats(), "timeline": timeline, "events": events, "n": va.snapshot_count()}

        def done(d):
            if d is None:
                self._empty()
            else:
                self._rails(d)
        _bg.run(self.frame, work, done, name="monitoring-volts")

    def _clear(self, mode):
        if self.mode == mode:
            return False
        self.mode = mode
        for w in self.body.winfo_children():
            w.destroy()
        return True

    # ── no readings ───────────────────────────────────────────────────────────
    def _empty(self):
        if not self._clear("empty"):
            return
        self.note.config(text="")
        self.msg = tk.Label(self.body, text="", font=(_BODY, 9), bg=PANEL, fg=WARN_C, justify="center")
        self.btn = soft_button(self.body, k("volt_try"), self.trial, VOLT_C)
        self.btn.pack(pady=(_sc(16), 6))
        self.state = tk.Label(self.body, text=k("volt_wait"), font=(_HDR, 17), bg=PANEL, fg=SOFT)
        self.state.pack()
        self.hint = tk.Label(self.body, text=k("volt_why"), font=(_BODY, 8), bg=PANEL, fg=MUTED, justify="center")
        self.hint.pack(fill="x", pady=(6, 0))
        wrap_to_width(self.msg, self.body, pad=10)
        wrap_to_width(self.hint, self.body, pad=10)
        self.msg.config(justify="center")
        self.hint.config(justify="center")
        self.more = None

    def trial(self):
        """Try to read the voltages once, now."""
        if self.busy:
            return
        self.busy = True
        self.msg.pack_forget()
        self.state.config(text=t("monitoring.ui.volt_initializing"), fg=_blend(VOLT_C, "#ffffff", 0.6))
        self._dots(0)

        def work():
            return verdict(read_now())

        def fail(e):
            print(f"[Monitoring] voltages: {e}")
            self._tried({"ok": False, "reason": "absent", "volts": {}})
        _bg.run(self.frame, work, self._tried, fail, name="monitoring-volts-try")

    def _dots(self, n):
        """Something moves while it waits, so a click does not look ignored."""
        if self.busy and self.frame.winfo_exists():
            self.state.config(text=t("monitoring.ui.volt_initializing").rstrip("….") + "." * (n % 3 + 1))
            self.frame.after(350, lambda: self._dots(n + 1))

    def _tried(self, v):
        self.busy = False
        self.last = v
        if v["ok"]:
            from core.voltage_analyzer import RAILS
            self.state.config(text=k("volt_ok"), fg=OK_C)
            self.hint.config(text="  ·  ".join(f"{RAILS[r]['label']} {x:.2f} V" for r, x in v["volts"].items())
                             + "\n" + k("volt_ok_sub"))
            return
        self.msg.config(text=k("volt_err_" + v["reason"]))
        self.msg.pack(before=self.btn, fill="x", pady=(8, 0))
        self.btn.pack_configure(pady=(8, 6))
        self.btn.config(text=k("volt_again"))
        self.state.config(text=k("volt_off"), fg=MUTED)
        self.hint.config(text=k("volt_fix_" + v["reason"]))
        if self.more is None and v["reason"] == "absent":
            def page():
                import webbrowser
                from ui.components.fan_rpm_guide import LHM_URL
                webbrowser.open(LHM_URL)
            self.more = link(self.body, k("volt_get") + "  ›", page, color=_blend(VOLT_C, "#ffffff", 0.6))
            self.more.pack(pady=(4, 0))

    # ── rails ─────────────────────────────────────────────────────────────────
    def _rails(self, d):
        from core.voltage_analyzer import RAILS
        self._clear("rails")
        self.note.config(text=k("volt_n", n=f"{d['n']:,}".replace(",", " ")))
        shown = [r for r in RAILS if (d["stats"].get(r) and d["stats"][r].has_data)]
        if list(self.rows) != shown or not self.body.winfo_children():
            for w in self.body.winfo_children():
                w.destroy()
            self.rows = {r: self._rail_row(r, RAILS[r]) for r in shown}
            self.foot = tk.Label(self.body, text="", font=(_BODY, 8), bg=PANEL, fg=MUTED, anchor="w")
            self.foot.pack(fill="x", pady=(6, 0))
        for r, (cv, big, sub, badge) in self.rows.items():
            s = d["stats"][r]
            pts = [(p.get("ts"), p.get(r)) for p in d["timeline"]]
            pts = [(a, float(b)) for a, b in pts if a and b and b > 0]
            big.config(text=f"{pts[-1][1]:.2f} V" if pts else f"{s.median:.2f} V")
            sub.config(text=k("volt_row", m=f"{s.median:.3f}", s=f"{s.mad:.3f}", a=f"{s.lcl:.2f}", b=f"{s.ucl:.2f}",
                              n=s.n))
            sev = s.health_label()[1]
            badge.config(text=k("volt_odd", n=s.anomaly_count) if s.anomaly_count else
                         k("volt_fine") if sev != "none" else t("monitoring.learn.learning"), fg=SEV[sev])
            cv.bind("<Configure>", lambda e=None, c=cv, p=pts, s=s: draw_rail(c, p, s))
            draw_rail(cv, pts, s)
        bad = [e for e in d["events"] if not e.suppressed and e.severity in ("critical", "warning")]
        self.foot.config(text=k("volt_bad", n=len(bad)) if bad else t("monitoring.ui.rails_ok"),
                         fg=WARN_C if bad else OK_C)

    def _rail_row(self, key, meta):
        f = tk.Frame(self.body, bg=TILE)
        f.pack(fill="x", pady=(5, 0))
        tk.Frame(f, bg=meta["color"], width=3).pack(side="left", fill="y")
        left = tk.Frame(f, bg=TILE, width=_sc(74), height=_sc(40))
        left.pack(side="left", padx=(8, 0))
        left.pack_propagate(False)
        tk.Label(left, text=meta["label"], font=(_BODY, 8, "bold"), bg=TILE, fg=MUTED, anchor="w").pack(fill="x")
        big = tk.Label(left, text="--", font=(_HDR, 12), bg=TILE, fg=TEXT, anchor="w")
        big.pack(fill="x")
        mid = tk.Frame(f, bg=TILE)
        mid.pack(side="left", fill="both", expand=True, padx=8, pady=4)
        cv = tk.Canvas(mid, height=_sc(24), width=80, bg=TILE, highlightthickness=0)
        cv.pack(fill="x")
        line = tk.Frame(mid, bg=TILE)
        line.pack(fill="x")
        badge = tk.Label(line, text="", font=(_BODY, 7, "bold"), bg=TILE, fg=OK_C)
        badge.pack(side="right")
        sub = tk.Label(line, text="", font=(_MONO, 7), bg=TILE, fg=DIM, anchor="w")
        sub.pack(side="left")
        return cv, big, sub, badge


def draw_rail(cv, pts, s) -> None:
    """24 h of one rail: the learned band, the limits, the line, the odd readings."""
    if not cv.winfo_exists():
        return
    cv.delete("all")
    w, h = max(cv.winfo_width(), 60), max(cv.winfo_height(), 16)
    if len(pts) < 2:
        cv.create_text(w / 2, h / 2, text=t("monitoring.ui.not_enough"), font=(_BODY, 7), fill=DIM)
        return
    lo = min(min(v for _t, v in pts), s.lcl)
    hi = max(max(v for _t, v in pts), s.ucl)
    pad = (hi - lo or 0.02) * 0.1
    lo, hi = lo - pad, hi + pad
    t0, t1 = pts[0][0], pts[-1][0]

    def y(v):
        return 1 + (h - 2) * (1 - (v - lo) / (hi - lo))

    def x(ts):
        return 2 + (w - 4) * (ts - t0) / max(t1 - t0, 1)
    a, b = s.normal_band
    cv.create_rectangle(0, y(b), w, y(a), fill=_blend("#34d399", TILE, 0.14), outline="")
    for v in (s.ucl, s.lcl):
        cv.create_line(0, y(v), w, y(v), fill=_blend(CRIT_C, TILE, 0.5), dash=(3, 4))
    seg = [pts[0]]
    for p in pts[1:] + [None]:
        # a pause of the program is a gap, not a straight line through it
        if p is None or p[0] - seg[-1][0] > 1800:
            if len(seg) > 1:
                cv.create_line([c for q in seg for c in (x(q[0]), y(q[1]))], fill="#a78bfa", width=1.5)
            seg = []
        if p is not None:
            seg.append(p)
    for ts, v in pts:
        z = abs(s.modified_z(v))
        if z > 2.5:
            cv.create_oval(x(ts) - 2, y(v) - 2, x(ts) + 2, y(v) + 2, fill=CRIT_C if z > 3.5 else WARN_C, outline="")
