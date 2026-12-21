"""core/in_use.py: an app someone is using is never slowed down or paused."""
import subprocess
import sys
import time
import unittest
from unittest import mock

import psutil

from core import in_use


class TestReasons(unittest.TestCase):

    def test_no_answer_means_leave_it_alone(self):
        with mock.patch.object(in_use, "sound_pids", side_effect=OSError("no answer")):
            self.assertEqual(in_use.reasons(["chrome.exe"]), {"chrome.exe": "unknown"})

    def test_sound_of_one_process_covers_the_family(self):
        me = psutil.Process()
        with mock.patch.object(in_use, "sound_pids", return_value={me.pid}), \
                mock.patch.object(in_use, "_open_devices", return_value=set()):
            self.assertEqual(in_use.reasons([me.name().upper(), "nothing.exe"]), {me.name().lower(): "sound"})

    def test_microphone_and_camera(self):
        def _open(cap):
            return {"discord.exe"} if cap == "microphone" else {"pkg:msteams"}
        with mock.patch.object(in_use, "sound_pids", return_value=set()), \
                mock.patch.object(in_use, "_open_devices", side_effect=_open):
            self.assertEqual(in_use.reasons(["Discord.exe", "spotify.exe"]), {"discord.exe": "mic"})
        self.assertTrue(in_use._match("ms-teams.exe", {
            r"c:\program files\windowsapps\msteams_25_x64__8wekyb\ms-teams.exe"}, {"pkg:msteams"}))

    def test_moving_files(self):
        c = subprocess.Popen([sys.executable, "-c",
                              "import os,time\nf=open(os.devnull,'wb')\nt=time.time()\n"
                              "while time.time()-t<8: f.write(b'x'*1048576); f.flush()"],
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            time.sleep(0.4)
            with mock.patch.object(in_use, "sound_pids", return_value=set()), \
                    mock.patch.object(in_use, "_open_devices", return_value=set()):
                name = psutil.Process(c.pid).name().lower()
                self.assertEqual(in_use.reasons([name], files=True), {name: "files"})
        finally:
            c.kill()
            c.wait(timeout=5)

    def test_unsaved_work_in_the_title(self):
        for t in ("*notes.txt \u2013 Notepad", "\u25cf main.py - project - Visual Studio Code", "photo.psd * - Paint",
                  r"*C:\a\b.txt - Notepad++", "Book1.xlsx* - Excel"):
            self.assertTrue(in_use.unsaved_title(t), t)
        for t in ("", "*", "notes.txt - Notepad", "M*A*S*H - Player", "***** hotel - Opera", "* * *", "2 * 3 = 6 - Calc",
                  "** sale ** - Edge"):
            self.assertFalse(in_use.unsaved_title(t), t)
        me = psutil.Process()
        with mock.patch.object(in_use, "sound_pids", return_value=set()), \
                mock.patch.object(in_use, "_open_devices", return_value=set()), \
                mock.patch.object(in_use, "unsaved_pids", return_value={me.pid}):
            self.assertEqual(in_use.reasons([me.name()]), {me.name().lower(): "unsaved"})

    def test_no_window_at_all_is_an_answer(self):
        # a desktop without windows, with an old error code left by something else
        import win32api
        import win32gui

        def _none(_cb, _x):
            if win32api.GetLastError():
                raise OSError(win32api.GetLastError(), "EnumWindows")
        win32api.SetLastError(126)
        with mock.patch.object(win32gui, "EnumWindows", _none):
            self.assertEqual(in_use.unsaved_pids(), set())

    def test_every_reason_has_words(self):
        for r in ("sound", "mic", "camera", "files", "unsaved", "unknown"):
            self.assertTrue(in_use.text(r, "pl") and in_use.text(r, "en"))


class TestNobodyLosesACall(unittest.TestCase):

    def setUp(self):
        self.c = subprocess.Popen(["ping", "-n", "60", "127.0.0.1"], stdout=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.p = psutil.Process(self.c.pid)

    def tearDown(self):
        self.c.kill()
        self.c.wait(timeout=5)

    def test_hibernation_refuses_and_says_why(self):
        from core.hibernation_manager import hibernation_manager as h
        before = self.p.nice()                     # a child takes over our own priority
        for behavior in ("low", "freeze"):
            with mock.patch.object(in_use, "reasons", return_value={"ping.exe": "mic"}):
                self.assertFalse(h.sleep_app(self.p.pid, "PING.EXE", "", behavior))
            self.assertEqual(h.last_refusal, "mic")
            self.assertEqual(self.p.status(), psutil.STATUS_RUNNING)
            self.assertEqual(self.p.nice(), before)

    def test_turbo_puts_nobody_to_sleep_when_it_cannot_tell(self):
        from core.hibernation_manager import hibernation_manager as h
        with mock.patch.object(h, "_turbo_behaviors", {"ping.exe": "freeze"}), \
                mock.patch.object(in_use, "reasons", side_effect=RuntimeError), \
                mock.patch.object(h, "sleep_app") as sl:
            self.assertEqual(h.apply_turbo_behaviors(), 0)
        sl.assert_not_called()


if __name__ == "__main__":
    unittest.main()
