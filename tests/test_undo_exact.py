"""UNDO means exactly the state before (2026-12-21, after the trials on two
virtual machines). No test changes a power plan, a service or a real startup
entry: powercfg and sc are faked, the registry part uses a key of its own."""
import os
import tempfile
import unittest
import uuid
from unittest import mock

from core import auto_optimizer as ao, change_journal as cj, gpt_actions as ga, service_control as sc

BAL, TURBO = "381b4222-f694-41f0-9685-ff5bb260df2e", "9335f4e7-ce17-4a73-8054-319421a297f5"
OTHER = "fefc3033-4364-4b38-b822-e7b158c466bb"


def _listing(*rows):
    out = "\r\nExisting Power Schemes (* Active)\r\n-----------------------------------\r\n"
    for guid, name, on in rows:
        out += f"Power Scheme GUID: {guid}  ({name})" + (" *" if on else "") + "\r\n"
    return mock.Mock(stdout=out.encode("cp852"), returncode=0)


class PlanNames(unittest.TestCase):
    def _names(self, *rows):
        with mock.patch.object(ao.subprocess, "run", return_value=_listing(*rows)):
            return ao._pp_list()

    def test_the_active_plan_keeps_its_name(self):
        self.assertEqual(self._names((BAL, "Balanced", False), (TURBO, "Turbo PC", True)),
                         {"Balanced": BAL, "Turbo PC": TURBO})

    def test_of_two_with_one_name_the_active_one(self):
        for rows in (((TURBO, "Turbo PC", True), (OTHER, "Turbo PC", False)),
                     ((OTHER, "Turbo PC", False), (TURBO, "Turbo PC", True))):
            self.assertEqual(self._names(*rows)["Turbo PC"], TURBO)

    def test_brackets_inside_a_name(self):
        self.assertIn("My plan (quiet)", self._names((BAL, "My plan (quiet)", True)))


class AfterARestart(unittest.TestCase):
    """TURBO on, Windows restarts, TURBO is off at the next start."""

    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.active = TURBO
        self.ps = [mock.patch.object(cj, "_PATH", os.path.join(self.dir, "j.json")),
                   mock.patch.object(ao, "_STATE_PATH", os.path.join(self.dir, "s.json")),
                   mock.patch.object(ao, "_pp_active_guid", lambda: self.active),
                   mock.patch.object(ao, "_pp_set", self._set)]
        for p in self.ps:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in self.ps])

    def _set(self, guid):
        self.active = guid
        return True

    def _recover(self, listing, mode="max"):
        o = ao.AutoOptimizer.__new__(ao.AutoOptimizer)
        o._tpp_mode, o._turbo_on, o._tpp_on_turbo = mode, False, True
        o._tpp_active, o._tpp_original_guid, o._tpp_turbo_guid = False, None, None
        o._listeners, o._last_status = [], ""
        with mock.patch.object(ao.subprocess, "run", return_value=listing):
            o._tpp_recover()
        return o

    def test_the_plan_comes_back(self):
        cj.begin("power", "plan", {"guid": BAL}, by="turbo")          # a note of 2.0.0 test builds
        self._recover(_listing((BAL, "Balanced", False), (TURBO, "Turbo PC", True)))
        self.assertEqual(self.active, BAL)
        self.assertEqual(cj.entries("power"), [])

    def test_even_when_the_plan_was_renamed_or_the_mode_changed(self):
        cj.begin("power", "plan", {"guid": BAL, "to": TURBO}, by="turbo")
        self._recover(_listing((BAL, "Balanced", False), (TURBO, "Something", True)), mode="eco")
        self.assertEqual(self.active, BAL)

    def test_a_plan_the_user_chose_since_stays(self):
        cj.begin("power", "plan", {"guid": BAL, "to": TURBO}, by="turbo")
        self.active = OTHER
        self._recover(_listing((BAL, "Balanced", False), (TURBO, "Turbo PC", False), (OTHER, "Mine", True)))
        self.assertEqual(self.active, OTHER)
        self.assertEqual(cj.entries("power"), [])

    def test_no_answer_from_windows_keeps_the_note(self):
        cj.begin("power", "plan", {"guid": BAL, "to": TURBO}, by="turbo")
        self.active = None
        self._recover(_listing())
        self.assertEqual(len(cj.entries("power")), 1)


class ServiceStart(unittest.TestCase):
    def _go(self, states, codes):
        seq, sent = list(states), []

        def state(_n):
            return seq.pop(0) if len(seq) > 1 else seq[0]

        def run():
            sent.append(1)
            return codes[len(sent) - 1]
        with mock.patch.object(sc, "state", state), mock.patch.object(sc, "_STEP_S", 0):
            return sc.start("X", run), len(sent)

    def test_waits_until_it_has_stopped(self):
        self.assertEqual(self._go(["stop_pending", "stop_pending", "stopped", "start_pending", "running"], [0]), (0, 1))

    def test_already_running_that_was_still_stopping(self):
        self.assertEqual(self._go(["running", "stop_pending", "stopped", "running"], [1056, 0]), (0, 2))

    def test_a_refusal_is_a_refusal(self):
        self.assertEqual(self._go(["stopped"], [5]), (5, 1))

    def test_closing_does_not_wait(self):
        import time
        from core import turbo_manager as tm
        tried = []
        with mock.patch.object(sc, "HURRY_S", 0.2), mock.patch.object(sc, "state", lambda n: "stop_pending" if n == "A" else "start_pending"):
            t = time.monotonic()
            self.assertEqual(sc.start("A", lambda: tried.append("A") or 0, hurry=True), sc.STILL_STOPPING)
            self.assertEqual(sc.start("B", lambda: tried.append("B") or 0, hurry=True), 0)
            self.assertLess(time.monotonic() - t, 2)
        self.assertEqual(tried, ["B"])
        # not started: it stays on the list, and the next run starts it
        m = tm.TurboServiceManager.__new__(tm.TurboServiceManager)
        m._hurry = True
        with mock.patch.object(sc, "HURRY_S", 0.1), mock.patch.object(sc, "state", lambda n: "stop_pending"), \
                mock.patch.object(tm, "_svc_allowed", lambda a: True), mock.patch.object(tm.subprocess, "run") as run:
            self.assertFalse(m._sc("start", "A")[0])
            run.assert_not_called()

    def test_one_that_ends_by_itself(self):
        self.assertEqual(self._go(["stopped"], [0, 0]), (0, 2))


@unittest.skipUnless(os.name == "nt", "Windows registry")
class StartupFlag(unittest.TestCase):
    def setUp(self):
        import winreg
        from ui.pages import startup_manager as sm
        self.wr, self.sm = winreg, sm
        self.path = r"Software\PCW_unit_test_" + uuid.uuid4().hex[:8]
        p = mock.patch.object(sm, "_SA_MAP", {"HKCU": (winreg.HKEY_CURRENT_USER, self.path)})
        p.start()
        self.addCleanup(p.stop)
        winreg.CloseKey(winreg.CreateKey(winreg.HKEY_CURRENT_USER, self.path))
        self.addCleanup(lambda: winreg.DeleteKey(winreg.HKEY_CURRENT_USER, self.path))

    def _value(self):
        try:
            with self.wr.OpenKey(self.wr.HKEY_CURRENT_USER, self.path) as k:
                return self.wr.QueryValueEx(k, "OneDrive")[0]
        except FileNotFoundError:
            return None

    def _round(self):
        raw = self.sm._approved_raw("HKCU", "OneDrive")
        self.assertTrue(self.sm._set_startup_approved("HKCU", "OneDrive", False))
        self.assertEqual(self._value()[0], 3)
        self.assertTrue(self.sm._put_back_approved("HKCU", "OneDrive", raw))

    def test_no_flag_before_no_flag_after(self):
        self._round()
        self.assertIsNone(self._value())

    def test_the_very_same_bytes(self):
        old = bytes([6, 0, 0, 0] + [7] * 8)
        with self.wr.CreateKey(self.wr.HKEY_CURRENT_USER, self.path) as k:
            self.wr.SetValueEx(k, "OneDrive", 0, self.wr.REG_BINARY, old)
        self._round()
        self.assertEqual(self._value(), old)

    def test_switched_off_elsewhere_or_unknown_means_on(self):
        for raw in ("030000000000000000000000", None, "junk"):
            self.assertTrue(self.sm._put_back_approved("HKCU", "OneDrive", raw))
            self.assertEqual(self._value()[0], 2)


class HalfDone(unittest.TestCase):
    """The start type changed, then Windows refused to stop the service."""

    class B(ga.Backend):
        def __init__(self, stubborn=False):
            self.start, self.stubborn = "auto", stubborn

        def is_admin(self):
            return True

        def service_state(self, name):
            return {"start": self.start, "running": True, "display": name}

        def service_set(self, name, start, run):
            if start == "demand":
                self.start = start
                return False
            if not self.stubborn:
                self.start = start
            return not self.stubborn

    def _apply(self, b):
        path = os.path.join(tempfile.mkdtemp(), "a.json")
        with mock.patch.object(ga, "_path", lambda: path), mock.patch.object(ga, "_receipt", lambda *a, **k: None):
            ga.set_backend(b)
            try:
                rec = ga.apply({"kind": "service", "target": "DiagTrack", "state": b.service_state("DiagTrack")})
                return rec, ga.undo(rec["id"])
            finally:
                ga.set_backend(ga.Backend())

    def test_it_is_put_back_at_once(self):
        b = self.B()
        rec, _ = self._apply(b)
        self.assertEqual((rec["status"], b.start), ("failed", "auto"))

    def test_or_undo_stays_and_does_not_lie(self):
        rec, undone = self._apply(self.B(stubborn=True))
        self.assertEqual(rec["status"], "applied")
        self.assertFalse(undone)


class WrongShape(unittest.TestCase):
    def test_a_list_where_settings_were(self):
        from utils.prefs_io import load_json, save_json
        p = os.path.join(tempfile.mkdtemp(), "x.json")
        save_json(p, {"a": 1})
        save_json(p, {"a": 2})
        with open(p, "w") as f:
            f.write("[1, 2, 3]")
        self.assertEqual(load_json(p, {}), {"a": 1})             # the copy next to it
        os.remove(p + ".bak")
        with open(p, "w") as f:
            f.write("[1, 2, 3]")
        self.assertEqual(load_json(p, {}), {})
        self.assertEqual(load_json(p, []), [1, 2, 3])
        self.assertEqual(load_json(p), [1, 2, 3])


if __name__ == "__main__":
    unittest.main()
