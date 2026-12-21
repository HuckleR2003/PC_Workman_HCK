"""
core/kept_programs.py - programs the user keeps on purpose (2026-12-20)
=======================================================================
A game for the winter or a tool used twice a year is not used for months and
still stays. "Keep" next to it takes it off the advice everywhere: the list of
programs, the steps of a guide and hck_GPT. Only names are stored, in
settings/kept_programs.json; nothing on the PC changes.
"""
from __future__ import annotations

import os


def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "kept_programs.json")


def _key(name: str) -> str:
    return " ".join((name or "").lower().split())


def names() -> set:
    from utils.prefs_io import load_json
    d = load_json(_path(), {})
    d = d.get("names") if isinstance(d, dict) else None
    return {_key(n) for n in d if isinstance(n, str)} if isinstance(d, list) else set()


def is_kept(name: str, among: set | None = None) -> bool:
    return _key(name) in (names() if among is None else among)


def keep(name: str, on: bool = True) -> None:
    from utils.prefs_io import edit_json

    def _do(d):
        old = [n for n in d.get("names") or [] if isinstance(n, str) and _key(n) != _key(name)]
        d["names"] = old + [name] if on else old
    edit_json(_path(), _do)
