"""tests.test_store_startup_honest - the Store package without unvirtualizedResources (2026-11-30).

Microsoft declined the restricted capability unvirtualizedResources, so from 1.9.8
the Store package keeps registry write virtualization on: a StartupApproved or
Store-app "State" value written from the package lands in its private registry
and Windows ignores it. hck_GPT's decision card must not say "Done" for such a
change; scheduled tasks go through the Task Scheduler service and still work.
"""
import unittest
from unittest import mock

from core import gpt_actions as ga


class _Backend(ga.Backend):
    def __init__(self):
        self.writes = []

    def startup_entries(self):
        return [{"id": "HKCU:opera", "name": "Opera GX Browser Assistant", "exe": "browser_assistant.exe",
                 "value": "", "hive": "HKCU", "_enabled": True},
                {"id": "TASK:upd", "name": "Opera GX scheduled assistant", "exe": "opera_autoupdate.exe",
                 "value": "", "hive": "TASK", "_enabled": True, "_task": True}]

    def startup_set(self, entry, enable):
        self.writes.append((entry.get("id"), enable))
        return True

    def startup_note(self, entry, disabled):
        return None


class TestStoreStartup(unittest.TestCase):

    def setUp(self):
        self.b = _Backend()
        ga.set_backend(self.b)
        self.addCleanup(ga.set_backend, ga.Backend())
        p = mock.patch("core.gpt_actions._save", lambda acts: True)
        p.start()
        self.addCleanup(p.stop)

    def test_registry_entry_is_blocked_in_the_store(self):
        with mock.patch("utils.install_kind.registry_virtualized", lambda *a, **k: True):
            prop = ga.propose("startup", "HKCU:opera", deep=False)
            self.assertTrue(prop["store_blocked"])
            rec = ga.apply(prop)
        self.assertEqual((rec["status"], rec["error"]), ("failed", "store"))
        self.assertEqual(self.b.writes, [], "nothing is written into the package's private registry")

    def test_scheduled_task_still_works_in_the_store(self):
        with mock.patch("utils.install_kind.registry_virtualized", lambda *a, **k: True):
            prop = ga.propose("startup", "TASK:upd", deep=False)
            self.assertFalse(prop["store_blocked"])
            rec = ga.apply(prop)
        self.assertEqual(rec["status"], "applied")

    def test_zip_install_unchanged(self):
        with mock.patch("utils.install_kind.registry_virtualized", lambda *a, **k: False):
            prop = ga.propose("startup", "HKCU:opera", deep=False)
            self.assertFalse(prop["store_blocked"])
            self.assertEqual(ga.apply(prop)["status"], "applied")


class TestManifestCheck(unittest.TestCase):

    def test_manifest_without_the_flag_is_virtualized(self):
        import os
        import tempfile
        from utils.install_kind import registry_virtualized
        d = tempfile.mkdtemp()
        p = os.path.join(d, "AppxManifest.xml")
        with open(p, "w", encoding="utf-8") as f:
            f.write('<Package><Capabilities><rescap:Capability Name="runFullTrust" /></Capabilities></Package>')
        self.assertTrue(registry_virtualized(p, store=True))
        self.assertFalse(registry_virtualized(p, store=False))


if __name__ == "__main__":
    unittest.main()
