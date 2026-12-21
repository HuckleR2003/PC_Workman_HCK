"""core.standing_issues - what is under pressure on this PC all the time
(2026-12-05).

Marcin's PC: RAM above 75% for 75% of the minutes over 5 days, every day up
to 99-100%. hck_GPT kept saying "RAM at 90%" (25 times in 6 days) as if each
were news. A load that is the PC's everyday state is not an alert: it is a
standing item to improve, said the same way everywhere (hck_GPT's answers,
Monitoring & Learning, the weekly note) and quiet otherwise.

    ram_standing(press, total_gb) -> {"key": "ram", "share75": 0.75,
                                      "share90": 0.06, "days": 2.2, "gb": 16}
                                     or None
    standing_issues() -> [issue, ...]           (cached 30 min, reads the DB)
    line(issue, lang) -> one sentence with the place where it is improved

ram_standing() is pure, so the rule is tested without the PC.
"""
from __future__ import annotations

import time

# a day of recorded minutes before anything is called "standing"
MIN_MINUTES = 24 * 60
# above 75% for at least half of the recorded time
SHARE_75 = 0.50

_cache = {"ts": 0.0, "val": None}


def ram_standing(press: dict, total_gb: float | None = None):
    """press is history.share_above("ram", ...) over the last 7 days."""
    press = press or {}
    minutes = int(press.get("minutes", 0) or 0)
    share = press.get("share") or {}
    s75 = float(share.get(75.0, 0) or 0)
    s90 = float(share.get(90.0, 0) or 0)
    if minutes < MIN_MINUTES or s75 < SHARE_75:
        return None
    out = {"key": "ram", "share75": round(s75, 3), "share90": round(s90, 3),
           "days": round(minutes / 1440, 1)}
    if total_gb:
        out["gb"] = int(round(total_gb))
    return out


def standing_issues(max_age: float = 1800.0) -> list:
    """The standing items of this PC now. Reads the minute history (fast,
    one query); cached so every answer and page can ask."""
    if _cache["val"] is not None and time.time() - _cache["ts"] < max_age:
        return _cache["val"]
    out = []
    try:
        from hck_stats_engine import history
        now = time.time()
        press = history.share_above("ram", now - 7 * 86400, now, (75.0, 90.0))
        try:
            import psutil
            gb = psutil.virtual_memory().total / 1024 ** 3
        except Exception:
            gb = None
        ram = ram_standing(press, gb)
        if ram:
            out.append(ram)
    except Exception:
        out = []
    _cache["ts"], _cache["val"] = time.time(), out
    return out


def ram_issue():
    return next((i for i in standing_issues() if i["key"] == "ram"), None)


def line(issue: dict, lang: str = "pl", link: bool = True) -> str:
    """One sentence, the same wording in the chat and on the pages."""
    if not issue or issue.get("key") != "ram":
        return ""
    p75 = round(issue["share75"] * 100)
    gb = issue.get("gb")
    if lang == "pl":
        s = (f"Stały element do poprawy: RAM jest powyżej 75% przez {p75}% czasu "
             f"(ostatnie 7 dni" + (f", masz {gb} GB" if gb else "") + "). To codzienność "
             "tego komputera, nie chwilowy skok. Najwięcej da więcej pamięci")
        return s + (": [-> Upgrade Readiness]" if link else ".")
    s = (f"Standing item to improve: RAM is above 75% for {p75}% of the time "
         f"(last 7 days" + (f", you have {gb} GB" if gb else "") + "). That is this PC's "
         "everyday state, not a passing spike. More memory helps most")
    return s + (": [-> Upgrade Readiness]" if link else ".")


def reset_cache() -> None:
    _cache["ts"], _cache["val"] = 0.0, None
