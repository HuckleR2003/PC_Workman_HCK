"""hck_gpt/actions.py - the only place a chat button can come from (2026-12-22).

A button in the chat is a marker {{act:kind|target|label}} that the panel
turns into a clickable name. Before, the panel turned ANY such text into a
button, so a program name, a service name or a window title that carried a
marker became one too. Now a responder asks here for its button, this
module remembers the exact marker it handed out, and the panel draws only
markers it finds here (each one once). Anything else that looks like a
marker is shown as plain text.

    button(kind, target, label, verified=True) -> "{{act:...}}"
    card(kind, target)                         -> "§CARD kind|target"
    take(marker) / take_card(line)             -> True once per handed-out one
"""
from __future__ import annotations

import threading
import time
from collections import OrderedDict

KINDS = frozenset({"startup", "service", "power", "finding", "shutdown", "forum", "contact",
                   "review", "programs", "game", "engine", "task", "kill", "app"})
TTL_S = 3600.0
MAX = 500

_lock = threading.Lock()
_given: "OrderedDict[str, list]" = OrderedDict()      # marker -> [count, ts]


def _clean(s, n: int = 120) -> str:
    s = str(s if s is not None else "?")
    for a, b in (("|", "/"), ("{", "("), ("}", ")"), ("\n", " "), ("\r", " ")):
        s = s.replace(a, b)
    return s.strip()[:n] or "?"


def _remember(key: str) -> None:
    now = time.time()
    with _lock:
        for k in [k for k, v in _given.items() if now - v[1] > TTL_S]:
            del _given[k]
        v = _given.pop(key, [0, now])
        _given[key] = [v[0] + 1, now]
        while len(_given) > MAX:
            _given.popitem(last=False)


def _take(key: str) -> bool:
    with _lock:
        v = _given.get(key)
        if not v or time.time() - v[1] > TTL_S:
            _given.pop(key, None)
            return False
        v[0] -= 1
        if v[0] <= 0:
            del _given[key]
        return True


def button(kind: str, target, label, verified: bool = True) -> str:
    if kind not in KINDS:
        raise ValueError(f"unknown chat action: {kind}")
    m = "{{act:" + kind + "|" + _clean(target, 200) + "|" + ("" if verified else "?") + _clean(label) + "}}"
    _remember(m)
    return m


def card(kind: str, target) -> str:
    if kind not in KINDS:
        raise ValueError(f"unknown chat action: {kind}")
    line = "§CARD " + kind + "|" + _clean(target, 200)
    _remember(line)
    return line


def take(marker: str) -> bool:
    return _take(marker)


def take_card(line: str) -> bool:
    return _take(line)


def forget_all() -> None:          # tests
    with _lock:
        _given.clear()
