"""core.review_ask - asking for a review, quietly (2026-12-13).

A small program lives from reviews and nobody likes being asked for one. So:
never a window, never a notification, never over a task. One line, only in a
place where something just went well (a cleanup that gave back space, a good
health report, a "thank you" in the chat), and only when all of this is true:

    the program has been used for a week or more
    the last line like this was a month ago or more, and there were at most two
    the person did not click it or say "do not ask again"

The row in Settings > About is always there for who looks for it. Nothing is
sent anywhere: a click opens the page where reviews are written.
"""
from __future__ import annotations

import os
import time

WEEK = 7 * 86400
MONTH = 30 * 86400
MOST = 3
STORE_ID = "9PGW6WS2N50V"
SOURCEFORGE = "https://sourceforge.net/projects/pc-workman-hck/reviews/"

TEXT = {
    "pl": {"ask": "PC Workman się przydał? Krótka opinia bardzo pomaga mu rosnąć.",
           "go": "Zostaw opinię", "no": "Nie pytaj więcej"},
    "en": {"ask": "Was PC Workman useful? A short review helps it grow a lot.",
           "go": "Leave a review", "no": "Do not ask again"},
}


def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "app_settings.json")


def _state() -> dict:
    try:
        from utils.prefs_io import load_json
        s = (load_json(_path()) or {}).get("review_ask")
        return dict(s) if isinstance(s, dict) else {}
    except Exception:
        return {"done": True}                 # cannot remember an answer: do not ask


def _save(**kw) -> None:
    from utils.prefs_io import update_json
    update_json(_path(), {}, review_ask={**_state(), **kw})


def first_day() -> float | None:
    """When this PC's history began."""
    try:
        from hck_stats_engine.db_manager import db_manager
        con = db_manager.get_connection()
        got = [con.execute(f"SELECT MIN({c}) FROM {t}").fetchone()[0]
               for t, c in (("daily_stats", "timestamp"), ("hourly_stats", "timestamp"))]
        return min((g for g in got if g), default=None)
    except Exception:
        return None


def may_ask(now: float | None = None, state: dict | None = None, first: float | None = None) -> bool:
    now = time.time() if now is None else now
    s = _state() if state is None else state
    if s.get("done") or int(s.get("times", 0)) >= MOST or now - float(s.get("last", 0)) < MONTH:
        return False
    first = first_day() if first is None else first
    return bool(first) and now - first >= WEEK


def asked() -> None:
    _save(last=time.time(), times=int(_state().get("times", 0)) + 1)


def stop() -> None:
    _save(done=True)


def target() -> str:
    """Where this copy came from is where a review belongs."""
    from utils.install_kind import is_store
    return f"ms-windows-store://review/?ProductId={STORE_ID}" if is_store() else SOURCEFORGE


def open_page() -> None:
    stop()
    url = target()
    try:
        if url.startswith("ms-"):
            os.startfile(url)
            return
    except OSError:
        url = f"https://apps.microsoft.com/detail/{STORE_ID}"
    import webbrowser
    webbrowser.open(url)


def chat_line(lang: str) -> str:
    """One more line after "you are welcome", or ""."""
    if not may_ask():
        return ""
    asked()
    t = TEXT["pl" if lang == "pl" else "en"]
    from hck_gpt.actions import button
    return "  " + t["ask"] + "\n  " + button("review", "go", t["go"]) + "   " + button("review", "no", t["no"])
