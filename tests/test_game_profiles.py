"""Per-game profiles (core/game_profiles.py), 2026-11-21. Fake overlay and
TURBO: a test must never stop real services."""
import os
import tempfile
import time
import unittest
from unittest import mock

from core import game_profiles as gp


class _Calls:
    def __init__(self):
        self.log = []


class ProfilesTest(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(tempfile.mkdtemp(), "game_profiles.json")
        self.m = mock.patch.object(gp, "_path", lambda: self.p)
        self.m.start()
        self.c = _Calls()
        self.admin = True
        self.turbo_active = False
        log = self.c.log
        self.r = gp.ProfileRunner(
            root_getter=lambda: None,
            overlay_on=lambda m, s: log.append(("overlay_on", tuple(m or ()))),
            overlay_off=lambda: log.append(("overlay_off",)),
            turbo_on=lambda g: log.append(("turbo_on", g)),
            turbo_off=lambda: log.append(("turbo_off",)),
            is_admin=lambda: self.admin,
            turbo_active=lambda: self.turbo_active)
        self.r._in_thread = staticmethod(lambda fn: fn())

    def tearDown(self):
        self.m.stop()

    def test_no_profile_nothing_happens_but_game_is_listed(self):
        self.r.on_game_event("start", "Cyberpunk2077.exe", "Cyberpunk 2077")
        self.r.on_game_event("end", "Cyberpunk2077.exe")
        self.assertEqual(self.c.log, [])
        self.assertEqual(gp.seen()[0]["name"], "Cyberpunk 2077")

    def test_profile_overlay_and_turbo_then_undone(self):
        fam = gp._family("Cyberpunk2077.exe")
        gp.put(fam, "Cyberpunk 2077", overlay=True, turbo=True, metrics=["fps", "gpu_temp"])
        self.r.on_game_event("start", "Cyberpunk2077.exe")
        self.r.on_game_event("end", "Cyberpunk2077.exe")
        self.assertEqual(self.c.log, [("overlay_on", ("fps", "gpu_temp")), ("turbo_on", "Cyberpunk 2077"),
                                      ("overlay_off",), ("turbo_off",)])

    def test_turbo_skipped_without_admin_or_when_user_started_it(self):
        fam = gp._family("game.exe")
        gp.put(fam, "Game", overlay=False, turbo=True)
        self.admin = False
        self.r.on_game_event("start", "game.exe")
        self.r.on_game_event("end", "game.exe")
        self.admin, self.turbo_active = True, True
        self.r.on_game_event("start", "game.exe")
        self.r.on_game_event("end", "game.exe")
        self.assertEqual(self.c.log, [], "the user's own TURBO is not touched")

    def test_end_of_another_process_does_not_close(self):
        fam = gp._family("game.exe")
        gp.put(fam, "Game", overlay=True, turbo=False)
        self.r.on_game_event("start", "game.exe")
        self.r.on_game_event("end", "launcher.exe")
        self.assertEqual(self.c.log, [("overlay_on", ())])

    def test_both_off_removes_profile(self):
        gp.put("x", "X", overlay=True, turbo=False)
        gp.put("x", "X", overlay=False, turbo=False)
        self.assertEqual(gp.profiles(), {})


if __name__ == "__main__":
    unittest.main()
