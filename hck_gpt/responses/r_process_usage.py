"""
One program's usage  -  hck_GPT  (2.0.0 week 2, 2026-12-07)
============================================================
"How much RAM is Spotify using", "czy opera mocno obciąża procesor": the
program the question names, now (every instance together) and usually
(7 days of the per-process history), with a plain verdict. Before, these
got the hardware card (audit 2.0, pattern 2: "a spec card instead of usage").
"""
from __future__ import annotations

from hck_gpt.responses.common import List, ParseResult, _t

_BROWSERS = {"chrome.exe", "msedge.exe", "opera.exe", "firefox.exe", "brave.exe",
             "vivaldi.exe", "zen.exe", "librewolf.exe"}


class ProcessUsageResponses:

    def _resp_process_usage(self, r: ParseResult, lang: str = "pl") -> List[str]:
        from hck_gpt import process_usage as pu
        ent = getattr(r, "entities", None) or {}
        exe = str(ent.get("process") or "") or pu.name_in_text(r.raw_text or "")
        if not exe:
            return self._resp_top_resource_hog(r, lang)
        try:
            from hck_gpt.process_library import process_library
            info = process_library.processes.get(exe) or {}
        except Exception:
            info = {}
        disp = info.get("name") or exe
        live = pu.measure(exe)
        hist = pu.usual(exe)
        P = self.PREFIX

        def hist_line(prefix_pl, prefix_en):
            if not hist:
                return _t(lang, "  Nie mam go jeszcze w historii z ostatnich 7 dni.",
                          "  It is not in the last 7 days of history yet.")
            return _t(lang,
                f"  {prefix_pl} (7 dni, {hist['hours']} h): RAM śr. {hist['ram_avg']:.0f} MB, maks. "
                f"{hist['ram_max']:.0f} MB; CPU śr. {hist['cpu_avg']:.1f}%, maks. {hist['cpu_max']:.0f}%.",
                f"  {prefix_en} (7 days, {hist['hours']} h): RAM avg {hist['ram_avg']:.0f} MB, max "
                f"{hist['ram_max']:.0f} MB; CPU avg {hist['cpu_avg']:.1f}%, max {hist['cpu_max']:.0f}%.")

        if live is None:
            return [_t(lang, f"{P} {disp} ({exe}) teraz nie działa, więc nic nie zużywa.",
                       f"{P} {disp} ({exe}) is not running right now, so it uses nothing."),
                    hist_line("Zwykle, gdy działa", "Usually, when it runs")]

        try:
            import psutil
            total_mb = psutil.virtual_memory().total / 1_048_576
        except Exception:
            total_mb = 0
        ram, cpu, n = live["ram_mb"], live["cpu"], live["count"]
        share = ram / total_mb * 100 if total_mb else 0
        many = _t(lang, f", {n} procesów razem", f", {n} processes together") if n > 1 else ""
        lines = [_t(lang,
                    f"{P} {disp} teraz: RAM {ram:.0f} MB ({share:.0f}% pamięci), CPU {cpu:.1f}%{many}.",
                    f"{P} {disp} right now: RAM {ram:.0f} MB ({share:.0f}% of memory), CPU {cpu:.1f}%{many}.")]

        typ = pu.typical_ram_max(info)
        # the library's typical size is per process; for services that run
        # as dozens of copies (svchost: 80+) compare one copy, not the sum.
        # A browser's tabs are one program to the user, so its sum counts.
        per = ram / n if (n > 3 and exe not in _BROWSERS) else ram
        heavy_ram = (per > max(1.5 * typ, 400)) if typ else share >= 15
        if typ and per != ram:
            typ_pl = f" (średnio {per:.0f} MB na kopię, typowo do {typ:.0f} MB)"
            typ_en = f" ({per:.0f} MB per copy on average, typically up to {typ:.0f} MB)"
        elif typ:
            typ_pl, typ_en = f" (typowo do {typ:.0f} MB)", f" (typically up to {typ:.0f} MB)"
        else:
            typ_pl = typ_en = ""
        heavy_cpu = cpu >= 25
        above_usual = bool(hist and ram > 1.5 * hist["ram_avg"] and ram - hist["ram_avg"] > 200)
        if heavy_ram or heavy_cpu or above_usual:
            why = []
            if heavy_ram:
                why.append(_t(lang, f"dużo pamięci jak na ten program{typ_pl}",
                              f"a lot of memory for this program{typ_en}"))
            if above_usual:
                why.append(_t(lang, "więcej niż zwykle u Ciebie", "more than it usually does here"))
            if heavy_cpu:
                why.append(_t(lang, "wyraźnie obciąża procesor", "it clearly loads the CPU"))
            lines.append(_t(lang, "  Werdykt: " + ", ".join(why) + ".", "  Verdict: " + ", ".join(why) + "."))
        else:
            lines.append(_t(lang,
                f"  Werdykt: to normalne dla tego programu{typ_pl}.",
                f"  Verdict: normal for this program{typ_en}."))
        lines.append(hist_line("Zwykle u Ciebie", "Usually here"))

        if exe in _BROWSERS:
            lines.append(_t(lang,
                "  Każda karta i rozszerzenie to osobny proces; liczę je razem. Najwięcej oddadzą "
                "nieużywane karty i rozszerzenia.",
                "  Every tab and extension is its own process; I count them together. Unused tabs "
                "and extensions give back the most."))
        elif exe == "svchost.exe":
            lines.append(_t(lang,
                "  svchost to wiele usług Windows naraz. Którą konkretnie, pokaże Menedżer zadań, "
                "karta Szczegóły, kolumna PID, i karta Usługi.",
                "  svchost is many Windows services at once. Task Manager shows which one: Details "
                "tab, the PID, then the Services tab."))
        elif lang == "en" and info.get("description"):
            lines.append(f"  {info['description'][:110]}")
        lines.append(_t(lang, f"  Czy można go zamknąć: napisz „czy mogę zamknąć {exe}”.",
                        f"  Whether you can close it: ask \"can I close {exe}\"."))
        return lines
