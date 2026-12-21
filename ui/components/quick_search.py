"""ui.components.quick_search - one box that leads everywhere (Ctrl+K, 2026-12-18).

The program grew to about forty places: pages, tabs inside pages, guides,
windows. Here a person writes what they want in their own words ("miejsce",
"głośno", "xmp") and gets there with Enter. What is not a place goes to the
settings or to hck_GPT as a question, so no search ends with nothing.

    open_search(win)      the box over the main window; a second Ctrl+K closes it
    PLACES                every place: its icon, names, the words for it, where it leads
    go(win, target)       opens one of them

Nothing typed here is stored or sent.
"""
from __future__ import annotations

import tkinter as tk

from ui.components import app_icons as _ic
from ui.components.settings_search import match
from utils.fonts import HDR as _HDR, UI as _BODY

BG, FIELD, EDGE, HOT, TEXT, MUTED, ACCENT = "#10141d", "#171c28", "#3d3263", "#262040", "#eef1f6", "#93a1b5", "#b69cff"
MOST = 7

# "find_pl": the words people use for it, Polish and English; never shown.
PLACES = [
    {"id": "my_pc", "icon": "pc", "pl": "Mój PC", "en": "My PC", "go": ("side", "my_pc", "central"),
     "find_pl": "centrum komputer podzespoły this computer centre"},
    {"id": "perf", "icon": "pulse", "pl": "Mój PC: Wydajność", "en": "My PC: Performance", "go": ("tab", "efficiency"),
     "find_pl": "co spowalnia wolny komputer tnie zacina problemy wnioski zegar slow what slows findings lag"},
    {"id": "health", "icon": "heart", "pl": "Mój PC: Stan zdrowia", "en": "My PC: Health", "go": ("tab", "health"),
     "find_pl": "wynik punkty centrum zdrowia score points"},
    {"id": "components", "icon": "drivers", "pl": "Mój PC: Komponenty", "en": "My PC: Components", "go": ("side", "my_pc", "components"),
     "find_pl": "specyfikacja procesor karta płyta model sprzęt ile mam ram specs hardware what do i have"},
    {"id": "map", "icon": "grid", "pl": "Mój PC: Mapa", "en": "My PC: Map", "go": ("tab", "map"),
     "find_pl": "mapa płyta główna gdzie co jest board motherboard"},
    {"id": "sensors", "icon": "thermo", "pl": "Czujniki", "en": "Sensors", "go": ("side", "my_pc", "sensors"),
     "find_pl": "temperatura napięcia obroty odczyty temperature voltage readings"},
    {"id": "report", "icon": "heart", "pl": "Raport zdrowia", "en": "Health report", "go": ("side", "my_pc", "health_report"),
     "find_pl": "zdrowie wynik migawka raport na forum eksport html snapshot forum export score"},
    {"id": "dashboard", "icon": "home", "pl": "Panel główny", "en": "Dashboard", "go": ("side", "dashboard", None),
     "find_pl": "start strona główna wykres na żywo home live chart"},
    {"id": "monitoring", "icon": "pulse", "pl": "Monitoring & Learning", "en": "Monitoring & Learning", "go": ("side", "monitoring_alerts", None),
     "find_pl": "nauka norma historia kalendarz zapas co się powtarza learning normal calendar headroom"},
    {"id": "temperature", "icon": "thermo", "pl": "Temperatury", "en": "Temperatures", "go": ("side", "monitoring_alerts", "temperature"),
     "find_pl": "grzeje się gorąco stopnie przegrzewa hot overheating degrees"},
    {"id": "voltage", "icon": "plug", "pl": "Napięcia", "en": "Voltages", "go": ("side", "monitoring_alerts", "voltage"),
     "find_pl": "zasilacz wolty vcore psu volts"},
    {"id": "alerts", "icon": "shield", "pl": "Alerty i stabilność", "en": "Alerts and stability", "go": ("side", "monitoring_alerts", "alerts"),
     "find_pl": "nagłe wyłączenie restart niebieski ekran bluescreen awaria crash shutdown blue screen"},
    {"id": "stats", "icon": "bars", "pl": "Wszystkie statystyki", "en": "All statistics", "go": ("side", "monitoring_alerts", "all_stats"),
     "find_pl": "pamięć aktywności historia cpu ram gpu wykres co się działo wczoraj activity memory history yesterday"},
    {"id": "processes", "icon": "processes", "pl": "Centrum procesów", "en": "Process Center", "go": ("side", "process_center", None),
     "find_pl": "menedżer zadań programy co zajmuje pamięć co to za proces exe task manager what is running"},
    {"id": "optimization", "icon": "bolt", "pl": "Centrum optymalizacji", "en": "Optimization Center", "go": ("side", "optimization", "center"),
     "find_pl": "przyspiesz funkcje usypianie hibernacja process guard speed up features"},
    {"id": "turbo", "icon": "bolt", "pl": "TURBO", "en": "TURBO", "go": ("side", "optimization", "turbo"),
     "find_pl": "tryb gry boost plan zasilania wydajność gaming mode power plan"},
    {"id": "startup", "icon": "up", "pl": "Autostart", "en": "Startup apps", "go": ("side", "optimization", "startup_mgr"),
     "find_pl": "uruchamianie z windows wolny start programy na starcie boot slow start"},
    {"id": "services", "icon": "stack", "pl": "Usługi Windows", "en": "Windows services", "go": ("side", "optimization", "services_mgr"),
     "find_pl": "usługi w tle service background"},
    {"id": "cleanup", "icon": "broom", "pl": "Oczyszczanie", "en": "Cleanup", "go": ("side", "cleanup", None),
     "find_pl": "miejsce na dysku śmieci pliki tymczasowe kosz cache zwolnij brak miejsca free space junk temporary recycle bin"},
    {"id": "duplicates", "icon": "disk", "pl": "Duplikaty i duże pliki", "en": "Duplicates and big files", "go": ("side", "cleanup", None),
     "find_pl": "miejsce na dysku powtórzone zdjęcia duplicate large files space"},
    {"id": "g_ram", "icon": "ram", "pl": "Poradnik: RAM", "en": "Guide: RAM", "go": ("guide", "ram"),
     "find_pl": "pamięć krok po kroku mało pamięci memory step by step"},
    {"id": "g_cpu", "icon": "drivers", "pl": "Poradnik: procesor", "en": "Guide: processor", "go": ("guide", "cpu"),
     "find_pl": "cpu krok po kroku step by step"},
    {"id": "g_gpu", "icon": "gpu", "pl": "Poradnik: karta graficzna", "en": "Guide: graphics card", "go": ("guide", "gpu"),
     "find_pl": "gpu fps monitor herce odświeżanie hz refresh rate"},
    {"id": "g_disk", "icon": "disk", "pl": "Poradnik: dysk", "en": "Guide: disk", "go": ("guide", "disk"),
     "find_pl": "ssd hdd wolny dysk slow drive"},
    {"id": "g_xmp", "icon": "ram", "pl": "Poradnik: XMP / EXPO", "en": "Guide: XMP / EXPO", "go": ("guide", "xmp"),
     "find_pl": "bios taktowanie pamięci mhz ram speed"},
    {"id": "fans", "icon": "fan", "pl": "Wentylatory", "en": "Fans", "go": ("side", "fan_control", "fan_dashboard"),
     "find_pl": "głośno hałas krzywa obroty rpm chłodzenie fan dashboard loud noise curve cooling"},
    {"id": "overclock", "icon": "gauge", "pl": "Overclock", "en": "Overclock", "go": ("side", "overclock", None),
     "find_pl": "podkręcanie undervolt odblokowany procesor mnożnik limit mocy mapa zegara przed i po afterburner zapas taktowanie dławienie throttling headroom clock map before after"},
    {"id": "drivers", "icon": "drivers", "pl": "Sterowniki i start", "en": "Setup and drivers", "go": ("side", "first_setup", None),
     "find_pl": "sterownik nowy komputer pierwsza konfiguracja driver new pc first setup"},
    {"id": "driver_center", "icon": "download", "pl": "Centrum sterowników", "en": "Driver Center", "go": ("nav", "Driver Center"),
     "find_pl": "aktualizacja sterownika karty update driver"},
    {"id": "upgrade", "icon": "up", "pl": "Co warto wymienić", "en": "What to upgrade", "go": ("nav", "Upgrade Readiness"),
     "find_pl": "upgrade readiness nowy procesor więcej ram co pasuje płyta what fits buy"},
    {"id": "overlay", "icon": "gauge", "pl": "Nakładka w grze", "en": "In-game overlay", "go": ("nav", "In-Game Overlay"),
     "find_pl": "fps licznik overlay mini monitor counter gry games"},
    {"id": "benchmark", "icon": "bench", "pl": "Benchmark", "en": "Benchmark", "go": ("side", "benchmark", None),
     "find_pl": "stres test testy stabilności obciążenie punkty wynik wydajność porównanie stress stability load score points compare 3d"},
    {"id": "debug_center", "icon": "flask", "pl": "Centrum Debugowania", "en": "Debug centre", "go": ("side", "debug_center", None),
     "find_pl": "symulacja test alarmu deweloper developer simulation testers"},
    {"id": "deep", "icon": "bars", "pl": "DeepMonitor", "en": "DeepMonitor", "go": ("nav", "DeepMonitor"),
     "find_pl": "wszystkie parametry tabela min max czujniki all values table"},
    {"id": "profile", "icon": "user", "pl": "Twój profil", "en": "Your profile", "go": ("nav", "Your Profile"),
     "find_pl": "statystyki godziny gry prywatność hours games privacy"},
    {"id": "changes", "icon": "change", "pl": "Co zmienił program", "en": "What the program changed", "go": ("nav", "Changes"),
     "find_pl": "cofnij przywróć undo restore decyzje decisions"},
    {"id": "update", "icon": "download", "pl": "Sprawdź aktualizacje", "en": "Check for updates", "go": ("update",),
     "find_pl": "nowa wersja update new version"},
    {"id": "labs", "icon": "flask", "pl": "HCK_Labs", "en": "HCK_Labs", "go": ("overlay", "hck_labs"),
     "find_pl": "autor projekt kontakt wesprzyj author project contact support"},
    {"id": "guide", "icon": "compass", "pl": "Przewodnik po programie", "en": "Program guide", "go": ("overlay", "guide"),
     "find_pl": "pomoc jak używać live tour help how to use"},
    {"id": "settings", "icon": "gear", "pl": "Ustawienia", "en": "Settings", "go": ("side", "settings", None),
     "find_pl": "język motyw powiadomienia autostart skala language notifications"},
]
FIRST = ("perf", "cleanup", "report", "turbo", "g_ram", "settings")          # before anything is typed

TX = {"pl": {"hint": "Czego szukasz? Np. miejsce, głośno, fps, autostart", "set": "Szukaj w Ustawieniach: {q}", "ask": "Zapytaj hck_GPT: {q}",
             "keys": "↑ ↓ wybierz    Enter otwórz    Esc zamknij"},
      "en": {"hint": "What are you looking for? E.g. space, loud, fps, startup", "set": "Search the Settings: {q}", "ask": "Ask hck_GPT: {q}",
             "keys": "↑ ↓ choose    Enter open    Esc close"}}


def _lang() -> str:
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def results(query: str, lang: str = "pl") -> list:
    """[{"icon", "title", "target"}]: places first, then the settings and the chat."""
    other = "pl" if lang == "en" else "en"
    items = [{"title": p[lang], "desc": p["find_pl"], "section": p[other], "icon": p["icon"], "target": p["go"], "id": p["id"]}
             for p in PLACES]
    q = " ".join((query or "").split())
    if not q:
        return [it for k in FIRST for it in items if it["id"] == k]
    tx, out, seen = TX[lang], [], set()
    for it in match(items, q, MOST + 3):
        if it["target"] not in seen:
            seen.add(it["target"])
            out.append(it)
    short = q if len(q) <= 40 else q[:39] + "…"
    return out[:MOST] + [{"id": "in_settings", "icon": "gear", "title": tx["set"].format(q=short), "target": ("settings", q)},
                         {"id": "ask", "icon": "chat", "title": tx["ask"].format(q=short), "target": ("ask", q)}]


def go(win, target) -> None:
    """Open a place. Every kind of target in PLACES has a branch here (tested)."""
    kind = target[0]
    if kind == "side":
        win.sidebar.set_active_page(target[1], target[2])
        win._handle_sidebar_navigation(target[1], target[2])
    elif kind == "tab":
        open_my_pc(win, target[1])
    elif kind == "guide":
        win.open_step_guide(target[1])
    elif kind == "overlay":
        win.current_view = None             # _show_overlay() closes the one that is open
        win._switch_to_page(target[1])
    elif kind == "nav":
        win.gpt_panel._nav_callbacks[target[1]]()
    elif kind == "update":
        win._show_update_dialog(win.root, auto_check=True)
    elif kind == "settings":
        win.sidebar.set_active_page("settings")
        win._handle_sidebar_navigation("settings")
        win.root.after(500, lambda: _type_in_settings(win, target[1]))
    elif kind == "ask":
        win.gpt_panel.ask(target[1])


def open_my_pc(win, tab) -> None:
    """My PC on one of its tabs, also when My PC is open already."""
    win.sidebar.set_active_page("my_pc")
    win._yourpc_initial_tab = tab
    win.current_view = None
    win._switch_to_page("your_pc")


def _type_in_settings(win, text, tries=8) -> None:
    box = getattr(getattr(win, "_settings_page_obj", None), "search", None)
    try:
        if box is not None and box.entry.winfo_exists():
            box.var.set(text)
            box.show()
            box.entry.focus_set()
            box.entry.icursor("end")
            return
    except Exception:
        pass
    if tries:
        win.root.after(200, lambda: _type_in_settings(win, text, tries - 1))


class QuickSearch:
    W = 540

    def __init__(self, win):
        self.win, self.lang, self.hits, self.at, self.rows = win, _lang(), [], 0, []
        root = win.root
        self.box = tk.Frame(root, bg=BG, highlightthickness=1, highlightbackground=EDGE, highlightcolor=EDGE)
        top = tk.Frame(self.box, bg=FIELD)
        top.pack(fill="x", padx=10, pady=(10, 6))
        img = _ic.icon("search", 18, ACCENT, master=root)
        tk.Label(top, image=img, bg=FIELD).pack(side="left", padx=(10, 4), pady=8)
        self.var = tk.StringVar(self.box)
        self.entry = tk.Entry(top, textvariable=self.var, font=(_BODY, 12), bg=FIELD, fg=TEXT, insertbackground=TEXT,
                              relief="flat")
        self.entry.pack(side="left", fill="x", expand=True, padx=(2, 10), ipady=4)
        self.hint = tk.Label(self.entry, text=TX[self.lang]["hint"], font=(_BODY, 10), bg=FIELD, fg="#6c7a91", cursor="xterm")
        self.hint.bind("<Button-1>", lambda e=None: self.entry.focus_set())
        self.list = tk.Frame(self.box, bg=BG)
        self.list.pack(fill="x", padx=10)
        tk.Label(self.box, text=TX[self.lang]["keys"], font=(_BODY, 8), bg=BG, fg="#6c7a91").pack(pady=(6, 8))
        self.entry.bind("<KeyRelease>", self._typed)
        for k, fn in (("<Return>", lambda e=None: self.open(self.at)), ("<Escape>", lambda e=None: self.close()),
                      ("<Down>", lambda e=None: self.move(1)), ("<Up>", lambda e=None: self.move(-1)),
                      ("<Control-k>", lambda e=None: self.close())):
            self.entry.bind(k, fn)
        # a click anywhere else closes it
        self._click = root.bind("<Button-1>", self._outside, add="+")
        self._last = None
        self.show()
        self.box.place(relx=0.5, y=64, anchor="n", width=min(self.W, max(320, root.winfo_width() - 60)))
        self.box.lift()
        self.entry.focus_set()

    def _typed(self, e=None):
        if self.var.get() != self._last:
            self.show()

    def show(self):
        self._last = q = self.var.get()
        if q:
            self.hint.place_forget()
        else:
            self.hint.place(x=0, rely=.5, anchor="w")
        self.hits, self.at = results(q, self.lang), 0
        for w in self.rows:
            w.destroy()
        self.rows = []
        for i, it in enumerate(self.hits):
            r = tk.Frame(self.list, bg=BG, cursor="hand2")
            r.pack(fill="x")
            parts = [tk.Label(r, image=_ic.icon(it["icon"], 20, ACCENT, master=r), bg=BG),
                     tk.Label(r, text=it["title"], font=(_HDR, 10), bg=BG, fg=TEXT, anchor="w")]
            parts[0].pack(side="left", padx=(10, 8), pady=5)
            parts[1].pack(side="left", fill="x", expand=True)
            for w in [r] + parts:
                w.bind("<Enter>", lambda e=None, n=i: self._mark(n))
                w.bind("<ButtonRelease-1>", lambda e=None, n=i: self.open(n))
            self.rows.append(r)
        self._mark(0)

    def _mark(self, n):
        self.at = n
        for i, r in enumerate(self.rows):
            bg = HOT if i == n else BG
            for w in [r] + r.winfo_children():
                w.config(bg=bg)

    def move(self, step):
        if self.rows:
            self._mark((self.at + step) % len(self.rows))
        return "break"

    def open(self, n):
        if 0 <= n < len(self.hits):
            target = self.hits[n]["target"]
            self.close()
            try:
                go(self.win, target)
            except Exception as exc:
                print(f"[search] {target}: {exc}")
        return "break"

    def _outside(self, e=None):
        w = getattr(e, "widget", None)
        while w is not None and not isinstance(w, str):
            if w is self.box or w is getattr(getattr(self.win, "sidebar", None), "_search", None):
                return
            w = getattr(w, "master", None)
        self.close()

    def close(self):
        if self.win._quick_search is self:
            self.win._quick_search = None
        try:
            self.win.root.unbind("<Button-1>", self._click)
        except Exception:
            pass
        try:
            self.box.destroy()
            self.win.root.focus_set()
        except Exception:
            pass
        return "break"


def open_search(win, e=None):
    old = getattr(win, "_quick_search", None)
    if old is not None:
        return old.close()
    win._quick_search = None
    win._quick_search = QuickSearch(win)
    return "break"
