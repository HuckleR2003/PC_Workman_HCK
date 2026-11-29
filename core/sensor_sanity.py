"""
Sensor sanity  -  PC Workman
============================
Tells a real reading from a sensor that only looks like one (2026-11-21).

Boards report inputs that are not wired to anything. LibreHardwareMonitor
shows them as temperatures like 110, 118 or 127 °C (an unconnected AUXTIN or
the 0x7F "no value"), voltages read without their divider (a "+12 V" rail at
2 V), or values that flip between 0 and 125. A monitor that believes them
raises alarms nobody can act on and teaches its learned normal nonsense.

Rules (one reason per key):
    impossible  a value no part reaches: temperature >= 110 °C, a rail
                outside +-25 % of its nominal, a fan above 15 000 RPM
    jumps       the last readings contain both <= 5 °C and >= 100 °C
    stuck       the exact same temperature for STUCK_S while the CPU load
                moved by 30 points or more (a live sensor follows the load)

The live collector checks every reading here. A flagged value is written
to live_sensors as -1 (missing) so alerts, the history database and the
learned normal skip it; `flags()` keeps the reason for DeepMonitor, which
shows the raw value marked instead of hiding it.
"""
from __future__ import annotations

import threading
import time
from collections import deque

TEMP_IMPOSSIBLE_C = 110.0
FAN_MAX_RPM = 15000
STUCK_S = 1800.0
STUCK_LOAD_SPAN = 30.0
_JUMP_WINDOW = 10

# nominal +-25 %; Vcore/GPU core are ranges, not rails
VOLT_RANGES = {
    "12v": (9.0, 15.0),
    "5v": (3.75, 6.25),
    "33v": (2.5, 4.1),
    "vcore": (0.3, 1.8),
    "gpu": (0.3, 1.5),
}


def volt_kind(key: str) -> str | None:
    k = key.lower()
    for kind in ("vcore", "gpu", "12v", "33v", "5v"):
        if k.endswith(kind) or k.endswith("volt_" + kind):
            return kind
    return None


class SensorSanity:
    def __init__(self, stuck_s: float = STUCK_S):
        self.stuck_s = stuck_s
        self._lock = threading.Lock()
        self._hist: dict = {}          # key -> deque[(ts, v)]
        self._load: deque = deque()    # (ts, cpu load)
        self._flags: dict = {}         # key -> reason

    # ── inputs ────────────────────────────────────────────────────────────────
    def note_load(self, load, now: float | None = None) -> None:
        if load is None or load < 0:
            return
        now = time.time() if now is None else now
        with self._lock:
            self._load.append((now, float(load)))
            while self._load and now - self._load[0][0] > self.stuck_s + 60:
                self._load.popleft()

    def check(self, key: str, value, kind: str, now: float | None = None) -> str | None:
        """kind: "temp" | "volt" | "fan". Returns the reason or None.
        Missing values (None or < 0) are not judged and keep the old flag."""
        if value is None:
            return self._flags.get(key)
        v = float(value)
        if v < 0:
            return self._flags.get(key)
        now = time.time() if now is None else now
        reason = None
        with self._lock:
            h = self._hist.setdefault(key, deque())
            h.append((now, v))
            keep = self.stuck_s + 60
            while h and now - h[0][0] > keep:
                h.popleft()
            if kind == "temp":
                if v >= TEMP_IMPOSSIBLE_C:
                    reason = "impossible"
                else:
                    last = [x for _t, x in list(h)[-_JUMP_WINDOW:]]
                    if any(x <= 5 for x in last) and any(x >= 100 for x in last):
                        reason = "jumps"
                    elif self._stuck(h, now):
                        reason = "stuck"
            elif kind == "volt":
                rng = VOLT_RANGES.get(volt_kind(key) or "")
                if rng and v > 0 and not (rng[0] <= v <= rng[1]):
                    reason = "impossible"
            elif kind == "fan":
                if v > FAN_MAX_RPM:
                    reason = "impossible"
            if reason:
                self._flags[key] = reason
            else:
                self._flags.pop(key, None)
        return reason

    def _stuck(self, h: deque, now: float) -> bool:
        if not h or now - h[0][0] < self.stuck_s:
            return False
        first = h[0][1]
        if any(x != first for _t, x in h):
            return False
        loads = [x for t, x in self._load if t >= h[0][0]]
        return bool(loads) and max(loads) - min(loads) >= STUCK_LOAD_SPAN

    # ── outputs ───────────────────────────────────────────────────────────────
    def flags(self) -> dict:
        with self._lock:
            return dict(self._flags)

    def is_false(self, key: str) -> bool:
        with self._lock:
            return key in self._flags

    def reset(self) -> None:
        with self._lock:
            self._hist.clear()
            self._load.clear()
            self._flags.clear()


sanity = SensorSanity()


def plausible_temp(v) -> bool:
    """Cheap check for code that reads stored history (thermal_baseline)."""
    try:
        return 0 < float(v) < TEMP_IMPOSSIBLE_C
    except (TypeError, ValueError):
        return False


def gpu_fan_state(fan_pct, gpu_load, gpu_temp) -> str | None:
    """"zero_rpm" when a stopped GPU fan is the card's quiet mode,
    "stopped_hot" when it is stopped on a hot card, else None."""
    try:
        f, l, t = float(fan_pct), float(gpu_load), float(gpu_temp)
    except (TypeError, ValueError):
        return None
    if f != 0:
        return None
    if t >= 75:
        return "stopped_hot"
    if l < 40 and 0 < t < 60:
        return "zero_rpm"
    return None


_REASON = {
    "impossible": {"pl": "fałszywy czujnik: takiej wartości ta część nie osiąga",
                   "en": "false sensor: no part reaches this value"},
    "jumps": {"pl": "fałszywy czujnik: skacze między 0 a ponad 100",
              "en": "false sensor: jumps between 0 and over 100"},
    "stuck": {"pl": "podejrzany czujnik: stoi w miejscu, choć obciążenie się zmienia",
              "en": "doubtful sensor: stands still while the load changes"},
    "zero_rpm": {"pl": "0 obr./min przy lekkim obciążeniu to tryb cichy karty, nie awaria",
                 "en": "0 RPM at light load is the card's quiet mode, not a fault"},
    "stopped_hot": {"pl": "wentylator stoi, a karta jest gorąca: sprawdź go",
                    "en": "the fan is stopped and the card is hot: check it"},
}


_SHORT = {
    "impossible": {"pl": "fałszywy czujnik", "en": "false sensor"},
    "jumps": {"pl": "fałszywy czujnik (skoki)", "en": "false sensor (jumps)"},
    "stuck": {"pl": "podejrzany: stoi w miejscu", "en": "doubtful: stands still"},
    "zero_rpm": {"pl": "tryb cichy 0 RPM, norma", "en": "0 RPM quiet mode, normal"},
    "stopped_hot": {"pl": "stoi, karta gorąca!", "en": "stopped, card hot!"},
}


def reason_text(reason: str, lang: str = "en", short: bool = False) -> str:
    d = (_SHORT if short else _REASON).get(reason)
    if not d:
        return ""
    return d["en" if lang == "en" else "pl"]
