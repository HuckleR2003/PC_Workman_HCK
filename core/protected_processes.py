"""
core/protected_processes.py - the ONE authoritative "never touch" list.

A hard safety rule, not a preference: anti-cheat engines, Windows-critical
processes, Windows Security and PC Workman itself are never suspended,
idle-prioritised, memory-trimmed or ended by us. Anti-cheat software expects to
run untouched, and Windows needs its own processes awake.

Every mutation primitive - hibernation_manager.sleep_app, turbo_manager
suspension, the RAM Flush EmptyWorkingSet, the overlay kill/suspend - calls
`is_protected()` and refuses. Defense in depth: guarded at the lowest level so
no caller can bypass it.

Games themselves are not on the list; they may still be optimized.

When in doubt the answer is no (2026-12-12): an empty name, a name that cannot
be read, a process that is already gone or whose number Windows gave to
another one, and any error in here all count as protected.
"""

# Exact process names (lowercase, with and without .exe where relevant).
PROTECTED_EXES = frozenset({
    # ── Riot Vanguard (Valorant / League of Legends) ──────────────────────────
    "vgc.exe", "vgtray.exe", "vgk.sys", "vanguard.exe",
    "riotclientservices.exe",            # tied to Vanguard's handshake
    # ── EasyAntiCheat (Fortnite, Apex, many UE titles) ────────────────────────
    "easyanticheat.exe", "easyanticheat_eos.exe", "easyanticheat_x64.exe",
    "easyanticheatlauncher.exe", "easyanticheat_setup.exe",
    # ── BattlEye (R6 Siege, PUBG, DayZ, Destiny 2) ────────────────────────────
    "beservice.exe", "beservice_x64.exe", "bedaisy.sys", "belauncher.exe",
    "battleye.exe",
    # ── FACEIT Anti-Cheat (CS2 / competitive) ─────────────────────────────────
    "faceitclient.exe", "faceit.exe", "faceitservice.exe", "faceitac.exe",
    # ── Other major anti-cheats ───────────────────────────────────────────────
    "pnkbstra.exe", "pnkbstrb.exe",       # PunkBuster
    "gameguard.des", "npggnt.des", "gamemon.des",   # nProtect GameGuard
    "xigncode.xem", "xhunter1.sys",        # XIGNCODE3
    "mhyprot2.sys", "mhyprot3.sys",        # miHoYo (Genshin / HSR)
    "acbase.sys",                          # ACE (Riot's older / Tencent)
    "sgware.exe", "wellbia.exe", "wbia.exe",
    "ricochet.exe",                        # Call of Duty
})

# Substring keywords (matched against name AND full exe path, lowercase).
# Kept specific enough to avoid false positives on unrelated processes.
PROTECTED_KEYWORDS = (
    "anticheat", "anti-cheat", "vanguard", "battleye", "easyanti",
    "punkbuster", "gameguard", "faceit", "xigncode", "nprotect",
    "riot vanguard", "\\vgc", "mhyprot",
)

# ── OS-critical processes ─────────────────────────────────────────────────────
# Windows needs these awake for sign-in, the desktop, the screen, sound, printing
# and services, so they must never be suspended / killed / memory-trimmed by us.
# (RAM-flush trimming them is benign, but one consistent rule is easier to keep.)
SYSTEM_CRITICAL = frozenset({
    "system", "registry", "idle", "memory compression",
    "memcompression", "secure system", "vmmem", "vmmemwsl",   # 2026-12-22
    "smss.exe", "csrss.exe", "wininit.exe", "winlogon.exe", "services.exe",
    "lsass.exe", "svchost.exe", "dwm.exe", "explorer.exe", "fontdrvhost.exe",
    "conhost.exe", "taskhostw.exe", "sihost.exe", "ctfmon.exe", "spoolsv.exe",
    "runtimebroker.exe", "shellexperiencehost.exe", "startmenuexperiencehost.exe",
    "searchhost.exe", "searchindexer.exe", "searchapp.exe", "audiodg.exe",
    "dllhost.exe", "wudfhost.exe", "lsaiso.exe", "wininet.exe",
    # Windows Security / Defender
    "msmpeng.exe", "mpcmdrun.exe", "nissrv.exe", "securityhealthservice.exe",
    "securityhealthsystray.exe",
})

# PC Workman's own process, by name (the os.getpid() check is the robust guard;
# these cover child/helper processes launched under a different pid).
SELF_NAMES = frozenset({
    # PyInstaller ships "PC Workman HCK.exe" (spec: EXE name). The underscore
    # spelling is the release folder and zip name, and was the exe name in
    # earlier builds, so both stay listed: a rename must not quietly remove
    # the app's protection from itself.
    "pc workman hck.exe", "pc_workman_hck.exe",
    "pcworkman.exe", "pc_workman.exe", "startup.py",
    "python.exe", "pythonw.exe",
})


def is_self(pid: int) -> bool:
    """True if pid is PC Workman's own process - never sleep/kill ourselves."""
    try:
        import os
        return int(pid) == os.getpid()
    except Exception:
        return True


def may_touch(pid: int, name: str = "", exe: str = "") -> bool:
    """The question to ask right before suspending, slowing down or ending a
    process. Reads the live process instead of trusting the caller's list,
    which may be minutes old: False when it is protected, is us, is gone,
    cannot be read, or is not the program the caller meant."""
    try:
        import psutil
        if int(pid) <= 4 or is_self(pid):
            return False
        p = psutil.Process(int(pid))
        real = p.name()
        try:
            path = p.exe() or exe
        except (psutil.AccessDenied, OSError):
            path = exe                      # Windows hides it: judge by the name
        if name and name.strip().lower() != real.lower():
            return False
        return not is_protected(real, path)
    except Exception:
        return False


def is_protected(name: str, exe: str = "") -> bool:
    """True if *name*/*exe* must never be suspended, idle-prioritised, memory-
    trimmed or killed by us: an anti-cheat, an OS-critical process, or PC
    Workman itself. This is the single guard every process primitive consults."""
    try:
        nl = (name or "").strip().lower()
        el = (exe or "").strip().lower()
    except Exception:
        return True
    if not nl:
        return True
    base = nl.rsplit("\\", 1)[-1].rsplit("/", 1)[-1]
    if nl in PROTECTED_EXES or base in PROTECTED_EXES:
        return True
    if nl in SYSTEM_CRITICAL or base in SYSTEM_CRITICAL:
        return True
    if nl in SELF_NAMES or base in SELF_NAMES:
        return True
    for kw in PROTECTED_KEYWORDS:
        if kw in nl or kw in el:
            return True
    return False
