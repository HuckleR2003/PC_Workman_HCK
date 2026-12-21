"""
core/game_verdict.py - what held the game back (2026-12-12)
===========================================================
A minute average cannot answer it: a game limited by one busy thread shows
"CPU 35%" on a twelve-thread processor. So while a game is in front, every
EVERY_S seconds this notes

    gpu     load of the graphics card             (live sensors)
    thread  the game's busiest thread, in percent of one core
    cpu     the whole processor
    vram, ram   how full, in percent
    hot     the card or the processor slowed down because of heat
    fps     from RivaTuner, when it runs

and says in one sentence which of them was at its limit for most of the time.

Thread times come from the one system table of utils/process_table.py. The
game's process is never opened, so there is nothing for an anti-cheat to see.

    watch.on_game_event   observer for GamingToastWatcher (startup.py)
    watch.now(exe)        the verdict so far, or None
    last(n)               saved verdicts, newest first
    judge(samples)        samples -> {"kind", "share", "avg", ...}, plain Python
    tell(v, lang)         {"head", "why", "todo", "also"} in words

Time with another window in front is not counted: a paused game leaves the
card idle, and that is not a limit.
"""
from __future__ import annotations

import os
import threading
import time

EVERY_S = 3.0
MIN_SAMPLES = 40               # two minutes of play
SAVE_EVERY_S = 60
KEEP = 60
GPU_FULL, THREAD_FULL, CPU_FULL = 92, 88, 88
VRAM_FULL, RAM_FULL = 95, 93


# ── the judgement ─────────────────────────────────────────────────────────────
def _share(samples, test) -> float:
    return sum(1 for s in samples if test(s)) / len(samples) if samples else 0.0


def _avg(samples, key):
    v = [s[key] for s in samples if s.get(key) is not None]
    return round(sum(v) / len(v), 1) if v else None


def _cap(samples):
    """The FPS the game stayed at, when it stayed at one while the card had
    room to spare: a limit set by somebody, not by the hardware."""
    v = sorted(s["fps"] for s in samples if s.get("fps"))
    if len(v) < MIN_SAMPLES or len(v) < len(samples) * 0.5:
        return None
    mid = v[len(v) // 2]
    steady = sum(1 for f in v if abs(f - mid) <= max(1.0, mid * 0.02)) / len(v)
    return int(round(mid)) if steady >= 0.7 else None


def judge(samples: list) -> dict | None:
    """None: too little play to say anything."""
    if len(samples) < MIN_SAMPLES:
        return None
    known = [s for s in samples if s.get("gpu") is not None]
    full = lambda s: s["gpu"] >= GPU_FULL  # noqa: E731
    busy = lambda s: (s.get("thread") or 0) >= THREAD_FULL or (s.get("cpu") or 0) >= CPU_FULL  # noqa: E731
    share = {
        "gpu": _share(known, full),
        "cpu": _share(known, lambda s: not full(s) and busy(s)),
        "vram": _share(samples, lambda s: (s.get("vram") or 0) >= VRAM_FULL),
        "ram": _share(samples, lambda s: (s.get("ram") or 0) >= RAM_FULL),
        "heat": _share(samples, lambda s: bool(s.get("hot"))),
    }
    share["free"] = max(0.0, 1.0 - share["gpu"] - share["cpu"]) if known else 0.0
    cap = _cap(samples) if known and share["gpu"] < 0.5 else None
    if len(known) < len(samples) * 0.5:
        kind = "unknown"
    elif share["heat"] >= 0.3:
        kind = "heat"
    elif share["vram"] >= 0.5 and share["gpu"] < 0.5:
        kind = "vram"
    elif share["ram"] >= 0.5 and share["gpu"] < 0.5:
        kind = "ram"
    elif cap:
        kind = "cap"
    elif share["gpu"] >= 0.5:
        kind = "gpu"
    elif share["cpu"] >= 0.5:
        kind = "cpu"
    elif share["free"] >= 0.6:
        kind = "free"
    else:
        kind = "mixed"
    return {"kind": kind, "cap": cap, "n": len(samples),
            "share": {k: round(v, 3) for k, v in share.items()},
            "also": [k for k in ("heat", "vram", "ram") if k != kind and share[k] >= 0.1],
            "avg": {k: _avg(samples, k) for k in ("gpu", "thread", "cpu", "vram", "ram", "fps")}}


# ── in words ──────────────────────────────────────────────────────────────────
def tell(v: dict, lang: str = "pl") -> dict:
    en = lang == "en"
    t = lambda pl, e: e if en else pl  # noqa: E731
    sh, av, pct = v["share"], v["avg"], lambda x: f"{x * 100:.0f}%"
    head, why, todo = {
        "gpu": (t("Granicą była karta graficzna. Tak ma być w grach.", "The graphics card was the limit. That is how it should be in games."),
                t(f"Pracowała na pełnych obrotach przez {pct(sh['gpu'])} czasu.", f"It ran flat out for {pct(sh['gpu'])} of the time."),
                t("Chcesz więcej FPS? Obniż rozdzielczość, cienie albo włącz DLSS / FSR. Szybszy procesor tu nie pomoże.",
                  "Want more FPS? Lower the resolution or the shadows, or turn on DLSS / FSR. A faster processor will not help here.")),
        "cpu": (t("Najpewniej hamował procesor: gra opiera się na jednym wątku.", "Most likely the processor: the game leans on one thread.")
                if (av["cpu"] or 0) < CPU_FULL else
                t("Hamował procesor: był zajęty w całości.", "The processor was the limit: all of it was busy."),
                t(f"Przez {pct(sh['cpu'])} czasu procesor był na granicy, a karta miała zapas (średnio {av['gpu'] or 0:.0f}%).",
                  f"For {pct(sh['cpu'])} of the time the processor was at its limit while the card had room (on average {av['gpu'] or 0:.0f}%)."),
                t("Zmniejsz tłum, zasięg rysowania, fizykę albo cienie. Niższa rozdzielczość tu nie pomoże.",
                  "Lower the crowd, draw distance, physics or shadows. A lower resolution will not help here.")),
        "vram": (t("Zabrakło pamięci karty (VRAM).", "The card ran out of its own memory (VRAM)."),
                 t(f"Była pełna przez {pct(sh['vram'])} czasu, a karta nie pracowała na pełnych obrotach.",
                   f"It was full for {pct(sh['vram'])} of the time, and the card was not running flat out."),
                 t("Obniż jakość tekstur o jeden stopień. To zwykle usuwa przycięcia i prawie nie widać różnicy.",
                   "Lower the texture quality by one step. It usually removes the hitches and is hard to notice.")),
        "ram": (t("Zabrakło pamięci RAM.", "The PC ran out of RAM."),
                t(f"Była pełna przez {pct(sh['ram'])} czasu, więc Windows sięgał na dysk.",
                  f"It was full for {pct(sh['ram'])} of the time, so Windows went to the drive."),
                t("Przed grą zamknij przeglądarkę i komunikatory. Jeśli to się powtarza, pomoże więcej RAM-u.",
                  "Close the browser and chat apps before playing. If it keeps happening, more RAM will help.")),
        "heat": (t("Zwalniała temperatura.", "Heat slowed it down."),
                 t(f"Przez {pct(sh['heat'])} czasu karta albo procesor obniżały zegar, bo były za gorące.",
                   f"For {pct(sh['heat'])} of the time the card or the processor lowered its clock because it was too hot."),
                 t("Wyczyść wentylatory z kurzu i sprawdź przepływ powietrza. W laptopie unieś tył.",
                   "Clean the dust off the fans and check the airflow. On a laptop, raise the back.")),
        "cap": (t(f"Gra trzymała się {v['cap']} FPS: to limit, nie brak mocy.", f"The game stayed at {v['cap']} FPS: a limit, not a lack of power."),
                t(f"Karta pracowała średnio na {av['gpu'] or 0:.0f}%.", f"The card ran at {av['gpu'] or 0:.0f}% on average."),
                t("Jeśli chcesz więcej FPS, wyłącz V-Sync albo limit klatek. Jeśli nie, możesz podnieść ustawienia grafiki.",
                  "For more FPS, turn off V-Sync or the frame limit. If you are happy with it, you can raise the graphics settings.")),
        "free": (t("Nic nie hamowało: komputer miał zapas.", "Nothing held it back: the PC had room to spare."),
                 t(f"Przez {pct(sh['free'])} czasu ani karta, ani procesor nie były na granicy.",
                   f"For {pct(sh['free'])} of the time neither the card nor the processor was at its limit."),
                 t("Najpewniej działa limit FPS albo V-Sync. Możesz podnieść ustawienia grafiki.",
                   "Most likely a frame limit or V-Sync is on. You can raise the graphics settings.")),
        "mixed": (t("Raz karta, raz procesor: komputer jest wyważony do tej gry.", "Sometimes the card, sometimes the processor: the PC is balanced for this game."),
                  t(f"Karta na granicy {pct(sh['gpu'])} czasu, procesor {pct(sh['cpu'])}.", f"The card at its limit for {pct(sh['gpu'])} of the time, the processor for {pct(sh['cpu'])}."),
                  t("Jeśli jest płynnie, nie ruszaj niczego. Jeśli nie, zacznij od cieni.", "If it feels smooth, leave it alone. If not, start with the shadows.")),
        "unknown": (t("Nie widzę obciążenia karty, więc nie powiem, co hamowało.", "I cannot read the card's load, so I cannot say what the limit was."),
                    t("Ten sterownik nie podaje go programom.", "This driver does not give it to programs."),
                    t("Zaktualizuj sterownik karty i zagraj jeszcze raz.", "Update the graphics driver and play once more.")),
    }[v["kind"]]
    also = {"heat": t(f"Przez {pct(sh['heat'])} czasu zegary spadały z powodu temperatury.", f"For {pct(sh['heat'])} of the time the clocks dropped because of heat."),
            "vram": t(f"Pamięć karty była pełna przez {pct(sh['vram'])} czasu. Jeśli gra przycina, obniż tekstury.",
                      f"The card's memory was full for {pct(sh['vram'])} of the time. If the game hitches, lower the textures."),
            "ram": t(f"RAM był pełny przez {pct(sh['ram'])} czasu. Przed grą zamknij to, czego nie potrzebujesz.",
                     f"RAM was full for {pct(sh['ram'])} of the time. Close what you do not need before playing.")}
    return {"head": head, "why": why, "todo": todo, "also": [also[k] for k in v.get("also") or []]}


# ── saved ones ────────────────────────────────────────────────────────────────
def _path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", "game_verdicts.json")


def last(n: int = 10) -> list:
    from utils.prefs_io import load_json
    d = load_json(_path(), {})
    rows = d.get("games") if isinstance(d, dict) else None
    return sorted((r for r in rows or [] if isinstance(r, dict) and r.get("verdict")),
                  key=lambda r: -(r.get("end") or 0))[:n]


def _save(rec: dict) -> None:
    from utils.prefs_io import edit_json

    def _put(d):
        rows = [r for r in d.get("games") or [] if r.get("start") != rec["start"] or r.get("game") != rec["game"]]
        d["games"] = (rows + [rec])[-KEEP:]
    os.makedirs(os.path.dirname(_path()), exist_ok=True)
    edit_json(_path(), _put)


# ── watching ──────────────────────────────────────────────────────────────────
class GameWatch:
    def __init__(self, sample=None, every=EVERY_S):
        self._lock = threading.Lock()
        self._open: dict = {}            # family -> {"game", "start", "samples", "saved", "exe"}
        self._thread = None
        self._sample, self._every = sample, every

    def on_game_event(self, event: str, exe: str, label: str = "") -> None:
        if event not in ("start", "end") or not exe:
            return
        from core.game_detect import display_name, game_family
        fam = game_family(exe)
        if event == "start":
            with self._lock:
                if fam not in self._open:
                    self._open[fam] = {"game": display_name(exe), "start": time.time(), "samples": [],
                                       "saved": time.time(), "exe": exe.strip().lower()}
                if self._thread is None or not self._thread.is_alive():
                    self._thread = threading.Thread(target=self._run, daemon=True, name="game-verdict")
                    self._thread.start()
            return
        with self._lock:
            s = self._open.get(fam)
            if s is None or s["exe"] != exe.strip().lower():
                return                   # a second process of the same game closed
            del self._open[fam]
        self._keep(s)

    def now(self, exe: str) -> dict | None:
        from core.game_detect import game_family
        with self._lock:
            s = self._open.get(game_family(exe))
            samples = list(s["samples"]) if s else []
        return judge(samples)

    def _keep(self, s: dict) -> None:
        v = judge(list(s["samples"]))
        if v:
            _save({"game": s["game"], "start": s["start"], "end": time.time(), "verdict": v})

    def _run(self) -> None:
        look = self._sample or Sampler().look
        while True:
            time.sleep(self._every)
            with self._lock:
                if not self._open:
                    self._thread = None
                    return
                games = dict(self._open)
            try:
                got = look(set(games))
            except Exception:
                got = None
            now = time.time()
            for fam, s in games.items():
                if got and got[0] == fam:
                    s["samples"].append(got[1])
                # kept as it goes, so a crash or a power cut does not lose it
                if now - s["saved"] >= SAVE_EVERY_S:
                    s["saved"] = now
                    try:
                        self._keep(s)
                    except Exception:
                        pass


class Sampler:
    """look(families) -> (family, sample) when one of them is in front."""

    def __init__(self):
        self._at, self._old, self._names = 0.0, {}, {}

    def look(self, families: set):
        from utils.process_table import read_threads
        from utils.win_active import foreground_pid
        pid = foreground_pid()
        if not pid:
            return None
        now = time.perf_counter()
        name, threads = read_threads(pid)
        was, took = self._old if self._old and self._old[0] == pid else None, now - self._at
        self._old, self._at = (pid, threads), now
        fam = self._family(pid, name, families)
        if fam is None or was is None or took > 15:
            return None
        top = max(((sec - was[1][tid][1]) / took * 100 for tid, (born, sec) in threads.items()
                   if tid in was[1] and was[1][tid][0] == born), default=None)
        return fam, dict(self._system(pid), thread=min(top, 100.0) if top is not None else None)

    def _family(self, pid, name, families):
        key = (pid, name)
        if key not in self._names:
            from core.game_detect import game_family, is_minecraft_java
            low = (name or "").lower()
            if low in ("javaw.exe", "java.exe"):
                low = "minecraft.exe" if is_minecraft_java(pid) else low
            if len(self._names) > 200:
                self._names.clear()
            self._names[key] = game_family(low)
        return self._names[key] if self._names[key] in families else None

    @staticmethod
    def _system(pid) -> dict:
        from core.fps_monitor import read_fps
        from hck_gpt.data.live_sensors import is_fresh, snapshot
        import psutil
        s = snapshot() if is_fresh(10) else {}
        ok = lambda k: float(s[k]) if isinstance(s.get(k), (int, float)) and s[k] >= 0 else None  # noqa: E731
        fps = read_fps(pid)
        return {"gpu": ok("gpu_load") if s.get("gpu_ok", True) else None, "cpu": ok("cpu_load"), "vram": ok("gpu_vram_pct"),
                "ram": float(psutil.virtual_memory().percent),
                "hot": "thermal" in (s.get("gpu_limit") or ()) or "thermal" in (s.get("cpu_limit") or ()),
                "fps": float(fps) if fps else None}


watch = GameWatch()
