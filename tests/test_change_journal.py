"""core/change_journal.py: written down first, put back after any bad day.
Real processes only of our own (ping); services and power plans are faked."""
import ctypes
import os
import subprocess
import tempfile
import time
import unittest
from unittest import mock

import psutil

from core import change_journal as journal

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class JournalCase(unittest.TestCase):

    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(prefix="pcw_journal_"), "recovery", "change_journal.json")
        p = mock.patch.object(journal, "_PATH", self.path)
        p.start()
        self.addCleanup(p.stop)

    def child(self):
        c = subprocess.Popen(["ping", "-n", "90", "127.0.0.1"], stdout=subprocess.DEVNULL, creationflags=_NO_WINDOW)

        def _end():
            c.kill()
            c.wait(timeout=60)      # a slowed-down one needs its turn to end
        self.addCleanup(_end)
        return psutil.Process(c.pid)

    def paused(self, proc):
        """Asked to pause, counted by Windows per thread. proc.status() says
        "running" for seconds when a busy processor has no turn for the
        thread: it runs no code then, but is not parked yet either."""
        k, counts = ctypes.windll.kernel32, []
        for t in proc.threads():
            h = k.OpenThread(0x0002, False, t.id)
            if h:
                counts.append(k.SuspendThread(h))      # the count before this call
                k.ResumeThread(h)
                k.CloseHandle(h)
        return bool(counts) and min(counts) > 0


class TestTheFile(JournalCase):

    def test_begin_and_close(self):
        a = journal.begin("service", "DemoSvc", {"state": "running"}, by="turbo")
        self.assertTrue(os.path.exists(self.path))
        self.assertEqual([e["id"] for e in journal.entries("service")], [a])
        journal.close(a)
        self.assertEqual(journal.entries(), [])
        self.assertFalse(os.path.exists(self.path), "an empty journal is no file")

    def test_the_first_record_wins(self):
        """The second one would write down our own change as the original."""
        a = journal.begin("power", "plan", {"guid": "MINE"}, by="turbo")
        b = journal.begin("power", "plan", {"guid": "TURBO"}, by="turbo")
        self.assertEqual(a, b)
        self.assertEqual(journal.entries("power")[0]["before"]["guid"], "MINE")

    def test_no_record_means_no_entry(self):
        with mock.patch("utils.prefs_io.save_json", return_value=False):
            self.assertIsNone(journal.begin("service", "X", {}, by="turbo"))
        self.assertIsNone(journal.begin("registry", "X", {}, by="turbo"), "unknown kind")

    def test_damaged_file_never_raises(self):
        os.makedirs(os.path.dirname(self.path))
        for text in ("{not json", "[]", '{"open": [1, {"id": "x"}]}'):
            with open(self.path, "w", encoding="utf-8") as f:
                f.write(text)
            self.assertEqual(journal.entries(), [])

    def test_outside_settings_and_cache(self):
        """Deleting, exporting or importing data must not lose the way back
        or bring one from another PC."""
        real = journal.__dict__["_app_dir"]()
        rel = os.path.relpath(os.path.join(real, "data", "recovery", "change_journal.json"), real)
        self.assertTrue(rel.replace("\\", "/").startswith("data/recovery/"))
        from core import data_wipe
        self.assertFalse([t for t in data_wipe.targets() if "change_journal" in t])


class TestNoRecordNoChange(JournalCase):

    def setUp(self):
        super().setUp()
        p = mock.patch.object(journal, "begin", return_value=None)      # a full disk
        p.start()
        self.addCleanup(p.stop)

    def test_hibernation(self):
        from core.hibernation_manager import hibernation_manager as h
        proc = self.child()
        self.assertFalse(h.sleep_app(proc.pid, proc.name(), "", "freeze"))
        self.assertNotEqual(proc.status(), psutil.STATUS_STOPPED)
        self.assertFalse(h.sleep_app(proc.pid, proc.name(), "", "low"))
        self.assertEqual(proc.nice(), psutil.NORMAL_PRIORITY_CLASS)

    def test_services(self):
        from core import turbo_manager as tm
        s = tm.TurboServiceManager()
        with mock.patch.object(s, "get_profile_services", return_value=["DemoSvc"]), \
                mock.patch.object(s, "get_service_statuses", return_value={"DemoSvc": "running"}), \
                mock.patch.object(s, "_sc") as sc:
            res = s.stop_profile("gaming")
        sc.assert_not_called()
        self.assertEqual(res, [("DemoSvc", False, "not recorded")])

    def test_power_plan(self):
        from core import auto_optimizer as ao
        opt = ao.AutoOptimizer()
        with mock.patch.object(ao, "_is_admin", return_value=True), \
                mock.patch.object(ao, "_pp_list", return_value={"Turbo PC": "T"}), \
                mock.patch.object(ao, "_pp_active_guid", return_value="MINE"), \
                mock.patch.object(ao, "_pp_set") as st:
            self.assertFalse(opt.tpp_activate()[0])
        st.assert_not_called()


class TestProcessesComeBack(JournalCase):

    def test_stopped_between_the_record_and_the_change(self):
        """The entry is there, the change never happened: nothing breaks."""
        proc = self.child()
        journal.begin("process", proc.pid, {"name": proc.name(), "created": proc.create_time(),
                                            "behavior": "freeze"}, by="hibernation")
        self.assertEqual(journal.recover_processes(), 1)
        self.assertEqual(proc.status(), psutil.STATUS_RUNNING)
        self.assertEqual(journal.entries(), [])

    def test_slowed_app_gets_priority_and_power_mode_back(self):
        from core.hibernation_manager import hibernation_manager as h
        from utils import eco_qos
        proc = self.child()
        proc.nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        self.assertTrue(h.sleep_app(proc.pid, proc.name(), "", "low"))
        self.assertEqual(eco_qos.state(proc.pid), [1, 1])
        with h._lock:
            h._sleeping.clear()                      # the crash
        self.assertEqual(h.recover_orphans(path="does-not-exist"), 1)
        self.assertEqual(proc.nice(), psutil.BELOW_NORMAL_PRIORITY_CLASS)
        self.assertEqual(eco_qos.state(proc.pid), [0, 0])

    def test_another_running_pc_workman_keeps_its_entries(self):
        proc, other = self.child(), self.child()
        journal.begin("process", proc.pid, {"name": proc.name(), "created": proc.create_time(),
                                            "behavior": "freeze"}, by="hibernation")
        items = journal._load()
        items[0]["owner"] = {"pid": other.pid, "created": other.create_time()}
        journal._store(items)
        self.assertEqual(journal.recover_processes(), 0)
        self.assertEqual(len(journal.entries()), 1)

    def test_refused_by_windows_stays_for_the_next_start(self):
        """Paused as administrator, started again as an ordinary user."""
        p = self.child()
        before = {"name": p.name(), "created": p.create_time(), "behavior": "freeze"}
        entry = journal.begin("process", p.pid, before, by="hibernation")
        with mock.patch.object(journal, "owner_alive", return_value=False):
            with mock.patch.object(journal, "undo_process", side_effect=psutil.AccessDenied(p.pid)):
                self.assertEqual(journal.recover_processes(), 0)
            self.assertEqual([e["id"] for e in journal.entries()], [entry])
            self.assertEqual(journal.recover_processes(), 1)
        self.assertEqual(journal.entries(), [])

    def test_process_guard_slows_by_default_and_undoes_it(self):
        from core import turbo_manager as tm
        from utils import eco_qos
        g = tm.TurboProcessSuspender()
        self.assertEqual(g.mode, "slow")
        proc = self.child()
        g._suspend(proc)
        self.assertNotEqual(proc.status(), psutil.STATUS_STOPPED, "paused without being asked to")
        self.assertEqual(proc.nice(), psutil.IDLE_PRIORITY_CLASS)
        self.assertEqual(g.suspended_list[0]["mode"], "slow")
        self.assertTrue(g.resume(proc.pid))
        self.assertEqual(proc.nice(), psutil.NORMAL_PRIORITY_CLASS)
        self.assertEqual(eco_qos.state(proc.pid), [0, 0])
        g.mode = "pause"
        g._suspend(proc)
        self.assertTrue(self.paused(proc))
        g.resume_all()
        self.assertFalse(self.paused(proc))


class TestServicesComeBack(JournalCase):

    def _mgr(self):
        from core import turbo_manager as tm
        self.tm = tm
        s = tm.TurboServiceManager()
        s.calls = []
        s._sc = lambda action, svc: (s.calls.append((action, svc)) or (True, "OK"))
        s.load_state()
        return s

    def _stop(self, by):
        s = self._mgr()
        with mock.patch.object(s, "get_profile_services", return_value=["DemoSvc"]), \
                mock.patch.object(s, "get_service_statuses", return_value={"DemoSvc": "running"}):
            s.stop_profile("gaming", by=by)

    def _next_start(self, turbo_on, admin=True):
        s = self._mgr()
        self.assertTrue(s.active, "the next start forgot what was stopped")
        with mock.patch.object(self.tm, "_is_admin", return_value=admin):
            s.recover(turbo_on)
        return s.calls

    def test_after_a_game_they_start_again(self):
        self._stop("game")
        self.assertEqual(self._next_start(turbo_on=False), [("start", "DemoSvc")])
        self.assertEqual(journal.entries(), [])

    def test_turbo_still_on_keeps_them(self):
        self._stop("turbo")
        self.assertEqual(self._next_start(turbo_on=True), [])
        self.assertEqual(self._next_start(turbo_on=False), [("start", "DemoSvc")])

    def test_stopped_by_hand_stays(self):
        self._stop("manual")
        self.assertEqual(self._next_start(turbo_on=False), [])

    def test_without_rights_the_record_stays(self):
        self._stop("game")
        self.assertEqual(self._next_start(turbo_on=False, admin=False), [])
        self.assertEqual(len(journal.entries()), 1)

    def test_list_of_an_older_version_is_taken_over(self):
        from core import turbo_manager as tm
        from utils.prefs_io import load_json, save_json
        p = os.path.join(os.path.dirname(self.path), "turbo_state.json")
        save_json(p, {"svc_stopped": {"WSearch": "running"}, "other": 1})
        with mock.patch.object(tm, "_STATE_PATH", p):
            s = self._mgr()
        self.assertEqual(list(s._stopped), ["WSearch"])
        self.assertEqual(load_json(p), {"other": 1})


class TestPowerPlan(JournalCase):

    def test_crash_on_turbo_plan_goes_back_to_mine(self):
        from core import auto_optimizer as ao
        active = {"g": "MINE"}
        pats = [mock.patch.object(ao, "_is_admin", return_value=True),
                mock.patch.object(ao, "_pp_list", return_value={"Turbo PC": "T"}),
                mock.patch.object(ao, "_pp_active_guid", side_effect=lambda: active["g"]),
                mock.patch.object(ao, "_pp_set", side_effect=lambda g: active.update(g=g) or True)]
        for p in pats:
            p.start()
            self.addCleanup(p.stop)
        self.assertTrue(ao.AutoOptimizer().tpp_activate()[0])
        self.assertEqual(active["g"], "T")
        ao.AutoOptimizer()._tpp_recover()            # the next start, TURBO off
        self.assertEqual(active["g"], "MINE")
        self.assertEqual(journal.entries(), [])


class TestUndoEverything(JournalCase):

    def test_list_and_undo(self):
        from core import undo_all
        from core.hibernation_manager import hibernation_manager as h
        a, b = self.child(), self.child()
        self.assertTrue(h.sleep_app(a.pid, a.name(), "", "freeze"))
        self.assertTrue(h.sleep_app(b.pid, b.name(), "", "freeze"))
        items = undo_all.open_changes()
        self.assertEqual([(i["what"], i["count"]) for i in items], [("paused", 2)])
        self.assertEqual(undo_all.run(), 0)
        for p in (a, b):
            self.assertEqual(p.status(), psutil.STATUS_RUNNING)
        self.assertEqual(undo_all.open_changes(), [])


class TestHckGptRecords(unittest.TestCase):

    def setUp(self):
        from core import gpt_actions as ga
        self.ga, self.path = ga, os.path.join(tempfile.mkdtemp(), "a.json")
        p = mock.patch.object(ga, "_path", lambda: self.path)
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(ga.set_backend, ga.Backend())
        test = self

        class B(ga.Backend):
            plans = [["mine", "Mine", True], ["high", "High", False]]

            def power_plans(self):
                return [tuple(p) for p in self.plans]

            def power_set(self, guid):
                test.seen = [a["status"] for a in ga.history()]
                for p in self.plans:
                    p[2] = p[0] == guid
                if test.die:
                    raise SystemExit             # the program stops right here
                return True
        self.b = B()
        self.die = False
        ga.set_backend(self.b)

    def test_written_before_the_change(self):
        rec = self.ga.apply(self.ga.propose("power", "high"))
        self.assertEqual(self.seen, ["pending"])
        self.assertEqual(rec["status"], "applied")
        self.assertEqual(len(self.ga.history()), 1)

    def test_stopped_in_the_middle_still_has_undo(self):
        self.die = True
        with self.assertRaises(SystemExit):
            self.ga.apply(self.ga.propose("power", "high"))
        self.die = False
        self.assertEqual(self.ga.settle_pending(), 1)
        rec = self.ga.history()[0]
        self.assertEqual(rec["status"], "applied")
        self.assertTrue(self.ga.undo(rec["id"]))
        self.assertTrue(self.b.plans[0][2], "my plan is not back")

    def test_full_disk_changes_nothing(self):
        prop = self.ga.propose("power", "high")
        with mock.patch.object(self.ga, "_save", return_value=False):
            rec = self.ga.apply(prop)
        self.assertEqual((rec["status"], rec["error"]), ("failed", "disk"))
        self.assertTrue(self.b.plans[0][2])


if __name__ == "__main__":
    unittest.main()
