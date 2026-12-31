"""core/auto_cleanup.py - cleaning by itself, once a week (2.1.0, 2026-12-23).

Marcin's yes (question 4 of the Health Center): OFF by default; only files
that rebuild themselves; never on battery and never during a game.

What it touches (AUTO_KEYS): the user's temporary files, the thumbnail
cache, the browsers' page caches and the launchers' / apps' caches. The same
places Cleanup knows (core/cleanup.py), with the same rules: files from the
last day, files that changed since the scan and programs that are open are
skipped, nothing outside those folders is ever touched.

What it never touches: shader caches (every game builds them again and
stutters once), crash reports and minidumps (they explain a crash later),
anything that needs administrator rights, the Recycle Bin, Downloads,
developer caches.

When it runs: the auto-optimizer's loop calls tick(); at most one look
every CHECK_S, a cleanup when the last one is EVERY_DAYS old and the PC is
on mains power, no game is running and safe mode is off. The cleanup runs on
its own thread. Each run is one line in the activity log.
"""
from __future__ import annotations

import os
import threading
import time

AUTO_KEYS = ("user_temp", "thumb_cache",
             "br_chrome", "br_edge", "br_brave", "br_opera", "br_operagx", "br_firefox", "br_vivaldi",
             "game_epic", "game_battlenet", "app_discord", "app_steam", "app_spotify")
NEVER = ("shader_cache", "steam_shaders", "error_reports", "system_reports", "recycle_bin", "big_downloads")
EVERY_DAYS = 7
CHECK_S = 15 * 60                     # how often tick() looks at all
RETRY_S = 60 * 60                     # waited for battery or a game: look again in an hour

_state = {"next": 0.0, "busy": False, "tried": 0.0}
_lock = threading.Lock()


def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "auto_cleanup.json")


def settings() -> dict:
    """{"on": bool, "last": ts, "last_freed": bytes, "last_files": n, "waited": reason}"""
    try:
        from utils.prefs_io import load_json
        d = load_json(_path(), {}) or {}
    except Exception:
        d = {}
    return {"on": bool(d.get("on", False)), "last": float(d.get("last") or 0),
            "last_freed": int(d.get("last_freed") or 0), "last_files": int(d.get("last_files") or 0),
            "waited": str(d.get("waited") or "")}


def _save(**changes) -> None:
    try:
        from utils.prefs_io import update_json
        update_json(_path(), {}, **changes)
    except Exception:
        pass


def set_on(on: bool) -> None:
    """The switch. Turning it on does not clean at once: the first look comes
    with the next tick, under the same conditions as every other."""
    _save(on=bool(on))
    _state["next"] = 0.0


def on_battery() -> bool:
    try:
        import psutil
        b = psutil.sensors_battery()
        return b is not None and b.power_plugged is False      # None: Windows does not know (26.12)
    except Exception:
        return False                  # a desktop: no battery to protect


def game_running() -> bool:
    try:
        import psutil
        from core.game_detect import is_game
        for p in psutil.process_iter(["pid", "name"]):
            name = p.info.get("name") or ""
            if name and is_game(name, p.info.get("pid")):
                return True
    except Exception:
        return True                   # cannot tell: wait, never clean blind
    return False


def why_not(now: float | None = None, s: dict | None = None) -> str:
    """'' when a cleanup may run now, otherwise the reason it waits."""
    now = time.time() if now is None else now
    s = s or settings()
    if not s["on"]:
        return "off"
    # "tried": a run whose date could not be saved (a full disk) still counts
    if now - max(s["last"], _state.get("tried", 0.0)) < EVERY_DAYS * 86400:
        return "not_due"
    try:
        from core import safe_mode
        if safe_mode.active:
            return "safe_mode"
    except Exception:
        pass
    if on_battery():
        return "battery"
    if game_running():
        return "game"
    return ""


def run(cleanup=None, now: float | None = None) -> dict:
    """One automatic cleanup. cleanup: core.cleanup or a stand-in (tests)."""
    now = time.time() if now is None else now
    if cleanup is None:
        from core import cleanup
    spec = [x for x in cleanup.categories_spec() if x[0] in AUTO_KEYS and x[0] not in NEVER
            and not x[2].get("admin") and not x[2].get("manual")]
    cats = cleanup.scan(now=now, spec=spec, remember=False)
    _state["tried"] = now
    chosen = [c for c in cats if c.key in AUTO_KEYS and not c.blocked and c.size]
    for c in cats:
        c.selected = c in chosen
    out = cleanup.clean(chosen) if chosen else {"freed": 0, "files": 0, "skipped": 0, "per": {}}
    freed, files = int(out.get("freed", 0) or 0), int(out.get("files", 0) or 0)
    _save(last=now, last_freed=freed, last_files=files, waited="")
    try:
        from core import activity_log
        activity_log.event("auto_cleanup", "Cleanup", "cleaned", why="weekly", freed=freed, files=files,
                           what=",".join(c.key for c in chosen),
                           skipped_open=",".join(c.key for c in cats if c.blocked))
    except Exception:
        pass
    return out


def tick(now: float | None = None) -> str:
    """From the auto-optimizer's loop. Cheap: one look every CHECK_S. Returns
    what it did: '' (not looked), 'started', or the reason it waits."""
    now = time.time() if now is None else now
    with _lock:
        if now < _state["next"] or _state["busy"]:
            return ""
        _state["next"] = now + CHECK_S
    s = settings()
    why = why_not(now, s)
    if why in ("battery", "game", "safe_mode"):
        _state["next"] = now + RETRY_S
        if s["waited"] != why:
            _save(waited=why)
    if why:
        return why
    _state["busy"] = True

    def work():
        try:
            run(now=time.time())
        except Exception as e:
            print(f"[AutoCleanup] {e}")
        finally:
            _state["busy"] = False
    threading.Thread(target=work, daemon=True, name="auto-cleanup").start()
    return "started"
