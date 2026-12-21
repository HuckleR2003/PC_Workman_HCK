"""
ui/pages/benchmark_page.py - Benchmark (2.0.0, 2026-12-19).

Takes the place of the Stability Tests. Pick what (everything, processor,
memory, graphics card, drive) and for how long, press one button, get points
that stay on a list. A result is compared only with the earlier ones of the
same PC. While it runs the page shows what is really being done: the cores,
the memory, the 3D scene the card is drawing.

The engine is core/benchmark.py; this page only reads runner.state(). The run
belongs to the program, not to the page: leave it, come back, it still goes on.
"""
from __future__ import annotations

import time
import tkinter as tk

from core import benchmark as bm
from ui.components import app_icons as ic, soft_tile as st
from ui.components.fit import wrap_to_width
from utils.fonts import HDR as _HDR, HEAVY as _HEAVY, UI as _BODY

BG, CARD, EDGE, DEEP = "#0a0e14", "#101624", "#1d2738", "#0b101a"
TXT, READ, SOFT = "#f1f5f9", "#a9b7ca", "#8fa0b8"
OK, WARN, BAD = "#22c55e", "#f59e0b", "#f87171"
COLOR = {"all": "#8b5cf6", "cpu": "#3b82f6", "ram": "#f59e0b", "gpu": "#10b981", "disk": "#64748b"}
ICON = {"all": "bench", "cpu": "drivers", "ram": "ram", "gpu": "gpu", "disk": "disk"}
LEVEL = {"ok": OK, "warn": WARN, "bad": BAD}
TICK = 250
SW, SH = 340, 226
SHORT_LIST = 8
_pick = {"mode": "all", "minutes": bm.BEST_MINUTES}         # remembered until the program is closed


def _t(pl, en):
    from utils.i18n import get_lang
    return pl if get_lang() == "pl" else en


def _lang():
    from utils.i18n import get_lang
    return get_lang()


def _num(v):
    """1234 -> 1 234"""
    return f"{v:,.0f}".replace(",", " ") if v is not None else "-"


def _when(ts):
    return time.strftime("%d.%m  %H:%M", time.localtime(ts))


def _name(mode):
    return bm.NAMES[mode][0 if _lang() == "pl" else 1]


def step_name(step):
    return {"calm": _t("Chwila spokoju", "A moment of rest"), "cpu1": _t("Procesor: jeden rdzeń", "Processor: one core"),
            "cpu": _t("Procesor: wszystkie rdzenie", "Processor: all cores"), "ram": _t("Pamięć: szybkość", "Memory: speed"),
            "gpu": _t("Karta: scena 3D", "Card: 3D scene"), "long_cpu": _t("Procesor na ciepło", "Processor, warmed up"),
            "long_gpu": _t("Karta na ciepło", "Card, warmed up"), "check_ram": _t("Pamięć: szukanie błędów", "Memory: looking for errors"),
            "disk": _t("Dysk: zapis i odczyt", "Drive: write and read")}.get(step, step)


def hint(mode, minutes):
    if mode == "disk":
        return _t("Zapisuje i odczytuje plik do 1 GB w folderze TEMP, potem go usuwa.",
                  "Writes and reads a file of up to 1 GB in the TEMP folder, then removes it.")
    if mode == "ram" and minutes > 1:
        return _t("Szybkość pamięci, a potem szukanie błędów do końca czasu.", "The speed of the memory, then looking for errors until the time is up.")
    return {1: _t("Same punkty, bez próby na ciepło.", "Only the points, no warm run."),
            3: _t("Polecany: punkty i krótka próba na ciepło.", "Recommended: the points and a short warm run."),
            5: _t("Punkty i dłuższa próba na ciepło.", "The points and a longer warm run."),
            10: _t("Pokazuje, czy chłodzenie nadąża.", "Shows whether the cooling keeps up."),
            15: _t("Długa próba, np. po czyszczeniu albo nowej paście.", "A long one, for example after cleaning or new paste.")}[minutes]


def _card(parent, title="", sub=""):
    c = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
    row = tk.Frame(c, bg=CARD)
    if title:
        row.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(row, text=title, font=(_HDR, 11, "bold"), bg=CARD, fg=TXT).pack(side="left")
        if sub:
            tk.Label(row, text=sub, font=(_BODY, 8), bg=CARD, fg=SOFT).pack(side="left", padx=(10, 0), pady=(3, 0))
    return c, row


class _Choice(tk.Canvas):
    """One thing to test: its icon on a key, the name, the last points."""

    def __init__(self, parent, mode, command):
        super().__init__(parent, width=104, height=76, bg=CARD, highlightthickness=0, cursor="hand2", takefocus=0)
        self.name_h, self.sub_h = st.line_h(self, (_HDR, 9, "bold")), st.line_h(self, (_BODY, 8))
        self.tall = max(76, 39 + self.name_h + self.sub_h + 9)
        self.config(height=self.tall)
        self.mode, self.command, self.on, self.over, self.sub = mode, command, False, False, ""
        self.bind("<Enter>", lambda e=None: self._to(True))
        self.bind("<Leave>", lambda e=None: self._to(False))
        self.bind("<ButtonRelease-1>", lambda e=None: self.command(self.mode))
        self.bind("<Configure>", lambda e=None: self.draw())

    def _to(self, over):
        self.over = over
        self.draw()

    def set(self, on=None, sub=None):
        on, sub = self.on if on is None else on, self.sub if sub is None else sub
        if (on, sub) != (self.on, self.sub):
            self.on, self.sub = on, sub
            self.draw()

    def draw(self):
        w, h, c = self.winfo_width(), self.tall, COLOR[self.mode]
        name_y = max(46, 39 + self.name_h // 2)
        if w < 40:
            return
        self.delete("all")
        state = "hover" if self.on or self.over else "rest"
        im = ic.photo(self, ("plate", w, h, c, state), lambda: st.plate(w, h, c, state))
        if im is not None:
            self.create_image(0, 0, image=im, anchor="nw")
        k = ic.photo(self, ("key", 30, c, ICON[self.mode], not self.on), lambda: st.key(30, c, ICON[self.mode], quiet=not self.on))
        if k is not None:
            self.create_image(w // 2, 22, image=k)
        self.create_text(w // 2, name_y, text=_name(self.mode) if self.mode != "gpu" else _t("Karta", "Card"), font=(_HDR, 9, "bold"),
                         fill="#ffffff" if self.on else "#d4dce6")
        self.create_text(w // 2, max(61, name_y + (self.name_h + self.sub_h) // 2), text=self.sub, font=(_BODY, 8), fill="#c9d4e3" if self.on else SOFT)
        if self.on:
            self.create_line(w // 2 - 16, h - 5, w // 2 + 16, h - 5, fill=c, width=3, capstyle="round")


class _Page:
    def __init__(self, win, parent):
        from ui.components.slim_scroll import SlimScroll
        self.win, self.row, self.show_all, self.gone = win, None, False, None
        self.seen, self._pic, self._sweep, self._busy_note = None, None, 0, 0.0
        self.frame = tk.Frame(parent, bg=BG)
        self.frame.pack(fill="both", expand=True)
        cv = self.cv = tk.Canvas(self.frame, bg=BG, highlightthickness=0)
        bar = SlimScroll(self.frame, cv.yview, bg=BG)
        bar.pack(side="right", fill="y", padx=(0, 3), pady=6)
        cv.pack(side="left", fill="both", expand=True, padx=(14, 4), pady=(6, 4))
        cv.configure(yscrollcommand=bar.set)
        self.body = tk.Frame(cv, bg=BG)
        item = cv.create_window(0, 0, window=self.body, anchor="nw")
        cv.bind("<Configure>", lambda e=None: cv.itemconfigure(item, width=max(1, cv.winfo_width())))
        self.body.bind("<Configure>", lambda e=None: cv.configure(scrollregion=(0, 0, 1, self.body.winfo_reqheight())))
        self.rows = bm.results()
        top = tk.Frame(self.body, bg=BG)
        top.pack(fill="x", pady=(0, 8))
        for i in (0, 1):
            top.columnconfigure(i, weight=1, uniform="bench")
        top.rowconfigure(0, weight=1)
        self._left(top)
        self._right(top)
        self.list_box = tk.Frame(self.body, bg=BG)
        self.list_box.pack(fill="x")
        self._tools()
        self._inside()
        self._choose()
        self._show(self.rows[0] if self.rows else None)
        self._list()
        self._wheel(self.body)
        self._tick()

    def _wheel(self, w):
        w.bind("<MouseWheel>", self._roll)
        for c in w.winfo_children():
            self._wheel(c)

    def _roll(self, e=None):
        if e is not None and self.body.winfo_reqheight() > self.cv.winfo_height():
            self.cv.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"

    # ── left: what, how long, start; or the run ───────────────────────────────
    def _left(self, top):
        c, _ = _card(top)
        c.grid(row=0, column=0, sticky="nsew", padx=(0, 4))
        self.setup, self.live = tk.Frame(c, bg=CARD), tk.Frame(c, bg=CARD)
        s = self.setup
        tk.Label(s, text=_t("CO SPRAWDZIĆ", "WHAT TO TEST"), font=(_HDR, 8, "bold"), bg=CARD, fg=SOFT, anchor="w").pack(fill="x")
        row = tk.Frame(s, bg=CARD)
        row.pack(fill="x", pady=(4, 10))
        self.choice = {}
        for i, m in enumerate(bm.MODES):
            row.columnconfigure(i, weight=1, uniform="mode")
            self.choice[m] = _Choice(row, m, self._set_mode)
            self.choice[m].grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 3, 0 if i == len(bm.MODES) - 1 else 3))
        tk.Label(s, text=_t("JAK DŁUGO", "HOW LONG"), font=(_HDR, 8, "bold"), bg=CARD, fg=SOFT, anchor="w").pack(fill="x")
        row = self.time_row = tk.Frame(s, bg=CARD)
        row.pack(fill="x", pady=(4, 0))
        self.chip = {}
        for m in bm.MINUTES:
            b = self.chip[m] = st.PillButton(row, f"{m} min" + ("  ★" if m == bm.BEST_MINUTES else ""), "#1b2436", "#33415c",
                                             command=lambda m=m: self._set_minutes(m), height=28, fg="#c6d1e0")
            b.pack(side="left", padx=(0, 6))
        self.hint = tk.Label(s, text="", font=(_BODY, 9), bg=CARD, fg=READ, anchor="w")
        self.hint.pack(fill="x", pady=(6, 10))
        self.go = st.PillButton(s, "", "#6d28d9", "#a78bfa", command=self._start, height=46, r=12, font=(_HDR, 13, "bold"), pad=80)
        self.go.pack(anchor="w")
        self.warn = tk.Label(s, text="", font=(_BODY, 8), bg=CARD, fg=SOFT, anchor="w", justify="left", width=1)
        self.warn.pack(fill="x", pady=(9, 0))
        wrap_to_width(self.warn, s)
        self.course = tk.Frame(s, bg=CARD)
        self.course.pack(fill="both", expand=True, pady=(8, 0))

        lv = self.live
        head = tk.Frame(lv, bg=CARD)
        head.pack(fill="x")
        self.halt = st.PillButton(head, "STOP", "#b91c1c", "#f87171", command=self._halt, height=30)
        self.halt.pack(side="right")
        self.run_name = tk.Label(head, text="", font=(_HDR, 13, "bold"), bg=CARD, fg=TXT, anchor="w")
        self.run_name.pack(side="left")
        self.run_left = tk.Label(head, text="", font=(_BODY, 9), bg=CARD, fg=SOFT, anchor="w")
        self.run_left.pack(side="left", padx=(10, 0), pady=(3, 0))
        self.bar = tk.Canvas(lv, height=6, bg="#1b2436", highlightthickness=0)
        self.bar.pack(fill="x", pady=(8, 10))
        low = tk.Frame(lv, bg=CARD)
        low.pack(fill="both", expand=True)
        self.stage = tk.Canvas(low, width=SW, height=SH, bg=DEEP, highlightthickness=1, highlightbackground=EDGE)
        self.stage.pack(side="left", anchor="n")
        self.steps_box = tk.Frame(low, bg=CARD)
        self.steps_box.pack(side="left", fill="both", expand=True, padx=(14, 0))
        self.gauge = tk.Frame(lv, bg=CARD)
        self.gauge.pack(fill="x", pady=(10, 0))
        self.gauges = {}
        for i, (k, pl, en) in enumerate((("cpu", "Procesor", "Processor"), ("cpu_temp", "Temperatura", "Temperature"), ("mhz", "Zegar", "Clock"),
                                         ("gpu", "Karta", "Card"), ("gpu_temp", "Temperatura", "Temperature"), ("gpu_w", "Moc", "Power"))):
            self.gauge.columnconfigure(i, weight=1, uniform="g")
            f = tk.Frame(self.gauge, bg=DEEP)
            f.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 2, 0 if i == 5 else 2))
            tk.Frame(f, bg=COLOR["cpu"] if i < 3 else COLOR["gpu"], height=2).pack(fill="x")
            v = tk.Label(f, text="-", font=(_HDR, 11, "bold"), bg=DEEP, fg=TXT)
            v.pack(pady=(4, 0))
            tk.Label(f, text=_t(pl, en), font=(_BODY, 8), bg=DEEP, fg=SOFT).pack(pady=(0, 4))
            self.gauges[k] = v

    def _set_mode(self, m):
        _pick["mode"] = m
        self._choose()

    def _set_minutes(self, m):
        _pick["minutes"] = m
        self._choose()

    def _choose(self):
        mode, mins = _pick["mode"], _pick["minutes"]
        for m, c in self.choice.items():
            last = next((r for r in self.rows if (bm.part_score(r, m) if m != "disk" else r.get("disk"))), None)
            if m == "disk":
                sub = f"{last['disk'].get('write_mbs', 0):.0f} MB/s" if last else _t("jeszcze nie", "not yet")
            else:
                sub = _num(bm.part_score(last, m)) + _t(" pkt", " pts") if last else _t("jeszcze nie", "not yet")
            c.set(on=m == mode, sub=sub)
        for m, b in self.chip.items():
            on = m == mins and mode != "disk"
            b._fg = "#ffffff" if on else "#c6d1e0"
            b.set(b.text, "#6d28d9" if on else "#1b2436")
        self.hint.config(text=hint(mode, mins))
        self.go.set(_t("START", "START") + ("" if mode == "disk" else f"   {mins} min"))

    def _warn(self):
        """What to know before: is something working now, is there a thermometer."""
        if time.time() - self._busy_note < 2:
            return
        self._busy_note = time.time()
        s = {}
        try:
            from hck_gpt.data import live_sensors
            s = live_sensors.snapshot() or {}
        except Exception:
            pass
        c, g = s.get("cpu_load") or 0, s.get("gpu_load") or 0
        if c >= 25 or g >= 25:
            self.warn.config(fg=WARN, text=_t(f"Teraz coś pracuje: procesor {max(c, 0):.0f}%, karta {max(g, 0):.0f}%. Zamknij gry i programy, inaczej wynik będzie niższy.",
                                              f"Something is working now: processor {max(c, 0):.0f}%, card {max(g, 0):.0f}%. Close games and programs or the result will be lower."))
            return
        safe = (_t("Sam przerwie przy 95 °C na procesorze.", "Stops by itself at 95 °C on the processor.") if s.get("cpu_temp_src") == "sensor" else
                _t("Procesor nie podaje temperatury, więc pilnuję jego zegara.", "The processor gives no temperature, so I watch its clock."))
        self.warn.config(fg=SOFT, text=_t("Obciąża komputer naprawdę, więc zapisz swoją pracę. ", "It loads the PC for real, so save your work. ") + safe
                         + _t(" Te minuty nie trafiają do nauki ani do alertów.", " These minutes are not used for learning or alerts."))

    def _start(self):
        if not bm.runner.busy() and bm.runner.start(_pick["mode"], _pick["minutes"]):
            self.seen = None
            self._tick_now()

    def _halt(self):
        bm.runner.stop()
        self.halt.set(_t("KOŃCZĘ…", "ENDING…"), "#374151")

    # ── the run ───────────────────────────────────────────────────────────────
    def _tick(self):
        try:
            if not self.frame.winfo_exists():
                return
            self._tick_now()
        except tk.TclError:
            return
        # this page must not take the processor it is measuring
        self.frame.after(TICK if bm.runner.state().get("step") not in ("cpu1", "cpu", "ram") or not bm.runner.busy() else 2 * TICK, self._tick)

    def _tick_now(self):
        s = bm.runner.state()
        going = bm.runner.busy() and s["phase"] != "done"
        if going:
            if self.seen != "run":
                self.setup.pack_forget()
                self.live.pack(fill="both", expand=True, padx=14, pady=12)
                self._steps(s)
                self.halt.set("STOP", "#b91c1c")
                self.seen = "run"
            self._running(s)
            return
        if self.seen != "rest":
            fresh = self.seen == "run"
            self.seen = "rest"
            self.live.pack_forget()
            self.setup.pack(fill="both", expand=True, padx=14, pady=12)
            if fresh:
                self.rows = bm.results()
                self._choose()
                self._list()
                if s.get("result"):
                    self._show(s["result"])
                elif s.get("why"):
                    self._message(_t("Nic się nie zapisało", "Nothing was saved"),
                                  _t("Test skończył się, zanim coś zmierzył.", "The test ended before it measured anything."))
        self._warn()

    def _steps(self, s):
        for w in self.steps_box.winfo_children():
            w.destroy()
        self.step_rows = {}
        for step in ["calm"] + s["steps"]:
            f = tk.Frame(self.steps_box, bg=CARD)
            f.pack(fill="x", pady=1)
            dot = tk.Label(f, text="○", font=(_BODY, 9, "bold"), bg=CARD, fg="#475569", width=2)
            dot.pack(side="left")
            val = tk.Label(f, text="", font=(_HDR, 9, "bold"), bg=CARD, fg=TXT)
            val.pack(side="right")
            n = tk.Label(f, text=step_name(step), font=(_BODY, 9), bg=CARD, fg=SOFT, anchor="w")
            n.pack(side="left", fill="x", expand=True)
            self.step_rows[step] = (dot, n, val)
        self._wheel(self.steps_box)

    def _running(self, s):
        self.run_name.config(text=f"{_name(s['mode'])}")
        left = max(0, s["total"] - s["elapsed"])
        self.run_left.config(text=_t(f"jeszcze {int(left // 60)}:{int(left % 60):02d}", f"{int(left // 60)}:{int(left % 60):02d} left")
                             if s["mode"] != "disk" else "")
        w = self.bar.winfo_width()
        part = min(1.0, s["elapsed"] / max(1, s["total"])) if s["mode"] != "disk" else s.get("progress") or 0
        self.bar.delete("all")
        self.bar.create_rectangle(0, 0, int(w * part), 6, fill=COLOR[s["mode"]], width=0)
        for step, (dot, n, val) in self.step_rows.items():
            done, now = step in s["done"] or (step == "calm" and s["step"] != "calm"), step == s["step"]
            dot.config(text="✓" if done else "●" if now else "○", fg=OK if done else "#a78bfa" if now else "#475569")
            n.config(fg=TXT if now else READ if done else SOFT)
            p = {"cpu": "cpu", "ram": "ram", "gpu": "gpu"}.get(step)
            if done and p and s["parts"].get(p):
                val.config(text=_num(s["parts"][p]["score"]))
        last = s.get("last") or {}
        for k, unit, nd in (("cpu", "%", 0), ("cpu_temp", " °C", 0), ("mhz", " MHz", 0), ("gpu", "%", 0), ("gpu_temp", " °C", 0), ("gpu_w", " W", 0)):
            v = last.get(k)
            self.gauges[k].config(text="-" if v is None else f"{v:.{nd}f}{unit}", fg=TXT if v is None or "temp" not in k or v < 85 else BAD)
        self._draw_stage(s)

    def _draw_stage(self, s):
        cv, step, live = self.stage, s["step"], s.get("live") or {}
        self._sweep += 1
        cv.delete("all")
        text = ""
        if step in ("cpu1", "cpu", "long_cpu"):
            try:
                from utils.cpu_sampler import percent
                loads = percent("bench_page", percpu=True) or []
            except Exception:
                loads = []
            n = max(1, len(loads))
            cols = next(c for c in range(1, n + 1) if c * c * SH >= n * SW * 0.55 or c == n)
            rows = -(-n // cols)
            cw, ch = (SW - 24) / cols, (SH - 52) / rows
            for i, v in enumerate(loads):
                x, y = 12 + (i % cols) * cw, 12 + (i // cols) * ch
                cv.create_rectangle(x + 2, y + 2, x + cw - 2, y + ch - 2, fill="#131c2c", outline="#24324a")
                top = y + ch - 2 - (ch - 4) * min(100, v) / 100
                cv.create_rectangle(x + 3, top, x + cw - 3, y + ch - 3, fill="#3b82f6" if v > 50 else "#1e3a5f", width=0)
            if live.get("rounds"):
                text = _t(f"{_num(live['rounds'])} rund na sekundę", f"{_num(live['rounds'])} rounds per second")
        elif step in ("ram", "check_ram"):
            cols, rows = 32, 12
            cw, ch = (SW - 24) / cols, (SH - 52) / rows
            at = (self._sweep * (41 if step == "ram" else 17)) % (cols * rows)
            for i in range(cols * rows):
                x, y = 12 + (i % cols) * cw, 12 + (i // cols) * ch
                d = (at - i) % (cols * rows)
                cv.create_rectangle(x + 1, y + 1, x + cw - 1, y + ch - 1, width=0, fill="#fbbf24" if d < 24 else "#92600f" if d < 90 else "#2a2415")
            text = (_t(f"{live['copy']:.1f} GB/s".replace(".", ","), f"{live['copy']:.1f} GB/s") if live.get("copy") else
                    _t("zapisuję wzorce i czytam je z powrotem", "writing patterns and reading them back") if step == "check_ram" else "")
        elif step in ("gpu", "long_gpu"):
            self._scene(cv)
            fps = live.get("fps")
            text = _t(f"{fps:.0f} klatek na sekundę", f"{fps:.0f} frames per second") if fps else _t("przygotowuję scenę…", "getting the scene ready…")
        else:
            k = ic.photo(cv, ("key", 54, COLOR[s["mode"]], ICON[s["mode"]]), lambda: st.key(54, COLOR[s["mode"]], ICON[s["mode"]]))
            if k is not None:
                cv.create_image(SW // 2, SH // 2 - 18, image=k)
            text = _t("sprawdzam, czy komputer odpoczywa", "checking that the PC is at rest") if step == "calm" else _t("zapis i odczyt pliku", "writing and reading a file")
        cv.create_rectangle(0, SH - 30, SW + 2, SH + 2, fill=DEEP, width=0)
        cv.create_text(12, SH - 14, text=text, font=(_HDR, 10, "bold"), fill=TXT, anchor="w")

    def _scene(self, cv):
        sc = bm.runner.scene
        raw = sc.picture() if sc is not None else None
        if raw:
            try:
                from PIL import Image, ImageTk
                from core.gpu_load import PH, PW
                im = Image.frombytes("RGBA", (PW, PH), raw).convert("RGB").resize((PW * (SH + 2) // PH, SH + 2), Image.BILINEAR)
                cut = (im.width - SW - 2) // 2
                im = im.crop((cut, 0, cut + SW + 2, SH + 2))
                self._pic = ImageTk.PhotoImage(im, master=cv)
            except Exception:
                self._pic = None
        if sc is None:
            self._pic = None
        if self._pic is not None:
            cv.create_image(0, 0, image=self._pic, anchor="nw")

    # ── right: one result ─────────────────────────────────────────────────────
    def _right(self, top):
        c, _ = _card(top)
        c.grid(row=0, column=1, sticky="nsew", padx=(4, 0))
        self.res = tk.Frame(c, bg=CARD)
        self.res.pack(fill="both", expand=True, padx=14, pady=12)

    def _message(self, head, text):
        for w in self.res.winfo_children():
            w.destroy()
        tk.Label(self.res, text=head, font=(_HDR, 13, "bold"), bg=CARD, fg=TXT, anchor="w").pack(fill="x")
        self._para(self.res, text, READ).pack(fill="x", pady=(4, 0))
        self._wheel(self.res)

    def _para(self, parent, text, fg, size=9, beside=0):
        lb = tk.Label(parent, text=text, font=(_BODY, size), bg=parent.cget("bg"), fg=fg, anchor="w", justify="left", width=1)
        wrap_to_width(lb, parent, pad=beside)          # beside: what stands next to it
        return lb

    def _course(self, row):
        """How the shown result went: the measured temperatures, one axis."""
        for w in self.course.winfo_children():
            w.destroy()
        tr = (row or {}).get("trace") or []
        sets = [(i, c, n) for i, c, n in ((1, COLOR["cpu"], _t("Procesor", "Processor")), (2, COLOR["gpu"], _t("Karta", "Card")))
                if sum(x[i] is not None for x in tr) >= 5]
        if not sets:
            return
        head = tk.Frame(self.course, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text=_t("TEMPERATURA W CZASIE TESTU", "TEMPERATURE DURING THE TEST"), font=(_HDR, 8, "bold"), bg=CARD, fg=SOFT).pack(side="left")
        for i, c, n in reversed(sets):
            top = max(x[i] for x in tr if x[i] is not None)
            tk.Label(head, text=_t(f"{n}, najwyżej {top:.0f} °C", f"{n}, {top:.0f} °C at most"), font=(_BODY, 8), bg=CARD, fg=READ).pack(side="right", padx=(3, 0))
            tk.Label(head, text="●", font=(_BODY, 8), bg=CARD, fg=c).pack(side="right", padx=(8, 0))
        cv = tk.Canvas(self.course, height=84, width=80, bg=DEEP, highlightthickness=0)
        cv.pack(fill="both", expand=True, pady=(3, 0))
        seen = [x[i] for i, _c, _n in sets for x in tr if x[i] is not None]
        lo, hi = min(seen) // 10 * 10, max(max(seen) // 10 * 10 + 10, min(seen) // 10 * 10 + 20)
        end = max(1.0, tr[-1][0])
        at = {"x": None}

        def draw(e=None):
            w, h = cv.winfo_width(), cv.winfo_height()
            if w < 120 or h < 40:
                return
            cv.delete("all")
            px = lambda t: 34 + (w - 44) * t / end
            py = lambda v: h - 18 - (h - 28) * (v - lo) / (hi - lo)
            for v in (lo, (lo + hi) / 2, hi):
                cv.create_line(30, py(v), w - 8, py(v), fill="#182234")
                cv.create_text(26, py(v), text=f"{v:.0f}°", font=(_BODY, 7), fill=SOFT, anchor="e")
            # where each part of the test began
            was, edge = None, -99
            for x in tr:
                name = {"cpu1": "CPU", "cpu": "CPU", "long_cpu": "CPU", "ram": "RAM", "check_ram": "RAM", "gpu": "GPU", "long_gpu": "GPU"}.get(x[5], "")
                if name != was:
                    was = name
                    if name and px(x[0]) - edge > 34 and px(x[0]) < w - 34:
                        edge = px(x[0])
                        cv.create_line(edge, 6, edge, h - 14, fill="#22304a", dash=(2, 3))
                        cv.create_text(edge + 3, h - 8, text=name, font=(_BODY, 7), fill=SOFT, anchor="w")
            for i, c, _n in sets:
                pts = [v for x in tr if x[i] is not None for v in (px(x[0]), py(x[i]))]
                cv.create_line(*pts, fill=c, width=2)
            if at["x"] is not None:
                x = min(tr, key=lambda r: abs(px(r[0]) - at["x"]))
                cv.create_line(px(x[0]), 6, px(x[0]), h - 14, fill="#475569")
                text = f"{int(x[0] // 60)}:{int(x[0] % 60):02d}   " + "   ".join(f"{n} {x[i]:.0f} °C" for i, _c, n in sets if x[i] is not None)
                t = cv.create_text(0, 0, text=text, font=(_HDR, 8, "bold"), fill=TXT, anchor="w")
                tw = cv.bbox(t)[2] + 8
                tx = min(max(44, px(x[0]) - tw / 2), w - tw - 8)
                cv.create_rectangle(tx - 8, 5, tx + tw, 23, fill="#172033", outline="#334155")
                cv.coords(t, tx, 14)
                cv.tag_raise(t)

        def over(e=None):
            at["x"] = None if e is None else e.x
            draw()
        cv.bind("<Configure>", draw)
        cv.bind("<Motion>", over)
        cv.bind("<Leave>", lambda e=None: over())
        self._wheel(self.course)

    def _show(self, row):
        self.row = row
        self._course(row)
        if row is None:
            self._message(_t("Ten komputer na tle samego siebie", "This PC against itself"),
                          _t("Naciśnij START. Dostaniesz punkty za procesor, pamięć i kartę, a wynik zostanie na liście.",
                             "Press START. You get points for the processor, the memory and the card, and the result stays on the list."))
            for text in (_t("Powtórz go po zmianie: czyszczeniu, nowej paście, XMP, sterowniku. Zobaczysz, co naprawdę dała.",
                            "Repeat it after a change: cleaning, new paste, XMP, a driver. You will see what it really gave."),
                         _t("Porównuję tylko z Twoimi wcześniejszymi wynikami. Bez rankingów i bez wysyłania czegokolwiek.",
                            "It is compared only with your own earlier results. No rankings, nothing is sent."),
                         _t("Punkty liczą się zawsze z tych samych okien pomiaru, więc wynik z minuty i z dziesięciu minut można zestawić.",
                            "The points always come from the same measuring windows, so a one-minute and a ten-minute result can be put side by side.")):
                f = tk.Frame(self.res, bg=CARD)
                f.pack(fill="x", pady=(9, 0))
                tk.Label(f, text="•", font=(_HDR, 10, "bold"), bg=CARD, fg="#a78bfa").pack(side="left", anchor="n")
                self._para(f, text, READ, beside=32).pack(side="left", fill="x", expand=True, padx=(8, 0))
            self._wheel(self.res)
            return
        for w in self.res.winfo_children():
            w.destroy()
        lang = _lang()
        v = bm.judge(row, self.rows, lang)
        old = [] if bm.disturbed(row) else bm.earlier(row, self.rows)
        head = tk.Frame(self.res, bg=CARD)
        head.pack(fill="x")
        tk.Label(head, text=f"{_when(row['ts'])}  ·  {row['minutes']:g} min" if row["mode"] != "disk" else _when(row["ts"]), font=(_BODY, 8),
                 bg=CARD, fg=SOFT).pack(side="right", anchor="n")
        tk.Label(head, text=_name(row["mode"]).upper(), font=(_HDR, 8, "bold"), bg=CARD, fg=SOFT).pack(side="left")
        big = tk.Frame(self.res, bg=CARD)
        big.pack(fill="x", pady=(0, 2))
        if row["mode"] == "disk":
            n, unit = f"{(row.get('disk') or {}).get('write_mbs', 0):.0f}", "MB/s"
        else:
            n, unit = _num(row.get("score")), _t("punktów", "points") if row.get("score") else ""
        tk.Label(big, text=n, font=(_HEAVY, 30), bg=CARD, fg=TXT).pack(side="left")
        tk.Label(big, text=unit, font=(_BODY, 10), bg=CARD, fg=SOFT).pack(side="left", padx=(8, 0), pady=(14, 0))
        mid, _best, seen = bm.usual(old, row["mode"])
        ch = bm.change(row.get("score"), mid)
        if ch is not None:
            col = SOFT if abs(ch) <= bm.NOISE else OK if ch > 0 else WARN
            tk.Label(big, text=_t("jak zwykle", "as usual") if abs(ch) <= bm.NOISE else f"{ch:+.0f}%", font=(_HDR, 12, "bold"), bg=CARD, fg=col
                     ).pack(side="right", pady=(10, 0))
        if row["mode"] != "disk":
            self._bars(row, old)
        f = tk.Frame(self.res, bg=CARD)
        f.pack(fill="x", pady=(8, 0))
        tk.Frame(f, bg=LEVEL[v["level"]], width=3).pack(side="left", fill="y", padx=(0, 9))
        col = tk.Frame(f, bg=CARD)
        col.pack(side="left", fill="x", expand=True)
        lb = self._para(col, v["headline"], LEVEL[v["level"]], 10)
        lb.config(font=(_HDR, 10, "bold"))
        lb.pack(fill="x")
        for ln in v["lines"]:
            self._para(col, ln, READ).pack(fill="x", pady=(2, 0))
        prev = next((r for r in old if r["mode"] == row["mode"]), None)
        if prev is not None and row["mode"] != "disk":
            d = bm.compare(row, prev, lang)
            if d["rows"]:
                tk.Label(self.res, text=_t("DO POPRZEDNIEGO", "AGAINST THE LAST ONE") + f"  ({_when(prev['ts'])})", font=(_HDR, 8, "bold"), bg=CARD,
                         fg=SOFT, anchor="w").pack(fill="x", pady=(10, 2))
                g = tk.Frame(self.res, bg=CARD)
                g.pack(fill="x")
                for i, (name, a, b, c, way) in enumerate(d["rows"]):
                    g.columnconfigure(i, weight=1, uniform="cmp")
                    cell = tk.Frame(g, bg=DEEP)
                    cell.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 2, 0))
                    tk.Label(cell, text="=" if not way else f"{c:+.0f}%", font=(_HDR, 10, "bold"), bg=DEEP,
                             fg=SOFT if not way else OK if way > 0 else WARN).pack(pady=(4, 0))
                    tk.Label(cell, text=name if name != bm.NAMES["gpu"][0 if lang == "pl" else 1] else _t("Karta", "Card"), font=(_BODY, 8), bg=DEEP,
                             fg=SOFT).pack(pady=(0, 4))
        self._wheel(self.res)

    def _bars(self, row, old):
        """A bar for each part: the full length is the best result of this PC,
        the notch is the usual one."""
        for part in ("cpu", "ram", "gpu"):
            p = row["parts"].get(part)
            if not p:
                continue
            mid, best, n = bm.usual(old, part)
            f = tk.Frame(self.res, bg=CARD)
            f.pack(fill="x", pady=(5, 0))
            tk.Label(f, text=_name(part) if part != "gpu" else _t("Karta", "Card"), font=(_BODY, 9), bg=CARD, fg=READ, width=10, anchor="w").pack(side="left")
            detail = {"cpu": lambda: _t(f"1 rdzeń {p['cpu1']:.0f}, razem {p['cpu']:.0f}", f"1 core {p['cpu1']:.0f}, all {p['cpu']:.0f}"),
                      "ram": lambda: f"{p['copy']:.1f} GB/s", "gpu": lambda: _t(f"{p['fps']:.0f} klatek/s", f"{p['fps']:.0f} FPS")}[part]()
            if part == "ram" and _lang() == "pl":
                detail = detail.replace(".", ",")
            tk.Label(f, text=detail, font=(_BODY, 8), bg=CARD, fg=SOFT, width=24, anchor="e").pack(side="right")
            tk.Label(f, text=_num(p["score"]), font=(_HDR, 10, "bold"), bg=CARD, fg=TXT, width=6, anchor="e").pack(side="right")
            cv = tk.Canvas(f, height=10, width=60, bg=CARD, highlightthickness=0)
            cv.pack(side="left", fill="x", expand=True, padx=(4, 4))
            full = max(p["score"], best or 0)

            def draw(e=None, cv=cv, v=p["score"], full=full, mid=mid, c=COLOR[part]):
                w = cv.winfo_width()
                cv.delete("all")
                cv.create_line(4, 5, w - 4, 5, fill="#1b2436", width=8, capstyle="round")
                cv.create_line(4, 5, 4 + (w - 8) * v / full, 5, fill=c, width=8, capstyle="round")
                if mid:
                    x = 4 + (w - 8) * mid / full
                    cv.create_line(x, 0, x, 10, fill="#f8fafc", width=2)
            cv.bind("<Configure>", draw)

    # ── the list ──────────────────────────────────────────────────────────────
    _COLS = ((0, 15), (1, 16), (2, 8), (3, 10), (4, 9), (5, 9), (6, 9), (7, 13))

    def _list(self):
        for w in self.list_box.winfo_children():
            w.destroy()
        if not self.rows and self.gone is None:
            return
        c, head = _card(self.list_box, _t("TWOJE WYNIKI", "YOUR RESULTS"),
                        _t("kliknij wynik, żeby go zobaczyć", "click a result to see it"))
        c.pack(fill="x", pady=(0, 8))
        if self.gone is not None:
            back = st.PillButton(head, _t("Cofnij", "Undo"), "#334155", "#94a3b8", command=self._back, height=24)
            back.pack(side="right")
            tk.Label(head, text=_t("Usunięto wynik", "Removed the result") + f" {_when(self.gone['ts'])}", font=(_BODY, 9), bg=CARD, fg=READ
                     ).pack(side="right", padx=(0, 8))
        self._trend(c)
        box = tk.Frame(c, bg=CARD)
        box.pack(fill="x", padx=14, pady=(2, 10))
        names = (_t("Kiedy", "When"), _t("Co", "What"), _t("Czas", "Time"), _t("Punkty", "Points"), _t("Procesor", "Processor"), _t("Pamięć", "Memory"),
                 _t("Karta", "Card"), _t("Do zwykłego", "To the usual"))
        top = tk.Frame(box, bg=CARD)
        top.pack(fill="x")
        self._cells(top, names, SOFT, (_BODY, 8), CARD)
        shown = self.rows if self.show_all else self.rows[:SHORT_LIST]
        for r in shown:
            self._row(box, r)
        if len(self.rows) > SHORT_LIST:
            st.PillButton(box, _t("Pokaż mniej", "Show less") if self.show_all else _t(f"Pokaż wszystkie ({len(self.rows)})", f"Show all ({len(self.rows)})"),
                          "#1b2436", "#33415c", command=self._more, height=24, fg="#c6d1e0").pack(anchor="w", pady=(6, 0))
        self._wheel(self.list_box)

    def _cells(self, f, texts, fg, font, bg):
        out = []
        for (i, w), x in zip(self._COLS, texts):
            f.columnconfigure(i, weight=w, uniform="cell")
            lb = tk.Label(f, text=x, font=font, bg=bg, fg=fg if isinstance(fg, str) else fg[i], anchor="w" if i < 3 else "e", width=1)
            lb.grid(row=0, column=i, sticky="ew", padx=(6 if i == 0 else 0, 0), pady=3)
            out.append(lb)
        f.columnconfigure(8, minsize=34)
        return out

    def _row(self, box, r):
        on = self.row is not None and r["id"] == self.row["id"]
        bg = "#1a2336" if on else CARD
        f = tk.Frame(box, bg=bg, cursor="hand2")
        f.pack(fill="x", pady=(1, 0))
        what, d = r["mode"], r.get("disk") or {}
        busy = bm.disturbed(r)
        mid, _b, n = bm.usual(bm.earlier(r, self.rows), what) if what != "disk" and not busy else (None, None, 0)
        ch = bm.change(r.get("score"), mid)
        note = _t("nie liczy się", "not counted") if busy else _t("pierwszy", "first") if not n and r.get("score") else "" if ch is None else "=" if abs(ch) <= bm.NOISE else f"{ch:+.0f}%"
        heat = r.get("why") in ("cpu_heat", "gpu_heat", "clock")
        pts = f"{d.get('write_mbs', 0):.0f} MB/s" if what == "disk" else _num(r.get("score"))
        part = [_num((r["parts"].get(p) or {}).get("score")) for p in ("cpu", "ram", "gpu")]
        tint = SOFT if ch is None or abs(ch) <= bm.NOISE else OK if ch > 0 else WARN
        cells = self._cells(f, (_when(r["ts"]), _name(what) + (_t("  · za gorąco", "  · too hot") if heat else _t("  · coś w tle", "  · busy PC") if busy else ""),
                                f"{r['minutes']:g} min" if what != "disk" else "", pts, *part, note),
                            (READ, BAD if heat else TXT, SOFT, TXT, READ, READ, READ, tint), (_BODY, 9), bg)
        cells[3].config(font=(_HDR, 10, "bold"))
        bin_ = tk.Label(f, bg=bg, cursor="hand2", width=24)
        img = ic.icon("trash", 16, "#64748b", master=bin_)
        hot = ic.icon("trash", 16, "#f87171", master=bin_)
        if img is not None:
            bin_.config(image=img)
            bin_.bind("<Enter>", lambda e=None: bin_.config(image=hot))
            bin_.bind("<Leave>", lambda e=None: bin_.config(image=img))
        else:
            bin_.config(text="✕", fg="#94a3b8", width=3)
        bin_.grid(row=0, column=8, sticky="e", padx=(6, 4))
        bin_.bind("<Button-1>", lambda e=None, i=r["id"]: self._drop(i))
        for w in [f] + cells:
            w.bind("<Button-1>", lambda e=None, r=r: self._open(r))
            if not on:
                w.bind("<Enter>", lambda e=None: [x.config(bg="#151d2d") for x in [f, bin_] + cells])
                w.bind("<Leave>", lambda e=None: [x.config(bg=bg) for x in [f, bin_] + cells])

    def _open(self, r):
        self._show(r)
        self._list()
        self.cv.yview_moveto(0)

    def _more(self):
        self.show_all = not self.show_all
        self._list()

    def _drop(self, rid):
        self.gone = bm.remove(rid)
        self.rows = bm.results()
        if self.row is not None and self.row["id"] == rid:
            self._show(self.rows[0] if self.rows else None)
        else:
            self._show(self.row)
        self._choose()
        self._list()

    def _back(self):
        if self.gone is not None:
            row, self.gone = self.gone, None
            bm.put_back(row)
            self.rows = bm.results()
            self._show(row)
            self._choose()
            self._list()

    def _trend(self, c):
        """Points of one kind of test over time, from three results up."""
        mode = self.row["mode"] if self.row is not None else "all"
        rows = [r for r in reversed(self.rows) if r["mode"] == mode and r.get("score") and not bm.disturbed(r)][-30:]
        if mode == "disk" or len(rows) < 3:
            return
        cv = tk.Canvas(c, height=96, bg=DEEP, highlightthickness=0)
        cv.pack(fill="x", padx=14, pady=(2, 6))
        hi, lo = max(r["score"] for r in rows), min(r["score"] for r in rows)
        pad = max(10, (hi - lo) * 0.25, hi * 0.04)
        hi, lo = hi + pad, max(0, lo - pad)
        at = {"i": None}

        def xy(i):
            w = cv.winfo_width()
            return 56 + (w - 76) * i / (len(rows) - 1), 12 + (72 - 4) * (hi - rows[i]["score"]) / (hi - lo)

        def draw(e=None):
            w = cv.winfo_width()
            if w < 120:
                return
            cv.delete("all")
            for v in (hi - pad, lo + pad if lo else lo):
                y = 12 + 68 * (hi - v) / (hi - lo)
                cv.create_line(50, y, w - 14, y, fill="#182234")
                cv.create_text(44, y, text=_num(v), font=(_BODY, 8), fill=SOFT, anchor="e")
            pts = [xy(i) for i in range(len(rows))]
            cv.create_line(*[v for p in pts for v in p], fill=COLOR[mode], width=2)
            for i, (x, y) in enumerate(pts):
                on = at["i"] == i or (self.row is not None and rows[i]["id"] == self.row["id"])
                r = 6 if on else 4
                cv.create_oval(x - r, y - r, x + r, y + r, fill="#ffffff" if on else COLOR[mode], outline=DEEP, width=2)
            i = at["i"]
            if i is not None:
                x, y = pts[i]
                text = f"{_when(rows[i]['ts'])}   {_num(rows[i]['score'])}"
                t = cv.create_text(0, 0, text=text, font=(_HDR, 9, "bold"), fill=TXT, anchor="w")
                tw = cv.bbox(t)[2] + 8
                tx, ty = min(max(60, x - tw / 2), w - tw - 14), 80 if y < 40 else 14
                cv.create_rectangle(tx - 8, ty - 10, tx + tw, ty + 10, fill="#172033", outline="#334155")
                cv.coords(t, tx, ty)
                cv.tag_raise(t)

        def near(e):
            i = min(range(len(rows)), key=lambda k: abs(xy(k)[0] - e.x))
            if i != at["i"]:
                at["i"] = i
                draw()

        def away(e=None):
            at["i"] = None
            draw()
        cv.bind("<Configure>", draw)
        cv.bind("<Motion>", near)
        cv.bind("<Leave>", away)
        cv.bind("<Button-1>", lambda e=None: at["i"] is not None and self._open(rows[at["i"]]))

    # ── below ─────────────────────────────────────────────────────────────────
    def _tools(self):
        c, _ = _card(self.body, _t("GŁĘBSZA ANALIZA 3D", "A DEEPER 3D ANALYSIS"),
                     _t("to nie nasze programy, otworzą się w przeglądarce", "not our programs, they open in the browser"))
        c.pack(fill="x", pady=(0, 8))
        self._para_box(c, _t("Nasz test mówi, czy Twój komputer trzyma swój poziom. Jeśli chcesz porównać się z innymi komputerami albo sprawdzić "
                             "kartę na scenie z gry, użyj jednego z tych. PC Workman nagra w tym czasie temperatury i zegary.",
                             "Our test tells whether your PC keeps its level. To compare with other computers or to try the card on a scene from a game, "
                             "use one of these. PC Workman records the temperatures and clocks meanwhile."))
        row = tk.Frame(c, bg=CARD)
        row.pack(fill="x", padx=14, pady=(6, 12))
        for i, x in enumerate(bm.TOOLS):
            row.columnconfigure(i, weight=1, uniform="tool")
            t = st.SoftTile(row, x["name"], "", "globe", "#0ea5e9", command=lambda u=x["url"]: self._web(u), height=50, key_size=28)
            t.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 4, 0 if i == 2 else 4))
            f = tk.Frame(row, bg=CARD)
            f.grid(row=1, column=i, sticky="ew", padx=(6, 4), pady=(3, 0))
            self._para(f, _t(x["pl"], x["en"]), READ, 8).pack(fill="x")

    def _para_box(self, c, text):
        f = tk.Frame(c, bg=CARD)
        f.pack(fill="x", padx=14)
        self._para(f, text, READ).pack(fill="x")

    @staticmethod
    def _web(url):
        import webbrowser
        webbrowser.open(url)

    def _inside(self):
        """The check of the program itself, folded: files, logs, database."""
        c, head = _card(self.body, _t("DIAGNOSTYKA PROGRAMU", "PROGRAM DIAGNOSTICS"),
                        _t("pliki PC Workmana, zapisy i baza danych", "files of PC Workman, its logs and database"))
        c.pack(fill="x", pady=(0, 10))
        box = tk.Frame(c, bg=CARD)
        btn = st.PillButton(head, _t("Pokaż", "Show"), "#1b2436", "#33415c", height=24, fg="#c6d1e0")
        btn.pack(side="right")

        def flip():
            if box.winfo_manager():
                box.pack_forget()
                btn.set(_t("Pokaż", "Show"))
                return
            if not box.winfo_children():
                from ui.pages import stability_tests as old
                for i, parts in enumerate(((old._build_file_integrity_panel,), (old._build_engine_status_panel, old._build_log_viewer_panel))):
                    box.columnconfigure(i, weight=1, uniform="in")
                    f = tk.Frame(box, bg=CARD)
                    f.grid(row=0, column=i, sticky="nsew", padx=(0, 5) if i == 0 else (5, 0))
                    for build_part in parts:
                        build_part(f)
                self._wheel(box)
            box.pack(fill="x", padx=14, pady=(2, 12))
            btn.set(_t("Ukryj", "Hide"))
        btn.command = flip
        self.flip_inside = flip


def build(win, parent=None):
    """Build the Benchmark page into win.content_area."""
    win._benchmark_page = _Page(win, parent or win.content_area)
    return win._benchmark_page
