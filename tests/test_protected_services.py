"""One list of services nobody in PC Workman may stop (2026-12-12).
subprocess is replaced everywhere: no real service is ever touched."""
import os
import re
import unittest
from unittest import mock

from core import protected_services as ps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _ran(run):
    return [" ".join(c.args[0]) for c in run.call_args_list]


class TestList(unittest.TestCase):

    def test_case_and_user_copies_do_not_matter(self):
        for n in ("WinDefend", "windefend", "Windefend", "AudioSrv", "BITS", "wuauserv", "BFE",
                  "vgc", "EasyAntiCheat_EOS", "BEService", " RpcSs ", "StateRepository_3f2a1"):
            self.assertTrue(ps.is_protected_service(n), n)

    def test_the_usual_choices_stay_possible(self):
        from core.turbo_manager import PROFILES, RECOMMENDED
        from hck_gpt.services_manager import ServicesManager
        offered = {s for p in PROFILES.values() for s in p["services"]}
        offered |= {s for r in RECOMMENDED for s in r["services"]}
        offered |= {s for c in ServicesManager.SERVICES.values() for s in c["services"]}
        self.assertGreater(len(offered), 15)
        for s in offered:
            self.assertFalse(ps.is_protected_service(s), f"{s} is offered and protected at once")

    def test_every_essential_row_is_protected(self):
        from ui.pages.services_manager import _CATALOGUE
        for name, _d, cat, _t in _CATALOGUE:
            if cat == "essential":
                self.assertTrue(ps.is_protected_service(name), name)

    def test_when_in_doubt_the_answer_is_no(self):
        for bad in ("", "  ", None, 5):
            self.assertTrue(ps.is_protected_service(bad))
        self.assertFalse(ps.allowed(None))
        self.assertFalse(ps.allowed(["stop"]))

    def test_only_weakening_is_refused(self):
        self.assertFalse(ps.allowed(["stop", "BITS"]))
        self.assertFalse(ps.allowed(["DELETE", "WinDefend"]))
        self.assertFalse(ps.allowed(["config", "wuauserv", "start=", "disabled"]))
        self.assertTrue(ps.allowed(["start", "BITS"]))
        self.assertTrue(ps.allowed(["config", "BITS", "start=", "delayed-auto"]))
        self.assertTrue(ps.allowed(["stop", "Fax"]))


class TestEveryDoor(unittest.TestCase):
    """The call that would change Windows is the one that refuses."""

    def setUp(self):
        p = mock.patch("subprocess.run", return_value=mock.Mock(returncode=0, stdout="", stderr=b""))
        self.run = p.start()
        self.addCleanup(p.stop)

    def test_turbo(self):
        from core.turbo_manager import TurboServiceManager
        t = TurboServiceManager.__new__(TurboServiceManager)
        with mock.patch("core.turbo_manager._log", lambda *a: None):
            self.assertEqual(t._sc("stop", "windefend"), (False, "protected"))
            self.assertEqual(_ran(self.run), [])

    def test_services_page(self):
        from ui.pages.services_manager import _sc_run
        self.assertFalse(_sc_run(["stop", "Audiosrv"])[0])
        self.assertEqual(_ran(self.run), [])
        self.assertTrue(_sc_run(["start", "Audiosrv"])[0])

    def test_chat(self):
        from core import gpt_actions as ga
        b = ga.Backend()
        self.assertFalse(b.service_set("BITS", "demand", False))
        self.assertFalse(b.service_set("BITS", "disabled", None))
        self.assertEqual(_ran(self.run), [])
        self.assertTrue(b.service_set("BITS", "auto", True), "putting it back must always work")
        self.assertIsNone(ga.propose("service", "WinDefend"))

    def test_chat_apply_refuses_a_forged_proposal(self):
        from core import gpt_actions as ga
        fake = mock.Mock()
        fake.is_admin.return_value = True
        with mock.patch.object(ga, "_backend", fake), mock.patch.object(ga, "_load", lambda: []), \
                mock.patch.object(ga, "_save", lambda a: None):
            rec = ga.apply({"kind": "service", "target": "WinDefend"})
        self.assertEqual((rec["status"], rec["error"]), ("failed", "protected"))
        fake.service_set.assert_not_called()

    def test_old_setup_wizard(self):
        from hck_gpt.services_manager import ServicesManager
        s = ServicesManager(config_path=os.path.join(ROOT, "does", "not", "exist.json"))
        s.is_windows = True
        self.assertFalse(s.disable_service("mpssvc")[0])
        self.assertEqual(_ran(self.run), [])


class TestNoNewDoor(unittest.TestCase):

    def test_only_known_files_change_services(self):
        """A new place that stops services has to ask the list first; add it
        here only together with a test in TestEveryDoor."""
        known = {os.path.join("core", "turbo_manager.py"), os.path.join("core", "gpt_actions.py"),
                 os.path.join("ui", "pages", "services_manager.py"),
                 os.path.join("hck_gpt", "services_manager.py")}
        rx = re.compile(r"""["']sc(?:\.exe)?["']\)?\s*,\s*(?:["'](?:stop|config|delete|pause)["']|action)"""
                        r"""|Stop-Service|Set-Service|ChangeServiceConfig|["']sc["']\)?\]\s*\+"""
                        r"""|["']start["'] if run else ["']stop["']""", re.I)
        found = set()
        for top in ("core", "ui", "hck_gpt", "utils"):
            for dp, _d, fn in os.walk(os.path.join(ROOT, top)):
                for f in fn:
                    if f.endswith(".py"):
                        p = os.path.join(dp, f)
                        with open(p, encoding="utf-8") as fh:
                            if rx.search(fh.read()):
                                found.add(os.path.relpath(p, ROOT))
        self.assertEqual(found, known)


if __name__ == "__main__":
    unittest.main()
