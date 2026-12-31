"""hck_gpt.panel_view - how the hck_GPT panel looks (2026-12-19).

Split from panel.py, which keeps what the panel does. Here: the bar over the
chat, the first screen, the topics, the shape of an answer (answer first,
details on request) and the two places the panel can stand in: along the
bottom, or on the right side with the page beside it.
"""
from __future__ import annotations

import re
import time
import tkinter as tk

from hck_gpt.answer_shape import is_table
from ui.components import app_icons as _ic
from ui.components.gpt_bar import BarButton, MethodCards, TopicsView
from ui.theme import THEME
from utils.fonts import UI as _BODY

# what a link is called on the screen; the marker stays as it is in the answers
LINK_NAMES = {
    "Startup Manager": "Autostart", "Startup": "Autostart", "Cleanup": "Oczyszczanie",
    "Optimization": "Centrum optymalizacji", "Services Manager": "Usługi Windows", "Process Center": "Centrum procesów",
    "Learning Center": "Centrum nauki", "Driver Center": "Centrum sterowników", "Health Report": "Raport zdrowia", "Activity log": "Dziennik aktywności",
    "Fan Control": "Wentylatory", "Settings": "Ustawienia", "Virtual Memory": "Pamięć wirtualna",
    "Virtual Memory help": "Pamięć wirtualna: pomoc", "Windows Security": "Zabezpieczenia Windows",
    "Gaming": "Gry", "Changes": "Lista zmian", "Activity Memory": "Pamięć aktywności", "Components": "Podzespoły",
    "Setup & Drivers": "Sterowniki i start", "In-Game Overlay": "Nakładka w grze",
    "Disabled at startup": "Wyłączone w autostarcie", "Restore point": "Punkt przywracania",
    "Optional features": "Funkcje opcjonalne", "Data viewer": "Podgląd danych", "My PC": "Mój PC",
    "Dashboard": "Panel główny", "Statistics": "Statystyki", "Your Profile": "Twój profil",
    "Stability Tests": "Testy stabilności", "Guide": "Przewodnik", "RAM guide": "Poradnik z odhaczaniem: RAM",
    "CPU guide": "Poradnik z odhaczaniem: procesor", "GPU guide": "Poradnik z odhaczaniem: karta",
    "Disk guide": "Poradnik z odhaczaniem: dysk", "XMP guide": "Poradnik z odhaczaniem: XMP",
    "Printers": "Drukarki", "Camera access": "Dostęp do kamery", "Microphone access": "Dostęp do mikrofonu",
    "Step guides": "Centrum kroków optymalizacyjnych", "Sound": "Dźwięk", "Display": "Ekran", "Check online": "Sprawdź online",
}
_EN = {"Step guides": "Optimization steps center", "RAM guide": "Checklist: RAM", "CPU guide": "Checklist: processor", "GPU guide": "Checklist: graphics card",
       "Disk guide": "Checklist: disk", "XMP guide": "Checklist: XMP"}


def link_text(name: str, lang: str) -> str:
    said = _EN.get(name, name) if lang == "en" else LINK_NAMES.get(name, name)
    return said + "\u00a0›"          # the sign never wraps alone


_LABEL = re.compile(r"^(\s*(?:[^\s:]+ ?){1,4}:) {2,}(?=\S)")


class PanelView:
    """Mixed into HCKGPTPanel."""

    DOCK_W = 440

    # ── the bar ──────────────────────────────────────────────────────────────
    def _build_bar(self):
        L, bg = self._L, THEME["bg_panel"]
        bar = self._control_bar = tk.Frame(self.chat, bg=bg)
        bar.pack(fill="x", padx=10, pady=(8, 4))
        self._bar_top = tk.Frame(bar, bg=bg)
        self._bar_top.pack(fill="x")
        self._bar_low = tk.Frame(bar, bg=bg)
        self._talk_btn = BarButton(self._bar_top, "chat", self._bar_text("talk"), self._show_chat)
        self._topics_btn = BarButton(self._bar_top, "compass", self._bar_text("topics"), self._show_topics)
        self._back_btn = BarButton(self._bar_top, "back", self._bar_text("back"), self._show_chat)
        self._in_topics = False
        self._talk_btn.set(on=True)
        # right side, always on the top row
        self.expand_btn = BarButton(self._bar_top, "dock", self._bar_text("grow"), self._toggle_maximize,
                                    tip=self._bar_text("grow_tip"))
        # a higher chat and back: the sign alone, beside "On the side"
        self.tall_btn = BarButton(self._bar_top, "expand", self._bar_text("tall_tip"), self._toggle_tall, words=False)
        self._clear_btn = BarButton(self._bar_top, "trash", self._bar_text("clear"), self._clear_chat_button,
                                    words=False)
        self._lang_btn = BarButton(self._bar_top, "globe", self._bar_text("lang"), self._show_language_popup,
                                   words=False)
        self._acts = {}
        self._bar_place(False)

    _ACTS = (("_opt_btn", "bolt", "optimize"),
             ("_service_btn", "", "services"),
             ("_report_btn", "", "today"),
             ("_rec_btn", "rec", "record"))

    def _bar_place(self, docked: bool):
        """The four actions stand on the top row, or on their own when the
        panel is narrow. While questions are picked there is only the way back
        and the topics, in one line."""
        v = getattr(self, "_topics_view", None)
        for w in (self._talk_btn, self._topics_btn, self._back_btn, self.expand_btn, self.tall_btn, self._clear_btn, self._lang_btn,
                  self._bar_low, *([v.row] if v is not None else ())):
            w.pack_forget()
        if self._in_topics and v is not None:
            for b in self._acts.values():
                b.pack_forget()
            self._back_btn.pack(side="left", padx=(0, 5 if docked else 12))
            if docked:
                self._bar_low.pack(fill="x", pady=(6, 0))
            v.row.pack(in_=self._bar_low if docked else self._bar_top, side="left", fill="x", expand=True)
            v.row.lift()
            return
        self.expand_btn.pack(side="right")
        if not docked:                        # on the side it has the whole height already
            self.tall_btn.pack(side="right", padx=(0, 5))
        self._clear_btn.pack(side="right", padx=(0, 5))
        self._lang_btn.pack(side="right", padx=(0, 5))
        self._talk_btn.pack(side="left", padx=(0, 5))
        self._topics_btn.pack(side="left", padx=(0, 5))
        old = list(self._acts.values())
        host = self._bar_low if docked else self._bar_top
        for n, (attr, icon, key) in enumerate(self._ACTS):
            b = BarButton(host, icon, self._bar_text(key), getattr(self, "_act_" + key),
                          tip=self._bar_text(key + "_tip"), size=8 if docked else 9)
            b.pack(side="left", padx=((14 if n == 0 and not docked else 0), 4 if docked else 5))
            self._acts[key] = b
            setattr(self, attr, b)
        for b in old:
            b.destroy()
        if docked:
            self._bar_low.pack(fill="x", pady=(6, 0))
        self.expand_btn.set(text=self._bar_text("shrink" if docked else "grow"), words=not docked,
                            icon="undock" if docked else "dock",
                            tip=self._bar_text("shrink_tip" if docked else "grow_tip"))

    def _act_optimize(self):
        """A choice of methods (hck_gpt/optimize_menu.py); the complete guide is
        one of its buttons."""
        self._show_chat()
        if not getattr(self, "_answer_pending", False):
            self.ask(self._L("Optymalizacja", "Optimization"))

    def _act_services(self):
        self._show_chat()
        self._start_service_setup()

    def _act_today(self):
        self._show_chat()
        self._run_today_report()

    def _act_record(self):
        self._show_chat()
        self._toggle_recording()

    def _bar_language(self):
        for b, key in ((self._talk_btn, "talk"), (self._topics_btn, "topics"), (self._clear_btn, "clear"),
                       (self._lang_btn, "lang"), (self._back_btn, "back"),
                       (self.tall_btn, "low_tip" if self._tall else "tall_tip")):
            b.set(text=self._bar_text(key))
        if getattr(self, "_topics_view", None) is not None:
            self._topics_view.destroy()
            self._topics_view = None
        if self._in_topics:
            self._show_topics()
        else:
            self._bar_place(self.docked)
        self.send_btn.config(text=self._bar_text("send"))
        self._refresh_chips()

    # ── topics ───────────────────────────────────────────────────────────────
    def _show_topics(self, tid: str = None):
        v = getattr(self, "_topics_view", None)
        if v is None:
            v = self._topics_view = TopicsView(self.chat, self._ui_lang, self._ask_topic, THEME["bg_panel"],
                                               self._control_bar)
        v.set_recent(getattr(self, "_asked", []))
        self._in_topics = True
        self._bar_place(self.docked)
        v.place(in_=self._log_container, x=0, y=0, relwidth=1.0, relheight=1.0)
        v.lift()
        v.update_idletasks()
        v.show(tid or v.chosen or "speed")

    def _show_chat(self):
        v = getattr(self, "_topics_view", None)
        if v is not None:
            v.place_forget()
        if self._in_topics:
            self._in_topics = False
            self._bar_place(self.docked)

    def _ask_topic(self, q: str):
        self._show_chat()
        self.ask(q)

    def _remember_question(self, q: str):
        asked = getattr(self, "_asked", [])
        self._asked = ([q] + [x for x in asked if x.lower() != q.lower()])[:9]

    # ── the first screen ─────────────────────────────────────────────────────
    def _welcome(self):
        """The greeting, the last two days as a chart, and one line about them
        (hck_gpt/greeting.py)."""
        self._brand_badge_once = False
        self._last_greeting_session = time.time()
        self._greet_no = no = getattr(self, "_greet_no", 0) + 1
        self._talked = False
        from hck_gpt.greeting import compose
        from ui import bg as _bg_ui

        def show(d):
            if no == self._greet_no and not self._talked:      # nobody asked anything in the meantime
                self._greet(d)
        _bg_ui.run(self.log, lambda l=self._ui_lang: compose(l), show, name="hck_gpt-hello")

    def _greet(self, d: dict):
        from hck_gpt.greeting import SLICE, SPAN
        from ui.components.two_days import TwoDays
        log = self.log
        self.add_message("hck_GPT: " + d["hello"])
        if not d["points"]:
            return
        self._days = TwoDays(log, d, self._ui_lang, SPAN, SLICE)
        self._days.bind("<MouseWheel>", lambda e=None: e and log.yview_scroll(-1 if e.delta > 0 else 1, "units"))
        log.config(state="normal")
        log.window_create("end", window=self._days, padx=22, pady=4)
        log.insert("end", "\n")
        log.config(state="disabled")
        self._fit_cards()
        self.add_message("  " + d["about"])
        log.yview("1.0")

    def _greet_again(self):
        """Opened after a longer while and nobody has talked yet: a fresh one."""
        if not getattr(self, "_talked", False) and time.time() - self._last_greeting_session > 1800:
            self.clear_chat()
            self._welcome()

    def _method_cards(self):
        """The line §METHODS of an answer, drawn."""
        from hck_gpt import optimize_menu as om
        log, n = self.log, 1 if self._ui_lang == "en" else 0

        def open_(link):
            cb = self._nav_callbacks.get(link)
            if cb:
                self._nav_and_fold(cb)
        row = self._cards = MethodCards(log, om.last("en" if n else "pl"), (("steps", om.ALL_STEPS[n]), ("chat", om.MORE[n])), om.ADVANCED[n],
                                        open_, self.ask)
        log.config(state="normal")
        log.window_create("end", window=row, padx=22, pady=4)
        log.insert("end", "\n")
        log.config(state="disabled")
        self._fit_cards()

    def _fit_cards(self):
        row = getattr(self, "_cards", None)
        try:
            if row is not None and row.winfo_exists():
                row.lay(max(200, min(980, self.log.winfo_width() - 60)))
            days = getattr(self, "_days", None)
            if days is not None and days.winfo_exists() and self.log.winfo_width() > 100:
                days.lay(max(240, min(1100, self.log.winfo_width() - 60)), max(118, min(190, self.log.winfo_height() - 84)))
        except tk.TclError:
            pass

    # ── one line of the chat ─────────────────────────────────────────────────
    def _style_log(self):
        log, text = self.log, THEME["text"]
        log.config(font=(_BODY, 10), spacing1=1, spacing3=1, tabs=("150", "300", "450"), padx=4)
        log.tag_configure("mono", font=("Consolas", 10))
        log.tag_configure("said", foreground="#ffe4e8", background="#3a1220", font=(_BODY, 10, "bold"),
                          justify="right", rmargin=10, lmargin1=80, lmargin2=80, spacing1=8, spacing3=6)
        log.tag_configure("when", foreground="#64748b", font=(_BODY, 8), justify="right", rmargin=10)
        # what follows the sign stands under the text, not under the sign
        for n in range(4):
            log.tag_configure(f"in{n}", lmargin1=24 + 14 * n, lmargin2=24 + 14 * n)
        log.tag_configure("first", lmargin2=24)
        log.tag_configure("more", foreground="#fda4af", font=(_BODY, 9, "bold"), spacing1=4, spacing3=2, lmargin1=24)
        for tag in ("step_card", "note_card"):
            log.tag_configure(tag, font=(_BODY, 10, "bold"))
        log.tag_configure("source_note", font=(_BODY, 9, "bold"))
        for tag in ("step_card", "note_card", "source_note", "verdict_ok", "verdict_warn", "fact_card"):
            log.tag_configure(tag, lmargin1=24, lmargin2=32, rmargin=12,
                              lmargincolor=log.tag_cget(tag, "background"))
        log.bind("<Configure>", lambda e=None: self._fit_cards(), add="+")

    def _line(self, msg: str, first: bool = False) -> tuple:
        """(text, tags): a table keeps equal letters, the rest reads as text;
        "Model:    7.9 GB" lines up on a tab."""
        if is_table(msg):
            return msg, ("mono",)
        said = _LABEL.sub(lambda m: m.group(1) + "\t", msg)
        if first:
            return said, ("first",)
        bare = said.lstrip(" ")
        return bare, (f"in{min(3, max(0, (len(said) - len(bare) - 1) // 2))}",)

    def _mark(self):
        """The small sign in front of an answer; one picture for all."""
        img = _ic.sheen("chat", 15, self.log)
        if img is not None:
            self.log.image_create("end", image=img, padx=3)
        else:
            self.log.insert("end", "● ", ("accent",))

    # ── an answer: what matters first ────────────────────────────────────────
    def _show_more(self, rest: list, upto: int):
        """The rest of an answer under one line that opens it."""
        n, self._folds = getattr(self, "_folds", 0), getattr(self, "_folds", 0) + 1
        tag, key = f"fold_{n}", f"more_{n}"
        log = self.log
        shut = self._L(f"▾ Pokaż więcej ({upto})", f"▾ Show more ({upto})")
        open_ = self._L("▴ Zwiń", "▴ Show less")
        log.config(state="normal")
        log.insert("end", shut + "\n", ("more", key))
        start = log.index("end - 1c")
        log.config(state="disabled")
        for line in rest:
            self.add_message(line)
        log.config(state="normal")
        log.tag_configure(tag, elide=True)
        log.tag_add(tag, start, "end - 1c")
        log.config(state="disabled")
        state = {"shut": True}

        def flip(e=None):
            state["shut"] = not state["shut"]
            a, b = log.tag_ranges(key)[:2]
            log.config(state="normal")
            log.delete(a, f"{b} - 1c")
            log.insert(a, shut if state["shut"] else open_, ("more", key))
            log.config(state="disabled")
            log.tag_configure(tag, elide=state["shut"])
            if not state["shut"]:
                log.see(log.index(f"{a} + 4 lines"))
            return "break"
        log.tag_bind(key, "<Button-1>", flip)
        log.tag_bind(key, "<Enter>", lambda e=None: log.config(cursor="hand2"))
        log.tag_bind(key, "<Leave>", lambda e=None: log.config(cursor=""))

    def _scroll_to_answer(self, start):
        """A long answer is read from its start, so it stays at the top."""
        log = self.log
        try:
            log.update_idletasks()
            tall = log.count(start, "end", "update", "ypixels")
            tall = tall[0] if isinstance(tall, tuple) else tall
            if tall and tall > log.winfo_height():
                log.yview(start)
            else:
                log.see("end")
        except (tk.TclError, TypeError):
            log.see("end")

    # ── where the panel stands ───────────────────────────────────────────────
    @property
    def docked(self) -> bool:
        return self.current_mode == "maximized" and self.on_dock is not None and self.is_open

    def _toggle_tall(self):
        """The chat along the bottom: higher, and back."""
        if self.docked or self.animating:
            return
        before = self.frame.winfo_height()
        self._set_tall(not self._tall)
        self._save_place(tall=self._tall)
        if self.is_open:
            self._animate(before, min(self.total_h, self.parent.winfo_height() - 8), 160,
                          on_end=lambda: (self._fit_cards(), self.log.see("end") if self._talked else self.log.yview("1.0")))

    def _set_tall(self, on: bool):
        self._tall = bool(on)
        self.total_h = self.collapsed_h + self._eff_expanded_h()
        self.tall_btn.set(icon="shrink" if on else "expand", text=self._bar_text("low_tip" if on else "tall_tip"))

    def _dock_now(self, on: bool):
        """Move between the bottom and the right side, at once."""
        if self.after_id:
            try:
                self.frame.after_cancel(self.after_id)
            except Exception:
                pass
            self.after_id = None
        self.animating = False
        w = self.on_dock(on)
        self.frame.place_forget()
        if on:
            self.width = int(w or self.DOCK_W)
            self.frame.place(in_=self.host, relx=1.0, x=0, y=0, anchor="ne", width=self.width, relheight=1.0)
            self._edge.place(x=0, y=0, width=1, relheight=1.0)
            self._edge.lift()
        else:
            self._edge.place_forget()
            self.frame.place(in_=self.parent, relx=0, x=0, anchor="nw", relheight=0, y=0, width=10, height=10)
            self.width = max(120, self.parent.winfo_width())
        self._bar_place(on)
        self._reposition_banner_items()
        self.banner.itemconfig(self.banner_arrow, text="▶" if on else ("▲" if self.is_open else "▼"))
        self._on_resize()
        self.frame.after_idle(self._refresh_chips)
        self.frame.after(60, lambda: self.log.see("end"))
