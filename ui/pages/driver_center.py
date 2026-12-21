"""ui/pages/driver_center.py - Driver Center (2.0.0, 2026-12-06).

One round PLAY button in the middle. First click asks once to go online,
then Windows Update is searched (read only). When it offers drivers the
button becomes "UPDATE (N)": a restore point, then download and install
through Windows Update. Below, three layers: Windows Update, graphics card
(the vendor's official page), motherboard (the support page of this board,
with the audio / LAN drivers our age scan found old).

Logic lives in core/driver_updates.py. Background work never touches Tk:
the page polls a state dict every 150 ms.
"""
from __future__ import annotations

import math
import threading
import time
import tkinter as tk
import webbrowser
from tkinter import messagebox

from ui.components.fit import wrap_to_width
from utils.fonts import UI as _FONT_UI, HDR as _FONT_HDR

import core.driver_updates as du

BG     = "#0a0e14"
PANEL  = "#111827"
PANEL2 = "#0d1320"
BORDER = "#1f2937"
TEXT   = "#e5e7eb"
MUTED  = "#8d97a8"
BLUE   = "#3b82f6"
GREEN  = "#10b981"
AMBER  = "#f59e0b"
RED    = "#ef4444"
PURPLE = "#8b5cf6"

_HDR, _BODY, _MONO = _FONT_HDR, _FONT_UI, _FONT_UI        # one family since 2.0.0

# The three driver classes whose age we show under the motherboard layer.
_AUDIO_GUID = "{4d36e96c-e325-11ce-bfc1-08002be10318}"
_NET_GUID   = "{4d36e972-e325-11ce-bfc1-08002be10318}"
_GPU_GUID   = "{4d36e968-e325-11ce-bfc1-08002be10318}"


def _L(pl: str, en: str) -> str:
    """Polish or English by the interface language."""
    try:
        from utils.i18n import get_lang
        return en if get_lang() == "en" else pl
    except Exception:
        return en


# ── PLAY button ──────────────────────────────────────────────────────────────

class PlayButton(tk.Canvas):
    """Round button: idle (triangle), busy (spinning arc), done (tick),
    action (label inside, e.g. UPDATE 3)."""

    SIZE = 168

    def __init__(self, parent, command, bg=BG):
        super().__init__(parent, width=self.SIZE, height=self.SIZE, bg=bg,
                         highlightthickness=0, cursor="hand2")
        self._cmd = command
        self._mode = "idle"
        self._label = ""
        self._color = BLUE
        self._hover = False
        self._angle = 0
        self.bind("<Button-1>", lambda e=None: self._click())
        self.bind("<Enter>", lambda e=None: self._set_hover(True))
        self.bind("<Leave>", lambda e=None: self._set_hover(False))
        self._draw()

    def _click(self):
        if self._mode != "busy" and self._cmd:
            self._cmd()

    def _set_hover(self, on):
        self._hover = on
        self._draw()

    def set_mode(self, mode, color=None, label=""):
        self._mode = mode
        self._color = color or self._color
        self._label = label
        self.config(cursor="watch" if mode == "busy" else "hand2")
        self._draw()
        if mode == "busy":
            self._spin()

    def _spin(self):
        if self._mode != "busy" or not self.winfo_exists():
            return
        self._angle = (self._angle + 9) % 360
        self._draw()
        self.after(40, self._spin)

    def _draw(self):
        self.delete("all")
        s, c = self.SIZE, self.SIZE / 2
        col = self._color
        # soft halo rings
        for i, a in ((18, "#0f1a2e"), (12, "#13213a") if self._hover else (12, "#101a2c")):
            self.create_oval(c - (s / 2 - i) - 6, c - (s / 2 - i) - 6,
                             c + (s / 2 - i) + 6, c + (s / 2 - i) + 6, outline=a, width=2)
        r = s / 2 - 22
        self.create_oval(c - r, c - r, c + r, c + r,
                         fill="#0f172a" if not self._hover else "#131e36",
                         outline=col, width=3)
        if self._mode == "busy":
            self.create_arc(c - r - 8, c - r - 8, c + r + 8, c + r + 8,
                            start=self._angle, extent=96, style="arc",
                            outline=col, width=4)
            self.create_text(c, c, text=_L("SZUKAM", "SEARCHING") if not self._label else self._label,
                             fill=TEXT, font=(_MONO, 9, "bold"))
            return
        if self._mode == "done":
            self.create_line(c - 22, c + 2, c - 6, c + 18, c + 24, c - 16,
                             fill=col, width=7, capstyle="round", joinstyle="round")
            return
        if self._mode == "action":
            # label is "WORD N": the word small on top, the number large
            word, _, num = self._label.rpartition(" ")
            self.create_text(c, c - 24, text=word or self._label, fill=col,
                             font=(_MONO, 8, "bold"))
            self.create_text(c, c + 4, text=num, fill=TEXT, font=(_HDR, 24, "bold"))
            self.create_text(c, c + 30, text="▶", fill=col, font=(_BODY, 10))
            return
        # idle: play triangle, nudged right so it looks centred
        t = r * 0.42
        self.create_polygon(c - t * 0.7, c - t, c - t * 0.7, c + t, c + t * 1.05, c,
                            fill=col, outline="")


# ── page ─────────────────────────────────────────────────────────────────────

def build_driver_center_page(win, parent):
    try:
        from ui.components.page_titles import title as _pt
        win._build_page_header(*_pt("driver_center"), GREEN)
    except Exception:
        pass

    outer = tk.Frame(parent, bg=BG)
    outer.pack(fill="both", expand=True)
    cv = tk.Canvas(outer, bg=BG, highlightthickness=0)
    from ui.components.slim_scroll import SlimScroll
    sb = SlimScroll(outer, cv.yview, bg=cv.cget("bg"))
    body = tk.Frame(cv, bg=BG)
    wid = cv.create_window((0, 0), window=body, anchor="nw")
    cv.configure(yscrollcommand=sb.set)
    sb.pack(side="right", fill="y")
    cv.pack(side="left", fill="both", expand=True)
    body.bind("<Configure>", lambda e=None: cv.configure(scrollregion=cv.bbox("all")))
    cv.bind("<Configure>", lambda e=None: cv.itemconfigure(wid, width=e.width))
    cv.bind("<Enter>", lambda e=None: cv.bind_all(
        "<MouseWheel>", lambda ev=None: cv.yview_scroll(int(-getattr(ev, "delta", 0) / 120), "units")))
    cv.bind("<Leave>", lambda e=None: cv.unbind_all("<MouseWheel>"))

    state = {"phase": "idle", "search": None, "install": None, "restore": None,
             "updates": [], "chosen": set(), "checked_at": None}

    # ── hero ──
    hero = tk.Frame(body, bg=BG)
    hero.pack(fill="x", padx=18, pady=(6, 0))
    # the button at the left and its words beside it: the cards below are
    # on the first screen too (2026-12-19)
    play = PlayButton(hero, command=lambda: _on_play())
    play.pack(side="left", padx=(6, 18))
    hero = tk.Frame(hero, bg=BG)
    hero.pack(side="left", fill="x", expand=True)
    status = tk.Label(hero, text=_L("Sprawdź sterowniki", "Check drivers"),
                      font=(_HDR, 14, "bold"), bg=BG, fg=TEXT)
    status.pack(anchor="w", pady=(0, 3))
    sub = tk.Label(hero, text=_L(
        "Windows Update, karta graficzna i płyta główna w jednym miejscu. "
        "Nic nie instaluje się bez Twojego kliknięcia.",
        "Windows Update, graphics card and motherboard in one place. "
        "Nothing installs without your click."),
        font=(_BODY, 9), bg=BG, fg=MUTED, justify="left", anchor="w")
    sub.pack(fill="x")
    wrap_to_width(sub, hero, 10)
    admin_note = tk.Label(hero, text="", font=(_BODY, 9), bg=BG, fg=AMBER)
    admin_note.pack(anchor="w", pady=(3, 0))
    # consent is visible and can be taken back right here
    online_lbl = tk.Label(hero, text="", font=(_MONO, 8), bg=BG, fg=MUTED, cursor="hand2")
    online_lbl.pack(anchor="w", pady=(3, 0))

    def _paint_online():
        if not du.network_on():
            online_lbl.config(text=_L("Sprawdzanie online: wyłączone, bo Dostęp do sieci jest wyłączony w Ustawieniach",
                                      "Checking online: off, Network Access is off in Settings"), fg="#5b6576")
        elif du.online_allowed():
            online_lbl.config(text=_L("Sprawdzanie online: włączone  ·  wyłącz",
                                      "Checking online: on  ·  turn off"), fg=MUTED)
        else:
            online_lbl.config(text=_L("Sprawdzanie online: wyłączone (zapytam przy PLAY)",
                                      "Checking online: off (asked on PLAY)"), fg="#5b6576")

    def _toggle_online(e=None):
        if du.online_allowed():
            du.set_online_allowed(False)
        _paint_online()
    online_lbl.bind("<Button-1>", _toggle_online)
    _paint_online()
    state["paint_online"] = _paint_online
    try:
        from utils.admin import is_admin
        _admin = is_admin()
    except Exception:
        _admin = False
    if not _admin:
        admin_note.config(text=_L(
            "Szukanie działa zawsze. Instalacja wymaga uruchomienia PC Workmana jako administrator.",
            "Searching always works. Installing needs PC Workman running as administrator."))
        from ui.components import admin_button
        _ab = admin_button.add(admin_note.master, "driver_center")
        if _ab is not None:
            _ab.pack(anchor="w", pady=(4, 2), after=admin_note)

    cards = tk.Frame(body, bg=BG)
    cards.pack(fill="x", padx=14, pady=(8, 40))
    for c in (0, 1):
        cards.grid_columnconfigure(c, weight=1, uniform="drv")

    def _card(title, accent, icon):
        f = tk.Frame(cards, bg=PANEL, highlightthickness=1, highlightbackground=BORDER)
        n = len(cards.winfo_children()) - 1
        f.grid(row=n // 2, column=n % 2, sticky="nsew", padx=4, pady=4)
        tk.Frame(f, bg=accent, width=3).pack(side="left", fill="y")
        inner = tk.Frame(f, bg=PANEL)
        inner.pack(side="left", fill="both", expand=True, padx=14, pady=10)
        hdr = tk.Frame(inner, bg=PANEL)
        hdr.pack(fill="x")
        tk.Label(hdr, text=f"{icon}  {title}", font=(_MONO, 9, "bold"),
                 bg=PANEL, fg=accent).pack(side="left")
        right = tk.Frame(hdr, bg=PANEL)
        right.pack(side="right")
        content = tk.Frame(inner, bg=PANEL)
        content.pack(fill="x", pady=(6, 0))
        return content, right

    wu_box, wu_right = _card(_L("1  WINDOWS UPDATE",
                                "1  WINDOWS UPDATE"), GREEN, "⟳")
    gpu_box, gpu_right = _card(_L("2  KARTA GRAFICZNA",
                                  "2  GRAPHICS CARD"), BLUE, "▣")
    mb_box, mb_right = _card(_L("3  PŁYTA GŁÓWNA  ·  audio, sieć, BIOS",
                                "3  MOTHERBOARD  ·  audio, network, BIOS"), PURPLE, "▦")
    hist_box, _ = _card(_L("OSTATNIE AKTUALIZACJE", "RECENT UPDATES"), MUTED, "≡")

    def _clear(f):
        for w in f.winfo_children():
            w.destroy()

    def _line(box, text, fg=MUTED, bold=False, size=9):
        lab = tk.Label(box, text=text, font=(_BODY, size, "bold" if bold else "normal"),
                       bg=PANEL, fg=fg, anchor="w", justify="left", width=1)
        lab.pack(fill="x", anchor="w")
        wrap_to_width(lab, box, 4)

    def _go_button(box, text, url, color):
        b = tk.Label(box, text=f" {text}  ↗ ", font=(_MONO, 8, "bold"),
                     bg="#0f172a", fg=color, cursor="hand2", padx=10, pady=4,
                     highlightthickness=1, highlightbackground=color)
        b.pack(side="right", padx=(6, 0))
        b.bind("<Button-1>", lambda e=None: webbrowser.open(url))
        b.bind("<Enter>", lambda e=None: b.config(bg=color, fg="#081018"))
        b.bind("<Leave>", lambda e=None: b.config(bg="#0f172a", fg=color))
        return b

    # ── layer 1 view ──
    def _draw_wu():
        _clear(wu_box)
        ph = state["phase"]
        if ph == "idle" and state["search"] is None:
            _line(wu_box, _L(
                "Sterowniki z katalogu Microsoftu: podpisane i dopasowane do sprzętu tego komputera. "
                "Kliknij PLAY, żeby sprawdzić.",
                "Drivers from Microsoft's catalog: signed and matched to this PC's hardware. "
                "Click PLAY to check."))
            return
        if ph == "searching":
            _line(wu_box, _L("Pytam Windows Update… zwykle 10-30 sekund.",
                             "Asking Windows Update… usually 10-30 seconds."))
            return
        r = state["search"] or {}
        if not r.get("ok"):
            _line(wu_box, _L("Nie udało się zapytać Windows Update: ",
                             "Could not ask Windows Update: ") + str(r.get("error", ""))[:160], RED)
            return
        ups = state["updates"]
        when = state["checked_at"] or ""
        if not ups:
            _line(wu_box, _L(f"Windows Update nie ma nowszych sterowników dla tego komputera (sprawdzono {when}).",
                             f"Windows Update has no newer drivers for this PC (checked {when})."), GREEN, True)
            _line(wu_box, _L("To częste: Microsoft nie dostaje wszystkich wersji od producentów. "
                             "Starsze sterowniki audio i sieci sprawdź w warstwie 3.",
                             "That is common: makers do not send Microsoft every version. "
                             "Check older audio and network drivers in layer 3."))
            return
        _line(wu_box, _L(f"Do zainstalowania: {len(ups)}  ·  sprawdzono {when}",
                         f"Ready to install: {len(ups)}  ·  checked {when}"), TEXT, True)
        for u in ups:
            row = tk.Frame(wu_box, bg=PANEL2)
            row.pack(fill="x", pady=2)
            on = u["id"] in state["chosen"]
            box = tk.Label(row, text="☑" if on else "☐", font=(_BODY, 12),
                           bg=PANEL2, fg=GREEN if on else MUTED, cursor="hand2")
            box.pack(side="left", padx=(8, 6))

            def _toggle(e=None, uid=u["id"]):
                state["chosen"].symmetric_difference_update({uid})
                _draw_wu()
                _paint_play()
            box.bind("<Button-1>", _toggle)
            info = tk.Frame(row, bg=PANEL2)
            info.pack(side="left", fill="x", expand=True, pady=4)
            tk.Label(info, text=u.get("title", "?"), font=(_BODY, 9, "bold"),
                     bg=PANEL2, fg=TEXT, anchor="w").pack(fill="x")
            meta = "  ·  ".join(x for x in (u.get("cls"), u.get("provider") or u.get("maker"),
                                           u.get("date"), f"{u.get('mb', 0)} MB") if x)
            tk.Label(info, text=meta, font=(_MONO, 8), bg=PANEL2, fg=MUTED,
                     anchor="w").pack(fill="x")

    # ── layer 2 and 3 views (local, no network) ──
    def _draw_gpu():
        _clear(gpu_box)
        for w in gpu_right.winfo_children():
            w.destroy()
        dev = _first_driver(_GPU_GUID)
        if not dev:
            _line(gpu_box, _L("Nie znalazłem karty graficznej w rejestrze.",
                              "No graphics card found in the registry."))
            return
        _line(gpu_box, dev["name"], TEXT, True, 10)
        _line(gpu_box, _L("Zainstalowany sterownik: ", "Installed driver: ")
              + f"{dev.get('version', '?')}  ·  {_age_text(dev.get('date', ''))}")
        link = du.gpu_link(dev["name"], dev.get("provider", ""))
        vendor = du.gpu_vendor(dev["name"], dev.get("provider", ""))
        latest = state.get("gpu_latest")
        if vendor == "nvidia":
            _line(gpu_box, _L("Wersja NVIDII: ", "NVIDIA version: ")
                  + (du.nvidia_display_version(dev.get("version", "")) or "?"))
        if vendor == "nvidia" and latest and latest.get("ok"):
            when = _nv_date(latest.get("date", ""))
            if latest.get("newer"):
                _line(gpu_box, _L(f"Jest nowszy: {latest['version']} z {when}. Masz {latest.get('installed')}.",
                                  f"A newer one is out: {latest['version']} from {when}. You have {latest.get('installed')}."),
                      AMBER, True)
                _line(gpu_box, _L("Pobierz go od NVIDII: ich instalator zrobi to bezpieczniej niż ktokolwiek inny. "
                                  "Przy wcześniejszych problemach wybierz instalację niestandardową, czystą.",
                                  "Get it from NVIDIA: their installer does it safer than anyone else. "
                                  "If you had problems before, pick a custom, clean install."))
                _go_button(gpu_right, _L(f"Pobierz {latest['version']}", f"Get {latest['version']}"),
                           latest.get("url") or link["url"], AMBER)
            else:
                _line(gpu_box, _L(f"Masz najnowszy sterownik NVIDII ({latest['version']} z {when}).",
                                  f"You have NVIDIA's newest driver ({latest['version']} from {when})."), GREEN, True)
            return
        if vendor == "nvidia":
            why = (latest or {}).get("error", "")
            _line(gpu_box, _L("Nie udało się zapytać NVIDII o najnowszą wersję (" + why + ")." if latest else
                              "Kliknij PLAY: porównam tę wersję z najnowszą u NVIDII.",
                              "Could not ask NVIDIA for the newest version (" + why + ")." if latest else
                              "Press PLAY: I will compare this version with NVIDIA's newest."),
                  AMBER if latest else MUTED)
        elif vendor in ("amd", "intel"):
            tool = "AMD Software: Adrenalin Edition" if vendor == "amd" else "Intel Driver & Support Assistant"
            _line(gpu_box, _L(f"{link['maker']} nie publikuje listy wersji, z którą da się porównać. "
                              f"Najnowszą wersję pokaże ich narzędzie: {tool}.",
                              f"{link['maker']} publishes no version list to compare with. "
                              f"Their own tool shows the newest one: {tool}."))
        if link:
            _go_button(gpu_right, _L(f"Przejdź do {link['maker']}", f"Go to {link['maker']}"),
                       link["url"], BLUE)

    def _draw_board():
        _clear(mb_box)
        for w in mb_right.winfo_children():
            w.destroy()
        b = du.board_info()
        link = du.board_link(b.get("manufacturer", ""), b.get("product", ""))
        if link:
            _line(mb_box, f"{link['maker']}  {link['model']}", TEXT, True, 10)
            _go_button(mb_right, _L(f"Przejdź do {link['maker']}", f"Go to {link['maker']}"),
                       link["url"], PURPLE)
        else:
            _line(mb_box, _L("Model płyty nieznany.", "Board model unknown."))
        bios = du.bios_info()
        if bios.get("version"):
            months = _months(bios.get("date", ""))
            _line(mb_box, f"BIOS {bios['version']}  ·  {_age_text(bios.get('date', ''))}",
                  AMBER if months >= 24 else MUTED)
            if months >= 24:
                _line(mb_box, _L(
                    "BIOS ma ponad 2 lata. Nowszy sprawdzisz w zakładce BIOS na stronie płyty. Aktualizuj, "
                    "gdy poprawka dotyczy stabilności, bezpieczeństwa albo nowego procesora; tylko z "
                    "zasilaniem z sieci i według instrukcji producenta.",
                    "The BIOS is over 2 years old. Check the BIOS tab on the board's page for a newer one. "
                    "Update when the fix is about stability, security or a new CPU; only on mains power "
                    "and by the maker's instructions."))
        old = []
        for guid, cat in ((_AUDIO_GUID, _L("Audio", "Audio")), (_NET_GUID, _L("Sieć", "Network"))):
            for d in _board_drivers(guid):
                if _months(d.get("date", "")) >= 24:
                    old.append((cat, d))
        if old:
            _line(mb_box, _L("Starsze niż 2 lata (najlepiej zaktualizować ze strony płyty):",
                             "Older than 2 years (best updated from the board's page):"), AMBER)
            for cat, d in old:
                _line(mb_box, f"   {cat}: {d['name']}  ·  {d.get('version', '')}  ·  {_age_text(d.get('date', ''))}")
        else:
            _line(mb_box, _L("Audio i sieć mają sterowniki młodsze niż 2 lata.",
                             "Audio and network drivers are younger than 2 years."), GREEN)

    def _draw_history():
        _clear(hist_box)
        h = du.history(5)
        if not h:
            _line(hist_box, _L("Jeszcze nic nie aktualizowano z PC Workmana.",
                               "Nothing updated from PC Workman yet."))
            return
        for e in reversed(h):
            items = ", ".join(f"{i.get('title')} ({i.get('result')})" for i in e.get("items") or [])
            _line(hist_box, f"{e.get('ts', '')}  ·  {items or e.get('error', '')}")
        _line(hist_box, _L(
            "Cofnięcie: Menedżer urządzeń → urządzenie → Właściwości → Sterownik → Przywróć sterownik, "
            "albo punkt przywracania „PC Workman: before driver update”.",
            "Undo: Device Manager → device → Properties → Driver → Roll Back Driver, "
            "or the restore point \"PC Workman: before driver update\"."))

    # ── button state ──
    def _paint_play():
        ph = state["phase"]
        if ph in ("searching", "restore", "installing"):
            label = {"searching": "", "restore": _L("PUNKT", "RESTORE"),
                     "installing": _L("INSTALUJĘ", "INSTALLING")}[ph]
            play.set_mode("busy", GREEN if ph != "searching" else BLUE, label)
            return
        n = len(state["chosen"])
        if state["updates"] and n:
            play.set_mode("action", GREEN, _L(f"AKTUALIZUJ {n}", f"UPDATE {n}"))
            status.config(text=_L("Gotowe do aktualizacji", "Ready to update"))
        elif state["search"] and state["search"].get("ok") and not state["updates"]:
            play.set_mode("done", GREEN)
            status.config(text=_L("Windows Update: aktualne", "Windows Update: up to date"))
        else:
            play.set_mode("idle", BLUE)

    # ── actions ──
    def _on_play():
        if state["updates"] and state["chosen"]:
            _install()
        else:
            _search()

    def _search():
        if not du.network_on():          # the master switch wins over the consent below
            state["paint_online"]()
            status.config(text=_L("Dostęp do sieci jest wyłączony w Ustawieniach",
                                  "Network Access is off in Settings"))
            return
        if not du.online_allowed() and not _ask_consent(parent):
            return
        state["paint_online"]()
        state.update(phase="searching", search=None, updates=[], chosen=set())
        status.config(text=_L("Szukam sterowników…", "Searching for drivers…"))
        _paint_play()
        _draw_wu()

        gpu = _first_driver(_GPU_GUID)

        def work():
            # layer 2 rides along: the newest NVIDIA driver for this card
            if gpu and du.gpu_vendor(gpu["name"], gpu.get("provider", "")) == "nvidia":
                state["gpu_latest"] = du.nvidia_latest(gpu["name"], gpu.get("version", ""))
            r = du.search_windows_update()
            state["search"] = r
            state["updates"] = r.get("updates") or []
            state["chosen"] = {u["id"] for u in state["updates"]}
            state["checked_at"] = time.strftime("%H:%M")
            state["phase"] = "searched"
        threading.Thread(target=work, daemon=True).start()
        _poll()

    def _install():
        if not _admin:
            from ui.components import admin_button
            if not admin_button.available():
                messagebox.showinfo(_L("Potrzebny administrator", "Administrator needed"), _L(
                    "Instalacja sterowników wymaga uprawnień administratora.",
                    "Installing drivers needs administrator rights."))
            elif messagebox.askyesno(_L("Potrzebny administrator", "Administrator needed"), _L(
                    "Instalacja sterowników wymaga uprawnień administratora.\n\n"
                    "Uruchomić PC Workmana ponownie, na tej samej stronie? Windows zapyta o zgodę.",
                    "Installing drivers needs administrator rights.\n\n"
                    "Start PC Workman again, on this same page? Windows will ask you to agree.")):
                admin_button.ask("driver_center")
            return
        charge = du.battery_low()
        if charge is not None:
            messagebox.showinfo(_L("Podłącz zasilacz", "Plug in the charger"), _L(
                f"Bateria ma {charge}%. Podłącz zasilacz i kliknij jeszcze raz: laptop nie może zgasnąć "
                "w trakcie instalacji sterownika.",
                f"The battery is at {charge}%. Plug in the charger and click again: the laptop must not go "
                "dark while a driver is being installed."))
            return
        chosen = [u for u in state["updates"] if u["id"] in state["chosen"]]
        names = "\n".join(f"• {u.get('title')}" for u in chosen)
        if not messagebox.askyesno(_L("Zainstalować sterowniki?", "Install drivers?"), _L(
                f"Z Windows Update:\n\n{names}\n\nNajpierw utworzę punkt przywracania. "
                "Może być potrzebny restart.",
                f"From Windows Update:\n\n{names}\n\nI will create a restore point first. "
                "A restart may be needed.")):
            return
        state["phase"] = "restore"
        status.config(text=_L("Tworzę punkt przywracania…", "Creating a restore point…"))
        _paint_play()

        def work_restore():
            state["restore"] = du.create_restore_point()
            state["phase"] = "restored"
        threading.Thread(target=work_restore, daemon=True).start()
        _poll()

    def _after_restore():
        rp = state["restore"] or {}
        if not rp.get("ok") and not messagebox.askyesno(
                _L("Brak punktu przywracania", "No restore point"), _L(
                    "Windows nie utworzył punktu przywracania i nie ma żadnego z ostatniej doby. "
                    "Najczęściej znaczy to, że Ochrona systemu jest wyłączona.\n\nInstalować mimo to? Cofnąć się da "
                    "przez Menedżer urządzeń → Przywróć sterownik.",
                    "Windows did not create a restore point and there is none from the last day. "
                    "Usually it means System Protection is off.\n\nInstall anyway? You can still roll back in "
                    "Device Manager → Roll Back Driver.")):
            state["phase"] = "searched"
            _paint_play()
            return
        state["phase"] = "installing"
        point = _L(f"  ·  punkt przywracania: {rp['date']}", f"  ·  restore point: {rp['date']}") \
            if rp.get("ok") and rp.get("date") else ""
        status.config(text=_L("Pobieram i instaluję… nie wyłączaj komputera.",
                              "Downloading and installing… do not turn the PC off.") + point)
        _paint_play()
        ids = list(state["chosen"])

        def work():
            state["install"] = du.install_windows_update(ids)
            state["phase"] = "installed"
        threading.Thread(target=work, daemon=True).start()
        _poll()

    def _after_install():
        r = state["install"] or {}
        items = r.get("items") or []
        good = [i for i in items if i.get("code") in (2, 3)]
        if r.get("ok") and good:
            msg = _L(f"Zainstalowano: {len(good)} z {len(items)}.", f"Installed: {len(good)} of {len(items)}.")
            if r.get("reboot"):
                msg += _L("  Uruchom komputer ponownie, żeby zadziałały.", "  Restart the PC to finish.")
            status.config(text=msg)
        else:
            status.config(text=_L("Instalacja się nie udała: ", "Install failed: ")
                          + str(r.get("error") or [i.get("hresult") for i in items])[:120])
        state["search"] = None
        state["updates"] = []
        state["chosen"] = set()
        state["phase"] = "idle"
        play.set_mode("idle", BLUE)
        _draw_wu()
        _draw_history()

    def _poll():
        if not parent.winfo_exists():
            return
        ph = state["phase"]
        if ph == "searched":
            state["phase"] = "idle"
            r = state["search"] or {}
            if r.get("ok"):
                n = len(state["updates"])
                status.config(text=_L(f"Znalazłem: {n}", f"Found: {n}") if n else
                              _L("Windows Update: aktualne", "Windows Update: up to date"))
            else:
                status.config(text=_L("Nie udało się sprawdzić", "Check failed"))
            _paint_play()
            gl = state.get("gpu_latest") or {}
            if gl.get("ok") and gl.get("newer"):
                status.config(text=status.cget("text") + _L(
                    f"  ·  karta: jest nowszy sterownik {gl['version']}",
                    f"  ·  graphics card: a newer driver {gl['version']} is out"))
            _draw_wu()
            _draw_gpu()
            return
        if ph == "restored":
            _after_restore()
            return
        if ph == "installed":
            _after_install()
            return
        parent.after(150, _poll)

    _draw_wu()
    _draw_gpu()
    _draw_board()
    _draw_history()
    return {"play": play, "state": state, "status": status, "draw_gpu": _draw_gpu}


# ── helpers ──────────────────────────────────────────────────────────────────

def _ask_consent(parent) -> bool:
    hosts = "\n".join(f"• {h}" for h in du.ONLINE_HOSTS)
    ok = messagebox.askyesno(_L("Sprawdzanie online", "Checking online"), _L(
        "PC Workman działa offline. Żeby sprawdzić sterowniki, połączy się z:\n\n"
        f"{hosts}\n\nWysyła tylko zapytanie Windows Update o sterowniki dla tego sprzętu i, przy karcie "
        "NVIDIA, model karty. "
        "Zgodę wyłączysz jednym kliknięciem pod przyciskiem PLAY.\n\nZezwolić?",
        "PC Workman works offline. To check drivers it will connect to:\n\n"
        f"{hosts}\n\nIt sends only Windows Update's own driver query for this hardware and, with an "
        "NVIDIA card, the card model. "
        "You can turn it off with one click under the PLAY button.\n\nAllow?"), parent=parent)
    if ok:
        du.set_online_allowed(True)
    return ok


def _first_driver(guid):
    try:
        from ui.pages.first_setup_drivers import _read_all_class_drivers
        lst = _read_all_class_drivers(guid)
        return lst[0] if lst else None
    except Exception:
        return None


# Not the board's own hardware: virtual devices and the graphics card's
# HDMI / DisplayPort audio (updated with the GPU driver).
_NOT_BOARD = ("steam", "virtual", "voicemeeter", "vb-audio", "nvidia", "amd high definition",
              "hdmi", "displayport", "bluetooth", "hyper-v", "vpn", "tap-", "wireguard",
              "oculus", "nahimic mirroring", "microsoft")  # Microsoft = inbox, comes with Windows


def _board_drivers(guid):
    try:
        from ui.pages.first_setup_drivers import _read_all_class_drivers
        return [d for d in _read_all_class_drivers(guid)
                if not any(k in f"{d.get('name', '')} {d.get('provider', '')}".lower()
                           for k in _NOT_BOARD)]
    except Exception:
        return []


def _nv_date(text: str) -> str:
    """NVIDIA's "Tue Dec 01, 2026" -> "01.12.2026"."""
    try:
        return time.strftime("%d.%m.%Y", time.strptime(text.strip(), "%a %b %d, %Y"))
    except Exception:
        return text


def _months(date_str) -> int:
    try:
        from ui.pages.first_setup_drivers import _driver_age_days
        d = _driver_age_days(date_str)
        return int(d // 30) if d is not None else 0
    except Exception:
        return 0


def _age_text(date_str) -> str:
    m = _months(date_str)
    if not date_str:
        return _L("data nieznana", "date unknown")
    if m < 1:
        return _L("z tego miesiąca", "this month")
    if m < 24:
        return _L(f"{m} mies.", f"{m} months old")
    y = m // 12
    return _L(f"{y} lata" if 2 <= y % 10 <= 4 and not 12 <= y % 100 <= 14 else f"{y} lat",
              f"{y} years old")
