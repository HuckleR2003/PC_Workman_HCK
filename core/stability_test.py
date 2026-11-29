"""
Stability Tests  -  PC Workman
==============================
Realistic load on the processor, the memory and a drive, measured while it
runs, ending with one verdict in plain words (2026-11-21).

    CPU     one worker thread per logical core hashing and compressing 1 MB
            buffers. hashlib and zlib release the GIL on buffers this size,
            so the threads really run in parallel: all cores busy, the kind
            of work a compressor or an installer does, not Prime95's heat.
    Memory  a large share of the free RAM is filled with patterns (zeros,
            ones, 0xAA, 0x55 and a pseudo-random block) and read back; any
            byte that differs is an error. It tests the memory Windows gives
            us, not every physical address, and the page says so.
    Drive   a test file is written in 4 MB chunks, flushed to the disk, read
            back and compared, then removed. Read speed may come from the
            Windows cache and is labelled that way.

Every second a monitor samples CPU load (own window), temperature (real
sensor or flagged estimate), the real clock and "% Performance Limit". The
run stops by itself at ABORT_TEMP_C on a real sensor.

The verdict compares the run with what Monitoring & Learning learned for
this PC (thermal_baseline "heavy" bucket) when that norm is usable.

Nothing here touches the UI; ui/pages/stability_tests.py polls `state`.
"""
from __future__ import annotations

import hashlib
import os
import statistics
import tempfile
import threading
import time
import zlib

ABORT_TEMP_C = 95.0          # real sensor only
CPU_SECONDS_DEFAULT = 300
MEM_MAX_MB = 2048
MEM_SHARE = 0.5              # of the available RAM
DISK_MB_DEFAULT = 1024
DISK_SHARE = 0.05            # of the free space on that drive
TEST_FILE = "pcworkman_stability_test.tmp"
_CHUNK = 4 * 1024 * 1024
_BLOCK = 64 * 1024 * 1024


# ── language ──────────────────────────────────────────────────────────────────
def _lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _t(lang: str, pl: str, en: str) -> str:
    return en if lang == "en" else pl


# ── one sample per second ─────────────────────────────────────────────────────
def take_sample(phase: str, t0: float) -> dict:
    s = {"t": round(time.time() - t0, 1), "phase": phase, "load": -1.0,
         "temp": -1.0, "temp_src": "", "mhz": -1.0, "limit": -1.0, "power": -1.0}
    try:
        from utils.cpu_sampler import percent
        s["load"] = float(percent("stability_test"))
    except Exception:
        pass
    try:
        from core.live_collector import _cpu_temp
        s["temp"], s["temp_src"] = _cpu_temp(s["load"])
        from core.sensor_sanity import plausible_temp
        if s["temp_src"] == "sensor" and not plausible_temp(s["temp"]):
            s["temp_src"] = "flagged"      # a false sensor must not stop the run
    except Exception:
        pass
    try:
        from core.pc_insight import cpu_clock
        c = cpu_clock(0.25)
        if c.get("actual"):
            s["mhz"] = round(float(c["actual"]))
        if c.get("limit_pct") is not None:
            s["limit"] = round(float(c["limit_pct"]), 1)
    except Exception:
        pass
    try:
        from hck_gpt.data import live_sensors as ls
        p = float(ls.get("cpu_power", -1) or -1)
        if p > 0 and ls.is_fresh(10):
            s["power"] = round(p, 1)
    except Exception:
        pass
    return s


# ── the three loads ───────────────────────────────────────────────────────────
def _cpu_worker(stop: threading.Event, done: list, idx: int) -> None:
    buf = os.urandom(1 << 20)
    part = buf[: 1 << 18]
    n = 0
    while not stop.is_set():
        hashlib.sha256(buf).digest()
        zlib.compress(part, 6)
        n += 1
    done[idx] = n


def run_cpu(stop: threading.Event, seconds: float, threads: int | None = None) -> dict:
    """Load every logical core for `seconds` (or until stop). {"threads", "rounds", "seconds"}."""
    n = threads or os.cpu_count() or 4
    done = [0] * n
    inner = threading.Event()
    ws = [threading.Thread(target=_cpu_worker, args=(inner, done, i), daemon=True,
                           name=f"stability_cpu_{i}") for i in range(n)]
    t0 = time.time()
    for w in ws:
        w.start()
    while time.time() - t0 < seconds and not stop.is_set():
        stop.wait(0.2)
    inner.set()
    for w in ws:
        w.join(timeout=5)
    return {"threads": n, "rounds": sum(done), "seconds": round(time.time() - t0, 1)}


def _patterns():
    rnd = hashlib.sha256(b"pcworkman").digest() * 128      # 4 KB, fixed so a rerun repeats it
    return [("00", b"\x00" * 4096), ("FF", b"\xff" * 4096), ("AA", b"\xaa" * 4096),
            ("55", b"\x55" * 4096), ("random", rnd)]


def memory_size_mb(available_bytes: int | None = None) -> int:
    if available_bytes is None:
        try:
            import psutil
            available_bytes = psutil.virtual_memory().available
        except Exception:
            available_bytes = 1024 * 1024 * 1024
    return max(16, min(MEM_MAX_MB, int(available_bytes * MEM_SHARE / (1024 * 1024))))


def run_memory(stop: threading.Event, mb: int | None = None, progress=None) -> dict:
    """Write each pattern across `mb` MB and read it back.
    {"mb", "passes", "errors", "bad_blocks", "seconds", "stopped"}"""
    mb = mb or memory_size_mb()
    t0 = time.time()
    blocks, errors, bad, passes = [], 0, 0, 0
    try:
        left = mb * 1024 * 1024
        while left > 0 and not stop.is_set():
            size = min(_BLOCK, left)
            size -= size % 4096
            if size <= 0:
                break
            blocks.append(bytearray(size))
            left -= size
        pats = _patterns()
        for i, (_name, p) in enumerate(pats):
            if stop.is_set():
                break
            for b in blocks:
                if stop.is_set():
                    break
                fill = p * (len(b) // 4096)
                b[:] = fill
                if b != fill:
                    bad += 1
                    mv, fv = memoryview(b), memoryview(fill)
                    for off in range(0, len(b), 4096):
                        if mv[off:off + 4096] != fv[off:off + 4096]:
                            errors += sum(1 for x, y in zip(mv[off:off + 4096], fv[off:off + 4096]) if x != y)
                del fill
            passes += 1
            if progress:
                progress((i + 1) / len(pats))
    finally:
        blocks.clear()
    return {"mb": mb, "passes": passes, "errors": errors, "bad_blocks": bad,
            "seconds": round(time.time() - t0, 1), "stopped": stop.is_set()}


def disk_size_mb(folder: str, want: int = DISK_MB_DEFAULT) -> int:
    try:
        import shutil
        free = shutil.disk_usage(folder).free
    except Exception:
        return 0
    return max(0, min(want, int(free * DISK_SHARE / (1024 * 1024))))


def remove_leftover(folder: str | None = None) -> bool:
    """A run killed with the app (daemon threads skip `finally`) can leave the
    test file behind; every new run and the page remove it first."""
    p = os.path.join(folder or tempfile.gettempdir(), TEST_FILE)
    try:
        os.remove(p)
        return True
    except OSError:
        return False


def run_disk(stop: threading.Event, folder: str | None = None, mb: int | None = None,
             progress=None) -> dict:
    """Write, flush, read back and compare a test file; always remove it.
    {"folder", "mb", "write_mbs", "read_mbs", "errors", "seconds", "stopped", "skipped"}"""
    folder = folder or tempfile.gettempdir()
    mb = disk_size_mb(folder, mb or DISK_MB_DEFAULT) if mb is None or mb > 64 else mb
    out = {"folder": folder, "mb": mb, "write_mbs": 0.0, "read_mbs": 0.0, "errors": 0,
           "seconds": 0.0, "stopped": False, "skipped": mb < 8}
    if out["skipped"]:
        return out
    path = os.path.join(folder, TEST_FILE)
    base = os.urandom(_CHUNK)
    n = max(1, mb * 1024 * 1024 // _CHUNK)

    def chunk(i: int) -> bytes:
        return i.to_bytes(8, "little") + base[8:]

    t0 = time.time()
    written = 0
    try:
        with open(path, "wb", buffering=0) as f:
            for i in range(n):
                if stop.is_set():
                    break
                f.write(chunk(i))
                written += 1
                if progress:
                    progress(0.5 * (i + 1) / n)
            os.fsync(f.fileno())
        tw = max(time.time() - t0, 1e-3)
        out["write_mbs"] = round(written * _CHUNK / tw / 1e6, 1)
        t1 = time.time()
        with open(path, "rb", buffering=0) as f:
            for i in range(written):
                if stop.is_set():
                    break
                if f.read(_CHUNK) != chunk(i):
                    out["errors"] += 1
                if progress:
                    progress(0.5 + 0.5 * (i + 1) / written)
        tr = max(time.time() - t1, 1e-3)
        out["read_mbs"] = round(written * _CHUNK / tr / 1e6, 1)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    out["mb"] = written * _CHUNK // (1024 * 1024)
    out["seconds"] = round(time.time() - t0, 1)
    out["stopped"] = stop.is_set()
    return out


# ── verdict ───────────────────────────────────────────────────────────────────
def _median(xs):
    return statistics.median(xs) if xs else 0.0


def cpu_summary(samples: list) -> dict:
    """Numbers the verdict needs from the CPU phase samples."""
    cs = [s for s in samples if s.get("phase") == "cpu"]
    real = [s for s in cs if s.get("temp_src") == "sensor" and s.get("temp", -1) > 0]
    temps = [s["temp"] for s in real]
    mhz = [s["mhz"] for s in cs if s.get("mhz", -1) > 0]
    k = max(1, len(mhz) // 5)
    early, late = _median(mhz[:max(k, 3)]), _median(mhz[-max(k, 3):])
    late_samples = cs[len(cs) // 2:]
    lim = [s["limit"] for s in late_samples if s.get("limit", -1) >= 0]
    steady = [s["temp"] for s in real[len(real) // 2:]]
    drop_at = None
    if early and mhz:
        for s in cs:
            if s.get("mhz", -1) > 0 and s["mhz"] < early * 0.9 and s.get("temp_src") == "sensor":
                drop_at = s.get("temp")
                break
    pw = [s["power"] for s in cs if s.get("power", -1) > 0]
    return {"n": len(cs), "sensor": bool(real), "peak": max(temps) if temps else None,
            "steady": round(_median(steady), 1) if steady else None,
            "mhz_early": round(early), "mhz_late": round(late),
            "drop_pct": round((1 - late / early) * 100, 1) if early else 0.0,
            "limit_late": round(_median(lim), 1) if lim else None,
            "drop_at": drop_at, "power_peak": max(pw) if pw else None,
            "load": round(_median([s["load"] for s in cs if s.get("load", -1) >= 0]), 1) if cs else None}


def _norm():
    try:
        from core.thermal_baseline import thermal_baseline
        r = thermal_baseline.get_range("heavy")
        return r if r.is_usable else None
    except Exception:
        return None


def verdict(result: dict, norm=None, lang: str | None = None) -> dict:
    """{"level": ok|warn|bad, "headline", "lines"} from a finished run.
    `norm` is a BaselineRange-like object (mean, p95, n) or None."""
    lang = lang or _lang()
    lines, level = [], "ok"
    head = None
    pre = result.get("precheck_missing") or []
    if pre:
        level = "warn"
        lines.append(_t(lang,
            f"Brakuje {len(pre)} części PC Workman ({', '.join(pre[:3])}). Zainstaluj go ponownie, zanim zaufasz wynikowi.",
            f"{len(pre)} parts of PC Workman are missing ({', '.join(pre[:3])}). Reinstall it before trusting the result."))

    if result.get("aborted_temp"):
        level = "bad"
        head = _t(lang, f"Zatrzymane przy {result['aborted_temp']:.0f} °C, żeby chronić procesor.",
                  f"Stopped at {result['aborted_temp']:.0f} °C to protect the CPU.")
        lines.append(_t(lang, "Chłodzenie nie nadąża za pełnym obciążeniem: sprawdź wentylator, pastę i kurz.",
                        "The cooling cannot keep up with full load: check the fan, the paste and the dust."))

    cs = result.get("cpu_sum")
    if cs and cs.get("n"):
        peak, steady = cs.get("peak"), cs.get("steady")
        throttled = cs["drop_pct"] >= 10 or (cs.get("limit_late") or 0) >= 10
        if not cs.get("sensor"):
            lines.append(_t(lang,
                "Procesor: brak prawdziwego czujnika temperatury, więc oceniam tylko zegar i błędy. Z LibreHardwareMonitor zobaczysz temperaturę.",
                "CPU: no real temperature sensor, so I judge only the clock and errors. With LibreHardwareMonitor you get the temperature."))
        if throttled and peak is not None and (cs.get("drop_at") or peak) >= 90:
            level = "bad" if level != "bad" else level
            at = cs.get("drop_at") or peak
            head = head or _t(lang, f"Zegar spadł przy {at:.0f} °C: procesor zwolnił, żeby się chronić.",
                              f"The clock dropped at {at:.0f} °C: the CPU slowed down to protect itself.")
            lines.append(_t(lang, f"Zegar z {cs['mhz_early']} do {cs['mhz_late']} MHz ({cs['drop_pct']:.0f}% mniej).",
                            f"Clock from {cs['mhz_early']} to {cs['mhz_late']} MHz ({cs['drop_pct']:.0f}% lower)."))
        elif throttled:
            level = "warn" if level == "ok" else level
            lines.append(_t(lang,
                f"Zegar spadł o {cs['drop_pct']:.0f}% bez wysokiej temperatury: to limit mocy (TDP/PL2) albo plan zasilania, nie chłodzenie.",
                f"The clock dropped {cs['drop_pct']:.0f}% without high temperature: a power limit (TDP/PL2) or the power plan, not the cooling."))
        else:
            lines.append(_t(lang, f"Procesor utrzymał zegar: {cs['mhz_late']} MHz pod koniec.",
                            f"The CPU held its clock: {cs['mhz_late']} MHz at the end."))
        if peak is not None:
            if norm is not None and steady is not None and steady > norm.p95 + 5:
                diff = steady - norm.mean
                level = "warn" if level == "ok" else level
                head = head or _t(lang, f"Stabilny, ale {diff:.0f} °C powyżej normy tego komputera dla takiego obciążenia: sprawdź chłodzenie.",
                                  f"Stable, but {diff:.0f} °C above this PC's normal for the same load: check the cooler.")
            elif norm is not None:
                lines.append(_t(lang, f"Szczyt {peak:.0f} °C, w normie tego komputera dla ciężkiego obciążenia (zwykle {norm.mean:.0f} °C).",
                                f"Peak {peak:.0f} °C, inside this PC's normal for heavy load (usually {norm.mean:.0f} °C)."))
            else:
                lines.append(_t(lang, f"Szczyt {peak:.0f} °C. Normy jeszcze nie znam (Monitorowanie i nauka zbiera dane), więc nie porównuję.",
                                f"Peak {peak:.0f} °C. No learned normal yet (Monitoring & Learning is still collecting), so no comparison."))
            if head is None and level == "ok":
                head = _t(lang, f"Stabilny. Procesor doszedł do {peak:.0f} °C i utrzymał zegar.",
                          f"Stable. The CPU peaked at {peak:.0f} °C and held its clock.")

    m = result.get("memory")
    if m:
        if m.get("errors"):
            level = "bad"
            head = head or _t(lang, f"Pamięć: {m['errors']} błędnych bajtów. To nie jest stabilne.",
                              f"Memory: {m['errors']} wrong bytes. This is not stable.")
            lines.append(_t(lang, "Uruchom Diagnostykę pamięci systemu Windows (mdsched) i sprawdź, czy RAM nie ma za wysokiego zegara (XMP/EXPO).",
                            "Run Windows Memory Diagnostic (mdsched) and check the RAM is not clocked too high (XMP/EXPO)."))
        elif m.get("passes"):
            lines.append(_t(lang, f"Pamięć: {m['mb']} MB, {m['passes']} wzorców, 0 błędów.",
                            f"Memory: {m['mb']} MB, {m['passes']} patterns, 0 errors."))

    d = result.get("disk")
    if d:
        if d.get("skipped"):
            lines.append(_t(lang, "Dysk: za mało wolnego miejsca na plik testowy, pominięty.",
                            "Drive: not enough free space for the test file, skipped."))
        elif d.get("errors"):
            level = "bad"
            head = head or _t(lang, f"Dysk: {d['errors']} fragmentów odczytało się inaczej, niż zostało zapisane.",
                              f"Drive: {d['errors']} chunks read back different from what was written.")
            lines.append(_t(lang, "Zrób kopię ważnych plików i sprawdź stan dysku (SMART) w Centrum procesów.",
                            "Back up important files and check the drive's health (SMART) in Process Center."))
        else:
            lines.append(_t(lang, f"Dysk: {d['mb']} MB zapisane z {d['write_mbs']:.0f} MB/s, odczytane i zgodne (odczyt mógł przyjść z pamięci podręcznej Windows).",
                            f"Drive: {d['mb']} MB written at {d['write_mbs']:.0f} MB/s, read back and matching (the read may come from the Windows cache)."))

    if result.get("stopped") and not result.get("aborted_temp"):
        level = "warn" if level == "ok" else level
        lines.insert(0, _t(lang, "Przerwane przed końcem: wynik dotyczy tylko tego, co zdążyło się wykonać.",
                           "Stopped before the end: the result covers only what ran."))
    if head is None:
        head = (_t(lang, "Stabilny.", "Stable.") if level == "ok" else
                _t(lang, "Działa, ale są uwagi.", "It runs, with notes.") if level == "warn" else
                _t(lang, "Niestabilny.", "Not stable."))
    return {"level": level, "headline": head, "lines": lines}


# ── the run ───────────────────────────────────────────────────────────────────
class StabilityRun:
    """One run in a background thread. The UI reads `state` (a dict) on a timer
    and calls stop(). `precheck` returns the names of missing program parts."""

    def __init__(self, tests=("cpu", "memory", "disk"), cpu_seconds: float = CPU_SECONDS_DEFAULT,
                 precheck=None, disk_folder: str | None = None, mem_mb: int | None = None,
                 disk_mb: int | None = None, lang: str | None = None):
        self.tests = [t for t in ("cpu", "memory", "disk") if t in tests]
        self.cpu_seconds = cpu_seconds
        self.precheck = precheck
        self.disk_folder = disk_folder
        self.mem_mb, self.disk_mb = mem_mb, disk_mb
        self.lang = lang
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self.samples: list = []
        self.state = {"phase": "idle", "progress": 0.0, "elapsed": 0.0, "last": None,
                      "done": False, "result": None, "verdict": None}
        self._thread = None
        remove_leftover(disk_folder)

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="stability_run")
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()

    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def _set(self, **kw) -> None:
        with self._lock:
            self.state.update(kw)

    def _monitor(self, t0: float, mon_stop: threading.Event) -> None:
        while not mon_stop.is_set():
            s = take_sample(self.state["phase"], t0)
            self.samples.append(s)
            self._set(last=s, elapsed=s["t"])
            if s["temp_src"] == "sensor" and s["temp"] >= ABORT_TEMP_C:
                self.aborted_temp = s["temp"]
                self._stop.set()
            mon_stop.wait(0.75)

    def _run(self) -> None:
        t0 = time.time()
        self.aborted_temp = None
        result = {"tests": list(self.tests), "started": t0}
        self._set(phase="precheck")
        try:
            result["precheck_missing"] = list(self.precheck() or []) if self.precheck else []
        except Exception:
            result["precheck_missing"] = []
        mon_stop = threading.Event()
        mon = threading.Thread(target=self._monitor, args=(t0, mon_stop), daemon=True,
                               name="stability_monitor")
        mon.start()
        try:
            if "cpu" in self.tests and not self._stop.is_set():
                self._set(phase="cpu", progress=0.0)
                ts = time.time()
                ticker = threading.Thread(target=self._tick, args=(ts, self.cpu_seconds), daemon=True)
                ticker.start()
                result["cpu"] = run_cpu(self._stop, self.cpu_seconds)
            if "memory" in self.tests and not self._stop.is_set():
                self._set(phase="memory", progress=0.0)
                result["memory"] = run_memory(self._stop, self.mem_mb,
                                              progress=lambda p: self._set(progress=p))
            if "disk" in self.tests and not self._stop.is_set():
                self._set(phase="disk", progress=0.0)
                result["disk"] = run_disk(self._stop, self.disk_folder, self.disk_mb,
                                          progress=lambda p: self._set(progress=p))
        finally:
            mon_stop.set()
            mon.join(timeout=3)
        result["stopped"] = self._stop.is_set()
        result["aborted_temp"] = self.aborted_temp
        result["cpu_sum"] = cpu_summary(self.samples)
        result["seconds"] = round(time.time() - t0, 1)
        v = verdict(result, _norm(), self.lang)
        _save_last(result, v)
        self._set(phase="done", progress=1.0, done=True, result=result, verdict=v)

    def _tick(self, ts: float, seconds: float) -> None:
        while self.state["phase"] == "cpu" and not self._stop.is_set():
            self._set(progress=min(1.0, (time.time() - ts) / max(seconds, 1)))
            time.sleep(0.5)


# ── last result, for the Health Report and hck_GPT ────────────────────────────
def _last_path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "stability_last.json")


def _save_last(result: dict, v: dict) -> None:
    try:
        keep = {k: result.get(k) for k in ("tests", "started", "seconds", "stopped",
                                           "aborted_temp", "cpu_sum", "memory", "disk")}
        keep["verdict"] = v
        from utils.prefs_io import save_json
        p = _last_path()
        os.makedirs(os.path.dirname(p), exist_ok=True)
        save_json(p, keep, indent=1)
    except Exception:
        pass


def last_result() -> dict | None:
    try:
        import json
        with open(_last_path(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None
