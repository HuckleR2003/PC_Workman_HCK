"""core.turbo_auto - Turbo Boost by itself when a game starts (2026-11-28).

The Turbo Boost page has a switch "turn on by itself when a game starts".
hck_GPT's proactive monitor already receives every game start and end from
the gaming watcher; it calls on_game() here.

  start  Turbo off and the switch on: Turbo goes on, and this module
         remembers that the GAME turned it on
  end    Turbo goes off again, but only when the game turned it on. A Turbo
         the user started by hand stays on.
"""
from __future__ import annotations

import threading

_STATE = {"by_game": None}
_lock = threading.Lock()


def _enabled() -> bool:
    try:
        from ui.pages.optimization_services import turbo_options
        return bool(turbo_options().get("auto_on_game"))
    except Exception:
        return False


def on_game(event: str, exe: str) -> str | None:
    """Returns "on" / "off" when it switched Turbo, else None."""
    try:
        from ui.pages import optimization_services as osv
    except Exception:
        return None
    with _lock:
        if event == "start":
            if not _enabled() or osv.is_turbo_active():
                return None
            osv.launch_turbo(True)
            _STATE["by_game"] = (exe or "").lower()
            return "on"
        if event == "end" and _STATE["by_game"] and _STATE["by_game"] == (exe or "").lower():
            _STATE["by_game"] = None
            if osv.is_turbo_active():
                osv.set_turbo_active(False)
                return "off"
    return None


def started_by_game() -> str | None:
    return _STATE["by_game"]
