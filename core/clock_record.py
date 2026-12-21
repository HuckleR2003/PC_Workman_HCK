"""core/clock_record.py - before and after (2.0.0, 2026-12-18).

You change something in MSI Afterburner or in the BIOS. Did it help? A
recording answers: it waits until the PC has real work (a game), collects one
minute of it, or more, and keeps the averages. Two recordings side by side say
what the change gave: clock, frames, temperature, watts, and how long a limit
was holding the card back.

It only listens to the live collector (hck_gpt.data.live_sensors). Nothing is
loaded, changed or started.

    recorder.start(seconds, note)  .stop()  .state() -> {"phase": idle|waiting|recording|done|failed, ...}
    records(), remove(id)          kept in data/cache/clock_records.json, the newest 12
    compare(a, b, lang)            {"rows": [(label, a, b, change, good)], "verdict", "tone", "note"}
"""
from __future__ import annotations

import os
import threading
import time

BUSY = 40.0                 # % of load that counts as work
WAIT_S = 600
KEEP = 12
TICK = 2.0


def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "clock_records.json")


def records() -> list:
    """Newest first."""
    from utils.prefs_io import load_json
    got = load_json(_path(), [])
    return [r for r in got if isinstance(r, dict) and r.get("id") and isinstance(r.get("v"), dict)] if isinstance(got, list) else []


def _save(rows: list) -> None:
    from utils.prefs_io import save_json
    os.makedirs(os.path.dirname(_path()), exist_ok=True)
    save_json(_path(), rows[:KEEP])


def remove(rid: str) -> None:
    _save([r for r in records() if r["id"] != rid])


def _live() -> dict:
    from hck_gpt.data import live_sensors
    return live_sensors.snapshot() or {}


def _front() -> tuple:
    """(frames per second or None, name of the game in front or '')."""
    fps, name = None, ""
    try:
        from core.fps_monitor import _foreground_pid, read_fps
        pid = _foreground_pid()
        fps = read_fps(pid) if pid else None
        import psutil
        from core import game_detect
        exe = psutil.Process(pid).name() if pid else ""
        if exe and game_detect.is_game(exe, pid):
            name = game_detect.display_name(exe)
    except Exception:
        pass
    return fps, name


def _num(s: dict, key: str):
    v = s.get(key)
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def is_work(s: dict) -> bool:
    return max(_num(s, "gpu_load") or 0, _num(s, "cpu_load") or 0) >= BUSY


_KEYS = ("gpu_clk_gr", "gpu_temp", "gpu_power", "gpu_load", "cpu_mhz", "cpu_load", "fps")


def summary(samples: list) -> dict:
    """Averages of what was really read; a value nobody measured is not there."""
    out = {}
    for k in _KEYS + ("cpu_temp",):
        got = [s[k] for s in samples if s.get(k) is not None]
        if len(got) >= max(3, len(samples) // 2):
            out[k] = round(sum(got) / len(got), 1)
            if k in ("gpu_temp", "cpu_temp"):
                out[k + "_max"] = max(got)
    for part in ("gpu", "cpu"):
        known = [s for s in samples if s.get(f"{part}_limit") is not None]
        if known:
            count: dict = {}
            for s in known:
                for why in s[f"{part}_limit"]:
                    count[why] = count.get(why, 0) + 1
            out[f"{part}_held"] = round(100.0 * sum(1 for s in known if s[f"{part}_limit"]) / len(known))
            if count:
                out[f"{part}_why"] = max(count, key=count.get)
    return out


def take(s: dict, fps=None) -> dict:
    """One sample out of the live values; an estimated temperature is not one."""
    row = {k: _num(s, k) for k in _KEYS if k != "fps"}
    row["fps"] = fps
    row["cpu_temp"] = _num(s, "cpu_temp") if s.get("cpu_temp_src") == "sensor" else None
    row["gpu_limit"] = list(s.get("gpu_limit") or ()) if s.get("gpu_limit_known") else None
    row["cpu_limit"] = list(s.get("cpu_limit") or ()) if _num(s, "cpu_limit_pct") else None
    return row


class Recorder:
    def __init__(self, live=_live, front=_front, tick: float = TICK, sleep=None):
        self._live, self._front, self._tick = live, front, tick
        self._sleep = sleep
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread = None
        self._s = {"phase": "idle"}

    def state(self) -> dict:
        with self._lock:
            return dict(self._s)

    def _set(self, **kw):
        with self._lock:
            self._s.update(kw)

    def busy(self) -> bool:
        return self.state()["phase"] in ("waiting", "recording")

    def start(self, seconds: int = 60, note: str = "") -> bool:
        if self.busy():
            return False
        self._stop = threading.Event()
        with self._lock:
            self._s = {"phase": "waiting", "seconds": seconds, "have": 0.0, "note": (note or "").strip()[:60], "id": "", "why": ""}
        self._thread = threading.Thread(target=self._run, args=(self._stop, seconds), name="clock_record", daemon=True)
        self._thread.start()
        return True

    def stop(self) -> None:
        self._stop.set()
        if self.busy():
            self._set(phase="idle")

    def _pause(self, stop) -> bool:
        if self._sleep is not None:
            self._sleep(self._tick)
            return stop.is_set()
        return stop.wait(self._tick)

    def _run(self, stop, seconds):
        try:
            self._listen(stop, seconds)
        except Exception as e:
            print(f"[clock_record] {e}")
            if not stop.is_set():
                self._set(phase="failed", why="error")

    def _listen(self, stop, seconds):
        samples, names, waited, idle, seen = [], {}, 0.0, 0.0, 0.0
        while not stop.is_set():
            s = self._live()
            fresh = (s.get("ts") or 0) != seen
            seen = s.get("ts") or 0
            if fresh and is_work(s):
                fps, name = self._front()
                samples.append(take(s, fps))
                if name:
                    names[name] = names.get(name, 0) + 1
                idle = 0.0
                self._set(phase="recording", have=min(seconds, len(samples) * self._tick))
                if len(samples) * self._tick >= seconds:
                    break
            elif samples:
                idle += self._tick
                if idle > 120:                      # the game was closed half way
                    self._set(phase="failed", why="stopped")
                    return
            else:
                waited += self._tick
                if waited > WAIT_S:
                    self._set(phase="failed", why="nothing")
                    return
            if self._pause(stop):
                return
        if stop.is_set():
            return
        now = time.time()
        rec = {"id": f"{now:.0f}-{len(samples)}", "ts": now, "seconds": seconds, "note": self.state().get("note", ""),
               "game": max(names, key=names.get) if names else "", "v": summary(samples)}
        _save([rec] + records())
        self._set(phase="done", id=rec["id"])


recorder = Recorder()


# ── side by side ──────────────────────────────────────────────────────────────
_ROWS = (("fps", "Klatki na sekundę", "Frames per second", " FPS", 0, +1),
         ("gpu_clk_gr", "Zegar karty", "Card clock", " MHz", 0, +1),
         ("gpu_temp", "Temperatura karty", "Card temperature", "°C", 0, -1),
         ("gpu_power", "Moc karty", "Card power", " W", 0, -1),
         ("gpu_held", "Karta na limicie", "Card at a limit", "% czasu|% of the time", 0, -1),
         ("cpu_mhz", "Zegar procesora", "Processor clock", " MHz", 0, +1),
         ("cpu_temp", "Temperatura procesora", "Processor temperature", "°C", 0, -1))
# a change smaller than this is the game, not your setting
_NOISE = {"fps": 0.02, "gpu_clk_gr": 0.01, "gpu_temp": 1.5, "gpu_power": 0.03, "gpu_held": 8.0, "cpu_mhz": 0.02, "cpu_temp": 1.5}


def _moved(key: str, a: float, b: float) -> bool:
    n = _NOISE[key]
    return abs(b - a) > (n if n > 1 else n * max(a, 1.0))


def compare(a: dict, b: dict, lang: str = "pl") -> dict:
    """a = before, b = after."""
    i = 0 if lang == "pl" else 1
    va, vb = a["v"], b["v"]
    rows = []
    for key, pl, en, unit, nd, way in _ROWS:
        if va.get(key) is None or vb.get(key) is None:
            continue
        unit = unit.split("|")[min(i, unit.count("|"))]
        d = vb[key] - va[key]
        moved = _moved(key, va[key], vb[key])
        rows.append(((pl, en)[i], f"{va[key]:.{nd}f}{unit}", f"{vb[key]:.{nd}f}{unit}",
                     f"{d:+.{nd}f}" if moved else "=", (d * way > 0) if moved else None))

    def step(key):
        """+1 better, -1 worse, 0 the same, None not measured."""
        if va.get(key) is None or vb.get(key) is None:
            return None
        if not _moved(key, va[key], vb[key]):
            return 0
        way = next(r[5] for r in _ROWS if r[0] == key)
        return 1 if (vb[key] - va[key]) * way > 0 else -1
    speed = step("fps")
    by_fps = speed is not None
    if not by_fps:
        speed = step("gpu_clk_gr")
    cool = max((s for s in (step("gpu_temp"), step("gpu_power")) if s is not None), default=0)
    worse = min((s for s in (step("gpu_temp"), step("gpu_power")) if s is not None), default=0)
    if speed is None:
        tone, text = "same", ("Za mało wspólnych pomiarów, żeby to ocenić.", "Too few shared readings to judge.")
    elif speed > 0 and worse >= 0:
        tone, text = "good", ("Szybciej i bez kosztu w temperaturze: ta zmiana się opłaciła.", "Faster with no cost in heat: the change paid off.")
    elif speed > 0:
        tone, text = "good", ("Szybciej, ale cieplej albo za więcej watów. Sprawdź, czy hałas Ci nie przeszkadza.",
                              "Faster, but hotter or with more watts. See if the noise is fine with you.")
    elif speed == 0 and cool > 0 and worse >= 0:
        tone, text = "good", ("Ta sama szybkość, a chłodniej lub oszczędniej. Tak wygląda dobry undervolt.",
                              "The same speed, cooler or with fewer watts. This is what a good undervolt looks like.")
    elif speed < 0:
        tone, text = "bad", ("Wolniej niż przedtem: cofnij tę zmianę o krok.", "Slower than before: take the change one step back.")
    elif worse < 0:
        tone, text = "bad", ("Szybkość ta sama, a cieplej albo więcej watów: ta zmiana nic nie dała.",
                             "The same speed with more heat or watts: the change gave nothing.")
    else:
        tone, text = "same", ("Bez wyraźnej różnicy: tyle samo, co przypadek w grze.", "No clear difference: no more than chance in a game.")
    note = ""
    if a.get("game") != b.get("game") or abs((va.get("gpu_load") or 0) - (vb.get("gpu_load") or 0)) > 12:
        note = ("Obciążenie w obu nagraniach było inne, więc wynik jest orientacyjny. Najlepiej nagraj to samo miejsce w tej samej grze.",
                "The load was different in the two recordings, so this is only a hint. Record the same place in the same game.")[i]
    elif not by_fps and speed is not None:
        note = ("Bez RTSS nie widzę klatek, więc porównuję zegar.", "Without RTSS I do not see the frames, so I compare the clock.")[i]
    return {"rows": rows, "verdict": text[i], "tone": tone, "note": note}
