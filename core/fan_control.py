"""
core/fan_control.py - driving one case fan, carefully (2026-12-19)
==========================================================================
PC Workman has no kernel driver of its own. A board's fan header can be driven
through LibreHardwareMonitor when the user already runs it with its web server
on: the same local address the readings come from also takes
"set this control to N percent" and "give this control back to the board".

What was learned from programs that have done this for years, and kept here:

  lm-sensors fancontrol   a lowest speed at which a fan still turns, and full
                          power / automatic mode on every way out
  thinkpad_acpi           a watchdog: no sign of life for N seconds means the
                          firmware takes over. Control is off until asked for
  LibreHardwareMonitor    remembers the board's own registers before the first
                          write and puts them back on close
  FanCtrl / Fan Control   one program at a time: two of them fight

The rules (each has a test):

  1. Off until the user agrees to it on the Fans page. One case fan at a time. A header
     named CPU, pump or AIO, and any graphics card, cannot be chosen.
  2. It runs until the user stops it, and never below FLOOR percent: the
     lowest speed is 20 % above the 40 % a fan needs. From WARM_C, 20 %
     before the limit, the lowest speed itself rises, up to full power.
  3. No start without: a measured processor temperature, a measured speed of
     that very fan, and a second process (the guard) that is ready.
  4. Back to the board at once when: the processor or the card is hot, a reading
     is missing, the fan stands still, the write did not take effect, the
     computer slept, the guard is gone, or the user says so.
  5. The guard gives the fan back when PC Workman ends or stops responding.
     The lease file stays until that worked, so the next start can do it too
     (LibreHardwareMonitor remembers a setting over its own restart).

    controls()                     what the board offers, each with can / why
    TRIAL.start(ctl, percent=60) or curve=[(t, %), ...]
    TRIAL.percent(n) / TRIAL.stop() / TRIAL.state()
    recover()                      at start: give back what was left behind
    guard_main(argv)               the second process
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.parse

from core import local_http

TURNS = 40                      # percent at which a case fan still surely turns
FLOOR, CEILING = round(TURNS * 1.2), 100
HOT_C = 80.0                    # processor or graphics card: the board takes over
WARM_C = HOT_C * 0.8            # from here the lowest speed goes up with the heat
KEEP = 900                      # looks kept for the chart: the last 30 minutes
TICK_S = 2.0
SLEPT_S = 12.0                  # a gap between two ticks: the computer slept
SETTLE_S = 8.0                  # time for a write to show in the reading
STEP_DOWN = 8                   # percent per tick: down slowly, up at once
CALM_C = 3.0                    # a curve follows a fall of the temperature only past this
GUARD_FLAG = "--fan-guard"
GUARD_SILENCE_S = 10.0
GUARD_READY_S = 8.0
PORTS = (8085, 8086)
NEVER = ("cpu", "pump", "aio", "water", "liquid", "opt")
# programs that write to the same headers
RIVALS = {"fancontrol.exe": "Fan Control", "fanctrl.exe": "FanCtrl", "speedfan.exe": "SpeedFan",
          "argusmonitor.exe": "Argus Monitor", "icue.exe": "iCUE", "nzxt cam.exe": "NZXT CAM",
          "armourycrate.exe": "Armoury Crate", "aisuite3.exe": "AI Suite", "fanxpert.exe": "Fan Xpert",
          "gcc.exe": "Gigabyte Control Center", "siv.exe": "Gigabyte SIV", "msi center.exe": "MSI Center",
          "openhardwaremonitor.exe": "Open Hardware Monitor", "l-connect 3.exe": "L-Connect"}


def _path(name: str) -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "data", "cache", name)


def lease_path() -> str:
    return _path("fan_lease.json")


def ready_path() -> str:
    return _path("fan_guard.json")


# ── LibreHardwareMonitor on this computer ─────────────────────────────────────
class Lhm:
    """The local web server of LibreHardwareMonitor. Nothing leaves the PC."""

    def __init__(self, port: int = 0):
        self.port = port

    def tree(self) -> dict | None:
        for port in ([self.port] if self.port else PORTS):
            try:
                raw = local_http.fetch(f"http://127.0.0.1:{port}/data.json", 1.5).decode("utf-8", "replace")
                if '"SensorId"' in raw:
                    self.port = port
                    return json.loads(raw)
            except Exception:
                continue
        return None

    def _send(self, control_id: str, value: str) -> bool:
        if not self.port and self.tree() is None:
            return False
        query = urllib.parse.urlencode({"action": "Set", "id": control_id, "value": value})
        try:
            raw = local_http.fetch(f"http://127.0.0.1:{self.port}/Sensor?{query}", 2.0,
                                   data=b"", limit=64 * 1024)
            return json.loads(raw.decode("utf-8", "replace")).get("result") == "ok"
        except Exception:
            return False

    def set(self, control_id: str, percent: int) -> bool:
        percent = int(percent)
        if not FLOOR <= percent <= CEILING:          # the last gate: nothing lower ever leaves here
            return False
        return self._send(control_id, str(percent))

    def give_back(self, control_id: str) -> bool:
        return self._send(control_id, "null")


# ── reading the tree ──────────────────────────────────────────────────────────
def _nodes(node):
    if isinstance(node, dict):
        yield node
        for child in node.get("Children") or []:
            yield from _nodes(child)


def _num(node) -> float | None:
    from core.live_collector import _lhm_number
    return _lhm_number(node.get("Value"))


def read(tree: dict | None) -> dict:
    """{"controls": {id: (name, percent)}, "fans": {id: (name, rpm)}, "cpu": C, "gpu": C}"""
    out = {"controls": {}, "fans": {}, "cpu": None, "gpu": None}
    if not tree:
        return out
    from core.live_collector import _walk_sensor_tree
    acc: dict = {}
    try:
        _walk_sensor_tree(tree, acc)
    except Exception:
        pass
    cpu = acc.get("cpu_temp")
    out["cpu"] = float(cpu) if cpu and 5 < cpu < 125 else None
    for n in _nodes(tree):
        sid, v = str(n.get("SensorId") or ""), _num(n)
        if not sid or v is None:
            continue
        low, name = sid.lower(), str(n.get("Text") or sid)
        if "/control/" in low:
            out["controls"][sid] = (name, v)
        elif "/fan/" in low:
            out["fans"][sid] = (name, v)
        elif low.startswith("/gpu") and "/temperature/" in low and 5 < v < 125:
            out["gpu"] = max(out["gpu"] or 0.0, v)
    return out


def fan_of(control_id: str) -> str:
    """The speed reading of the same header."""
    return control_id.replace("/control/", "/fan/")


def controls(tree: dict | None) -> list:
    """[{id, name, percent, rpm, can, why}]: why = cpu | gpu | still | ''"""
    data, out = read(tree), []
    for cid, (name, pct) in data["controls"].items():
        fan = data["fans"].get(fan_of(cid))
        words = f"{name} {fan[0] if fan else ''}".lower()
        why = ""
        if not cid.lower().startswith("/lpc/"):
            why = "gpu"
        elif any(w in words for w in NEVER):
            why = "cpu"
        elif fan is None or fan[1] <= 0:
            why = "still"
        out.append({"id": cid, "name": fan[0] if fan and name.lower().startswith("fan control") else name,
                    "percent": pct, "rpm": int(fan[1]) if fan else None, "can": not why, "why": why})
    return out


def rivals(names=None) -> list:
    """Running programs that drive fans too."""
    if names is None:
        try:
            import psutil
            names = [(p.info.get("name") or "") for p in psutil.process_iter(["name"])]
        except Exception:
            names = []
    low = {str(n).lower() for n in names}
    return sorted({label for exe, label in RIVALS.items() if exe in low})


def floor_at(temp: float) -> int:
    """The lowest speed allowed at this temperature."""
    part = max(0.0, min(1.0, (temp - WARM_C) / (HOT_C - WARM_C)))
    return round(FLOOR + (CEILING - FLOOR) * part)


def curve_at(curve, temp: float) -> float:
    pts = sorted((float(t), float(s)) for t, s in curve)
    if not pts:
        return CEILING
    if temp <= pts[0][0]:
        return pts[0][1]
    for (t1, s1), (t2, s2) in zip(pts, pts[1:]):
        if temp <= t2:
            return s1 + (s2 - s1) * (temp - t1) / max(t2 - t1, 1e-6)
    return pts[-1][1]


def allowed() -> bool:
    """What the user agreed to on the Fans page. Off in a fresh installation."""
    from utils.prefs_io import load_json
    return bool((load_json(_switch_path(), {}) or {}).get("fan_trial"))


def _switch_path() -> str:
    from utils.paths import APP_DIR
    return os.path.join(APP_DIR, "settings", "debug_center.json")


def allow(on: bool) -> bool:
    """False: the choice could not be saved."""
    from utils.prefs_io import update_json
    return update_json(_switch_path(), fan_trial=bool(on)) is not False


# ── the lease and the guard ───────────────────────────────────────────────────
def _write(path: str, data: dict) -> bool:
    from utils.prefs_io import save_json
    return bool(save_json(path, data))


def _load(path: str) -> dict:
    from utils.prefs_io import load_json
    return load_json(path, {}) or {}


def _drop(path: str) -> None:
    for p in (path, path + ".bak"):
        try:
            os.remove(p)
        except OSError:
            pass


class Guard:
    """The second process, seen from PC Workman."""

    def __init__(self):
        self.proc = None

    def command(self, token: str) -> list:
        args = [GUARD_FLAG, token]
        if getattr(sys, "frozen", False):
            return [sys.executable] + args
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return [sys.executable, os.path.join(root, "startup.py")] + args

    def start(self, token: str) -> bool:
        """True once the process itself said it is watching this lease."""
        from utils.paths import APP_DIR
        env = dict(os.environ, PCW_APP_DIR=APP_DIR, PYINSTALLER_RESET_ENVIRONMENT="1")
        _drop(ready_path())
        for flags in (0x08000000 | 0x01000000, 0x08000000):
            try:
                self.proc = subprocess.Popen(self.command(token), env=env, creationflags=flags, close_fds=True,
                                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                break
            except OSError:
                self.proc = None
        end = time.monotonic() + GUARD_READY_S
        while self.alive() and time.monotonic() < end:
            if _load(ready_path()).get("token") == token:
                return True
            time.sleep(0.1)
        self.stop()
        return False

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        """Only the process started here."""
        if self.proc is not None:
            try:
                self.proc.kill()
                self.proc.wait(timeout=2)
            except Exception:
                pass
        self.proc = None
        _drop(ready_path())


def _owner_alive(lease: dict) -> bool:
    try:
        import psutil
        p = psutil.Process(int(lease.get("pid") or 0))
        return abs(p.create_time() - float(lease.get("created") or 0)) < 2.0
    except Exception:
        return False


def give_back(lease: dict, io=None, tries: int = 5, wait: float = 1.0) -> bool:
    io = io or Lhm(int(lease.get("port") or 0))
    for i in range(tries):
        if io.give_back(lease["id"]):
            return True
        if i + 1 < tries:
            time.sleep(wait)
    return False


def guard_step(lease: dict, token: str, now: float, alive) -> str:
    """'' keep waiting | 'done' the lease is over | 'take' give the fan back"""
    if not lease.get("id") or lease.get("token") != token:
        return "done"
    if now - float(lease.get("beat") or 0) > GUARD_SILENCE_S:
        return "take"
    return "" if alive(lease) else "take"


def guard_main(argv: list, io=None, pause: float = 1.0) -> int:
    try:
        token = argv[argv.index(GUARD_FLAG) + 1]
    except (ValueError, IndexError):
        return 2
    _write(ready_path(), {"token": token, "pid": os.getpid()})
    while True:
        lease = _load(lease_path())
        step = guard_step(lease, token, time.time(), _owner_alive)
        if step == "done":
            return 0
        if step == "take":
            if give_back(lease, io, tries=60, wait=2.0):
                _drop(lease_path())
                return 0
            return 1                                # the lease stays for the next start
        time.sleep(pause)


def recover(io=None, tries: int = 1) -> bool:
    """At start: a lease without a living owner is given back. True: nothing left."""
    lease = _load(lease_path())
    if not lease.get("id"):
        return True
    if int(lease.get("pid") or 0) != os.getpid() and _owner_alive(lease):
        return False
    if give_back(lease, io, tries=tries):
        _drop(lease_path())
        return True
    return False


def recover_later(minutes: int = 10) -> None:
    """In the background at start; LibreHardwareMonitor may start after us."""
    def work():
        for _ in range(minutes * 2):
            if recover():
                return
            time.sleep(30)
    if os.path.exists(lease_path()):
        threading.Thread(target=work, daemon=True, name="fan-recover").start()


# ── the run ─────────────────────────────────────────────────────────────────
class Trial:
    """One fan, until it is stopped, with a way back at every step."""

    def __init__(self, io=None, guard=None, clock=time.time, names=None, permit=None):
        self.io, self.guard, self.clock = io or Lhm(), guard or Guard(), clock
        self.names, self.permit = names, permit or allowed
        self.lock = threading.RLock()
        self.threaded = io is None
        self.track: list = []       # (time, percent, rpm, processor C), measured, the last KEEP
        self.before = None          # the same, from before the first write
        self._clear()

    def _clear(self, ended: str = "", given: bool = True):
        self.on, self.ctl, self.target = False, None, 0
        self.want, self.curve, self.sent, self.last, self.calm = 0, None, 0, 0.0, None
        self.token, self.began, self.still, self.missed, self.off, self.now = "", 0.0, 0, 0, 0, {}
        self.ended, self.given = ended, given

    # why a start is refused, or ''
    def obstacle(self, ctl: dict, tree=None) -> str:
        if not self.permit():
            return "off"
        if self.on:
            return "busy"
        if rivals(self.names() if self.names else None):
            return "rival"
        tree = tree if tree is not None else self.io.tree()
        if tree is None:
            return "lhm"
        now = next((c for c in controls(tree) if c["id"] == ctl["id"]), None)
        if now is None or not now["can"]:
            return "header"
        data = read(tree)
        if data["cpu"] is None:
            return "temp"
        if data["cpu"] >= HOT_C - 10 or (data["gpu"] or 0) >= HOT_C - 5:
            return "hot"
        return ""

    def start(self, ctl: dict, percent: int = 60, curve=None) -> str:
        """'' when it runs, otherwise the reason it does not. Not on the UI thread."""
        with self.lock:
            why = self.obstacle(ctl)
            if why:
                return why
            if not recover(self.io):                        # something older is still open
                return "lease"
            import psutil
            self._clear()
            t, first = self.clock(), read(self.io.tree())
            pct, fan = first["controls"].get(ctl["id"]), first["fans"].get(fan_of(ctl["id"]))
            if pct is None or fan is None or first["cpu"] is None:
                return "reading"
            self.ctl, self.curve = dict(ctl), list(curve) if curve else None
            self.want = self._bound(percent)
            self.began, self.last = t, t
            self.token = f"{os.getpid()}-{int(t * 1000)}"
            self._me = (os.getpid(), psutil.Process().create_time())
            if not self._beat(t) or not self.guard.start(self.token):
                _drop(lease_path())
                self._clear("guard")
                return "guard"
            # full power first: a fan that starts from rest needs a push
            if not self.io.set(ctl["id"], CEILING):
                self._finish("write")
                return "write"
            self.sent, self.on = CEILING, True
            self.before = (t, pct[1], int(fan[1]), first["cpu"])
            self.track = [self.before]
            try:                                            # the activity log (2.1.0)
                from core import activity_log
                activity_log.start("fans", ctl.get("name") or ctl["id"], "fan_control",
                                   why="curve" if self.curve else f"percent:{self.want}", eid=self.token,
                                   rpm_before=int(fan[1]), cpu_before=first["cpu"])
            except Exception:
                pass
        if self.threaded:
            threading.Thread(target=self._loop, daemon=True, name="fan-trial").start()
        return ""

    @staticmethod
    def _bound(p) -> int:
        return int(max(FLOOR, min(CEILING, round(float(p)))))

    def percent(self, p) -> None:
        """From the slider: no lock, a look at the board may be under way."""
        self.want, self.curve = self._bound(p), None

    def _beat(self, t: float) -> bool:
        return _write(lease_path(), {"id": self.ctl["id"], "name": self.ctl.get("name", ""), "port": getattr(self.io, "port", 0),
                                     "pid": self._me[0], "created": self._me[1], "token": self.token,
                                     "beat": t})

    def tick(self) -> str:
        """One look. Returns the reason the fan went back to the board, or ''."""
        with self.lock:
            if not self.on:
                return self.ended
            t = self.clock()
            if t - self.last > SLEPT_S or t < self.last - 5:
                return self._finish("slept")
            self.last = t
            if not self.guard.alive():
                return self._finish("guard")
            data = read(self.io.tree())
            ctl, fan = data["controls"].get(self.ctl["id"]), data["fans"].get(fan_of(self.ctl["id"]))
            if data["cpu"] is None or ctl is None or fan is None:
                self.missed += 1                            # one lost answer is not an emergency
                return self._finish("reading") if self.missed >= 2 else ""
            self.missed = 0
            self.now = {"cpu": data["cpu"], "gpu": data["gpu"], "percent": ctl[1], "rpm": int(fan[1])}
            self.track.append((t, ctl[1], int(fan[1]), data["cpu"]))
            del self.track[:-KEEP]
            heat = max(data["cpu"], data["gpu"] or 0)
            if heat >= HOT_C:
                return self._finish("hot")
            self.still = self.still + 1 if fan[1] <= 0 else 0
            if self.still >= 3:
                return self._finish("still")
            if t - self.began > SETTLE_S:
                self.off = self.off + 1 if abs(ctl[1] - self.sent) > 6 else 0
                if self.off >= 3:                           # another hand on the same header
                    return self._finish("write")
            goal = self.want
            if self.curve:
                if self.calm is None or heat > self.calm or heat < self.calm - CALM_C:
                    self.calm = heat
                goal = self._bound(curve_at(self.curve, self.calm))
            goal = max(goal, floor_at(heat))
            self.target = goal
            new = goal if goal >= self.sent else max(goal, self.sent - STEP_DOWN)
            if new != self.sent:
                if not self.io.set(self.ctl["id"], new):
                    return self._finish("write")
                self.sent, self.off = new, 0
            self._beat(t)
            return ""

    def _finish(self, why: str) -> str:
        """Back to the board. The lease and the guard go only when that worked."""
        lease = {"id": self.ctl["id"], "port": getattr(self.io, "port", 0)}
        ok = give_back(lease, self.io, tries=3, wait=0.4)
        if self.on and self.token:
            try:
                from core import activity_log
                activity_log.end(self.token, f"fan:{why}", given_back=bool(ok))
            except Exception:
                pass
        if ok:
            _drop(lease_path())
            self.guard.stop()
        self._clear(why, ok)                                # otherwise the guard keeps trying
        return why

    def stop(self, why: str = "user") -> bool:
        with self.lock:
            if self.on:
                self._finish(why)
            return self.given

    def change(self) -> dict | None:
        """Before and now: {rpm: (a, b), cpu: (a, b), percent: (a, b), seconds}.
        "Now" is the middle of the last few looks. None for a short run."""
        track = list(self.track)
        if len(track) < 6 or self.before is None:
            return None
        from statistics import median
        first, last = self.before, track[-5:]
        return {"percent": (first[1], median(s[1] for s in last)), "rpm": (first[2], int(median(s[2] for s in last))),
                "cpu": (first[3], median(s[3] for s in last)), "seconds": int(track[-1][0] - first[0])}

    def state(self) -> dict:
        t = self.clock()
        return {"on": self.on, "name": (self.ctl or {}).get("name", ""), "id": (self.ctl or {}).get("id", ""),
                "ran": max(0, int(t - self.began)) if self.on else 0, "sent": self.sent, "target": self.target,
                "ended": self.ended, "given": self.given, "curve": bool(self.curve), **self.now}

    def _loop(self):
        while True:
            time.sleep(TICK_S)
            try:
                self.tick()
            except Exception:
                with self.lock:
                    if self.on:
                        self._finish("error")
            if not self.on:
                return


TRIAL = Trial()


def _leaving() -> None:
    try:
        TRIAL.stop("exit")
    except Exception:
        pass


import atexit  # noqa: E402
atexit.register(_leaving)


# ── words ─────────────────────────────────────────────────────────────────────
WHY = {
    "off": ("Sterowanie jest wyłączone. Włączysz je na stronie Wentylatory.", "Control is switched off. Switch it on on the Fans page."),
    "busy": ("Sterowanie już działa.", "Control is already running."),
    "rival": ("Wentylatorami steruje już inny program. Dwa naraz się kłócą.", "Another program already drives the fans. Two at once fight."),
    "lhm": ("Nie odpowiada LibreHardwareMonitor. To przez niego idzie sterowanie.", "LibreHardwareMonitor does not answer. Control goes through it."),
    "header": ("Tego złącza nie ruszam: procesor, pompa, karta albo wentylator bez odczytu obrotów.", "I do not touch this header: processor, pump, graphics card, or a fan without a speed reading."),
    "temp": ("Brak prawdziwej temperatury procesora, więc nie ma czego pilnować.", "No measured processor temperature, so there is nothing to watch."),
    "hot": ("Za ciepło. Płyta steruje sama.", "Too warm. The board is in charge."),
    "lease": ("Poprzednie sterowanie nie zostało jeszcze oddane płycie. Uruchom LibreHardwareMonitor.", "The previous run has not been given back to the board yet. Start LibreHardwareMonitor."),
    "guard": ("Strażnik nie działa, więc sterowanie oddane płycie.", "The guard is not running, so the board is in charge."),
    "write": ("Płyta nie przyjęła ustawienia albo zmienił je inny program.", "The board did not take the setting, or another program changed it."),
    "slept": ("Komputer był uśpiony, sterowanie oddane płycie.", "The computer slept, the board is in charge."),
    "reading": ("Zniknął odczyt temperatury lub obrotów. Wentylator wrócił do płyty.", "A temperature or speed reading was lost. The fan is back with the board."),
    "still": ("Wentylator stanął. Oddany płycie.", "The fan stood still. Given back to the board."),
    "user": ("Zatrzymane. Wentylator wrócił do ustawień płyty.", "Stopped. The fan is back on the board's settings."),
    "exit": ("Program się zamknął, wentylator wrócił do płyty.", "The program closed, the fan went back to the board."),
    "error": ("Coś poszło nie tak, wentylator wrócił do płyty.", "Something went wrong, the fan is back with the board."),
}
NOT_GIVEN = ("Płyta jeszcze nie potwierdziła przejęcia. Strażnik próbuje dalej. Pewny sposób: wyłącz komputer i włącz go ponownie.",
             "The board has not confirmed yet. The guard keeps trying. The sure way: shut the computer down and start it again.")


def why_text(code: str, lang: str = "pl") -> str:
    pair = WHY.get(code)
    return pair[0 if lang == "pl" else 1] if pair else ""
