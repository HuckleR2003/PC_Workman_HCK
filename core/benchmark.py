"""core/benchmark.py - this PC against itself (2.0.0, 2026-12-19).

One button, points at the end, and the points stay on a list. They are compared
only with the earlier results of the same PC: did the new cooler, the XMP
switch, the driver or a year of dust change anything? Nothing is sent anywhere
and nobody is ranked.

    modes      all (processor + memory + graphics card), cpu, ram, gpu, disk
    measuring  always the same windows, whatever time was chosen, so a one-minute
               run and a ten-minute run give the same points:
                 one core 8 s, all cores 18 s, memory 10 s, graphics card 18 s
    the rest   of the chosen time keeps the parts at work. It gives no points:
               it shows how much of the speed is left when everything is hot

    Points: 1000 is about what the PC gave that PC Workman was built on. The
    number has no meaning between two computers; the page says so.

Safety: stops at the temperature limit (processor 95 °C on a real sensor, the
card a little below the point where its maker slows it down), when a processor
without a sensor loses almost half of its clock, and when the user says so. The
run marks its time (core/bench_state.py), so nothing is learned from it and no
alert comes from it. No clock, voltage or power limit is ever written.

    runner.start(mode, minutes) .stop() .state()
    results() remove(id) put_back(row)       data/cache/benchmarks.json
    compare(new, old, lang)  judge(row, earlier, lang)
"""
from __future__ import annotations

import hashlib
import math
import os
import statistics
import sys
import threading
import time
import zlib

from core import bench_state

ENGINE = 1                      # raise it when the work itself changes
MODES = ("all", "cpu", "ram", "gpu", "disk")
MINUTES = (1, 3, 5, 10, 15)
BEST_MINUTES = 3                # the recommended one
CPU_STOP_C = 95.0
GPU_STOP_C = 90.0
NOISE = 3.0                     # % two runs differ by without any reason
KEEP, KEEP_TRACE = 60, 12
WINDOW = {"cpu1": 8.0, "cpu": 18.0, "ram": 10.0, "gpu": 18.0}
WARM = {"cpu1": 1.0, "cpu": 2.0, "ram": 0.0, "gpu": 3.0}
CALM_S = 3.0

# what 1000 points are: rounds, GB/s, million reads, frames (see the note above)
REF = {"cpu1": 130.0, "cpu": 1030.0, "copy": 7.3, "random": 86.0, "gpu": 71.5}


def _lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _t(lang: str, pl: str, en: str) -> str:
    return en if lang == "en" else pl


def engine_key() -> str:
    """Results made by a different engine are not comparable: another Python or
    another numpy does the same work at another speed."""
    try:
        import numpy
        nv = numpy.__version__
    except Exception:
        nv = "-"
    return f"{ENGINE}/{sys.version_info[0]}.{sys.version_info[1]}/{zlib.ZLIB_RUNTIME_VERSION}/{nv}"


# ── the work ──────────────────────────────────────────────────────────────────
def _page() -> bytes:
    """256 KB that looks like text: the same bytes every time."""
    out, seed = bytearray(), hashlib.sha256(b"pcworkman").digest()
    words = [seed[i:i + 2 + i % 7] for i in range(24)]
    while len(out) < 1 << 18:
        seed = hashlib.sha256(seed).digest()
        for b in seed:
            out += words[b % 24]
    return bytes(out[:1 << 18])


class Cores:
    """n threads doing rounds: a hash, a compression and powers of 100 thousand
    numbers. Each step runs outside of Python's lock for a millisecond or more,
    so the threads really work side by side."""

    def __init__(self, n: int, gentle: bool = True):
        import numpy as np
        self.n, self._stop, self.counts = n, threading.Event(), [0] * n
        self._buf, self._page = hashlib.sha256(b"x").digest() * (1 << 14), _page()
        rnd = np.random.RandomState(7)
        self._a, self._b = rnd.rand(100_000) + 1.0, rnd.rand(100_000) * 3.0
        self._gentle = gentle
        self._threads = [threading.Thread(target=self._work, args=(i,), daemon=True, name=f"bench_cpu_{i}") for i in range(n)]

    def start(self):
        for t in self._threads:
            t.start()
        return self

    def _work(self, i):
        import numpy as np
        if self._gentle:                # the windows of other programs stay usable
            try:
                import ctypes
                k = ctypes.WinDLL("kernel32")
                k.GetCurrentThread.restype = ctypes.c_void_p
                k.SetThreadPriority.argtypes = [ctypes.c_void_p, ctypes.c_int]
                k.SetThreadPriority(k.GetCurrentThread(), -1)
            except Exception:
                pass
        out = np.empty_like(self._a)
        while not self._stop.is_set():
            hashlib.sha256(self._buf).digest()
            zlib.compress(self._page, 6)
            np.power(self._a, self._b, out=out)
            self.counts[i] += 1

    def total(self) -> int:
        return sum(self.counts)

    def stop(self):
        self._stop.set()
        for t in self._threads:
            t.join(timeout=5)


class Memory:
    """Copying 128 MB, and reading two million places in random order."""

    MB = 128

    def __init__(self):
        import numpy as np
        n = self.MB * (1 << 20) // 8
        self.src = np.arange(n, dtype=np.uint64)
        self.dst = np.empty_like(self.src)
        self.dst[:] = 0
        self.idx = np.random.RandomState(11).randint(0, n, 1 << 21).astype(np.intp)
        self.out = np.empty(1 << 21, dtype=np.uint64)
        self.copy, self.random = [], []

    def round(self, threads: int = 4) -> None:
        import numpy as np
        n, cut = len(self.src), len(self.src) // threads
        t = time.perf_counter()
        ts = [threading.Thread(target=np.copyto, args=(self.dst[i * cut:(i + 1) * cut if i < threads - 1 else n],
                                                       self.src[i * cut:(i + 1) * cut if i < threads - 1 else n])) for i in range(threads)]
        for x in ts:
            x.start()
        for x in ts:
            x.join()
        self.copy.append(self.src.nbytes / 1e9 / (time.perf_counter() - t))
        t = time.perf_counter()
        np.take(self.src, self.idx, out=self.out, mode="wrap")
        self.random.append(len(self.idx) / 1e6 / (time.perf_counter() - t))

    def result(self) -> dict:
        """The upper middle of the rounds: a program in the background can only slow one down."""
        def top(xs):
            xs = sorted(xs)
            return xs[int(len(xs) * 0.75)] if xs else 0.0
        return {"copy": round(top(self.copy), 2), "random": round(top(self.random), 1)}


def points(part: str, got: dict) -> int | None:
    """One number for a part from what was measured."""
    try:
        if part == "cpu":
            v = (got["cpu"] / REF["cpu"]) ** 0.7 * (got["cpu1"] / REF["cpu1"]) ** 0.3
        elif part == "ram":
            v = math.sqrt(got["copy"] / REF["copy"] * got["random"] / REF["random"])
        else:
            v = got["fps"] / REF["gpu"]
        return int(round(v * 1000)) or None
    except (KeyError, TypeError, ZeroDivisionError):
        return None


def overall(parts: dict) -> int | None:
    s = [(parts.get(p) or {}).get("score") for p in ("cpu", "ram", "gpu")]
    return int(round((s[0] * s[1] * s[2]) ** (1 / 3))) if all(s) else None


# ── the PC around the test ────────────────────────────────────────────────────
def surroundings() -> dict:
    """What can explain a different result later. Slow, off the UI thread."""
    c = {}
    try:
        from core import system_changes
        v = system_changes.current()
        c["windows"], c["driver"] = v.get("windows") or "", v.get("gpu_driver") or ""
    except Exception:
        pass
    try:
        from core import guide_checks
        f = guide_checks.ram_facts()
        c["ram_mhz"], c["ram_sticks"] = f.get("running") or 0, f.get("used") or 0
    except Exception:
        pass
    try:
        import psutil
        c["ram_gb"] = round(psutil.virtual_memory().total / 2 ** 30)
        b = psutil.sensors_battery()
        c["battery"] = bool(b is not None and b.power_plugged is False)
    except Exception:
        pass
    try:
        from core.pc_insight import cpu_profile
        c["cpu"] = cpu_profile().get("name") or ""
    except Exception:
        pass
    try:
        from core.gpt_actions import _backend
        c["plan"] = next((p[1] for p in _backend.power_plans() if p[2]), "")
    except Exception:
        pass
    return c


def calm(seconds: float = CALM_S, stop=None) -> dict:
    """How busy the PC is before we start, and with what."""
    import psutil
    seen = {}
    for p in psutil.process_iter(["name"]):
        try:
            if p.pid not in (0, os.getpid()):
                p.cpu_percent(None)
                seen[p.pid] = p
        except psutil.Error:
            continue
    psutil.cpu_times_percent(None)
    a = psutil.cpu_times()
    (stop or threading.Event()).wait(seconds)
    b = psutil.cpu_times()
    total = sum(b) - sum(a)
    load = 100.0 * (1 - (b.idle - a.idle) / total) if total > 0 else 0.0
    by = {}
    for p in seen.values():
        try:
            by[p.info["name"]] = by.get(p.info["name"], 0.0) + p.cpu_percent(None) / (os.cpu_count() or 1)
        except psutil.Error:
            continue
    who = max(by, key=by.get) if by else ""
    gpu = 0.0
    try:
        from hck_gpt.data import live_sensors
        gpu = float((live_sensors.snapshot() or {}).get("gpu_load") or 0)
    except Exception:
        pass
    return {"load": round(max(0.0, load), 1), "who": who if who and by[who] >= 4 else "", "gpu": round(gpu, 1)}


def gpu_stop_at() -> float:
    try:
        from core import gpu_limits
        slow = gpu_limits.read().get("t_slow")
        return min(GPU_STOP_C, slow - 2) if slow else GPU_STOP_C - 2
    except Exception:
        return GPU_STOP_C - 2


def sample(phase: str, t0: float) -> dict:
    """One line of readings; a value nobody measured is None."""
    from core.stability_test import take_sample
    s = take_sample(phase, t0)
    out = {"t": s["t"], "phase": phase, "cpu": s["load"] if s["load"] >= 0 else None,
           "cpu_temp": s["temp"] if s["temp_src"] == "sensor" and s["temp"] > 0 else None,
           "mhz": s["mhz"] if s["mhz"] > 0 else None, "cpu_limit": s["limit"] if s["limit"] >= 0 else None,
           "cpu_w": s["power"] if s["power"] > 0 else None,
           "gpu": None, "gpu_temp": None, "gpu_mhz": None, "gpu_w": None, "gpu_held": None, "raw": s}
    try:
        from core.live_collector import fetch_gpu_smi
        g = fetch_gpu_smi()
        if g.get("ok"):
            from core import throttle
            out.update(gpu=g["usage"], gpu_temp=g["temp"], gpu_mhz=float(g["clk_gr"]), gpu_w=g["power"])
            if g.get("reasons") is not None:
                out["gpu_held"] = list(throttle.gpu_reasons(g["reasons"], g["usage"]))
    except Exception:
        pass
    return out


def plan(mode: str, minutes: float) -> list:
    """[(step, seconds)]: the measuring windows first, then the long work."""
    if mode == "disk":
        return [("disk", 0.0)]
    parts = {"all": ("cpu1", "cpu", "ram", "gpu"), "cpu": ("cpu1", "cpu"), "ram": ("ram",), "gpu": ("gpu",)}[mode]
    steps = [(p, WINDOW[p]) for p in parts]
    left = max(0.0, minutes * 60 - CALM_S - sum(s for _, s in steps))
    share = {"all": (("long_cpu", 0.45), ("long_gpu", 0.45), ("check_ram", 0.10)), "cpu": (("long_cpu", 1.0),),
             "gpu": (("long_gpu", 1.0),), "ram": (("check_ram", 1.0),)}[mode]
    if left >= 15:
        steps += [(k, round(left * w, 1)) for k, w in share]
    elif mode in ("all", "ram"):
        steps.append(("check_ram", max(3.0, left)))
    return steps


# ── the run ───────────────────────────────────────────────────────────────────
class _Halt(Exception):
    pass


class Runner:
    """One benchmark at a time, in its own thread; the page reads state()."""

    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread, self.scene = None, None
        self._s = {"phase": "idle"}
        self.trace: list = []

    def state(self) -> dict:
        with self._lock:
            return dict(self._s)

    def _set(self, **kw):
        with self._lock:
            self._s.update(kw)

    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, mode: str = "all", minutes: float = BEST_MINUTES, windows: dict = None, folder: str = None) -> bool:
        """windows: shorter measuring, for the tests of this file."""
        if self.busy() or mode not in MODES:
            return False
        self._stop = threading.Event()
        self.trace = []
        steps = plan(mode, minutes)
        if windows is not None:
            steps = [(k, windows.get(k, s)) for k, s in steps if windows.get(k, s)]
        total = CALM_S + sum(s for _, s in steps)
        with self._lock:
            self._s = {"phase": "calm", "mode": mode, "minutes": minutes, "steps": [k for k, _ in steps], "step": "calm",
                       "done": [], "elapsed": 0.0, "total": total, "last": None, "live": None, "parts": {}, "result": None, "why": ""}
        self._thread = threading.Thread(target=self._run, args=(mode, minutes, steps, folder), daemon=True, name="benchmark")
        self._thread.start()
        return True

    def stop(self) -> None:
        self._set(why=self.state().get("why") or "user")
        self._stop.set()

    def wait(self, timeout: float = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    # ── watching ──────────────────────────────────────────────────────────────
    def _watch(self, t0, over, gpu_stop):
        low, early = 0, []
        while not over.is_set():
            try:
                s = sample(self.state().get("step", ""), t0)
            except Exception:
                over.wait(1.0)
                continue
            self.trace.append(s)
            self._set(last={k: v for k, v in s.items() if k != "raw"})
            why = ""
            if s["cpu_temp"] is not None and s["cpu_temp"] >= CPU_STOP_C:
                why = "cpu_heat"
            elif s["gpu_temp"] is not None and s["gpu_temp"] >= gpu_stop:
                why = "gpu_heat"
            elif s["cpu_temp"] is None and s["mhz"] and s["phase"] in ("cpu", "long_cpu"):
                # no thermometer: a clock that falls to almost a half says enough
                early.append(s["mhz"])
                low = low + 1 if len(early) > 5 and s["mhz"] < 0.55 * statistics.median(early[:8]) else 0
                if low >= 5:
                    why = "clock"
            if why and not self._stop.is_set():
                self._set(why=why, why_at=s["cpu_temp"] if why == "cpu_heat" else s["gpu_temp"] if why == "gpu_heat" else s["mhz"])
                self._stop.set()
            over.wait(0.7)

    def _clock(self, t0, over):
        while not over.wait(0.25):
            self._set(elapsed=round(time.time() - t0, 2))

    def _pause(self, seconds):
        if self._stop.wait(seconds):
            raise _Halt

    # ── steps ─────────────────────────────────────────────────────────────────
    def _cores(self, seconds, n, warm, gentle=True):
        """Rounds per second after the warm-up, and the list of every second."""
        c = Cores(n, gentle).start()
        marks, t0 = [(0.0, 0)], time.perf_counter()
        try:
            while time.perf_counter() - t0 < seconds:
                self._pause(min(1.0, max(0.05, seconds - (time.perf_counter() - t0))))
                marks.append((time.perf_counter() - t0, c.total()))
                if len(marks) > 2:
                    self._set(live={"rounds": round((marks[-1][1] - marks[-2][1]) / max(0.01, marks[-1][0] - marks[-2][0]))})
        finally:
            c.stop()
        seen = [m for m in marks if m[0] >= warm] or marks
        if len(seen) < 2:
            seen = marks
        return (seen[-1][1] - seen[0][1]) / max(0.01, seen[-1][0] - seen[0][0]), marks

    def _scene(self, seconds, warm):
        from core import gpu_load
        sc = self.scene = gpu_load.Scene(seconds + 20)          # ended by us; the rest is only a safety margin
        first, st = None, {}
        try:
            if not sc.start():
                return None, {"error": "driver"}
            asked = time.time()
            while True:
                self._pause(0.3)
                st = sc.state()
                if st.get("error") or (not sc.alive() and not st.get("done")):
                    return None, st if st.get("error") else {"error": "driver"}
                marks = st.get("marks") or []
                if marks:
                    first = first or time.time()
                    now = gpu_load.rate(marks, marks[-1][0] - 2.5, marks[-1][0])
                    if now:
                        self._set(live={"fps": round(now, 1)}, gpu_name=st.get("gpu", ""))
                    if marks[-1][0] >= seconds:
                        break
                elif time.time() - asked > 25:
                    return None, {"error": "driver"}
            return gpu_load.rate(marks, warm, seconds + 1), st
        finally:
            sc.stop()
            self.scene = None

    def _run(self, mode, minutes, steps, folder):
        t0 = time.time()
        over = threading.Event()
        got, hold, extra = {}, {}, {}
        bench_state.begin(t0)
        try:
            import ctypes
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)      # do not fall asleep in the middle
        except Exception:
            pass
        watch = None
        ctx, quiet = {}, {"load": 0.0, "who": "", "gpu": 0.0}
        failed = ""
        try:
            box = {}
            side = threading.Thread(target=lambda: box.update(surroundings()), daemon=True, name="bench_context")
            quiet = calm(CALM_S, self._stop)
            side.start()
            side.join(timeout=12)                   # before any load: it starts PowerShell once
            ctx = dict(box)
            t0 = time.time() - CALM_S
            watch = threading.Thread(target=self._watch, args=(t0, over, gpu_stop_at()), daemon=True, name="bench_watch")
            watch.start()
            threading.Thread(target=self._clock, args=(t0, over), daemon=True, name="bench_clock").start()
            for step, seconds in steps:
                if self._stop.is_set():
                    raise _Halt
                self._set(step=step, phase="run", live=None)
                self._one(step, seconds, got, hold, extra, folder)
                self._set(done=self.state()["done"] + [step], parts=self._parts(got, extra))
            if mode != "disk":                      # a game opened in the middle
                after = calm(1.5, self._stop)
                if after["load"] > quiet["load"]:
                    quiet = dict(after, gpu=quiet["gpu"])
        except _Halt:
            pass
        except Exception as e:
            print(f"[benchmark] {e}")
            failed = "error"
        finally:
            over.set()
            bench_state.end()
            try:
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
            except Exception:
                pass
        if watch is not None:
            watch.join(timeout=4)
        why = failed or self.state().get("why") or ""
        row = self._row(mode, minutes, t0, got, hold, extra, ctx, quiet, why)
        kept = bool(row["parts"] or row.get("disk"))
        if kept:
            _add(row)
        self._set(phase="done", step="", result=row if kept else None, why=why, elapsed=round(time.time() - t0, 1), live=None)

    def _one(self, step, seconds, got, hold, extra, folder):
        from core import stability_test as st
        n = os.cpu_count() or 4
        if step == "cpu1":
            got["cpu1"] = self._cores(seconds, 1, WARM["cpu1"], gentle=False)[0]
        elif step == "cpu":
            got["cpu"] = self._cores(seconds, n, WARM["cpu"])[0]
        elif step == "ram":
            import psutil
            if psutil.virtual_memory().available < 700 * 2 ** 20:
                extra["ram_skipped"] = True
                return
            m, t0 = Memory(), time.perf_counter()
            while time.perf_counter() - t0 < seconds or len(m.copy) < 4:
                if self._stop.is_set():
                    raise _Halt
                m.round()
                self._set(live={"copy": round(m.copy[-1], 1)})
            got.update(m.result())
        elif step == "gpu":
            fps, st_ = self._scene(seconds, WARM["gpu"])
            extra["gpu_name"] = (st_.get("gpu") or "").split("/PCIe")[0]
            if fps:
                got["fps"] = round(fps, 2)
            else:
                extra["gpu_error"] = st_.get("error") or "driver"
        elif step == "long_cpu":
            _, marks = self._cores(seconds, n, 0.0)
            end = [m for m in marks if m[0] >= marks[-1][0] - max(8.0, seconds * 0.2)]
            if got.get("cpu") and len(end) > 2:
                hold["cpu"] = round(100.0 * (end[-1][1] - end[0][1]) / (end[-1][0] - end[0][0]) / got["cpu"], 1)
        elif step == "long_gpu":
            if extra.get("gpu_error"):
                return
            from core import gpu_load
            _, st_ = self._scene(seconds, 0.0)
            marks = st_.get("marks") or []
            end = gpu_load.rate(marks, marks[-1][0] - max(8.0, seconds * 0.2), marks[-1][0]) if marks else None
            if end and got.get("fps"):
                hold["gpu"] = round(100.0 * end / got["fps"], 1)
        elif step == "check_ram":
            t0, sums = time.time(), {"mb": 0, "passes": 0, "errors": 0}
            over = threading.Event()
            bell = threading.Timer(seconds, over.set)
            bell.daemon = True
            bell.start()
            link = threading.Thread(target=lambda: (self._stop.wait(seconds + 1), over.set()), daemon=True)
            link.start()
            while not over.is_set() and time.time() - t0 < seconds:
                r = st.run_memory(over, min(512, st.memory_size_mb()))
                sums = {"mb": r["mb"], "passes": sums["passes"] + r["passes"], "errors": sums["errors"] + r["errors"]}
            bell.cancel()
            extra["memory"] = sums
            if self._stop.is_set():
                raise _Halt
        elif step == "disk":
            st.remove_leftover(folder)
            r = st.run_disk(self._stop, folder, progress=lambda p: self._set(progress=p))
            if not r["stopped"]:
                extra["disk"] = r

    # ── the result ────────────────────────────────────────────────────────────
    @staticmethod
    def _parts(got, extra) -> dict:
        out = {}
        for part, keys in (("cpu", ("cpu", "cpu1")), ("ram", ("copy", "random")), ("gpu", ("fps",))):
            if all(got.get(k) for k in keys):
                out[part] = {"score": points(part, got), **{k: round(got[k], 2) for k in keys}}
        if "gpu" in out:
            out["gpu"]["name"] = extra.get("gpu_name", "")
        return {k: v for k, v in out.items() if v["score"]}

    def _row(self, mode, minutes, t0, got, hold, extra, ctx, quiet, why) -> dict:
        from core import stability_test as st
        parts = self._parts(got, extra)
        seen = list(self.trace)

        def top(k):
            v = [s[k] for s in seen if s.get(k) is not None]
            return max(v) if v else None
        held = {}
        for s in seen:
            if s["phase"] in ("gpu", "long_gpu"):
                for w in s.get("gpu_held") or ():
                    held[w] = held.get(w, 0) + 1
        raw = [dict(s["raw"], phase="cpu") for s in seen if s["phase"] in ("cpu", "long_cpu")]
        step = max(1, len(seen) // 140)
        row = {"id": f"{t0:.0f}", "ts": t0, "engine": engine_key(), "mode": mode, "minutes": minutes,
               "seconds": round(time.time() - t0, 1), "parts": parts, "hold": hold, "why": why, "bg": quiet, "ctx": ctx,
               "why_at": self.state().get("why_at"),
               "score": overall(parts) if mode == "all" else (parts.get(mode) or {}).get("score"),
               "peak": {k: top(k) for k in ("cpu_temp", "gpu_temp", "gpu_w", "cpu_w")},
               "cpu_sum": st.cpu_summary(raw) if raw else None, "gpu_why": max(held, key=held.get) if held else "",
               "trace": [[s["t"], s["cpu_temp"], s["gpu_temp"], s["mhz"], s["gpu_mhz"], s["phase"]] for s in seen[::step]]}
        for k in ("memory", "disk", "gpu_error", "ram_skipped"):
            if extra.get(k):
                row[k] = extra[k]
        return row


runner = Runner()


# ── the list ──────────────────────────────────────────────────────────────────
def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "benchmarks.json")


def results() -> list:
    """Newest first."""
    from utils.prefs_io import load_json
    got = load_json(_path(), [])
    got = [r for r in got if isinstance(r, dict) and r.get("id") and isinstance(r.get("parts"), dict)] if isinstance(got, list) else []
    return sorted(got, key=lambda r: -r.get("ts", 0))


def _save(rows: list) -> None:
    from utils.prefs_io import save_json
    rows = sorted(rows, key=lambda r: -r.get("ts", 0))[:KEEP]
    rows = [r if i < KEEP_TRACE else {k: v for k, v in r.items() if k != "trace"} for i, r in enumerate(rows)]
    os.makedirs(os.path.dirname(_path()), exist_ok=True)
    save_json(_path(), rows)


def _add(row: dict) -> None:
    _save([row] + [r for r in results() if r["id"] != row["id"]])


put_back = _add


def remove(rid: str):
    """Takes one result off the list and returns it, so it can be put back."""
    rows = results()
    gone = next((r for r in rows if r["id"] == rid), None)
    if gone is not None:
        _save([r for r in rows if r["id"] != rid])
    return gone


# ── this PC against itself ────────────────────────────────────────────────────
def part_score(row: dict, what: str):
    """what: all, cpu, ram, gpu."""
    return row.get("score") if what == "all" and row.get("mode") == "all" else (row.get("parts", {}).get(what) or {}).get("score")


BUSY_CPU, BUSY_GPU = 20.0, 50.0


def disturbed(row: dict) -> bool:
    """Something else was working hard: the points say nothing about the PC,
    so they are kept but never compared (2026-12-19, a game was running)."""
    bg = row.get("bg") or {}
    return row.get("mode") != "disk" and (bg.get("load", 0) >= BUSY_CPU or bg.get("gpu", 0) >= BUSY_GPU)


def earlier(row: dict, rows: list) -> list:
    """Older results that may be compared with this one, newest first."""
    return [r for r in rows if r.get("engine") == row.get("engine") and r.get("ts", 0) < row.get("ts", 0) and not disturbed(r)]


def usual(rows: list, what: str):
    """(middle, best, count) of a part over these results."""
    v = [s for s in (part_score(r, what) for r in rows) if s]
    return (statistics.median(v), max(v), len(v)) if v else (None, None, 0)


def change(new, old):
    return None if not new or not old else 100.0 * (new - old) / old


_CTX = (("ram_mhz", "pamięć {a} → {b} MHz", "memory {a} → {b} MHz"), ("ram_gb", "pamięć {a} → {b} GB", "memory {a} → {b} GB"),
        ("ram_sticks", "kości pamięci {a} → {b}", "memory sticks {a} → {b}"), ("cpu", "procesor {a} → {b}", "processor {a} → {b}"),
        ("plan", "plan zasilania {a} → {b}", "power plan {a} → {b}"), ("windows", "Windows {a} → {b}", "Windows {a} → {b}"))


def _bare(driver: str) -> tuple:
    """('NVIDIA GeForce RTX 3050', '581.80') of 'NVIDIA GeForce RTX 3050 32.0.15.8180'."""
    card, _, ver = (driver or "").rpartition(" ")
    try:
        from core.component_check import _nvidia_version
        ver = (_nvidia_version(ver) if "nvidia" in card.lower() else "") or ver
    except Exception:
        pass
    return card, ver


def differences(new: dict, old: dict, lang: str = "pl") -> list:
    """What was different around the two runs, in words."""
    a, b, out = old.get("ctx") or {}, new.get("ctx") or {}, []
    for key, pl, en in _CTX:
        if a.get(key) and b.get(key) and a[key] != b[key]:
            out.append(_t(lang, pl, en).format(a=a[key], b=b[key]))
    if a.get("driver") and b.get("driver") and a["driver"] != b["driver"]:
        (ca, va), (cb, vb) = _bare(a["driver"]), _bare(b["driver"])
        out.append(_t(lang, f"sterownik karty {va} → {vb}", f"graphics driver {va} → {vb}") if ca == cb else
                   _t(lang, f"karta {ca} → {cb}", f"card {ca} → {cb}"))
    if bool(a.get("battery")) != bool(b.get("battery")):
        out.append(_t(lang, "teraz z baterii", "on battery now") if b.get("battery") else _t(lang, "teraz z zasilacza", "plugged in now"))
    la, lb = (old.get("bg") or {}).get("load", 0), (new.get("bg") or {}).get("load", 0)
    if abs(la - lb) >= 12:
        out.append(_t(lang, f"inne programy w tle {la:.0f}% → {lb:.0f}%", f"other programs in the background {la:.0f}% → {lb:.0f}%"))
    return out


NAMES = {"all": ("Ogólny", "Overall"), "cpu": ("Procesor", "Processor"), "ram": ("Pamięć", "Memory"),
         "gpu": ("Karta graficzna", "Graphics card"), "disk": ("Dysk", "Drive")}


def compare(new: dict, old: dict, lang: str = "pl") -> dict:
    """{"rows": [(name, old, new, change in %, +1 / 0 / -1)], "why": [...], "same_work": bool}"""
    i, rows = (0 if lang == "pl" else 1), []
    for what in ("all", "cpu", "ram", "gpu"):
        a, b = part_score(old, what), part_score(new, what)
        c = change(b, a)
        if c is not None:
            rows.append((NAMES[what][i], a, b, round(c, 1), 0 if abs(c) <= NOISE else 1 if c > 0 else -1))
    return {"rows": rows, "why": differences(new, old, lang), "same_work": new.get("engine") == old.get("engine")}


def _reason(row: dict, old: dict, lang: str) -> str:
    bg, ctx = row.get("bg") or {}, row.get("ctx") or {}
    if ctx.get("battery"):
        return _t(lang, "Laptop pracował z baterii, wtedy zwalnia celowo.", "The laptop ran on battery, it slows down on purpose then.")
    if bg.get("load", 0) >= 15:
        who = f" ({bg['who']})" if bg.get("who") else ""
        return _t(lang, f"Inne programy zajmowały przed testem {bg['load']:.0f}% procesora{who}. Zamknij je i powtórz.",
                  f"Other programs used {bg['load']:.0f}% of the processor before the test{who}. Close them and repeat.")
    d = differences(row, old, lang) if old else []
    return _t(lang, "Co się zmieniło od tamtego wyniku: ", "What changed since that result: ") + ", ".join(d) + "." if d else ""


def judge(row: dict, rows: list = None, lang: str = None, norm=None) -> dict:
    """{"level": ok|warn|bad, "headline", "lines"}: first this PC against
    itself, then how it stood the work."""
    lang = lang or _lang()
    old = earlier(row, results() if rows is None else rows)
    what = row["mode"]
    level, lines, head = "ok", [], ""
    score = part_score(row, what)
    why, at = row.get("why"), row.get("why_at")
    if why in ("cpu_heat", "gpu_heat", "clock"):
        level = "bad"
        head = {"cpu_heat": _t(lang, f"Zatrzymane przy {at or 0:.0f} °C, żeby chronić procesor.", f"Stopped at {at or 0:.0f} °C to protect the processor."),
                "gpu_heat": _t(lang, f"Zatrzymane przy {at or 0:.0f} °C, żeby chronić kartę.", f"Stopped at {at or 0:.0f} °C to protect the card."),
                "clock": _t(lang, "Zatrzymane: zegar procesora spadł prawie o połowę.", "Stopped: the processor lost almost half of its clock.")}[why]
        lines.append(_t(lang, "Chłodzenie nie nadąża za pełnym obciążeniem. Sprawdź kurz, wentylatory i pastę.",
                        "The cooling cannot keep up with full load. Check the dust, the fans and the paste."))
    if what == "disk":
        return _judge_disk(row, old, lang)
    busy = disturbed(row)
    if busy:
        bg = row["bg"]
        who = bg.get("who") or _t(lang, "inny program", "another program")
        head = head or _t(lang, f"W tle pracował {who}, więc tego wyniku do niczego nie porównuję.", f"{who} was working in the background, so this result is not compared with anything.")
        lines.append(_t(lang, f"Zajmował {bg['load']:.0f}% procesora" + (f" i {bg['gpu']:.0f}% karty" if bg.get("gpu", 0) >= 20 else "") + ". Zamknij gry i programy, potem powtórz test.",
                        f"It used {bg['load']:.0f}% of the processor" + (f" and {bg['gpu']:.0f}% of the card" if bg.get("gpu", 0) >= 20 else "") + ". Close games and programs, then repeat the test."))
        level = "warn" if level == "ok" else level
    mid, best, n = (None, None, 0) if busy else usual(old, what)
    d = change(score, mid)
    if not score:
        level = "warn" if level == "ok" else level
        head = head or _t(lang, "Wynik niepełny, więc nie ma jednej liczby.", "The result is not complete, so there is no single number.")
    elif not n:
        head = head or _t(lang, "To pierwszy wynik tego komputera. Od teraz jest z czym porównywać.",
                          "This is the first result of this PC. From now on there is something to compare with.")
    elif score > best * (1 + NOISE / 100):
        head = head or _t(lang, f"Najlepszy wynik tego komputera: {change(score, best):+.0f}% do poprzedniego rekordu.",
                          f"The best result of this PC: {change(score, best):+.0f}% on the last record.")
        r = next(x for x in old if part_score(x, what) == best)
        more = differences(row, r, lang)
        if more:
            lines.append(_t(lang, "Co się zmieniło od tamtego wyniku: ", "What changed since that result: ") + ", ".join(more) + ".")
    elif d < -NOISE:
        level = "warn" if level == "ok" else level
        head = head or _t(lang, f"{-d:.0f}% poniżej zwykłego wyniku tego komputera.", f"{-d:.0f}% below the usual result of this PC.")
        r = _reason(row, old[0], lang)
        if r:
            lines.append(r)
    else:
        head = head or _t(lang, "Tak jak zwykle: ten komputer trzyma swój poziom.", "As usual: this PC keeps its level.")
    if why == "user":
        lines.append(_t(lang, "Przerwane przed końcem. Punkty liczą się tylko z tego, co zdążyło się zmierzyć.",
                        "Stopped before the end. The points come only from what was measured."))

    for part, pl, en in (("cpu", "Procesor", "The processor"), ("gpu", "Karta", "The card")):
        h = (row.get("hold") or {}).get(part)
        if h is None or busy:
            continue
        hot = (row.get("peak") or {}).get("cpu_temp" if part == "cpu" else "gpu_temp")
        deg = f" ({hot:.0f} °C)" if hot else ""
        if h >= 95:
            lines.append(_t(lang, f"{pl} pod koniec pracuje z {min(h, 100):.0f}% szybkości z początku{deg}: chłodzenie nadąża.",
                            f"{en} still gives {min(h, 100):.0f}% of its speed at the end{deg}: the cooling keeps up."))
        else:
            heat = (part == "cpu" and (hot or 0) >= 88) or (part == "gpu" and row.get("gpu_why") in ("thermal", "hw"))
            level = "warn" if level == "ok" and h < 90 else level
            lines.append(_t(lang, f"{pl} po nagrzaniu daje {h:.0f}% szybkości z początku{deg}: ", f"{en} gives {h:.0f}% of its speed once warm{deg}: ")
                         + (_t(lang, "zwalnia od ciepła, sprawdź chłodzenie.", "it slows down from heat, check the cooling.") if heat else
                            _t(lang, "to limit mocy, nie ciepło. W laptopach to normalne.", "a power limit, not the heat. That is normal in laptops.")))
    cs = row.get("cpu_sum") or {}
    if cs.get("sensor") and cs.get("steady") and (row.get("hold") or {}).get("cpu") is not None:
        if norm is None:
            from core.stability_test import _norm
            norm = _norm()
        if norm is not None and cs["steady"] > norm.p95 + 5:
            level = "warn" if level == "ok" else level
            lines.append(_t(lang, f"Procesor był o {cs['steady'] - norm.mean:.0f} °C cieplejszy niż zwykle przy ciężkiej pracy.",
                            f"The processor was {cs['steady'] - norm.mean:.0f} °C hotter than usual under heavy work."))
    m = row.get("memory")
    if m and m.get("errors"):
        level = "bad"
        head = _t(lang, f"Pamięć zwróciła {m['errors']} błędnych bajtów. To nie jest stabilne.",
                  f"The memory returned {m['errors']} wrong bytes. This is not stable.")
        lines.append(_t(lang, "Wyłącz na próbę XMP/EXPO w BIOS-ie i uruchom Diagnostykę pamięci systemu Windows (mdsched).",
                        "Turn XMP/EXPO off in the BIOS as a test and run Windows Memory Diagnostic (mdsched)."))
    elif m and m.get("passes"):
        lines.append(_t(lang, f"Pamięć sprawdzona wzorcami: {m['mb']} MB, bez błędów.", f"Memory checked with patterns: {m['mb']} MB, no errors."))
    if row.get("gpu_error"):
        lines.append(_t(lang, "Karty nie udało się zmierzyć: Windows używa zastępczego sterownika. Zainstaluj sterownik producenta.",
                        "The card could not be measured: Windows uses a stand-in driver. Install the maker's driver.")
                     if row["gpu_error"] == "software" else
                     _t(lang, "Karty nie udało się zmierzyć: sterownik nie otworzył sceny 3D.", "The card could not be measured: the driver did not open the 3D scene."))
    if row.get("ram_skipped"):
        lines.append(_t(lang, "Pamięć pominięta: za mało wolnego RAM-u na uczciwy pomiar. Zamknij coś dużego i powtórz.",
                        "Memory skipped: too little free RAM for a fair measurement. Close something big and repeat."))
    return {"level": level, "headline": head, "lines": lines}


def _judge_disk(row: dict, old: list, lang: str) -> dict:
    d = row.get("disk") or {}
    if d.get("skipped"):
        return {"level": "warn", "headline": _t(lang, "Za mało wolnego miejsca na plik testowy.", "Too little free space for the test file."), "lines": []}
    if d.get("errors"):
        return {"level": "bad", "headline": _t(lang, f"Dysk: {d['errors']} fragmentów odczytało się inaczej, niż zostało zapisane.",
                                               f"Drive: {d['errors']} chunks read back different from what was written."),
                "lines": [_t(lang, "Zrób kopię ważnych plików i sprawdź stan dysku.", "Back up important files and check the health of the drive.")]}
    v = [r["disk"]["write_mbs"] for r in old if (r.get("disk") or {}).get("write_mbs")]
    c = change(d.get("write_mbs"), statistics.median(v)) if v else None
    head = (_t(lang, f"Zapis {d.get('write_mbs', 0):.0f} MB/s, wszystko odczytane zgodnie.", f"Writing {d.get('write_mbs', 0):.0f} MB/s, everything read back as written."))
    lines = []
    if c is not None and abs(c) > 15:
        lines.append(_t(lang, f"{c:+.0f}% do zwykłego wyniku tego dysku.", f"{c:+.0f}% against the usual result of this drive."))
    lines.append(_t(lang, f"Plik testowy miał {d.get('mb', 0)} MB i już go nie ma. Odczyt {d.get('read_mbs', 0):.0f} MB/s mógł przyjść z pamięci podręcznej Windows.",
                    f"The test file had {d.get('mb', 0)} MB and is gone. The read of {d.get('read_mbs', 0):.0f} MB/s may come from the Windows cache."))
    return {"level": "warn" if c is not None and c < -30 else "ok", "headline": head, "lines": lines}


def last_line(lang: str = "pl") -> str:
    """One sentence for the My PC card; '' without results."""
    rows = results()
    r = next((x for x in rows if x.get("score")), None)
    if not r:
        return ""
    name = NAMES[r["mode"]][0 if lang == "pl" else 1].lower()
    return _t(lang, f"Ostatni benchmark ({name}): {r['score']} pkt", f"Last benchmark ({name}): {r['score']} pts")


TOOLS = (
    {"id": "3dmark", "name": "3DMark", "url": "https://store.steampowered.com/app/223850/3DMark/",
     "pl": "Najbardziej znany test gier. Na Steamie jest bezpłatne demo.", "en": "The best known test for games. Steam has a free demo."},
    {"id": "superposition", "name": "Unigine Superposition", "url": "https://benchmark.unigine.com/superposition",
     "pl": "Scena jak z gry, mocno grzeje kartę. Wersja Basic jest bezpłatna.", "en": "A scene like in a game, works the card hard. The Basic edition is free."},
    {"id": "cinebench", "name": "Cinebench", "url": "https://www.maxon.net/en/cinebench",
     "pl": "Render 3D na procesorze i karcie. Bezpłatny.", "en": "3D rendering on the processor and the card. Free."},
)
