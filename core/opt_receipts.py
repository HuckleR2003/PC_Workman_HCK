"""
core/opt_receipts.py - Optimization Receipts (2026-07).

Every optimizer on the market says "your PC is faster now". PC Workman
shows the receipt: a BEFORE snapshot at the moment an action fires and an
AFTER snapshot ~20 seconds later, side by side, kept in a small local log.

    record("RAM Flush")   <- called by the action itself (one line)
    get_receipts()        -> newest-first list of receipt dicts

Design constraints (why this is safe):
  - read-only consumers: live_sensors snapshot + psutil fallback
  - the AFTER capture runs on a daemon threading.Timer - if the app closes
    first, the receipt simply stays marked as still measuring
  - JSON persistence in APP_DIR/data/cache (writable in frozen/MSIX builds),
    capped at the newest 20 entries
  - every path is defensive: a failed receipt must NEVER break the action
    that triggered it
"""

from utils.cpu_sampler import percent as _cpu_pct  # own CPU window (utils/cpu_sampler.py)
import json
import os
import threading
import time

_AFTER_DELAY_S = 20.0
_MAX_ENTRIES   = 20

_lock = threading.Lock()


_seq = 0


def _next_seq() -> int:
    """Monotonic counter so two receipts opened in the same nanosecond differ."""
    global _seq
    _seq += 1
    return _seq


def _store_path() -> str:
    try:
        from utils.paths import APP_DIR
        base = APP_DIR
    except Exception:
        base = os.path.abspath(".")
    d = os.path.join(base, "data", "cache")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "opt_receipts.json")


def active_processes() -> int:
    """Processes that are not suspended (TURBO's App Hibernation suspends,
    it does not close, so a plain process count would never move). Takes
    about 0.4 s: never on the UI thread. -1 when unknown."""
    try:
        import psutil
        n = 0
        for p in psutil.process_iter(["status"]):
            if p.info.get("status") != psutil.STATUS_STOPPED:
                n += 1
        return n
    except Exception:
        return -1


def _metrics(procs: bool = False) -> dict:
    """Small comparable snapshot: RAM %, CPU %, CPU temp (when real) and,
    for TURBO, the number of active processes."""
    out = {"ram_pct": -1.0, "cpu_load": -1.0, "cpu_temp": -1.0}
    if procs:
        out["procs"] = active_processes()
    try:
        from hck_gpt.data import live_sensors
        s = live_sensors.snapshot() or {}
        out["cpu_load"] = float(s.get("cpu_load", -1) or -1)
        out["cpu_temp"] = float(s.get("cpu_temp", -1) or -1)
    except Exception:
        pass
    try:
        import psutil
        out["ram_pct"] = float(psutil.virtual_memory().percent)
        if out["cpu_load"] < 0:
            out["cpu_load"] = float(_cpu_pct("opt_receipts"))
    except Exception:
        pass
    return out


def _load() -> list:
    from utils.prefs_io import load_json
    data = load_json(_store_path(), [])
    return data if isinstance(data, list) else []


def _save(entries: list) -> None:
    from utils.prefs_io import save_json
    save_json(_store_path(), entries[-_MAX_ENTRIES:], indent=1)


def record(action: str, delay: float = None, detail=None, procs: bool = False) -> None:
    """
    Open a receipt for `action`: BEFORE now, AFTER after `delay` seconds.

    `delay` exists for TURBO. A RAM flush is done the moment it is called, so
    20 s is a fair "after". TURBO process suspension does nothing until a
    process has been idle past the threshold, and measuring before that would
    print a receipt proving nothing happened. The caller knows its own timing,
    so it passes it in.

    `detail` is a callable or a string describing what the action touched
    ("12 processes suspended"). A callable is evaluated at AFTER time, so the
    receipt reports what was true when it measured, not what was hoped for.
    procs=True also counts the active processes (slow: call it off the UI
    thread, as TURBO's worker does). Never raises.
    """
    try:
        # Unique id, not a timestamp window. Matching the AFTER callback by
        # "within 0.5 s of ts" crossed the wires whenever two receipts opened
        # in the same instant: one action's result was written onto another
        # action's receipt. A receipt that reports someone else's numbers is
        # worse than no receipt.
        rid = "%d-%d" % (time.time_ns(), _next_seq())
        entry = {
            "id":     rid,
            "ts":     time.time(),
            "action": str(action)[:48],
            "before": _metrics(procs),
            "after":  None,
            "detail": None if callable(detail) else (
                str(detail)[:64] if detail else None),
        }
        with _lock:
            entries = _load()
            entries.append(entry)
            _save(entries)
        if entry["action"].startswith("Startup:"):
            from core import boot_cost
            boot_cost.note_startup_change(entry["ts"])

        def _capture_after():
            try:
                after = _metrics(procs)
                late = None
                if callable(detail):
                    try:
                        late = str(detail())[:64]
                    except Exception:
                        late = None
                with _lock:
                    items = _load()
                    for e in reversed(items):
                        if e.get("id") == rid and e.get("after") is None:
                            e["after"] = after
                            if late:
                                e["detail"] = late
                            break
                    _save(items)
            except Exception:
                pass

        t = threading.Timer(
            _AFTER_DELAY_S if not delay else max(1.0, float(delay)),
            _capture_after)
        t.daemon = True
        t.start()
    except Exception:
        pass


def get_receipts() -> list:
    """Newest-first receipts (list of dicts). Never raises."""
    try:
        with _lock:
            return list(reversed(_load()))
    except Exception:
        return []


# ── Did it change anything? (2026-12-07, TURBO tab) ─────────────────────────
# A drop smaller than this is noise: RAM moves a point or two by itself and
# the CPU load jumps several points between two samples. Below it the answer
# is "no measurable change", never a made-up "faster" (the research's line
# between a real tool and snake oil).
MIN_DROP = {"ram_pct": 2.0, "cpu_load": 3.0, "procs": 1.0}


def compare(r: dict) -> dict:
    """{"rows": [(key, before, after, better)], "changed": bool, "done": bool}
    for one receipt; rows only for values measured on both sides."""
    b, a = (r or {}).get("before") or {}, (r or {}).get("after")
    rows = []
    for key in ("ram_pct", "cpu_load", "procs"):
        bv = b.get(key)
        if not isinstance(bv, (int, float)) or bv < 0:
            continue
        av = (a or {}).get(key)
        if a is not None and (not isinstance(av, (int, float)) or av < 0):
            continue
        better = a is not None and (bv - av) >= MIN_DROP[key]
        rows.append((key, bv, av, better))
    return {"rows": rows, "changed": any(x[3] for x in rows), "done": a is not None}
