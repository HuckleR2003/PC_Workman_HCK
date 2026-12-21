"""
Drive health answers  -  hck_GPT  (2.0.0, 2026-12-07)
=====================================================
The real state of each physical drive (core/disk_health.py): Windows'
health flag, temperature (now and the 7-day maximum from the DeepMonitor
history), NVMe wear, hours, unsafe shutdowns and media errors. Replaces the
old "use CrystalDiskInfo" line in HardwareResponses._resp_disk_health; that
line stays only when nothing could be read.
Own module: r_hardware.py is near the 1,600-line limit (test_intent_parity).
"""
from __future__ import annotations

from hck_gpt.responses.common import List, _t


class DiskHealthResponses:

    def _drive_health_lines(self, lang: str = "pl") -> List[str]:
        try:
            from core import disk_health as dh
        except Exception:
            dh = None
        drives = []
        if dh is not None:
            try:
                from hck_gpt.data.live_sensors import snapshot
                drives = snapshot().get("drives") or []
            except Exception:
                drives = []
            if not drives:
                drives = dh.snapshot()
        if not drives:
            return [_t(lang,
                       "  ℹ Stanu dysków jeszcze nie odczytałem: DeepMonitor pokaże go po minucie od startu.",
                       "  ℹ I have not read the drives' state yet: DeepMonitor shows it a minute after start.")]
        week = {}
        try:
            from core import time_travel as tt
            week = (tt.stats("7d") or {}).get("disks") or {}
        except Exception:
            week = {}
        icons = {"ok": "✓", "warn": "!", "bad": "⚠", "unknown": "·"}
        out = [_t(lang, "  Stan fizycznych dysków:", "  Physical drives:")]
        worst = "ok"
        for d in drives:
            lvl = d.get("level", "unknown")
            if lvl == "bad" or (lvl == "warn" and worst == "ok"):
                worst = lvl
            lets = ", ".join(d.get("letters") or [])
            head = f"  {icons.get(lvl, '·')} {d.get('name')}" + (f" ({lets})" if lets else "")
            head += f": {dh.state_text(lvl, lang)}"
            out.append(head)
            facts = dh.detail_lines(d, lang)
            t7 = None
            for dl in d.get("letters") or []:
                t = ((week.get(dl.upper() + "\\") or {}).get("temp") or {}).get("max")
                if t is not None:
                    t7 = t if t7 is None else max(t7, t)
            if t7 is not None:
                facts.append(_t(lang, f"max z 7 dni {t7:.0f} °C", f"7-day max {t7:.0f} °C"))
            if facts:
                out.append("     " + " · ".join(facts))
            for r in d.get("reasons") or []:
                out.append("     → " + dh.reason_text(r, d, lang))
        if worst == "ok":
            out.append(_t(lang, "  Żaden dysk nie zgłasza problemu.", "  No drive reports a problem."))
        out.append("  [-> DeepMonitor]")
        return out
