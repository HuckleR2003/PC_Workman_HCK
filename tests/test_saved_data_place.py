"""Saved data lives in utils.paths.APP_DIR, never next to the program's own modules.

In the packaged app the modules are in _internal, which every update replaces (and which the Store
keeps read-only), so a file saved there is lost, and "Delete my data" does not find it."""
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestSavedDataPlace(unittest.TestCase):
    def test_the_startup_watcher_saves_in_the_data_folder(self):
        from core import startup_watcher
        from utils.paths import APP_DIR
        self.assertEqual(os.path.normcase(startup_watcher._CACHE_FILE),
                         os.path.normcase(os.path.join(APP_DIR, "data", "cache", "system_watchers.json")))

    def test_a_module_that_builds_a_data_path_asks_utils_paths(self):
        """data/cache, data/logs or settings built in a module means that module knows APP_DIR."""
        rx = re.compile(r'["\']data["\'],\s*["\'](?:cache|logs)["\']|["\']settings["\'],\s*["\'][\w.]+\.json["\']')
        bad = []
        for top in ("core", "ui", "utils", "hck_gpt", "hck_stats_engine"):
            for d, _, files in os.walk(os.path.join(ROOT, top)):
                for f in files:
                    if not f.endswith(".py") or f == "paths.py":
                        continue
                    with open(os.path.join(d, f), encoding="utf-8", errors="replace") as h:
                        text = h.read()
                    if "__file__" in text and rx.search(text) and "utils.paths" not in text \
                            and "sys.executable" not in text:
                        bad.append(os.path.relpath(os.path.join(d, f), ROOT))
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
