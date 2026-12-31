"""
core/contact_report.py - "Contact and bug report" (2.1.0, Marcin 23.12)
=======================================================================
The card in the program (ui/components/contact_card.py) only fills a form.
"Send" opens the browser on pcworkman.dev/feedback/ with the fields already
in the address, and the person presses Send there. The same way the game
Scaling Laws does it (its FeedbackLink.cs).

    CATEGORIES               (id, en, pl) - "general" first, the default
    details()                [line, ...]: version, Windows, CPU, GPU, last error;
                             slow (hardware, the error log), call it off the UI
    details_text(lines)      the lines as the one block that travels
    url_for(...)             -> (url, cut): every part escaped, under MAX_URL;
                             cut=True when the message did not fit whole
    open_form(url, browser)   the browser; nothing else goes online

The program itself sends nothing. System details are off by default and,
when on, the card shows exactly the text that goes: no user or computer
name, no folders (core/forum_report.scrub).
"""
from __future__ import annotations

import os
import re
from urllib.parse import quote

PAGE = "https://pcworkman.dev/feedback/"
PAGES = {"en": PAGE, "pl": PAGE + "index_pl.html"}
ISSUES = "https://github.com/HuckleR2003/PC_Workman_HCK/issues"
# ShellExecute and older browsers stop near 2083 characters
MAX_URL = 2000
LONGEST = {"name": 40, "subject": 120, "details": 600}

CATEGORIES = [
    ("general", "General", "Ogólne"),
    ("bug", "Bug", "Błąd"),
    ("idea", "Idea", "Pomysł"),
    ("question", "Question", "Pytanie"),
    ("hardware", "Hardware not detected", "Sprzęt niewykryty"),
    ("translation", "Translation", "Tłumaczenie"),
]
KINDS = tuple(c[0] for c in CATEGORIES)


def _scrub(s: str) -> str:
    try:
        from core.forum_report import scrub
        return scrub(s)
    except Exception:
        return re.sub(r"(?i)\b[a-z]:\\\S*", "[folder]", s)


def _version() -> str:
    try:
        from utils.app_version import APP_VERSION
        return APP_VERSION
    except Exception:
        return "?"


def _windows() -> str:
    try:
        from core.forum_report import _windows as w
        return w()
    except Exception:
        import platform
        return f"Windows {platform.version()}"


def _parts() -> tuple:
    """CPU and GPU model names, '' when not known."""
    try:
        from core.hardware_detector import get_hardware_detector
        hw = get_hardware_detector().ensure_data() or {}
    except Exception:
        hw = {}
    cpu = str((hw.get("cpu") or {}).get("name") or "").strip()
    gpu = str((hw.get("gpu") or {}).get("name") or "").strip()
    return cpu, gpu


_SPLIT = "\n" + "-" * 64 + "\n"
_FRAME = re.compile(r'File "([^"]+)", line (\d+)')


def last_error(path: str = None, now: float = None) -> str:
    """The newest real error in errors.log as one short line, '' if none.
    'EVENT:' lines are notes, not errors. Only the exception line and the
    file name with its line number: never a folder."""
    if path is None:
        try:
            from utils import crash_log
            path = crash_log._path()
        except Exception:
            return ""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - 200_000))
            text = f.read().decode("utf-8", "replace").replace("\r\n", "\n")   # written in text mode
    except OSError:
        return ""
    for block in reversed(text.split(_SPLIT)):
        head, _, body = block.partition("\n")
        m = re.match(r"\[(\d{4}-\d{2}-\d{2}) [\d:]+\] (.*)", head.strip())
        if not m or m.group(2).startswith("EVENT:"):
            continue
        lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
        if not lines:
            continue
        what = lines[-1][:160]
        frames = _FRAME.findall(body)
        where = f" ({os.path.basename(frames[-1][0])}:{frames[-1][1]})" if frames else ""
        return _scrub(f"{m.group(1)}: {what}{where}")
    return ""


def details() -> list:
    """What 'Attach system details' adds, line by line. English labels: the
    author reads them, whatever the language of the card."""
    cpu, gpu = _parts()
    err = last_error()
    out = [f"PC Workman {_version()}", f"Windows: {_windows()}"]
    if cpu:
        out.append(f"CPU: {cpu}")
    if gpu:
        out.append(f"GPU: {gpu}")
    out.append(f"Last error: {err}" if err else "Last error: none in the log")
    return [_scrub(x) for x in out]


def details_text(lines) -> str:
    return "\n".join(lines or [])[:LONGEST["details"]]


def _q(s) -> str:
    return quote(str(s), safe="")


def url_for(lang: str = "en", name: str = "", kind: str = "general", subject: str = "",
            message: str = "", details: str = "") -> tuple:
    """(url, cut). The message goes last and is shortened to fit MAX_URL
    (an encoded Polish letter takes six characters); cut says it was."""
    lang = "pl" if lang == "pl" else "en"
    kind = kind if kind in KINDS else "general"
    url = f"{PAGES[lang]}?v={_q(_version())}&kind={kind}"
    for key, val in (("name", name), ("subject", subject), ("details", details)):
        val = " ".join(str(val or "").split()) if key != "details" else str(val or "").strip()
        val = val[:LONGEST[key]]
        if val:
            url += f"&{key}={_q(val)}"
    msg = str(message or "").strip()
    if not msg:
        return url, False
    room = MAX_URL - len(url) - len("&message=") - len("&cut=1")
    if len(_q(msg)) <= room + len("&cut=1"):
        return url + "&message=" + _q(msg), False
    lo, hi = 0, len(msg)
    while lo < hi:                                    # the longest start that fits
        mid = (lo + hi + 1) // 2
        if len(_q(msg[:mid])) <= room:
            lo = mid
        else:
            hi = mid - 1
    return url + "&message=" + _q(msg[:lo]) + "&cut=1", True


def open_form(url: str, browser=None) -> bool:
    """The browser on our own page. Refuses any other address."""
    if not url.startswith(PAGE):
        return False
    try:
        if browser is None:
            import webbrowser
            browser = webbrowser.open
        browser(url)
        return True
    except Exception:
        return False

