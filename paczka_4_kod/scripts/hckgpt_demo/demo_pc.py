"""demo_pc.py - the SIMULATED PC behind the hck_GPT web demo on pcworkman.dev.

hck_GPT itself is the real code from the public repository, unchanged. In the app it reads the
PC it runs on (psutil, the Windows event log, the registry, its own history database). In the
browser there is no Windows to read, so this module supplies one fixed, made-up gaming PC:

  * a small psutil with fixed readings (CPU, RAM, disks, processes);
  * a Windows event log with one sudden shutdown two days ago (Kernel-Power 41 + 6008);
  * empty stand-ins for the window toolkit (tkinter, PIL), which the chat engine never draws with.

Nothing here touches the visitor's machine and nothing is sent anywhere. Every number is invented
and the same for every visitor.
"""
from __future__ import annotations

import sys
import time
import types
from collections import namedtuple
from datetime import datetime, timezone

GB = 1024 ** 3
MB = 1024 ** 2

# ── The PC ────────────────────────────────────────────────────────────────
PC = {
    "cpu": "AMD Ryzen 5 5600",
    "cores": 6, "threads": 12, "mhz": 3500, "max_mhz": 4400,
    "gpu": "NVIDIA GeForce RTX 3060",
    "ram_total": 16 * GB,
    "cpu_load": 18.0,
}

# name, pid, RSS, CPU %, how many copies
PROCS = [
    ("chrome.exe", 4120, 2150 * MB, 3.1, 14),
    ("Discord.exe", 6312, 610 * MB, 0.8, 4),
    ("steamwebhelper.exe", 7740, 480 * MB, 0.4, 5),
    ("MsMpEng.exe", 3388, 310 * MB, 1.2, 1),
    ("Spotify.exe", 8124, 265 * MB, 0.6, 3),
    ("explorer.exe", 5016, 182 * MB, 0.3, 1),
    ("svchost.exe", 1204, 960 * MB, 0.9, 62),
    ("dwm.exe", 1580, 140 * MB, 1.0, 1),
    ("OneDrive.exe", 9032, 120 * MB, 0.1, 1),
    ("NVIDIA Share.exe", 9480, 95 * MB, 0.1, 2),
    ("RuntimeBroker.exe", 9920, 60 * MB, 0.0, 4),
    ("System", 4, 2 * MB, 0.5, 1),
]

SYS32 = "C:\\Windows\\System32\\"
EXE = {
    "chrome.exe": "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
    "Discord.exe": "C:\\Users\\Demo\\AppData\\Local\\Discord\\app-1.0.9175\\Discord.exe",
    "steamwebhelper.exe": "C:\\Program Files (x86)\\Steam\\bin\\cef\\cef.win7x64\\steamwebhelper.exe",
    "MsMpEng.exe": "C:\\ProgramData\\Microsoft\\Windows Defender\\Platform\\4.18.25110.5-0\\MsMpEng.exe",
    "Spotify.exe": "C:\\Users\\Demo\\AppData\\Roaming\\Spotify\\Spotify.exe",
    "explorer.exe": "C:\\Windows\\explorer.exe",
    "svchost.exe": SYS32 + "svchost.exe",
    "dwm.exe": SYS32 + "dwm.exe",
    "OneDrive.exe": "C:\\Users\\Demo\\AppData\\Local\\Microsoft\\OneDrive\\OneDrive.exe",
    "NVIDIA Share.exe": "C:\\Program Files\\NVIDIA Corporation\\NVIDIA app\\CEF\\NVIDIA Share.exe",
    "RuntimeBroker.exe": SYS32 + "RuntimeBroker.exe",
    "System": "",
}

DISKS = [  # mount, total, used, fstype
    ("C:\\", 476 * GB, 371 * GB, "NTFS"),
    ("D:\\", 931 * GB, 382 * GB, "NTFS"),
]

BOOT_AGO_S = 5 * 3600 + 12 * 60


# ── stand-ins for the window toolkit ──────────────────────────────────────
class _Any:
    def __init__(self, *a, **k): pass
    def __call__(self, *a, **k): return _Any()
    def __getattr__(self, n): return _Any()
    def __iter__(self): return iter(())
    def __bool__(self): return False
    def __mro_entries__(self, bases): return (object,)


class _StubMod(types.ModuleType):
    __path__: list = []

    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return _Any


GUI = ["tkinter", "tkinter.ttk", "tkinter.font", "tkinter.messagebox", "tkinter.filedialog",
       "tkinter.simpledialog", "tkinter.scrolledtext", "PIL", "PIL.Image", "PIL.ImageTk",
       "PIL.ImageDraw", "PIL.ImageFont", "PIL.ImageFilter", "PIL.ImageOps", "PIL.ImageGrab"]


# ── psutil ────────────────────────────────────────────────────────────────
def _psutil() -> types.ModuleType:
    m = types.ModuleType("psutil")
    m.__dict__["__demo__"] = True
    svmem = namedtuple("svmem", "total available percent used free")
    sswap = namedtuple("sswap", "total used free percent sin sout")
    sdiskusage = namedtuple("sdiskusage", "total used free percent")
    sdiskpart = namedtuple("sdiskpart", "device mountpoint fstype opts")
    scpufreq = namedtuple("scpufreq", "current min max")
    pmem = namedtuple("pmem", "rss vms")
    scputimes = namedtuple("scputimes", "user system idle interrupt dpc")
    snetio = namedtuple("snetio", "bytes_sent bytes_recv packets_sent packets_recv errin errout dropin dropout")
    sdiskio = namedtuple("sdiskio", "read_count write_count read_bytes write_bytes read_time write_time")

    class Error(Exception): pass
    class NoSuchProcess(Error): pass
    class AccessDenied(Error): pass
    class ZombieProcess(NoSuchProcess): pass
    class TimeoutExpired(Error): pass

    m.Error, m.NoSuchProcess, m.AccessDenied, m.ZombieProcess, m.TimeoutExpired = (
        Error, NoSuchProcess, AccessDenied, ZombieProcess, TimeoutExpired)
    m.STATUS_RUNNING, m.STATUS_ZOMBIE, m.STATUS_STOPPED, m.STATUS_SLEEPING = "running", "zombie", "stopped", "sleeping"
    m.POWER_TIME_UNLIMITED, m.POWER_TIME_UNKNOWN = -2, -1
    m.IDLE_PRIORITY_CLASS, m.BELOW_NORMAL_PRIORITY_CLASS, m.NORMAL_PRIORITY_CLASS = 64, 16384, 32
    m.HIGH_PRIORITY_CLASS, m.ABOVE_NORMAL_PRIORITY_CLASS, m.REALTIME_PRIORITY_CLASS = 128, 32768, 256
    m.WINDOWS, m.LINUX, m.MACOS = True, False, False
    m.version_info = (6, 1, 0)

    rows = []
    for name, pid, rss, cpu, copies in PROCS:
        for i in range(copies):
            share = rss / copies
            rows.append((name, pid + i * 4, int(share), cpu / copies))
    by_pid = {r[1]: r for r in rows}
    started = time.time() - BOOT_AGO_S

    class Process:
        def __init__(self, pid=None):
            if pid is None:
                pid = 4120
            if pid not in by_pid:
                raise NoSuchProcess(pid)
            self.pid = pid
            self._r = by_pid[pid]
            self.info = {}

        def name(self): return self._r[0]
        def exe(self): return EXE.get(self._r[0], "C:\\Program Files\\" + self._r[0])
        def cmdline(self): return [self.exe()]
        def username(self): return "DEMO-PC\\Demo"
        def status(self): return "running"
        def create_time(self): return started + 60
        def ppid(self): return 1
        def parent(self): return None
        def children(self, recursive=False): return []
        def num_threads(self): return 12
        def memory_info(self): return pmem(self._r[2], self._r[2] * 2)
        def memory_full_info(self): return self.memory_info()
        def memory_percent(self): return self._r[2] * 100.0 / PC["ram_total"]
        def cpu_percent(self, interval=None): return self._r[3]
        def cpu_times(self): return scputimes(10.0, 5.0, 0.0, 0.0, 0.0)
        def nice(self, value=None): return 32
        def io_counters(self): return sdiskio(0, 0, 0, 0, 0, 0)
        def open_files(self): return []
        def connections(self, kind="inet"): return []
        net_connections = connections
        def is_running(self): return True
        def oneshot(self):
            import contextlib
            return contextlib.nullcontext()
        def as_dict(self, attrs=None, ad_value=None):
            out = {}
            for a in attrs or ["pid", "name", "memory_info", "cpu_percent", "exe", "status", "create_time"]:
                v = getattr(self, a, None)
                try:
                    out[a] = v() if callable(v) else v
                except Exception:
                    out[a] = ad_value
            return out
        # actions do nothing in the demo
        def kill(self): raise AccessDenied(self.pid)
        terminate = suspend = resume = kill
        def wait(self, timeout=None): return None

    def process_iter(attrs=None, ad_value=None):
        for pid in list(by_pid):
            p = Process(pid)
            p.info = p.as_dict(attrs, ad_value) if attrs else {}
            yield p

    used = int(sum(r[2] for r in rows) + 2.9 * GB)   # plus what Windows keeps for itself
    total = PC["ram_total"]
    m.Process = Process
    m.process_iter = process_iter
    m.pids = lambda: list(by_pid)
    m.pid_exists = lambda pid: pid in by_pid
    m.virtual_memory = lambda: svmem(total, total - used, round(used * 100.0 / total, 1), used, total - used)
    m.swap_memory = lambda: sswap(8 * GB, int(1.2 * GB), int(6.8 * GB), 15.0, 0, 0)
    m.cpu_count = lambda logical=True: PC["threads"] if logical else PC["cores"]
    m.cpu_percent = lambda interval=None, percpu=False: ([PC["cpu_load"]] * PC["threads"] if percpu else PC["cpu_load"])
    m.cpu_freq = lambda percpu=False: scpufreq(PC["mhz"], 0.0, PC["max_mhz"])
    def cpu_times(percpu=False):
        # grows with the clock at the simulated load, so samplers that compare two readings get it
        t = time.time() - started
        one = scputimes(t * PC["cpu_load"] / 100 * 0.7, t * PC["cpu_load"] / 100 * 0.3, t * (1 - PC["cpu_load"] / 100), 0.0, 0.0)
        return [one] * PC["threads"] if percpu else scputimes(*(v * PC["threads"] for v in one))
    m.cpu_times = cpu_times
    m.cpu_times_percent = lambda interval=None, percpu=False: scputimes(12.0, 6.0, 82.0, 0.0, 0.0)
    m.boot_time = lambda: started
    m.disk_partitions = lambda all=False: [sdiskpart(d[0], d[0], d[3], "rw,fixed") for d in DISKS]

    def disk_usage(path):
        p = str(path)[:1].upper()
        for mount, tot, use, _ in DISKS:
            if mount[:1] == p:
                return sdiskusage(tot, use, tot - use, round(use * 100.0 / tot, 1))
        mount, tot, use, _ = DISKS[0]
        return sdiskusage(tot, use, tot - use, round(use * 100.0 / tot, 1))
    m.disk_usage = disk_usage
    m.disk_io_counters = lambda perdisk=False, nowrap=True: sdiskio(1_200_000, 900_000, 48 * GB, 31 * GB, 0, 0)
    m.net_io_counters = lambda pernic=False, nowrap=True: snetio(2 * GB, 11 * GB, 0, 0, 0, 0, 0, 0)
    m.net_if_stats = lambda: {}
    m.net_if_addrs = lambda: {}
    m.net_connections = lambda kind="inet": []
    m.sensors_battery = lambda: None          # a desktop
    m.sensors_temperatures = lambda fahrenheit=False: {}
    m.sensors_fans = lambda: {}
    m.users = lambda: []

    def win_service_get(name):
        raise NoSuchProcess(name)
    m.win_service_get = win_service_get
    m.win_service_iter = lambda: iter(())
    return m


# ── the Windows event log ─────────────────────────────────────────────────
def _xml(eid, prov, ts, data=""):
    when = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.1234567Z")
    return (f"<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System>"
            f"<Provider Name='{prov}' Guid='{{0}}'/><EventID>{eid}</EventID><Level>1</Level>"
            f"<TimeCreated SystemTime='{when}'/></System><EventData>{data}</EventData></Event>")


def _at(days_back: int, hh: int, mm: int, ss: int) -> float:
    d = datetime.fromtimestamp(time.time() - days_back * 86400)
    return d.replace(hour=hh, minute=mm, second=ss, microsecond=0).timestamp()


def crash_times() -> list:
    """Two sudden shutdowns in the middle of a game: yesterday at 21:14:37 and nine days ago at 20:47:12."""
    return [_at(1, 21, 14, 37), _at(9, 20, 47, 12)]


def crash_time() -> float:
    return crash_times()[0]


def _events() -> list:
    """Each sudden shutdown as Windows writes it: Kernel-Power 41 at the next start and the 6008 note after it."""
    import struct
    out = []
    for cut in crash_times():
        boot = cut + 95
        d = datetime.fromtimestamp(cut)
        st = struct.pack("<8H", d.year, d.month, d.isoweekday() % 7, d.day, d.hour, d.minute, d.second, 0)
        out += [
            _xml(41, "Microsoft-Windows-Kernel-Power", boot,
                 "<Data Name='BugcheckCode'>0</Data><Data Name='SleepInProgress'>0</Data>"
                 "<Data Name='PowerButtonTimestamp'>0</Data><Data Name='ConnectedStandbyInProgress'>false</Data>"
                 "<Data Name='WHEABootErrorCount'>0</Data>"),
            _xml(6008, "EventLog", boot + 12,
                 f"<Data>{d:%H:%M:%S}</Data><Data>{d:%d.%m.%Y}</Data><Binary>{(st * 2).hex().upper()}</Binary>"),
        ]
    return out


def _win32evtlog() -> types.ModuleType:
    m = types.ModuleType("win32evtlog")
    m.EvtQueryChannelPath, m.EvtQueryReverseDirection, m.EvtRenderEventXml = 1, 0x200, 1

    class _Q:
        def __init__(self, channel):
            self.left = list(_events()) if channel == "System" else []

    def EvtQuery(channel, flags, query=None, *a, **k):
        return _Q(channel)

    def EvtNext(q, n, *a, **k):
        out, q.left = q.left[:n], q.left[n:]
        return out

    m.EvtQuery, m.EvtNext = EvtQuery, EvtNext
    m.EvtRender = lambda x, flags=1: x
    return m


# ── the registry (read only) ──────────────────────────────────────────────
HKCU, HKLM = 0x80000001, 0x80000002
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
REGISTRY = {
    (HKCU, RUN.lower()): [
        ("Discord", r'"C:\Users\Demo\AppData\Local\Discord\Update.exe" --processStart Discord.exe'),
        ("Steam", r'"C:\Program Files (x86)\Steam\steam.exe" -silent'),
        ("Spotify", r'"C:\Users\Demo\AppData\Roaming\Spotify\Spotify.exe" --autostart --minimized'),
        ("OneDrive", r'"C:\Users\Demo\AppData\Local\Microsoft\OneDrive\OneDrive.exe" /background'),
        ("Wallpaper Engine", r'"C:\Program Files (x86)\Steam\steamapps\common\wallpaper_engine\wallpaper32.exe" -autostart'),
        ("EpicGamesLauncher", r'"C:\Program Files (x86)\Epic Games\Launcher\Portal\Binaries\Win64\EpicGamesLauncher.exe" -silent'),
    ],
    (HKLM, RUN.lower()): [
        ("SecurityHealth", r"%windir%\system32\SecurityHealthSystray.exe"),
        ("RtkAudUService", r'"C:\Windows\System32\DriverStore\FileRepository\realtekservice.inf_amd64\RtkAudUService64.exe" -background'),
    ],
    (HKLM, r"system\currentcontrolset\control\session manager\power"): [("HiberbootEnabled", 1)],
    (HKLM, r"hardware\description\system\centralprocessor\0"): [("ProcessorNameString", "AMD Ryzen 5 5600 6-Core Processor")],
    (HKLM, r"software\microsoft\windows nt\currentversion"): [
        ("ProductName", "Windows 11 Home"), ("DisplayVersion", "25H2"), ("CurrentBuild", "26200"), ("UBR", 7462)],
}


def _winreg() -> types.ModuleType:
    m = types.ModuleType("winreg")
    m.HKEY_CURRENT_USER, m.HKEY_LOCAL_MACHINE, m.HKEY_CLASSES_ROOT, m.HKEY_USERS = HKCU, HKLM, 0x80000000, 0x80000003
    m.KEY_READ, m.KEY_WRITE, m.KEY_ALL_ACCESS, m.KEY_SET_VALUE, m.KEY_QUERY_VALUE = 0x20019, 0x20006, 0xF003F, 2, 1
    m.KEY_WOW64_64KEY, m.KEY_WOW64_32KEY, m.KEY_ENUMERATE_SUB_KEYS = 0x100, 0x200, 8
    m.REG_SZ, m.REG_EXPAND_SZ, m.REG_BINARY, m.REG_DWORD, m.REG_MULTI_SZ, m.REG_QWORD = 1, 2, 3, 4, 7, 11
    m.error = OSError

    class Key:
        def __init__(self, hive, path):
            self.k = (hive.k[0], hive.k[1] + "\\" + path.lower()) if isinstance(hive, Key) else (hive, path.lower().strip("\\"))
            if self.k not in REGISTRY:
                raise FileNotFoundError(2, "The system cannot find the file specified")
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def Close(self): pass

    def _type(v): return 4 if isinstance(v, int) else 1

    def OpenKey(hive, path, reserved=0, access=0x20019): return Key(hive, path)
    def EnumValue(key, i):
        rows = REGISTRY[key.k]
        if i >= len(rows):
            raise OSError(259, "No more data is available")
        return rows[i][0], rows[i][1], _type(rows[i][1])
    def QueryValueEx(key, name):
        for n, v in REGISTRY[key.k]:
            if n.lower() == (name or "").lower():
                return v, _type(v)
        raise FileNotFoundError(2, "The system cannot find the file specified")
    def EnumKey(key, i): raise OSError(259, "No more data is available")
    def QueryInfoKey(key): return 0, len(REGISTRY[key.k]), 0
    def denied(*a, **k): raise PermissionError(5, "Access is denied (demo: nothing can be changed)")

    m.OpenKey = m.OpenKeyEx = OpenKey
    m.EnumValue, m.QueryValueEx, m.EnumKey, m.QueryInfoKey = EnumValue, QueryValueEx, EnumKey, QueryInfoKey
    m.QueryValue = lambda key, sub=None: QueryValueEx(key, "")[0]
    m.CloseKey = lambda key: None
    m.ConnectRegistry = lambda machine, hive: hive
    m.ExpandEnvironmentStrings = lambda s: s.replace("%windir%", "C:\\Windows").replace("%WINDIR%", "C:\\Windows")
    m.SetValueEx = m.SetValue = m.DeleteValue = m.DeleteKey = m.DeleteKeyEx = m.CreateKey = m.CreateKeyEx = denied
    return m


# ── two weeks of history, as PC Workman records it ────────────────────────
GAME = "Cyberpunk2077.exe"


def _history(con) -> None:
    """minute_stats for 15 days: light use at midday, gaming in the evening. The last two
    evenings the graphics card runs about 7 °C warmer at the same load, and yesterday's game
    ends at 21:14 with the sudden shutdown. Fixed seed: every visitor sees the same PC."""
    import random
    rnd = random.Random(2026)
    now = time.time()
    cuts = crash_times()
    today0 = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
    rows, games, procs = [], [], []
    for back in range(15, -1, -1):
        day0 = today0 - back * 86400
        warm = back <= 1
        for h0, h1, kind in ((10.0, 13.0, "light"), (19.0, 22.5, "game")):
            t = day0 + h0 * 3600
            end = day0 + h1 * 3600
            if kind == "game":
                end = min([end] + [c for c in cuts if day0 <= c < day0 + 86400])
            if t >= now:
                continue
            g_start = t
            while t < min(end, now - 60):
                if kind == "light":
                    cpu, ram, gpu = rnd.uniform(6, 20), rnd.uniform(44, 54), rnd.uniform(2, 9)
                    ct, gt = rnd.uniform(44, 52), rnd.uniform(37, 42)
                else:
                    cpu, ram, gpu = rnd.uniform(34, 56), rnd.uniform(61, 71), rnd.uniform(88, 97)
                    ct, gt = rnd.uniform(65, 72), rnd.uniform(70, 74) + (7.5 if warm else 0)
                rows.append((t, cpu, cpu * 0.6, min(100, cpu * 1.5), ram, ram - 2, ram + 2,
                             gpu, gpu * 0.7, min(100, gpu * 1.05), round(ct, 1), round(gt, 1), 60))
                t += 60
            if kind == "game" and t > g_start + 600:
                games.append((g_start, "game_session", "info", GAME, t))
        if day0 < now:
            ds = datetime.fromtimestamp(day0).strftime("%Y-%m-%d")
            for name, disp, secs, ram_mb in (("chrome.exe", "Google Chrome", 9000, 1900), ("Discord.exe", "Discord", 12000, 560),
                                             ("steamwebhelper.exe", "Steam", 12000, 420), (GAME, "Cyberpunk 2077", 11000, 9800),
                                             ("Spotify.exe", "Spotify", 6000, 240)):
                procs.append((ds, day0 + 3600, name, disp, secs, ram_mb))
            if back <= 1:
                procs.append((ds, day0 + 3600, "wallpaper32.exe", "Wallpaper Engine", 14000, 180))
    con.executemany("INSERT INTO minute_stats (timestamp, cpu_avg, cpu_min, cpu_max, ram_avg, ram_min, ram_max, "
                    "gpu_avg, gpu_min, gpu_max, cpu_temp, gpu_temp, sample_count) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)", rows)
    try:
        con.executemany("INSERT INTO events (timestamp, event_type, severity, process_name, resolved_at) VALUES (?,?,?,?,?)", games)
    except Exception:
        pass
    try:
        con.executemany("INSERT INTO process_daily_stats (date_str, timestamp, process_name, display_name, process_type, category, "
                        "cpu_avg, cpu_max, ram_avg_mb, ram_max_mb, total_active_seconds, sample_count) "
                        "VALUES (?,?,?,?,'app','',5,20,?,?,?,60)",
                        [(d, ts, n, disp, ram, ram * 1.2, secs) for d, ts, n, disp, secs, ram in procs])
    except Exception:
        pass
    con.commit()


SIM_DISKS = [
    {"name": "Samsung SSD 980 500GB", "media": "SSD", "bus": "NVMe", "health": "Healthy", "size_gb": 466, "num": 0},
    {"name": "WDC WD10EZEX-08WN4A0", "media": "HDD", "bus": "SATA", "health": "Healthy", "size_gb": 931, "num": 1},
]


LIVE = {
    "cpu_load": 18.0, "cpu_temp": 49.0, "cpu_mhz": 3650.0, "cpu_boost": 4400.0, "cpu_tdp": 65.0,
    "cpu_cores_p": 6, "cpu_cores_l": 12, "cpu_name": "AMD Ryzen 5 5600 6-Core Processor",
    "gpu_temp": 41.0, "gpu_load": 6.0, "gpu_vram_pct": 14.0, "gpu_vram_mb": 1720.0, "gpu_power": 24.0,
    "gpu_tdp": 170.0, "gpu_clk_gr": 210.0, "gpu_clk_mem": 405.0, "gpu_name": "NVIDIA GeForce RTX 3060", "gpu_ok": True,
}


def refresh() -> None:
    """The live readings, as the app's 2-second collector would keep them fresh."""
    try:
        from hck_gpt.data import live_sensors
        disks = {m: {"used_gb": round(u / GB, 1), "free_gb": round((t - u) / GB, 1), "total_gb": round(t / GB, 1),
                     "pct": round(u * 100.0 / t, 1)} for m, t, u, _ in DISKS}
        live_sensors.update(dict(LIVE, disks=disks, ts=time.time()))
    except Exception:
        pass


def patch_core() -> None:
    """After the imports: the few readers that ask Windows through PowerShell or wevtutil
    get the simulated answers, and the history database gets its two weeks."""
    try:
        from core import pc_insight
        pc_insight.disks = lambda *a, **k: [dict(d) for d in SIM_DISKS]
        pc_insight.system_events = lambda *a, **k: pc_insight.parse_event_xml("".join(_events()))
    except Exception:
        pass
    try:
        from core import net_check
        net_check.allowed = lambda: True
        net_check.check = _sim_check
        net_check.ping = _sim_ping
        net_check.gateway = lambda: "192.168.1.1"
        net_check.speed_test = lambda *a, **k: {"ok": True, "mbps": 187.4, "bytes": 25_000_000, "secs": 1.07}
    except Exception:
        pass
    try:
        from core import startup_watcher as sw
        from utils.prefs_io import save_json
        save_json(sw._CACHE_FILE, {"found": [{"ts": time.time() - 86400 * 0.9, "kind": "startup", "name": "Wallpaper Engine"}]})
    except Exception:
        pass
    try:
        from hck_stats_engine.db_manager import db_manager
        con = db_manager.get_connection()
        if con is not None and not con.execute("SELECT COUNT(*) FROM minute_stats").fetchone()[0]:
            _history(con)
    except Exception:
        import traceback
        traceback.print_exc()


def card(lang: str = "en") -> dict:
    """What the page shows about the simulated PC, from the same numbers hck_GPT reads."""
    pl = lang == "pl"
    ram_used = sys.modules["psutil"].virtual_memory()
    names = [n for n, _ in REGISTRY[(HKCU, RUN.lower())] + REGISTRY[(HKLM, RUN.lower())]]
    return {
        "rows": [
            ["CPU", f"{PC['cpu']}, {LIVE['cpu_load']:.0f}%, {LIVE['cpu_temp']:.0f}°C"],
            ["GPU", f"{PC['gpu']}, {LIVE['gpu_temp']:.0f}°C"],
            ["RAM", f"{ram_used.used / GB:.1f} / {ram_used.total / GB:.0f} GB"],
            ["C:", f"SSD NVMe, {DISKS[0][2] / GB:.0f} / {DISKS[0][1] / GB:.0f} GB"],
            ["D:", f"HDD, {DISKS[1][2] / GB:.0f} / {DISKS[1][1] / GB:.0f} GB"],
            ["Windows", "Windows 11 Home 25H2"],
        ],
        "events": [
            ("Wczoraj wieczorem: nagłe wyłączenie w grze" if pl else "Yesterday evening: a sudden shutdown in a game"),
            ("Od wczoraj: nowy program w autostarcie" if pl else "Since yesterday: a new startup program"),
            ("Dwa wieczory: karta graficzna cieplejsza w grach" if pl else "Two evenings: the graphics card runs warmer in games"),
        ],
        "startup": names,
    }


def _no_network() -> None:
    """The demo never opens a connection, whatever a question asks: sockets and urllib fail
    at once (the page's Content-Security-Policy would block them anyway). The connection
    test answers from the simulated PC below instead."""
    import socket
    import urllib.request

    def refuse(*a, **k):
        raise OSError("demo: no network")
    socket.getaddrinfo = socket.create_connection = refuse
    socket.socket.connect = refuse
    urllib.request.urlopen = refuse


def _sim_ping(ip="", count=4, timeout_ms=1000):
    base = 2.0 if str(ip).startswith("192.168.") else 18.0
    times = [base + d for d in (0.4, 1.1, 0.2, 0.9)][:max(1, count)]
    return {"sent": count, "lost": 0, "avg": sum(times) / len(times), "min": min(times), "max": max(times),
            "jitter": sum(abs(a - b) for a, b in zip(times, times[1:])) / max(1, len(times) - 1)}


def _sim_check():
    return {"ts": time.time(), "target": "google.com", "adapter": {"kind": "ethernet", "name": "Ethernet", "speed_mbps": 1000},
            "gateway": "192.168.1.1", "gw": _sim_ping("192.168.1.1", 3), "dns_ip": "142.250.0.0", "dns_ms": 14.0,
            "web": _sim_ping("142.250.0.0"), "raw": _sim_ping("1.1.1.1", 2), "tcp_ms": 21.0}


def _no_threads() -> None:
    """The browser tab has no threads. Background jobs of the app (the Ollama check, the
    hardware scan, the proactive monitor) simply do not start; the chat itself never needs them."""
    import threading

    def start(self):
        self._demo_skipped = True
    threading.Thread.start = start
    threading.Timer.start = start


def install() -> None:
    """Put the simulated PC in place before hck_GPT is imported."""
    _no_threads()
    _no_network()
    for name in GUI:
        sys.modules.setdefault(name, _StubMod(name))
    sys.modules["psutil"] = _psutil()
    sys.modules["win32evtlog"] = _win32evtlog()
    sys.modules["winreg"] = _winreg()
