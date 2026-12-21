"""
ui/pages/overclock_lab.py
OVERCLOCK (v3, 2026-12-18).

Read-only by design. PC Workman NEVER writes clocks, voltages or power
limits: the page measures, explains and checks what your own change gave.

  - LIMITING FACTOR: what holds the clock right now. Since v3 only from what
    Windows and the driver report (core/throttle.py); v2 compared estimated
    watts with the TDP and could name a limit nobody measured
  - WHAT YOU CAN CHANGE: three keys, processor (K unlocked / locked), memory,
    graphics card, each explained at the pointer (core/oc_unlock.py)
  - two clocks like cockpit instruments with the segmented bars beside them
  - the best move on this PC, in order of effort
  - CLOCK MAP: where the clocks live, from real use (core/clock_map.py)
  - BEFORE AND AFTER: two recordings side by side (core/clock_record.py)
  - what PC Workman learned: averages per kind of work, and frames from RTSS

Live values come from live_sensors (single producer: core/live_collector.py).
Slow reads run on a worker; the refresh loop stops when the page is left.
"""

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY
import tkinter as tk

try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_BODY = _UIF
_MONO = _MONOF

try:
    from utils.i18n import get_lang
except ImportError:
    def get_lang():
        return "en"

_BG      = "#0a0e14"
_CARD    = "#101624"
_EDGE    = "#1d2738"
_ACCENT  = "#ef4444"     # overclock red
_OK      = "#22c55e"
_WARN    = "#f59e0b"
_IDLEYEL = "#fde047"     # light yellow - idle verdict
_DIM     = "#6f86a3"
_TXT     = "#d4dce6"

# Segmented-bar palette: lime at low fill -> amber -> brand bordeaux at limit
_SEG_LOW  = (163, 230, 53)    # #a3e635 lime
_SEG_MID  = (245, 158, 11)    # #f59e0b amber
_SEG_HIGH = (192, 24, 42)     # #c0182a brand bordeaux
_SEG_OFF  = "#222b3b"

# Throttle-territory reference points (advisory display only, not alarms):
# consumer CPUs throttle around 95-100°C, GPUs start pulling clocks ~83-84°C.
_CPU_THROTTLE_C = 95.0
_GPU_HOT_C      = 83.0    # only when the card does not give its own number

_REFRESH_MS   = 2000
_LEARN_EVERY  = 30        # the slow reads again every N refreshes (~60 s)
_LEARN_HOURS  = 14 * 24   # 14-day window for the LEARNS table


def _t(pl: str, en: str) -> str:
    return pl if get_lang() == "pl" else en


def _snap() -> dict:
    """Live sensor snapshot ({} on any failure) - consumer only."""
    try:
        from hck_gpt.data import live_sensors
        return live_sensors.snapshot() or {}
    except Exception:
        return {}


def _val(v, suffix="", nd=0):
    """Format a sensor value; '-' when the pipeline reports -1/None."""
    try:
        if v is None or float(v) < 0:
            return "-"
        return f"{float(v):.{nd}f}{suffix}"
    except Exception:
        return "-"


def _ratio(cur, ceiling) -> float:
    """0.0-1.0 pressure ratio; -1 when either side is unknown."""
    try:
        cur, ceiling = float(cur), float(ceiling)
        if cur < 0 or ceiling <= 0:
            return -1.0
        return max(0.0, min(cur / ceiling, 1.0))
    except Exception:
        return -1.0


# ── Workload bucketing (same 5-context classification the learning uses) ──────

def _bucket(cpu_load, gpu_load) -> str:
    try:
        if gpu_load is not None and float(gpu_load) >= 60:
            return "gaming"
        c = float(cpu_load)
        if c < 15:
            return "idle"
        if c < 35:
            return "light"
        if c < 65:
            return "medium"
        return "heavy"
    except Exception:
        return "light"


def _bucket_stats() -> dict:
    """Per-workload averages from DeepMonitor history (metrics_store).

    Returns {bucket: {metric: avg}} for idle/medium/heavy/gaming; the
    'light' bucket is folded into 'medium' so no learning is hidden.
    {} when the store has nothing yet."""
    try:
        from hck_gpt.data.metrics_store import metrics_store
        rows = metrics_store.get_history(hours=_LEARN_HOURS) or []
    except Exception:
        return {}
    acc: dict = {}
    for r in rows:
        cl = r.get("cpu_load")
        if cl is None or cl < 0:
            continue
        b = _bucket(cl, r.get("gpu_load"))
        if b == "light":
            b = "medium"
        slot = acc.setdefault(b, {})
        for key in ("cpu_load", "cpu_temp", "cpu_mhz",
                    "gpu_load", "gpu_temp", "gpu_power", "gpu_vram_pct"):
            v = r.get(key)
            if v is None or v < 0:
                continue
            s, n = slot.get(key, (0.0, 0))
            slot[key] = (s + float(v), n + 1)
    out: dict = {}
    for b, metrics in acc.items():
        out[b] = {k: (s / n) for k, (s, n) in metrics.items() if n > 0}
        out[b]["_n"] = max((n for (_, n) in metrics.values()), default=0)
    return out


# ── Afterburner-style segmented bar ───────────────────────────────────────────

def _seg_color(frac: float) -> str:
    """Color at position frac (0..1) along lime -> amber -> bordeaux."""
    if frac <= 0.55:
        t = frac / 0.55
        a, b = _SEG_LOW, _SEG_MID
    else:
        t = (frac - 0.55) / 0.45
        a, b = _SEG_MID, _SEG_HIGH
    return "#%02x%02x%02x" % tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class _SegBar:
    """Slim segmented meter - dashes fill left to right, colored by level."""

    def __init__(self, parent, bg=_CARD):
        self.cv = tk.Canvas(parent, height=9, bg=bg, highlightthickness=0)
        self.ratio, self.good = -1.0, False     # good: full is what one wants, no red
        # e=None: Tk can call this binding with no event argument; the old
        # lambda raised TypeError there (errors.log: "lambda missing argument
        # 'e'", 11 times in July, reproduced by tests/test_text_fits.py).
        self.cv.bind("<Configure>", lambda e=None: self._draw())

    def set(self, ratio: float):
        self.ratio = ratio if ratio is not None else -1.0
        self._draw()

    def _draw(self):
        cv = self.cv
        try:
            if not cv.winfo_exists():
                return
        except Exception:
            return
        cv.delete("all")
        W = cv.winfo_width()
        if W < 20:
            return
        seg_w, gap, h = 9, 4, 7
        n = max(10, (W - 4) // (seg_w + gap))
        filled = 0 if self.ratio < 0 else int(round(self.ratio * n))
        for i in range(n):
            x = 2 + i * (seg_w + gap)
            if i < filled:
                col = _seg_color(0.0 if self.good else i / max(n - 1, 1))
            else:
                col = _SEG_OFF
            cv.create_rectangle(x, 1, x + seg_w, 1 + h, fill=col, outline="")


# ── Verdict ───────────────────────────────────────────────────────────────────

def _num(s: dict, key: str):
    v = s.get(key)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0 else None


def _verdict(s: dict) -> tuple:
    """(headline, detail, colour) from reported limits, nothing estimated."""
    from core import throttle
    busy = max(_num(s, "cpu_load") or 0, _num(s, "gpu_load") or 0) >= 35
    if not busy:
        return (_t("TERAZ ODPOCZYWA", "RESTING NOW"),
                _t("Zapas widać dopiero pod obciążeniem. Włącz grę i wróć tutaj, mapa zegara rysuje się w tle.",
                   "Headroom shows only under load. Start a game and come back, the clock map draws itself meanwhile."), _IDLEYEL)
    for part, name in (("gpu", _t("KARTA", "CARD")), ("cpu", _t("PROCESOR", "PROCESSOR"))):
        why = s.get(f"{part}_limit") or []
        if why:
            hot = why[0] in ("thermal", "hw")
            what = throttle.label(why[0], get_lang()).upper()
            return (f"{name}: {what}", throttle.advice(part, why, get_lang()), _ACCENT if hot else _WARN)
    gl = _num(s, "gpu_load")
    if gl is not None and gl >= 95:
        return (_t("KARTA PRACUJE NA 100%", "THE CARD WORKS AT 100%"),
                _t("Nic jej nie hamuje: ani ciepło, ani waty. To ona wyznacza liczbę klatek.",
                   "Nothing holds it back, neither heat nor watts. It sets the number of frames."), _OK)
    return (_t("JEST ZAPAS", "THERE IS HEADROOM"),
            _t("Ani temperatura, ani limit mocy nie trzymają teraz zegarów.",
               "Neither the heat nor the power limit is holding the clocks now."), _OK)


# ── Small parts ───────────────────────────────────────────────────────────────

class _Hint:
    """A note that follows the pointer, inside the window."""

    def __init__(self, root):
        self.root, self.box = root, None

    def show(self, title, lines, color):
        self.hide()
        bg = "#141c2a"
        b = self.box = tk.Frame(self.root, bg=bg, highlightthickness=1, highlightbackground=color)
        tk.Label(b, text=title, font=(_HDR, 10, "bold"), bg=bg, fg="#f8fafc", anchor="w").pack(fill="x", padx=12, pady=(9, 2))
        for ln in lines:
            tk.Label(b, text=ln, font=(_BODY, 9), bg=bg, fg="#c6d1e0", justify="left", anchor="w", wraplength=330
                     ).pack(fill="x", padx=12, pady=(0, 4))
        tk.Frame(b, bg=bg, height=5).pack()
        self.move()

    def move(self, e=None):
        if self.box is None:
            return
        try:
            r = self.root
            x, y = r.winfo_pointerx() - r.winfo_rootx(), r.winfo_pointery() - r.winfo_rooty()
            w, h = self.box.winfo_reqwidth(), self.box.winfo_reqheight()
            x = min(x + 16, r.winfo_width() - w - 8)
            y = y + 20 if y + 20 + h < r.winfo_height() - 8 else max(8, y - h - 12)
            self.box.place(x=max(8, x), y=max(8, y))
            self.box.lift()
        except tk.TclError:
            pass

    def hide(self):
        if self.box is not None:
            try:
                self.box.destroy()
            except tk.TclError:
                pass
            self.box = None


class _Key(tk.Canvas):
    """K UNLOCKED: a raised key with what it stands for, lit at the pointer."""

    W, H = 196, 78          # wider where letters are bigger (1440p, 4K)

    def __init__(self, parent, hint, command=None):
        super().__init__(parent, width=self.W, height=self.H, bg=parent.cget("bg"), highlightthickness=0, cursor="hand2")
        self.hint, self.command, self.over = hint, command, False
        self.sign, self.head, self.sub, self.color, self.lines = "…", "", "", "#64748b", []
        self.bind("<Enter>", lambda e=None: self._to(True))
        self.bind("<Leave>", lambda e=None: self._to(False))
        self.bind("<Motion>", self.hint.move)
        self.bind("<ButtonRelease-1>", lambda e=None: self.command and self.command())
        self.bind("<Destroy>", lambda e=None: self.hint.hide())
        self._draw()

    def set(self, sign, head, sub, color, lines):
        new = (sign, head, sub, color, lines)
        if new != (self.sign, self.head, self.sub, self.color, self.lines):
            self.sign, self.head, self.sub, self.color, self.lines = new
            self._fit()
            self._draw()

    def _fit(self):
        """Both lines on one line each, else they were drawn over each other."""
        import tkinter.font as tkfont
        need = max(tkfont.Font(root=self, font=f).measure(t) for f, t in (((_HDR, 10, "bold"), self.head), ((_BODY, 8), self.sub)))
        self.W = max(_Key.W, min(290, 68 + need + 12))
        if int(float(self.cget("width"))) != self.W:
            self.config(width=self.W)

    def _to(self, over):
        self.over = over
        self._draw()
        if over and self.lines:
            self.hint.show(self.head, self.lines, self.color)
        else:
            self.hint.hide()

    def _draw(self):
        from ui.components import app_icons as ic, soft_tile as st
        w, h, c, state = self.W, self.H, self.color, "hover" if self.over else "rest"
        self.delete("all")
        im = ic.photo(self, ("plate", w, h, c, state), lambda: st.plate(w, h, c, state))
        if im is not None:
            self.create_image(0, 0, image=im, anchor="nw")
        y = st.lift(state)
        k = ic.photo(self, ("key", 46, c, None), lambda: st.key(46, c))
        if k is not None:
            self.create_image(11, y + 14, image=k, anchor="nw")
        n = len(self.sign)
        self.create_text(34, y + 36, text=self.sign, font=(_FONT_HEAVY, -(25 if n < 2 else 18 if n < 3 else 14)), fill="#ffffff")
        self.create_text(68, y + 28, text=self.head, font=(_HDR, 10, "bold"), fill="#f8fafc", anchor="w", width=w - 72)
        self.create_text(68, y + 49, text=self.sub, font=(_BODY, 8), fill="#a9b7ca", anchor="w", width=w - 72)


def _panel(parent, title="", sub="", pady=(0, 8)):
    c = tk.Frame(parent, bg=_CARD, highlightthickness=1, highlightbackground=_EDGE)
    c.pack(fill="x", pady=pady)
    row = None
    if title:
        row = tk.Frame(c, bg=_CARD)
        row.pack(fill="x", padx=14, pady=(10, 4))
        tk.Label(row, text=title, font=(_HDR, 11, "bold"), bg=_CARD, fg="#f1f5f9").pack(side="left")
        if sub:
            tk.Label(row, text=sub, font=(_BODY, 8), bg=_CARD, fg="#8fa0b8").pack(side="left", padx=(10, 0), pady=(3, 0))
    return c, row


def _stat_row(parent, label_txt):
    """Label + value + segmented bar. Returns (value_label, segbar)."""
    row = tk.Frame(parent, bg=_CARD)
    row.pack(fill="x", pady=(0, 7))
    top = tk.Frame(row, bg=_CARD)
    top.pack(fill="x")
    val = tk.Label(top, text="-", font=(_BODY, 9, "bold"), bg=_CARD, fg=_TXT)
    val.pack(side="right")
    tk.Label(top, text=label_txt, font=(_BODY, 8), bg=_CARD, fg="#8fa0b8").pack(side="left")
    bar = _SegBar(row)
    bar.cv.pack(fill="x", pady=(2, 0))
    return val, bar


_BUCKET_ORDER = ("idle", "medium", "heavy", "gaming")
_BUCKET_COLOR = {"idle": "#8b98ab", "medium": "#38bdf8", "heavy": "#f59e0b", "gaming": "#a78bfa"}
_LEARN_COLS = (("CPU", "cpu_load", "%"), ("CPU", "cpu_mhz", " MHz"), ("CPU", "cpu_temp", "°C"),
               ("GPU", "gpu_load", "%"), ("GPU", "gpu_power", " W"), ("GPU", "gpu_temp", "°C"), ("VRAM", "gpu_vram_pct", "%"))
_CPU_COL, _GPU_COL = "#3b82f6", "#10b981"
_SOFT, _READ = "#8fa0b8", "#a9b7ca"


class _Page:
    def __init__(self, win):
        from ui.components import app_icons
        from ui.components.slim_scroll import SlimScroll
        self.win, self.icons = win, app_icons
        self.lim, self.oc, self.ram, self.learn, self.history = {}, {}, {}, {}, None
        self.part, self.ticks, self.rec_phase, self.pick = "gpu", 0, None, []
        self.hint = _Hint(win.root)
        self.frame = tk.Frame(win.content_area, bg=_BG)
        self.frame.pack(fill="both", expand=True)
        cv = self.cv = tk.Canvas(self.frame, bg=_BG, highlightthickness=0)
        bar = SlimScroll(self.frame, cv.yview, bg=_BG)
        bar.pack(side="right", fill="y", padx=(0, 3), pady=6)
        cv.pack(side="left", fill="both", expand=True, padx=(14, 4), pady=(6, 4))
        cv.configure(yscrollcommand=bar.set)
        self.body = tk.Frame(cv, bg=_BG)
        item = cv.create_window(0, 0, window=self.body, anchor="nw")
        cv.bind("<Configure>", lambda e=None: cv.itemconfigure(item, width=max(1, cv.winfo_width())))
        self.body.bind("<Configure>", lambda e=None: cv.configure(scrollregion=(0, 0, 1, self.body.winfo_reqheight())))
        self._hero()
        self._dials()
        self._moves_box = tk.Frame(self.body, bg=_BG)
        self._moves_box.pack(fill="x", pady=(0, 8))
        self._map()
        self._record()
        self._learned()
        self._wheel(self.body)
        self._slow()
        self._tick()

    def _wheel(self, w):
        w.bind("<MouseWheel>", self._roll)
        for c in w.winfo_children():
            self._wheel(c)

    def _roll(self, e=None):
        if e is not None and self.body.winfo_reqheight() > self.cv.winfo_height():
            self.hint.hide()
            self.cv.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"

    def _go(self, go):
        from ui.components.ask_gpt import ask
        self.hint.hide()
        if go[0] == "guide":
            from ui.pages.guides_page import open_guide
            open_guide(self.win, go[1], go[2])
        elif go[0] == "ask":
            ask(self.win, *go[1])
        else:
            self.cv.update_idletasks()
            self.cv.yview_moveto(self.rec_card.winfo_y() / max(1, self.body.winfo_reqheight()))

    # ── what holds it, what can be changed ────────────────────────────────────
    def _hero(self):
        from core.oc_unlock import ASK_CPU, ASK_GPU
        c, _ = _panel(self.body)
        keys = tk.Frame(c, bg=_CARD)
        keys.pack(side="right", padx=(6, 12), pady=10)
        tk.Label(keys, text=_t("CO MOŻESZ ZMIENIĆ", "WHAT YOU CAN CHANGE"), font=(_HDR, 8, "bold"), bg=_CARD, fg=_SOFT,
                 anchor="w").pack(fill="x", padx=4, pady=(0, 3))
        row = tk.Frame(keys, bg=_CARD)
        row.pack()
        self.k_cpu = _Key(row, self.hint, lambda: self._go(("ask", ASK_CPU)))
        self.k_ram = _Key(row, self.hint, lambda: self._go(("guide", "xmp", None) if self.ram.get("xmp_off") else ("guide", "ram", "ram.speed")))
        self.k_gpu = _Key(row, self.hint, lambda: self._go(("ask", ASK_GPU)))
        for k in (self.k_cpu, self.k_ram, self.k_gpu):
            k.pack(side="left", padx=3)
        left = tk.Frame(c, bg=_CARD)
        left.pack(side="left", fill="both", expand=True, padx=(16, 6), pady=10)
        tk.Label(left, text=_t("CZYNNIK OGRANICZAJĄCY", "LIMITING FACTOR"), font=(_HDR, 8, "bold"), bg=_CARD, fg=_SOFT,
                 anchor="w").pack(fill="x")
        self.v_head = tk.Label(left, text="…", font=(_HDR, 15, "bold"), bg=_CARD, fg=_TXT, anchor="w", justify="left")
        self.v_head.pack(fill="x", pady=(2, 0))
        self.v_sub = tk.Label(left, text="", font=(_BODY, 9), bg=_CARD, fg=_READ, anchor="w", justify="left")
        self.v_sub.pack(fill="x")
        from ui.components.fit import wrap_to_width
        wrap_to_width(self.v_head, left)
        wrap_to_width(self.v_sub, left)

    def _keys(self):
        from core import oc_unlock
        lang, d, r, g = get_lang(), self.oc, self.ram, self.lim
        good, grey, gain = "#10b981", "#64748b", "#f59e0b"
        if not d.get("state"):
            sign = "?"
        else:
            sign = {"intel_k": "K", "amd": "R"}.get(d["why"], d["badge"] or "i")
        self.k_cpu.set(sign, oc_unlock.head(d, lang), _t("procesor", "processor"), good if oc_unlock.full(d) else grey,
                       [x for x in (d.get("name"), *oc_unlock.lines(d, lang)) if x])
        mem = _t("pamięć", "memory")
        if r.get("xmp_off"):
            a, b = r["running"], r["rated"]
            self.k_ram.set("XMP", f"{a} → {b}", _t("MHz, jest zapas", "MHz, room to grow"), gain,
                           [_t(f"Pamięć jest zrobiona na {b} MHz, a pracuje na {a}. Brakuje jednego przełącznika w BIOS-ie.",
                               f"The memory was built for {b} MHz and runs at {a}. One switch in the BIOS is missing."),
                            _t("Kliknij: poradnik krok po kroku.", "Click: the guide, step by step.")])
        elif r.get("running"):
            known = bool(r.get("rated"))
            self.k_ram.set("RAM", f"{r['running']} MHz", mem, good if known else grey,
                           [_t("Pamięć pracuje tak szybko, jak została zrobiona.", "The memory runs as fast as it was built for.") if known else
                            _t("Nie znam tej kości, więc porównaj prędkość z naklejką na pamięci.",
                               "I do not know this stick, compare the speed with its sticker.")])
        else:
            self.k_ram.set("RAM", _t("NIE WIEM", "UNKNOWN"), mem, grey,
                           [_t("Nie udało się odczytać prędkości pamięci.", "The memory speed could not be read.")])
        if g.get("power_min") and g.get("power_max"):
            lo, hi = g["power_min"], g["power_max"]
            now = g.get("power") or hi
            room = hi > now + 1
            self.k_gpu.set("GPU", f"{lo:.0f}-{hi:.0f} W", _t("karta: zakres mocy", "card: power range"), gain if room else good,
                           [_t(f"Suwak Power Limit w MSI Afterburnerze rusza się na tej karcie od {lo:.0f} do {hi:.0f} W. Teraz stoi na {now:.0f} W",
                               f"The Power Limit slider in MSI Afterburner goes from {lo:.0f} to {hi:.0f} W on this card. It is at {now:.0f} W now")
                            + ("." if room else _t(", czyli najwyżej.", ", the highest.")),
                            _t("Zegar i napięcie też są otwarte. Bezpieczny pierwszy krok to niższe napięcie, nie wyższy zegar.",
                               "The clock and the voltage are open too. A lower voltage is a safer first step than a higher clock.")])
        else:
            self.k_gpu.set("GPU", _t("W STEROWNIKU", "IN THE DRIVER"), _t("karta graficzna", "graphics card"), grey,
                           [_t("Karta nie podaje swojego zakresu mocy. W AMD suwaki są w Adrenalin: Wydajność, Strojenie. W laptopach zakres ustala producent.",
                               "The card does not give its power range. On AMD the sliders are in Adrenalin: Performance, Tuning. In laptops the maker sets the range.")])

    # ── two instruments ───────────────────────────────────────────────────────
    def _dials(self):
        from ui.components.clock_dial import ClockDial
        from ui.components.fit import wrap_to_width
        box = tk.Frame(self.body, bg=_BG)
        box.pack(fill="x", pady=(0, 8))
        for i in (0, 1):
            box.columnconfigure(i, weight=1, uniform="oc")

        def card(col, title, color):
            c = tk.Frame(box, bg=_CARD, highlightthickness=1, highlightbackground=_EDGE)
            c.grid(row=0, column=col, sticky="nsew", padx=(0, 4) if col == 0 else (4, 0))
            h = tk.Frame(c, bg=_CARD)
            h.pack(fill="x", padx=14, pady=(9, 0))
            tk.Frame(h, bg=color, width=3, height=15).pack(side="left", padx=(0, 8))
            tk.Label(h, text=title, font=(_HDR, 11, "bold"), bg=_CARD, fg="#f1f5f9").pack(side="left")
            name = tk.Label(h, text="", font=(_BODY, 8), bg=_CARD, fg=_SOFT, anchor="e")
            name.pack(side="right")
            low = tk.Frame(c, bg=_CARD)
            low.pack(fill="both", expand=True, padx=(8, 14), pady=(2, 8))
            dial = ClockDial(low, 196, color, _CARD)
            dial.cv.pack(side="left")
            side = tk.Frame(low, bg=_CARD)
            side.pack(side="left", fill="both", expand=True, padx=(12, 0), pady=(10, 0))
            return name, dial, side
        self.cpu_name, self.cpu_dial, s = card(0, _t("PROCESOR", "PROCESSOR"), _CPU_COL)
        self.cpu_bars = {"load": _stat_row(s, _t("Obciążenie", "Load")),
                         "free": _stat_row(s, _t("Ile pozwala Windows", "What Windows allows")),
                         "temp": _stat_row(s, _t("Temperatura", "Temperature"))}
        self.cpu_bars["free"][1].good = True
        self.cpu_note = tk.Label(s, text="", font=(_BODY, 8), bg=_CARD, fg=_READ, anchor="w", justify="left", width=1)
        self.cpu_note.pack(fill="x", pady=(2, 0))
        wrap_to_width(self.cpu_note, s)
        self.gpu_name, self.gpu_dial, s = card(1, _t("KARTA GRAFICZNA", "GRAPHICS CARD"), _GPU_COL)
        self.gpu_bars = {"load": _stat_row(s, _t("Obciążenie", "Load")),
                         "power": _stat_row(s, _t("Moc do limitu", "Power to the limit")),
                         "temp": _stat_row(s, _t("Temperatura", "Temperature")),
                         "vram": _stat_row(s, _t("Pamięć karty", "Card memory"))}

    def _live(self, s):
        from core import throttle
        head, sub, col = _verdict(s)
        self.v_head.config(text=head, fg=col)
        self.v_sub.config(text=sub)

        def state(part, load):
            if load is None:
                return ""
            why = s.get(f"{part}_limit") or []
            return throttle.label(why[0], get_lang()) if why else "" if load < 35 else _t("wolny zegar", "free to run")
        mhz, boost, cl = _num(s, "cpu_mhz"), _num(s, "cpu_boost") or 0, _num(s, "cpu_load")
        if mhz and mhz > boost * 1.15:
            boost = 0                           # Windows gave the base clock, not the boost
        self.cpu_dial.scale(max(boost * 1.12, mhz or 0, 3000), boost)
        self.cpu_dial.set(mhz, "MHz", state("cpu", cl))
        self.cpu_name.config(text=(self.oc.get("name") or s.get("cpu_name") or "").replace("(R)", "").replace("(TM)", "")[:44])
        free = _num(s, "cpu_limit_pct")
        t = _num(s, "cpu_temp") if s.get("cpu_temp_src") == "sensor" else None
        for key, text, ratio in (
                ("load", _val(cl, "%"), _ratio(cl, 100)), ("free", _val(free, "%"), _ratio(free, 100)),
                ("temp", f"{t:.0f} / {_CPU_THROTTLE_C:.0f}°C" if t is not None else _t("brak czujnika", "no sensor"),
                 _ratio(t, _CPU_THROTTLE_C))):
            self._bar(self.cpu_bars[key], text, ratio)
        v = _num(s, "mb_volt_vcore")
        note = _t(f"Boost z tabeli: {boost:.0f} MHz", f"Rated boost: {boost:.0f} MHz") if boost else ""
        self.cpu_note.config(text="  ·  ".join(x for x in (note, f"Vcore {v:.3f} V" if v else "") if x))

        ok, g = bool(s.get("gpu_ok")), self.lim
        clk, gl, gw, gt, gm = (_num(s, k) if ok else None for k in ("gpu_clk_gr", "gpu_load", "gpu_power", "gpu_temp", "gpu_vram_pct"))
        self.gpu_dial.scale(max(g.get("clk_max") or 0, clk or 0, 1500) * 1.06, g.get("clk_max") or 0)
        self.gpu_dial.set(clk, "MHz", state("gpu", gl))
        self.gpu_name.config(text=(s.get("gpu_name") or "").replace("NVIDIA ", "")[:40] if ok else _t("brak odczytów z karty", "no readings from the card"))
        hot = g.get("t_target") or _GPU_HOT_C
        for key, text, ratio in (
                ("load", _val(gl, "%"), _ratio(gl, 100)),
                ("power", f"{_val(gw)} / {_val(g.get('power'), ' W')}", _ratio(gw, g.get("power"))),
                ("temp", f"{_val(gt)} / {hot:.0f}°C", _ratio(gt, hot)), ("vram", _val(gm, "%"), _ratio(gm, 100))):
            self._bar(self.gpu_bars[key], text, ratio)

    @staticmethod
    def _bar(row, text, ratio):
        val, bar = row
        if val.cget("text") != text:
            val.config(text=text)
        if abs(bar.ratio - ratio) > .004:
            bar.set(ratio)

    # ── the easiest gain first ────────────────────────────────────────────────
    def _moves(self):
        from core import clock_map, oc_unlock
        from ui.components.fit import wrap_to_width
        held = {p: clock_map.facts(clock_map.view(p)) for p in ("gpu", "cpu")}
        moves = oc_unlock.best_moves(self.oc, self.lim, self.ram, held, get_lang())
        key = [(m["key"], m["title"], m["text"]) for m in moves]
        if key == getattr(self, "_moves_key", None):
            return
        self._moves_key = key
        box, n = self._moves_box, len(moves)
        for c in box.winfo_children():
            c.destroy()
        for i in range(3):
            box.columnconfigure(i, weight=1 if i < n else 0, uniform="mv" if i < n else "")
        tk.Label(box, text=_t("OD CZEGO ZACZĄĆ NA TYM PC", "WHERE TO START ON THIS PC"), font=(_HDR, 8, "bold"), bg=_BG, fg=_SOFT,
                 anchor="w").grid(row=0, column=0, columnspan=3, sticky="w", padx=2, pady=(0, 4))
        for i, m in enumerate(moves):
            c = tk.Frame(box, bg=_CARD, highlightthickness=1, highlightbackground=_EDGE, cursor="hand2")
            c.grid(row=1, column=i, sticky="nsew", padx=(0 if i == 0 else 4, 0 if i == n - 1 else 4))
            h = tk.Frame(c, bg=_CARD)
            h.pack(fill="x", padx=12, pady=(10, 2))
            im = self.icons.icon(m["icon"], 20, "#f87171" if i == 0 else "#94a3b8", master=h)
            if im is not None:
                tk.Label(h, image=im, bg=_CARD).pack(side="left", padx=(0, 8))
            tk.Label(h, text="›", font=(_HDR, 13, "bold"), bg=_CARD, fg="#64748b").pack(side="right")
            tk.Label(h, text=m["title"], font=(_HDR, 10, "bold"), bg=_CARD, fg="#f1f5f9", anchor="w", justify="left"
                     ).pack(side="left", fill="x", expand=True)
            b = tk.Label(c, text=m["text"], font=(_BODY, 9), bg=_CARD, fg=_READ, anchor="nw", justify="left", width=1)
            b.pack(fill="both", expand=True, padx=12, pady=(0, 10))
            wrap_to_width(b, c, pad=28)
            self._hot(c, lambda go=m["go"]: self._go(go))
        self._wheel(box)

    def _hot(self, card, cmd):
        """The whole card is the button."""
        every = [card]
        for w in every:
            every.extend(w.winfo_children())

        def paint(on):
            for w in every:
                w.config(bg="#172033" if on else _CARD)
            card.config(highlightbackground="#ef4444" if on else _EDGE)

        def leave(e=None):
            x, y = card.winfo_pointerxy()
            if not (0 <= x - card.winfo_rootx() < card.winfo_width() and 0 <= y - card.winfo_rooty() < card.winfo_height()):
                paint(False)
        for w in every:
            w.bind("<Enter>", lambda e=None: paint(True))
            w.bind("<Leave>", leave)
            w.bind("<ButtonRelease-1>", lambda e=None: cmd())

    # ── the map ───────────────────────────────────────────────────────────────
    def _map(self):
        from ui.components.clock_heat import ClockHeat
        c, row = _panel(self.body, _t("MAPA ZEGARA", "CLOCK MAP"),
                        _t("jak krzywa w MSI Afterburner, ale z Twojej prawdziwej pracy", "like the curve in MSI Afterburner, but from your real use"))
        self.chips = {}
        for part, text in (("cpu", _t("Procesor", "Processor")), ("gpu", _t("Karta", "Card"))):
            b = tk.Label(row, text=text, font=(_BODY, 9, "bold"), padx=12, pady=3, cursor="hand2")
            b.pack(side="right", padx=(4, 0))
            b.bind("<Button-1>", lambda e=None, p=part: self._show_part(p))
            self.chips[part] = b
        low = tk.Frame(c, bg=_CARD)
        low.pack(fill="x", padx=14, pady=(2, 12))
        from ui.components.soft_tile import line_h
        big_h, small_h = line_h(low, (_HDR, 14, "bold")), line_h(low, (_BODY, 8))
        wide = max(250, small_h * 16)
        side = tk.Frame(low, bg=_CARD, width=wide)
        side.pack(side="right", fill="y", padx=(14, 0))
        side.pack_propagate(False)
        self.facts = []
        for _ in range(3):
            big = tk.Label(side, text="", font=(_HDR, 14, "bold"), bg=_CARD, fg="#f1f5f9", anchor="w")
            big.pack(fill="x")
            small = tk.Label(side, text="", font=(_BODY, 8), bg=_CARD, fg=_SOFT, anchor="w", justify="left", wraplength=wide - 10)
            small.pack(fill="x", pady=(0, 9))
            self.facts.append((big, small))
        self.reset = tk.Label(side, font=(_BODY, 8, "underline"), bg=_CARD, cursor="hand2", anchor="w")
        self.reset.bind("<Button-1>", lambda e=None: self._reset())
        self._unsure()
        # three facts of up to two lines and "start over" have to fit next to it
        self.heat = ClockHeat(low, max(232, 3 * (big_h + 2 * small_h + 13)))
        self.heat.cv.pack(side="top", fill="x", expand=True)
        tk.Label(low, text=_t("Im jaśniej, tym dłużej tu pracuje.  Biała linia: zwykły zegar.  Czerwona kropka: teraz.",
                              "The brighter, the longer it works there.  White line: the usual clock.  Red dot: now."),
                 font=(_BODY, 8), bg=_CARD, fg=_SOFT, anchor="w").pack(side="top", fill="x", pady=(4, 0))

    def _reset(self):
        """Two clicks: the first one asks."""
        if not self._sure:
            self._sure = True
            self.reset.config(text=_t("Na pewno? Kliknij jeszcze raz", "Sure? Click once more"), fg="#fbbf24")
            self.frame.after(4000, self._unsure)
            return
        from core import clock_map
        clock_map.forget(self.part)
        self._unsure()
        self._draw_map()

    def _unsure(self):
        self._sure = False
        if self.reset.winfo_exists():
            self.reset.config(text=_t("Zacznij mapę od nowa", "Start the map over"), fg=_SOFT)

    def _show_part(self, part):
        self.part = part
        self._draw_map()

    def _draw_map(self):
        from core import clock_map, throttle
        part, lang = self.part, get_lang()
        for p, b in self.chips.items():
            on = p == part
            b.config(bg=(_GPU_COL if p == "gpu" else _CPU_COL) if on else "#1a2333", fg="#ffffff" if on else _SOFT)
        v = clock_map.view(part)
        if part == "cpu" and v["busy"] < clock_map.ENOUGH_S and self.history and self.history["cells"]:
            v = self.history
        if v["busy"] < 60:
            v = {**v, "cells": {}}
        f = clock_map.facts(v)
        s = _snap()
        if part == "cpu":
            empty = _t("Mapa rysuje się sama podczas zwykłej pracy. Wystarczy kilka minut.", "The map draws itself during normal work. A few minutes are enough.")
        elif s.get("gpu_ok") or self.lim:
            empty = _t("Mapa rysuje się sama, gdy grasz albo pracujesz na karcie. Wystarczy kilka minut.",
                       "The map draws itself while you play or work on the card. A few minutes are enough.")
        else:
            empty = _t("Ta karta nie podaje zegara i mocy, więc nie mam z czego narysować mapy.", "This card does not report its clock and power, so there is nothing to draw.")
        if part == "gpu":
            self.heat.show(v, _GPU_COL, self.lim.get("power"), self.lim.get("clk_max"), empty)
        else:
            self.heat.show(v, _CPU_COL, None, _num(s, "cpu_boost") or None, empty)
        rows = [("", "")] * 3
        if f:
            unit, h = (" W" if part == "gpu" else "%"), v["busy"] / 3600
            took = f"{h:.1f} h" if h >= 1 else f"{v['busy'] / 60:.0f} min"
            if lang == "pl":
                took = took.replace(".", ",")
            rows = [(f"{f['y']:.0f} MHz", _t(f"tu pracuje najczęściej, przy {f['x']:.0f}{unit}", f"the most usual place, at {f['x']:.0f}{unit}")),
                    (f"{f['top']:.0f} MHz", _t("najwyższy zegar utrzymany łącznie przez minutę", "the highest clock held for a minute in all"))]
            held = round(100 * f["limited"])
            if v["coarse"]:
                rows.append((took, _t("z zapisanej historii, jedna próbka co 5 minut", "from the saved history, one sample every 5 minutes")))
            elif held:
                why = throttle.label(f["why"], lang)
                rows.append((f"{held}%", _t(f"czasu pod obciążeniem decydował: {why} (zebrane {took})", f"of the time under load decided by: {why} ({took} collected)")))
            else:
                rows.append((took, _t("zebranej pracy, nic nie trzymało zegara", "collected, nothing was holding the clock")))
        for (big, small), (a, b) in zip(self.facts, rows):
            big.config(text=a)
            small.config(text=b)
        if f and not v["coarse"]:
            self.reset.pack(side="bottom", fill="x")
        else:
            self.reset.pack_forget()

    # ── before and after ──────────────────────────────────────────────────────
    def _record(self):
        from ui.components.soft_tile import PillButton
        c, _ = _panel(self.body, _t("PRZED I PO", "BEFORE AND AFTER"),
                      _t("zmieniasz coś w Afterburnerze albo BIOS-ie, a program mierzy, co to dało",
                         "you change something in Afterburner or the BIOS, the program measures what it gave"))
        self.rec_card = c
        low = tk.Frame(c, bg=_CARD)
        low.pack(fill="x", padx=14, pady=(2, 12))
        left = tk.Frame(low, bg=_CARD)
        left.pack(side="left", fill="y")
        self.cmp = tk.Frame(low, bg="#0c121d")
        self.cmp.pack(side="left", fill="both", expand=True, padx=(16, 0))
        tk.Label(left, text=_t("Co zmieniasz? (możesz zostawić puste)", "What do you change? (may stay empty)"), font=(_BODY, 8), bg=_CARD,
                 fg=_SOFT, anchor="w").pack(fill="x")
        self.note = tk.Entry(left, font=(_BODY, 10), bg="#0c121d", fg="#f1f5f9", insertbackground="#f1f5f9", relief="flat",
                             highlightthickness=1, highlightbackground="#26324a", highlightcolor="#ef4444", width=38)
        self.note.pack(fill="x", ipady=5, pady=(2, 8))
        row = tk.Frame(left, bg=_CARD)
        row.pack(fill="x")
        self.rec_btn = PillButton(row, _t("Nagraj", "Record"), "#b91c1c", "#ef4444", self._press, height=32, font=(_HDR, 10, "bold"), pad=36)
        self.rec_btn.pack(side="left")
        self.sec_chips = {}
        for n, text in ((60, "1 min"), (120, "2 min"), (300, "5 min")):
            b = tk.Label(row, text=text, font=(_BODY, 9), padx=9, pady=4, cursor="hand2")
            b.pack(side="left", padx=(6, 0))
            b.bind("<Button-1>", lambda e=None, n=n: self._length(n))
            self.sec_chips[n] = b
        self._length(60)
        self.rec_bar = _SegBar(left)
        self.rec_bar.cv.config(width=330)
        self.rec_bar.cv.pack(fill="x", pady=(10, 3))
        self.rec_say = tk.Label(left, text="", font=(_BODY, 9), bg=_CARD, fg=_READ, anchor="w", justify="left", wraplength=330)
        self.rec_say.pack(fill="x")
        self.rec_list = tk.Frame(left, bg=_CARD)
        self.rec_list.pack(fill="x", pady=(8, 0))
        self._records()

    def _length(self, n):
        self.secs = n
        for k, b in self.sec_chips.items():
            b.config(bg="#33415a" if k == n else "#1a2333", fg="#ffffff" if k == n else _SOFT)

    def _press(self):
        from core.clock_record import recorder
        if recorder.busy():
            recorder.stop()
        else:
            recorder.start(self.secs, self.note.get())
        self._recorder()

    def _recorder(self):
        """What the recorder is doing, every tick."""
        from core.clock_record import recorder
        s = recorder.state()
        ph, have, secs = s["phase"], s.get("have") or 0, s.get("seconds") or 60
        want = _t("Zatrzymaj", "Stop") if ph in ("waiting", "recording") else _t("Nagraj", "Record")
        if self.rec_btn.text != want:
            self.rec_btn.set(want)
        self.rec_bar.set(have / secs if ph == "recording" else 1.0 if ph == "done" else -1)
        say = {
            "idle": _t("Kliknij i wróć do gry. Nagrywanie ruszy samo, gdy komputer dostanie pracę.",
                       "Click and go back to the game. The recording starts by itself when the PC gets work."),
            "waiting": _t("Czekam, aż włączysz grę. Możesz zminimalizować program.", "Waiting for your game. You can minimise the program."),
            "recording": _t(f"Nagrywam: {have:.0f} z {secs} s. Graj tak jak zwykle.", f"Recording: {have:.0f} of {secs} s. Play as usual."),
            "done": _t("Gotowe. Zmień jedną rzecz i nagraj to samo miejsce jeszcze raz.", "Done. Change one thing and record the same place again."),
        }
        bad = {
            "nothing": _t("Przez 10 minut nic nie obciążyło komputera, więc skończyłem czekać.", "Nothing loaded the PC for 10 minutes, so I stopped waiting."),
            "stopped": _t("Gra skończyła się w połowie nagrania. Spróbuj jeszcze raz.", "The game ended half way. Try again."),
        }
        self.rec_say.config(text=say.get(ph) or bad.get(s.get("why")) or _t("Nagranie się nie udało. Spróbuj jeszcze raz.", "The recording failed. Try again."))
        if ph != self.rec_phase:
            if ph == "done" and self.rec_phase is not None:
                self.pick = []
                self._records()
            self.rec_phase = ph

    def _records(self):
        import time as _time
        from core import clock_record
        rows = clock_record.records()
        ids = [r["id"] for r in rows]
        self.pick = [p for p in self.pick if p in ids] or ids[:2]
        for c in self.rec_list.winfo_children():
            c.destroy()
        for r in rows[:6]:
            on = r["id"] in self.pick
            bg = "#1c2740" if on else "#131b2a"
            f = tk.Frame(self.rec_list, bg=bg, cursor="hand2")
            f.pack(fill="x", pady=1)
            x = tk.Label(f, text="×", font=(_BODY, 11), bg=bg, fg=_SOFT, cursor="hand2", padx=7)
            x.pack(side="right")
            x.bind("<Button-1>", lambda e=None, i=r["id"]: self._drop(i))
            a = tk.Label(f, text=_time.strftime("%d.%m %H:%M", _time.localtime(r["ts"])), font=(_BODY, 8), bg=bg, fg=_SOFT)
            a.pack(side="left", padx=8, pady=4)
            name = r.get("note") or r.get("game") or _t("bez opisu", "no note")
            b = tk.Label(f, text=name[:30], font=(_BODY, 9, "bold" if on else "normal"), bg=bg, fg="#f1f5f9" if on else _READ, anchor="w")
            b.pack(side="left", fill="x", expand=True)
            for w in (f, a, b):
                w.bind("<Button-1>", lambda e=None, i=r["id"]: self._choose(i))
        self._wheel(self.rec_list)
        self._compare(rows)

    def _drop(self, rid):
        from core import clock_record
        clock_record.remove(rid)
        self._records()

    def _choose(self, rid):
        self.pick = [p for p in self.pick if p != rid] if rid in self.pick else ([rid] + self.pick)[:2]
        self._records()

    def _compare(self, rows):
        from core import clock_record
        from ui.components.fit import wrap_to_width
        box = self.cmp
        for c in box.winfo_children():
            c.destroy()
        bg = box.cget("bg")
        two = sorted((r for r in rows if r["id"] in self.pick), key=lambda r: r["ts"])
        if not two:
            tk.Label(box, text=_t("1.  Nagraj minutę gry tak, jak jest teraz.\n2.  Zmień jedną rzecz, np. napięcie w Afterburnerze.\n"
                                  "3.  Nagraj to samo miejsce w grze.\n\nTu zobaczysz różnicę w klatkach, zegarze, temperaturze i watach.",
                                  "1.  Record a minute of your game as it is now.\n2.  Change one thing, for example the voltage in Afterburner.\n"
                                  "3.  Record the same place in the game.\n\nThe difference in frames, clock, heat and watts appears here."),
                     font=(_BODY, 10), bg=bg, fg=_READ, justify="left", anchor="w").pack(fill="both", expand=True, padx=20, pady=18)
            self._wheel(box)
            return
        a, b, one = two[0], two[-1], len(two) == 1
        res = clock_record.compare(a, b, get_lang())
        g = tk.Frame(box, bg=bg)
        g.pack(fill="x", padx=14, pady=(10, 4))
        for i, w in enumerate((3, 2, 2, 1)):
            g.columnconfigure(i, weight=w, uniform="c")

        def cell(r, c, text, fg="#dbe4f0", bold=False, size=9, anchor="w"):
            tk.Label(g, text=text, font=(_BODY, size, "bold" if bold else "normal"), bg=bg, fg=fg, anchor=anchor).grid(row=r, column=c, sticky="ew", pady=2)
        cell(0, 1, (a.get("note") or (_t("nagranie", "recording") if one else _t("przed", "before")))[:20], _SOFT, size=8)
        if not one:
            cell(0, 2, (b.get("note") or _t("po", "after"))[:20], _SOFT, size=8)
        for i, (label, x, y, d, good) in enumerate(res["rows"], 1):
            cell(i, 0, label, _READ)
            cell(i, 1, x, bold=one)
            if not one:
                cell(i, 2, y, bold=True)
                cell(i, 3, d, "#34d399" if good else "#f87171" if good is False else "#64748b", True, anchor="e")
        if one:
            say, col, note = _t("Teraz zmień jedną rzecz i nagraj drugi raz.", "Now change one thing and record again."), _READ, ""
        else:
            say, col, note = res["verdict"], {"good": "#34d399", "bad": "#f87171", "same": "#fbbf24"}[res["tone"]], res["note"]
        t = tk.Label(box, text=say, font=(_HDR, 11, "bold"), bg=bg, fg=col, anchor="w", justify="left")
        t.pack(fill="x", padx=14, pady=(4, 2 if note else 12))
        wrap_to_width(t, box)
        if note:
            t = tk.Label(box, text=note, font=(_BODY, 8), bg=bg, fg=_SOFT, anchor="w", justify="left")
            t.pack(fill="x", padx=14, pady=(0, 10))
            wrap_to_width(t, box)
        self._wheel(box)

    # ── averages per kind of work ─────────────────────────────────────────────
    def _learned(self):
        from ui.components.fit import wrap_to_width
        c, _ = _panel(self.body, _t("CZEGO NAUCZYŁ SIĘ PC WORKMAN", "WHAT PC WORKMAN LEARNED"),
                      _t("średnie z ostatnich 14 dni", "averages of the last 14 days"), pady=(0, 4))
        g = tk.Frame(c, bg=_CARD)
        g.pack(fill="x", padx=14, pady=(0, 6))
        for i in range(len(_LEARN_COLS) + 1):
            g.columnconfigure(i, weight=1, uniform="l")
        load, heat = _t("obciążenie", "load"), _t("temperatura", "temperature")
        names = {"cpu_load": load, "cpu_mhz": _t("zegar", "clock"), "cpu_temp": heat, "gpu_load": load, "gpu_power": _t("moc", "power"),
                 "gpu_temp": heat, "gpu_vram_pct": _t("zajęte", "used")}
        for i, (part, key, _) in enumerate(_LEARN_COLS, 1):
            tk.Label(g, text=f"{part} {names[key]}", font=(_BODY, 8), bg=_CARD, fg=_SOFT).grid(row=0, column=i, sticky="ew")
        self.cells = {}
        kinds = {"idle": _t("SPOKÓJ", "IDLE"), "medium": _t("ŚREDNIO", "MEDIUM"), "heavy": _t("CIĘŻKO", "HEAVY"), "gaming": _t("GRY", "GAMING")}
        for r, b in enumerate(_BUCKET_ORDER, 1):
            col = _BUCKET_COLOR[b]
            bg = "#0d1320" if r % 2 else _CARD
            tk.Label(g, text="  " + kinds[b], font=(_HDR, 9, "bold"), bg=bg, fg=col, anchor="w").grid(row=r, column=0, sticky="nsew")
            for i, (_, key, _u) in enumerate(_LEARN_COLS, 1):
                w = tk.Label(g, text="·", font=(_BODY, 9, "bold"), bg=bg, fg=_TXT, pady=3)
                w.grid(row=r, column=i, sticky="nsew")
                self.cells[(b, key)] = w
        self.eff = tk.Label(c, text="", font=(_BODY, 9), bg=_CARD, fg=_READ, anchor="w", justify="left")
        self.eff.pack(fill="x", padx=14, pady=(2, 11))
        wrap_to_width(self.eff, c)

    @staticmethod
    def _frames(fps, gl):
        if not fps:
            return _t("Klatek teraz nie widzę: potrzebny jest RTSS, który instaluje się z MSI Afterburnerem. Z nim „Przed i po” porówna też FPS.",
                      "I do not see frames now: that needs RTSS, which comes with MSI Afterburner. With it, Before and after compares FPS too.")
        if gl is not None and gl >= 95:
            return _t(f"{fps:.0f} FPS przy karcie na {gl:.0f}%. Limit klatek odrobinę poniżej średniej obniży temperaturę i hałas przy prawie tej samej płynności.",
                      f"{fps:.0f} FPS with the card at {gl:.0f}%. A frame cap slightly below the average lowers heat and noise at nearly the same smoothness.")
        return _t(f"{fps:.0f} FPS przy karcie na {_val(gl, '%')}. Karta ma zapas.", f"{fps:.0f} FPS with the card at {_val(gl, '%')}. The card has room.")

    # ── reading ───────────────────────────────────────────────────────────────
    def _slow(self):
        from ui import bg
        first = not self.oc

        def work():
            from core import clock_map, gpu_limits, oc_unlock
            out = {"learn": _bucket_stats(), "lim": gpu_limits.read()}
            if first:
                out["oc"] = oc_unlock.current()
                try:
                    from core.guide_checks import ram_facts
                    out["ram"] = ram_facts() or {}
                except Exception:
                    out["ram"] = {}
                if clock_map.view("cpu")["busy"] < clock_map.ENOUGH_S:
                    try:
                        from hck_gpt.data.metrics_store import metrics_store
                        out["history"] = clock_map.from_history(metrics_store.get_history(hours=_LEARN_HOURS))
                    except Exception:
                        pass
            return out

        def done(r):
            for k, v in r.items():
                setattr(self, k, v)
            self._keys()
            self._moves()
            if first and not self.lim and not _snap().get("gpu_ok"):
                self.part = "cpu"
            self._draw_map()
            unit = {k: u for _, k, u in _LEARN_COLS}
            for (b, key), w in self.cells.items():
                v = self.learn.get(b, {}).get(key)
                w.config(text="·" if v is None else _val(v, unit[key]))
        bg.run(self.frame, work, done, name="overclock")

    def _tick(self):
        try:
            if not self.frame.winfo_exists() or getattr(self.win, "current_view", None) != "overclock":
                return
        except tk.TclError:
            return
        if self.win.root.state() != "iconic":
            from core import clock_map
            s = _snap()
            self._live(s)
            self.heat.live(clock_map.sample(self.part, s))
            fps = None
            try:
                from core.fps_monitor import read_fps
                fps = read_fps()
            except Exception:
                pass
            text = self._frames(fps, _num(s, "gpu_load"))
            if self.eff.cget("text") != text:
                self.eff.config(text=text)
            self.ticks += 1
            if self.ticks % _LEARN_EVERY == 0:
                self._slow()
        self._recorder()
        self.frame.after(_REFRESH_MS, self._tick)


def build(win):
    """Build the OVERCLOCK page into win.content_area."""
    win._overclock_page = _Page(win)
