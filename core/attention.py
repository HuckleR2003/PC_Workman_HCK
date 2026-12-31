"""
core/attention.py - which pages want something (2026-12-18)
===========================================================
The dots in the sidebar. They come from the same findings as the health score,
so a dot never says what the program cannot show.

    red     something to fix (severity 2). Stays until it is fixed or ignored.
    amber   worth a look, and there is something to do about it. Goes away once
            the page was opened and comes back only when it is gone and returns.

What cannot be changed today (the size of the memory, XMP the user knows about,
tips from the guides) gets no dot: a dot that never goes away teaches people not
to look at dots.

    dots(findings, seen) -> {nav id: (severity, text)}
    opened(nav_id, findings, seen) -> new seen
    keep(findings, seen) -> seen without what is gone
Plain data in, plain data out. No Tk and no files here.
"""
from __future__ import annotations

# finding -> the sidebar page that deals with it; everything else severe is My PC
PAGE = {"c_full": "cleanup", "gpu_driver": "first_setup", "old_sensor_driver": "first_setup",
        "startup_heavy": "optimization", "process_up": "process_center", "gpu_hot": "fan_control",
        "usage_up": "monitoring_alerts", "device_problem": "first_setup"}


def key(f: dict) -> str:
    d = f.get("data") or {}
    return f"{f.get('code')}:{d['name']}:{d.get('comp', '')}" if f.get("code") == "process_up" and d.get("name") else str(f.get("code"))


def _shown(findings, seen):
    for f in findings or []:
        sev = int(f.get("sev") or 0)
        if sev >= 2 or (sev == 1 and f.get("code") in PAGE and key(f) not in seen):
            yield PAGE.get(f.get("code"), "my_pc"), min(sev, 2), f


def dots(findings, seen=(), lang: str = "pl") -> dict:
    out = {}
    for page, sev, f in _shown(findings, set(seen or ())):
        out.setdefault(page, []).append((sev, f))
    return {page: (max(s for s, _ in fs), _text(page, [f for _, f in sorted(fs, key=lambda x: -x[0])], lang))
            for page, fs in out.items()}


def _text(page, fs, lang) -> str:
    from core.finding_info import info
    names = []
    for f in fs[:3]:
        try:
            names.append(info(f, lang)["title"])
        except Exception:
            continue
    text = "\n".join(names)
    if page == "my_pc":
        text += "\n" + ("Więcej: Mój PC → Wydajność" if lang == "pl" else "More: My PC → Performance")
    return text.strip()


def opened(page: str, findings, seen=()) -> list:
    """The page was opened: its amber dot has done its work."""
    new = [key(f) for p, sev, f in _shown(findings, set(seen or ())) if p == page and sev < 2]
    return list(dict.fromkeys([*(seen or ()), *new]))


def keep(findings, seen=()) -> list:
    now = {key(f) for f in findings or []}
    return [k for k in (seen or ()) if k in now]
