"""
core/forum_report.py - this PC in a post for a forum (2026-12-12)
=================================================================
"Post your specs" is the first answer to every question on a forum. This
writes that answer: the parts, the last 24 hours, what looks wrong, sudden
shutdowns, what held the last game back and what changed in Windows this week.

    gather(lang)          the facts as [(title, [line, ...])]; slow, off the UI
    text(sections, note)  one post, plain enough for Reddit, Discord or a board
    scrub(text)           the last look for anything personal

Left out on purpose, not only hidden: user and computer name, folders, serial
numbers, addresses, and the names of programs and games. Nothing is sent: the
text goes to the clipboard and the user pastes it where they want.
"""
from __future__ import annotations

import os
import re
import time

# findings that name a program, or only say that something is fine, stay home
_SKIP = {"process_up", "startup_heavy"}
# what the user ignores is still told here: whoever helps should know it all


def _try(fn, default=None):
    try:
        return fn()
    except Exception:
        return default


def _windows() -> str:
    import winreg
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion") as k:
        def v(n):
            try:
                return winreg.QueryValueEx(k, n)[0]
            except OSError:
                return ""
        build = int(v("CurrentBuildNumber") or 0)
        name = str(v("ProductName"))
        if build >= 22000:
            name = name.replace("Windows 10", "Windows 11")      # Microsoft left the old name in
        return f"{name} {v('DisplayVersion')}, {build}.{v('UBR')}"


def _parts(t) -> list:
    from core.component_check import _GPU_CLASS, _bios, _class_drivers, _nvidia_version
    from core.hardware_detector import get_hardware_detector
    hw = get_hardware_detector().ensure_data() or {}
    out, cpu, ram, mb = [], hw.get("cpu") or {}, hw.get("ram") or {}, hw.get("motherboard") or {}
    if cpu.get("name"):
        out.append(f"CPU: {cpu['name'].strip()}")
    gpus = []
    for g in _try(lambda: _class_drivers(_GPU_CLASS), []) or []:
        if g["name"] and g["name"] not in [x[0] for x in gpus] and "basic" not in g["name"].lower():
            ver = _nvidia_version(g["version"]) if "nvidia" in g["name"].lower() else g["version"]
            gpus.append((g["name"], ver, g["date"]))
    vram = (hw.get("gpu") or {}).get("vram_mb")
    for name, ver, day in gpus:
        size = f", {vram / 1024:.0f} GB" if vram and name == (hw.get("gpu") or {}).get("name") else ""
        out.append(f"GPU: {name}{size}, " + t("sterownik", "driver") + f" {ver}" + (f" ({day:%Y-%m-%d})" if day else ""))
    sticks = ram.get("modules") or []
    if sticks:
        kit = ", ".join(sorted({f"{(m.get('manufacturer') or '').strip()} {(m.get('part_number') or '').strip()}".strip() for m in sticks}))
        speed = max((m.get("configured_mhz") or m.get("speed_mhz") or 0) for m in sticks)
        out.append(f"RAM: {len(sticks)}x {sticks[0].get('capacity_gb') or 0:.0f} GB, {speed} MHz ({kit})"
                   if len({m.get("capacity_gb") for m in sticks}) == 1 else
                   "RAM: " + " + ".join(f"{m.get('capacity_gb') or 0:.0f}" for m in sticks) + f" GB, {speed} MHz ({kit})")
    elif ram.get("total_gb"):
        out.append(f"RAM: {ram['total_gb']:.0f} GB")
    if mb.get("product"):
        b = _try(_bios, {}) or {}
        ver = " ".join(str(b.get(k)) for k in ("version", "date") if b.get(k))[:60]
        out.append(t("Płyta", "Board") + f": {mb.get('manufacturer', '')} {mb['product']}".rstrip() + (f", BIOS {ver}" if ver else ""))
    from core.pc_insight import disks
    for d in disks():
        bits = [f"{d['size_gb']} GB", d["bus"] if d["bus"] not in ("", "Unspecified") else "", d["health"]]
        out.append(t("Dysk", "Drive") + f": {d['name']}, " + ", ".join(b for b in bits if b))
    import psutil
    c = _try(lambda: psutil.disk_usage("C:\\"))
    if c:
        out.append(t("Wolne na C:", "Free on C:") + f" {c.free / 1024 ** 3:.0f} / {c.total / 1024 ** 3:.0f} GB")
    out.append("Windows: " + _try(_windows, "?"))
    return out


def _day(t) -> list:
    from hck_stats_engine.history import stats
    now, out = time.time(), []
    for comp, name in (("cpu", "CPU"), ("gpu", "GPU"), ("ram", "RAM")):
        s = stats(comp, now - 86400, now)
        if s.get("has_data"):
            hot = f", {s['temp_max']:.0f}°C " + t("najwyżej", "at most") if s.get("temp_max") else ""
            out.append(f"{name}: " + t("średnio", "average") + f" {s['avg']:.0f}%, max {s['max']:.0f}%{hot}")
    return out


def _wrong(lang) -> list:
    from core.pc_insight import findings
    from hck_gpt.responses.builder import response_builder as rb
    # "('xmp')" at the end of a finding is a word to type in the chat
    return [re.sub(r"\s*\('[^']*'\)", "", rb._finding_text(f, lang))
            for f in findings(deep=True) if f.get("was", f["sev"]) >= 1 and f["code"] not in _SKIP]


def _shutdowns(lang, t) -> list:
    from core import shutdown_story as s
    items = s.stories(30)
    if items is None:
        return [t("Nie udało się odczytać dziennika Windows.", "The Windows log could not be read.")]
    out = []
    for i in items[:3]:
        told = s.tell(i, lang)
        out.append(f"{told['when']}: {told['head']}" + (f" ({'; '.join(told['facts'])})" if told["facts"] else ""))
    if len(items) > 3:
        out.append(t(f"Razem w 30 dni: {len(items)}. ", f"In 30 days: {len(items)}. ") + s.pattern(items, lang))
    return out


def _game(lang) -> list:
    from core.game_verdict import last, tell
    rows = last(1)
    if not rows or time.time() - rows[0]["end"] > 14 * 86400:
        return []
    a, v = rows[0]["verdict"]["avg"], tell(rows[0]["verdict"], lang)
    nums = ", ".join(f"{n} {a[k]:.0f}{u}" for k, n, u in (("gpu", "GPU", "%"), ("thread", "1 thread" if lang == "en" else "1 wątek", "%"),
                                                         ("cpu", "CPU", "%"), ("vram", "VRAM", "%"), ("ram", "RAM", "%"), ("fps", "FPS", "")) if a.get(k) is not None)
    return [v["head"], nums]


def _changed(lang) -> list:
    from core import shutdown_story as s
    rows = s._changes(s._events(60) or [], time.time())
    i = 2 if lang == "en" else 1
    # only Windows and drivers: the rest names what the user installs and runs
    return [time.strftime("%Y-%m-%d", time.localtime(c[0])) + " " + c[i] for c in rows
            if not c[2].startswith(("Installed: ", "PC Workman: "))][:6]


def gather(lang: str = "pl") -> list:
    t = lambda pl, en: en if lang == "en" else pl  # noqa: E731
    out = []
    for title, fn in ((t("Komputer", "PC"), lambda: _parts(t)), (t("Ostatnie 24 godziny", "Last 24 hours"), lambda: _day(t)),
                      (t("Co wygląda źle", "What looks wrong"), lambda: _wrong(lang)),
                      (t("Nagłe wyłączenia", "Sudden shutdowns"), lambda: _shutdowns(lang, t)),
                      (t("Ostatnia gra", "Last game"), lambda: _game(lang)),
                      (t("Zmiany w Windows i sterownikach, 7 dni", "Windows and driver changes, 7 days"), lambda: _changed(lang))):
        rows = _try(fn, []) or []
        if rows:
            out.append((title, rows))
    return out


def text(sections: list, note: str = "", lang: str = "pl") -> str:
    from utils.app_version import APP_VERSION
    out = [note.strip(), ""] if note.strip() else []
    for title, rows in sections:
        out += [f"**{title}**"] + [f"- {r}" for r in rows] + [""]
    out.append(f"(PC Workman {APP_VERSION}, " + ("pcworkman.dev. Names, folders and serial numbers left out.)" if lang == "en"
                                                else "pcworkman.dev. Bez nazw, folderów i numerów seryjnych.)"))
    return scrub("\n".join(out))


def _personal() -> list:
    """Words that say who this is: the user, the computer, the profile folder."""
    words = {os.environ.get(k, "") for k in ("USERNAME", "COMPUTERNAME", "USERDOMAIN")}
    words.add(os.path.basename(os.path.expanduser("~").rstrip("\\/")))
    # "user", "admin" or "pc" would take ordinary words with them
    return sorted((w for w in words if len(w) >= 3 and w.lower() not in
                   ("user", "users", "admin", "administrator", "default", "public", "desktop", "laptop", "workgroup", "windows")),
                  key=len, reverse=True)


def scrub(s: str) -> str:
    s = re.sub(r"(?i)\b[a-z]:\\[^\s\"'<>|]*\\[^\s\"'<>|]*", "[folder]", s)
    s = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "[e-mail]", s)
    s = re.sub(r"(?i)\b(?:[0-9a-f]{2}[:-]){5}[0-9a-f]{2}\b", "[address]", s)
    s = re.sub(r"\b(?:192\.168|10\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b", "[address]", s)
    s = re.sub(r"(?i)\{?\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b\}?", "[id]", s)
    s = re.sub(r"\bS-1-\d+(?:-\d+){2,}\b", "[id]", s)
    for w in _personal():
        s = re.sub(r"(?i)(?<!\w)" + re.escape(w) + r"(?!\w)", "[...]", s)
    return s
