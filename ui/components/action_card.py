"""
Action card  -  hck_GPT proposes, the user decides (2026-11-22)

A small window next to the chat: what the program is (known to PC Workman,
signed, or unverified on a different background), what hck_GPT proposes and
why, and three buttons: agree, not now, tell me more. A calm banner at the
bottom says what was proposed and that every decision stays on the list of
changes with UNDO. After "agree" the same card shows the result and an UNDO
button right there. Logic: core/gpt_actions.py.
"""
from __future__ import annotations

import threading
import tkinter as tk

from utils.fonts import UI as _BODY, HDR as _HDR

BG = "#0f1117"
PANEL = "#151a24"
UNVER = "#2a1f0b"          # unverified program: warm, different background
TEXT = "#e5e7eb"
MUTED = "#8a97ab"
GREEN = "#22c55e"
AMBER = "#fbbf24"
RED = "#ef4444"
VIOLET = "#a78bfa"
BANNER = "#0f2a2e"         # calm teal
BANNER_FG = "#99f6e4"

_OPEN = {"w": None}


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def open_card(root, kind: str, target: str, on_done=None, on_more=None, on_history=None):
    """Open (or replace) the card. on_done(text) gets a line for the chat."""
    if _OPEN["w"] is not None:
        try:
            _OPEN["w"].destroy()
        except Exception:
            pass
        _OPEN["w"] = None
    return ActionCard(root, kind, target, on_done, on_more, on_history)


class ActionCard:
    W = 470

    def __init__(self, root, kind, target, on_done=None, on_more=None, on_history=None):
        from core import gpt_actions
        self.ga = gpt_actions
        self.lang = _lang()
        self.on_done, self.on_more, self.on_history = on_done, on_more, on_history
        self.w = tk.Toplevel(root)
        _OPEN["w"] = self.w
        self.w.title("hck_GPT")
        self.w.configure(bg=BG)
        self.w.resizable(False, False)
        self.w.attributes("-topmost", True)
        try:
            rx, ry = root.winfo_rootx(), root.winfo_rooty()
            rw, rh = root.winfo_width(), root.winfo_height()
            self.w.geometry(f"+{rx + max(20, rw - self.W - 40)}+{ry + max(40, rh - 520)}")
        except Exception:
            pass
        self.body = tk.Frame(self.w, bg=BG)
        self.body.pack(fill="both", expand=True)
        self._loading()
        box = {}

        def _work():
            try:
                box["p"] = gpt_actions.propose(kind, target)
            except Exception:
                box["p"] = None
        threading.Thread(target=_work, daemon=True, name="action-card").start()
        self._wait(box)

    def _t(self, pl, en):
        return en if self.lang == "en" else pl

    def _clear(self):
        for c in self.body.winfo_children():
            c.destroy()

    def _loading(self):
        tk.Label(self.body, text=self._t("hck_GPT sprawdza program…", "hck_GPT is checking the program…"),
                 font=(_BODY, 10), bg=BG, fg=MUTED, padx=20, pady=30, width=46).pack()

    def _wait(self, box):
        try:
            if not self.w.winfo_exists():
                return
        except Exception:
            return
        if "p" not in box:
            self.w.after(120, lambda: self._wait(box))
            return
        self.p = box["p"]
        self._draw()

    # ── the proposal ──────────────────────────────────────────────────────────
    def _verb(self):
        return {"startup": self._t("wyłączenie z autostartu", "turning off at startup"),
                "service": self._t("ustawienie usługi na ręczny start", "setting the service to manual start"),
                "power": self._t("zmianę planu zasilania", "switching the power plan")}[self.p["kind"]]

    def _draw(self):
        _t = self._t
        self._clear()
        p = self.p
        if p is None:
            tk.Label(self.body, text=_t("Nie znalazłem tego wpisu. Mógł zniknąć albo zmienić nazwę.",
                                        "I could not find that entry. It may be gone or renamed."),
                     font=(_BODY, 10), bg=BG, fg=TEXT, wraplength=self.W - 40, padx=20, pady=24).pack()
            self._buttons_close()
            return
        info = p.get("info") or {}
        verified = info.get("verified", True) if p["kind"] == "startup" else True
        card_bg = PANEL if verified else UNVER

        head = tk.Frame(self.body, bg=BG)
        head.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(head, text=_t("hck_GPT PROPONUJE", "hck_GPT SUGGESTS"), font=(_BODY, 8, "bold"),
                 bg=BG, fg=VIOLET).pack(anchor="w")
        tk.Label(head, text=p["label"][:48], font=(_HDR, 14, "bold"), bg=BG, fg=TEXT, anchor="w").pack(anchor="w")

        box = tk.Frame(self.body, bg=card_bg, highlightthickness=1,
                       highlightbackground="#1f2937" if verified else "#78350f")
        box.pack(fill="x", padx=16)
        inner = tk.Frame(box, bg=card_bg)
        inner.pack(fill="x", padx=12, pady=10)

        def line(text, fg=TEXT, bold=False, size=9):
            tk.Label(inner, text=text, font=(_BODY, size, "bold" if bold else "normal"), bg=card_bg, fg=fg,
                     anchor="w", justify="left", wraplength=self.W - 70).pack(fill="x", pady=1)

        if p["kind"] == "startup":
            if verified:
                who = info.get("publisher") or info.get("vendor") or ""
                badge = (_t("✓ Zweryfikowany", "✓ Verified")
                         + (f": {who}" if who else "")
                         + (_t(", podpis cyfrowy ważny", ", valid digital signature") if info.get("signature") == "Valid" else
                            _t(", w bazie PC Workman", ", in PC Workman's library")))
                line(badge, GREEN, True, 8)
            else:
                line(_t("⚠ Niezweryfikowany: brak w bazie PC Workman i brak ważnego podpisu.",
                        "⚠ Unverified: not in PC Workman's library and no valid signature."), AMBER, True, 8)
                if info.get("publisher"):
                    line(_t(f"Plik podaje firmę: {info['publisher']}", f"The file names a company: {info['publisher']}"), MUTED, size=8)
                line(_t("Decyzja jest Twoja: możesz go wyłączyć albo zapytać o więcej.",
                        "The decision is yours: turn it off, or ask for more."), MUTED, size=8)
            desc = info.get("description") or p.get("desc") or ""
            if desc:
                line(desc)
            imp = {"high": _t("duży", "high"), "medium": _t("średni", "medium"), "low": _t("mały", "low")}.get(p.get("impact"), "?")
            line(_t(f"Wpływ na start Windows: {imp}.", f"Effect on Windows start: {imp}."), MUTED, size=8)
            if info.get("path"):
                line(info["path"], "#64748b", size=7)
            if not p.get("enabled", True):
                line(_t("Ten wpis jest już wyłączony.", "This entry is already off."), AMBER, True)
            else:
                line(_t("Propozycja: wyłączyć z autostartu. Program nie ruszy sam z Windows; uruchomisz go, kiedy "
                        "zechcesz. Zmiana działa od następnego startu i da się ją cofnąć.",
                        "Suggestion: turn it off at startup. It will not start with Windows; you start it when you "
                        "want. The change works from the next start and can be undone."), VIOLET)
        elif p["kind"] == "power":
            frm = (p.get("from") or {}).get("name", "?")
            line(_t(f"Teraz aktywny: {frm}.", f"Active now: {frm}."))
            if not p.get("enabled", True):
                line(_t("Ten plan jest już aktywny.", "This plan is already active."), AMBER, True)
            else:
                line(_t(f"Propozycja: przełączyć na „{p['label']}”. Wyższa wydajność trzyma wyższe zegary kosztem "
                        f"prądu i ciepła. UNDO wraca do „{frm}”.",
                        f"Suggestion: switch to \"{p['label']}\". Higher performance keeps clocks higher at the cost "
                        f"of power and heat. UNDO goes back to \"{frm}\"."), VIOLET)
        else:
            st = p.get("state") or {}
            start = {"auto": _t("automatyczny", "automatic"), "delayed-auto": _t("automatyczny (opóźniony)", "automatic (delayed)"),
                     "demand": _t("ręczny", "manual"), "disabled": _t("wyłączony", "disabled")}.get(st.get("start"), "?")
            line(_t(f"Usługa: {p['target']}. Typ startu: {start}, {'działa' if st.get('running') else 'nie działa'}.",
                    f"Service: {p['target']}. Start type: {start}, {'running' if st.get('running') else 'stopped'}."))
            line(_t("Propozycja: ustawić na ręczny i zatrzymać. Windows uruchomi ją sam, gdy będzie potrzebna. "
                    "UNDO przywraca dokładnie poprzedni typ startu.",
                    "Suggestion: set to manual and stop it. Windows starts it when it is needed. "
                    "UNDO restores exactly the previous start type."), VIOLET)

        self.admin_block = p.get("needs_admin") and not self.ga._backend.is_admin()
        if self.admin_block:
            tk.Label(self.body, text=_t("Ta zmiana wymaga uruchomienia PC Workman jako administrator.",
                                        "This change needs PC Workman running as administrator."),
                     font=(_BODY, 8), bg=BG, fg=AMBER, wraplength=self.W - 40, justify="left").pack(fill="x", padx=16, pady=(6, 0))
            from ui.components import admin_button
            ab = admin_button.add(self.body, "services_manager" if p.get("kind") == "service" else "startup_manager")
            if ab is not None:
                ab.pack(anchor="w", padx=16, pady=(6, 0))

        # The Store version cannot change a registry startup entry: Windows keeps
        # the package's registry writes private. Say so, and open Windows' own
        # switch instead of an "I agree" that would change nothing (2026-11-30).
        store_block = bool(p.get("store_blocked"))
        if store_block:
            tk.Label(self.body, text=_t(
                "W wersji ze Sklepu Windows nie pozwala aplikacji zmienić tego wpisu autostartu. "
                "Wyłączysz go jednym kliknięciem w Menedżerze zadań, na karcie Aplikacje autostartu.",
                "In the Store version Windows does not let an app change this startup entry. "
                "You turn it off with one click in Task Manager, on the Startup apps tab."),
                     font=(_BODY, 8), bg=BG, fg=AMBER, wraplength=self.W - 40, justify="left").pack(fill="x", padx=16, pady=(6, 0))

        btns = tk.Frame(self.body, bg=BG)
        btns.pack(fill="x", padx=16, pady=10)
        can = p.get("enabled", True) and not self.admin_block and not store_block
        if store_block:
            def _open_tm():
                try:
                    from utils.install_kind import open_task_manager_startup
                    open_task_manager_startup()
                except Exception:
                    pass
            self._btn(btns, _t("Otwórz autostart Windows", "Open Windows startup apps"), GREEN, "#06210f",
                      _open_tm).pack(side="left")
        else:
            self._btn(btns, _t("Zgadzam się", "I agree"), GREEN if can else "#374151", "#06210f" if can else MUTED,
                      self._agree if can else None).pack(side="left")
        self._btn(btns, _t("Nie teraz", "Not now"), "#1f2937", TEXT, self._close).pack(side="left", padx=6)
        if self.on_more:
            self._btn(btns, _t("Opowiedz więcej", "Tell me more"), "#1f2937", VIOLET, self._more).pack(side="left")
        self._banner(_t(f"hck_GPT zaproponował {self._verb()}: {p['label']}",
                        f"hck_GPT proposed {self._verb()}: {p['label']}"))

    def _btn(self, parent, text, bg, fg, cmd):
        b = tk.Label(parent, text=text, font=(_BODY, 9, "bold"), bg=bg, fg=fg, padx=12, pady=5,
                     cursor="hand2" if cmd else "arrow")
        if cmd:
            b.bind("<Button-1>", lambda e=None: cmd())
        return b

    def _banner(self, first):
        _t = self._t
        bn = tk.Frame(self.body, bg=BANNER)
        bn.pack(fill="x", side="bottom")
        tk.Label(bn, text=first, font=(_BODY, 9, "bold"), bg=BANNER, fg=TEXT, anchor="w",
                 wraplength=self.W - 30, justify="left").pack(fill="x", padx=14, pady=(8, 0))
        tk.Label(bn, text=_t("Każda decyzja zostaje na liście zmian i zawsze czeka przy niej przycisk UNDO.",
                             "Every decision stays on the list of changes, always with an UNDO button."),
                 font=(_BODY, 8), bg=BANNER, fg=BANNER_FG, anchor="w", wraplength=self.W - 30,
                 justify="left").pack(fill="x", padx=14, pady=(2, 8))

    def _buttons_close(self):
        b = tk.Frame(self.body, bg=BG)
        b.pack(fill="x", padx=16, pady=(0, 14))
        self._btn(b, "OK", "#1f2937", TEXT, self._close).pack(side="right")

    # ── decisions ─────────────────────────────────────────────────────────────
    def _agree(self):
        _t = self._t
        self._clear()
        self._loading()
        box = {}

        def _work():
            try:
                box["r"] = self.ga.apply(self.p)
            except Exception as e:
                box["r"] = {"status": "failed", "error": str(e)}
        threading.Thread(target=_work, daemon=True, name="action-apply").start()

        def _poll():
            try:
                if not self.w.winfo_exists():
                    return
            except Exception:
                return
            if "r" not in box:
                self.w.after(120, _poll)
                return
            self._result(box["r"])
        _poll()

    def _result(self, rec):
        _t = self._t
        self._clear()
        ok = rec.get("status") == "applied"
        self.rec = rec
        tk.Label(self.body, text=("✓ " + _t("Zrobione", "Done")) if ok else ("✗ " + _t("Nie udało się", "It did not work")),
                 font=(_HDR, 14, "bold"), bg=BG, fg=GREEN if ok else RED).pack(anchor="w", padx=16, pady=(16, 4))
        if ok:
            msg = {"startup": _t(f"{rec['label']} nie ruszy już sam z Windows (od następnego startu).",
                                 f"{rec['label']} will no longer start with Windows (from the next start)."),
                   "service": _t(f"Usługa {rec['label']} jest na ręcznym starcie i zatrzymana.",
                                 f"The service {rec['label']} is on manual start and stopped."),
                   "power": _t(f"Aktywny plan zasilania: {rec['label']}.", f"Active power plan: {rec['label']}.")}[rec["kind"]]
        else:
            msg = _t("Windows nie pozwolił na zmianę. Uruchom PC Workman jako administrator i spróbuj ponownie.",
                     "Windows did not allow the change. Run PC Workman as administrator and try again.") \
                if rec.get("error") == "admin" else _t(
                    "W wersji ze Sklepu Windows nie pozwala aplikacji zmienić tego wpisu. Nic nie zostało zmienione: "
                    "wyłącz go w Menedżerze zadań, na karcie Aplikacje autostartu.",
                    "In the Store version Windows does not let an app change this entry. Nothing was changed: "
                    "turn it off in Task Manager, on the Startup apps tab.") \
                if rec.get("error") == "store" else _t("Zmiana się nie zapisała. Nic nie zostało zmienione.",
                                                       "The change was not saved. Nothing was changed.")
        tk.Label(self.body, text=msg, font=(_BODY, 9), bg=BG, fg=TEXT, wraplength=self.W - 40,
                 justify="left").pack(fill="x", padx=16)
        btns = tk.Frame(self.body, bg=BG)
        btns.pack(fill="x", padx=16, pady=12)
        if ok:
            self._btn(btns, "UNDO", RED, "#ffffff", self._undo).pack(side="left")
            if self.on_history:
                self._btn(btns, _t("Lista zmian", "List of changes"), "#1f2937", VIOLET,
                          lambda: (self.on_history(), self._close())).pack(side="left", padx=6)
        self._btn(btns, _t("Zamknij", "Close"), "#1f2937", TEXT, self._close).pack(side="right")
        self._banner(_t("Zapisane na liście zmian: data, co, i przycisk UNDO.",
                        "Saved on the list of changes: the date, what, and an UNDO button."))
        if self.on_done:
            try:
                self.on_done(rec)
            except Exception:
                pass

    def _undo(self):
        """Off the UI thread: a service may need seconds to start again."""
        self._clear()
        tk.Label(self.body, text=self._t("Cofam…", "Undoing…"), font=(_BODY, 10), bg=BG, fg=MUTED,
                 padx=20, pady=30, width=46).pack()
        from ui import bg as _bg
        rid = self.rec["id"]
        _bg.run(self.w, lambda: self.ga.undo(rid), self._undone, lambda _e: self._undone(False), name="action-undo")

    def _undone(self, ok):
        _t = self._t
        self._clear()
        tk.Label(self.body, text=("↶ " + _t("Cofnięte", "Undone")) if ok else _t("Nie udało się cofnąć", "Could not undo"),
                 font=(_HDR, 14, "bold"), bg=BG, fg=VIOLET if ok else RED).pack(anchor="w", padx=16, pady=(16, 4))
        tk.Label(self.body, text=_t("Stan sprzed zmiany wrócił. Na liście zmian zostaje ślad z datą.",
                                    "The state before the change is back. The list of changes keeps a dated note.")
                 if ok else _t("Spróbuj z listy zmian albo jako administrator.", "Try from the list of changes or as administrator."),
                 font=(_BODY, 9), bg=BG, fg=TEXT, wraplength=self.W - 40, justify="left").pack(fill="x", padx=16)
        self._buttons_close()

    def _more(self):
        if self.on_more and self.p:
            self.on_more(self.p)
        self._close()

    def _close(self):
        _OPEN["w"] = None
        try:
            self.w.destroy()
        except Exception:
            pass
