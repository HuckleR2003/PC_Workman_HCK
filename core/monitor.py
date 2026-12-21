# core/monitor.py
from import_core import register_component
import time
import threading
import psutil
from utils.process_table import Load

try:
    import GPUtil
    _GPUS_AVAILABLE = True
except Exception:
    _GPUS_AVAILABLE = False


class Monitor:
    def __init__(self):
        self.name = "core.monitor"
        self._cached_snapshot = None
        self._snapshot_lock = threading.Lock()
        self._bg_running = False
        self._load = Load()
        register_component(self.name, self)

    def start_background_collection(self, interval=1.0):
        if self._bg_running:
            return
        self._bg_running = True
        self._bg_interval = interval
        t = threading.Thread(target=self._bg_collect_loop, daemon=True)
        t.start()
        print("[Monitor] Background collection started")

    def stop_background_collection(self):
        self._bg_running = False

    def _bg_collect_loop(self):
        while self._bg_running:
            try:
                snap = self._collect_snapshot()
                with self._snapshot_lock:
                    self._cached_snapshot = snap
            except Exception as e:
                print(f"[Monitor] BG collection error: {e}")
            time.sleep(self._bg_interval)

    def _get_gpu_percent(self):
        # NVIDIA first (nvidia-smi through GPUtil). Without it (AMD, Intel,
        # no driver tools) Windows' own "GPU Engine" counters, the ones Task
        # Manager shows (2026-11-28: AMD and Intel read 0 % here, always).
        if _GPUS_AVAILABLE and getattr(self, "_nv_misses", 0) < 3:
            try:
                gpus = GPUtil.getGPUs()
                if gpus:
                    self._nv_misses = 0
                    vals = [g.load * 100.0 for g in gpus]
                    return round(sum(vals) / len(vals), 2)
            except Exception:
                pass
            # three misses in a row: no NVIDIA here, stop starting nvidia-smi
            self._nv_misses = getattr(self, "_nv_misses", 0) + 1
        try:
            from core.gpu_engine_load import gpu_engine_load
            v = gpu_engine_load.read()
            return float(v) if v is not None else 0.0
        except Exception:
            return 0.0

    def _collect_snapshot(self):
        ts = time.time()
        cpu = psutil.cpu_percent(interval=None)  # non-blocking
        ram = psutil.virtual_memory().percent
        gpu = self._get_gpu_percent()

        # PID 0 = System Idle Process (represents idle CPU time, not a real workload)
        _SKIP_NAMES = {"system idle process", "idle"}
        # psutil per-process cpu_percent is scaled to ONE core (0..100*n).
        # Undivided, a single busy thread on a 12-thread CPU reads "100%"
        # while the machine sits at 8% - dashboards ranked it absurdly and
        # proactive spike alerts fired for nothing (2026-07-18 fix). Divide
        # so every consumer sees % of the WHOLE machine, same scale as total.
        n_cores = psutil.cpu_count(logical=True) or 1
        procs = self._from_table(n_cores, _SKIP_NAMES)
        if procs is None:
            procs = self._from_psutil(n_cores, _SKIP_NAMES)

        return {
            'timestamp': ts,
            'cpu_percent': round(cpu, 2),
            'ram_percent': round(ram, 2),
            'gpu_percent': round(gpu, 2),
            'processes': procs
        }

    def _from_table(self, n_cores, skip):
        """One question to Windows for all processes (2026-12-12)."""
        rows = self._load.look()
        if rows is None:
            return None
        return [{'pid': pid, 'name': name,
                 'cpu_percent': round(min(load / n_cores, 100.0), 2),
                 'ram_MB': round(ram, 2)}
                for pid, name, load, ram in rows if name.lower() not in skip]

    def _from_psutil(self, n_cores, skip):
        procs = []
        for p in psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_info']):
            try:
                info = p.info
                name = (info.get('name') or '').strip()
                if info.get('pid') == 0 or name.lower() in skip:
                    continue
                cpu_p = (info.get('cpu_percent') or 0.0) / n_cores
                mem_info = info.get('memory_info')
                ram_mb = (mem_info.rss / (1024*1024)) if mem_info else 0.0
                procs.append({
                    'pid': info.get('pid'),
                    'name': name,
                    'cpu_percent': round(cpu_p, 2),
                    'ram_MB': round(ram_mb, 2)
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return procs

    def read_snapshot(self):
        with self._snapshot_lock:
            if self._cached_snapshot is not None:
                return self._cached_snapshot
        return self._collect_snapshot()

    def top_processes(self, n=6, by='cpu'):
        snap = self.read_snapshot()
        procs = snap.get('processes', [])
        if by == 'ram':
            key = lambda p: p.get('ram_MB', 0.0)
        elif by == 'cpu+ram':
            key = lambda p: (p.get('cpu_percent', 0.0) + (p.get('ram_MB', 0.0) / 1024.0))
        else:
            key = lambda p: p.get('cpu_percent', 0.0)

        procs_sorted = sorted(procs, key=key, reverse=True)
        return procs_sorted[:n]


monitor = Monitor()
