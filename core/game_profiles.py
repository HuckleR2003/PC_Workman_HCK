"""
Game profiles  -  PC Workman
============================
Per game: show the in-game overlay with this game's own layout, and/or
stop the TURBO services profile, when the game starts; undo both when it
ends (2026-11-21).

Nothing happens for a game without a profile, and a profile is only ever
made by the user (My PC › Gaming › Game profiles). TURBO needs administrator
rights; without them the profile shows the overlay and skips TURBO.

    settings/game_profiles.json
        profiles  {family: {"name", "overlay", "metrics", "style", "turbo"}}
        seen      [{"family", "name", "ts"}] newest first, for the list

Fed by GamingToastWatcher (the one process poller) through
register_game_observer, on its thread: the overlay is opened on the Tk
thread with root.after, TURBO in its own thread.
"""
from __future__ import annotations

import os
import threading
import time

MAX_SEEN = 20


def _path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "settings", "game_profiles.json")


def _load() -> dict:
    try:
        from utils.prefs_io import load_json
        d = load_json(_path(), {}) or {}
    except Exception:
        d = {}
    d.setdefault("profiles", {})
    d.setdefault("seen", [])
    return d


def _save(d: dict) -> None:
    try:
        from utils.prefs_io import save_json
        os.makedirs(os.path.dirname(_path()), exist_ok=True)
        save_json(_path(), d)
    except Exception:
        pass


def _family(exe: str) -> str:
    try:
        from core.game_detect import game_family
        return game_family(exe)
    except Exception:
        return (exe or "").strip().lower()


def _name(exe: str, label: str = "") -> str:
    if label and label.lower() != (exe or "").lower():
        return label
    try:
        from core.game_detect import display_name
        return display_name(exe)
    except Exception:
        return exe


# ── store ─────────────────────────────────────────────────────────────────────
def profiles() -> dict:
    return dict(_load()["profiles"])


def get(family: str) -> dict | None:
    return _load()["profiles"].get(family)


def put(family: str, name: str, overlay: bool, turbo: bool,
        metrics=None, style=None) -> None:
    d = _load()
    if not overlay and not turbo:
        d["profiles"].pop(family, None)
    else:
        d["profiles"][family] = {"name": name, "overlay": bool(overlay), "turbo": bool(turbo),
                                 "metrics": list(metrics or []), "style": dict(style or {})}
    _save(d)


def seen() -> list:
    return list(_load()["seen"])


def note_seen(family: str, name: str, now: float | None = None) -> None:
    d = _load()
    s = [x for x in d["seen"] if x.get("family") != family]
    s.insert(0, {"family": family, "name": name, "ts": now or time.time()})
    d["seen"] = s[:MAX_SEEN]
    _save(d)


# ── runner ────────────────────────────────────────────────────────────────────
class ProfileRunner:
    """Observer for GamingToastWatcher. `root_getter()` gives the Tk root."""

    def __init__(self, root_getter=None, overlay_on=None, overlay_off=None,
                 turbo_on=None, turbo_off=None, is_admin=None, turbo_active=None):
        self._root_getter = root_getter
        self._overlay_on = overlay_on or self._default_overlay_on
        self._overlay_off = overlay_off or self._default_overlay_off
        self._turbo_on = turbo_on or self._default_turbo_on
        self._turbo_off = turbo_off or self._default_turbo_off
        self._is_admin = is_admin or self._default_is_admin
        self._turbo_active = turbo_active or self._default_turbo_active
        self.overlay_by: str | None = None      # exe that opened the overlay
        self.turbo_by: str | None = None
        self._lock = threading.Lock()

    def on_game_event(self, event: str, exe: str, label: str = "") -> None:
        if event not in ("start", "end") or not exe:
            return
        e = exe.strip().lower()
        fam = _family(exe)
        with self._lock:
            if event == "start":
                note_seen(fam, _name(exe, label))
                prof = get(fam)
                if not prof:
                    return
                if prof.get("overlay") and self.overlay_by is None:
                    self.overlay_by = e
                    self._on_tk(lambda: self._overlay_on(prof.get("metrics"), prof.get("style")))
                # TURBO the user started by hand is theirs: not touched, not restored
                if (prof.get("turbo") and self.turbo_by is None and self._is_admin()
                        and not self._turbo_active()):
                    self.turbo_by = e
                    self._in_thread(lambda: self._turbo_on(prof.get("name") or fam))
                return
            if self.overlay_by == e:
                self.overlay_by = None
                self._on_tk(self._overlay_off)
            if self.turbo_by == e:
                self.turbo_by = None
                self._in_thread(self._turbo_off)

    # ── plumbing ──────────────────────────────────────────────────────────────
    def _on_tk(self, fn) -> None:
        root = self._root_getter() if self._root_getter else None
        if root is None:
            fn()
            return
        try:
            root.after(0, fn)
        except Exception:
            pass

    @staticmethod
    def _in_thread(fn) -> None:
        threading.Thread(target=fn, daemon=True, name="game_profile").start()

    def _default_overlay_on(self, metrics, style) -> None:
        try:
            import ui.components.ingame_overlay as igo
            root = self._root_getter() if self._root_getter else None
            if root is not None and not igo.is_running():
                igo.launch_ingame_overlay(root, metrics or ["cpu_pct", "gpu_pct", "fps"], style)
        except Exception as e:
            print(f"[GameProfiles] overlay: {e}")

    @staticmethod
    def _default_overlay_off() -> None:
        try:
            import ui.components.ingame_overlay as igo
            igo.stop_ingame_overlay()
        except Exception:
            pass

    @staticmethod
    def _default_turbo_on(game: str) -> None:
        try:
            from core.turbo_manager import turbo_services
            key = turbo_services.get_active_profile()
            try:
                from core.opt_receipts import record as _receipt
                _receipt(f"TURBO services: {key}", detail=f"game profile: {game}"[:64])
            except Exception:
                pass
            turbo_services.stop_profile(key, by="game")
        except Exception as e:
            print(f"[GameProfiles] turbo: {e}")

    @staticmethod
    def _default_turbo_off() -> None:
        try:
            from core.turbo_manager import turbo_services
            turbo_services.restore_all(how="game_over")
        except Exception:
            pass

    @staticmethod
    def _default_turbo_active() -> bool:
        try:
            from core.turbo_manager import turbo_services
            return bool(turbo_services.active)
        except Exception:
            return True

    @staticmethod
    def _default_is_admin() -> bool:
        try:
            from utils.admin import is_admin
            return bool(is_admin())
        except Exception:
            return False


runner = ProfileRunner()
