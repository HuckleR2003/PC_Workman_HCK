"""core/forum_report.py and its window: useful on a forum, and nothing personal."""
import os
import time
import tkinter as tk
import unittest
from unittest import mock

from core import forum_report as f


class TestScrub(unittest.TestCase):

    def test_everything_personal_goes(self):
        me = {"USERNAME": "Janina", "COMPUTERNAME": "SALON-PC7", "USERDOMAIN": "SALON-PC7"}
        with mock.patch.dict(os.environ, me), mock.patch("os.path.expanduser", return_value=r"C:\Users\janin"):
            out = f.scrub(r"""Janina at salon-pc7, C:\Users\janin\Desktop\crash dump.txt and "D:\Work\secret\a.sys",
                janina@example.com, 192.168.1.20, AA-BB-CC-DD-EE-FF, janin,
                {4d36e968-e325-11ce-bfc1-08002be10318}, S-1-5-21-1004336348-1177238915-682003330""")
        for bad in ("janin", "salon", "secret", "example", "192.168", "AA-BB", "4d36e968", "1177238915"):
            self.assertNotIn(bad.lower(), out.lower())

    def test_parts_and_versions_stay(self):
        line = "GPU: NVIDIA GeForce RTX 3050, 8 GB, driver 610.88 (2026-07-22), Windows 11 Pro 26H2, 26300.10248, 10.0.26100.1, C: 60 / 292 GB"
        with mock.patch.dict(os.environ, {"USERNAME": "user", "COMPUTERNAME": "PC", "USERDOMAIN": "PC"}), \
                mock.patch("os.path.expanduser", return_value=r"C:\Users\user"):
            self.assertEqual(f.scrub(line), line)


class TestText(unittest.TestCase):

    def test_post(self):
        t = f.text([("PC", ["CPU: X"])], "It stutters", "en")
        self.assertTrue(t.startswith("It stutters\n\n**PC**\n- CPU: X\n"))
        self.assertIn("serial numbers left out", t)

    def test_no_program_names_and_no_chat_words(self):
        found = [{"sev": 1, "code": "xmp_off", "data": {"mhz": 2133, "rated": 3200}},
                 {"sev": 1, "code": "process_up", "data": {"name": "secretapp"}}]
        with mock.patch("core.pc_insight.findings", return_value=found):
            rows = f._wrong("en")
        self.assertEqual(len(rows), 1)
        self.assertNotIn("'xmp'", rows[0])
        now = time.time()
        with mock.patch("core.shutdown_story._events", return_value=[]), \
                mock.patch("core.shutdown_story._changes", return_value=[
                    (now, "Zainstalowano: Gra", "Installed: Gra"), (now, "PC Workman: x", "PC Workman: x"), (now, "KB1", "KB1")]):
            self.assertEqual([r.split(" ", 1)[1] for r in f._changed("en")], ["KB1"])

    def test_game_is_not_named(self):
        from core import game_verdict as g
        v = g.judge([{"gpu": 99.0, "thread": 50.0, "cpu": 30.0, "vram": 40.0, "ram": 60.0, "hot": False, "fps": None}] * 60)
        with mock.patch("core.game_verdict.last", return_value=[{"game": "Secret Game", "end": time.time(), "verdict": v}]):
            rows = f._game("en")
        self.assertIn("graphics card was the limit", rows[0])
        self.assertNotIn("Secret", " ".join(rows))

    def test_one_broken_source_does_not_take_the_rest(self):
        with mock.patch.object(f, "_parts", side_effect=RuntimeError), mock.patch.object(f, "_day", return_value=["CPU: 5%"]), \
                mock.patch.object(f, "_wrong", return_value=[]), mock.patch.object(f, "_shutdowns", return_value=[]), \
                mock.patch.object(f, "_game", return_value=[]), mock.patch.object(f, "_changed", return_value=[]):
            self.assertEqual(f.gather("en"), [("Last 24 hours", ["CPU: 5%"])])


class TestShutdownRange(unittest.TestCase):

    def test_thirty_days_stay_thirty_after_a_longer_read(self):
        from core import shutdown_story as s
        now = time.time()
        rows = [{"boot": now - 5 * 86400}, {"boot": now - 45 * 86400}]
        with mock.patch.object(s, "_events", return_value=[]), mock.patch.object(s, "build", return_value=rows):
            self.assertEqual((len(s.stories(30)), len(s.stories(60))), (1, 2))


class TestWindow(unittest.TestCase):

    def test_copied_at_once_and_after_a_note(self):
        from ui.components import forum_window as w
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(root.destroy)
        root.withdraw()
        clip = []
        with mock.patch.object(tk.Misc, "clipboard_append", lambda self, s, **k: clip.append(s)), \
                mock.patch.object(tk.Misc, "clipboard_clear", lambda self, **k: None), \
                mock.patch("core.forum_report.gather", lambda lang: [("PC", ["CPU: " + lang])]):
            win = w.open_forum_report(root)
            self.assertIs(w.open_forum_report(root), win)

            def wait(n):
                end = time.time() + 5
                while len(clip) < n and time.time() < end:
                    root.update()
                    time.sleep(0.02)
            wait(1)
            self.assertIn("CPU: ", clip[-1])
            win.note.insert(0, "It stutters")
            win._later()
            wait(2)
            self.assertTrue(clip[-1].startswith("It stutters"))
            win._close()


class TestChat(unittest.TestCase):

    def test_question(self):
        from hck_gpt.intents.parser import intent_parser as p
        from hck_gpt.responses.builder import response_builder as rb
        for q in ("zrób raport na forum", "skopiuj specyfikację mojego komputera", "wrzucić specyfikację na reddit",
                  "copy my pc specs", "make a report for the forum"):
            self.assertEqual(p.parse(q).intent, "forum_report", q)
        for q in ("raport zdrowia", "raport poranny", "jaki mam procesor"):
            self.assertNotEqual(p.parse(q).intent, "forum_report", q)
        self.assertIn("{{act:forum|last|", "\n".join(rb.build(p.parse("copy my pc specs"), "en")))


if __name__ == "__main__":
    unittest.main()
