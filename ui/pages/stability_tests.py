"""
PC Workman Stability Tests Page
Real-time diagnostics: file integrity, HCK Stats Engine status, log viewer
"""

from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
import os
import time
import threading
from datetime import datetime

# ── Font system ────────────────────────────────────────────────────────────────
try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except ImportError:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_BODY = _UIF
_MONO = _MONOF

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
BG = "#0a0e14"
PANEL = "#0f1117"
BORDER = "#1a1d24"


def build_stability_tests_page(self, parent):
    main = tk.Frame(parent, bg=BG)
    main.pack(fill="both", expand=True)

    header = tk.Frame(main, bg="#10b981", height=32)
    header.pack(fill="x")
    header.pack_propagate(False)

    tk.Label(header, text="PC Workman Stability Tests",
             font=(_BODY, 10, "bold"), bg="#10b981", fg="#000000",
             padx=10).pack(side="left", pady=4)

    back_btn = tk.Label(header, text="Back", font=(_BODY, 8, "bold"),
                        bg="#065f46", fg="#ffffff", padx=8, cursor="hand2")
    back_btn.pack(side="right", padx=10, pady=4)
    back_btn.bind("<Button-1>", lambda e=None: _go_back(self, parent))
    back_btn.bind("<Enter>", lambda e=None: back_btn.config(bg="#047857"))
    back_btn.bind("<Leave>", lambda e=None: back_btn.config(bg="#065f46"))

    outer = tk.Frame(main, bg=BG)
    outer.pack(fill="both", expand=True, padx=10, pady=5)
    _build_stress_panel(outer)

    content = tk.Frame(outer, bg=BG)
    content.pack(fill="both", expand=True)

    left = tk.Frame(content, bg=BG)
    left.pack(side="left", fill="both", expand=True, padx=(0, 5))

    right = tk.Frame(content, bg=BG)
    right.pack(side="right", fill="both", expand=True, padx=(5, 0))

    _build_file_integrity_panel(left)
    _build_log_viewer_panel(left)
    _build_engine_status_panel(right)


# ── Stability tests: CPU, memory, drive with a verdict (2026-11-21) ───────────
# The run lives in this module, not in the page, so leaving the page and coming
# back shows the same run instead of starting a second one.
_ACTIVE = {"run": None}
_DURATIONS = (1, 5, 10, 15)
_LEVEL_FG = {"ok": "#10b981", "warn": "#fbbf24", "bad": "#f87171"}


def _missing_parts() -> list:
    return [("history database" if rel == "@db" else rel)
            for _g, rel, ok, _s in check_all() if not ok]


def _build_stress_panel(parent):
    from core import stability_test as st
    lang = st._lang()

    def _t(pl, en):
        return st._t(lang, pl, en)
    st.remove_leftover()

    panel = tk.Frame(parent, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
    panel.pack(fill="x", pady=(0, 6))
    hdr = tk.Frame(panel, bg="#1e293b")
    hdr.pack(fill="x")
    tk.Label(hdr, text=_t("TESTY STABILNOŚCI", "STABILITY TESTS"), font=(_MONO, 8, "bold"),
             bg="#1e293b", fg="#10b981", padx=8, pady=4).pack(side="left")
    start_btn = tk.Label(hdr, text="START", font=(_MONO, 8, "bold"), bg="#065f46",
                         fg="#ffffff", padx=12, cursor="hand2")
    start_btn.pack(side="right", padx=6, pady=3)

    opts = tk.Frame(panel, bg=PANEL)
    opts.pack(fill="x", padx=8, pady=(5, 2))
    sel = {"tests": {"cpu": True, "memory": True, "disk": True}, "min": 5}
    chips = {}

    def _paint_chips():
        for key, lbl in chips.items():
            on = sel["tests"][key[1]] if key[0] == "t" else sel["min"] == key[1]
            lbl.config(bg="#065f46" if on else "#1f2937", fg="#ffffff" if on else "#8a97ab")

    def _chip(key, text):
        lbl = tk.Label(opts, text=text, font=(_MONO, 8, "bold"), padx=8, pady=1, cursor="hand2")
        lbl.pack(side="left", padx=(0, 4))
        chips[key] = lbl

        def _click(e=None):
            if _ACTIVE["run"] and _ACTIVE["run"].running():
                return
            if key[0] == "t":
                sel["tests"][key[1]] = not sel["tests"][key[1]]
            else:
                sel["min"] = key[1]
            _paint_chips()
        lbl.bind("<Button-1>", _click)

    _chip(("t", "cpu"), _t("PROCESOR", "CPU"))
    _chip(("t", "memory"), _t("PAMIĘĆ", "MEMORY"))
    _chip(("t", "disk"), _t("DYSK", "DRIVE"))
    tk.Label(opts, text=_t("  procesor przez:", "  CPU for:"), font=(_MONO, 8), bg=PANEL,
             fg="#8a97ab").pack(side="left", padx=(6, 4))
    for m in _DURATIONS:
        _chip(("m", m), f"{m} min")
    _paint_chips()

    tk.Label(panel, text=_t(
        "Obciąża komputer naprawdę: zamknij gry i niezapisaną pracę. Sam przerywa przy 95 °C. "
        "Pamięć: duża część wolnego RAM (do 2 GB). Dysk: plik testowy w folderze TEMP, usuwany na końcu.",
        "Loads the PC for real: close games and unsaved work. Stops by itself at 95 °C. "
        "Memory: a large share of free RAM (up to 2 GB). Drive: a test file in the TEMP folder, removed at the end."),
        font=(_BODY, 8), bg=PANEL, fg="#74839a", anchor="w", justify="left")
    warn_lbl = panel.winfo_children()[-1]
    warn_lbl.pack(fill="x", padx=8)

    live = tk.Frame(panel, bg=PANEL)
    live.pack(fill="x", padx=8, pady=(4, 2))
    phase_lbl = tk.Label(live, text="", font=(_MONO, 8, "bold"), bg=PANEL, fg="#e2e8f0",
                         anchor="w", width=34)
    phase_lbl.pack(side="left")
    bar = tk.Canvas(live, width=220, height=10, bg="#1f2937", highlightthickness=0)
    bar.pack(side="left", padx=6)
    metrics_lbl = tk.Label(live, text="", font=(_MONO, 8), bg=PANEL, fg="#94a3b8", anchor="w")
    metrics_lbl.pack(side="left", padx=6)

    spark = tk.Canvas(panel, height=46, bg="#050810", highlightthickness=0)
    spark.pack(fill="x", padx=8, pady=(2, 2))
    legend = tk.Label(panel, text=_t("pomarańczowy: temperatura procesora · niebieski: zegar",
                                    "orange: CPU temperature · blue: clock"),
                      font=(_MONO, 7), bg=PANEL, fg="#64748b", anchor="w")
    legend.pack(fill="x", padx=8)

    head_lbl = tk.Label(panel, text="", font=(_BODY, 10, "bold"), bg=PANEL, anchor="w",
                        justify="left")
    head_lbl.pack(fill="x", padx=8, pady=(4, 0))
    lines_lbl = tk.Label(panel, text="", font=(_BODY, 8), bg=PANEL, fg="#cbd5e1", anchor="w",
                         justify="left")
    lines_lbl.pack(fill="x", padx=8, pady=(0, 6))

    def _rewrap(e):
        w = max(200, e.width - 24)
        for lbl in (warn_lbl, head_lbl, lines_lbl):
            lbl.config(wraplength=w)
    panel.bind("<Configure>", _rewrap, add="+")

    names = {"precheck": _t("Krok 0: pliki programu", "Step 0: program files"),
             "cpu": _t("Procesor: wszystkie rdzenie", "CPU: all cores"),
             "memory": _t("Pamięć: wzorce", "Memory: patterns"),
             "disk": _t("Dysk: plik testowy", "Drive: test file"),
             "done": _t("Koniec", "Done"), "idle": ""}

    def _show_verdict(v, when=None):
        if not v:
            return
        prefix = (_t("Ostatni test ", "Last run ") + when + ": ") if when else ""
        head_lbl.config(text=prefix + v.get("headline", ""), fg=_LEVEL_FG.get(v.get("level"), "#e2e8f0"))
        lines_lbl.config(text="\n".join("· " + x for x in v.get("lines", [])))

    def _draw_spark(samples):
        spark.delete("all")
        w = max(spark.winfo_width(), 200)
        h = 46
        pts = samples[-600:]
        if len(pts) < 2:
            return
        def _line(vals, lo, hi, color):
            xy = []
            for i, v in enumerate(vals):
                if v is None or v <= 0:
                    continue
                x = 4 + i * (w - 8) / max(len(vals) - 1, 1)
                y = h - 4 - (min(max(v, lo), hi) - lo) / max(hi - lo, 1) * (h - 8)
                xy += [x, y]
            if len(xy) >= 4:
                spark.create_line(*xy, fill=color, width=2)
        temps = [s["temp"] if s.get("temp_src") == "sensor" else None for s in pts]
        mhz = [s["mhz"] for s in pts]
        good_t = [t for t in temps if t and t > 0]
        good_mhz = [m for m in mhz if m and m > 0]
        if good_t:
            _line(temps, min(good_t) - 5, max(max(good_t) + 5, min(good_t) + 20), "#f97316")
        if good_mhz:
            _line(mhz, min(good_mhz) * 0.85, max(good_mhz) * 1.02, "#3b82f6")

    def _metrics(s):
        if not s:
            return ""
        parts = [f"CPU {s['load']:.0f}%" if s.get("load", -1) >= 0 else "CPU –"]
        if s.get("temp_src") == "sensor" and s.get("temp", -1) > 0:
            parts.append(f"{s['temp']:.0f} °C")
        else:
            parts.append(_t("temp.: brak czujnika", "temp: no sensor"))
        if s.get("mhz", -1) > 0:
            parts.append(f"{s['mhz']:.0f} MHz")
        if s.get("limit", -1) >= 0:
            parts.append(_t("limit ", "limit ") + f"{s['limit']:.0f}%")
        if s.get("power", -1) > 0:
            parts.append(f"{s['power']:.0f} W")
        return "  ·  ".join(parts)

    def _poll():
        if not panel.winfo_exists():
            return
        run = _ACTIVE["run"]
        if run is None:
            return
        s = run.state
        phase_lbl.config(text=f"{names.get(s['phase'], s['phase'])}  {int(s.get('elapsed') or 0)} s")
        bar.delete("all")
        bar.create_rectangle(0, 0, int(220 * (s.get("progress") or 0)), 10, fill="#10b981", width=0)
        metrics_lbl.config(text=_metrics(s.get("last")))
        _draw_spark(run.samples)
        if s.get("done"):
            _show_verdict(s.get("verdict"))
            start_btn.config(text="START", bg="#065f46")
            return
        panel.after(500, _poll)

    def _start_stop(e=None):
        run = _ACTIVE["run"]
        if run and run.running():
            run.stop()
            start_btn.config(text=_t("ZATRZYMUJĘ…", "STOPPING…"), bg="#374151")
            return
        tests = [k for k, on in sel["tests"].items() if on]
        if not tests:
            return
        run = st.StabilityRun(tests=tests, cpu_seconds=sel["min"] * 60,
                              precheck=_missing_parts, lang=lang)
        _ACTIVE["run"] = run
        head_lbl.config(text="")
        lines_lbl.config(text="")
        run.start()
        start_btn.config(text="STOP", bg="#b91c1c")
        panel.after(300, _poll)

    start_btn.bind("<Button-1>", _start_stop)

    run = _ACTIVE["run"]
    if run and run.running():
        start_btn.config(text="STOP", bg="#b91c1c")
        panel.after(100, _poll)
    elif run and run.state.get("done"):
        panel.after(100, _poll)
    else:
        last = st.last_result()
        if last and last.get("verdict"):
            when = datetime.fromtimestamp(last.get("started") or time.time()).strftime("%d.%m %H:%M")
            _show_verdict(last["verdict"], when)
        else:
            head_lbl.config(text=_t("Wybierz testy i naciśnij START. 10–15 minut pokazuje, czy chłodzenie nadąża.",
                                   "Pick the tests and press START. 10 to 15 minutes shows whether the cooling keeps up."),
                            fg="#94a3b8")


def _go_back(self, parent):
    for w in parent.winfo_children():
        w.destroy()
    from ui.components.yourpc_page import _build_central
    _build_central(self, parent)


def _data_dir() -> str:
    """Where the program writes: next to the exe, or %LOCALAPPDATA% for the
    Microsoft Store install (WindowsApps is read-only)."""
    try:
        from utils.paths import APP_DIR
        return APP_DIR
    except Exception:
        return BASE_DIR


def module_status(filepath: str):
    """(present, size in bytes or None) for one part of the program.

    In the exe and the Microsoft Store package the modules live inside the
    bundle, not as .py files, so checking for the file said MISSING for
    everything while all of it worked (2026-11-20). A module counts as
    present when Python can find it; the size is shown when a file exists."""
    import importlib.util
    full = os.path.join(BASE_DIR, filepath)
    if os.path.isfile(full):
        return True, os.path.getsize(full)
    if filepath.endswith(".py"):
        mod = filepath[:-3].replace("\\", "/").replace("/", ".")
        try:
            if importlib.util.find_spec(mod) is not None:
                return True, None
        except Exception:
            pass
    return False, None


PROGRAM_PARTS = [
    ("startup.py", "Entry point"),
    ("core/monitor.py", "System monitor"),
    ("core/scheduler.py", "Data scheduler"),
    ("core/logger.py", "CSV logger"),
    ("core/process_data_manager.py", "Process tracker"),
    ("hck_stats_engine/db_manager.py", "SQLite manager"),
    ("hck_stats_engine/aggregator.py", "Aggregation pipeline"),
    ("hck_stats_engine/process_aggregator.py", "Process aggregator"),
    ("hck_stats_engine/query_api.py", "Query API"),
    ("hck_stats_engine/events.py", "Event detector"),
    ("hck_stats_engine/constants.py", "Configuration"),
    ("ui/windows/main_window_expanded.py", "Main UI"),
]

# What the program reads besides its code (2026-11-20, "OTHERS")
OTHER_PARTS = [
    ("data/process_library.json", "Process library"),
    ("data/services_config.json", "Services config"),
    ("data/fonts/InterVariable.ttf", "Interface font"),
    ("data/icons/app_icon.png", "App icon"),
    ("locales/pl.json", "Polish texts"),
    ("locales/en.json", "English texts"),
    ("@db", "History database (writable)"),
]


def other_status(rel: str):
    """(present, size or None) for a data file; '@db' = the history
    database exists and its folder can be written."""
    if rel == "@db":
        try:
            folder = os.path.join(_data_dir(), "data", "logs")
            db = os.path.join(folder, "hck_stats.db")
            ok = os.path.isfile(db) and os.access(folder, os.W_OK)
            return ok, os.path.getsize(db) if ok else None
        except Exception:
            return False, None
    for base in _resource_dirs():
        full = os.path.join(base, rel)
        if os.path.isfile(full):
            return True, os.path.getsize(full)
    return False, None


def _resource_dirs():
    dirs = []
    try:
        from utils.paths import BUNDLE_DIR
        dirs.append(BUNDLE_DIR)
    except Exception:
        pass
    dirs.append(BASE_DIR)
    return dirs


def check_all():
    """[(group, path, present, size)] for every part, plus the missing ones."""
    rows = []
    for rel, _d in PROGRAM_PARTS:
        ok, size = module_status(rel)
        rows.append(("PROGRAM", rel, ok, size))
    for rel, _d in OTHER_PARTS:
        ok, size = other_status(rel)
        rows.append(("OTHERS", rel, ok, size))
    return rows


def _size_str(size):
    if size is None:
        return "bundled"
    return f"{size:,}B" if size < 10000 else f"{size // 1024}KB"


def _build_file_integrity_panel(parent):
    """FILE INTEGRITY CHECK with PROGRAM and OTHERS, a TEST button that
    re-checks each part (yellow CHECKING for 0.4-3 s, uneven on purpose so
    the statuses do not flip together) and a console with the run."""
    import random
    panel = tk.Frame(parent, bg=PANEL, highlightthickness=1,
                     highlightbackground=BORDER)
    panel.pack(fill="x", pady=(0, 5))

    hdr = tk.Frame(panel, bg="#1e293b")
    hdr.pack(fill="x")
    tk.Label(hdr, text="FILE INTEGRITY CHECK", font=(_MONO, 8, "bold"),
             bg="#1e293b", fg="#10b981", padx=8, pady=4).pack(side="left")
    test_btn = tk.Label(hdr, text="TEST", font=(_MONO, 8, "bold"), bg="#065f46",
                        fg="#ffffff", padx=10, cursor="hand2")
    test_btn.pack(side="right", padx=6, pady=3)

    container = tk.Frame(panel, bg=PANEL)
    container.pack(fill="x", padx=6, pady=4)
    rows = {}
    for group, parts in (("PROGRAM", PROGRAM_PARTS), ("OTHERS", OTHER_PARTS)):
        tk.Label(container, text=group, font=(_MONO, 7, "bold"), bg=PANEL,
                 fg="#64748b", anchor="w").pack(fill="x", pady=(4, 1))
        for rel, desc in parts:
            row = tk.Frame(container, bg=PANEL)
            row.pack(fill="x")
            st = tk.Label(row, text="", font=(_MONO, 7, "bold"), width=8, padx=2)
            st.pack(side="left", padx=(0, 4))
            tk.Label(row, text=desc if rel == "@db" else rel.replace("\\", "/"),
                     font=(_MONO, 7), bg=PANEL, fg="#94a3b8", anchor="w").pack(side="left")
            sz = tk.Label(row, text="", font=(_MONO, 7), bg=PANEL, fg="#74839a")
            sz.pack(side="right", padx=4)
            rows[(group, rel)] = (st, sz)

    missing_lbl = tk.Label(panel, text="", font=(_MONO, 7, "bold"), bg=PANEL,
                           anchor="w", justify="left", wraplength=420)
    missing_lbl.pack(fill="x", padx=8, pady=(2, 2))
    console = tk.Text(panel, height=5, bg="#050810", fg="#94a3b8", font=(_MONO, 7),
                      bd=0, state="disabled", wrap="none")
    console.pack(fill="x", padx=6, pady=(0, 6))

    def _log(line):
        try:
            console.config(state="normal")
            console.insert("end", line + "\n")
            console.see("end")
            console.config(state="disabled")
        except Exception:
            pass

    def _paint(key, ok, size):
        st, sz = rows[key]
        st.config(text="OK" if ok else "MISSING", bg="#10b981" if ok else "#ef4444", fg="#000000")
        sz.config(text=_size_str(size) if ok else "")

    def _summary(results):
        missing = [rel for _g, rel, ok, _s in results if not ok]
        if missing:
            missing_lbl.config(text="Missing: " + ", ".join(
                ("history database" if m == "@db" else m) for m in missing), fg="#f87171")
        else:
            missing_lbl.config(text="All parts in place.", fg="#10b981")

    state = {"running": False}

    def _run_test(e=None):
        if state["running"]:
            return
        state["running"] = True
        test_btn.config(bg="#374151", cursor="arrow")
        results = check_all()
        t0 = time.time()
        _log(f"[{datetime.now():%H:%M:%S}] test started: {len(results)} parts")
        for _st, _sz in rows.values():
            _st.config(text="CHECKING", bg="#fbbf24", fg="#000000")
            _sz.config(text="")
        pending = {"n": len(results)}

        def _done_one(res):
            group, rel, ok, size = res
            _paint((group, rel), ok, size)
            name = "history database" if rel == "@db" else rel
            _log(f"  {'OK     ' if ok else 'MISSING'}  {name}  ({time.time() - t0:.1f} s)")
            pending["n"] -= 1
            if pending["n"] == 0:
                _summary(results)
                bad = sum(1 for r in results if not r[2])
                _log(f"[{datetime.now():%H:%M:%S}] done: {len(results) - bad} OK, {bad} missing")
                state["running"] = False
                test_btn.config(bg="#065f46", cursor="hand2")
        for res in results:
            panel.after(int(random.uniform(400, 3000)), lambda r=res: _done_one(r))

    test_btn.bind("<Button-1>", _run_test)
    first = check_all()
    for group, rel, ok, size in first:
        _paint((group, rel), ok, size)
    _summary(first)
    _log(f"[{datetime.now():%H:%M:%S}] {sum(1 for r in first if r[2])} of {len(first)} parts in place. TEST checks again.")


def _build_log_viewer_panel(parent):
    panel = tk.Frame(parent, bg=PANEL, highlightthickness=1,
                     highlightbackground=BORDER)
    panel.pack(fill="both", expand=True, pady=(0, 0))

    hdr = tk.Frame(panel, bg="#1e293b")
    hdr.pack(fill="x")
    tk.Label(hdr, text="VIEW LOGS", font=(_MONO, 8, "bold"),
             bg="#1e293b", fg="#f59e0b", padx=8, pady=4).pack(side="left")

    log_text = tk.Text(panel, bg="#050810", fg="#94a3b8", font=(_MONO, 7),
                       bd=0, wrap="word", height=8, state="disabled",
                       insertbackground="#ffffff", selectbackground="#1e3a5f")
    log_text.pack(fill="both", expand=True, padx=4, pady=4)

    btn_frame = tk.Frame(panel, bg=PANEL)
    btn_frame.pack(fill="x", padx=4, pady=(0, 4))

    def load_raw_log():
        log_path = os.path.join(_data_dir(), "data", "logs", "raw_usage.csv")
        _load_log_file(log_text, log_path, tail=30)

    def load_minute_log():
        log_path = os.path.join(_data_dir(), "data", "logs", "minute_avg.csv")
        _load_log_file(log_text, log_path, tail=30)

    for text, cmd, color in [
        ("Raw CSV", load_raw_log, "#1e293b"),
        ("Minute AVG", load_minute_log, "#1e293b"),
    ]:
        btn = tk.Label(btn_frame, text=text, font=(_MONO, 7, "bold"),
                       bg=color, fg="#94a3b8", padx=8, pady=2, cursor="hand2")
        btn.pack(side="left", padx=2)
        btn.bind("<Button-1>", lambda e=None, c=cmd: c())
        btn.bind("<Enter>", lambda e=None, b=btn: b.config(bg="#334155"))
        btn.bind("<Leave>", lambda e=None, b=btn: b.config(bg="#1e293b"))


def _load_log_file(text_widget, filepath, tail=30):
    text_widget.config(state="normal")
    text_widget.delete("1.0", "end")

    if not os.path.isfile(filepath):
        text_widget.insert("end", f"File not found: {filepath}")
        text_widget.config(state="disabled")
        return

    try:
        with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
            lines = f.readlines()

        if len(lines) > tail:
            text_widget.insert("end", f"--- Showing last {tail} of {len(lines)} lines ---\n\n")
            lines = lines[-tail:]

        for line in lines:
            text_widget.insert("end", line)
    except Exception as e:
        text_widget.insert("end", f"Error reading file: {e}")

    text_widget.config(state="disabled")
    text_widget.see("end")


def _build_engine_status_panel(parent):
    panel = tk.Frame(parent, bg=PANEL, highlightthickness=1,
                     highlightbackground=BORDER)
    panel.pack(fill="both", expand=True)

    hdr = tk.Frame(panel, bg="#1e293b")
    hdr.pack(fill="x")
    tk.Label(hdr, text="HCK STATS ENGINE STATUS", font=(_MONO, 8, "bold"),
             bg="#1e293b", fg="#3b82f6", padx=8, pady=4).pack(side="left")

    container = tk.Frame(panel, bg=PANEL)
    container.pack(fill="both", expand=True, padx=6, pady=4)

    db_ready = False
    db_path = ""
    db_size = 0
    minute_count = 0
    hourly_count = 0
    daily_count = 0
    process_hourly_count = 0
    event_count = 0
    last_minute_ts = None
    errors = []

    try:
        from hck_stats_engine.db_manager import db_manager
        db_ready = db_manager.is_ready
        db_path = db_manager._db_path

        if db_ready and os.path.isfile(db_path):
            db_size = os.path.getsize(db_path)

            conn = db_manager.get_connection()
            if conn:
                try:
                    minute_count = conn.execute("SELECT COUNT(*) FROM minute_stats").fetchone()[0]
                    hourly_count = conn.execute("SELECT COUNT(*) FROM hourly_stats").fetchone()[0]
                    daily_count = conn.execute("SELECT COUNT(*) FROM daily_stats").fetchone()[0]
                    process_hourly_count = conn.execute("SELECT COUNT(*) FROM process_hourly_stats").fetchone()[0]
                    event_count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]

                    row = conn.execute("SELECT MAX(timestamp) FROM minute_stats").fetchone()
                    if row and row[0]:
                        last_minute_ts = row[0]
                except Exception as e:
                    errors.append(str(e))
    except Exception as e:
        errors.append(f"Import error: {e}")

    _status_row(container, "Database", "READY" if db_ready else "OFFLINE",
                "#10b981" if db_ready else "#ef4444")

    if db_path:
        size_str = f"{db_size:,} bytes" if db_size < 100000 else f"{db_size // 1024} KB"
        _status_row(container, "DB Size", size_str, "#94a3b8")

    total_records = minute_count + hourly_count + daily_count + process_hourly_count + event_count
    _status_row(container, "Total Records", f"{total_records:,}", "#3b82f6")

    tk.Frame(container, bg=BORDER, height=1).pack(fill="x", pady=3)

    _status_row(container, "minute_stats", str(minute_count), "#94a3b8")
    _status_row(container, "hourly_stats", str(hourly_count), "#94a3b8")
    _status_row(container, "daily_stats", str(daily_count), "#94a3b8")
    _status_row(container, "process_hourly", str(process_hourly_count), "#94a3b8")
    _status_row(container, "events", str(event_count), "#94a3b8")

    tk.Frame(container, bg=BORDER, height=1).pack(fill="x", pady=3)

    if last_minute_ts:
        last_dt = datetime.fromtimestamp(last_minute_ts)
        elapsed = time.time() - last_minute_ts
        time_str = last_dt.strftime("%H:%M:%S")

        if elapsed < 120:
            write_status = "WORKS"
            write_color = "#10b981"
        elif elapsed < 600:
            write_status = "DELAYED"
            write_color = "#f59e0b"
        else:
            write_status = "STALE"
            write_color = "#ef4444"

        _status_row(container, "Last Write", time_str, "#94a3b8")
        _status_row(container, "Write Status", write_status, write_color)
    else:
        _status_row(container, "Last Write", "No data yet", "#6b7280")
        _status_row(container, "Write Status", "WAITING", "#f59e0b")

    if errors:
        tk.Frame(container, bg=BORDER, height=1).pack(fill="x", pady=3)
        tk.Label(container, text="ERRORS:", font=(_MONO, 7, "bold"),
                 bg=PANEL, fg="#ef4444", anchor="w").pack(fill="x")
        for err in errors[:3]:
            tk.Label(container, text=err[:60], font=(_MONO, 7),
                     bg=PANEL, fg="#ef4444", anchor="w", wraplength=250).pack(fill="x")


def _status_row(parent, label, value, value_color):
    row = tk.Frame(parent, bg=PANEL)
    row.pack(fill="x", pady=0)

    tk.Label(row, text=label, font=(_MONO, 7),
             bg=PANEL, fg="#8a97ab", anchor="w", width=16).pack(side="left")
    tk.Label(row, text=value, font=(_MONO, 7, "bold"),
             bg=PANEL, fg=value_color, anchor="e").pack(side="right")
