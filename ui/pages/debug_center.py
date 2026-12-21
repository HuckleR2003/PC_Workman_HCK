"""
ui/pages/debug_center.py - the Debug centre (2.0.0, 2026-12-19).

For the author and the testers: pick some trouble, say how bad and how long,
and watch what PC Workman would say about it, when, and what it kept to itself.
Everything here is made up and labelled so; it runs in a second process with a
data folder of its own (core/simulation.py). The only switch that reaches real
hardware is fan control, and it is off in a fresh installation.

The PIN keeps a curious click out. It is a door, not a lock: this program is
open source.
"""
from __future__ import annotations

import hashlib
import os
import time
import tkinter as tk

from core import simulation as sim
from ui import bg
from ui.components import app_icons as ic, soft_tile as st
from ui.components.fit import wrap_to_width
from ui.components.slim_scroll import SlimScroll
from utils.fonts import HDR as _HDR, HEAVY as _HEAVY, UI as _BODY

BG, CARD, EDGE, DEEP = "#0a0e14", "#101624", "#1d2738", "#0b101a"
TXT, READ, SOFT = "#f1f5f9", "#a9b7ca", "#8fa0b8"
OK, WARN, BAD, PINK = "#22c55e", "#f59e0b", "#f87171", "#e879f9"
_SALT, _PIN = b"pcworkman-debug-centre", "05997651384d561881ab9b04afa226457ffde5784fcbc5934052bd4ff74a86ff"
LOOK = {"cpu_hot": ("thermo", "#ef4444"), "gpu_hot": ("gpu", "#f97316"), "power": ("bolt", "#facc15"), "volt": ("plug", "#38bdf8"),
        "storm": ("pulse", "#a78bfa"), "ram": ("ram", "#f59e0b"), "busy": ("processes", "#3b82f6"), "impostor": ("user", "#e879f9")}
_keep = {"open": False, "pick": "cpu_hot", "minutes": 15, "peak": {}, "run": None, "shown": None, "chat": False}


def _t(pl, en):
    from utils.i18n import get_lang
    return pl if get_lang() == "pl" else en


def _lang():
    from utils.i18n import get_lang
    return get_lang()


def pin_ok(text: str) -> bool:
    import hmac
    got = hashlib.pbkdf2_hmac("sha256", text.strip().encode(), _SALT, 120000).hex()
    return hmac.compare_digest(got, _PIN)


def prefs_path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "debug_center.json")


def _name(s):
    return sim.SCENARIOS[s][_lang() if _lang() == "pl" else "en"][0]


def _clock(sec):
    return f"{int(sec) // 60}:{int(sec) % 60:02d}"


def build(app) -> None:
    root = tk.Frame(app.content_area, bg=BG)
    root.pack(fill="both", expand=True)
    _Page(app, root) if _keep["open"] else _Door(app, root)


class _Door:
    def __init__(self, app, root):
        self.app, self.root = app, root
        box = tk.Frame(root, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        box.place(relx=0.5, rely=0.42, anchor="center")
        pad = tk.Frame(box, bg=CARD)
        pad.pack(padx=34, pady=26)
        img = ic.photo(root, ("glow", 64, PINK, "flask", False), lambda: ic.glow("flask", 64, PINK))
        if img is not None:
            tk.Label(pad, image=img, bg=CARD).pack()
        tk.Label(pad, text=_t("Centrum Debugowania", "Debug centre"), font=(_HDR, 14, "bold"), bg=CARD, fg=TXT).pack(pady=(8, 2))
        tk.Label(pad, text=_t("Miejsce dla autora i testerów. Wpisz PIN.", "For the author and the testers. Enter the PIN."),
                 font=(_BODY, 9), bg=CARD, fg=SOFT).pack()
        self.entry = tk.Entry(pad, show="•", font=(_HDR, 14, "bold"), width=10, justify="center", bg=DEEP, fg=TXT,
                              insertbackground=TXT, relief="flat", highlightthickness=1, highlightbackground=EDGE, highlightcolor=PINK)
        self.entry.pack(pady=(14, 10), ipady=5)
        st.PillButton(pad, _t("Wejdź", "Enter"), "#86198f", PINK, command=self.enter, height=32, pad=44).pack()
        self.say = tk.Label(pad, text=" ", font=(_BODY, 8), bg=CARD, fg=BAD)
        self.say.pack(pady=(8, 0))
        self.entry.bind("<Return>", lambda e=None: self.enter())
        self.entry.focus_set()

    def enter(self):
        if pin_ok(self.entry.get()):
            _keep["open"] = True
            self.root.destroy()
            build(self.app)
        else:
            self.entry.delete(0, "end")
            self.say.config(text=_t("To nie ten PIN.", "Not this PIN."))


class _Peak(tk.Canvas):
    """The slider of how bad it gets."""

    def __init__(self, parent, lo, hi, value, unit, color, on_change):
        super().__init__(parent, height=40, bg=CARD, highlightthickness=0, cursor="hand2")
        self.lo, self.hi, self.value, self.unit, self.color, self.on_change = lo, hi, value, unit, color, on_change
        for ev in ("<Button-1>", "<B1-Motion>"):
            self.bind(ev, self._move)
        self.bind("<Configure>", lambda e=None: self.draw())

    def _move(self, e):
        x = max(0.0, min(1.0, (e.x - 9) / max(1, self.winfo_width() - 18)))
        v = self.lo + (self.hi - self.lo) * x
        self.value = round(v, 1) if self.hi < 20 else round(v)
        self.draw()
        self.on_change(self.value)

    def draw(self):
        self.delete("all")
        w = self.winfo_width()
        x = 9 + (w - 18) * (self.value - self.lo) / (self.hi - self.lo)
        self.create_line(9, 28, w - 9, 28, fill="#1c2536", width=6, capstyle="round")
        self.create_line(9, 28, x, 28, fill=self.color, width=6, capstyle="round")
        self.create_oval(x - 7, 21, x + 7, 35, fill="#f8fafc", outline=self.color, width=2)
        self.create_text(9, 8, text=_t("Szczyt", "Peak"), font=(_BODY, 8), fill=SOFT, anchor="w")
        self.create_text(w - 9, 8, text=f"{self.value:g} {self.unit}", font=(_HDR, 10, "bold"), fill=TXT, anchor="e")


class _Chart(tk.Canvas):
    """The made-up reading, the limits, and a numbered dot where the program spoke."""

    def __init__(self, parent):
        super().__init__(parent, bg=DEEP, highlightthickness=1, highlightbackground=EDGE, height=200)
        self.data = None
        self.bind("<Configure>", lambda e=None: self.draw())

    def show(self, data):
        self.data = data
        self.draw()

    def draw(self):
        self.delete("all")
        w, h, d = self.winfo_width(), self.winfo_height(), self.data
        if w < 80:
            return
        self.create_text(w - 12, 12, text=_t("SYMULACJA", "SIMULATION"), font=(_HEAVY, 11, "bold"), fill=PINK, anchor="ne")
        if not d or not d["samples"]:
            text = _t("Wybierz kłopot po lewej i uruchom.", "Pick some trouble on the left and start.")
            if d and d["scenario"] == "impostor":
                text = _t("Tu nie ma odczytów: prawdziwy, nieszkodliwy proces działa pod cudzą nazwą.", "No readings here: a real, harmless process runs under another name.")
            self.create_text(w / 2, h / 2, text=text, font=(_BODY, 9), fill=SOFT, width=w - 60)
            return
        sc = sim.SCENARIOS[d["scenario"]]
        col, unit, color = sc["col"], sc["unit"], LOOK[d["scenario"]][1]
        l, r, t, b = 46, w - 14, 34, h - 24
        total = d["minutes"] * 60
        vals = [s[col] for s in d["samples"]]
        lo, hi = min(vals + list(sc["lines"])), max(vals + list(sc["lines"]))
        pad = max((hi - lo) * 0.12, 0.2)
        lo, hi = lo - pad, hi + pad
        X = lambda s: l + (r - l) * s / total
        Y = lambda v: b - (b - t) * (v - lo) / (hi - lo)
        for i in range(4):
            v = lo + (hi - lo) * (i + 0.5) / 4
            self.create_line(l, Y(v), r, Y(v), fill="#141c2b")
            self.create_text(l - 6, Y(v), text=f"{v:.1f}" if hi - lo < 8 else f"{v:.0f}", font=(_BODY, 7), fill=SOFT, anchor="e")
        for v in sc["lines"]:
            self.create_line(l, Y(v), r, Y(v), fill="#7c4a1d" if v == sc["lines"][0] else "#7f1d1d", dash=(4, 4))
        for m in range(0, d["minutes"] + 1, max(1, d["minutes"] // 5)):
            self.create_text(X(m * 60), b + 6, text=f"{m} min", font=(_BODY, 7), fill=SOFT,
                             anchor="n" if m < d["minutes"] else "ne")
        pts = [c for s in d["samples"] for c in (X(s["t"]), Y(s[col]))]
        if len(pts) >= 4:
            self.create_polygon(*pts, pts[-2], b, pts[0], b, fill=st.mix(DEEP, color, 0.16), outline="")
            self.create_line(*pts, fill=color, width=2)
        self.create_text(l, 12, text=f"{_name(d['scenario'])}  ·  {vals[-1]:.1f} {unit}", font=(_HDR, 10, "bold"), fill=TXT, anchor="nw")
        near = lambda s: min(d["samples"], key=lambda q: abs(q["t"] - s))
        for n, e in enumerate([e for e in d["events"] if e["outcome"] == "sent"], 1):
            x, y = X(e["t"]), Y(near(e["t"])[col])
            self.create_line(x, y, x, b, fill="#334155")
            self.create_oval(x - 8, y - 8, x + 8, y + 8, fill=OK if e["type"] in sc["wants"] else "#475569", outline=DEEP, width=2)
            self.create_text(x, y, text=str(n), font=(_HDR, 7, "bold"), fill="#04140a" if e["type"] in sc["wants"] else "#e2e8f0")


class _Page:
    def __init__(self, app, root):
        self.app, self.root, self.told = app, root, 0
        wrap = tk.Frame(root, bg=BG)
        wrap.pack(fill="both", expand=True, padx=14, pady=(8, 8))
        self._band(wrap)
        mid = tk.Frame(wrap, bg=BG)
        mid.pack(fill="both", expand=True, pady=(8, 0))
        left = tk.Frame(mid, bg=BG, width=330)
        left.pack(side="left", fill="y", padx=(0, 10))
        left.pack_propagate(False)
        self._list(left)
        right = tk.Frame(mid, bg=BG)
        right.pack(side="left", fill="both", expand=True)
        self.knobs = tk.Frame(right, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        self.knobs.pack(fill="x")
        self._knobs()
        self.verdict = tk.Label(right, text="", font=(_HDR, 10, "bold"), bg=BG, fg=SOFT, anchor="w", justify="left", width=1)
        self.verdict.pack(side="top", fill="x", pady=(8, 4))
        self.chart = _Chart(right)
        self.chart.pack(fill="both", expand=True)
        hold = tk.Frame(right, bg=BG, height=150)
        hold.pack(fill="x", pady=(8, 0))
        hold.pack_propagate(False)
        self.scroll = _Scroll(hold)
        self.scroll.pack(fill="both", expand=True)
        self._load(_keep["shown"])
        if _keep["run"] is not None:
            self._poll()

    # ── the band: what this is, and the one real switch ──
    def _band(self, parent):
        row = tk.Frame(parent, bg="#1d1226", highlightthickness=1, highlightbackground="#4a1d5c")
        row.pack(fill="x")
        from utils.prefs_io import load_json
        on = bool((load_json(prefs_path(), {}) or {}).get("fan_trial"))
        self.fan = st.PillButton(row, "", "#1c2638", "#334155", command=self._fan, height=28)
        self.fan.pack(side="right", padx=10, pady=6)
        self._fan_look(on)
        tk.Label(row, text=_t("Sterowanie wentylatorem", "Fan control"), font=(_BODY, 9), bg="#1d1226", fg=READ).pack(side="right")
        tk.Label(row, text=_t("SYMULACJA", "SIMULATION"), font=(_HEAVY, 10, "bold"), bg="#1d1226", fg=PINK).pack(side="left", padx=(12, 8))
        lab = tk.Label(row, text=_t("Osobny proces i osobna baza. Nic stąd nie trafia do historii, nauki ani telemetrii.",
                                    "A process and a database of its own. Nothing here reaches the history, the learning or the telemetry."),
                       font=(_BODY, 8), bg="#1d1226", fg=READ, anchor="w")
        lab.pack(side="left")

    def _fan_look(self, on):
        self.fan_on = on
        self.fan.set(_t("Włączona", "On") if on else _t("Wyłączona", "Off"), "#15803d" if on else "#1c2638")

    def _fan(self):
        from utils.prefs_io import update_json
        if self.fan_on:
            from core.fan_control import TRIAL
            bg.run(self.root, TRIAL.stop)
        if update_json(prefs_path(), fan_trial=not self.fan_on) is not False:
            self._fan_look(not self.fan_on)

    # ── scenarios and earlier runs ──
    def _list(self, left):
        self.tiles = {}
        grid = tk.Frame(left, bg=BG)
        grid.pack(fill="x")
        for i, s in enumerate(sim.SCENARIOS):
            grid.grid_columnconfigure(i % 2, weight=1, uniform="s")
            t = _Tile(grid, _name(s), *LOOK[s], lambda k=s: self._choose(k))
            t.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0 if i % 2 == 0 else 3, 3 if i % 2 == 0 else 0), pady=(0, 6))
            self.tiles[s] = t
        head = tk.Frame(left, bg=BG)
        head.pack(fill="x", pady=(6, 4))
        tk.Label(head, text=_t("Ostatnie próby", "Recent runs"), font=(_HDR, 9, "bold"), bg=BG, fg=SOFT).pack(side="left")
        forget = tk.Label(head, text=_t("wyczyść", "clear"), font=(_BODY, 8, "underline"), bg=BG, fg=SOFT, cursor="hand2")
        forget.pack(side="right")
        forget.bind("<Button-1>", lambda e=None: self._forget())
        self.past = tk.Frame(left, bg=BG)
        self.past.pack(fill="both", expand=True)
        self._mark()
        self._past()

    def _mark(self):
        for k, t in self.tiles.items():
            t.pick(k == _keep["pick"])

    def _past(self):
        def show(rows):
            for w in self.past.winfo_children():
                w.destroy()
            for r in rows:
                line = tk.Frame(self.past, bg=BG, cursor="hand2")
                line.pack(fill="x", pady=1)
                color, word = _seen(r)
                tk.Label(line, text="●", font=(_BODY, 8), bg=BG, fg=color).pack(side="left")
                tk.Label(line, text=word, font=(_BODY, 8), bg=BG, fg=SOFT).pack(side="right")
                tk.Label(line, text=f"{_name(r['scenario'])}", font=(_BODY, 9), bg=BG, fg=READ, anchor="w").pack(side="left", padx=(5, 0))
                for w in (line, *line.winfo_children()):
                    w.bind("<Button-1>", lambda e=None, i=r["id"]: self._load(i))
        bg.run(self.root, lambda: sim.runs(9), show)

    def _forget(self):
        if _keep["run"] is None:
            _keep["shown"] = None
            bg.run(self.root, sim.clear, lambda r: (self._past(), self._load(None)))

    def _choose(self, s):
        _keep["pick"] = s
        self._mark()
        self._knobs()

    # ── the knobs ──
    def _knobs(self):
        for w in self.knobs.winfo_children():
            w.destroy()
        s = _keep["pick"]
        sc, color = sim.SCENARIOS[s], LOOK[s][1]
        inside = tk.Frame(self.knobs, bg=CARD)
        inside.pack(fill="x", padx=12, pady=8)
        busy = _keep["run"] is not None
        st.PillButton(inside, _t("Zatrzymaj", "Stop") if busy else _t("Uruchom", "Run"), "#b91c1c" if busy else "#86198f", PINK,
                      command=self._stop if busy else self._start, height=34, pad=40).pack(side="right", padx=(14, 0))
        self.chat = st.PillButton(inside, "", "#1c2638", "#334155", command=self._chat, height=28, pad=22)
        self.chat.pack(side="right")
        self._chat_look()
        if sc["peak"]:
            lo, mid, hi = sc["peak"]
            peak = _Peak(inside, lo, hi, _keep["peak"].get(s, mid), sc["unit"], color, lambda v: _keep["peak"].__setitem__(s, v))
            peak.configure(width=190)
            peak.pack(side="right", padx=(10, 14))
            for m in reversed(sim.MINUTES):
                on = m == _keep["minutes"]
                st.PillButton(inside, f"{m} min", color if on else "#1c2638", "#334155", height=28, pad=18, fg="#0a0e14" if on else "#cbd5e1",
                              command=lambda v=m: self._minutes(v)).pack(side="right", padx=(0, 6))
        text = tk.Frame(inside, bg=CARD)
        text.pack(side="left", fill="x", expand=True)
        tk.Label(text, text=_name(s), font=(_HDR, 10, "bold"), bg=CARD, fg=TXT, anchor="w").pack(anchor="w")
        lab = tk.Label(text, text=sc["pl" if _lang() == "pl" else "en"][1], font=(_BODY, 8), bg=CARD, fg=SOFT, anchor="w", justify="left", width=1)
        lab.pack(fill="x")
        wrap_to_width(lab, text, 4)

    def _minutes(self, m):
        _keep["minutes"] = m
        self._knobs()

    def _chat_look(self):
        on = _keep["chat"]
        self.chat.set(_t("Pokaż w czacie", "Show in the chat") + ("  ✓" if on else ""), "#4c1d95" if on else "#1c2638")

    def _chat(self):
        _keep["chat"] = not _keep["chat"]
        self._chat_look()

    # ── a run ──
    def _start(self):
        if _keep["run"] is not None:
            return
        s, m, peak, lang = _keep["pick"], _keep["minutes"], _keep["peak"].get(_keep["pick"]), _lang()
        _keep["run"], self.told = "starting", 0

        def go(r):
            _keep["run"], _keep["shown"] = r, r.id
            self._poll()

        def bad(e):
            _keep["run"] = None
            self.verdict.config(text=_t(f"Nie udało się uruchomić: {e}", f"Could not start: {e}"), fg=BAD)
            self._knobs()
        self._knobs()
        self.verdict.config(text=_t("Przygotowuję osobny proces…", "Getting the second process ready…"), fg=SOFT)
        bg.run(self.root, lambda: sim.start(s, m, peak, lang), go, bad)

    def _stop(self):
        r = _keep["run"]
        if r is not None and r != "starting":
            bg.run(self.root, r.stop)

    def _poll(self):
        r = _keep["run"]
        if r is None or r == "starting":
            return

        def work():
            live = r.alive()
            if not live:
                r.tidy()
            return live, sim.run(r.id)

        def show(res):
            live, data = res
            if data:
                self._show(data)
                self._to_chat(data)
            if live:
                self.root.after(350, self._poll)
            else:
                _keep["run"] = None
                self._knobs()
                self._past()
        bg.run(self.root, work, show)

    def _to_chat(self, data):
        """The same words in the real chat, so that the whole way can be seen. Labelled, and in no journal."""
        new = [e for e in data["events"] if e["outcome"] == "sent"][self.told:]
        self.told += len(new)
        panel = getattr(self.app, "gpt_panel", None)
        if _keep["chat"] and panel is not None:
            for e in new:
                try:
                    panel.add_message(f"[{_t('SYMULACJA', 'SIMULATION')}] {e['text'].replace('hck_GPT: ', '', 1)}")
                except Exception:
                    pass

    def _load(self, run_id):
        _keep["shown"] = run_id
        if run_id is None:
            self._show(None)
        else:
            bg.run(self.root, lambda: sim.run(run_id), self._show)

    def _show(self, data):
        self.chart.show(data)
        for w in self.scroll.inner.winfo_children():
            w.destroy()
        if not data:
            self.verdict.config(text="")
            return
        if data["status"] == "running":
            self.verdict.config(text=_t("Trwa…", "Running…"), fg=PINK)
        elif data["status"] == "failed":
            self.verdict.config(text=_t(f"Próba się nie udała: {data['note']}", f"The run failed: {data['note']}"), fg=BAD)
        else:
            color, _ = _seen(data)
            self.verdict.config(text=_sentence(data), fg=color)
        n = 0
        for e in data["events"]:
            sent = e["outcome"] == "sent"
            n += sent
            row = tk.Frame(self.scroll.inner, bg=BG)
            row.pack(fill="x", pady=1)
            mine = e["type"] in sim.SCENARIOS[data["scenario"]]["wants"]
            tk.Label(row, text=str(n) if sent else "·", font=(_HDR, 8, "bold"), bg=BG, fg=OK if sent and mine else SOFT, width=3).pack(side="left", anchor="n")
            tk.Label(row, text=_clock(e["t"]), font=(_BODY, 8), bg=BG, fg=SOFT, width=6, anchor="w").pack(side="left", anchor="n")
            text = e["text"].replace("hck_GPT: ", "", 1)
            if not sent:
                text = _t("Przemilczane", "Kept quiet") + f" ({sim.held_text(e['outcome'], _lang())}): " + text
            lab = tk.Label(row, text=text, font=(_BODY, 8), bg=BG, fg=READ if sent else "#64748b", anchor="w", justify="left", width=1)
            lab.pack(side="left", fill="x", expand=True)
            wrap_to_width(lab, row, 92)
        self.scroll.wheel()


class _Scroll(tk.Frame):
    """Rows that may be longer than their room."""

    def __init__(self, parent):
        super().__init__(parent, bg=BG)
        self.cv = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.bar = SlimScroll(self, self.cv.yview, bg=BG)
        self.bar.pack(side="right", fill="y")
        self.cv.pack(side="left", fill="both", expand=True)
        self.cv.configure(yscrollcommand=self.bar.set)
        self.inner = tk.Frame(self.cv, bg=BG)
        win = self.cv.create_window(0, 0, window=self.inner, anchor="nw")
        self.cv.bind("<Configure>", lambda e=None: self.cv.itemconfigure(win, width=self.cv.winfo_width()))
        self.inner.bind("<Configure>", lambda e=None: self.cv.configure(scrollregion=self.cv.bbox("all")))

    def wheel(self):
        """After new rows: the wheel works over each of them."""
        def roll(e):
            if self.inner.winfo_height() > self.cv.winfo_height():
                self.cv.yview_scroll(-1 if e.delta > 0 else 1, "units")

        def bind(w):
            w.bind("<MouseWheel>", roll)
            for c in w.winfo_children():
                bind(c)
        bind(self.cv)


class _Tile(tk.Canvas):
    """One scenario: the icon alone on a quiet plate."""

    def __init__(self, parent, text, icon, color, command):
        super().__init__(parent, height=46, width=10, bg=BG, highlightthickness=0, cursor="hand2")
        self.text, self.icon, self.color, self.on, self.hot = text, icon, color, False, False
        self.bind("<Configure>", lambda e=None: self.draw())
        self.bind("<Enter>", lambda e=None: self._over(True))
        self.bind("<Leave>", lambda e=None: self._over(False))
        self.bind("<ButtonRelease-1>", lambda e=None: command())

    def pick(self, on):
        self.on = on
        self.draw()

    def _over(self, hot):
        self.hot = hot
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if w < 60:
            return
        fill = st.mix(CARD, self.color, 0.20 if self.on else 0.10 if self.hot else 0.0)
        edge = st.mix(EDGE, self.color, 0.75 if self.on else 0.3 if self.hot else 0.0)
        plate = ic.photo(self, ("pill", w, h, fill, edge, 9), lambda: st.pill(w, h, fill, edge, r=9))
        if plate is not None:
            self.create_image(0, 0, image=plate, anchor="nw")
        img = ic.photo(self, ("glow", 34, self.color, self.icon, self.on), lambda: ic.glow(self.icon, 34, self.color, self.on))
        if img is not None:
            self.create_image(6, h // 2, image=img, anchor="w")
        self.create_text(44, h // 2, text=self.text, font=(_HDR, 8, "bold"), fill=TXT if self.on else READ, anchor="w", width=w - 50)


def _seen(r) -> tuple:
    if r["status"] == "failed":
        return BAD, _t("błąd", "error")
    if r["status"] == "stopped":
        return SOFT, _t("przerwana", "stopped")
    return {"said": (OK, _t(f"po {_clock(r['after'] or 0)}", f"after {_clock(r['after'] or 0)}")),
            "held": (WARN, _t("przemilczane", "kept quiet")),
            "no": (BAD, _t("nie zauważone", "not noticed"))}[r["seen"]]


def _sentence(r) -> str:
    if r["status"] == "stopped":
        return _t("Próba przerwana.", "The run was stopped.")
    when = _clock(r["after"] or 0)
    since = sim.crossed(r["scenario"], r.get("samples") or [])
    if r["seen"] == "said" and since is not None and r["after"] >= since:
        late = _clock(r["after"] - since)
        return _t(f"Zauważone. Pierwszy komunikat {late} po wyjściu poza normę (minuta {when}).",
                  f"Noticed. The first message came {late} after the limit was crossed (at {when}).")
    if r["seen"] == "said":
        return _t(f"Zauważone. Pierwszy komunikat po {when} od początku.", f"Noticed. The first message came {when} after the start.")
    if r["seen"] == "held":
        return _t(f"Zauważone po {when}, ale program to przemilczał. Powód jest na liście.", f"Noticed after {when}, but the program kept it quiet. The reason is in the list.")
    return _t("Nie zauważone. Przy takich odczytach program nic nie powiedział.", "Not noticed. The program said nothing about these readings.")
