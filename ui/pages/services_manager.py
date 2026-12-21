from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR, HEAVY as _FONT_HEAVY, LIGHT as _FONT_LIGHT  # noqa: F401
import tkinter as tk
from tkinter import messagebox
import threading, subprocess, os, json, ctypes
from utils.win_tools import win_tool

# Single source of truth for mode -> service stop-lists (synced with Features).
try:
    from core.turbo_manager import turbo_services, RECOMMENDED
    _HAS_TURBO = True
except Exception:
    turbo_services, RECOMMENDED = None, []
    _HAS_TURBO = False

# Shared "operator" drawer - the single confirm/queue mechanism (also used by
# Startup Manager). One component, no duplicated drawers.
from ui.components.operator_drawer import OperatorDrawer
from ui.components.fit import (wrap_to_width as _wrap_to_width,
                               show_only_if_fits as _show_only_if_fits)

try:
    from utils.i18n import t as _t
except Exception:
    def _t(key, default=None, **kw):
        return default if default is not None else key

# Quick-setup tiles come from core.turbo_manager.RECOMMENDED. Their "label" is
# also the key the answers are saved under, so it stays as it is; only what is
# drawn goes through t().
_REC_SLUG = {"Bluetooth": "bluetooth", "Drukowanie": "printing", "Xbox": "xbox",
             "Telemetria": "telemetry", "Fax": "fax", "Pulpit zdalny": "remote"}


def _rec_title(label: str) -> str:
    slug = _REC_SLUG.get(label)
    return _t("services_manager.rec_" + slug, label) if slug else label


def _rec_question(item: dict) -> str:
    """The tile's question in the interface language (it was always Polish)."""
    try:
        from utils.i18n import get_lang
        polish = get_lang() == "pl"
    except Exception:
        polish = False
    first, second = ("q_pl", "q_en") if polish else ("q_en", "q_pl")
    return item.get(first) or item.get(second) or ""

# User-facing modes shown as per-service chips (match the Features mode buttons).
_MODES = [
    ("gaming",  "G", "#c62828"),
    ("economy", "E", "#10b981"),
    ("manager", "M", "#cbd5e1"),
]

try:
    from utils.fonts import UI as _UIF, MONO as _MONOF
except Exception:
    _UIF, _MONOF = _FONT_UI, "Consolas"
_HDR  = _FONT_HDR
_F    = _UIF
_M    = _MONOF
_BODY = _UIF
_MONO = _MONOF

BG      = "#090c12"
SURFACE = "#0d1117"
HOVER   = "#101620"
BORDER  = "#14202e"
SEP     = "#141d28"
TEXT    = "#cdd8e8"
SUB     = "#8693a6"   # readable secondary (was #66788f)
MUTED   = "#93a1b5"   # readable muted (was #344256 - barely visible on dark)
ACCENT  = "#7c3aed"
AMBER   = "#d97706"
GREEN   = "#16a34a"
RED     = "#dc2626"
VIOLET  = "#7c3aed"
LOCK    = "#991b1b"
TURBO_BG = "#0d1020"
TURBO_BD = "#1e2a4a"

_CAT_META = {
    "essential":   {"label": "ESSENTIAL",   "color": "#dc2626", "bg": "#1a0808",
                    "icon": "⛒",  "desc": "System-critical - cannot be stopped"},
    "recommended": {"label": "RECOMMENDED", "color": "#16a34a", "bg": "#071610",
                    "icon": "✓",  "desc": "Useful services - leave running"},
    "optional":    {"label": "OPTIONAL",    "color": "#d97706", "bg": "#161006",
                    "icon": "◈",  "desc": "Context-dependent - review before stopping"},
    "unnecessary": {"label": "UNNEEDED",    "color": "#7c3aed", "bg": "#120d1c",
                    "icon": "✕",  "desc": "Safe to disable on most systems"},
}
_CAT_ORDER = ["essential", "recommended", "optional", "unnecessary"]


def _L(pl: str, en: str) -> str:
    """Polish or English by the interface language (2026-12-06, audit 2.0 K10)."""
    try:
        from utils.i18n import get_lang
        return en if get_lang() == "en" else pl
    except Exception:
        return en




_CATALOGUE: list[tuple[str, str, str, str]] = [
    ("wuauserv",        "Windows Update",                  "essential",   "Keeps Windows patched and secure"),
    ("Windefend",       "Windows Defender Antivirus",      "essential",   "Real-time malware protection"),
    ("MpsSvc",          "Windows Firewall",                "essential",   "Network packet filtering"),
    ("EventLog",        "Windows Event Log",               "essential",   "System event recording for diagnostics"),
    ("RpcSs",           "Remote Procedure Call (RPC)",     "essential",   "Core IPC mechanism - many apps depend on it"),
    ("CryptSvc",        "Cryptographic Services",          "essential",   "Certificate and code signature validation"),
    ("DcomLaunch",      "DCOM Server Process Launcher",    "essential",   "COM object activation - core Windows"),
    ("LanmanServer",    "Server (SMB)",                    "essential",   "File and printer sharing over network"),
    ("LanmanWorkstation","Workstation (SMB client)",       "essential",   "Connects to network shares"),
    ("Netlogon",        "Net Logon",                       "essential",   "Domain authentication service"),
    ("AudioSrv",        "Windows Audio",                   "recommended", "Core sound subsystem"),
    ("AudioEndpointBuilder","Windows Audio Endpoint",      "recommended", "Audio device management"),
    ("BFE",             "Base Filtering Engine",           "recommended", "Firewall policy base layer"),
    ("BITS",            "Background Intelligent Transfer", "recommended", "Windows Update download manager"),
    ("DPS",             "Diagnostic Policy Service",       "recommended", "Problem detection and reporting"),
    ("Schedule",        "Task Scheduler",                  "recommended", "Runs scheduled tasks and maintenance"),
    ("Themes",          "Themes",                          "recommended", "Windows visual theme engine"),
    ("WSearch",         "Windows Search",                  "recommended", "File indexing for fast search"),
    ("SysMain",         "SysMain / Superfetch",            "recommended", "Memory prefetch - improves app launch times"),
    ("WerSvc",          "Windows Error Reporting",         "optional",    "Uploads crash data to Microsoft"),
    ("RemoteRegistry",  "Remote Registry",                 "optional",    "Remote registry access - disable if unused"),
    ("TrkWks",          "Distributed Link Tracking",       "optional",    "Maintains file shortcut links - rarely critical"),
    ("SSDPSRV",         "SSDP Discovery",                  "optional",    "UPnP device discovery on local network"),
    ("upnphost",        "UPnP Device Host",                "optional",    "Hosts UPnP services - disable if no smart devices"),
    ("lmhosts",         "TCP/IP NetBIOS Helper",           "optional",    "Legacy NetBIOS resolution - rarely needed today"),
    ("MapsBroker",      "Downloaded Maps Manager",         "optional",    "Offline maps cache - disable if not used"),
    ("RetailDemo",      "Retail Demo Service",             "optional",    "Store demo mode - safe to disable"),
    ("WbioSrvc",        "Windows Biometric Service",       "optional",    "Fingerprint and face unlock support"),
    ("TabletInputService","Touch Keyboard & Handwriting",  "optional",    "Tablet input - disable on desktop PCs"),
    ("DiagTrack",       "Connected User Experiences / Telemetry", "unnecessary", "Sends Windows usage data to Microsoft"),
    ("dmwappushservice","Device Management WAP Push",      "unnecessary", "Telemetry relay - can be disabled"),
    ("XblGameSave",     "Xbox Game Save",                  "unnecessary", "Xbox cloud save sync - disable if no Xbox"),
    ("XblAuthManager",  "Xbox Live Auth Manager",          "unnecessary", "Xbox Live authentication"),
    ("XboxNetApiSvc",   "Xbox Live Networking",            "unnecessary", "Xbox Live network service"),
    ("WMPNetworkSvc",   "Windows Media Player Sharing",    "unnecessary", "Shares WMP library over network"),
    ("Fax",             "Fax",                             "unnecessary", "Fax machine support - disable if no fax"),
    ("TermService",     "Remote Desktop Services",         "unnecessary", "RDP server - disable if not used remotely"),
    ("SessionEnv",      "Remote Desktop Configuration",    "unnecessary", "RDP session configuration"),
    ("UmRdpService",    "Remote Desktop Device Redirector","unnecessary", "RDP device redirection"),
    ("PrintNotify",     "Printer Extensions",              "unnecessary", "Printer popup notifications"),
    ("spooler",         "Print Spooler",                   "unnecessary", "Printing - disable if no printer connected"),
    ("SharedAccess",    "Internet Connection Sharing",     "unnecessary", "ICS hotspot - disable if not sharing internet"),
    ("iphlpsvc",        "IP Helper",                       "unnecessary", "IPv6 transition tunnels - rarely needed"),
]

try:
    from utils.paths import APP_DIR as _APP_DIR
except Exception:
    import sys as _sys
    _APP_DIR = os.path.dirname(_sys.executable) if getattr(_sys, "frozen", False) \
               else os.path.normpath(os.path.join(os.path.dirname(__file__), "..", ".."))

_SVC_LOG     = os.path.join(_APP_DIR, "data", "logs", "service_changes.log")


from utils.admin import is_admin as _is_admin  # single source of truth
from core.protected_services import allowed as _svc_allowed, is_protected_service

def _sc_run(args: list[str]) -> tuple[bool, str]:
    if not _svc_allowed(args):
        return False, _L("usługa chroniona, PC Workman jej nie zatrzymuje",
                         "protected service, PC Workman does not stop it")
    last = {}

    def _run():
        last["r"] = subprocess.run([win_tool("sc")] + args, capture_output=True, text=True,
                                   errors="replace",
                                   creationflags=subprocess.CREATE_NO_WINDOW, timeout=10)
        return last["r"].returncode
    try:
        if args and args[0] == "start":
            from core import service_control
            return service_control.start(args[1], _run) in (0, service_control.ALREADY_RUNNING), last["r"].stdout.strip()
        return _run() == 0, last["r"].stdout.strip()
    except Exception as e: return False, str(e)


def _get_start_type(name: str) -> str:
    """Return start type for a single service via 'sc qc': auto/manual/disabled/unknown."""
    try:
        r = subprocess.run([win_tool("sc"), "qc", name],
                           capture_output=True, text=True, errors="replace",
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=8)
        for line in r.stdout.splitlines():
            s = line.strip().upper()
            if "START_TYPE" in s or "START TYPE" in s:
                if "DISABLED" in s:   return "disabled"
                if "AUTO"     in s:   return "auto"
                if "DEMAND"   in s:   return "manual"
                if "BOOT"     in s or "SYSTEM" in s: return "auto"
    except Exception:
        pass
    return "unknown"


def _get_statuses_batch(names: list[str]) -> dict[str, str]:
    """Returns dict: service_name_lower -> 'running'|'stopped'|'paused'|'disabled'|'unknown'"""
    try:
        r = subprocess.run([win_tool("sc"), "query", "type=", "all", "state=", "all"],
                           capture_output=True, text=True, errors="replace",
                           creationflags=subprocess.CREATE_NO_WINDOW, timeout=20)
        lines = r.stdout.splitlines()
    except Exception: return {n: "unknown" for n in names}
    statuses: dict[str, str] = {}
    current = None
    for line in lines:
        s = line.strip()
        if s.startswith("SERVICE_NAME:"):
            current = s.split(":", 1)[1].strip().lower()
        elif s.startswith("STATE") and current is not None:
            up = s.upper()
            if "RUNNING" in up:   statuses[current] = "running"
            elif "STOPPED" in up: statuses[current] = "stopped"
            elif "PAUSED"  in up: statuses[current] = "paused"
            else:                 statuses[current] = "unknown"
    # For services not seen in query (may be disabled at system level), check sc qc
    result = {}
    for n in names:
        st = statuses.get(n.lower(), None)
        if st is None:
            # Service not returned by sc query - likely disabled at StartType level
            st = _get_start_type(n)
        result[n] = st
    return result


_SVC_PREFS_PATH = os.path.join(_APP_DIR, "data", "cache", "service_prefs.json")


def _load_svc_prefs() -> dict:
    from utils.prefs_io import load_json
    data = load_json(_SVC_PREFS_PATH, {})
    return data if isinstance(data, dict) else {}


def _save_svc_prefs(data: dict):
    from utils.prefs_io import save_json
    save_json(_SVC_PREFS_PATH, data)


_QUICK_PATH = os.path.join(_APP_DIR, "settings", "quick_setup.json")


def _load_quick() -> dict:
    """Saved Quick-setup answers: {recommendation_label: 'yes'|'no'}."""
    from utils.prefs_io import load_json
    data = load_json(_QUICK_PATH, {})
    return data if isinstance(data, dict) else {}


def _save_quick(data: dict):
    from utils.prefs_io import save_json
    save_json(_QUICK_PATH, data)


_WIN_NAMES: dict = {}


def _read_windows_names(names) -> None:
    """The name Windows itself gives a service ("Bufor wydruku" on a Polish
    Windows), so the list can be compared with services.msc. The English
    interface keeps the catalogue's names. Runs on the scan's thread."""
    if _WIN_NAMES:
        return
    try:
        import psutil
    except ImportError:
        return
    for n in names:
        try:
            shown = psutil.win_service_get(n).display_name().strip()
        except Exception:
            continue                                  # not on this Windows
        if shown and not shown.startswith("@"):
            _WIN_NAMES[n] = shown


def _shorter(name: str, most: int = 46) -> str:
    """Some of Windows' names are a whole sentence; the row has two lines."""
    return name if len(name) <= most else name[:most].rsplit(" ", 1)[0] + "…"


def search_entries(entries: list, query: str) -> list:
    """Services with every word of the query in the name people see, the
    catalogue's English name, the key or the description."""
    from ui.components.settings_search import fold
    words = fold(query).split()
    out = []
    for e in entries:
        text = fold(" ".join((e["name"], e["display"], e.get("full", ""), e.get("english", ""), e["desc"])))
        if words and all(w in text for w in words):
            out.append(e)
    return out


def _log_change(svc: str, action: str, ok: bool):
    os.makedirs(os.path.dirname(_SVC_LOG), exist_ok=True)
    try:
        from datetime import datetime
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        who = "UŻYTKOWNIK"
        with open(_SVC_LOG, "a", encoding="utf-8") as f:
            f.write(f"[{ts}] {action.upper()} {svc} - {'OK' if ok else 'FAILED'} - przez: {who}\n")
    except Exception: pass


class _Tooltip:
    def __init__(self, widget, text: str, delay: int = 700):
        self._w = widget; self._text = text; self._delay = delay
        self._job = None; self._tw = None
        widget.bind("<Enter>", self._sched, add="+")
        widget.bind("<Leave>", self._cancel, add="+")
        widget.bind("<ButtonPress>", self._cancel, add="+")

    def _sched(self, _=None):
        self._cancel()
        self._job = self._w.after(self._delay, self._show)

    def _cancel(self, _=None):
        if self._job: self._w.after_cancel(self._job); self._job = None
        if self._tw:  self._tw.destroy();               self._tw = None

    def _show(self):
        x = self._w.winfo_rootx() + 8
        y = self._w.winfo_rooty() + self._w.winfo_height() + 6
        self._tw = tw = tk.Toplevel(self._w)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        tk.Label(tw, text=self._text, font=(_F, 9), bg="#1a2540", fg=TEXT,
                 padx=12, pady=7, wraplength=320, justify="left").pack()


def _hover_row(row: tk.Frame, children: list):
    def _on(e):
        try: row.config(bg=HOVER)
        except Exception: pass
        for w in children:
            try: w.config(bg=HOVER)
            except Exception: pass
    def _off(e):
        sx, sy = row.winfo_pointerxy()
        rx, ry = row.winfo_rootx(), row.winfo_rooty()
        if not (rx <= sx <= rx + row.winfo_width() and ry <= sy <= ry + row.winfo_height()):
            try: row.config(bg=SURFACE)
            except Exception: pass
            for w in children:
                try: w.config(bg=SURFACE)
                except Exception: pass
    for w in [row, *children]:
        w.bind("<Enter>", _on, add="+")
        w.bind("<Leave>", _off, add="+")


def _scrollable(parent, bg=BG):
    outer = tk.Frame(parent, bg=bg)
    outer.pack(fill="both", expand=True)
    cv = tk.Canvas(outer, bg=bg, highlightthickness=0, bd=0)
    from ui.components.slim_scroll import SlimScroll
    sb = SlimScroll(outer, cv.yview, bg=cv.cget("bg"))
    inner = tk.Frame(cv, bg=bg)
    wid = cv.create_window((0, 0), window=inner, anchor="nw")
    cv.bind("<Configure>", lambda e=None: cv.itemconfig(wid, width=e.width))
    inner.bind("<Configure>", lambda e=None: cv.configure(scrollregion=cv.bbox("all")))
    def _mw(e):
        try:
            if cv.winfo_exists():
                cv.yview_scroll(int(-1 * (e.delta / 120)), "units")
        except Exception:
            pass

    # Scope the wheel to THIS scroll area only (hover in -> grab, hover out ->
    # release). A global bind_all leaks the wheel across page switches; the
    # bounds-check on Leave ignores NotifyInferior crossings into child rows.
    def _enter(_e):
        cv.bind_all("<MouseWheel>", _mw)

    def _leave(_e):
        try:
            sx, sy = outer.winfo_pointerxy()
            rx, ry = outer.winfo_rootx(), outer.winfo_rooty()
            if not (rx <= sx <= rx + outer.winfo_width()
                    and ry <= sy <= ry + outer.winfo_height()):
                cv.unbind_all("<MouseWheel>")
        except Exception:
            pass

    outer.bind("<Enter>", _enter, add="+")
    outer.bind("<Leave>", _leave, add="+")
    sb.pack(side="right", fill="y")
    cv.pack(side="left", fill="both", expand=True)
    cv.configure(yscrollcommand=sb.set)
    return inner, cv


def _pill_status(parent, status: str, bg: str) -> tk.Label:
    cfg = {
        "running": (GREEN,  "#0a1f10", _L("● Działa", "● Running")),
        "stopped": (MUTED,  "#111520", _L("○ Zatrzymana", "○ Stopped")),
        "paused":  (AMBER,  "#1c1000", _L("◐ Wstrzymana", "◐ Paused")),
        "unknown": (MUTED,  "#111520", _L("? Nieznany", "? Unknown")),
    }
    fg, pbg, txt = cfg.get(status, cfg["unknown"])
    return tk.Label(parent, text=txt, font=(_F, 8), bg=pbg, fg=fg, padx=7, pady=2)


def _btn(parent, text: str, fg: str, bg: str, hover_fg: str, command, font_size: int = 8):
    b = tk.Label(parent, text=text, font=(_F, font_size), fg=fg, bg=bg,
                 padx=9, pady=3, cursor="hand2")
    b.bind("<Button-1>", lambda e=None: command())
    b.bind("<Enter>", lambda e=None: b.config(fg=hover_fg))
    b.bind("<Leave>", lambda e=None: b.config(fg=fg))
    return b


def _mode_chip(parent, svc: str, mkey: str, letter: str, color: str,
               active: bool, on_toggle):
    """Small G / E / M chip: lit when `svc` is in that mode's stop-list. Click toggles."""
    st = {"on": active}
    chip = tk.Label(parent, text=letter, font=(_F, 7, "bold"), width=2,
                    cursor="hand2", padx=1, pady=1,
                    highlightthickness=1)

    def _paint():
        chip.config(bg=color if st["on"] else "#0e141d",
                    fg="#08080a" if st["on"] else MUTED,
                    highlightbackground=color if st["on"] else BORDER)

    def _click(_=None):
        st["on"] = not st["on"]
        _paint()
        on_toggle(svc, mkey, st["on"])

    chip.bind("<Button-1>", _click)
    _paint()
    _Tooltip(chip, f"{mkey.capitalize()} mode: {'stops' if active else 'add to stop'} "
                   f"'{svc}' when this mode runs.")
    return chip


def _section_header(parent, cat: str, count: int, collapsed_var: tk.BooleanVar, toggle_fn):
    meta = _CAT_META[cat]
    color = meta["color"]

    hdr = tk.Frame(parent, bg=BG)
    hdr.pack(fill="x", padx=10, pady=(12, 0))
    hdr.bind("<Button-1>", lambda e=None: toggle_fn())

    # count + caret first, title second: they must stay whole
    right = tk.Frame(hdr, bg=BG)
    right.pack(side="right")

    left = tk.Frame(hdr, bg=BG)
    left.pack(side="left", fill="y")

    icon_lbl = tk.Label(left, text=meta["icon"], font=(_F, 10, "bold"),
                        bg=BG, fg=color, cursor="hand2")
    icon_lbl.pack(side="left", padx=(0, 8))
    icon_lbl.bind("<Button-1>", lambda e=None: toggle_fn())

    name_lbl = tk.Label(left, text=_L({"essential": "NIEZBĘDNE", "recommended": "ZALECANE", "optional": "OPCJONALNE", "unnecessary": "ZBĘDNE"}.get(cat, meta["label"]), meta["label"]), font=(_F, 9, "bold"),
                        bg=BG, fg=color, cursor="hand2")
    name_lbl.pack(side="left")
    name_lbl.bind("<Button-1>", lambda e=None: toggle_fn())

    desc_lbl = tk.Label(left, text=f"  -  {_t(f'services_manager.cat_{cat}', meta['desc'])}",
                        font=(_F, 8), bg=BG, fg=MUTED, cursor="hand2")
    desc_lbl.pack(side="left")
    desc_lbl.bind("<Button-1>", lambda e=None: toggle_fn())
    # the description is a hint: it goes away whole when the column is narrow
    _show_only_if_fits(desc_lbl, hdr, [icon_lbl, name_lbl, right], margin=24)

    count_lbl = tk.Label(right, text=str(count), font=(_F, 8, "bold"),
                         bg=meta["bg"], fg=color, padx=8, pady=2)
    count_lbl.pack(side="left")

    caret_lbl = tk.Label(right, text="▾", font=(_F, 9),
                         bg=BG, fg=MUTED, cursor="hand2", padx=8)
    caret_lbl.pack(side="left")
    caret_lbl.bind("<Button-1>", lambda e=None: toggle_fn())

    tk.Frame(hdr, bg=color, height=1).pack(side="bottom", fill="x")

    def _update_caret():
        caret_lbl.config(text="▸" if collapsed_var.get() else "▾")

    collapsed_var.trace_add("write", lambda *_: _update_caret())

    return hdr


def _service_row(parent, entry: dict, statuses: dict, mode_sets: dict,
                 locked: bool, is_admin: bool,
                 on_mode_toggle, queue_toggle, is_queued,
                 svc_prefs: dict = None, row_apis: dict = None):
    """One configurator row. A single Wyłącz/Włącz control queues the change into
    the shared operator drawer (no per-row confirm dialogs). G/E/M chips stay
    inline. Repaints itself in place after a batch is applied."""
    name  = entry["name"]
    dname = entry["display"]
    desc  = entry["desc"]

    row = tk.Frame(parent, bg=SURFACE)
    row.pack(fill="x", padx=8, pady=1)
    sep = tk.Frame(parent, bg=SEP, height=1)
    sep.pack(fill="x", padx=8)

    state = {"sync": (lambda: None)}

    def _build():
        status = statuses.get(name, "unknown")

        # Controls first, text second (2026-11-15). pack() gives space in
        # packing order: with the text column first, the Disable/Enable
        # control in the right-hand tier was cut to "Disab".
        right = tk.Frame(row, bg=SURFACE)
        right.pack(side="right", padx=(0, 12), pady=8)

        body = tk.Frame(row, bg=SURFACE)
        body.pack(side="left", fill="both", expand=True, padx=(8, 4), pady=7)

        name_row = tk.Frame(body, bg=SURFACE)
        name_row.pack(fill="x")
        name_lbl = tk.Label(name_row, text=dname, font=(_F, 10, "bold"),
                            bg=SURFACE, fg=TEXT)
        name_lbl.pack(side="left")
        svc_key = tk.Label(name_row, text=f"  {name}", font=(_M, 8),
                           bg=SURFACE, fg=MUTED)
        svc_key.pack(side="left")
        # The technical key is also in the tooltip: when the column is narrow
        # it goes away whole and the readable name keeps its room.
        _show_only_if_fits(svc_key, name_row, [name_lbl], margin=6)
        _wrap_to_width(name_lbl, name_row)

        desc_lbl = tk.Label(body, text=desc, font=(_F, 8), bg=SURFACE, fg=SUB,
                            anchor="w", wraplength=220, justify="left")
        desc_lbl.pack(anchor="w", fill="x", pady=(2, 0))
        _wrap_to_width(desc_lbl, body)      # follows the real column width

        # "changed by user" badge if this service was previously actioned by user
        if svc_prefs:
            hist = svc_prefs.get(name, {})
            if hist.get("changed_by") == "UŻYTKOWNIK" and hist.get("last_action"):
                ts  = hist.get("last_change", "")
                act = hist.get("last_action", "").upper()
                badge_txt = (f"{_t('common.user_tag', 'USER')}: {act}"
                             + (f"  ·  {ts}" if ts else ""))
                tk.Label(body, text=badge_txt, font=(_F, 7), bg=SURFACE,
                         fg="#16a34a", anchor="w").pack(anchor="w")

        all_labels = [body, name_row, name_lbl, svc_key, desc_lbl]
        _Tooltip(name_lbl, f"{entry.get('full', dname)}\n\n{desc}\n\n" + _L("Klucz usługi", "Service key") + f": {name}")

        all_labels.append(right)

        pill = _pill_status(right, status, SURFACE)
        pill.pack(side="left", padx=(0, 10))
        all_labels.append(pill)

        sync = (lambda: None)

        if status == "disabled":
            # Disabled at system level - nothing to queue.
            dis_lbl = tk.Label(right, text=_L("WYŁĄCZONA", "DISABLED"), font=(_M, 7, "bold"),
                               bg=SURFACE, fg="#7b8597")
            dis_lbl.pack(side="left", padx=(0, 8))
            _Tooltip(dis_lbl, _L("Ta usługa jest wyłączona w samym Windows.\n"
                                 "Włącza się ją w jego oknie Usługi.",
                                 "This service is disabled in Windows itself.\n"
                                 "It is enabled in the Windows Services window."))
            all_labels.append(dis_lbl)
        elif locked or (status == "running" and is_protected_service(name)):
            # Essential - never queued for stopping. A protected one that is
            # already stopped can still be started from here.
            lock = tk.Label(right, text="⛒", font=(_F, 10), bg=SURFACE, fg=LOCK)
            lock.pack(side="left", padx=4)
            _Tooltip(lock, _L("Ważna usługa: zatrzymanie jej nie jest bezpieczne.",
                               "Essential service: stopping it is not safe."))
            all_labels.append(lock)
        else:
            running  = (status == "running")
            base_txt = (_t("services_manager.disable", "Stop") if running
                        else _t("services_manager.enable", "Start"))
            base_fg  = RED if running else GREEN

            tg = tk.Label(right, font=(_F, 9, "bold"), bg=SURFACE,
                          cursor="hand2", padx=12, pady=3)

            def _style():
                if is_queued(name):
                    tg.config(text=f"✓ {base_txt}", fg="#08080a", bg=base_fg)
                else:
                    tg.config(text=base_txt, fg=base_fg, bg=SURFACE)

            tg.bind("<Button-1>", lambda e=None, en=entry: queue_toggle(en))
            tg.bind("<Enter>", lambda e=None: (tg.config(fg=TEXT) if not is_queued(name) else None))
            tg.bind("<Leave>", lambda e=None: _style())
            tg.pack(side="left", padx=2)
            _Tooltip(tg, _t("services_manager.queue_tip",
                             "Add \"{action} {name}\" to the change list "
                             "(at the bottom).",
                             action=base_txt, name=dname))
            _style()
            sync = _style

            # Mode chips - pick which TURBO / Features modes stop this service.
            mc = tk.Frame(right, bg=SURFACE)
            mc.pack(side="left", padx=(8, 0))
            all_labels.append(mc)
            for mkey, letter, color in _MODES:
                ch = _mode_chip(mc, name, mkey, letter, color,
                                name in mode_sets.get(mkey, set()), on_mode_toggle)
                ch.pack(side="left", padx=1)

        _hover_row(row, all_labels)
        return sync

    def _paint():
        for w in row.winfo_children():
            try: w.destroy()
            except Exception: pass
        state["sync"] = _build()

    _paint()
    if row_apis is not None:
        row_apis[name] = {"refresh": _paint, "sync": (lambda: state["sync"]())}


def _quick_card(strip, item, answers, on_answer, after_answer):
    """One Quick-setup tile. Persists its TAK/NIE answer and shows a corner ZMIEŃ
    to flip it later - the layout never shifts (header reserves the corner slot)."""
    label = item["label"]
    card = tk.Frame(strip, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER)
    card.pack(side="left", padx=(0, 6), pady=2)
    inner = tk.Frame(card, bg=SURFACE)
    inner.pack(padx=8, pady=6, fill="both")

    head = tk.Frame(inner, bg=SURFACE)
    head.pack(fill="x")
    tk.Label(head, text=_rec_title(label), font=(_F, 8, "bold"),
             bg=SURFACE, fg=TEXT).pack(side="left")
    change = tk.Label(head, text="", font=(_F, 7, "bold"), bg=SURFACE, fg=SUB, cursor="hand2")
    change.pack(side="right")
    change.bind("<Enter>", lambda e=None: change.config(fg=TEXT) if change.cget("text") else None)
    change.bind("<Leave>", lambda e=None: change.config(fg=SUB)  if change.cget("text") else None)

    tk.Label(inner, text=_rec_question(item),
             font=(_F, 7), bg=SURFACE, fg=SUB, wraplength=150,
             justify="left").pack(anchor="w", pady=(1, 4))

    content = tk.Frame(inner, bg=SURFACE)
    content.pack(anchor="w", fill="x")

    def _buttons():
        for w in content.winfo_children():
            w.destroy()
        change.config(text="")
        change.unbind("<Button-1>")
        _btn(content, _t("services_manager.not_used", "Not used"),
             "#f87171", SURFACE, "#fca5a5",
             lambda: _answer(False), 7).pack(side="left", padx=(0, 4))
        _btn(content, _t("services_manager.used", "I use it"),
             "#34d399", SURFACE, "#6ee7b7",
             lambda: _answer(True), 7).pack(side="left")

    def _state(used):
        for w in content.winfo_children():
            w.destroy()
        if used:
            tk.Label(content, text=_t("services_manager.yes", "YES"), font=(_F, 8, "bold"),
                     bg=SURFACE, fg=GREEN).pack(side="left")
            tk.Label(content, text=" - " + _t("services_manager.yes_note", "keeping it"), font=(_F, 7),
                     bg=SURFACE, fg=MUTED).pack(side="left")
        else:
            tk.Label(content, text=_t("services_manager.no", "NO"), font=(_F, 8, "bold"),
                     bg=SURFACE, fg=RED).pack(side="left")
            tk.Label(content, text=" - " + _t("services_manager.no_note", "added to MANAGER"), font=(_F, 7),
                     bg=SURFACE, fg=GREEN).pack(side="left")
        change.config(text=_t("services_manager.change", "CHANGE"), fg=SUB)
        change.bind("<Button-1>", lambda e=None: _buttons())

    def _answer(used):
        answers[label] = "yes" if used else "no"
        _save_quick(answers)
        on_answer(item, used)
        _state(used)
        after_answer()

    prev = answers.get(label)
    _state(prev == "yes") if prev in ("yes", "no") else _buttons()


def _recommended_strip(parent, on_answer):
    """Guided Quick-setup row. Remembers answers across launches; once every card is
    answered it collapses to a thin full-width 'QUICK SETUP CONFIGURED' banner."""
    if not RECOMMENDED:
        return
    answers = _load_quick()

    wrap = tk.Frame(parent, bg=BG)
    wrap.pack(fill="x", padx=20, pady=(2, 4))
    cards_holder = tk.Frame(wrap, bg=BG)
    banner       = tk.Frame(wrap, bg=BG)

    def _all_answered():
        return all(it["label"] in answers for it in RECOMMENDED)

    def _show_cards():
        banner.pack_forget()
        cards_holder.pack(fill="x")

    def _show_banner():
        cards_holder.pack_forget()
        for w in banner.winfo_children():
            w.destroy()
        bar = tk.Frame(banner, bg="#0c1a12", height=22)
        bar.pack(fill="x")
        bar.pack_propagate(False)
        tk.Label(bar, text=_L("✓  SZYBKA KONFIGURACJA GOTOWA", "✓  QUICK SETUP CONFIGURED"), font=(_F, 8, "bold"),
                 bg="#0c1a12", fg=GREEN).pack(side="left", padx=12)
        chg = tk.Label(bar, text=_L("ZMIEŃ", "CHANGE"), font=(_F, 7, "bold"), bg="#0c1a12",
                       fg=SUB, cursor="hand2", padx=10)
        chg.pack(side="left")
        chg.bind("<Button-1>", lambda e=None: _show_cards())
        chg.bind("<Enter>", lambda e=None: chg.config(fg=TEXT))
        chg.bind("<Leave>", lambda e=None: chg.config(fg=SUB))
        banner.pack(fill="x")

    cv = tk.Canvas(cards_holder, bg=BG, highlightthickness=0, height=92)
    cv.pack(fill="x")
    strip = tk.Frame(cv, bg=BG)
    cv.create_window((0, 0), window=strip, anchor="nw")
    strip.bind("<Configure>", lambda e=None: cv.configure(scrollregion=cv.bbox("all")))
    cv.bind("<Shift-MouseWheel>",
            lambda e=None: cv.xview_scroll(int(-1 * (e.delta / 120)), "units"))

    def _maybe_collapse():
        if _all_answered():
            _show_banner()

    for item in RECOMMENDED:
        _quick_card(strip, item, answers, on_answer, _maybe_collapse)

    _show_banner() if _all_answered() else _show_cards()


def _modes_panel(parent, mode_sets: dict, get_active, set_active, before=None):
    """Bottom bar: clickable per-mode chips that set the active profile (synced with
    the Features modes), plus a 'Current profile' label that flashes Saving/Saved!.

    *before*: the expanding list this bar must be packed ahead of. pack() gives
    space in packing order; packed after the list, this bar got none and was
    never on screen (found 2026-11-15: the profile could not be chosen here)."""
    panel = tk.Frame(parent, bg=TURBO_BG, highlightthickness=1, highlightbackground=TURBO_BD)
    if before is not None:
        panel.pack(fill="x", side="bottom", before=before)
    else:
        panel.pack(fill="x", side="bottom")
    row = tk.Frame(panel, bg=TURBO_BG)
    row.pack(fill="x", padx=14, pady=6)
    tk.Label(row, text=_L("TRYBY", "MODES"), font=(_F, 8, "bold"),
             bg=TURBO_BG, fg=TEXT).pack(side="left", padx=(0, 12))

    active = {"key": get_active()}
    chips  = {}

    cur_lbl = tk.Label(row, text="", font=(_F, 8, "bold"), bg=TURBO_BG, fg=VIOLET)
    cur_lbl.pack(side="right")

    def _cur_text():
        return _L("Aktywny profil: ", "Current profile: ") + active['key'].upper()

    def _paint():
        for mkey, (fr, cl) in chips.items():
            on = (mkey == active["key"])
            fr.config(highlightbackground="#8b5cf6" if on else TURBO_BD)
            cl.config(fg=TEXT if on else SUB)

    for mkey, letter, color in _MODES:
        fr = tk.Frame(row, bg=TURBO_BG, cursor="hand2",
                      highlightthickness=1, highlightbackground=TURBO_BD)
        fr.pack(side="left", padx=(0, 10))
        ll = tk.Label(fr, text=letter, font=(_F, 8, "bold"),
                      bg=color, fg="#08080a", width=2)
        ll.pack(side="left")
        cl = tk.Label(fr, text=f" {mkey.capitalize()}: {len(mode_sets[mkey])} ",
                      font=(_F, 8), bg=TURBO_BG, fg=SUB)
        cl.pack(side="left")
        chips[mkey] = (fr, cl)

        def _click(_=None, k=mkey):
            active["key"] = k
            set_active(k)
            _paint()
            cur_lbl.config(text=_cur_text(), fg=VIOLET)
        for w in (fr, ll, cl):
            w.bind("<Button-1>", _click)

    cur_lbl.config(text=_cur_text())
    _paint()

    class _Ctl:
        def refresh(self):
            for mkey, (fr, cl) in chips.items():
                cl.config(text=f" {mkey.capitalize()}: {len(mode_sets[mkey])} ")

        def flash(self):
            if not cur_lbl.winfo_exists():
                return
            cur_lbl.config(text=_L("Zapisuję…", "Saving…"), fg=AMBER)
            def _saved():
                if cur_lbl.winfo_exists():
                    cur_lbl.config(text=_L("Zapisane!", "Saved!"), fg=GREEN)
            def _restore():
                if cur_lbl.winfo_exists():
                    cur_lbl.config(text=_cur_text(), fg=VIOLET)
            panel.after(500,  _saved)
            panel.after(1500, _restore)

    return _Ctl()


def _stat_text(total, running):
    from ui.components.page_titles import text as _ptx
    return "  " + _ptx("svc_count").format(total=total, running=running)


def build_services_manager_page(host, parent: tk.Frame):
    is_admin = _is_admin()
    page = tk.Frame(parent, bg=BG)
    page.pack(fill="both", expand=True)

    if not is_admin:
        warn = tk.Frame(page, bg="#1a0f00", height=28)
        warn.pack(fill="x")
        warn.pack_propagate(False)
        from ui.components.page_titles import text as _ptx
        from ui.components import admin_button
        _b = admin_button.add(warn, "services_manager")
        if _b is not None:
            _b.pack(side="right", padx=8, pady=2)
        tk.Label(warn, text="  ⚠  " + _ptx("svc_not_admin"),
                 font=(_F, 8, "bold"), bg="#1a0f00", fg=AMBER,
                 padx=10).pack(side="left", fill="y")

    names = [e[0] for e in _CATALOGUE]
    spin  = tk.Label(page, text=_L("Wczytuję usługi Windows…", "Loading Windows services…"),
                     font=(_F, 10), bg=BG, fg=SUB)
    spin.pack(pady=60)

    def _on_ready(statuses):
        try:
            if not page.winfo_exists():
                return                      # user left the page meanwhile
        except Exception:
            return
        spin.destroy()
        _render(page, statuses, is_admin)

    def _scan():
        # The `sc query` runs HERE, on the worker. The old one-liner wrapped
        # the scan inside the after() callback, so the "background" thread
        # only scheduled it and the scan itself ran on the UI thread: the
        # window froze for as long as `sc` took.
        _read_windows_names(names)
        result["statuses"] = _get_statuses_batch(names)

    # The worker only stores the result; the UI thread picks it up. Calling
    # page.after() from the worker relies on Tk accepting calls from another
    # thread, which it does only while mainloop() runs (2026-11-16).
    result: dict = {}

    def _poll():
        try:
            if not page.winfo_exists():
                return
        except Exception:
            return
        if "statuses" in result:
            _on_ready(result["statuses"])
        else:
            page.after(60, _poll)

    threading.Thread(target=_scan, daemon=True, name="services-scan").start()
    page.after(60, _poll)


def _render(page: tk.Frame, statuses: dict, is_admin: bool):
    mode_sets = ({m: set(turbo_services.get_profile_services(m)) for m, _, _ in _MODES}
                 if _HAS_TURBO else {m: set() for m, _, _ in _MODES})

    entries_by_cat: dict[str, list[dict]] = {c: [] for c in _CAT_ORDER}
    seen = set()
    for name, display, cat, desc in _CATALOGUE:
        if name in seen: continue
        seen.add(name)
        english, full = display, _L(_WIN_NAMES.get(name, display), display)
        entries_by_cat[cat].append({"name": name, "display": _shorter(full), "cat": cat,
                                     "english": english, "full": full,
                                     "desc": _t(f"services_manager.desc_{name}", desc)})

    running = sum(1 for s in statuses.values() if s == "running")
    total   = len(seen)

    # Compact header - no subtitle
    header = tk.Frame(page, bg=BG)
    header.pack(fill="x", padx=16, pady=(6, 0))

    left_col = tk.Frame(header, bg=BG)
    left_col.pack(side="left")
    from ui.components.page_titles import text as _ptx
    tk.Label(left_col, text=_ptx("services_inner"), font=(_F, 13, "bold"),
             bg=BG, fg=TEXT).pack(anchor="w")

    right_col = tk.Frame(header, bg=BG)
    right_col.pack(side="right", fill="y")

    if is_admin:
        tk.Label(right_col, text=_ptx("svc_admin"), font=(_F, 8, "bold"),
                 bg="#071610", fg=GREEN, padx=8, pady=3).pack(side="right", padx=(6, 0))
    else:
        tk.Label(right_col, text=_ptx("svc_limited"), font=(_F, 8, "bold"),
                 bg="#1a0f00", fg=AMBER, padx=8, pady=3).pack(side="right", padx=(6, 0))

    stat_lbl = tk.Label(right_col, text=_stat_text(total, running),
                        font=(_F, 8), bg=BG, fg=MUTED)
    stat_lbl.pack(side="right")

    tk.Frame(page, bg=BORDER, height=1).pack(fill="x", padx=20, pady=(14, 0))

    search_row = tk.Frame(page, bg=BG)
    search_row.pack(fill="x", padx=20, pady=10)

    search_var = tk.StringVar()
    search_entry = tk.Entry(search_row, textvariable=search_var,
                            font=(_F, 9), bg=SURFACE, fg=TEXT,
                            insertbackground=TEXT, relief="flat",
                            highlightthickness=1, highlightbackground=BORDER,
                            highlightcolor=ACCENT)
    search_entry.pack(fill="x", ipady=6, padx=(0, 0))

    from ui.components.page_titles import text as _ptx
    placeholder = _ptx("svc_search")
    search_entry.insert(0, placeholder)
    search_entry.config(fg=SUB)
    search_entry.bind("<FocusIn>",  lambda e=None: (search_entry.delete(0, "end"), search_entry.config(fg=TEXT))
                                    if search_entry.get() == placeholder else None)
    search_entry.bind("<FocusOut>", lambda e=None: (search_entry.insert(0, placeholder), search_entry.config(fg=SUB))
                                    if not search_entry.get() else None)

    def on_mode_toggle(svc_name: str, mkey: str, enabled: bool):
        if _HAS_TURBO:
            turbo_services.set_membership(mkey, svc_name, enabled)
        (mode_sets[mkey].add if enabled else mode_sets[mkey].discard)(svc_name)
        modes.refresh()
        modes.flash()

    def on_answer(item, used: bool):
        # "Używam" -> keep running (remove from MANAGER); "Nie używam" -> add to MANAGER
        for svc in item.get("services", []):
            if _HAS_TURBO:
                turbo_services.set_membership("manager", svc, not used)
            (mode_sets["manager"].discard if used else mode_sets["manager"].add)(svc)
        modes.refresh()
        modes.flash()

    _recommended_strip(page, on_answer)

    content_wrap = tk.Frame(page, bg=BG)
    content_wrap.pack(fill="both", expand=True)

    inner, cv = _scrollable(content_wrap)

    section_bodies: dict[str, tk.Frame] = {}
    collapsed_vars: dict[str, tk.BooleanVar] = {}

    svc_prefs = _load_svc_prefs()

    # ── Operator-drawer queue model ─────────────────────────────────────────
    # Each row's Wyłącz/Włącz adds a change here; the drawer applies them as a
    # single batch on Zatwierdź. No per-row confirm dialogs.
    row_apis: dict[str, dict] = {}
    drawer_holder = {"d": None}            # set once the drawer is built (below)

    def is_queued(svc_name: str) -> bool:
        d = drawer_holder["d"]
        return bool(d and d.is_queued(svc_name))

    def queue_toggle(entry: dict):
        d = drawer_holder["d"]
        if not d:
            return
        n       = entry["name"]
        running = (statuses.get(n) == "running")
        action  = "stop" if running else "start"
        d.toggle({
            "id":      n,
            "label":   f"{entry['display']}  ·  {action.upper()}",
            "warn":    entry.get("cat") in ("recommended", "essential"),
            "payload": {"name": n, "action": action},
        })

    def _sync_queue_buttons():
        # Re-style every row's toggle to match the current queue.
        for api in row_apis.values():
            try: api["sync"]()
            except Exception: pass

    def _apply_changes(items: list):
        if not is_admin:
            messagebox.showwarning("Admin required",
                "PC Workman must run as Administrator to control services.")
            return
        lines = "\n".join(
            f"   •  {it['payload']['action'].upper()}   {it['label'].split('  ·')[0]}"
            for it in items)
        if not messagebox.askyesno(
                _t("services_manager.confirm_title", "Confirm changes"),
                _t("services_manager.confirm_msg", "Apply changes: {n}?",
                   n=len(items)) + f"\n\n{lines}\n\n"
                + _t("services_manager.until_restart",
                     "Stopped services start again after a restart if "
                     "Windows starts them automatically.")):
            return

        payloads = [dict(it["payload"]) for it in items]
        failed: list = []

        def _do():
            from datetime import datetime as _dt
            # receipt opens BEFORE the change, as TURBO's does (2026-11-21)
            try:
                from core.opt_receipts import record as _receipt
                _acts = sorted({p["action"] for p in payloads})
                _receipt(f"Services: {len(payloads)} {'/'.join(_acts)}",
                         detail=lambda: f"{len(payloads) - len(failed)} of {len(payloads)} applied")
            except Exception:
                pass
            for p in payloads:
                n, action = p["name"], p["action"]
                ok, out = _sc_run([action, n])
                _log_change(n, action, ok)
                if not ok:
                    failed.append((n, (out or "").strip().splitlines()[-1:] or [""]))
                if ok:
                    statuses[n] = "running" if action == "start" else "stopped"
                    ts = _dt.now().strftime("%Y-%m-%d %H:%M")
                    svc_prefs.setdefault(n, {}).update({
                        "last_action": action,
                        "last_change": ts,
                        "changed_by":  "UŻYTKOWNIK",
                    })
            _save_svc_prefs(svc_prefs)

        def _after():
            for p in payloads:
                api = row_apis.get(p["name"])
                if api:
                    try: api["refresh"]()
                    except Exception: pass
            d = drawer_holder["d"]
            if d:
                d.clear()
            # A failed sc call used to be written to the log and nowhere
            # else: the row simply stayed as it was, with no explanation.
            if failed:
                messagebox.showwarning(
                    _t("services_manager.failed_title", "Some changes failed"),
                    _t("services_manager.failed_msg",
                       "Windows refused these changes:") + "\n\n"
                    + "\n".join(f"  •  {n}  {msg[0][:70]}" for n, msg in failed))

        # sc.exe on a worker with plain data; the rows refresh on the UI thread
        from ui import bg as _bg_ui
        _bg_ui.run(page, _do, lambda _r: _after(), name="services-apply")

    # ── 2×2 grid: row1 = UNNEEDED | OPTIONAL, row2 = RECOMMENDED | ESSENTIAL ──
    #    (configurator order: safest-to-disable at the top, never-touch at the bottom)
    def _make_col_pair(parent_frame, left_cat, right_cat):
        # grid with uniform columns (2026-11-16): two pack(expand=True)
        # columns split the width by what their content ASKS for, and the
        # descriptions wrap to the width they GET. Each wrap changed the
        # request, the split moved, the text wrapped again: in the default
        # window the whole list jumped without end.
        row = tk.Frame(parent_frame, bg=BG)
        row.pack(fill="x")
        row.grid_columnconfigure(0, weight=1, uniform="svc_cols")
        row.grid_columnconfigure(2, weight=1, uniform="svc_cols")
        row.grid_rowconfigure(0, weight=1)

        left_col  = tk.Frame(row, bg=BG)
        left_col.grid(row=0, column=0, sticky="nsew")

        tk.Frame(row, bg=BORDER, width=1).grid(row=0, column=1, sticky="ns")

        right_col = tk.Frame(row, bg=BG)
        right_col.grid(row=0, column=2, sticky="nsew")

        return {left_cat: left_col, right_cat: right_col}

    col_map: dict[str, tk.Frame] = {}
    col_map.update(_make_col_pair(inner, "unnecessary", "optional"))
    tk.Frame(inner, bg=BORDER, height=1).pack(fill="x", padx=8)
    col_map.update(_make_col_pair(inner, "recommended", "essential"))

    _PREVIEW_COUNT = 3   # services shown before "expand more" banner

    for cat in _CAT_ORDER:
        elist = entries_by_cat.get(cat, [])
        if not elist: continue

        container = col_map[cat]

        cvar = tk.BooleanVar(value=False)
        collapsed_vars[cat] = cvar

        body = tk.Frame(container, bg=BG)

        def _toggle(c=cat, b=body, cv=cvar):
            cv.set(not cv.get())
            if cv.get():
                b.pack_forget()
            else:
                b.pack(fill="x")
            inner.event_generate("<Configure>")

        _section_header(container, cat, len(elist), cvar, _toggle)

        body.pack(fill="x")
        section_bodies[cat] = body

        locked = (cat == "essential")
        preview  = elist[:_PREVIEW_COUNT]
        overflow = elist[_PREVIEW_COUNT:]

        for entry in preview:
            _service_row(body, entry, statuses, mode_sets,
                         locked=locked, is_admin=is_admin,
                         on_mode_toggle=on_mode_toggle,
                         queue_toggle=queue_toggle, is_queued=is_queued,
                         svc_prefs=svc_prefs, row_apis=row_apis)

        if overflow:
            # Overflow frame - hidden by default, shown by expand banner
            overflow_frame = tk.Frame(body, bg=BG)
            _exp_open = [False]

            def _build_overflow(of=overflow_frame, ol=overflow, lkd=locked):
                for oe in ol:
                    _service_row(of, oe, statuses, mode_sets,
                                 locked=lkd, is_admin=is_admin,
                                 on_mode_toggle=on_mode_toggle,
                                 queue_toggle=queue_toggle, is_queued=is_queued,
                                 svc_prefs=svc_prefs, row_apis=row_apis)

            _overflow_built = [False]

            expand_bar = tk.Frame(body, bg="#0b1018", cursor="hand2")
            expand_bar.pack(fill="x", padx=8, pady=0)
            expand_lbl = tk.Label(expand_bar,
                                   text="∨  " + _t("services_manager.expand_more", "Show more")
                                        + f" ({len(overflow)})  ∨",
                                   font=(_F, 7), bg="#0b1018", fg=MUTED,
                                   pady=2, cursor="hand2")
            expand_lbl.pack()

            def _toggle_overflow(e=None,
                                  ef=overflow_frame,
                                  el=expand_lbl,
                                  eo=_exp_open,
                                  eb=_overflow_built,
                                  ol=overflow,
                                  bld=_build_overflow,
                                  bar=expand_bar):   # capture THIS tier's bar (late-binding fix)
                eo[0] = not eo[0]
                if eo[0]:
                    if not eb[0]:
                        bld()
                        eb[0] = True
                    ef.pack(fill="x", after=bar)
                    el.config(text="∧  " + _t("services_manager.collapse", "Collapse") + "  ∧")
                else:
                    ef.pack_forget()
                    el.config(text="∨  " + _t("services_manager.expand_more", "Show more")
                                   + f" ({len(ol)})  ∨")
                inner.event_generate("<Configure>")

            expand_bar.bind("<Button-1>", _toggle_overflow)
            expand_lbl.bind("<Button-1>", _toggle_overflow)
            expand_bar.bind("<Enter>", lambda e=None, w=expand_lbl: w.config(fg=TEXT))
            expand_bar.bind("<Leave>", lambda e=None, w=expand_lbl: w.config(fg=MUTED))

    tk.Frame(inner, bg=BG, height=10).pack()

    # ── Shared operator drawer - always visible at the very bottom ───────────
    drawer = OperatorDrawer(
        page, pack_side="bottom",
        on_confirm=_apply_changes,
        on_change=_sync_queue_buttons,
        title=_t("operator.title", default="Zmiany do zatwierdzenia"),
    )
    drawer_holder["d"] = drawer
    # Both bottom bars go AHEAD of the expanding list in the packing order,
    # otherwise the list takes the whole page and they are pushed below the
    # window edge (the drawer showed 8 px of its text, the MODES bar nothing).
    drawer.outer.pack_configure(before=content_wrap)

    active_get = turbo_services.get_active_profile if _HAS_TURBO else (lambda: "gaming")
    active_set = turbo_services.set_active_profile if _HAS_TURBO else (lambda k: None)
    modes = _modes_panel(page, mode_sets, active_get, active_set,
                         before=content_wrap)

    # The old search read only the labels lying directly on a row, where there
    # are none, so every word hid the whole list; a service behind "Show more"
    # was not looked at, and clearing the box did not bring the rows back.
    # Now the rows that match are built anew from the catalogue (2026-12-13).
    found: dict = {}                    # tier -> what was packed before searching
    old_apis: dict = {}
    waiting = [None]

    def _forget_found():
        for cat, (was_open, packed, frame) in found.items():
            body = section_bodies[cat]
            frame.destroy()
            for w, how in packed:
                w.pack(**how)
            body.pack(fill="x") if was_open else body.pack_forget()
        found.clear()
        for name, api in old_apis.items():
            if api is None:
                row_apis.pop(name, None)
            else:
                row_apis[name] = api
                api["refresh"]()        # the state may have changed meanwhile
        old_apis.clear()

    def _search_now():
        waiting[0] = None
        if not page.winfo_exists():
            return
        _forget_found()
        q = search_var.get().strip()
        if q and q != placeholder:
            for cat, body in section_bodies.items():
                packed = []
                for w in body.pack_slaves():
                    how = w.pack_info()
                    how.pop("in", None)
                    packed.append((w, how))
                was_open = bool(body.winfo_manager())
                for w, _how in packed:
                    w.pack_forget()
                frame = tk.Frame(body, bg=BG)
                frame.pack(fill="x")
                found[cat] = (was_open, packed, frame)
                hits = search_entries(entries_by_cat[cat], q)
                for entry in hits:
                    old_apis[entry["name"]] = row_apis.get(entry["name"])
                    _service_row(frame, entry, statuses, mode_sets,
                                 locked=(cat == "essential"), is_admin=is_admin,
                                 on_mode_toggle=on_mode_toggle,
                                 queue_toggle=queue_toggle, is_queued=is_queued,
                                 svc_prefs=svc_prefs, row_apis=row_apis)
                body.pack(fill="x") if hits else body.pack_forget()
        inner.event_generate("<Configure>")

    def _apply_search(*_):
        if waiting[0]:
            page.after_cancel(waiting[0])
        waiting[0] = page.after(180, _search_now)

    search_var.trace_add("write", _apply_search)
