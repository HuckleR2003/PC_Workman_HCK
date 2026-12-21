"""
core/simulation.py - made-up trouble, to see what the program says about it (2026-12-19)
=======================================================================================
The Debug centre runs a scenario (a processor at 96 degrees, a 12 V line that
jumps, a foreign program posing as svchost.exe) and shows what PC Workman would
have said, when, and what it kept to itself and why.

Nothing of it may reach the real history, so it does not run in PC Workman at
all. A second process is started with a data folder of its own. There the real
rules of hck_GPT (ProactiveMonitor, the policy, the voltage analyser, the
process guard) work on readings from a script, on a clock that runs fast. The
results go to one separate file:

    data/simulation/simulation.db     every run is labelled SIMULATION

No learning, no telemetry, no journal of the real program is touched: the
process does not know where they are. Its folder is removed at the end.

    start(scenario, minutes, peak, lang) -> Run     .alive() .stop()
    runs(), run(id)                      what was recorded
    main(argv)                           the second process (startup.py --simulate <file>)
"""
from __future__ import annotations

import json
import math
import os
import shutil
import sqlite3
import subprocess
import sys
import time

FLAG = "--simulate"
LABEL = "SIMULATION"
STEP_S, CYCLE_S = 5, 45                 # a sample; a look of the monitor, as in the program
MINUTES = (5, 15, 45)
REAL_S = 12.0                           # a run takes about this long, whatever its length
IMPOSTOR = "svchost.exe"

# id -> name, what happens, column on the chart, unit, (lowest, start, highest) peak,
#       lines on the chart, messages that count as "noticed"
SCENARIOS = {
    "cpu_hot": {"pl": ("Gorący procesor", "Temperatura rośnie, stoi na szczycie i opada."),
                "en": ("Hot processor", "The temperature climbs, stays at the top and falls."),
                "col": "cpu_temp", "unit": "°C", "peak": (70, 96, 105), "lines": (80, 90),
                "wants": ("cpu_temp_crit", "cpu_temp_warn", "temp_sustained")},
    "gpu_hot": {"pl": ("Gorąca karta", "To samo dla karty graficznej, jak przy zatkanych wentylatorach."),
                "en": ("Hot graphics card", "The same for the card, as with blocked fans."),
                "col": "gpu_temp", "unit": "°C", "peak": (70, 94, 110), "lines": (82, 92),
                "wants": ("gpu_temp_crit", "gpu_temp_warn", "gpu_temp_spike")},
    "power": {"pl": ("Skoki poboru karty", "Krótkie skoki mocy, a linia 12 V siada razem z nimi."),
              "en": ("Power spikes of the card", "Short jumps of power, and the 12 V line sags with them."),
              "col": "gpu_power", "unit": "W", "peak": (150, 420, 600), "lines": (),
              "wants": ("voltage_spike", "voltage_trend")},
    "volt": {"pl": ("Napięcie 12 V", "Linia 12 V wyskakuje ponad normę ATX."),
             "en": ("The 12 V line", "The 12 V line jumps above the ATX limit."),
             "col": "volt_12v", "unit": "V", "peak": (12.1, 13.0, 14.0), "lines": (11.4, 12.6),
             "wants": ("voltage_spike", "voltage_trend")},
    "storm": {"pl": ("Burza odczytów", "Wszystko skacze naraz: procesor, karta, temperatury."),
              "en": ("A storm of readings", "Everything jumps at once: processor, card, temperatures."),
              "col": "cpu_temp", "unit": "°C", "peak": (70, 99, 110), "lines": (80, 90),
              "wants": ("cpu_temp_crit", "cpu_temp_warn", "temp_sustained", "cpu_crit", "cpu_high", "gpu_temp_spike")},
    "ram": {"pl": ("Kończy się pamięć", "Zajętość RAM rośnie aż pod sufit."),
            "en": ("Running out of memory", "RAM use grows up to the ceiling."),
            "col": "ram", "unit": "%", "peak": (80, 97, 99), "lines": (), "wants": ("hot_ram", "ram_high")},
    "busy": {"pl": ("Program zjada procesor", "Obcy program bierze nagle większość procesora."),
             "en": ("A program eats the processor", "An unknown program suddenly takes most of the processor."),
             "col": "cpu", "unit": "%", "peak": (30, 88, 100), "lines": (), "wants": ("process_spike", "cpu_crit", "cpu_high")},
    "impostor": {"pl": ("Podszywający się proces", "Prawdziwy, nieszkodliwy program startuje pod nazwą svchost.exe z obcego folderu."),
                 "en": ("A process posing as another", "A real, harmless program starts as svchost.exe from a strange folder."),
                 "col": "", "unit": "", "peak": None, "lines": (), "wants": ("impostor",)},
}
COLS = ("cpu", "ram", "cpu_temp", "gpu_temp", "gpu_load", "gpu_power", "volt_12v")
CALM = {"cpu": 24.0, "ram": 56.0, "cpu_temp": 51.0, "gpu_temp": 48.0, "gpu_load": 18.0, "gpu_power": 62.0, "volt_12v": 12.05}


def folder() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "simulation")


def db_path() -> str:
    return os.path.join(folder(), "simulation.db")


def ours(exe: str) -> bool:
    """A program of a simulation: the real monitor has nothing to say about it."""
    return bool(exe) and os.path.normcase(os.path.abspath(exe)).startswith(os.path.normcase(os.path.abspath(folder())) + os.sep)


# ── the script ────────────────────────────────────────────────────────────────
def _wave(t: float, seed: float) -> float:
    """Small movement around the value, the same every time."""
    return math.sin(t / 7.0 + seed) * 0.6 + math.sin(t / 2.3 + seed * 3) * 0.4


def _hill(x: float) -> float:
    """0 at the ends, 1 on the plateau: calm, up, stays, down."""
    if x < 0.15 or x > 0.95:
        return 0.0
    if x < 0.40:
        return (x - 0.15) / 0.25
    return 1.0 if x < 0.80 else max(0.0, (0.95 - x) / 0.15)


def reading(scenario: str, t: float, total: float, peak: float) -> dict:
    """What the sensors say t seconds into the scenario."""
    r = {k: v + _wave(t, i) * (0.02 if k == "volt_12v" else 1.2) for i, (k, v) in enumerate(CALM.items())}
    x, h = t / max(1.0, total), _hill(t / max(1.0, total))
    if scenario == "cpu_hot":
        r["cpu_temp"] += (peak - CALM["cpu_temp"]) * h
        r["cpu"] += 45 * h
    elif scenario == "gpu_hot":
        r["gpu_temp"] += (peak - CALM["gpu_temp"]) * h
        r["gpu_load"] += 78 * h
    elif scenario == "power":
        on = 0.15 < x < 0.9 and int(t / STEP_S) % 6 == 0
        r["gpu_load"] += 60 * h
        r["gpu_power"] += 120 * h
        if on:
            r["gpu_power"] = peak + _wave(t, 2) * 5
            r["volt_12v"] = 12.05 - 1.1 * min(1.0, peak / 600.0)
    elif scenario == "volt":
        if 0.2 < x < 0.9 and int(t / STEP_S) % 12 in (0, 1):
            r["volt_12v"] = peak
    elif scenario == "storm":
        if x > 0.1:
            n = int(t / STEP_S)
            j = [(math.sin(n * k) + 1) / 2 for k in (12.9, 78.2, 37.7)]
            r["cpu"], r["cpu_temp"] = 20 + 79 * j[0], 45 + (peak - 45) * j[1]
            r["gpu_temp"], r["gpu_load"] = 45 + (peak - 50) * j[2], 100 * j[0]
            r["gpu_power"] = 60 + 300 * j[2]
    elif scenario == "ram":
        r["ram"] = min(99.5, CALM["ram"] + (peak - CALM["ram"]) * min(1.0, x / 0.6)) + _wave(t, 1) * 0.3
    elif scenario == "busy":
        r["cpu"] = CALM["cpu"] * (1 - h) + peak * h
        r["busy"] = max(0.0, peak - 12) * h
    r["cpu"], r["ram"], r["gpu_load"] = (max(0.0, min(100.0, r[k])) for k in ("cpu", "ram", "gpu_load"))
    return r


# ── the file ──────────────────────────────────────────────────────────────────
_SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL, label TEXT, scenario TEXT,
    minutes INTEGER, peak REAL, status TEXT, note TEXT);
CREATE TABLE IF NOT EXISTS samples (run INTEGER, t REAL, %s);
CREATE TABLE IF NOT EXISTS events (run INTEGER, t REAL, type TEXT, outcome TEXT, channel TEXT, text TEXT);
CREATE INDEX IF NOT EXISTS s_run ON samples(run, t);
""" % ", ".join(f"{c} REAL" for c in COLS)


def _open(path: str = None):
    path = path or db_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    con = sqlite3.connect(path, timeout=15)
    con.execute("PRAGMA journal_mode=WAL")          # the page reads while the second process writes
    con.row_factory = sqlite3.Row
    con.executescript(_SCHEMA)
    return con


def runs(limit: int = 12) -> list:
    if not os.path.exists(db_path()):
        return []
    con = _open()
    try:
        out = [dict(r) for r in con.execute("SELECT * FROM runs ORDER BY id DESC LIMIT ?", (limit,))]
        for r in out:
            r.update(verdict(r["scenario"], [dict(e) for e in con.execute("SELECT * FROM events WHERE run=? ORDER BY t", (r["id"],))]))
        return out
    finally:
        con.close()


def run(run_id: int) -> dict | None:
    if not os.path.exists(db_path()):
        return None
    con = _open()
    try:
        r = con.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if r is None:
            return None
        out = dict(r)
        out["samples"] = [dict(x) for x in con.execute("SELECT * FROM samples WHERE run=? ORDER BY t", (run_id,))]
        out["events"] = [dict(x) for x in con.execute("SELECT * FROM events WHERE run=? ORDER BY t", (run_id,))]
        out.update(verdict(out["scenario"], out["events"]))
        return out
    finally:
        con.close()


def clear() -> None:
    """Forget all runs (the user's click)."""
    con = _open()
    try:
        con.executescript("DELETE FROM runs; DELETE FROM samples; DELETE FROM events;")
    finally:
        con.close()


def verdict(scenario: str, events: list) -> dict:
    """Did it notice? {"seen": said | held | no, "after": seconds, "what": type}"""
    wants = SCENARIOS.get(scenario, {}).get("wants", ())
    mine = [e for e in events if e["type"] in wants]
    said = [e for e in mine if e["outcome"] == "sent"]
    first = (said or mine or [None])[0]
    return {"seen": "said" if said else "held" if mine else "no", "after": first["t"] if first else None,
            "what": first["type"] if first else ""}


def crossed(scenario: str, samples: list) -> float | None:
    """When the reading first left its limits; None where there are none."""
    sc = SCENARIOS.get(scenario, {})
    lines, col = sc.get("lines") or (), sc.get("col")
    if not lines:
        return None
    bad = (lambda v: v < lines[0] or v > lines[-1]) if sc["unit"] == "V" else (lambda v: v >= lines[0])
    return next((s["t"] for s in samples if bad(s[col])), None)


def held_text(outcome: str, lang: str = "pl") -> str:
    """Why a message stayed inside."""
    table = {"held:budget": ("za dużo wiadomości w pół godziny", "too many messages in half an hour"),
             "held:day": ("limit na dziś", "the limit for today"),
             "held:duplicate": ("to samo już padło", "already said"),
             "held:setting_off": ("wyłączone w ustawieniach", "switched off in the settings")}
    pair = table.get(outcome) or (("uznane za mało ważne", "judged not worth it") if outcome.startswith("held:policy") else (outcome, outcome))
    return pair[0 if lang == "pl" else 1]


# ── from PC Workman ───────────────────────────────────────────────────────────
class Run:
    def __init__(self, proc, run_id, home):
        self.proc, self.id, self.home = proc, run_id, home

    def alive(self) -> bool:
        return self.proc.poll() is None

    def stop(self) -> None:
        if self.alive():
            self.proc.terminate()
        self.tidy()

    def tidy(self) -> None:
        """Its folder goes; only the results file stays."""
        try:
            self.proc.wait(timeout=5)
        except Exception:
            return
        for name in _children_left(self.home):
            try:
                name.kill()
            except Exception:
                pass
        for _ in range(10):
            shutil.rmtree(self.home, ignore_errors=True)
            if not os.path.exists(self.home):
                break
            time.sleep(0.1)
        con = _open()
        try:
            con.execute("UPDATE runs SET status='stopped' WHERE id=? AND status='running'", (self.id,))
            con.commit()
        finally:
            con.close()


def _children_left(home: str) -> list:
    """The harmless impostor, if its starter was ended before it."""
    import psutil
    out, root = [], os.path.normcase(os.path.abspath(home)) + os.sep
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower() == IMPOSTOR and os.path.normcase(p.exe()).startswith(root):
                out.append(p)
        except Exception:
            continue
    return out


def start(scenario: str, minutes: int = 15, peak: float = None, lang: str = "pl", real_s: float = REAL_S) -> Run:
    spec_s = SCENARIOS[scenario]
    if spec_s["peak"]:
        lo, mid, hi = spec_s["peak"]
        peak = float(max(lo, min(hi, mid if peak is None else peak)))
    else:
        peak, minutes = 0.0, 1
    from utils.paths import APP_DIR
    con = _open()
    try:
        cur = con.execute("INSERT INTO runs (ts, label, scenario, minutes, peak, status, note) VALUES (?,?,?,?,?,'running','')",
                          (time.time(), LABEL, scenario, int(minutes), peak))
        run_id = cur.lastrowid
        con.commit()
    finally:
        con.close()
    home = os.path.join(folder(), f"run_{run_id}")
    os.makedirs(os.path.join(home, "settings"), exist_ok=True)
    try:                                    # the same choices about messages as the user's
        shutil.copy2(os.path.join(APP_DIR, "settings", "app_settings.json"), os.path.join(home, "settings"))
    except OSError:
        pass
    spec = {"run": run_id, "scenario": scenario, "minutes": int(minutes), "peak": peak, "lang": lang,
            "db": db_path(), "home": home, "real_s": real_s}
    path = os.path.join(home, "spec.json")
    from utils.prefs_io import save_json
    if not save_json(path, spec):
        raise OSError(f"could not write {path}")
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cmd = [sys.executable, FLAG, path] if getattr(sys, "frozen", False) else [sys.executable, os.path.join(root, "startup.py"), FLAG, path]
    env = dict(os.environ, PCW_APP_DIR=home, LOCALAPPDATA=home, APPDATA=home, PCW_SIMULATION="1", PYINSTALLER_RESET_ENVIRONMENT="1")
    proc = subprocess.Popen(cmd, env=env, creationflags=0x08000000 if os.name == "nt" else 0, close_fds=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return Run(proc, run_id, home)


# ── the second process ────────────────────────────────────────────────────────
class _Clock:
    """The time module with a clock that follows the script."""

    def __init__(self, t0: float):
        self.t0, self.at = t0, 0.0

    def time(self):
        return self.t0 + self.at

    def __getattr__(self, name):
        return getattr(time, name)


def main(argv: list) -> int:
    with open(argv[argv.index(FLAG) + 1], encoding="utf-8") as f:
        spec = json.load(f)
    from utils.paths import APP_DIR
    if os.path.normcase(os.path.abspath(APP_DIR)) != os.path.normcase(os.path.abspath(spec["home"])):
        return 3                            # never in a folder with real data
    con = _open(spec["db"])
    try:
        (_impostor if spec["scenario"] == "impostor" else _script)(con, spec)
        con.execute("UPDATE runs SET status='done' WHERE id=?", (spec["run"],))
        con.commit()
        return 0
    except Exception as e:
        con.execute("UPDATE runs SET status='failed', note=? WHERE id=?", (f"{type(e).__name__}: {e}"[:300], spec["run"]))
        con.commit()
        return 1
    finally:
        con.close()


def _monitor(spec, say):
    """The real monitor of hck_GPT; what it would say goes to say()."""
    from hck_gpt.memory import proactive_monitor as pm
    m = pm.ProactiveMonitor()
    m.set_language(spec["lang"])
    m._journal = lambda event_type, msg, outcome, score=None, channel="chat", context=None: say(event_type, outcome, channel, msg)
    return pm, m


def _script(con, spec) -> None:
    from types import SimpleNamespace as NS
    from unittest import mock
    import psutil
    total, now = spec["minutes"] * 60, {}
    n = int(total / STEP_S) + 1
    clock = _Clock(time.time() - total - 5)

    def say(kind, outcome, channel, msg):
        con.execute("INSERT INTO events VALUES (?,?,?,?,?,?)", (spec["run"], clock.at, kind, outcome, channel, msg))

    volts = _Volts(clock)
    pm, m = _monitor(spec, say)
    live = lambda *a, **k: {"cpu_temp": now["cpu_temp"], "cpu_temp_src": "sensor", "gpu_temp": now["gpu_temp"], "gpu_load": now["gpu_load"],
                            "gpu_power": now["gpu_power"], "cpu_load": now["cpu"]}

    class Rows:
        def look(self):
            return [(os.getppid(), "strange_tool.exe", now.get("busy", 0.0) * (psutil.cpu_count() or 1), 0)] if now.get("busy") else []

    patches = [mock.patch.object(pm, "time", clock), mock.patch.object(pm, "_cpu_pct", lambda *a, **k: now["cpu"]),
               mock.patch("psutil.cpu_percent", lambda *a, **k: now["cpu"]),
               mock.patch("psutil.virtual_memory", lambda: NS(percent=now["ram"], total=16 << 30, available=int((16 << 30) * (1 - now["ram"] / 100)))),
               mock.patch("psutil.cpu_freq", lambda *a, **k: NS(current=4000.0, max=4000.0, min=800.0)),
               mock.patch("hck_gpt.data.live_sensors.snapshot", live),
               mock.patch("hck_gpt.context.system_context.system_context.snapshot", live),
               mock.patch("core.space_reminder.check", lambda *a, **k: None), mock.patch("utils.process_table.Load", Rows),
               mock.patch.object(pm.ProactiveMonitor, "_update_banner", lambda *a, **k: None)]
    for p in patches:
        p.start()
    m._session_start = clock.time()
    began, cycle = time.monotonic(), 0
    for i in range(n):
        clock.at = float(i * STEP_S)
        now.clear()
        now.update(reading(spec["scenario"], clock.at, total, spec["peak"]))
        con.execute("INSERT INTO samples VALUES (?,?,%s)" % ",".join("?" * len(COLS)), (spec["run"], clock.at, *(round(now[c], 3) for c in COLS)))
        volts.add(now)
        if i and clock.at % CYCLE_S == 0:
            cycle += 1
            m._check_system()
            if m._sensors_due(cycle):
                m._check_deepmonitor()
            if cycle % 4 == 0:
                volts.look()
                m._check_voltage_rails()
        con.commit()
        wait = began + spec["real_s"] * (i + 1) / n - time.monotonic()
        if wait > 0:
            time.sleep(wait)


class _Volts:
    """The voltage analyser reads a database: it gets one of its own, with three
    quiet days in it, so that it knows what is normal."""

    def __init__(self, clock):
        from hck_gpt.data import metrics_store as ms
        self.clock = clock
        os.makedirs(os.path.dirname(ms._DB_PATH), exist_ok=True)
        self.con = sqlite3.connect(ms._DB_PATH, timeout=5)
        self.con.executescript(ms._SCHEMA_SQL)
        t0 = clock.t0
        for i in range(864, 0, -1):
            self._row(t0 - i * 300, {k: v + _wave(i * 37.0, j) * (0.02 if k == "volt_12v" else 1.2) for j, (k, v) in enumerate(CALM.items())})
        self.con.commit()
        self.peaks, self.last = {}, t0
        self.look()

    def _row(self, ts, r, peaks=None):
        self.con.execute("INSERT INTO deepmonitor_snapshots (ts, date_str, cpu_load, cpu_temp, gpu_temp, gpu_load, gpu_power, ram_pct, mb_volt_12v, "
                         "mb_volt_5v, mb_volt_33v, mb_volt_vcore, mb_volt_gpu, mb_source, peaks_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'lhm',?)",
                         (ts, time.strftime("%Y-%m-%d", time.localtime(ts)), r["cpu"], r["cpu_temp"], r["gpu_temp"], r["gpu_load"], r["gpu_power"],
                          r["ram"], r["volt_12v"], 5.02, 3.31, 1.1, 0.95, peaks))

    def add(self, r):
        """As the program does it: one row in five minutes, with the lowest and
        highest value seen in between."""
        ts = self.clock.time()
        for col, key in (("mb_volt_12v", "volt_12v"), ("gpu_temp", "gpu_temp"), ("cpu_temp", "cpu_temp")):
            lo, hi, lts, hts = self.peaks.get(col, (r[key], r[key], ts, ts))
            self.peaks[col] = (min(lo, r[key]), max(hi, r[key]), ts if r[key] < lo else lts, ts if r[key] > hi else hts)
        if ts - self.last >= 300:
            self._row(ts, r, json.dumps({k: list(v) for k, v in self.peaks.items()}))
            self.con.commit()
            self.peaks, self.last = {}, ts

    def look(self):
        from core.voltage_analyzer import voltage_analyzer as va
        va.rebuild(force=True)


def _impostor(con, spec) -> None:
    """A real process, a harmless one: waitfor.exe of Windows waits for a signal
    that never comes, under the name of a system process, in our own folder."""
    real = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "waitfor.exe")
    fake = os.path.join(spec["home"], IMPOSTOR)
    shutil.copyfile(real, fake)
    began = time.monotonic()

    def say(kind, outcome, channel, msg):
        con.execute("INSERT INTO events VALUES (?,?,?,?,?,?)", (spec["run"], round(time.monotonic() - began, 1), kind, outcome, channel, msg))
        con.commit()

    _, m = _monitor(spec, say)
    proc = subprocess.Popen([fake, f"PCWSIM{spec['run']}", "/t", "30"], creationflags=0x08000000, close_fds=True,
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        while time.monotonic() - began < spec["real_s"] and not m.seen_impostors:
            time.sleep(0.5)
            m._check_impostors(simulated=True)
        time.sleep(min(2.0, spec["real_s"] / 4))
    finally:
        proc.kill()
        proc.wait(timeout=5)
