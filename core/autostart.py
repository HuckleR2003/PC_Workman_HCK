# core/autostart.py
"""PC Workman's own "start with Windows" (2.0.0, 2026-12-07).

PC Workman learns what is normal for this computer, and it only learns while
it runs. Until 2.0.0 the switch in Settings was off by default, so most people
never got more than a few hours of history. Marcin's 2.0.0 note: the first
launch of every new version turns autostart on.

Decision D1 (plan 2.0.0): on, but never behind the user's back.
  - First launch of a new version, user never switched it off: register the
    Run value for THIS exe (an old value may still point at the previous
    version's folder) and say so in a toast with a "Turn off" button.
  - The user switched it off in Settings themselves: do not override that.
    Ask once per new version instead.
  - Store install: Windows owns the startup task there (a Run value written
    from the package lands in its private registry), so nothing is written.
  - Not frozen (a run from the sources, the test suite): nothing is written.
    A test must never put the developer's python.exe into his real Run key.

Removed or switched off OUTSIDE PC Workman (Task Manager, Autoruns, a
cleaner, regedit) counts as the user's choice too (2026-12-22): a new
version then asks instead of writing the value back.

Settings (settings/app_settings.json):
  launch_at_startup          bool, mirrors the Run value
  launch_at_startup_user_off bool, the user turned it off by hand
  autostart_version_seen     str,  last version this check ran for
"""
from __future__ import annotations

import os
import sys

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "PC_Workman_HCK"
# Task Manager's "Disable": the Run value stays, a flag here makes Windows skip it
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def _settings_file() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "app_settings.json")


def _load() -> dict:
    from utils.prefs_io import load_json
    d = load_json(_settings_file(), {})
    return d if isinstance(d, dict) else {}


def _save(values: dict) -> None:
    from utils.prefs_io import edit_json
    edit_json(_settings_file(), lambda cur: cur.update(values))


def command() -> str:
    """The command line Windows runs at login. The frozen exe needs no
    script argument (before 2.0.0 the exe path was passed to itself)."""
    exe = os.path.abspath(sys.executable)
    if getattr(sys, "frozen", False):
        return f'"{exe}"'
    script = os.path.abspath(sys.argv[0]) if sys.argv and sys.argv[0] else ""
    return f'"{exe}" "{script}"'


def registered_command():
    """The Run value as Windows has it now, or None."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            val, _ = winreg.QueryValueEx(k, VALUE_NAME)
            return str(val)
    except Exception:
        return None


def approved_off() -> bool:
    """True when Task Manager (or anything that writes the same flag) has
    disabled our Run value: first byte odd = disabled."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY) as k:
            val, _ = winreg.QueryValueEx(k, VALUE_NAME)
        return isinstance(val, (bytes, bytearray)) and len(val) > 0 and bool(val[0] & 1)
    except Exception:
        return False


def _approve() -> None:
    """The user turned it on in Settings: clear Task Manager's flag too, or
    Windows keeps skipping the value we just wrote."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, APPROVED_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, VALUE_NAME, 0, winreg.REG_BINARY, b"\x02" + b"\x00" * 11)
    except Exception:
        pass


def is_enabled() -> bool:
    """Does Windows really start PC Workman at login? The Run value exists
    and Task Manager has not disabled it."""
    return registered_command() is not None and not approved_off()


def points_here() -> bool:
    """True when the Run value starts THIS program (not an older folder)."""
    cur = registered_command()
    return bool(cur) and os.path.normcase(cur.strip()) == os.path.normcase(command().strip())


def set_enabled(on: bool, by_user: bool = False) -> bool:
    """Write or remove the Run value. by_user=True records the user's own
    choice, which the new-version check respects. Returns success."""
    ok = True
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE) as k:
            if on:
                winreg.SetValueEx(k, VALUE_NAME, 0, winreg.REG_SZ, command())
                if by_user and approved_off():
                    _approve()
            else:
                try:
                    winreg.DeleteValue(k, VALUE_NAME)
                except FileNotFoundError:
                    pass
    except Exception as exc:
        print(f"[Autostart] registry error: {exc}")
        ok = False
    values = {"launch_at_startup": bool(on) if ok else is_enabled()}
    if by_user:
        values["launch_at_startup_user_off"] = not on
    try:
        _save(values)
    except Exception:
        pass
    return ok


def check_new_version(app_version: str = None, frozen: bool = None,
                      store: bool = None) -> str:
    """Run once at start. Returns what happened:
      "skip"      nothing to do (same version, Store, or a source run)
      "enabled"   autostart switched on for this version -> tell the user
      "ask"       the user had turned it off -> ask once
      "failed"    the registry write failed
    """
    if app_version is None:
        from utils.app_version import APP_VERSION as app_version
    if frozen is None:
        frozen = bool(getattr(sys, "frozen", False))
    if store is None:
        try:
            from utils.install_kind import is_store
            store = is_store()
        except Exception:
            store = False
    if not frozen or store:
        return "skip"
    s = _load()
    if s.get("autostart_version_seen") == app_version:
        # same version: only repair a value that points at another folder
        if s.get("launch_at_startup") and is_enabled() and not points_here():
            set_enabled(True)
        return "skip"
    _save({"autostart_version_seen": app_version})
    # it was on, and now Windows does not start it: someone outside PC Workman
    # removed or disabled it, and that is the user's decision as much as ours
    if s.get("launch_at_startup") and not s.get("launch_at_startup_user_off") \
            and (registered_command() is None or approved_off()):
        _save({"launch_at_startup": False, "launch_at_startup_user_off": True})
        return "ask"
    if s.get("launch_at_startup_user_off"):
        return "ask"
    return "enabled" if set_enabled(True) else "failed"
