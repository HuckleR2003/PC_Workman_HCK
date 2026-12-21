"""ui.components.fan_trial_card - driving one case fan, from the Fan Dashboard (2026-12-19).

The strip under the curve. It always says who is in charge of the fans. Until
the user agrees to more, that is one sentence and a button that first says what
will happen. Switched on, it offers a case fan and a speed; while it
runs there is one large button: back to the board. The rules live in
core/fan_control.py.
"""
from __future__ import annotations

import tkinter as tk

from core import fan_control as fc
from ui.components import app_icons as ic, soft_tile as st
from ui.components.fan_live_chart import clock
from ui.components.fit import wrap_to_width
from utils.fonts import HDR as _HDR, UI as _BODY

CARD, EDGE, TXT, SOFT = "#101624", "#1d2738", "#f1f5f9", "#9aa8bd"
OK, WARN, CYAN, RED = "#22c55e", "#f59e0b", "#22c1dc", "#ef4444"
POLL = 1000


def _key(k):
    from utils.i18n import t
    return t(k)


def _t(pl, en):
    from utils.i18n import get_lang
    return pl if get_lang() == "pl" else en


def _lang():
    from utils.i18n import get_lang
    return get_lang()


class Percent(tk.Canvas):
    """The floor to 100 percent; the part below cannot be reached and is drawn so."""

    def __init__(self, parent, value, on_change, width=230):
        super().__init__(parent, width=width, height=30, bg=CARD, highlightthickness=0, cursor="hand2")
        self.value, self.on_change = value, on_change
        for ev in ("<Button-1>", "<B1-Motion>"):
            self.bind(ev, self._move)
        self.bind("<ButtonRelease-1>", lambda e=None: self.on_change(self.value))
        self.bind("<Configure>", lambda e=None: self.draw())

    def _x(self, p):
        return 8 + (self.winfo_width() - 16) * p / 100.0

    def _move(self, e):
        p = round((e.x - 8) / max(1, self.winfo_width() - 16) * 50) * 2
        self.value = int(max(fc.FLOOR, min(fc.CEILING, p)))
        self.draw()

    def draw(self):
        self.delete("all")
        a, b, x, y = self._x(0), self._x(100), self._x(self.value), 11
        self.create_line(a, y, b, y, fill="#1c2536", width=6, capstyle="round")
        self.create_line(a, y, self._x(fc.FLOOR), y, fill="#3b2430", width=6, capstyle="round")
        self.create_line(self._x(fc.FLOOR), y, x, y, fill=CYAN, width=6)
        self.create_oval(x - 7, y - 7, x + 7, y + 7, fill="#f8fafc", outline=CYAN, width=2)
        self.create_text(self._x(fc.FLOOR), 24, text=f"{fc.FLOOR}%", font=(_BODY, 7), fill=SOFT)
        self.create_text(b, 24, text="100%", font=(_BODY, 7), fill=SOFT, anchor="e")


def change_text(c, lang) -> str:
    """" 900 -> 1480 rpm, processor 52 -> 48 C." Only what was measured."""
    if not c:
        return ""
    (r0, r1), (c0, c1) = c["rpm"], c["cpu"]
    return (f" Było {r0} rpm i {c0:.0f}°C na procesorze, potem {r1} rpm i {c1:.0f}°C." if lang == "pl" else
            f" It was {r0} rpm with the processor at {c0:.0f}°C; then {r1} rpm and {c1:.0f}°C.")


class TrialCard(tk.Frame):
    def __init__(self, parent, curve, trial=None, allowed=None, on_tick=None):
        super().__init__(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        self.curve, self.trial, self.allowed = curve, trial or fc.TRIAL, allowed or fc.allowed
        self.on_tick = on_tick          # (running, has just changed): for the chart above
        self.fans, self.pick, self.speed = None, 0, 60
        self.view, self.busy, self.note, self.good, self.asking = None, False, "", False, False
        self.body = tk.Frame(self, bg=CARD)
        self.body.pack(fill="both", expand=True, padx=12, pady=8)
        self._job = None
        self.bind("<Destroy>", self._gone, add="+")
        self._tick()

    def _gone(self, e):
        if e.widget is self and self._job:
            try:
                self.after_cancel(self._job)
            except tk.TclError:
                pass

    # ── what is on it ──
    def _wanted(self):
        if self.trial.on:
            return "on"
        if not self.allowed():
            return "off"
        return "idle"

    def _tick(self):
        try:
            if not self.winfo_exists():
                return
            view = self._wanted()
            turned = view != self.view and "on" in (view, self.view)
            if view != self.view:
                ended = self.view == "on" and view == "idle"
                self.view = view
                if ended:
                    s = self.trial.state()
                    self.note = fc.why_text(s["ended"], _lang()) if s["given"] else fc.NOT_GIVEN[0 if _lang() == "pl" else 1]
                    self.good = s["given"] and s["ended"] == "user"
                    if s["given"]:
                        self.note += change_text(self.trial.change(), _lang())
                self._build()
                if view == "idle" and self.fans is None:
                    self.look()
            elif view == "on":
                self._live()
            if self.on_tick and (turned or view == "on"):
                self.on_tick(view == "on", turned)
            self._job = self.after(POLL, self._tick)
        except tk.TclError:
            pass

    def _title(self, text, color, icon="fan"):
        img = ic.photo(self, ("glow", 34, color, icon, False), lambda: ic.glow(icon, 34, color))
        lab = tk.Label(self.body, image=img, bg=CARD) if img is not None else tk.Label(self.body, bg=CARD)
        lab.pack(side="left", padx=(0, 10))
        box = tk.Frame(self.body, bg=CARD)
        tk.Label(box, text=text, font=(_HDR, 10, "bold"), bg=CARD, fg=TXT, anchor="w").pack(anchor="w")
        return box

    def _build(self):
        for w in self.body.winfo_children():
            w.destroy()
        {"off": self._off, "idle": self._idle, "on": self._on}[self.view]()

    def _sentence(self, box, text, color=SOFT):
        lab = tk.Label(box, text=text, font=(_BODY, 8), bg=CARD, fg=color, justify="left", anchor="w", width=1)
        lab.pack(fill="x", anchor="w")
        wrap_to_width(lab, box, 4)
        return lab

    def _off(self):
        if self.asking:
            return self._ask()
        st.PillButton(self.body, _t("Włącz sterowanie", "Switch control on"), "#1c2638", CYAN, command=lambda: self._agree(True), height=30).pack(side="right")
        box = self._title(_t("Wentylatorami steruje płyta główna", "The motherboard drives your fans"), "#64748b", "shield")
        box.pack(side="left", fill="both", expand=True)
        self._sentence(box, _key("fan_control.plan_note"))

    def _ask(self):
        """What will happen, before anything can."""
        st.PillButton(self.body, _t("Rozumiem, włącz", "I understand, switch on"), CYAN, "#67e8f9", command=self._allow, height=32, pad=26, fg="#04141a").pack(side="right")
        st.PillButton(self.body, _t("Nie", "No"), "#1c2638", "#334155", command=lambda: self._agree(False), height=30).pack(side="right", padx=(10, 8))
        box = self._title(_t("Zanim włączysz", "Before you switch it on"), WARN, "shield")
        box.pack(side="left", fill="both", expand=True)
        self._sentence(box, _t(f"Jeden wentylator obudowy, nigdy poniżej {fc.FLOOR}%, aż go zatrzymasz albo zamkniesz program. Wentylatora procesora, pompy i karty nie ruszam. "
                               f"Polecenia idą przez LibreHardwareMonitor, a osobny strażnik oddaje wentylator płycie, gdy coś pójdzie nie tak. Zamknij inne programy do wentylatorów.",
                               f"One case fan, never below {fc.FLOOR}%, until you stop it or close the program. The processor fan, a pump and the card are left alone. "
                               f"It goes through LibreHardwareMonitor, and a separate guard gives the fan back to the board if something goes wrong. Close other fan programs."))

    def _agree(self, asking):
        self.asking = asking
        self._build()

    def _allow(self):
        self.asking = False
        if not fc.allow(True):
            self._build()

    def _idle(self):
        c = self.fans[self.pick] if self.fans else None
        if c:
            st.PillButton(self.body, _t("Uruchom", "Start"), CYAN, "#67e8f9", command=self.start, height=32, pad=30, fg="#04141a").pack(side="right")
        else:
            st.PillButton(self.body, _t("Sprawdź ponownie", "Look again"), "#1c2638", "#334155", command=self.look, height=30).pack(side="right")
        box = self._title(_t("Sterowanie wentylatorem", "Fan control"), CYAN)
        box.pack(side="left", fill="both", expand=True)
        if not c:
            text = self.note or (_t("Szukam wentylatorów obudowy…", "Looking for case fans…") if self.busy else
                                 _t("Nie widzę wentylatora obudowy, którym można sterować. Potrzebny jest działający LibreHardwareMonitor z włączonym serwerem WWW.",
                                    "I see no case fan that can be driven. LibreHardwareMonitor has to run with its web server on."))
            self._sentence(box, text)
            return
        row = tk.Frame(box, bg=CARD)
        row.pack(fill="x", pady=(3, 0))
        label = f"{c['name']}  ·  {c['rpm']} rpm" + ("  ▾" if len(self.fans) > 1 else "")
        st.PillButton(row, label, "#1c2638", "#334155", command=self._next_fan, height=26).pack(side="left")
        Percent(row, self.speed, self._pick_speed).pack(side="left", fill="x", expand=True, padx=(14, 14))
        if self.note:
            self._sentence(box, self.note, OK if self.good else WARN)
        else:
            self._sentence(box, _t(f"Działa, aż zatrzymasz. Od {fc.WARM_C:.0f}°C przyspiesza bez pytania, przy {fc.HOT_C:.0f}°C przejmuje płyta.",
                                   f"Runs until you stop it. From {fc.WARM_C:.0f}°C it speeds up on its own, at {fc.HOT_C:.0f}°C the board takes over."))

    def _on(self):
        s = self.trial.state()
        st.PillButton(self.body, _t("Oddaj płycie", "Back to the board"), RED, "#fca5a5", command=self.stop, height=36, pad=36).pack(side="right")
        box = self._title(s["name"], OK)
        box.pack(side="left", fill="y")
        self.line = tk.Label(box, text="", font=(_BODY, 9), bg=CARD, fg=SOFT, anchor="w")
        self.line.pack(anchor="w")
        mid = tk.Frame(self.body, bg=CARD)
        mid.pack(side="left", fill="both", expand=True, padx=(18, 14))
        self.slider = Percent(mid, self.speed, self._speed)
        self.slider.pack(side="left", fill="x", expand=True)
        self.mode = st.PillButton(mid, "", "#1c2638", "#334155", command=self._curve, height=26)
        self.mode.pack(side="left", padx=(10, 0))
        self._live()

    def _live(self):
        s = self.trial.state()
        self.line.config(text=f"{s.get('rpm', '-')} rpm  ·  {s['sent']}%  ·  {clock(s['ran'])}")
        self.mode.set(_t("Idzie za krzywą", "Follows the curve") if s["curve"] else _t("Użyj krzywej", "Use the curve"),
                      "#0e7490" if s["curve"] else "#1c2638")

    # ── what it does ──
    def _next_fan(self):
        self.pick, self.note = (self.pick + 1) % len(self.fans), ""
        self._build()

    def _pick_speed(self, p):
        self.speed = p

    def _speed(self, p):
        self.speed = p
        self.trial.percent(p)
        self._live()

    def _curve(self):
        self.trial.curve = list(self.curve())
        self._live()

    def look(self):
        if self.busy:
            return
        from ui import bg
        self.busy, self.note = True, ""
        self._build()
        io = self.trial.io

        def done(found):
            self.busy, self.fans, self.pick = False, found or [], 0
            if self.view == "idle":
                self._build()
        bg.run(self, lambda: [c for c in fc.controls(io.tree()) if c["can"]], done, lambda e=None: done([]))

    def start(self):
        if self.busy or not self.fans:
            return
        from ui import bg
        self.busy, trial = True, self.trial
        ctl, speed = dict(self.fans[self.pick]), self.speed

        def done(why):
            self.busy = False
            if why:
                self.note = fc.why_text(why, _lang())
                self._build()
        bg.run(self, lambda: trial.start(ctl, speed), done, lambda e=None: done("error"))

    def stop(self):
        from ui import bg
        trial = self.trial
        bg.run(self, trial.stop)
