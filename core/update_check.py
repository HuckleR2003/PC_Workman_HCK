"""
Is there a newer PC Workman?  (2.0.0, Marcin 08.12)
====================================================
Before 2.0.0 the app never asked: "Check for updates" only showed the
installed number and two links. Now it can ask GitHub for the newest release,
but only when the user clicks "Check online" (hck_GPT, HCK Labs, Settings).

What leaves the computer: one HTTPS GET to api.github.com for the public
"latest release" of HuckleR2003/PC_Workman_HCK. No install id, no system data.
It still respects the master Network Access switch (core/network.py): when that
is off, nothing is sent and the answer says so.

The user's yes is remembered in settings/update_check.json ("consent"), with
the last answer, so hck_GPT can repeat it without going online again.
Nothing here runs on its own or on a timer.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time

REPO = "HuckleR2003/PC_Workman_HCK"
API_URL = f"https://api.github.com/repos/{REPO}/releases/latest"
RELEASES_URL = f"https://github.com/{REPO}/releases"
HOST_SHOWN = "api.github.com"
TIMEOUT_S = 8.0
# hck_GPT link names ("[-> Check online]"), registered by the main window
CHAT_LINKS = ("Check online", "Sprawdź online")

_lock = threading.Lock()


def _path() -> str:
    try:
        from utils.paths import APP_DIR
        base = APP_DIR
    except Exception:
        base = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))
    return os.path.join(base, "settings", "update_check.json")


def _load() -> dict:
    try:
        from utils.prefs_io import load_json
        d = load_json(_path(), {})
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _update(**changes) -> None:
    try:
        from utils.prefs_io import update_json
        update_json(_path(), {}, **changes)
    except Exception:
        pass


# ── consent ──────────────────────────────────────────────────────────────────

def consent_given() -> bool:
    return bool(_load().get("consent", False))


def set_consent(value: bool) -> None:
    _update(consent=bool(value))


# ── versions ─────────────────────────────────────────────────────────────────

def parse_version(v) -> tuple:
    """'v2.0.1' / '2.0.1-beta' / 'PC Workman 2.0' -> (2, 0, 1) / (2, 0). () if none."""
    m = re.search(r"(\d+(?:\.\d+){0,3})", str(v or ""))
    if not m:
        return ()
    parts = [int(x) for x in m.group(1).split(".")]
    while len(parts) > 1 and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


def compare(installed: str, latest: str) -> str:
    """'newer' (an update is out), 'same', 'ahead' (this build is newer than
    the newest release, a test build) or 'unknown'."""
    a, b = parse_version(installed), parse_version(latest)
    if not a or not b:
        return "unknown"
    if b > a:
        return "newer"
    if b == a:
        return "same"
    return "ahead"


def installed_version() -> str:
    try:
        from utils.app_version import APP_VERSION
        return APP_VERSION
    except Exception:
        return "?"


# ── the check ────────────────────────────────────────────────────────────────

def _fetch_latest(timeout: float = TIMEOUT_S) -> dict:
    """GitHub's latest release. Raises on failure (the caller wraps it)."""
    from core.network import get_json
    data = get_json(API_URL, timeout=timeout,
                    headers={"Accept": "application/vnd.github+json"})
    if data is None:
        raise RuntimeError("network_off")
    if not isinstance(data, dict) or not data.get("tag_name"):
        raise RuntimeError("bad_answer")
    return {
        "latest": str(data.get("tag_name", "")).lstrip("vV"),
        "name": str(data.get("name") or ""),
        "url": str(data.get("html_url") or RELEASES_URL),
        "published": str(data.get("published_at") or "")[:10],
        "body": str(data.get("body") or "")[:20000],
    }


def safe_url(url) -> str:
    """Only this project's own pages are opened from an answer."""
    u = str(url or "")
    return u if u.startswith(f"https://github.com/{REPO}/") else RELEASES_URL


def notes(body: str, most: int = 5) -> list:
    """The first points of the release notes as plain sentences."""
    out = []
    for line in (body or "").splitlines():
        m = re.match(r"\s*[-*+]\s+(.+)", line)
        if not m:
            continue
        s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", m.group(1))        # links: their words
        s = re.sub(r"<[^>]*>|[*_`~]{1,3}", "", s).strip()
        if len(s) < 4 or s.lower().startswith(("full changelog", "tests:")):
            continue
        if len(s) > 150:
            cut = s[:150]
            dot = max(cut.rfind(". "), cut.rfind(": "))
            s = cut[:dot + 1] if dot > 50 else cut.rsplit(" ", 1)[0].rstrip(",;:") + "…"
        out.append(s)
        if len(out) >= most:
            break
    return out


def check_now(timeout: float = TIMEOUT_S, fetch=None) -> dict:
    """Ask GitHub now. Blocking: call it off the UI thread (check_async).
    Returns {"status": newer|same|ahead|unknown|network_off|error, "installed",
    "latest", "url", "published", "checked_at"}. Never raises."""
    installed = installed_version()
    out = {"installed": installed, "latest": "", "url": RELEASES_URL,
           "published": "", "checked_at": time.strftime("%Y-%m-%d %H:%M")}
    try:
        from core.network import network_allowed
        if not network_allowed():
            out["status"] = "network_off"
            return out
    except Exception:                       # cannot read the switch: treat it as off
        out["status"] = "network_off"
        return out
    try:
        info = (fetch or _fetch_latest)(timeout)
        out.update(info)
        out["status"] = compare(installed, info.get("latest", ""))
    except Exception as e:
        out["status"] = "network_off" if str(e) == "network_off" else "error"
        out["error"] = str(e)[:160]
    if out["status"] not in ("network_off", "error"):
        with _lock:
            _update(last=out)
    return out


def check_async(on_done, fetch=None) -> threading.Thread:
    """check_now() on a worker thread; on_done(result) is called on THAT
    thread, so a Tk caller must hand it over (a mailbox polled with after)."""
    def _run():
        res = check_now(fetch=fetch)
        try:
            on_done(res)
        except Exception:
            pass
    t = threading.Thread(target=_run, name="update_check", daemon=True)
    t.start()
    return t


def last_result(max_age_h: float = 24 * 7) -> dict | None:
    """The last successful answer, if not older than max_age_h, with the
    status recomputed against the version installed now (after an update the
    old 'newer' must not stay)."""
    last = _load().get("last")
    if not isinstance(last, dict) or not last.get("latest"):
        return None
    try:
        t = time.mktime(time.strptime(last.get("checked_at", ""), "%Y-%m-%d %H:%M"))
        if (time.time() - t) / 3600.0 > max_age_h:
            return None
    except Exception:
        return None
    res = dict(last)
    res["installed"] = installed_version()
    res["status"] = compare(res["installed"], res["latest"])
    return res


def describe(res: dict, lang: str = "pl") -> str:
    """One sentence for the dialog and hck_GPT."""
    pl = lang != "en"
    st = (res or {}).get("status")
    inst, latest = res.get("installed", "?"), res.get("latest", "")
    if st == "newer":
        return (f"Jest nowa wersja: {latest} (masz {inst})." if pl else
                f"A new version is out: {latest} (you have {inst}).")
    if st == "same":
        return (f"Masz najnowszą wersję: {inst}." if pl else
                f"You have the newest version: {inst}.")
    if st == "ahead":
        return (f"Masz {inst}, nowszą niż ostatnie wydanie na GitHubie ({latest}): to wersja testowa." if pl else
                f"You have {inst}, newer than the last GitHub release ({latest}): a test build.")
    if st == "network_off":
        return ("Dostęp do sieci jest wyłączony w Ustawieniach, więc nic nie wysłałem." if pl else
                "Network access is off in Settings, so nothing was sent.")
    if st == "unknown":
        return ("GitHub odpowiedział, ale nie umiem odczytać numeru wersji." if pl else
                "GitHub answered, but I cannot read the version number.")
    return ("Nie udało się połączyć z GitHubem. Sprawdź internet i spróbuj jeszcze raz." if pl else
            "Could not reach GitHub. Check the internet connection and try again.")
