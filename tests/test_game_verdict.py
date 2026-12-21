"""core/game_verdict.py: which part was the limit, and when to keep quiet."""
import os
import threading
import time
import unittest
from unittest import mock

from core import game_verdict as g


def play(n=100, **kw):
    base = {"gpu": 60.0, "thread": 50.0, "cpu": 30.0, "vram": 40.0, "ram": 60.0, "hot": False, "fps": None}
    return [dict(base, **kw) for _ in range(n)]


class TestJudge(unittest.TestCase):

    def test_each_limit(self):
        for want, kw in (("gpu", dict(gpu=98)), ("gpu", dict(gpu=98, thread=99)), ("cpu", dict(thread=97)),
                         ("cpu", dict(cpu=95, thread=40)), ("vram", dict(vram=99)), ("ram", dict(ram=96)),
                         ("heat", dict(gpu=98, hot=True)), ("free", {}), ("cap", dict(fps=60.0)),
                         ("cap", dict(fps=60.0, thread=99)), ("unknown", dict(gpu=None))):
            self.assertEqual(g.judge(play(**kw))["kind"], want, kw)

    def test_one_busy_thread_is_seen_where_the_average_hides_it(self):
        v = g.judge(play(thread=99, cpu=22))
        self.assertEqual(v["kind"], "cpu")
        self.assertIn("jednym wątku", g.tell(v, "pl")["head"])
        self.assertIn("Najpewniej", g.tell(v, "pl")["head"])

    def test_fps_that_moves_is_not_a_cap(self):
        s = play()
        for i, x in enumerate(s):
            x["fps"] = 50 + i % 40
        self.assertEqual(g.judge(s)["kind"], "free")

    def test_mixed_and_also(self):
        v = g.judge(play(45, gpu=98) + play(45, thread=98) + play(10, vram=98))
        self.assertEqual((v["kind"], v["also"]), ("mixed", ["vram"]))
        self.assertEqual(g.judge(play(gpu=98, vram=99))["also"], ["vram"], "a busy card with full memory: said, not blamed")

    def test_too_little_play_says_nothing(self):
        self.assertIsNone(g.judge(play(g.MIN_SAMPLES - 1)))
        self.assertIsNone(g.judge([]))

    def test_words_in_both_languages(self):
        import json
        for kw in (dict(gpu=98), dict(thread=97), dict(cpu=95), dict(vram=99), dict(ram=96), dict(hot=True), {}, dict(fps=60.0), dict(gpu=None)):
            for lang in ("pl", "en"):
                t = g.tell(g.judge(play(**kw)), lang)
                self.assertTrue(t["head"] and t["why"] and t["todo"])
                text = json.dumps(t, ensure_ascii=False)
                self.assertNotIn("—", text)
                if lang == "en":
                    self.assertFalse(set(text) & set("ąćęłńóśźż"), text)


class Saved(unittest.TestCase):
    def setUp(self):
        self._rm()
        self.addCleanup(self._rm)

    def _rm(self):
        for e in ("", ".bak"):
            if os.path.exists(g._path() + e):
                os.remove(g._path() + e)


class TestWatch(Saved):

    def test_start_play_end(self):
        w = g.GameWatch(sample=lambda fams: ("mygame", play(1, gpu=98)[0]), every=0.002)
        w.on_game_event("start", "mygame.exe")
        w.on_game_event("start", "mygame.x64.exe")
        end = time.time() + 5
        while w.now("mygame.exe") is None and time.time() < end:
            time.sleep(0.01)
        w.on_game_event("end", "mygame.x64.exe")
        self.assertEqual(g.last(), [], "the second process of the game is not the end of it")
        w.on_game_event("end", "mygame.exe")
        self.assertEqual([(r["game"], r["verdict"]["kind"]) for r in g.last()], [("mygame", "gpu")])
        time.sleep(0.1)
        self.assertFalse([t for t in threading.enumerate() if t.name == "game-verdict"], "nothing runs without a game")

    def test_kept_while_playing_once_per_session(self):
        w = g.GameWatch()
        s = {"game": "G", "start": 5.0, "samples": play(50, gpu=98)}
        w._keep(s)
        s["samples"] += play(200, thread=99)
        w._keep(s)
        self.assertEqual([r["verdict"]["kind"] for r in g.last()], ["cpu"])

    def test_short_session_leaves_nothing(self):
        g.GameWatch()._keep({"game": "G", "start": 5.0, "samples": play(5)})
        self.assertEqual(g.last(), [])


class TestSampler(unittest.TestCase):

    def test_other_window_in_front_is_not_play(self):
        with mock.patch("utils.win_active.foreground_pid", return_value=os.getpid()):
            s = g.Sampler()
            self.assertIsNone(s.look({"some game"}))
            self.assertIsNone(s.look({"some game"}))

    def test_busiest_thread_of_the_game(self):
        from core.game_detect import game_family
        import psutil
        me = game_family(psutil.Process().name())
        stop = threading.Event()

        def spin():
            while not stop.is_set():
                pass
        t = threading.Thread(target=spin)
        with mock.patch("utils.win_active.foreground_pid", return_value=os.getpid()):
            s = g.Sampler()
            s.look({me})
            t.start()
            s.look({me})
            time.sleep(0.6)
            fam, got = s.look({me})
            stop.set()
            t.join()
        self.assertEqual(fam, me)
        self.assertGreater(got["thread"], 20)
        self.assertLessEqual(got["thread"], 100)

    def test_thread_table_matches_psutil(self):
        import psutil
        from utils.process_table import read_threads
        name, th = read_threads(os.getpid())
        p = psutil.Process()
        self.assertEqual(name, p.name())
        self.assertTrue({x.id for x in p.threads()} & set(th))
        self.assertEqual(read_threads(999999999), ("", {}))


class TestHelpers(unittest.TestCase):

    def test_one_evening_of_red_dead_is_one_game(self):
        from core.game_detect import is_game, is_helper
        at = r"D:\SteamLibrary\steamapps\common\Red Dead Redemption 2" + "\\"
        self.assertTrue(is_game("rdr2.exe", exe_path=at + "RDR2.exe"))
        for n in ("crashpad_handler", "socialclubhelper", "PlayRDR2", "UnityCrashHandler64", "EasyAntiCheat_EOS"):
            self.assertTrue(is_helper(n) and is_helper(n + ".exe"), n)
            self.assertFalse(is_game(n + ".exe", exe_path=at + n + ".exe"), n)
        for n in ("RimWorld", "Stardew Valley", "cs2.exe", "eldenring.exe", "Crash Bandicoot", "helldivers2.exe", "Red Dead Redemption 2"):
            self.assertFalse(is_helper(n), n)

    def test_old_rows_are_left_out(self):
        from hck_stats_engine import game_sessions as gs

        class Con:
            def execute(self, *a):
                return self

            def fetchall(self):
                return [dict(id=i, timestamp=0, resolved_at=600, value=1, baseline=1, process_name=n, description="")
                        for i, n in enumerate(("playrdr2", "Red Dead Redemption 2", "crashpad_handler"))]
        with mock.patch.object(gs.db_manager, "get_connection", return_value=Con()):
            self.assertEqual([r["process_name"] for r in gs.sessions(0, 1)], ["Red Dead Redemption 2"])


class TestChat(Saved):

    def test_question_and_answer(self):
        from hck_gpt.intents.parser import intent_parser as p
        from hck_gpt.responses.builder import response_builder as rb
        for q in ("co hamowało moją grę", "co ograniczało grę", "co hamuje fps", "what limited my game",
                  "what was holding back my last game", "czemu procesor ogranicza mi grę"):
            self.assertEqual(p.parse(q).intent, "game_verdict", q)
        for q in ("co ogranicza mój komputer", "czy mam wąskie gardło", "w co najwięcej grałem"):
            self.assertNotEqual(p.parse(q).intent, "game_verdict", q)
        r = p.parse("co hamowało moją grę")
        self.assertIn("Jeszcze nie wiem", rb.build(r, "pl")[0])
        g._save({"game": "RimWorld", "start": 1.0, "end": time.time(), "verdict": g.judge(play(thread=99))})
        text = "\n".join(rb.build(r, "en"))
        self.assertIn("RimWorld", text)
        self.assertIn("{{act:game|last|", text)


if __name__ == "__main__":
    unittest.main()
