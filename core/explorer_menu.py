"""
core/explorer_menu.py - PC Workman in the Explorer right-click menu (2.1.0, Marcin 24.12)
=========================================================================================
Two entries, with the PC Workman icon:

    "Ask hck_GPT"         on a file, a folder, a shortcut, and on the empty space
                          of a folder or the desktop (ui/ask_popup.py)
    "Delete for sure"     on a file or a folder (ui/sure_delete_window.py)

Written under HKCU\\Software\\Classes, so no administrator is needed. On
Windows 11 such entries sit under "Show more options" (Shift + right-click
opens that menu at once). The new top menu of Windows 11 only takes programs
with a package identity and a signed COM handler: core/explorer_menu_modern.py
(2.1.0) adds it next to these, once its certificate is trusted.

On by default since 2.1.0 (Marcin, 25.12): the first start of the built
program (a new install or an update from 2.0.0) switches it on once, says so
in the welcome window and in "New in 2.1.0" with a "Turn off" link, and
writes it in the activity log ("on by default"). A run from the sources never
does it, and once the person switches it off it stays off. Like everything
PC Workman changes, it is written down first: the record
(settings/explorer_menu.json) lists every key before the key exists, and
switching off removes exactly the keys on that list that still carry our
mark, nothing else. It is not in core/change_journal.py on purpose: the
journal puts things back at every start, and this one is meant to stay.

A ZIP can move or be deleted. At every start: when the menu is on, the keys
follow the program to its new folder; when it is off, any key of ours whose
program file no longer exists is removed, so no dead entry stays behind.
"Remove all PC Workman entries" in Settings removes them before a deletion.

The Store version cannot do it: a package writes the registry into its own
private copy (MSIX virtualization), so Explorer would never see the entries.

    available()      (True, "") or (False, "store" | "not_windows")
    state()          "off" | "on" | "moved" (ours, but for another folder)
    enable(lang)     True when every key is written
    disable()        True when none of ours is left
    refresh_if_on()  at start: the program moved or the language changed
    on_start()       at start: the default, the move, the dead keys
    remove_all()     every key of ours, and it stays off
    announce()       True while the welcome window should say it was switched on
"""
from __future__ import annotations

import os
import re
import sys
import time

ROOT = r"Software\Classes"
MARK = "PCWorkman"                 # a value in each of our keys: only those are ever removed
ASK, DELETE = "PCWorkman.Ask", "PCWorkman.Delete"

# (class, verb, flag, argument). "*" covers every file, shortcuts included;
# Directory\Background is the empty space of an open folder.
VERBS = (
    ("*", ASK, "--ask", '"%1"'),
    ("Directory", ASK, "--ask", '"%1"'),
    ("Directory\\Background", ASK, "--ask-here", '"%V"'),
    ("DesktopBackground", ASK, "--ask-here", ""),
    ("*", DELETE, "--sure-delete", '"%1"'),
    ("Directory", DELETE, "--sure-delete", '"%1"'),
)
LABEL = {ASK: {"pl": "Zapytaj hck_GPT", "en": "Ask hck_GPT"},
         DELETE: {"pl": "Usuń na pewno (PC Workman)", "en": "Delete for sure (PC Workman)"}}
FLAGS = ("--ask", "--ask-here", "--sure-delete")


# ── the registry, behind one small door the tests can replace ────────────────
class _Registry:
    def _key(self, path, write=False):
        import winreg
        if write:
            return winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, path, 0, winreg.KEY_WRITE | winreg.KEY_READ)
        return winreg.OpenKey(winreg.HKEY_CURRENT_USER, path)

    def set(self, path: str, name: str, value: str) -> None:
        import winreg
        with self._key(path, write=True) as k:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)

    def get(self, path: str, name: str):
        import winreg
        try:
            with self._key(path) as k:
                return winreg.QueryValueEx(k, name)[0]
        except OSError:
            return None

    def exists(self, path: str) -> bool:
        try:
            with self._key(path):
                return True
        except OSError:
            return False

    def delete(self, path: str) -> None:
        """The key and its "command" subkey (ours never have more)."""
        import winreg
        for p in (path + "\\command", path):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, p)
            except FileNotFoundError:
                pass


_reg = _Registry()


# ── what goes in ──────────────────────────────────────────────────────────────
def _program() -> list:
    """How Windows starts this program: [exe] or [pythonw, startup.py]."""
    exe = sys.executable
    if getattr(sys, "frozen", False):
        return [exe]
    w = os.path.join(os.path.dirname(exe), "pythonw.exe")       # no console window behind the popup
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return [w if os.path.isfile(w) else exe, os.path.join(root, "startup.py")]


def _icon() -> str:
    if getattr(sys, "frozen", False):
        return f"{sys.executable},0"
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(root, "data", "icons", "PCWorkman.ico")


def command(flag: str, arg: str) -> str:
    return " ".join([f'"{p}"' for p in _program()] + [flag] + ([arg] if arg else []))


def _path(cls: str, verb: str) -> str:
    return f"{ROOT}\\{cls}\\shell\\{verb}"


def keys() -> list:
    return [_path(c, v) for c, v, _f, _a in VERBS]


def _lang(lang: str | None) -> str:
    if lang in ("pl", "en"):
        return lang
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


# ── the record ────────────────────────────────────────────────────────────────
def _record_path() -> str:
    try:
        from utils.paths import APP_DIR
    except Exception:
        APP_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(APP_DIR, "settings", "explorer_menu.json")


def record() -> dict:
    from utils.prefs_io import load_json
    r = load_json(_record_path(), {})
    return r if isinstance(r, dict) else {}


def _write_record(**values) -> bool:
    try:
        from utils.prefs_io import update_json
        update_json(_record_path(), **values)
        return True
    except Exception:
        return False


# ── the questions ─────────────────────────────────────────────────────────────
def available() -> tuple:
    if sys.platform != "win32":
        return False, "not_windows"
    try:
        from utils.install_kind import is_store
        if is_store():
            return False, "store"
    except Exception:
        pass
    if "windowsapps" in sys.executable.lower():
        return False, "store"
    return True, ""


def _ours(path: str) -> bool:
    return _reg.get(path, MARK) is not None


def state() -> str:
    found = [(c, v, f, a) for c, v, f, a in VERBS if _ours(_path(c, v))]
    if not found:
        return "off"
    for c, v, f, a in found:
        if _reg.get(_path(c, v) + "\\command", "") != command(f, a):
            return "moved"
    return "on" if len(found) == len(VERBS) else "moved"


def is_on() -> bool:
    return state() == "on"


# ── the changes ───────────────────────────────────────────────────────────────
def enable(lang: str | None = None, by: str = "user") -> bool:
    ok_here, _why = available()
    if not ok_here:
        return False
    lang = _lang(lang)
    # written down first: no record, no change
    if not _write_record(on=True, keys=keys(), lang=lang, program=_program()[0]):
        return False
    icon, ok = _icon(), True
    for cls, verb, flag, arg in VERBS:
        p = _path(cls, verb)
        if _reg.exists(p) and not _ours(p):
            continue                                  # a key of the same name that is not ours: leave it
        try:
            _reg.set(p, MARK, "explorer_menu")
            _reg.set(p, "MUIVerb", LABEL[verb][lang])
            _reg.set(p, "Icon", icon)
            if cls in ("*", "Directory"):
                _reg.set(p, "MultiSelectModel", "Single")   # one item at a time
            _reg.set(p + "\\command", "", command(flag, arg))
        except OSError:
            ok = False
    if not ok:
        disable(by=by, quiet=True)
        return False
    if by in ("user", "welcome"):
        _write_record(user_off=False)
    _story("menu_on", by)
    _modern(True, lang)
    return True


def disable(by: str = "user", quiet: bool = False) -> bool:
    """Removes the keys on the record and the ones we would write, only where
    our mark is. Returns True when none of ours is left."""
    left = []
    for p in dict.fromkeys(list(record().get("keys") or []) + keys()):
        if not str(p).startswith(ROOT + "\\") or not _ours(p):
            continue
        try:
            _reg.delete(p)
        except OSError:
            pass
        if _reg.exists(p) and _ours(p):
            left.append(p)
    _write_record(on=bool(left), keys=left)
    if by in ("user", "welcome", "remove_all"):
        _write_record(user_off=True, announce=False)    # the person's choice: never on again by itself
    if not quiet:
        _story("menu_off", by)
    _modern(False)
    return not left


def remove_all(by: str = "remove_all") -> bool:
    """Settings > "Remove all PC Workman entries": before deleting the
    program, or simply to be sure. Same as switching off."""
    return disable(by=by)


# ── at start ──────────────────────────────────────────────────────────────────
def _built() -> bool:
    return bool(getattr(sys, "frozen", False))


def _exe_of(cmd: str) -> str:
    m = re.match(r'\s*"([^"]+)"', cmd or "")
    return m.group(1) if m else ""


def sweep_dead() -> int:
    """Keys of ours whose program file is gone (a deleted or moved ZIP):
    removed. Returns how many."""
    gone = 0
    for p in keys():
        if not _ours(p):
            continue
        exe = _exe_of(_reg.get(p + "\\command", "") or "")
        if exe and not os.path.isfile(exe):
            try:
                _reg.delete(p)
                gone += 1
            except OSError:
                pass
    if gone:
        _story("menu_off", "dead")
    return gone


def default_on(lang: str | None = None, built: bool | None = None) -> str:
    """Once, at the first start of 2.1.0 in the built program: switch it on.
    "enabled" | "already" | "user_off" | "unavailable" | "dev" | "failed"."""
    built = _built() if built is None else built
    r = record()
    if r.get("default_done"):
        return "already"
    if not built:
        return "dev"                                   # never from the sources
    if not available()[0]:
        return "unavailable"
    if r.get("user_off"):
        _write_record(default_done=True)
        return "user_off"
    if is_on():
        _write_record(default_done=True)
        return "already"
    done = enable(lang, by="default")
    _write_record(default_done=True, announce=done, default_at=time.time())
    return "enabled" if done else "failed"


def on_start(lang: str | None = None, built: bool | None = None) -> str:
    """Called once in the background at every start."""
    try:
        if record().get("on"):
            refresh_if_on(lang)                        # follows the program to its new folder
        else:
            sweep_dead()
        out = default_on(lang, built)
        if record().get("on"):
            _modern(True, _lang(lang), wait=True)       # trusted since the last start, or moved
        return out
    except Exception:
        return "failed"


def _modern(on: bool, lang: str | None = None, wait: bool = False) -> None:
    """The Windows 11 top menu follows the classic one (core/explorer_menu_modern.py).
    Off the caller's thread: it runs PowerShell. Nothing at all when it is not
    available (a run from the sources, the tests, Windows 10, the Store)."""
    try:
        from core import explorer_menu_modern as m
        if not m.available()[0]:
            return
    except Exception:
        return

    def work():
        try:
            if on:
                if m.trusted():
                    # registered for another folder (the ZIP moved) or not yet: (re)register
                    m.register(_lang(lang))
            elif m.registered():
                m.unregister()
        except Exception:
            pass
    if wait:
        work()
    else:
        import threading
        threading.Thread(target=work, daemon=True, name="explorer-menu-modern").start()


def announce() -> bool:
    return bool(record().get("announce")) and is_on()


def announced() -> None:
    _write_record(announce=False)


def refresh_if_on(lang: str | None = None) -> bool:
    """At start: the menu is on, but the program moved to another folder or
    the language changed. Writes it again; never switches it on by itself."""
    try:
        if not record().get("on"):
            return False
        lang = _lang(lang)
        st = state()
        if st == "on" and record().get("lang") == lang:
            return False
        if st == "off":
            _write_record(on=False, keys=[])          # someone removed it by hand: respect that
            return False
        return enable(lang, by="refresh")
    except Exception:
        return False


def _story(action: str, by: str) -> None:
    try:
        from core import activity_log
        activity_log.event("explorer_menu", "Explorer menu", action, why=by)
    except Exception:
        pass
