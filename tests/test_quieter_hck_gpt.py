"""tests.test_quieter_hck_gpt (2026-12-05)

Marcin's own six days with 1.9.8 (hck_gpt_proactive.jsonl): 180 messages,
up to 47 a day. 57 static tips, often one every 6 minutes; "RAM at 90%" 25
times on a PC where RAM above 75% is everyday; "PC Workman HCK.exe using a
lot of CPU" 13 times, about itself. freeze_dump.txt counted three nights of
sleep as freezes of up to 11 hours.
"""
import json
import os
import tempfile
import time
import unittest


class TestStandingRam(unittest.TestCase):

    def test_everyday_pressure_is_standing(self):
        from core.standing_issues import ram_standing
        r = ram_standing({"minutes": 3213, "share": {75.0: 0.75, 90.0: 0.06}}, 15.9)
        self.assertEqual(r["key"], "ram")
        self.assertEqual(r["gb"], 16)
        self.assertAlmostEqual(r["share75"], 0.75)

    def test_not_from_a_few_hours_or_an_occasional_peak(self):
        from core.standing_issues import ram_standing
        self.assertIsNone(ram_standing({"minutes": 300, "share": {75.0: 0.9}}))
        self.assertIsNone(ram_standing({"minutes": 5000, "share": {75.0: 0.2, 90.0: 0.1}}))
        self.assertIsNone(ram_standing({}))

    def test_one_wording_with_the_place_to_improve(self):
        from core.standing_issues import line
        issue = {"key": "ram", "share75": 0.75, "share90": 0.06, "gb": 16}
        pl = line(issue, "pl")
        self.assertIn("Stały element do poprawy", pl)
        self.assertIn("75%", pl)
        self.assertIn("[-> Upgrade Readiness]", pl)
        self.assertNotIn("[->", line(issue, "en", link=False))
        self.assertNotIn("—", pl + line(issue, "en"))


class _Base(unittest.TestCase):

    def setUp(self):
        self._old = os.environ.get("PCW_LOG_DIR")
        self.dir = tempfile.mkdtemp(prefix="pcw_quiet_")
        os.environ["PCW_LOG_DIR"] = self.dir
        from hck_gpt.memory.proactive_monitor import ProactiveMonitor
        self.m = ProactiveMonitor()
        self.sent = []
        self.m._push_fn = self.sent.append
        self.m._app_settings = lambda: {}
        self.m._is_user_active = lambda: False
        self.m.proactive_mode = lambda: "companion"
        self.m._budget_ok = lambda urgent=False: True     # the 30-min window is tested elsewhere

    def tearDown(self):
        if self._old is None:
            os.environ.pop("PCW_LOG_DIR", None)
        else:
            os.environ["PCW_LOG_DIR"] = self._old

    def _rows(self):
        with open(os.path.join(self.dir, "hck_gpt_proactive.jsonl"), encoding="utf-8") as f:
            return [json.loads(x) for x in f]


class TestDayBudget(_Base):

    def test_about_twenty_a_day_then_only_key_messages(self):
        from hck_gpt.memory import proactive_monitor as pm
        for i in range(pm.DAY_SOFT_BUDGET + 5):
            self.m._dispatch_candidate("history_trend", f"note {i}")
        self.assertEqual(len(self.sent), pm.DAY_SOFT_BUDGET)
        self.assertIn("held:day", [r["outcome"] for r in self._rows()])
        # not a hard cap: heat, low disk and anything urgent still come
        self.assertTrue(self.m._dispatch_candidate("disk_low", "C: 3 GB left"))
        self.assertTrue(self.m._dispatch_candidate("ram_crit", "RAM 97%"))
        self.assertTrue(self.m._dispatch_candidate("gpu_temp_warn", "GPU 84 C"))

    def test_a_restart_does_not_reset_the_day(self):
        from hck_gpt.memory import proactive_monitor as pm
        from hck_gpt.memory.proactive_monitor import ProactiveMonitor
        path = os.path.join(self.dir, "hck_gpt_proactive.jsonl")
        with open(path, "w", encoding="utf-8") as f:
            for i in range(pm.DAY_SOFT_BUDGET):
                f.write(json.dumps({"ts": time.time() - 60, "channel": "chat",
                                    "type": "idle_tip", "outcome": "sent"}) + "\n")
            f.write(json.dumps({"ts": time.time() - 2 * 86400, "channel": "chat",
                                "type": "idle_tip", "outcome": "sent"}) + "\n")
        fresh = ProactiveMonitor()
        self.assertEqual(fresh._day_count(), pm.DAY_SOFT_BUDGET)
        self.assertFalse(fresh._day_budget_ok("idle_tip"))
        self.assertTrue(fresh._day_budget_ok("throttle"))


class TestIdleTips(_Base):

    def _tip(self):
        import psutil
        from hck_gpt.memory import proactive_monitor as pm
        old_cpu, old_vm = pm._cpu_pct, psutil.virtual_memory
        pm._cpu_pct = lambda *_a, **_k: 5.0
        psutil.virtual_memory = lambda: type("VM", (), {"percent": 50.0, "total": 8 << 30})()
        self.m._contextual_idle_tip = lambda cpu, ram: (None, None)
        try:
            self.m._maybe_idle_tip()
        finally:
            pm._cpu_pct, psutil.virtual_memory = old_cpu, old_vm

    def test_spaced_out_and_a_few_a_day(self):
        from hck_gpt.memory import proactive_monitor as pm
        self._tip()
        self._tip()                       # 6 minutes later in the old rhythm
        self.assertEqual(len(self.sent), 1)
        for _ in range(10):
            self.m._last_tip_ts = 0.0     # as if 90 minutes went by
            self._tip()
        self.assertEqual(len(self.sent), pm.IDLE_TIPS_PER_DAY)

    def test_one_tip_per_program_a_day(self):
        self.m._idle_tip_idx = 0
        self.m._contextual_idle_tip = lambda cpu, ram: ("Opera holds 2 GB", {"type": "context_idle_tip",
                                                                            "process": "opera.exe"})
        import psutil
        from hck_gpt.memory import proactive_monitor as pm
        old_cpu, old_vm = pm._cpu_pct, psutil.virtual_memory
        pm._cpu_pct = lambda *_a, **_k: 5.0
        psutil.virtual_memory = lambda: type("VM", (), {"percent": 50.0, "total": 8 << 30})()
        try:
            for _ in range(4):
                self.m._idle_tip_idx = 0
                self.m._last_tip_ts = 0.0
                self.m._maybe_idle_tip()
        finally:
            pm._cpu_pct, psutil.virtual_memory = old_cpu, old_vm
        self.assertEqual(sum("Opera" in s for s in self.sent), 1)


class TestNotAboutItself(unittest.TestCase):

    def test_own_names_are_ignored(self):
        from hck_gpt.memory.proactive_monitor import _PROC_SPIKE_IGNORE
        for n in ("pc workman hck.exe", "nvidia-smi.exe", "memcompression", "python.exe"):
            self.assertIn(n, _PROC_SPIKE_IGNORE)

    def test_own_pid_and_children(self):
        from hck_gpt.memory.proactive_monitor import _is_own_process
        import psutil
        self.assertTrue(_is_own_process(psutil.Process()))
        self.assertFalse(_is_own_process(psutil.Process(os.getppid())))


class TestStandingRamIsQuiet(_Base):

    def test_no_ram_at_90_alerts_on_a_pc_where_that_is_everyday(self):
        import psutil
        from hck_gpt.memory import proactive_monitor as pm
        issue = {"key": "ram", "share75": 0.75, "share90": 0.06, "gb": 16}
        self.m._ram_standing = lambda: issue
        self.m._ram_norm = lambda: {"avg": 81, "p95": 85, "hours": 50}
        self.m._trend_path = lambda: os.path.join(self.dir, "trend.json")
        alerts = []
        self.m._alert = lambda t, v, urgent=False: alerts.append(t)
        old_cpu, old_vm = pm._cpu_pct, psutil.virtual_memory
        pm._cpu_pct = lambda *_a, **_k: 10.0
        psutil.virtual_memory = lambda: type("VM", (), {"percent": 91.0, "total": 16 << 30})()
        try:
            for _ in range(5):
                try:
                    self.m._check_system()
                except Exception:
                    pass
        finally:
            pm._cpu_pct, psutil.virtual_memory = old_cpu, old_vm
        self.assertNotIn("ram_high", alerts)
        notes = [s for s in self.sent if "Stały element" in s or "Standing item" in s]
        self.assertEqual(len(notes), 1, "the standing note once, then a week of quiet")


class TestWatchdogSleep(unittest.TestCase):

    def test_a_night_asleep_is_not_a_freeze(self):
        from utils.freeze_watchdog import is_suspend, _CHECK_S
        self.assertFalse(is_suspend(_CHECK_S + 0.3))
        self.assertFalse(is_suspend(20))          # a busy machine, still running
        self.assertTrue(is_suspend(31344))        # 03.12 in Marcin's freeze_dump.txt
        self.assertTrue(is_suspend(-3600))        # clock set back


if __name__ == "__main__":
    unittest.main()
