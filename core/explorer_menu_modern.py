"""core.explorer_menu_modern - PC Workman in the top Windows 11 menu (2.1.0).

The classic entries (core/explorer_menu.py) sit under "Show more options".
The top menu takes only a signed COM handler from a program with a package
identity. resources/menu/ holds both (built by native/explorer_command):

    PCWorkmanMenu.dll    the handler: Ask hck_GPT, Delete for sure
    PCWorkmanMenu.msix   a "sparse" package: identity for the program in its
                         own folder (the external location), signed
    PCWorkmanTest.cer    the test certificate it is signed with

Windows installs a package only when its certificate is trusted. With the
test certificate that takes one administrator command, given to the person,
never run for them:
    certutil -addstore TrustedPeople "<folder>\\PCWorkmanTest.cer"
Until then nothing here does anything and the classic menu works as before.

    available()    (True, "") or (False, "not_win11" | "store" | "no_files" | "not_frozen")
    trusted()      the certificate is in the machine's TrustedPeople (read only)
    registered()   the package is installed for this user (read only)
    register(lang) labels file, then Add-AppxPackage -ExternalLocation
    unregister()   Remove-AppxPackage
    admin_command()  the one line to show the person

Per user, no administrator for register/unregister. It follows the classic
menu: switched on with it, off with it, and "Remove all PC Workman entries"
removes it too. Writes only pcw_menu.txt next to the DLL.
"""
from __future__ import annotations

import os
import subprocess
import sys

NAME = "HCKLabs.PCWorkman.Menu"
FILES = ("PCWorkmanMenu.dll", "PCWorkmanMenu.msix", "PCWorkmanTest.cer")
LABEL = {"ask": {"pl": "Zapytaj hck_GPT", "en": "Ask hck_GPT"},
         "delete": {"pl": "Usuń na pewno (PC Workman)", "en": "Delete for sure (PC Workman)"}}


def folder() -> str:
    from utils.paths import BUNDLE_DIR
    return os.path.join(BUNDLE_DIR, "resources", "menu")


def _ps(script: str, timeout: float = 60.0) -> tuple:
    """(returncode, stdout). Hidden window; never raises."""
    try:
        from utils.win_tools import win_tool
        ps = win_tool("powershell")
    except Exception:
        ps = "powershell"
    try:
        r = subprocess.run([ps, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
                           capture_output=True, text=True, timeout=timeout,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.returncode, (r.stdout or "").strip()
    except Exception as e:
        return -1, str(e)


def _q(s: str) -> str:
    # win_tools.ps_quote (26.12): PowerShell also ends a string at ’ and ‘, so a
    # folder like "Marcin’s files" broke the command
    from utils.win_tools import ps_quote
    return ps_quote(str(s))


def available() -> tuple:
    if sys.platform != "win32":
        return False, "not_win11"
    try:
        if sys.getwindowsversion().build < 22000:
            return False, "not_win11"
    except Exception:
        return False, "not_win11"
    try:
        from core.explorer_menu import available as classic
        ok, why = classic()
        if not ok and why == "store":
            return False, "store"
    except Exception:
        pass
    if not getattr(sys, "frozen", False):
        return False, "not_frozen"          # the package points at the built program's folder
    if not all(os.path.isfile(os.path.join(folder(), f)) for f in FILES):
        return False, "no_files"
    return True, ""


def thumbprint() -> str:
    """SHA1 of the bundled certificate, as Windows shows it."""
    import hashlib
    try:
        with open(os.path.join(folder(), "PCWorkmanTest.cer"), "rb") as f:
            return hashlib.sha1(f.read()).hexdigest().upper()
    except Exception:
        return ""


def trusted() -> bool:
    tp = thumbprint()
    if not tp:
        return False
    rc, out = _ps(f"if (Test-Path {_q('Cert:/LocalMachine/TrustedPeople/' + tp)}) {{ 'yes' }} else {{ 'no' }}", 30)
    return rc == 0 and out.endswith("yes")


def registered() -> bool:
    rc, out = _ps(f"if (Get-AppxPackage -Name {_q(NAME)}) {{ 'yes' }} else {{ 'no' }}", 30)
    return rc == 0 and out.endswith("yes")


def admin_command() -> str:
    return f'certutil -addstore TrustedPeople "{os.path.join(folder(), "PCWorkmanTest.cer")}"'


def write_labels(lang: str, exe: str | None = None) -> bool:
    lang = "pl" if lang == "pl" else "en"
    exe = exe or sys.executable
    text = (f"exe={exe}\r\nask={LABEL['ask'][lang]}\r\ndelete={LABEL['delete'][lang]}\r\n")
    try:
        with open(os.path.join(folder(), "pcw_menu.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(text)
        return True
    except Exception:
        return False


def register(lang: str = "en") -> str:
    """"on" | "untrusted" | "unavailable:<why>" | "failed"."""
    ok, why = available()
    if not ok:
        return "unavailable:" + why
    if not trusted():
        return "untrusted"
    if not write_labels(lang):
        return "failed"
    ext = os.path.dirname(sys.executable)
    msix = os.path.join(folder(), "PCWorkmanMenu.msix")
    rc, out = _ps(f"Add-AppxPackage -Path {_q(msix)} -ExternalLocation {_q(ext)} -ForceUpdateFromAnyVersion; 'ok'", 120)
    good = rc == 0 and out.endswith("ok") and registered()
    _story("modern_on" if good else "modern_failed")
    return "on" if good else "failed"


def unregister() -> bool:
    rc, out = _ps(f"Get-AppxPackage -Name {_q(NAME)} | Remove-AppxPackage; 'ok'", 120)
    gone = not registered()
    if gone:
        _story("modern_off")
    return gone


def _story(action: str) -> None:
    try:
        from core import activity_log
        activity_log.event("explorer_menu", "Explorer menu (Windows 11 top)", action, why="user")
    except Exception:
        pass
