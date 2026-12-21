"""
ui/pages/monitoring_stability.py - the Stability view of Monitoring & Learning (2026-12-18).

Marcin asked for a much bigger one, on four questions:

    how is this PC overall          the health score, a click opens the full report
    did it go out on its own        sudden shutdowns of 60 days on one strip
    is Windows up to date           what was installed, what waits
    does the firewall stand guard   for each kind of network

Sudden shutdowns are counted strictly: a start without a clean shutdown whose
record says Windows was already closing is the power strip, not a fault. It
is said beside the number and never added to it (core/shutdown_story.py).

Windows Update and the firewall are read (core/windows_care.py) and opened in
Windows on a click. Nothing is changed from here.
"""
from __future__ import annotations

import os
import subprocess
import time
import tkinter as tk
from datetime import datetime

from utils.fonts import UI as _BODY, MONO as _MONO, HDR as _HDR
from utils.i18n import t
from ui import bg as _bg
from ui.components.fit import wrap_to_width
from ui.pages.activity_memory import _blend, _sc
from ui.pages.monitoring_deck import CRIT_C, OK_C, VIOLET, WARN_C, side_by_side

PANEL = "#0c1018"
CARD = "#10151e"
EDGE = "#1e293b"
TEXT = "#e2e8f0"
SOFT = "#c4cfdf"
MUTED = "#8d97a8"
DIM = "#74839a"
DAYS = 60
KINDS = ("private", "public", "domain")


def c(key, **kw) -> str:
    return t("monitoring.care." + key, **kw)


def _lang() -> str:
    from utils.i18n import get_lang
    return "en" if get_lang() == "en" else "pl"


# ── what is read, on a worker thread ──────────────────────────────────────────
def read_shutdowns(days: int = DAYS) -> dict:
    """{"counted": [stories], "closing": n, "ok": the log could be read}."""
    from core.shutdown_story import stories, tell
    items = stories(days)
    if items is None:
        return {"ok": False, "counted": [], "closing": 0}
    lang = _lang()
    counted = [dict(s, told=tell(s, lang)) for s in items if s["kind"] != "closing"]
    return {"ok": True, "counted": counted, "closing": sum(s["kind"] == "closing" for s in items)}


def read_health() -> dict:
    from core.health_score import cached_score, verdict
    scored = cached_score() or {}
    total = scored.get("total")
    return {"total": total, "verdict": verdict(total), "ignored": len(scored.get("ignored") or [])}


# ── doors to Windows ──────────────────────────────────────────────────────────
def open_system_log():
    """Event Viewer on the System log, only the entries about starts, stops
    and crashes of the last 60 days."""
    q = ("*[System[(EventID=41 or EventID=6008 or EventID=1001 or EventID=1074 or EventID=6005 or EventID=6006) "
         f"and TimeCreated[timediff(@SystemTime) <= {DAYS * 86400000}]]]")
    _start([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "eventvwr.exe"), "/c:System", f"/f:{q}"])


def open_reliability():
    """Windows' own reliability monitor: a day by day chart of crashes."""
    _start([os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "perfmon.exe"), "/rel"])


def open_updates():
    _uri("ms-settings:windowsupdate")


def open_firewall():
    _uri("windowsdefender://network")


def _start(cmd):
    try:
        subprocess.Popen(cmd)
    except OSError:
        try:
            os.startfile(cmd[0])          # Event Viewer can ask for more rights
        except OSError as e:
            print(f"[Monitoring] {cmd[0]}: {e}")


def _uri(uri):
    try:
        os.startfile(uri)
    except OSError as e:
        print(f"[Monitoring] {uri}: {e}")


# ── parts ─────────────────────────────────────────────────────────────────────
def light_up(box, accent, click=None, skip=()):
    """The whole card answers the mouse: edge and background light up, a click
    anywhere on it does click(). skip: widgets with a click of their own."""
    rest, hot = CARD, _blend(accent, CARD, 0.09)
    todo, all_ = [box], []
    while todo:
        w = todo.pop()
        if w in skip:
            continue
        all_.append(w)
        todo += w.winfo_children()
    paint = [w for w in all_ if str(w.cget("bg")) == rest]

    def on(_=None):
        box.config(highlightbackground=accent)
        for w in paint:
            w.config(bg=hot)

    def off(_=None):
        # moving onto a child is not leaving the card
        x, y = box.winfo_pointerxy()
        if box.winfo_rootx() <= x < box.winfo_rootx() + box.winfo_width() and \
                box.winfo_rooty() <= y < box.winfo_rooty() + box.winfo_height():
            return
        box.config(highlightbackground=EDGE)
        for w in paint:
            w.config(bg=rest)
    for w in all_:
        w.bind("<Enter>", on, add="+")
        w.bind("<Leave>", off, add="+")
        if click is not None:
            w.config(cursor="hand2")
            w.bind("<Button-1>", lambda e=None: click())


def _card(parent, title, accent="#a5f3fc"):
    box = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    top = tk.Frame(box, bg=CARD)
    top.pack(fill="x", padx=14, pady=(9, 2))
    tk.Label(top, text=title, font=(_HDR, 10, "bold"), bg=CARD, fg=accent).pack(side="left")
    return box, top


def _badge(parent, text, color):
    return tk.Label(parent, text=text, font=(_BODY, 8, "bold"), bg=_blend(color, CARD, 0.18), fg=_blend(color, "#ffffff", 0.7),
                    padx=9, pady=2)


def _ago(ts) -> str:
    """"dziś 07:06", "wczoraj 19:58", "12.12.2026"."""
    if not ts:
        return "--"
    d = datetime.fromtimestamp(ts)
    n = (datetime.now().date() - d.date()).days
    return c("today", h=f"{d:%H:%M}") if n == 0 else c("yesterday", h=f"{d:%H:%M}") if n == 1 else f"{d:%d.%m.%Y}"


# ── the view ──────────────────────────────────────────────────────────────────
class StabilityView:

    def __init__(self, parent, stab: dict, app=None):
        self.app, self.stab = app, stab or {}
        self.root = tk.Frame(parent, bg=PANEL)
        self.root.pack(fill="x")
        self._top()
        self._shutdowns()
        row = tk.Frame(self.root, bg=PANEL)
        row.pack(fill="x", pady=(8, 0))
        self.upd, self.upd_top = _card(row, c("upd_title"), "#93c5fd")
        self.fw, self.fw_top = _card(row, c("fw_title"), "#86efac")
        side_by_side(row, self.upd, self.fw)
        self._wait(self.upd)
        self.upd_parts, self.upd_done = [], False
        self._wait(self.fw)
        self._changes()

        def facts():
            from core.windows_care import updates
            return updates()

        def quick():
            from core.windows_care import known_updates
            return known_updates()

        def guard():
            from core.windows_care import firewall
            return firewall()
        _bg.run(self.root, read_shutdowns, self._set_shutdowns, name="stab-shutdowns")
        _bg.run(self.root, read_health, self._set_health, name="stab-health")
        _bg.run(self.root, quick, self._set_updates, name="stab-updates-known")
        _bg.run(self.root, facts, self._set_updates, name="stab-updates")
        _bg.run(self.root, guard, self._set_firewall, name="stab-firewall")

    def _wait(self, box):
        lb = tk.Label(box, text=c("reading"), font=(_BODY, 9), bg=CARD, fg=DIM, anchor="w")
        lb.pack(fill="x", padx=14, pady=(4, 12))
        box.wait = lb

    # general health, top right
    def _top(self):
        row = tk.Frame(self.root, bg=PANEL)
        row.pack(fill="x", pady=(0, 8))
        self.health = h = tk.Frame(row, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        h.pack(side="right")
        line = tk.Frame(h, bg=CARD)
        line.pack(fill="x", padx=12, pady=(6, 2))
        tk.Label(line, text=c("health"), font=(_BODY, 8, "bold"), bg=CARD, fg=MUTED).pack(side="left")
        self.h_val = tk.Label(line, text="…", font=(_HDR, 12, "bold"), bg=CARD, fg=TEXT)
        self.h_val.pack(side="left", padx=(8, 6))
        self.h_word = tk.Label(line, text="", font=(_BODY, 9), bg=CARD, fg=SOFT)
        self.h_word.pack(side="left")
        tk.Label(line, text="›", font=(_HDR, 12), bg=CARD, fg=VIOLET).pack(side="right", padx=(16, 0))
        self.h_bar = tk.Canvas(h, width=_sc(250), height=6, bg="#1b2230", highlightthickness=0)
        self.h_bar.pack(padx=12, pady=(0, 8))

        def report():
            if hasattr(self.app, "_open_page_fresh"):
                self.app._open_page_fresh("health_report")
        light_up(h, VIOLET, report)
        left = tk.Frame(row, bg=PANEL)
        left.pack(side="left", fill="x", expand=True, padx=(2, 12))
        tk.Label(left, text=t("monitoring.known.stab_title"), font=(_HDR, 11, "bold"), bg=PANEL, fg="#a5f3fc",
                 anchor="w").pack(fill="x")
        s = self.stab
        txt = (t("monitoring.known.stab_empty") if "error" in s else
               f"{t('monitoring.known.last_n', n=s.get('days', 14))}: "
               + t("monitoring.known.stab_sleep", n=s.get("sleeps", 0), h=f"{s.get('sleep_hours') or 0:.0f}",
                   o=s.get("offs", 0)))
        lb = tk.Label(left, text=txt, font=(_BODY, 9), bg=PANEL, fg=MUTED, anchor="w", justify="left")
        lb.pack(fill="x", pady=(2, 0))
        wrap_to_width(lb, left)

    def _set_health(self, d):
        v = d["total"]
        if v is None:
            self.h_val.config(text="--")
            return
        col = OK_C if v >= 75 else WARN_C if v >= 55 else CRIT_C
        self.h_val.config(text=f"{v}/100", fg=_blend(col, "#ffffff", 0.75))
        word = c("v_" + d["verdict"])
        if d.get("ignored"):                # the score went up by a decision, not by a repair
            from ui.components.finding_window import count_text
            word += " · " + count_text(d["ignored"])
        self.h_word.config(text=word)
        self.h_bar.delete("all")
        self.h_bar.create_rectangle(0, 0, int(int(self.h_bar.cget("width")) * v / 100), 6, fill=col, outline="")

    # sudden shutdowns
    def _shutdowns(self):
        self.sd, self.sd_top = _card(self.root, c("sd_title"), "#fca5a5")
        self.sd.pack(fill="x")
        self._wait(self.sd)

    def _set_shutdowns(self, d):
        self.sd.wait.destroy()
        items = d["counted"]
        n = len(items)
        recent = sum(s["boot"] >= time.time() - 14 * 86400 for s in items)
        col = OK_C if not n else CRIT_C if recent >= 3 else WARN_C
        if not d["ok"]:
            tk.Label(self.sd, text=t("monitoring.known.stab_empty"), font=(_BODY, 9), bg=CARD, fg=DIM,
                     anchor="w").pack(fill="x", padx=14, pady=(2, 12))
            return
        _badge(self.sd_top, c("sd_none") if not n else c("sd_n", n=n), col).pack(side="left", padx=12)
        tk.Label(self.sd_top, text=c("sd_days", n=DAYS), font=(_BODY, 8), bg=CARD, fg=DIM).pack(side="right")
        self._strip(self.sd, items)
        low = tk.Frame(self.sd, bg=CARD)
        low.pack(fill="x", padx=14, pady=(4, 10))
        btns = tk.Frame(low, bg=CARD)
        btns.pack(side="right", anchor="s")
        for text, cmd in ((c("sd_log"), open_system_log), (c("sd_rel"), open_reliability)):
            b = tk.Label(btns, text=text, font=(_BODY, 9, "bold"), bg="#1a2233", fg=SOFT, padx=12, pady=5, cursor="hand2")
            b.pack(side="left", padx=(8, 0))
            b.bind("<Button-1>", lambda e=None, f=cmd: f())
            b.bind("<Enter>", lambda e=None, w=b: w.config(bg="#26324a", fg="#ffffff"))
            b.bind("<Leave>", lambda e=None, w=b: w.config(bg="#1a2233", fg=SOFT))
        left = tk.Frame(low, bg=CARD)
        left.pack(side="left", fill="x", expand=True)
        for s in items[:3]:
            row = tk.Label(left, text=f"{s['told']['when']}   {s['told']['head']}  ›", font=(_BODY, 9), bg=CARD, fg=TEXT,
                           anchor="w", cursor="hand2")
            row.pack(fill="x", pady=(1, 0))

            def why(e=None, boot=s["boot"]):
                from ui.components.shutdown_window import open_shutdowns
                open_shutdowns(self.root.winfo_toplevel(), boot)
            row.bind("<Button-1>", why)
            row.bind("<Enter>", lambda e=None, w=row: w.config(fg="#93c5fd"))
            row.bind("<Leave>", lambda e=None, w=row: w.config(fg=TEXT))
        note = c("sd_closing", n=d["closing"]) if d["closing"] else "" if n else c("sd_good")
        if note:
            lb = tk.Label(left, text=note, font=(_BODY, 8), bg=CARD, fg=MUTED, anchor="w", justify="left")
            lb.pack(fill="x", pady=(3, 0))
            wrap_to_width(lb, left)

    def _strip(self, parent, items):
        """60 days as one bar: green, with a red mark where it went out."""
        cv = tk.Canvas(parent, height=12, bg=CARD, highlightthickness=0)
        cv.pack(fill="x", padx=14, pady=(4, 0))
        now = time.time()
        marks = [1 - (now - s["boot"]) / (DAYS * 86400) for s in items]

        def draw(e=None):
            cv.delete("all")
            w = max(cv.winfo_width(), 60)
            gap = w / DAYS
            for i in range(DAYS):
                hit = any(i <= m * DAYS < i + 1 for m in marks)
                cv.create_rectangle(i * gap + 1, 0 if hit else 3, (i + 1) * gap - 1, 12 if hit else 9,
                                    fill=CRIT_C if hit else _blend(OK_C, CARD, 0.38), outline="")
        cv.bind("<Configure>", draw)

    # Windows Update
    def _set_updates(self, u):
        """Twice: first what Windows knows at once ("asking"), then all of it."""
        if u is None or (u["state"] == "asking" and self.upd_done):
            return
        st = u["state"]
        self.upd_done = st != "asking"
        for w in (self.upd.wait, *self.upd_parts):
            w.destroy()
        col = {"ok": OK_C, "waiting": WARN_C, "restart": WARN_C, "old": WARN_C}.get(st, DIM)
        box = tk.Frame(self.upd, bg=CARD)
        box.pack(fill="both", expand=True, padx=14, pady=(2, 10))
        self.upd_parts = [box]
        if self.upd_done:
            badge = _badge(self.upd_top, c("upd_" + st), col)
            badge.pack(side="right")
            self.upd_parts.append(badge)
        self._pair(box, c("upd_checked"), _ago(u["checked"]))
        self._pair(box, c("upd_last"), _ago(u["last_ts"]), u["last"] or "")
        self._pair(box, c("upd_waits"), c("reading") if not self.upd_done else c("nothing") if not u["waiting"] else str(len(u["waiting"])),
                   "\n".join(u["waiting"][:2]))
        tk.Label(box, text=c("upd_open") + "  ›", font=(_BODY, 8, "bold"), bg=CARD, fg="#93c5fd", anchor="w").pack(
            side="bottom", fill="x", pady=(6, 0))
        light_up(self.upd, "#3b82f6", open_updates)

    def _pair(self, parent, name, value, under=""):
        row = tk.Frame(parent, bg=CARD)
        row.pack(fill="x", pady=(3, 0))
        tk.Label(row, text=name, font=(_BODY, 9), bg=CARD, fg=MUTED, anchor="w").pack(side="left")
        tk.Label(row, text=value, font=(_BODY, 9, "bold"), bg=CARD, fg=TEXT).pack(side="right")
        if under:
            lb = tk.Label(parent, text=under, font=(_BODY, 8), bg=CARD, fg=DIM, anchor="w", justify="left")
            lb.pack(fill="x")
            wrap_to_width(lb, parent)

    # firewall
    def _set_firewall(self, f):
        self.fw.wait.destroy()
        st = f["state"]
        col = {"on": OK_C, "other": OK_C, "part": WARN_C, "off": CRIT_C}.get(st, DIM)
        _badge(self.fw_top, c("fw_" + st), col).pack(side="right")
        box = tk.Frame(self.fw, bg=CARD)
        box.pack(fill="both", expand=True, padx=14, pady=(2, 10))
        for kind in KINDS:
            v = f["profiles"].get(kind)
            row = tk.Frame(box, bg=CARD)
            row.pack(fill="x", pady=(3, 0))
            dot = OK_C if v else DIM if v is None or st == "other" or kind == "domain" else CRIT_C
            tk.Label(row, text="●", font=(_BODY, 9), bg=CARD, fg=dot).pack(side="left")
            tk.Label(row, text=c("net_" + kind), font=(_BODY, 9), bg=CARD, fg=SOFT).pack(side="left", padx=(4, 0))
            if f["now"] == kind:
                tk.Label(row, text=c("net_now"), font=(_BODY, 7, "bold"), bg="#1e293b", fg="#93c5fd", padx=6).pack(
                    side="left", padx=8)
            tk.Label(row, text=c("is_on") if v else c("unknown") if v is None else c("is_off"), font=(_BODY, 9, "bold"),
                     bg=CARD, fg=TEXT if v else dot).pack(side="right")
        here = f["now"] or "private"
        if f["profiles"].get(here) is False:       # switched off here: its settings do nothing
            if st != "other":
                self._pair(box, c("fw_in"), c("fw_in_none"))
        else:
            self._pair(box, c("fw_in"), c("fw_in_yes") if f["blocks"].get(here) else c("fw_in_no"))
            self._pair(box, c("fw_tell"), c("yes") if f["tells"].get(here) else c("no"))
        if st in ("off", "part", "other"):
            lb = tk.Label(box, text=c("fw_say_" + st), font=(_BODY, 8), bg=CARD, fg=MUTED if st == "other" else col,
                          anchor="w", justify="left")
            lb.pack(fill="x", pady=(4, 0))
            wrap_to_width(lb, box)
        tk.Label(box, text=c("fw_open") + "  ›", font=(_BODY, 8, "bold"), bg=CARD, fg="#93c5fd", anchor="w").pack(
            side="bottom", fill="x", pady=(6, 0))
        light_up(self.fw, "#22c55e", open_firewall)

    # what changed in Windows lately
    def _changes(self):
        ch = self.stab.get("changes") or []
        if "error" in self.stab:
            return
        box = tk.Frame(self.root, bg=PANEL)
        box.pack(fill="x", pady=(8, 0))
        tk.Label(box, text=c("changes"), font=(_BODY, 7, "bold"), bg=PANEL, fg=MUTED).pack(side="left", anchor="n", pady=1)
        txt = ("\n".join(f"{datetime.fromtimestamp(x['ts']):%d.%m}  {x['text']}" for x in ch[:3])
               or t("monitoring.known.stab_no_changes"))
        lb = tk.Label(box, text=txt, font=(_BODY, 8), bg=PANEL, fg="#c4b5fd" if ch else DIM, anchor="w", justify="left")
        lb.pack(side="left", padx=(10, 0))
