"""
Data viewer  -  what PC Workman keeps, raw (2026-11-22)

Settings › Data and privacy › "Data viewer". One window, categories on the
left, the raw content on the right, and "see the .json file" next to each:

  hck_GPT › Approved suggestions   the decisions with UNDO (opens the list of changes)
  hck_GPT › Chat history           every question and answer kept locally, with CLEANUP
  hck_GPT › Its own messages       what hck_GPT said by itself, with CLEANUP
  Learning                         the learned temperature normals per workload
  Activity Memory                  the history database: tables, rows, size
  Startup                          every entry that is off, however it was switched off
  Data files                       every file in data/cache with its size

CLEANUP empties a log file after a confirmation; the count drops to 0.
Nothing else here changes anything.
"""
from __future__ import annotations

import json
import os
import time
import tkinter as tk
from tkinter import messagebox

from utils.fonts import UI as _BODY, MONO as _MONO
from utils.win_tools import win_tool

BG = "#0a0e14"
SIDE = "#0f141c"
PANEL = "#111722"
TEXT = "#e5e7eb"
MUTED = "#8a97ab"
VIOLET = "#a78bfa"
RED = "#dc2626"
GREEN = "#22c55e"

_WIN = {"w": None}


def _lang():
    try:
        from utils.i18n import get_lang
        return "en" if get_lang() == "en" else "pl"
    except Exception:
        return "pl"


def _app_dir():
    try:
        from utils.paths import APP_DIR
        return APP_DIR
    except Exception:
        return os.getcwd()


def _logs():
    try:
        from utils.paths import log_dir
        return log_dir()
    except Exception:
        return os.path.join(_app_dir(), "data", "logs")


def chat_log_path() -> str:
    return os.path.join(_logs(), "hck_gpt_chat.jsonl")


def proactive_log_path() -> str:
    return os.path.join(_logs(), "hck_gpt_proactive.jsonl")


def count_lines(path: str) -> int:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return sum(1 for ln in f if ln.strip())
    except OSError:
        return 0


def cleanup_log(path: str) -> bool:
    """Empty one log file (the file stays, so writers keep appending)."""
    try:
        if os.path.exists(path):
            with open(path, "w", encoding="utf-8"):
                pass
        return True
    except OSError:
        return False


def _tail(path: str, n: int = 40) -> list:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = [ln for ln in f if ln.strip()]
    except OSError:
        return []
    out = []
    for ln in lines[-n:]:
        try:
            out.append(json.loads(ln))
        except Exception:
            out.append({"raw": ln.strip()})
    return out


def show_in_explorer(path: str) -> None:
    try:
        import subprocess
        if os.path.exists(path):
            subprocess.Popen([win_tool("explorer"), "/select,", path])
        elif os.path.isdir(os.path.dirname(path)):
            os.startfile(os.path.dirname(path))
    except Exception:
        pass


def open_viewer(root, section: str = "chat"):
    if _WIN["w"] is not None:
        try:
            _WIN["w"].lift()
            _WIN["obj"].show(section)
            return _WIN["obj"]
        except Exception:
            _WIN["w"] = None
    return DataViewer(root, section)


class DataViewer:
    def __init__(self, root, section="chat"):
        L = _lang()
        self._t = lambda pl, en: en if L == "en" else pl  # noqa: E731
        _t = self._t
        self.root = root
        self.w = tk.Toplevel(root)
        _WIN["w"], _WIN["obj"] = self.w, self
        self.w.title(_t("Podgląd danych", "Data viewer"))
        self.w.configure(bg=BG)
        self.w.geometry("940x600")
        self.w.protocol("WM_DELETE_WINDOW", self._close)
        side = tk.Frame(self.w, bg=SIDE, width=230)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Label(side, text=_t("PODGLĄD DANYCH", "DATA VIEWER"), font=(_MONO, 10, "bold"), bg=SIDE, fg=VIOLET,
                 anchor="w").pack(fill="x", padx=14, pady=(14, 2))
        tk.Label(side, text=_t("Surowo: to, co PC Workman trzyma na tym komputerze.",
                               "Raw: what PC Workman keeps on this PC."),
                 font=(_BODY, 8), bg=SIDE, fg=MUTED, anchor="w", justify="left", wraplength=200).pack(fill="x", padx=14, pady=(0, 10))
        self.items = {}
        for key, group, label in (
                ("gpt", "hck_GPT", _t("Zatwierdzone sugestie", "Approved suggestions")),
                ("chat", "hck_GPT", _t("Lokalna historia czatu", "Local chat history")),
                ("proactive", "hck_GPT", _t("Komunikaty hck_GPT", "hck_GPT's own messages")),
                ("learning", _t("Nauka", "Learning"), _t("Normy temperatur", "Temperature normals")),
                ("db", "Activity Memory", _t("Baza historii", "History database")),
                ("startup", _t("Autostart", "Startup"), _t("Wyłączone wpisy", "Entries that are off")),
                ("files", _t("Pliki", "Files"), _t("Pliki danych", "Data files"))):
            b = tk.Frame(side, bg=SIDE, cursor="hand2")
            b.pack(fill="x", padx=8, pady=1)
            tk.Label(b, text=group.upper(), font=(_MONO, 7, "bold"), bg=SIDE, fg=MUTED, anchor="w").pack(fill="x", padx=6, pady=(4, 0))
            lb = tk.Label(b, text=label, font=(_BODY, 9, "bold"), bg=SIDE, fg=TEXT, anchor="w")
            lb.pack(fill="x", padx=6, pady=(0, 4))
            for wdg in (b, *b.winfo_children()):
                wdg.bind("<Button-1>", lambda e=None, k=key: self.show(k))
            self.items[key] = b
        self.main = tk.Frame(self.w, bg=BG)
        self.main.pack(side="left", fill="both", expand=True)
        self.show(section)

    # ── layout helpers ────────────────────────────────────────────────────────
    def _paint_side(self):
        for k, b in self.items.items():
            bg = "#1e1b4b" if k == self.section else SIDE
            b.config(bg=bg)
            for c in b.winfo_children():
                c.config(bg=bg)

    def _head(self, title, sub, path=None):
        _t = self._t
        h = tk.Frame(self.main, bg=BG)
        h.pack(fill="x", padx=16, pady=(14, 4))
        tk.Label(h, text=title, font=(_BODY, 13, "bold"), bg=BG, fg=TEXT, anchor="w").pack(side="left")
        if path:
            js = tk.Label(h, text=_t("zobacz plik", "see the file") + f" {os.path.splitext(path)[1] or ''}",
                          font=(_BODY, 8, "underline"), bg=BG, fg=MUTED, cursor="hand2")
            js.pack(side="right")
            js.bind("<Button-1>", lambda e=None, p=path: show_in_explorer(p))
        tk.Label(self.main, text=sub, font=(_BODY, 8), bg=BG, fg=MUTED, anchor="w", justify="left",
                 wraplength=660).pack(fill="x", padx=16, pady=(0, 8))

    def _text(self, lines, height=24):
        t = tk.Text(self.main, bg=PANEL, fg="#cbd5e1", font=(_MONO, 8), bd=0, wrap="word",
                    height=height, padx=10, pady=8, insertbackground=TEXT)
        t.pack(fill="both", expand=True, padx=16, pady=(0, 14))
        t.insert("end", "\n".join(lines) if lines else "")
        t.config(state="disabled")
        return t

    def show(self, section):
        self.section = section
        self._paint_side()
        for c in self.main.winfo_children():
            c.destroy()
        getattr(self, "_s_" + section)()

    # ── sections ──────────────────────────────────────────────────────────────
    def _s_gpt(self):
        _t = self._t
        from core import gpt_actions as ga
        h = ga.history()
        self._head(_t("Zatwierdzone sugestie hck_GPT", "hck_GPT's approved suggestions"),
                   _t(f"{len(h)} wpisów. Każda decyzja z datą; UNDO jest na liście zmian.",
                      f"{len(h)} entries. Every decision with its date; UNDO is on the list of changes."), ga._path())
        bar = tk.Frame(self.main, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 8))
        b = tk.Label(bar, text=_t("Otwórz listę zmian z UNDO", "Open the list of changes with UNDO"),
                     font=(_BODY, 9, "bold"), bg=RED, fg="#ffffff", padx=12, pady=4, cursor="hand2")
        b.pack(side="left")
        b.bind("<Button-1>", lambda e=None: self._open_changes("gpt"))
        self._text([f"{time.strftime('%d.%m.%Y %H:%M', time.localtime(a.get('ts', 0)))}  "
                    f"{a.get('status', ''):8}  {a.get('kind', ''):8}  {a.get('label', '')}" for a in h])

    def _log_section(self, path, title, sub):
        _t = self._t
        n = count_lines(path)
        self._head(title, sub, path)
        bar = tk.Frame(self.main, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 8))
        cnt = tk.Label(bar, text=str(n), font=(_BODY, 22, "bold"), bg=BG, fg=TEXT)
        cnt.pack(side="left")
        tk.Label(bar, text=_t(" wpisów", " entries"), font=(_BODY, 9), bg=BG, fg=MUTED).pack(side="left", pady=(10, 0))
        btn = tk.Label(bar, text="CLEANUP", font=(_BODY, 10, "bold"), bg=RED, fg="#ffffff", padx=16, pady=5,
                       cursor="hand2")
        btn.pack(side="right")
        btn.bind("<Button-1>", lambda e=None: self._cleanup(path, title))
        rows = []
        for d in _tail(path):
            if "question" in d:
                rows.append(f"[{d.get('time', '')}] Ty/You: {d.get('question', '')}")
                ans = d.get("answer") or []
                if ans:
                    rows.append("    hck_GPT: " + (ans[0] if isinstance(ans, list) else str(ans))[:220])
            elif "msg" in d or "message" in d or "text" in d:
                rows.append(f"[{d.get('time', d.get('ts', ''))}] {d.get('msg') or d.get('message') or d.get('text')}"[:300])
            else:
                rows.append(json.dumps(d, ensure_ascii=False)[:300])
        self._text(rows or [_t("Pusto.", "Empty.")])

    def _s_chat(self):
        _t = self._t
        self._log_section(chat_log_path(), _t("Lokalna historia czatu", "Local chat history"),
                          _t("Każde pytanie do hck_GPT i jego odpowiedź, tylko na tym komputerze. Pomaga autorowi poprawiać "
                             "błędy, gdy mu je wyślesz. CLEANUP usuwa całą historię.",
                             "Every question to hck_GPT and its answer, on this PC only. It helps the author fix mistakes "
                             "when you send it to him. CLEANUP deletes the whole history."))

    def _s_proactive(self):
        _t = self._t
        self._log_section(proactive_log_path(), _t("Komunikaty hck_GPT", "hck_GPT's own messages"),
                          _t("Co hck_GPT powiedział sam z siebie (alerty, podsumowania gier) i co wstrzymał. CLEANUP czyści listę.",
                             "What hck_GPT said by itself (alerts, game summaries) and what it held back. CLEANUP clears the list."))

    def _s_learning(self):
        _t = self._t
        path = os.path.join(_app_dir(), "data", "cache", "thermal_baseline.json")
        rows = []
        try:
            from core.thermal_baseline import thermal_baseline as tb, BUCKETS
            for metric in tb.available_metrics():
                rows.append(f"{tb.metric_label(metric, _lang())}:")
                for b in BUCKETS:
                    r = tb.get_range(b, metric)
                    if r.n:
                        rows.append(f"  {b:8}  n={r.n:6}  {r.p5:5.1f} – {r.p95:5.1f}  (avg {r.mean:5.1f}, ±{r.sigma:.1f})  {r.training_level}")
            rows.append("")
            rows.append(_t(f"Obserwacja: {tb.total_observed_hours():.1f} h, od {tb.learning_since_str(_lang())}.",
                           f"Observed: {tb.total_observed_hours():.1f} h, for {tb.learning_since_str('en')}."))
        except Exception as e:
            rows.append(str(e))
        self._head(_t("Normy temperatur", "Temperature normals"),
                   _t("Czego PC Workman nauczył się o tym komputerze: zakres 5-95% dla każdego obciążenia.",
                      "What PC Workman learned about this PC: the 5-95% range for every workload."), path)
        self._text(rows)

    def _s_db(self):
        _t = self._t
        rows, path = [], ""
        try:
            from hck_stats_engine.db_manager import db_manager
            path = db_manager._db_path
            conn = db_manager.get_connection()
            for tbl in ("minute_stats", "hourly_stats", "daily_stats", "process_hourly_stats", "events"):
                try:
                    n = conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
                    first = conn.execute(f"SELECT MIN(timestamp) FROM {tbl}").fetchone()[0]
                    since = time.strftime("%d.%m.%Y", time.localtime(first)) if first else "-"
                    rows.append(f"{tbl:22} {n:9,} {_t('wierszy, od', 'rows, since')} {since}".replace(",", " "))
                except Exception:
                    continue
            rows.append("")
            rows.append(f"{_t('Rozmiar', 'Size')}: {os.path.getsize(path) / 1024 ** 2:.1f} MB")
        except Exception as e:
            rows.append(str(e))
        self._head(_t("Baza historii (Activity Memory)", "History database (Activity Memory)"),
                   _t("Minuty, godziny i dni obciążenia, procesy na godzinę i zdarzenia.",
                      "Minutes, hours and days of load, processes per hour and events."), path)
        self._text(rows, 12)

    def _s_startup(self):
        _t = self._t
        self._head(_t("Wyłączone w autostarcie", "Off at startup"),
                   _t("Każdy wyłączony wpis, gdziekolwiek go wyłączono, z przyciskiem przywrócenia.",
                      "Every entry that is off, wherever it was switched off, with a way back."))
        b = tk.Label(self.main, text=_t("Otwórz listę z przyciskami „Włącz z powrotem”", "Open the list with \"Turn back on\""),
                     font=(_BODY, 9, "bold"), bg="#1f2937", fg=GREEN, padx=12, pady=5, cursor="hand2")
        b.pack(anchor="w", padx=16)
        b.bind("<Button-1>", lambda e=None: self._open_changes("startup"))

    def _s_files(self):
        _t = self._t
        d = os.path.join(_app_dir(), "data", "cache")
        rows = []
        try:
            for f in sorted(os.listdir(d)):
                p = os.path.join(d, f)
                if os.path.isfile(p):
                    rows.append(f"{f:42} {os.path.getsize(p) / 1024:9.1f} KB   "
                                + time.strftime("%d.%m.%Y %H:%M", time.localtime(os.path.getmtime(p))))
        except OSError:
            pass
        self._head(_t("Pliki danych", "Data files"),
                   _t("Wszystko w data/cache: nauka, paragony, notatki, ostatnie wyniki.",
                      "Everything in data/cache: learning, receipts, notes, last results."), d + os.sep)
        self._text(rows or [_t("Pusto.", "Empty.")])

    # ── actions ───────────────────────────────────────────────────────────────
    def _cleanup(self, path, title):
        _t = self._t
        n = count_lines(path)
        if not messagebox.askyesno("CLEANUP", _t(f"Usunąć wszystkie {n} wpisów z: {title}? Tego nie da się cofnąć.",
                                                 f"Delete all {n} entries of: {title}? This cannot be undone."),
                                   parent=self.w):
            return
        cleanup_log(path)
        self.show(self.section)

    def _open_changes(self, tab):
        try:
            from ui.components.changes_window import open_changes
            open_changes(self.root, tab)
        except Exception:
            pass

    def _close(self):
        _WIN["w"] = None
        try:
            self.w.destroy()
        except Exception:
            pass
