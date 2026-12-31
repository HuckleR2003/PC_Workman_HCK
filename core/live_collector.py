"""
core/live_collector.py - THE single always-on producer for live sensor data.

Root-cause fix (2026-07-04): live_sensors used to be fed by UI pages (My PC,
Fan Dashboard) - so the In-Game Overlay showed "--", Monitoring said
"Collecting data…" forever and the learning engines got zero samples unless
the right page happened to be open. This daemon runs from startup, every
2 seconds, no UI required. Pages become consumers (their own writes remain
harmless: same fetchers, same caches, same values).

Data intake per tick:
  · psutil        - CPU load / freq / core counts, RAM, disks (every 5th tick)
  · nvidia-smi    - GPU temp/load/VRAM/power/clocks (self-cached 1.5 s)
  · OHM/LHM web   - motherboard volts + temps (ports 8085/8086, cached 4 s)
  · LHM/OHM WMI or HWiNFO shared memory (core/sensor_sources) when no web
                    server answers: CPU temperature and power, board, fans,
                    GPU temperature for cards nvidia-smi does not know.
                    Measured or nothing: no value is computed from load.

Also maintains per-session min/max in live_sensors["session_hist"]
(canonical keys: cpu_load, cpu_temp, gpu_temp, gpu_load, cpu_power, gpu_power).
"""
from __future__ import annotations

import threading
import time
from utils.win_tools import win_tool

try:
    from import_core import register_component, update_status, STATUS_OK, STATUS_STARTING
    _HAS_REGISTRY = True
except Exception:
    _HAS_REGISTRY = False

TICK_S = 2.0

# ── nvidia-smi cache (moved from ui/components/yourpc_page.py) ────────────────
_GPU_SMI: dict = {}
_GPU_SMI_TS: float = 0.0
# clocks_throttle_reasons.active (why the clock is held back, 2026-12-07);
# a driver that does not know the field fails the whole query, so it is
# dropped after the first failure and the basic query runs as before.
_SMI_REASONS = True
_SMI_BASE = ("temperature.gpu,power.draw,clocks.gr,clocks.mem,"
             "utilization.gpu,memory.used,memory.total,fan.speed,name")


def _smi_num(x: str) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return -1.0


def _smi_mask(x: str):
    """'0x0000000000000004' -> 4; None when unreadable ('[N/A]')."""
    try:
        return int(str(x).strip(), 16)
    except (TypeError, ValueError):
        return None


def fetch_gpu_smi() -> dict:
    """GPU stats via nvidia-smi, cached 1.5 s. {} / ok=False when unavailable."""
    global _GPU_SMI, _GPU_SMI_TS, _SMI_REASONS
    import subprocess as _sp
    if time.time() - _GPU_SMI_TS < 1.5:
        return _GPU_SMI
    _GPU_SMI_TS = time.time()

    def _run(fields):
        return _sp.run(
            [win_tool("nvidia-smi"), f"--query-gpu={fields}", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, errors="replace", timeout=3,
            creationflags=getattr(_sp, "CREATE_NO_WINDOW", 0),
        )
    try:
        reasons = None
        r = None
        if _SMI_REASONS:
            r = _run(_SMI_BASE + ",clocks_throttle_reasons.active")
            if r.returncode == 0:
                head, _, last = r.stdout.strip().splitlines()[0].rpartition(",")
                reasons = _smi_mask(last)
                r.stdout = head
            else:
                _SMI_REASONS = False
                r = None
        if r is None:
            r = _run(_SMI_BASE)
        if r.returncode == 0:
            p = [x.strip() for x in r.stdout.strip().split(",")]
            _GPU_SMI = {
                "temp":      float(p[0]),
                "power":     float(p[1]),
                "clk_gr":    int(p[2]),
                "clk_mem":   int(p[3]),
                "usage":     float(p[4]),
                "mem_used":  int(p[5]),
                "mem_total": int(p[6]),
                # fan.speed is "[N/A]" on cards without a readable fan
                # (laptops); -1 then (2026-11-21, DeepMonitor's GPU fan row)
                "fan_pct":   _smi_num(p[7]) if len(p) > 8 else -1.0,
                "name":      (p[8] if len(p) > 8 else p[7] if len(p) > 7 else "NVIDIA GPU"),
                "ok":        True,
                "reasons":   reasons,   # NVML bitmask or None
            }
    except Exception:
        _GPU_SMI.setdefault("ok", False)
    return _GPU_SMI


# ── OHM/LHM motherboard sensors (moved from ui/components/yourpc_page.py) ─────
_MB_CACHE: dict = {"volt_12v": -1.0, "volt_5v": -1.0, "volt_33v": -1.0,
                   "volt_vcore": -1.0, "volt_gpu": -1.0,
                   "temp_sys": -1.0, "temp_vrm": -1.0, "source": ""}
_MB_CACHE_TS: float = 0.0


def _lhm_number(value) -> float | None:
    """'43,5 °C' / '12,120 V' / '1 200 RPM' -> float.

    LHM writes numbers in the Windows regional format. On a Polish (German,
    French, Russian...) Windows the decimal separator is a comma, and
    float("43,5") failed: every temperature and voltage with a fraction was
    dropped, only whole fan speeds got through (found 2026-11-20 on the
    author's PC: "the server runs and nothing is recorded")."""
    if not isinstance(value, str):
        return None
    v = value.strip().replace(" ", " ").replace(" ", " ")
    parts = v.split()
    if not parts:
        return None
    # "1 200 RPM": a thousands separator written as a space
    num = parts[0]
    if len(parts) >= 3 and parts[1].isdigit() and len(parts[1]) == 3:
        num += parts[1]
    try:
        return float(num.replace(",", "."))
    except ValueError:
        return None


# CPU temperature from the LHM tree, best first. SensorId is
# "/intelcpu/0/temperature/N" or "/amdcpu/0/temperature/N".
_CPU_TEMP_NAMES = ("cpu package", "core (tctl/tdie)", "cpu (tctl/tdie)", "core (tctl)",
                   "tdie", "package", "core max")
# GPU temperature (LHM "GPU Core", HWiNFO "GPU Temperature"), used when
# nvidia-smi does not answer (an AMD or Intel card); CPU package power
_GPU_TEMP_NAMES = ("gpu core", "gpu temperature")
_CPU_POWER_NAMES = ("cpu package", "package", "cpu package power")


def _walk_sensor_tree(node: dict, acc: dict) -> None:
    """Fold one OHM/LHM data.json node (recursively) into `acc`.
    Module-level so tests can feed it synthetic trees without a web server.

    "CPU Core"/"GPU Core" exist under Temperatures AND Voltages in the LHM
    tree - the unit in Value ("1.224 V" vs "45.0 °C") is the only reliable
    discriminator, so the voltage branches require a V-suffixed value."""
    text  = node.get("Text", "")
    value = node.get("Value", "")
    num = _lhm_number(value)
    if num is not None:
        tl = text.lower()
        sid = str(node.get("SensorId") or "").lower()
        is_temp = (str(node.get("Type") or "").lower() == "temperature"
                   or (isinstance(value, str) and value.strip().endswith("C")))
        if is_temp and tl in _CPU_TEMP_NAMES and num > 0 and (
                "cpu/" in sid or not sid):
            rank = _CPU_TEMP_NAMES.index(tl)
            if rank < acc.get("_cpu_temp_rank", 99):
                acc["cpu_temp"] = num
                acc["_cpu_temp_rank"] = rank
        if is_temp and tl in _GPU_TEMP_NAMES and num > 0 and (
                "gpu" in sid or not sid) and "gpu_temp" not in acc:
            acc["gpu_temp"] = num
        is_watt = isinstance(value, str) and value.strip().endswith(" W")
        if is_watt and tl in _CPU_POWER_NAMES and num > 0 and (
                "cpu/" in sid or not sid) and "cpu_power" not in acc:
            acc["cpu_power"] = num
        is_volt = isinstance(value, str) and value.strip().endswith("V") \
            and not value.strip().endswith("mV")
        is_rpm = isinstance(value, str) and value.strip().upper().endswith("RPM")
        if is_rpm:
            # Fan speed (2026-11-14). Checked FIRST: a node called
            # "System Fan #1" used to fall into the "system" branch below and
            # was stored as the motherboard TEMPERATURE (1200 "degrees").
            acc.setdefault("fans", []).append(
                {"name": text.strip() or "Fan", "rpm": int(num)})
        elif is_volt and ("vcore" in tl.replace(" ", "")
                        or ("cpu" in tl and "core" in tl)):
            # the board's Vcore or the CPU's own "CPU Core"; the per-core
            # "CPU Core #1..#6" used to overwrite it, the last one won
            if "#" not in tl or "volt_vcore" not in acc:
                acc["volt_vcore"] = num
        elif is_volt and "gpu" in tl and ("core" in tl or tl == "gpu"):
            acc["volt_gpu"] = num
        elif "+12" in tl:
            acc["volt_12v"] = num
        elif "+5" in tl and "12" not in tl:
            acc["volt_5v"] = num
        elif "+3.3" in tl or "3.3v" in tl or tl in ("avcc3", "3vcc", "+3v3", "3vsb"):
            acc["volt_33v"] = num
        elif not is_temp:
            pass
        elif sid.startswith("/lpc/"):
            # every temperature of the board's sensor chip, named as LHM
            # names them, for DeepMonitor's Motherboard rows and the false
            # sensor check (2026-11-21); System/VRM picks stay below
            acc.setdefault("mb_temps", []).append({"name": text.strip() or "Temperature", "c": num})
            if "vrm" in tl and "temp" not in tl:
                acc["temp_vrm"] = num
            elif ("motherboard" in tl or tl == "system" or "systin" in tl or "temp1" in tl):
                acc["temp_sys"] = num
        elif "vrm" in tl and "temp" not in tl:
            acc["temp_vrm"] = num
        elif ("motherboard" in tl or tl == "system" or "systin" in tl
              or "temp1" in tl):
            acc["temp_sys"] = num
    for child in node.get("Children", []):
        _walk_sensor_tree(child, acc)


# 2.0.0 (2026-12-08): the 1.5-3.5 s freezes in DeepMonitor and My PC.
# Without OHM/LHM running, Windows refuses a connection to "localhost" only
# after ~1.6 s (it tries ::1, then 127.0.0.1, with SYN retries), and the old
# probe asked two ports from the UI thread every 4 s: 3.3 s frozen each time,
# measured on Marcin's PC and in the stall probe. Now:
#  - 127.0.0.1 with a 0.25 s connect check before any HTTP request;
#  - nobody answered: the next probe waits 20 s, not 4;
#  - called from the UI thread, it never waits: the last result comes back at
#    once and a fresh one is fetched on a background thread.
_MB_ABSENT_RETRY_S = 20.0
_MB_FRESH_S = 4.0
_MB_LOCK = threading.Lock()
_MB_BUSY = {"on": False}


def _port_open(port: int, timeout: float = 0.25) -> bool:
    import socket
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=timeout):
            return True
    except OSError:
        return False


def _probe_mb_sensors() -> dict:
    result = {"volt_12v": -1.0, "volt_5v": -1.0, "volt_33v": -1.0,
              "volt_vcore": -1.0, "volt_gpu": -1.0,
              "temp_sys": -1.0, "temp_vrm": -1.0, "cpu_temp": -1.0,
              "source": "", "fans": []}
    try:
        import json
        from core import local_http
        for port, src in [(8085, "ohm"), (8086, "lhm")]:
            if not _port_open(port):
                continue
            try:
                raw = local_http.fetch(
                    f"http://127.0.0.1:{port}/data.json", 0.8).decode("utf-8")
                data = json.loads(raw)
                result["answered"] = port
                acc: dict = {}
                _walk_sensor_tree(data, acc)
                acc.pop("_cpu_temp_rank", None)
                if (any(v > 0 for v in acc.values() if isinstance(v, float))
                        or acc.get("fans")):
                    result.update(acc)
                    # LHM also serves on 8085 (its default); only LHM puts
                    # SensorId in the tree, so name the source by that
                    result["source"] = "lhm" if '"SensorId"' in raw else src
                    break
            except Exception:
                continue
    except Exception:
        pass
    if not result["source"]:
        # no web server: LHM/OHM over WMI or HWiNFO's shared memory
        # (core/sensor_sources.py), the same walker reads their answer
        try:
            from core import sensor_sources
            nodes, src = sensor_sources.probe()
            if nodes:
                acc: dict = {}
                _walk_sensor_tree({"Children": nodes}, acc)
                acc.pop("_cpu_temp_rank", None)
                result.update(acc)
                result["answered"] = src
                result["source"] = src
        except Exception:
            pass
    # PawnIO goes first for the CPU temperature when it is installed and this
    # copy runs as administrator (core/pawnio_temp.py); the sensor program
    # above still gives voltages, fans and the board (2026-12-25)
    try:
        from core import pawnio_temp
        t = pawnio_temp.cpu_temp()
        if t is not None:
            result["cpu_temp"] = float(t)
            result["cpu_temp_by"] = "pawnio"
            if not result["source"]:
                result["source"] = "pawnio"
                result["answered"] = "pawnio"
    except Exception:
        pass
    return result


def _mb_max_age() -> float:
    return _MB_FRESH_S if _MB_CACHE.get("answered") else _MB_ABSENT_RETRY_S


def _mb_refresh() -> None:
    global _MB_CACHE, _MB_CACHE_TS
    try:
        res = _probe_mb_sensors()
        with _MB_LOCK:
            _MB_CACHE = res
            _MB_CACHE_TS = time.time()
    finally:
        _MB_BUSY["on"] = False


def fetch_mb_sensors(block=None) -> dict:
    """Probe OHM (8085) then LHM (8086) web servers for volts/temps.
    Rails: MB 12V/5V/3.3V + CPU VCore + GPU core (2026-07-17, so voltage
    learning covers CPU / GPU / MB, not just the board).
    Returns floats, -1.0 when missing; 'source' is ''/'ohm'/'lhm'.
    Fresh for 4 s, or 20 s when nothing answered. block=None: waits only off
    the UI thread; on the UI thread it returns the last result at once and
    refreshes in the background."""
    global _MB_CACHE, _MB_CACHE_TS
    if time.time() - _MB_CACHE_TS < _mb_max_age() and _MB_CACHE_TS > 0:
        return _MB_CACHE
    if block is None:
        block = threading.current_thread() is not threading.main_thread()
    if block:
        res = _probe_mb_sensors()
        with _MB_LOCK:
            _MB_CACHE = res
            _MB_CACHE_TS = time.time()
        return res
    if not _MB_BUSY["on"]:
        _MB_BUSY["on"] = True
        threading.Thread(target=_mb_refresh, daemon=True, name="mb_sensors_probe").start()
    return _MB_CACHE


def _cpu_temp(cpu_load: float = -1.0) -> tuple:
    """(temp_c, "sensor") when a sensor measured it, else (-1.0, "").
    Never computed from load (fix 25.12.2026); cpu_load stays for callers."""
    try:
        from core.hardware_sensors import get_hardware_sensors
        cpu = get_hardware_sensors()._get_cpu_sensors()
        for v in cpu.get("sensors", {}).values():
            if v.get("type") == "temperature" and float(v.get("raw", -1)) > 0:
                return float(v["raw"]), "sensor"
    except Exception:
        pass
    return -1.0, ""


class LiveCollector:
    """Background daemon: fills hck_gpt.data.live_sensors every TICK_S seconds."""

    _SESSION_KEYS = ("cpu_load", "cpu_temp", "gpu_temp", "gpu_load",
                     "cpu_power", "gpu_power")

    def __init__(self):
        self._stop = threading.Event()
        self._thread = None
        self._tick = 0
        if _HAS_REGISTRY:
            try:
                register_component("core.live_collector", self, STATUS_STARTING)
            except Exception:
                pass

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True,
                                        name="live_collector")
        self._thread.start()
        # drive health and temperature: own thread, every 60 s (Get-PhysicalDisk
        # takes 1-2 s, cached 30 min; the IOCTLs about 10 ms) - core/disk_health.py
        try:
            from core import disk_health as _dh
            _dh.start()
        except Exception:
            pass
        if _HAS_REGISTRY:
            try:
                update_status("core.live_collector", STATUS_OK, "collecting")
            except Exception:
                pass

    def stop(self) -> None:
        self._stop.set()

    # ── main loop ─────────────────────────────────────────────────────────────
    def _loop(self) -> None:
        while not self._stop.is_set():
            try:
                self._collect_once()
            except Exception:
                pass
            self._stop.wait(TICK_S)

    @staticmethod
    def _sanity(patch: dict, mb: dict) -> None:
        """False sensors out (core/sensor_sanity.py): a flagged reading is
        written as -1 so alerts, the history database and the learned normal
        skip it; DeepMonitor shows the raw value marked, from `sensor_flags`
        and `mb_raw` (2026-11-21)."""
        try:
            from core.sensor_sanity import sanity
        except Exception:
            return
        sanity.note_load(patch.get("cpu_load"))
        raw = {}
        if patch.get("cpu_temp_src") == "sensor":
            raw["cpu_temp"] = patch.get("cpu_temp", -1.0)
            if sanity.check("cpu_temp", raw["cpu_temp"], "temp"):
                patch["cpu_temp"] = -1.0
                patch["cpu_temp_src"] = "flagged"
        for key, kind in (("mb_temp_sys", "temp"), ("mb_temp_vrm", "temp"),
                          ("mb_volt_12v", "volt"), ("mb_volt_5v", "volt"),
                          ("mb_volt_33v", "volt"), ("mb_volt_vcore", "volt"),
                          ("mb_volt_gpu", "volt")):
            v = patch.get(key, -1.0)
            raw[key] = v
            if v is not None and v >= 0 and sanity.check(key, v, kind):
                patch[key] = -1.0
        for t in patch.get("mb_temps", []):
            t["flag"] = sanity.check("mbt:" + t["name"], t["c"], "temp")
        patch["mb_raw"] = raw
        patch["sensor_flags"] = sanity.flags()

    def _collect_once(self) -> None:
        from hck_gpt.data import live_sensors as ls
        self._tick += 1
        patch: dict = {}

        # CPU basics (psutil)
        try:
            import psutil
            from utils.cpu_sampler import percent as _cpu_pct
            patch["cpu_load"] = float(_cpu_pct("live_collector"))
            # The real clock (2026-11-20). psutil reports the BASE clock on
            # Windows ("2500 MHz" on an i5-12400F running at 4400), and every
            # screen that read cpu_mhz showed it: My PC's "Current", the
            # Performance bar at "2500 / 2500 MHz max" in red. The
            # "% Processor Performance" counter gives what the cores run at;
            # this thread can afford its quarter-second window.
            clk = {}
            try:
                from core.pc_insight import cpu_clock, cpu_profile
                clk = cpu_clock(0.25)
                if self._tick == 1 or not getattr(self, "_boost", None):
                    self._boost = float(cpu_profile().get("boost") or 0)
            except Exception:
                clk = {}
            f = psutil.cpu_freq()
            if clk.get("limit_pct") is not None:
                patch["cpu_limit_pct"] = float(clk["limit_pct"])
            if clk.get("actual"):
                patch["cpu_mhz"] = float(clk["actual"])
            elif f:
                patch["cpu_mhz"] = float(f.current)
            if getattr(self, "_boost", 0):
                patch["cpu_boost"] = self._boost
            elif f and f.max:
                patch["cpu_boost"] = float(f.max)
            if self._tick == 1:
                patch["cpu_cores_p"] = psutil.cpu_count(logical=False) or -1
                patch["cpu_cores_l"] = psutil.cpu_count(logical=True) or -1
        except Exception:
            pass

        # CPU temperature (measured by a sensor program, or -1)
        temp, src = _cpu_temp(patch.get("cpu_load", -1.0))
        patch["cpu_temp"] = temp
        patch["cpu_temp_src"] = src

        # GPU (nvidia-smi, self-cached)
        smi = fetch_gpu_smi()
        ok = bool(smi.get("ok"))
        patch["gpu_ok"] = ok
        if ok:
            patch["gpu_temp"]     = smi.get("temp", -1.0)
            patch["gpu_load"]     = smi.get("usage", -1.0)
            patch["gpu_power"]    = smi.get("power", -1.0)
            patch["gpu_clk_gr"]   = float(smi.get("clk_gr", -1))
            patch["gpu_clk_mem"]  = float(smi.get("clk_mem", -1))
            patch["gpu_vram_mb"]  = float(smi.get("mem_used", -1))
            total = max(smi.get("mem_total", 0), 1)
            patch["gpu_vram_pct"] = smi.get("mem_used", 0) / total * 100.0
            if smi.get("name"):
                patch["gpu_name"] = smi["name"]
            patch["gpu_fan_pct"] = float(smi.get("fan_pct", -1.0))

        # Why a clock is held back (core/throttle.py, 2026-12-07)
        try:
            from core import throttle as _thr
            if self._tick % 15 == 1:      # battery state every 30 s
                try:
                    import psutil
                    b = psutil.sensors_battery()
                    self._on_battery = bool(b is not None and b.power_plugged is False)
                except Exception:
                    self._on_battery = False
            patch["cpu_limit"] = _thr.cpu_reasons(
                patch.get("cpu_limit_pct", -1.0), patch.get("cpu_load"),
                patch.get("cpu_temp"), patch.get("cpu_temp_src", ""),
                getattr(self, "_on_battery", False))
            patch["gpu_limit"] = (_thr.gpu_reasons(smi.get("reasons"), patch.get("gpu_load"))
                                  if ok else [])
            patch["gpu_limit_known"] = bool(ok and smi.get("reasons") is not None)
        except Exception:
            pass

        # Motherboard volts/temps (OHM/LHM web, self-cached)
        mb = fetch_mb_sensors()
        patch["mb_volt_12v"] = mb.get("volt_12v", -1.0)
        patch["mb_volt_5v"]  = mb.get("volt_5v", -1.0)
        patch["mb_volt_33v"] = mb.get("volt_33v", -1.0)
        patch["mb_volt_vcore"] = mb.get("volt_vcore", -1.0)
        patch["mb_volt_gpu"]   = mb.get("volt_gpu", -1.0)
        patch["mb_temp_sys"] = mb.get("temp_sys", -1.0)
        patch["mb_temp_vrm"] = mb.get("temp_vrm", -1.0)
        patch["mb_source"]   = mb.get("source", "")
        patch["mb_temps"]    = [dict(t) for t in mb.get("mb_temps", [])]
        if float(mb.get("cpu_power", -1.0) or -1.0) > 0:
            patch["cpu_power"] = float(mb["cpu_power"])
        if not ok and float(mb.get("gpu_temp", -1.0) or -1.0) > 0:
            # an AMD/Intel card: its temperature from LHM or HWiNFO
            patch["gpu_temp"] = float(mb["gpu_temp"])
        self._sanity(patch, mb)
        # Fan RPM: measured values only, [] when no sensor daemon answers.
        # core.fan_sensors is the one place the UI reads them from.
        try:
            from core import fan_sensors as _fans
            _fans.record(mb.get("fans", []), mb.get("source", ""))
            patch["fans"] = _fans.measured()
        except Exception:
            patch["fans"] = []

        # Disks - cheap but not free; every 5th tick (10 s)
        if self._tick % 5 == 1:
            try:
                import psutil
                disks = {}
                for p in psutil.disk_partitions():
                    try:
                        u = psutil.disk_usage(p.mountpoint)
                        disks[p.mountpoint] = {
                            "used_gb":  round(u.used / 1e9, 1),
                            "free_gb":  round(u.free / 1e9, 1),
                            "total_gb": round(u.total / 1e9, 1),
                            "pct":      round(u.percent, 1),
                        }
                    except Exception:
                        continue
                # drive temperature by letter (core/disk_health.py), so the
                # history keeps it in disk_json next to the usage
                try:
                    from core import disk_health as _dh
                    drives = _dh.snapshot()
                    patch["drives"] = drives
                    for d in drives:
                        if d.get("temp") is None:
                            continue
                        for dl in d.get("letters") or ():
                            for mount, e in disks.items():
                                if mount.upper().startswith(dl.upper()):
                                    e["temp"] = float(d["temp"])
                except Exception:
                    pass
                patch["disks"] = disks
            except Exception:
                pass

        # Session min/max fold (canonical keys; merge, never clobber others)
        try:
            hist = ls.get("session_hist") or {}
            for k in self._SESSION_KEYS:
                v = patch.get(k, -1.0)
                if v is None or v < 0:
                    continue
                lo, hi = hist.get(k, [v, v])
                hist[k] = [min(lo, v), max(hi, v)]
            patch["session_hist"] = hist
        except Exception:
            pass

        # which clock at which power: the map on the Overclock page
        try:
            from core import bench_state, clock_map
            now = time.monotonic()
            if not bench_state.active():
                clock_map.add(patch, now - getattr(self, "_map_t", now - TICK_S))
            self._map_t = now
        except Exception:
            pass

        ls.update(patch)


# ── Singleton ──────────────────────────────────────────────────────────────────
live_collector = LiveCollector()
