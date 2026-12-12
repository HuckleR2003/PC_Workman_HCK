"""tests.test_public_protected_list
The website publishes the protected list as open data
(docs/assets/data/protected-processes.json). It must say exactly what the code
does, so this test fails when one of them changes without the other.
"""
import json
import os
import unittest

from core import protected_processes as pp

_JSON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     "docs", "assets", "data", "protected-processes.json")


@unittest.skipUnless(os.path.isfile(_JSON), "website files are not in this checkout")
class TestPublicProtectedList(unittest.TestCase):

    def setUp(self):
        with open(_JSON, encoding="utf-8") as f:
            self.d = json.load(f)

    def test_anti_cheat_matches_the_code(self):
        self.assertEqual(set(self.d["anti_cheat"]), set(pp.PROTECTED_EXES))
        self.assertEqual(tuple(self.d["anti_cheat_name_patterns"]), tuple(pp.PROTECTED_KEYWORDS))

    def test_windows_matches_the_code(self):
        public = set(self.d["windows_critical"]) | set(self.d["windows_security"])
        self.assertEqual(public, set(pp.SYSTEM_CRITICAL))

    def test_every_published_name_is_refused(self):
        for key in ("anti_cheat", "windows_critical", "windows_security", "pc_workman_itself"):
            for name in self.d[key]:
                with self.subTest(name=name):
                    self.assertTrue(pp.is_protected(name), name)


if __name__ == "__main__":
    unittest.main()
