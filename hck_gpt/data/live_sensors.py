"""
Live sensor data bridge
=======================
Updated by the Hey-USER refresh loop every 2 s.
Consumed by hck_GPT response builder, proactive monitor, etc.

Values are -1.0 / -1 / "" when data is unavailable (driver not present,
nvidia-smi not found, etc.).  Always check before using.
"""
import threading
import time as _time

_lock = threading.Lock()

# ── Canonical live sensor state ──────────────────────────────────────────────
LIVE: dict = {
    # CPU
    "cpu_load":    -1.0,   # %
    "cpu_temp":    -1.0,   # °C (estimated when no driver)
    "cpu_mhz":     -1.0,   # current clock MHz
    "cpu_boost":   -1.0,   # boost / max clock MHz (from profile)
    "cpu_power":   -1.0,   # W (estimated)
    "cpu_tdp":     -1.0,   # W TDP (from profile)
    "cpu_pl2":     -1.0,   # W PL2 (from profile)
    "cpu_cores_p": -1,     # physical cores
    "cpu_cores_l": -1,     # logical threads
    "cpu_name":    "",     # e.g. "Intel Core i7-12700K"
    # GPU
    "gpu_temp":    -1.0,   # °C
    "gpu_load":    -1.0,   # %
    "gpu_vram_pct":-1.0,   # %
    "gpu_vram_mb": -1.0,   # MB used
    "gpu_power":   -1.0,   # W
    "gpu_tdp":     -1.0,   # W
    "gpu_clk_gr":  -1.0,   # MHz core clock
    "gpu_clk_mem": -1.0,   # MHz memory clock
    "gpu_name":    "",
    "gpu_ok":      False,  # True when nvidia-smi returned valid data
    # Why a clock is held back (core/throttle.py): [] = nothing
    "cpu_limit_pct": -1.0, # Windows % Performance Limit (100 = free)
    "cpu_limit":   [],     # "thermal" | "power" | "battery"
    "gpu_limit":   [],     # "thermal" | "power" | "hw" | "brake"
    "gpu_limit_known": False,
    # Motherboard + core rails (real values only with LHM/OHM running)
    "mb_volt_12v": -1.0,
    "mb_volt_5v":  -1.0,
    "mb_volt_33v": -1.0,
    "mb_volt_vcore": -1.0,   # CPU core voltage (2026-07-17)
    "mb_volt_gpu":   -1.0,   # GPU core voltage (2026-07-17)
    "mb_temp_sys": -1.0,
    "mb_temp_vrm": -1.0,
    "mb_source":   "",     # "" | "ohm" | "lhm" - which daemon provided the data
    # Fans: [{"name": str, "rpm": int}], measured only, [] without LHM/OHM
    "fans":        [],
    # Disk - keyed by mount point (e.g. "C:\\")
    # Each value: {"used_gb": float, "free_gb": float, "total_gb": float, "pct": float}
    "disks": {},
    # Physical drives: health, temperature, wear (core/disk_health.py)
    "drives": [],
    # Session extremes (populated externally by _track_sensor in Hey-USER)
    "session_hist": {},    # key -> [min, max]
    # Meta
    "ts": 0.0,             # epoch timestamp of last full update
}


# ─────────────────────────────────────────────────────────────────────────────
# Public API
# ─────────────────────────────────────────────────────────────────────────────

# ── Extremes between two history samples (2026-12-07) ───────────────────────
# DeepMonitor's history keeps one sample every 5 minutes, which can miss a
# spike of a few seconds (HWiNFO logs every 1-2 s). Every update (2 s, from
# core.live_collector) folds these keys into a running min/max; the history
# writer takes them with each sample and starts again.
PEAK_KEYS = ("cpu_temp", "cpu_load", "cpu_mhz", "cpu_power",
             "gpu_temp", "gpu_load", "gpu_vram_pct", "gpu_power",
             "mb_temp_sys", "mb_temp_vrm", "mb_volt_12v", "mb_volt_5v",
             "mb_volt_33v", "mb_volt_vcore", "mb_volt_gpu")
_ZERO_OK = ("cpu_load", "gpu_load", "gpu_vram_pct")   # 0 is a real reading here
_PEAKS: dict = {}   # key -> [lo, hi, lo_ts, hi_ts]
# seconds each clock limit was active since the last take: "cpu_thermal" ->
# [seconds, last_ts]; saved as peaks_json["limits"]
_LIMITS: dict = {}
_LAST_TS = [0.0]


def _fold_peaks(patch: dict, now: float) -> None:
    if "cpu_limit" in patch or "gpu_limit" in patch:
        dt = now - _LAST_TS[0] if _LAST_TS[0] else 2.0
        dt = 2.0 if dt <= 0 or dt > 10 else dt
        _LAST_TS[0] = now
        for part in ("cpu", "gpu"):
            for reason in patch.get(f"{part}_limit") or ():
                e = _LIMITS.setdefault(f"{part}_{reason}", [0.0, now])
                e[0] += dt
                e[1] = now
    for k in PEAK_KEYS:
        if k not in patch:
            continue
        # estimated CPU temperatures never enter the history
        if k == "cpu_temp" and patch.get("cpu_temp_src") != "sensor":
            continue
        v = patch[k]
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            continue
        if v < 0 or (v == 0 and k not in _ZERO_OK):
            continue
        v = float(v)
        p = _PEAKS.get(k)
        if p is None:
            _PEAKS[k] = [v, v, now, now]
            continue
        if v < p[0]:
            p[0], p[2] = v, now
        if v > p[1]:
            p[1], p[3] = v, now


def take_peaks() -> dict:
    """{key: [lo, hi, lo_ts, hi_ts]} since the last call, then start again.
    Clock limits ride along as "limits": {"gpu_power": [seconds, last_ts]}."""
    with _lock:
        out = {k: list(v) for k, v in _PEAKS.items()}
        if _LIMITS:
            out["limits"] = {k: [round(v[0], 1), v[1]] for k, v in _LIMITS.items()}
        _PEAKS.clear()
        _LIMITS.clear()
        return out


def update(patch: dict) -> None:
    """Bulk-update LIVE from a dict.  Called from Tkinter main thread."""
    with _lock:
        for k, v in patch.items():
            LIVE[k] = v
        LIVE["ts"] = _time.time()
        try:
            _fold_peaks(patch, LIVE["ts"])
        except Exception:
            pass


def snapshot() -> dict:
    """Return a shallow copy of LIVE.  Safe from any thread."""
    with _lock:
        d = dict(LIVE)
        d["disks"]        = {k: dict(v) for k, v in LIVE.get("disks", {}).items()}
        d["drives"]       = [dict(x) for x in LIVE.get("drives", [])]
        d["session_hist"] = {k: list(v) for k, v in LIVE.get("session_hist", {}).items()}
        return d


def get(key: str, default=None):
    """Read one key safely from any thread."""
    with _lock:
        return LIVE.get(key, default)


def is_fresh(max_age: float = 10.0) -> bool:
    """True if live data was updated within the last max_age seconds."""
    with _lock:
        return (_time.time() - LIVE["ts"]) < max_age


# ── Convenience accessors for hck_GPT ────────────────────────────────────────

def cpu_summary() -> dict:
    """Dict with the most relevant CPU fields (safe copy)."""
    keys = ("cpu_load", "cpu_temp", "cpu_mhz", "cpu_boost",
            "cpu_power", "cpu_pl2", "cpu_tdp", "cpu_name",
            "cpu_cores_p", "cpu_cores_l")
    with _lock:
        return {k: LIVE[k] for k in keys}


def gpu_summary() -> dict:
    keys = ("gpu_temp", "gpu_load", "gpu_vram_pct", "gpu_vram_mb",
            "gpu_power", "gpu_tdp", "gpu_clk_gr", "gpu_clk_mem",
            "gpu_name", "gpu_ok")
    with _lock:
        return {k: LIVE[k] for k in keys}


def disk_summary() -> dict:
    with _lock:
        return {k: dict(v) for k, v in LIVE.get("disks", {}).items()}


def mb_summary() -> dict:
    keys = ("mb_volt_12v", "mb_volt_5v", "mb_volt_33v",
            "mb_volt_vcore", "mb_volt_gpu",
            "mb_temp_sys", "mb_temp_vrm", "mb_source")
    with _lock:
        return {k: LIVE[k] for k in keys}
