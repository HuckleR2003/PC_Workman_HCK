"""hck_gpt.provenance - "How do I know?" under every answer (2.1.0, B22).

One thin grey line after an answer says what it stands on:

    How do I know? live readings from this PC, its recorded history · 14:02 · rules
    · CPU temperature not measured here

Nothing in it is guessed from the intent. While an answer is being made, the
data the program actually reads is noted: the functions that read live
sensors, the history database, the Windows event log, the last Health Center
scan and so on are wrapped once, and each call made from the answering thread
leaves its kind here. A thread-local list keeps background threads out.

The engine is "rules" unless Ollama wrote the answer (hybrid_engine notes it).
An answer that read nothing of this PC says so: "general answer, no reading
of this PC". Small talk gets no line.
"""
from __future__ import annotations

import functools
import threading
import time
import re
import types

_tl = threading.local()
_TEMP = re.compile(r"temperat|°C|\bstopni", re.I)
_done: set = set()
_lock = threading.Lock()

# (module, attribute, kind). An attribute "obj.method" wraps a method of an
# instance kept in the module.
TARGETS = (
    ("hck_gpt.data.live_sensors", "snapshot", "live"),
    ("hck_gpt.data.live_sensors", "get", "live"),
    ("core.live_collector", "fetch_mb_sensors", "live"),
    ("hck_stats_engine.db_manager", "db_manager.get_connection", "history"),
    ("core.time_travel", "stats", "history"),
    ("core.time_travel", "series", "history"),
    ("core.day_compare", "compare", "history"),
    ("hck_stats_engine.load_periods", "periods", "history"),
    ("core.pc_insight", "usage_norms", "history"),
    ("core.pc_insight", "process_anomalies", "history"),
    ("core.pc_insight", "hardware_errors", "events"),
    ("core.pc_insight", "findings", "health"),
    ("core.pc_insight", "disks", "disks"),
    ("core.pc_insight", "gaming_profile", "games"),
    ("core.pc_insight", "pc_age", "windows"),
    ("core.power_facts", "wake_history", "events"),
    ("core.power_facts", "wake_armed_devices", "windows"),
    ("core.power_facts", "battery_report", "hardware"),
    ("core.health_score", "cached_score", "scan"),
    ("core.thermal_baseline", "thermal_baseline.classify_temp", "norm"),
    ("core.thermal_baseline", "thermal_baseline.get_range", "norm"),
    ("core.thermal_baseline", "thermal_baseline.format_for_chat", "norm"),
    ("core.thermal_baseline", "thermal_baseline.training_status", "norm"),
    ("core.startup_state", "read", "startup"),
    ("core.component_check", "drivers", "drivers"),
    ("core.windows_state", "restart_waiting", "windows"),
    ("hck_gpt.memory.user_knowledge", "user_knowledge.get_all_hardware", "hardware"),
    ("hck_gpt.memory.user_knowledge", "user_knowledge.get_all_patterns", "history"),
    ("hck_gpt.context.system_context", "system_context.snapshot", "live"),
    ("hck_gpt.context.system_context", "system_context.build_llm_context", "live"),
    ("hck_gpt.context.system_context", "system_context.build_llm_context_windowed", "history"),
    ("psutil", "virtual_memory", "live"),
    ("psutil", "cpu_percent", "live"),
    ("psutil", "process_iter", "live"),
    ("psutil", "disk_usage", "live"),
    ("psutil", "disk_partitions", "live"),
    ("psutil", "sensors_battery", "live"),
    ("psutil", "boot_time", "windows"),
    ("psutil", "net_io_counters", "live"),
    ("hck_gpt.data.metrics_store", "metrics_store.get_history", "session"),
    ("hck_gpt.data.metrics_store", "metrics_store.daily_summary", "session"),
    ("hck_gpt.data.metrics_store", "metrics_store.last_session_extremes", "session"),
)

ORDER = ("live", "hardware", "session", "history", "norm", "games", "scan", "health", "events", "disks",
         "startup", "drivers", "windows")

WORDS = {
    "en": {"live": "live readings from this PC", "session": "readings from this session",
           "history": "this PC's recorded history", "norm": "the normal learned on this PC",
           "games": "recorded game sessions", "scan": "the last Health Center scan",
           "health": "the health check", "events": "the Windows event log", "disks": "disk readings",
           "hardware": "hardware details from Windows", "startup": "the startup list", "drivers": "the driver list", "windows": "Windows settings",
           "head": "How do I know?", "rules": "rules", "ollama": "Ollama on this PC",
           "none": "general answer, no reading of this PC", "no_cpu": "CPU temperature not measured here",
           "no_gpu": "GPU temperature not measured here"},
    "pl": {"live": "bieżące odczyty z tego PC", "session": "odczyty z tej sesji",
           "history": "zapisana historia tego PC", "norm": "norma nauczona na tym PC",
           "games": "zapisane sesje gier", "scan": "ostatnie skanowanie Centrum zdrowia",
           "health": "sprawdzenie zdrowia", "events": "dziennik zdarzeń Windows", "disks": "odczyty dysków",
           "hardware": "dane sprzętu z Windows", "startup": "lista autostartu", "drivers": "lista sterowników", "windows": "ustawienia Windows",
           "head": "Skąd to wiem?", "rules": "reguły", "ollama": "Ollama na tym PC",
           "none": "odpowiedź ogólna, bez odczytu z tego PC", "no_cpu": "temperatura procesora tu nie mierzona",
           "no_gpu": "temperatura karty tu nie mierzona"},
}

# answers that are talk, not knowledge: no line under them
QUIET = frozenset({
    "greeting", "thanks", "goodbye", "farewell", "small_talk", "smalltalk", "joke", "compliment",
    "insult", "help", "abort", "cancel", "yes", "no", "confirm", "deny", "presence", "how_are_you",
    "who_are_you", "name", "user_name", "easter_egg", "conversation_control", "repeat", "unknown",
    "emotion", "mood", "laugh", "ok",
})


def _wrap(fn, kind):
    @functools.wraps(fn)
    def inner(*a, **k):
        seen = getattr(_tl, "seen", None)
        if seen is not None:
            seen.add(kind)
            if kind == "live" and fn.__name__ == "snapshot":
                out = fn(*a, **k)
                try:
                    _tl.live = dict(out or {})
                except Exception:
                    pass
                return out
        return fn(*a, **k)
    inner._prov_kind = kind
    return inner


def install() -> int:
    """Wrap the readers of the modules that are already loaded. Returns how
    many were wrapped now (tests).

    It never imports anything itself: importing twenty modules on the first
    question, while a background thread was importing GPUtil, deadlocked the
    two imports and froze the chat. A module that loads later is wrapped at
    the next question (each start() calls this; done ones are skipped)."""
    import sys
    with _lock:
        n = 0
        for mod_name, attr, kind in TARGETS:
            key = (mod_name, attr)
            if key in _done:
                continue
            mod = sys.modules.get(mod_name)
            if mod is None:
                continue
            _done.add(key)
            try:
                if "." in attr:
                    obj_name, meth = attr.split(".", 1)
                    obj = getattr(mod, obj_name)
                    fn = getattr(obj, meth)
                    if getattr(fn, "_prov_kind", None) or not isinstance(fn, types.MethodType):
                        continue
                    setattr(obj, meth, _wrap(fn, kind))
                else:
                    fn = getattr(mod, attr)
                    if getattr(fn, "_prov_kind", None) or not isinstance(fn, types.FunctionType):
                        continue
                    setattr(mod, attr, _wrap(fn, kind))
                n += 1
            except Exception:
                continue
        return n


def start() -> None:
    """A new answer begins on this thread."""
    try:
        install()
    except Exception:
        pass
    _tl.seen = set()
    _tl.engine = "rules"
    _tl.live = None


def note(kind: str) -> None:
    seen = getattr(_tl, "seen", None)
    if seen is not None:
        seen.add(kind)


def note_engine(engine: str) -> None:
    """'ollama' when the local model wrote the answer."""
    if getattr(_tl, "seen", None) is not None:
        _tl.engine = engine


def take() -> dict:
    """What this answer read; stops noting."""
    rec = {"kinds": sorted(getattr(_tl, "seen", None) or (), key=lambda k: ORDER.index(k) if k in ORDER else 99),
           "engine": getattr(_tl, "engine", "rules"), "live": getattr(_tl, "live", None), "at": time.time()}
    _tl.seen = None
    return rec


def line(rec: dict | None, intent: str = "", lang: str = "en", text: str = "") -> str:
    """The grey line, or "" when none belongs under this answer. `text` is the
    answer: an unknown temperature is named only when the answer is about one."""
    if not rec:
        return ""
    w = WORDS["pl" if lang == "pl" else "en"]
    kinds = list(rec.get("kinds") or [])
    if intent in QUIET or (not kinds and not intent):
        return ""
    named = [w[k] for k in kinds if k in w]
    if len(named) > 5:
        more = len(named) - 4
        named = named[:4] + [f"+{more} more" if w is WORDS["en"] else f"i {more} innych"]
    what = ", ".join(named) if named else w["none"]
    engine = w["ollama"] if rec.get("engine") == "ollama" else w["rules"]
    out = f"{w['head']} {what} · {time.strftime('%H:%M', time.localtime(rec.get('at') or time.time()))} · {engine}"
    live = rec.get("live")
    if isinstance(live, dict) and "live" in kinds and _TEMP.search(text or ""):
        unknown = []
        try:
            if float(live.get("cpu_temp", -1) or -1) <= 0:
                unknown.append(w["no_cpu"])
        except Exception:
            pass
        if unknown:
            out += " · " + ", ".join(unknown)
    return out
