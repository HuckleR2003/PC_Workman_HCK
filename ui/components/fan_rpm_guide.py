"""ui/components/fan_rpm_guide.py - where fan speeds come from (2.0.0,
FAN Dashboard stage B, 2026-12-07).

Windows does not give fan speeds to programs. PC Workman reads them from
LibreHardwareMonitor's local web server (core/live_collector). This box,
under the fan tiles, says which of four states the PC is in and how to get
from there to real readings:

    measuring       -> one green line: source and number of fans
    server_no_fans  -> LHM answers without fans: run it as administrator
    app_no_server   -> LHM runs, web server off: Options > Remote Web Server
    absent          -> four steps to set it up

PC Workman only reads. It does not install LHM, start it or change any fan
speed (decision D7, 2026-12-07: read and guide in 2.0.0, no control).
The check runs on a worker thread; the UI polls its result with after().
"""
from __future__ import annotations

import threading
import tkinter as tk

from utils.fonts import UI as _UI

LHM_URL = "https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/releases"
RECHECK_MS = 20000

BG, CARD, LINE = "#0a0e27", "#131722", "#1e2535"
TEXT, MUTED, GREEN, AMBER, BLUE = "#e5e7eb", "#8593a8", "#10b981", "#f59e0b", "#3b82f6"


def _L(pl: str, en: str) -> str:
    try:
        from utils.i18n import get_lang
        return en if get_lang() == "en" else pl
    except Exception:
        return pl


def old_text(old: dict, lang: str = "") -> str:
    """One sentence about a sensor app that still loads WinRing0."""
    name = f"{old['app']} {old.get('version') or ''}".strip()
    pl = (f"{name} używa sterownika WinRing0, który ma znaną lukę bezpieczeństwa. Nowszy LibreHardwareMonitor już go nie ma.")
    en = (f"{name} uses the WinRing0 driver, which has a known security hole. A newer LibreHardwareMonitor no longer does.")
    return (en if lang == "en" else pl) if lang else _L(pl, en)


def update_steps(lang: str = "") -> list:
    t = (lambda pl, en: en if lang == "en" else pl) if lang else _L
    return [
        t("Zamknij stary program: w zasobniku przy zegarze, prawy przycisk, Exit.",
          "Close the old program: in the tray by the clock, right-click, Exit."),
        t("Pobierz najnowszy LibreHardwareMonitor z GitHuba (0.9.5 lub nowszy) i rozpakuj go do nowego folderu.",
          "Download the newest LibreHardwareMonitor from GitHub (0.9.5 or later) and unzip it into a new folder."),
        t("Uruchom go jako administrator. Nowy sterownik nazywa się PawnIO: jeśli program zapyta o jego instalację, zgódź się.",
          "Run it as administrator. The new driver is called PawnIO: if the program asks to install it, agree."),
        t("W menu Options włącz Remote Web Server, potem Run. Stary folder możesz usunąć.",
          "In the Options menu turn on Remote Web Server, then Run. You can delete the old folder."),
    ]


def headline(res: dict) -> tuple:
    """(text, color) for a diagnose() result."""
    st = (res or {}).get("state", "")
    if (res or {}).get("old"):
        return old_text(res["old"]), AMBER
    if st == "checking":
        return _L("Sprawdzam odczyt obrotów…", "Checking fan speed readings…"), MUTED
    if st == "measuring":
        n = res.get("fans", 0)
        src = res.get("source") or "LibreHardwareMonitor"
        return _L(f"Obroty mierzy {src}: {n} wentylator(y). PC Workman tylko czyta.",
                  f"Speeds measured by {src}: {n} fan(s). PC Workman only reads."), GREEN
    if st == "server_no_fans":
        return _L("LibreHardwareMonitor odpowiada, ale nie podaje żadnego wentylatora.",
                  "LibreHardwareMonitor answers, but lists no fan."), AMBER
    if st == "app_no_server":
        return _L("LibreHardwareMonitor działa, ale ma wyłączony serwer WWW.",
                  "LibreHardwareMonitor runs, but its web server is off."), AMBER
    return _L("Brak odczytu obrotów: Windows ich nie podaje. Odczyta je darmowy LibreHardwareMonitor.",
              "No fan speed readings: Windows does not provide them. The free LibreHardwareMonitor can."), MUTED


def steps(res: dict) -> list:
    """The steps that fit this state, as plain sentences."""
    st = (res or {}).get("state", "")
    if (res or {}).get("old"):
        return update_steps()
    if st == "measuring":
        return []
    if st == "server_no_fans":
        return [
            _L("Zamknij LibreHardwareMonitor i uruchom go ponownie jako administrator: bez tego nie widzi wentylatorów płyty.",
               "Close LibreHardwareMonitor and start it again as administrator: without it, it cannot see the board's fans."),
            _L("Jeśli dalej nic: ta płyta nie udostępnia obrotów (częste w laptopach i części gotowych komputerów).",
               "If still nothing: this board does not expose fan speeds (common in laptops and some prebuilt PCs)."),
        ]
    if st == "app_no_server":
        return [
            _L("W LibreHardwareMonitor: menu Options, Remote Web Server, Run (port 8085).",
               "In LibreHardwareMonitor: Options menu, Remote Web Server, Run (port 8085)."),
            _L("Najlepiej uruchomionym jako administrator: inaczej nie widzi wentylatorów płyty.",
               "Best started as administrator: otherwise it cannot see the board's fans."),
            _L("Kliknij „Sprawdź teraz”.", "Press \"Check now\"."),
        ]
    return [
        _L("Pobierz LibreHardwareMonitor (darmowy, open source) i rozpakuj go.",
           "Download LibreHardwareMonitor (free, open source) and unzip it."),
        _L("Uruchom LibreHardwareMonitor.exe jako administrator: bez tego nie widzi wentylatorów płyty.",
           "Run LibreHardwareMonitor.exe as administrator: without it, it cannot see the board's fans."),
        _L("W menu Options włącz Remote Web Server, potem Run (port 8085).",
           "In the Options menu turn on Remote Web Server, then Run (port 8085)."),
        _L("Kliknij „Sprawdź teraz”. Do odczytu czujników LHM ładuje własny sterownik; to Twoja decyzja.",
           "Press \"Check now\". LHM loads its own driver to read sensors; that is your call."),
    ]


def build_rpm_guide(parent, diagnose=None, open_url=None, large=False):
    """The box under the fan tiles. Returns its frame; frame.rpm_guide holds
    the actions (check, toggle, apply) for tests. large: a page of its own,
    the steps are open and in the size of the other pages."""
    if diagnose is None:
        from core.fan_sensors import diagnose
    if open_url is None:
        import webbrowser
        open_url = webbrowser.open

    box = tk.Frame(parent, bg=CARD, highlightbackground=LINE, highlightthickness=1)
    state = {"res": {"state": "checking"}, "pending": None, "open": bool(large),
             "busy": False, "after": None, "alive": True}

    head = tk.Frame(box, bg=CARD)
    size = 10 if large else 8
    head.pack(fill="x", padx=8, pady=(6, 4))
    dot = tk.Label(head, text="●", font=(_UI, 8), bg=CARD, fg=MUTED)
    dot.pack(side="left", anchor="n")
    # the link is packed before the text that may give way (ui/components/fit.py)
    more = tk.Label(head, text="", font=(_UI, 8, "bold"), bg=CARD, fg=BLUE, cursor="hand2")
    more.pack(side="right", anchor="n")
    title = tk.Label(head, text="", font=(_UI, size), bg=CARD, fg=TEXT,
                     justify="left", anchor="w", width=1)
    title.pack(side="left", fill="x", expand=True, padx=(5, 8))
    from ui.components.fit import wrap_to_width
    wrap_to_width(title, title, pad=2)       # its own width: the link beside it takes part of the row

    body = tk.Frame(box, bg=CARD)
    btns = tk.Frame(box, bg=CARD)

    def _button(text, color, cmd):
        b = tk.Label(btns, text=text, font=(_UI, 8, "bold"), bg="#1a2132", fg=color,
                     padx=8, pady=3, cursor="hand2")
        b.bind("<Button-1>", lambda e=None: cmd())
        return b

    def render():
        res = state["res"]
        text, color = headline(res)
        title.config(text=text)
        dot.config(fg=color)
        for w in body.winfo_children():
            w.destroy()
        for w in btns.winfo_children():
            w.destroy()
        items = steps(res)
        old = bool((res or {}).get("old"))
        more.config(text=(_L("Zwiń ‹", "Hide ‹") if state["open"] else
                          _L("Jak zaktualizować ›", "How to update ›") if old else _L("Jak włączyć ›", "How to ›"))
                    if items else "")
        body.pack_forget()
        btns.pack_forget()
        if not items or not state["open"]:
            return
        body.pack(fill="x", padx=(20, 8))
        for i, s in enumerate(items, 1):
            row = tk.Label(body, text=f"{i}. {s}", font=(_UI, size), bg=CARD, fg="#c3cede" if large else MUTED,
                           justify="left", anchor="w", wraplength=270)
            row.pack(fill="x", pady=(0, 6 if large else 2))
            if large:
                wrap_to_width(row, body, 4)
        btns.pack(fill="x", padx=(20, 8), pady=(4, 7))
        _button(_L("Sprawdź teraz", "Check now"), GREEN, check).pack(side="left")
        if old or res.get("state") == "absent":
            _button(_L("Pobierz LHM", "Get LHM"), BLUE, download).pack(side="left", padx=(6, 0))

    def download():
        open_url(LHM_URL)          # the user's click; the browser decides

    def apply(res):
        state["res"] = res or {"state": "absent"}
        render()

    def check(quiet=False):
        if state["busy"]:
            return
        state["busy"] = True
        if not quiet:
            title.config(text=headline({"state": "checking"})[0])

        def work():
            try:
                state["pending"] = diagnose()
            except Exception:
                state["pending"] = {"state": "absent"}

        threading.Thread(target=work, daemon=True, name="FanRpmCheck").start()
        _poll()

    def _poll():
        if not state["alive"]:
            return
        if state["pending"] is None:
            state["after"] = box.after(150, _poll)
            return
        res, state["pending"], state["busy"] = state["pending"], None, False
        apply(res)
        # keep looking: LHM may be started (or closed) at any moment
        state["after"] = box.after(RECHECK_MS, lambda: check(quiet=True))

    def toggle():
        state["open"] = not state["open"]
        render()

    def _gone(e=None):
        if e is not None and e.widget is not box:
            return
        state["alive"] = False
        try:
            if state["after"]:
                box.after_cancel(state["after"])
        except Exception:
            pass

    more.bind("<Button-1>", lambda e=None: toggle())
    title.bind("<Button-1>", lambda e=None: toggle())
    box.bind("<Destroy>", _gone)
    box.rpm_guide = {"check": check, "toggle": toggle, "apply": apply, "state": state,
                     "download": download,
                     "title": title, "body": body, "btns": btns, "more": more}
    render()
    state["after"] = box.after(400, check)
    return box
