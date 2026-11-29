"""
Low space reminder  -  PC Workman
=================================
hck_GPT says it once when a drive runs low, and deletes nothing (2026-11-21).

The two alerts it replaces fired every 5 minutes for as long as the system
drive had under 4 GB (too late to be useful), and pointed at a TEMP button
that is long gone.

    low       free < 10 % of the drive, or < 10 GB on a drive of 64 GB+
    episode   one reminder per drive until the drive has room again
              (10 % and 5 GB above the line); then a new episode can start
    again     after 7 days if it is still low, or once more when it drops
              under 3 GB (critical)

State in data/cache/space_reminder.json, so a restart does not repeat it.
"""
from __future__ import annotations

import os
import time

LOW_PCT = 10.0
LOW_GB = 10.0
CRIT_GB = 3.0
RESET_EXTRA_GB = 5.0
AGAIN_S = 7 * 86400
_GB = 1024 ** 3


def _path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "data", "cache", "space_reminder.json")


def is_low(free: float, total: float) -> bool:
    if total <= 0:
        return False
    pct = free / total * 100
    return pct < LOW_PCT or (total >= 64 * _GB and free < LOW_GB * _GB)


def has_room(free: float, total: float) -> bool:
    if total <= 0:
        return True
    pct = free / total * 100
    line = LOW_GB * _GB if total >= 64 * _GB else 0
    return pct >= LOW_PCT and free >= max(line, total * LOW_PCT / 100) + RESET_EXTRA_GB * _GB


def decide(drive: str, free: float, total: float, state: dict, now: float) -> str | None:
    """'low' | 'critical' | None, and updates `state` (one entry per drive)."""
    st = state.get(drive) or {}
    if st and has_room(free, total):
        state.pop(drive, None)
        return None
    if not is_low(free, total):
        return None
    critical = free < CRIT_GB * _GB
    if "ts" not in st:
        kind = "critical" if critical else "low"
    elif critical and not st.get("critical"):
        kind = "critical"
    elif now - st["ts"] >= AGAIN_S:
        kind = "critical" if critical else "low"
    else:
        return None
    state[drive] = {"ts": now, "free": free, "critical": bool(st.get("critical") or critical)}
    return kind


def message(drive: str, free: float, total: float, kind: str, lang: str = "pl") -> str:
    gb = free / _GB
    pct = free / total * 100 if total else 0
    num = f"{gb:.1f}".replace(".", ",") if lang != "en" else f"{gb:.1f}"
    if lang == "en":
        head = (f"hck_GPT: 💾 {drive} is almost full: {num} GB left ({pct:.0f}%)."
                if kind == "critical" else
                f"hck_GPT: 💾 {drive} is running low: {num} GB left ({pct:.0f}%).")
        return (head + " Below about 10% Windows updates fail and the PC slows down. "
                "Cleanup shows what is safe to remove and the disk analysis shows where the space went. "
                "I delete nothing myself. [-> Cleanup]")
    head = (f"hck_GPT: 💾 Dysk {drive} jest prawie pełny: zostało {num} GB ({pct:.0f}%)."
            if kind == "critical" else
            f"hck_GPT: 💾 Na dysku {drive} kończy się miejsce: zostało {num} GB ({pct:.0f}%).")
    return (head + " Poniżej około 10% aktualizacje Windows się nie instalują, a komputer zwalnia. "
            "Oczyszczanie pokaże, co bezpiecznie usunąć, a analiza dysku, gdzie jest najwięcej. "
            "Niczego nie usuwam sam. [-> Cleanup]")


def drives() -> list:
    """[(label, free, total)] of local fixed drives."""
    out = []
    try:
        import psutil
        for part in psutil.disk_partitions(all=False):
            if not part.mountpoint or part.fstype in ("cdfs", "udf", "") or "cdrom" in part.opts:
                continue
            try:
                u = psutil.disk_usage(part.mountpoint)
            except Exception:
                continue
            out.append((part.mountpoint.rstrip("\\/") or part.device, float(u.free), float(u.total)))
    except Exception:
        pass
    return out


def check(lang: str = "pl", now: float | None = None, drive_list=None, say=None) -> list:
    """Messages to say now (usually none). With `say(msg) -> bool` a message
    counts as said only when it really went out (hck_GPT may hold it while
    the user is busy); otherwise it is tried again on the next check."""
    now = time.time() if now is None else now
    try:
        from utils.prefs_io import load_json, save_json
    except Exception:
        return []
    p = _path()
    state = load_json(p, {}) or {}
    before = repr(state)
    out = []
    for label, free, total in (drive_list if drive_list is not None else drives()):
        old = state.get(label)
        kind = decide(label, free, total, state, now)
        if kind:
            msg = message(label, free, total, kind, lang)
            if say is not None and not say(msg):
                if old is None:
                    state.pop(label, None)
                else:
                    state[label] = old
                continue
            out.append(msg)
    if repr(state) != before:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        save_json(p, state)
    return out
