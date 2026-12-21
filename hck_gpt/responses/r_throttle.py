"""
Clock limit answers  -  hck_GPT  (2.0.0, 2026-12-07)
====================================================
What really holds the CPU and GPU clocks back (core/throttle.py): now and
over the last 7 days. HardwareResponses._throttle_check_core asks this first
and keeps its old answer only when the live collector has no reading.
Own module: r_hardware.py is at the 1,600-line limit (test_intent_parity).
"""
from __future__ import annotations

from hck_gpt.responses.common import List, _t  # noqa: F401


class ThrottleResponses:

    def _throttle_reasons(self, lang: str = "pl"):
        """The real reasons (core/throttle.py, 2026-12-07): what holds the CPU
        and GPU clocks back now and for how long over the last 7 days. None
        when the live collector has no reading yet (the old answer then)."""
        try:
            from core import throttle as thr
            from hck_gpt.data.live_sensors import snapshot
            ls = snapshot()
        except Exception:
            return None
        cpu_known = (ls.get("cpu_limit_pct") or -1.0) >= 0
        gpu_known = bool(ls.get("gpu_limit_known"))
        if not cpu_known and not gpu_known:
            return None
        cpu_r, gpu_r = list(ls.get("cpu_limit") or []), list(ls.get("gpu_limit") or [])
        week = {}
        try:
            from core import time_travel as tt
            st = tt.stats("7d") or {}
            week = st.get("limits") or {}
        except Exception:
            tt = None
        out = []
        if cpu_r or gpu_r:
            out.append(_t(lang, f"{self.PREFIX} Tak, coś teraz ogranicza zegar.",
                          f"{self.PREFIX} Yes, something holds a clock back right now."))
        else:
            out.append(_t(lang, f"{self.PREFIX} Teraz nic nie ogranicza zegara pod obciążeniem.",
                          f"{self.PREFIX} Nothing holds a clock back under load right now."))
        for part, known, rs in (("cpu", cpu_known, cpu_r), ("gpu", gpu_known, gpu_r)):
            name = "CPU" if part == "cpu" else "GPU"
            if not known:
                out.append(_t(lang, f"  {name}: brak odczytu (potrzebna karta NVIDIA).",
                              f"  {name}: no reading (needs an NVIDIA card)."))
                continue
            line = f"  {name}: {thr.now_text(rs, lang)}"
            per = {k[4:]: v for k, v in week.items() if k.startswith(part + "_")}
            if per and tt:
                top = sorted(per.items(), key=lambda kv: -kv[1]["secs"])
                line += _t(lang, " · ostatnie 7 dni: ", " · last 7 days: ") + "; ".join(
                    f"{thr.label(k, lang)} {thr.duration_text(v['secs'], lang)} "
                    f"({_t(lang, 'ostatnio', 'last')} {tt.when_text(v['last_ts'], lang)})"
                    for k, v in top)
            out.append(line)
            adv = thr.advice(part, rs or [k for k, _v in sorted(per.items(), key=lambda kv: -kv[1]["secs"])][:1], lang)
            if adv:
                out.append("  " + adv)
        out.append(_t(lang, "  Szczegóły w DeepMonitorze (wiersz „Co ogranicza zegar”) i zegary na żywo w  [-> Overclock]",
                      "  Details in DeepMonitor (the \"Clock limited by\" row) and live clocks in  [-> Overclock]"))
        return out
