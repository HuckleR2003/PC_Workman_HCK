"""tests.test_fan_control
Driving one case fan (2026-12-19): every way back to the board, on a board made
of Python. Nothing here talks to real hardware."""
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest import mock
from urllib.parse import parse_qs, urlparse

from core import fan_control as fc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CASE = "/lpc/nct6798d/0/control/2"


class Board:
    """A tree like LibreHardwareMonitor's, and what was written to it."""

    def __init__(self):
        self.pct = {CASE: 55.0, "/lpc/nct6798d/0/control/1": 60.0, "/gpu-nvidia/0/control/1": 30.0}
        self.rpm = {"/lpc/nct6798d/0/fan/2": 900.0, "/lpc/nct6798d/0/fan/1": 1200.0, "/gpu-nvidia/0/fan/1": 1400.0}
        self.cpu, self.gpu, self.log, self.ok, self.up, self.port = 45.0, 40.0, [], True, True, 1
        self.deaf = False

    def tree(self):
        if not self.up:
            return None
        names = {"1": "CPU Fan", "2": "System Fan #1"}
        kids = [{"Text": names[k[-1]] if "lpc" in k else "GPU Fan", "SensorId": k, "Type": "Control", "Value": f"{v:.0f} %"} for k, v in self.pct.items()]
        kids += [{"Text": names[k[-1]] if "lpc" in k else "GPU Fan", "SensorId": k, "Type": "Fan", "Value": f"{v:.0f} RPM"} for k, v in self.rpm.items()]
        if self.cpu is not None:
            kids.append({"Text": "CPU Package", "SensorId": "/intelcpu/0/temperature/1", "Type": "Temperature", "Value": f"{self.cpu:.1f} °C"})
        if self.gpu is not None:
            kids.append({"Text": "GPU Core", "SensorId": "/gpu-nvidia/0/temperature/0", "Type": "Temperature", "Value": f"{self.gpu:.1f} °C"})
        return {"Text": "Sensor", "Children": kids}

    def set(self, cid, p):
        self.log.append((cid, p))
        if self.ok and not self.deaf:
            self.pct[cid] = float(p)
        return self.ok

    def give_back(self, cid):
        self.log.append((cid, None))
        return self.ok


class Watch:
    def __init__(self):
        self.up, self.ready = False, True

    def start(self, token):
        self.up = self.ready
        return self.ready

    def alive(self):
        return self.up

    def stop(self):
        self.up = False


class _Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.object(fc, "_path", lambda n: os.path.join(self.dir, n))
        p.start()
        self.addCleanup(p.stop)
        self.b, self.w, self.t = Board(), Watch(), [1000.0]
        self.tr = fc.Trial(self.b, self.w, clock=lambda: self.t[0], names=lambda: ["explorer.exe"], permit=lambda: True)
        self.tr.threaded = False

    def go(self, **kw):
        ctl = next(c for c in fc.controls(self.b.tree()) if c["id"] == CASE)
        return self.tr.start(ctl, **kw)

    def ticks(self, n=1, step=2.0):
        r = ""
        for _ in range(n):
            self.t[0] += step
            r = self.tr.tick()
        return r

    def back(self, why):
        self.assertFalse(self.tr.on)
        self.assertEqual(self.tr.ended, why)
        self.assertEqual(self.b.log[-1], (CASE, None))
        self.assertFalse(os.path.exists(fc.lease_path()))
        self.assertFalse(self.w.up)


class TestChoice(_Base):
    def test_only_a_case_fan_that_turns(self):
        got = {c["id"]: c["why"] for c in fc.controls(self.b.tree())}
        self.assertEqual(got, {CASE: "", "/lpc/nct6798d/0/control/1": "cpu", "/gpu-nvidia/0/control/1": "gpu"})
        self.b.rpm["/lpc/nct6798d/0/fan/2"] = 0
        self.assertEqual([c["why"] for c in fc.controls(self.b.tree()) if c["id"] == CASE], ["still"])

    def test_refusals_write_nothing(self):
        self.tr.permit = lambda: False
        self.assertEqual(self.go(), "off")
        self.tr.permit = lambda: True
        self.tr.names = lambda: ["FanControl.exe"]
        self.assertEqual(self.go(), "rival")
        self.tr.names = lambda: []
        self.b.cpu = None
        self.assertEqual(self.go(), "temp")
        self.b.cpu = 75.0
        self.assertEqual(self.go(), "hot")
        self.b.cpu, self.w.ready = 45.0, False
        self.assertEqual(self.go(), "guard")
        self.assertEqual(self.tr.start({"id": "/lpc/nct6798d/0/control/1"}), "header")
        self.assertEqual(self.b.log, [])
        self.assertFalse(os.path.exists(fc.lease_path()))

    def test_off_in_a_fresh_installation(self):
        with mock.patch("utils.prefs_io.load_json", return_value={}):
            self.assertFalse(fc.allowed())


class TestRun(_Base):
    def test_floor_and_slow_way_down(self):
        self.assertEqual(self.go(percent=5), "")
        self.assertEqual(self.b.log[0], (CASE, 100))          # a push first
        self.ticks(12)
        sent = [p for _, p in self.b.log if p is not None]
        self.assertEqual(min(sent), fc.FLOOR)
        self.assertTrue(all(a - b <= fc.STEP_DOWN for a, b in zip(sent, sent[1:])))
        self.tr.percent(90)
        self.ticks()
        self.assertEqual(self.b.log[-1], (CASE, 90))          # up at once
        self.assertTrue(self.tr.stop())
        self.back("user")

    def test_the_last_gate(self):
        io = fc.Lhm(1)
        with mock.patch.object(io, "_send", return_value=True) as s:
            self.assertFalse(io.set(CASE, fc.FLOOR - 1))
            self.assertFalse(io.set(CASE, 101))
            s.assert_not_called()

    def test_ways_back(self):
        def hot(): self.b.cpu = 81.0
        def card(): self.b.gpu = 84.0
        def dead(): self.w.up = False
        def refuse(): self.b.deaf = True
        def stands(): self.b.rpm["/lpc/nct6798d/0/fan/2"] = 0.0
        def blind(): self.b.cpu = None
        for change, n, why in ((hot, 1, "hot"), (card, 1, "hot"), (dead, 1, "guard"), (stands, 3, "still"), (blind, 2, "reading"), (refuse, 14, "write")):
            with self.subTest(why=change.__name__):
                self.setUp()
                self.assertEqual(self.go(percent=60), "")
                self.ticks(2)
                change()
                self.ticks(n)
                self.back(why)

    def test_it_runs_on_sleep_and_one_lost_answer(self):
        self.go()
        self.b.up = False
        self.assertEqual(self.ticks(), "")                    # one lost answer is not an emergency
        self.b.up = True
        with mock.patch.object(fc, "KEEP", 50):
            self.assertEqual(self.ticks(200, step=10.0), "")   # over half an hour
        self.assertTrue(self.tr.on)
        self.assertEqual(self.tr.state()["ran"], 2002)
        self.assertEqual(len(self.tr.track), 50)               # what is kept does not grow
        self.assertEqual(self.tr.before[1:], (55.0, 900, 45.0))
        self.assertEqual(self.tr.change()["seconds"], 2002)
        self.ticks(1, step=60)
        self.back("slept")

    def test_the_lock_is_a_fifth_stricter(self):
        self.assertEqual((fc.FLOOR, fc.WARM_C), (48, 64.0))    # 40 % more 20 %, 80 degrees less 20 %
        self.assertEqual([fc.floor_at(t) for t in (30, 64, 72, 80, 95)], [48, 48, 74, 100, 100])
        self.go(percent=48)
        self.ticks(12)
        self.assertEqual(self.tr.sent, 48)
        self.b.gpu = 72.0
        self.ticks()
        self.assertEqual(self.tr.sent, 74)                     # warm: faster than asked
        self.assertEqual(self.tr.want, 48)

    def test_curve_holds_still_for_small_falls(self):
        self.assertEqual(self.go(curve=[(0, 10), (40, 50), (60, 90), (100, 100)]), "")
        self.ticks(12)
        self.assertEqual(self.tr.sent, 60)                     # 45 degrees
        self.b.cpu = 43.0
        self.ticks(2)
        self.assertEqual(self.tr.sent, 60)
        self.b.cpu = 55.0
        self.ticks()
        self.assertEqual(self.tr.sent, 80)

    def test_a_board_that_does_not_confirm(self):
        self.go()
        self.b.ok = False
        with mock.patch.object(fc.time, "sleep"):
            self.assertFalse(self.tr.stop())
        self.assertTrue(os.path.exists(fc.lease_path()))       # the guard and the next start go on
        self.assertTrue(self.w.up)
        self.b.ok = True
        self.assertTrue(fc.recover(self.b))
        self.assertFalse(os.path.exists(fc.lease_path()))


class TestGuard(unittest.TestCase):
    def test_steps(self):
        lease = {"id": "x", "token": "a", "beat": 100.0}
        self.assertEqual(fc.guard_step(lease, "a", 101, lambda l: True), "")
        self.assertEqual(fc.guard_step(lease, "b", 101, lambda l: True), "done")
        self.assertEqual(fc.guard_step({}, "a", 101, lambda l: True), "done")
        self.assertEqual(fc.guard_step(lease, "a", 101, lambda l: False), "take")
        self.assertEqual(fc.guard_step(lease, "a", 120, lambda l: True), "take")
        lease["beat"] = 99999.0                                # any length, as long as it beats
        self.assertEqual(fc.guard_step(lease, "a", 99999, lambda l: True), "")

    def test_killed_program_and_a_real_guard(self):
        """The real second process, a web server in place of LibreHardwareMonitor,
        and PC Workman's part ended the hard way."""
        board, got, back = Board(), [], threading.Event()

        class H(http.server.BaseHTTPRequestHandler):
            def _answer(self, data):
                raw = json.dumps(data).encode()
                self.send_response(200)
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                self._answer(board.tree())

            def do_POST(self):
                q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
                got.append((q["id"], q["value"]))
                if q["value"] == "null":
                    back.set()
                else:
                    board.set(q["id"], float(q["value"]))
                self._answer({"result": "ok"})

            def log_message(self, *a):
                pass

        srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)
        home = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, home, True)
        code = ("import time\nfrom core import fan_control as fc\n"
                f"t = fc.Trial(fc.Lhm({srv.server_address[1]}), names=lambda: [], permit=lambda: True)\n"
                "t.threaded = True\n"
                f"print('start', repr(t.start({{'id': {CASE!r}}}, 60)), flush=True)\ntime.sleep(60)\n")
        p = subprocess.Popen([sys.executable, "-c", code], cwd=ROOT, env=dict(os.environ, PCW_APP_DIR=home, PYTHONPATH=ROOT),
                             stdout=subprocess.PIPE, text=True)
        try:
            self.assertEqual(p.stdout.readline().strip(), "start ''")
            time.sleep(0.5)
            self.assertIn((CASE, "100"), got)
            self.assertFalse(back.is_set())
        finally:
            p.kill()
            p.wait()
            p.stdout.close()
        self.assertTrue(back.wait(15), "the guard did not give the fan back")
        self.assertEqual(got[-1], (CASE, "null"))
        end = time.time() + 5
        while os.path.exists(os.path.join(home, "data", "cache", "fan_lease.json")) and time.time() < end:
            time.sleep(0.1)
        self.assertFalse(os.path.exists(os.path.join(home, "data", "cache", "fan_lease.json")))


class TestWhatCameOfIt(_Base):
    """The live chart and the sentence at the end show measurements only."""

    def test_the_track_starts_before_the_first_write(self):
        self.assertIsNone(self.tr.change())
        self.go(percent=70)
        self.assertEqual(self.tr.track[0][1:], (55.0, 900, 45.0))
        self.b.rpm["/lpc/nct6798d/0/fan/2"] = 1480.0
        self.b.cpu = 41.0
        self.assertIsNone(self.tr.change())                     # two looks are not a result
        self.ticks(12)
        c = self.tr.change()
        self.assertEqual((c["rpm"], c["cpu"], c["percent"][0]), ((900, 1480), (45.0, 41.0), 55.0))
        self.tr.stop()
        self.assertEqual(self.tr.change(), c)                   # still there once the fan is back
        self.go()
        self.assertEqual(len(self.tr.track), 1)

    def test_the_page_draws_it(self):
        import tkinter as tk
        from ui.components import fan_live_chart as flc, fan_trial_card as card
        self.go()
        self.ticks(9)
        names = [(n, k, lo <= min(s[k] for s in self.tr.track) and max(s[k] for s in self.tr.track) <= hi)
                 for n, _u, _c, k, lo, hi, _m in flc.lanes(self.tr.track)]
        self.assertEqual([k for _n, k, _ in names], [1, 2, 3])
        self.assertTrue(all(inside for *_, inside in names))
        self.assertIn("900 rpm", card.change_text(self.tr.change(), "en"))
        self.assertEqual(card.change_text(None, "pl"), "")
        root = tk.Tk()
        try:
            root.geometry("700x300+0+0")
            c = flc.FanLiveChart(root, self.tr)
            c.pack(fill="both", expand=True)
            root.update()
            c.draw()
            said = [c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"]
            self.assertIn("45 °C", said)
        finally:
            root.destroy()

    def test_nothing_is_switched_on_by_one_click(self):
        from unittest.mock import MagicMock
        from ui.components.fan_trial_card import TrialCard
        me = MagicMock(asking=False)
        with mock.patch.object(fc, "allow") as allow:
            TrialCard._agree(me, True)
            self.assertTrue(me.asking)
            allow.assert_not_called()
            TrialCard._allow(me)
            allow.assert_called_once_with(True)


class TestWords(unittest.TestCase):
    def test_every_reason_is_explained(self):
        for code, (pl, en) in fc.WHY.items():
            self.assertTrue(pl and en, code)
        self.assertEqual(fc.why_text("hot", "en"), fc.WHY["hot"][1])


if __name__ == "__main__":
    unittest.main()
