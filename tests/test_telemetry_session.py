"""tests.test_telemetry_session
Telemetry sends hardware only, at most once a day (2.0.0, 2026-12-09).

1.8.7-1.9.x sent a start report, an hourly heartbeat and an end report with
the session length. 2.0.0 sends one hardware report shortly after start, at
most once a day, with a hashed install id. These tests run the real client
against a local HTTP server and read what actually arrives. Nothing leaves
the machine, and the real settings/network.json is never touched.
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock


class _Sink(BaseHTTPRequestHandler):
    received = []

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        _Sink.received.append(json.loads(self.rfile.read(n)))
        self.send_response(204)
        self.end_headers()

    def log_message(self, *a):            # keep the test output clean
        pass


class _FakeDetector:
    def ensure_data(self):
        pass

    def get_data(self):
        return {"cpu": {"name": "AMD Ryzen 5 5600X", "cores_physical": 6},
                "gpu": {"name": "Test GPU"},
                "ram": {"total_gb": 8, "speed_mhz": 2133},
                "motherboard": {"manufacturer": "Board", "product": "X"},
                "storage": {"drives": [{"model": "Disk", "size_gb": 500,
                                        "media_type": "SSD"}]}}


DOCUMENTED = {"schema", "install_id", "app_version", "os", "country", "cpu",
              "cpu_cores", "gpu", "ram_gb", "ram_mhz", "disks", "motherboard",
              "screens"}


class TestTelemetryHardwareOnly(unittest.TestCase):

    def setUp(self):
        import core.network as network
        import core.telemetry as telemetry
        self.net, self.tel = network, telemetry

        self.server = HTTPServer(("127.0.0.1", 0), _Sink)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        _Sink.received = []

        self.tmp = tempfile.mkdtemp(prefix="pcw_test_net_")
        self.cfg = os.path.join(self.tmp, "network.json")
        with open(self.cfg, "w", encoding="utf-8") as f:
            json.dump({"network_allowed": True, "telemetry_enabled": True,
                       "install_id": "test-install"}, f)
        self.patches = [
            mock.patch.object(network, "_path", lambda: self.cfg),
            mock.patch.object(telemetry, "ENDPOINT",
                              f"http://127.0.0.1:{self.server.server_port}"),
            mock.patch("core.hardware_detector.get_hardware_detector",
                       lambda: _FakeDetector()),
            mock.patch.object(telemetry, "_reporter",
                              {"thread": None, "stop": threading.Event()}),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        self.tel._reporter["stop"].set()
        for p in reversed(self.patches):
            p.stop()
        self.server.shutdown()
        self.server.server_close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _wait_for(self, n, timeout=5.0):
        end = time.time() + timeout
        while time.time() < end and len(_Sink.received) < n:
            time.sleep(0.02)
        return list(_Sink.received)

    def test_one_report_after_start_and_nothing_more(self):
        self.tel.start_reporting("9.9.9", first_delay_s=0.05)
        got = self._wait_for(1)
        self.assertEqual(len(got), 1)
        time.sleep(0.5)                      # no heartbeat follows
        self.assertEqual(len(_Sink.received), 1)
        self.assertEqual(got[0]["cpu"], "AMD Ryzen 5 5600X")
        self.assertEqual(got[0]["app_version"], "9.9.9")

    def test_second_start_the_same_day_sends_nothing(self):
        self.assertTrue(self.tel.report_if_due("9.9.9", timeout=2.0))
        self.assertFalse(self.tel.report_if_due("9.9.9", timeout=2.0))
        self.assertEqual(len(self._wait_for(1)), 1)

    def test_a_day_later_it_reports_again(self):
        self.assertTrue(self.tel.report_if_due("9.9.9", timeout=2.0))
        with mock.patch.object(self.net, "last_report_at",
                               lambda: time.time() - self.tel.MIN_GAP_S - 1):
            self.assertTrue(self.tel.report_if_due("9.9.9", timeout=2.0))
        self.assertEqual(len(self._wait_for(2)), 2)

    def test_the_raw_install_id_never_leaves(self):
        self.tel.report_if_due("9.9.9", timeout=2.0)
        sent = self._wait_for(1)[0]
        self.assertNotIn("test-install", json.dumps(sent))
        expected = hashlib.sha256(b"pcworkman-telemetry-v2:test-install").hexdigest()[:32]
        self.assertEqual(sent["install_id"], expected)

    def test_payload_has_only_the_documented_fields(self):
        self.assertEqual(set(self.tel.build_payload("9.9.9")), DOCUMENTED)

    def test_no_usage_or_session_fields(self):
        p = self.tel.build_payload("9.9.9")
        for k in ("ts", "kind", "session_id", "session_min", "uptime",
                  "cpu_percent", "ram_percent", "temp", "processes"):
            self.assertNotIn(k, p)

    def test_nothing_is_sent_when_telemetry_is_off(self):
        self.net.set_network(False)
        self.assertFalse(self.tel.report_if_due("9.9.9", timeout=1.0))
        self.tel.start_reporting("9.9.9", first_delay_s=0.05)
        time.sleep(0.4)
        self.assertEqual(_Sink.received, [])

    def test_first_report_waits_for_the_welcome_window(self):
        with mock.patch.object(self.tel, "_free", threading.Event()):
            self.tel.hold_for_welcome()
            self.tel.start_reporting("9.9.9", first_delay_s=0.05)
            time.sleep(0.5)
            self.assertEqual(_Sink.received, [])          # the window is still open
            self.tel.welcome_closed()
            self.assertEqual(len(self._wait_for(1)), 1)

    def test_switch_off_in_the_welcome_window_sends_nothing(self):
        with mock.patch.object(self.tel, "_free", threading.Event()):
            self.tel.hold_for_welcome()
            self.tel.start_reporting("9.9.9", first_delay_s=0.05)
            time.sleep(0.2)
            self.net.set_network(True, telemetry=False)   # the click in the window
            self.tel.welcome_closed()
            time.sleep(0.6)
            self.assertEqual(_Sink.received, [])

    def test_unreachable_server_never_blocks_long(self):
        with mock.patch.object(self.tel, "ENDPOINT", "http://127.0.0.1:9"):
            t0 = time.time()
            ok = self.tel.report_if_due("9.9.9", timeout=1.0)
        self.assertFalse(ok)
        self.assertLess(time.time() - t0, 3)
        self.assertEqual(self.net.last_report_at(), 0.0,
                         "a failed send must not count as today's report")

    def test_screens_are_sizes_only(self):
        """Real call on this machine: at least one monitor, primary first,
        and nothing but the five documented keys (no names, no serials)."""
        screens = self.tel._screens()
        self.assertGreaterEqual(len(screens), 1)
        self.assertLessEqual(len(screens), self.tel.MAX_SCREENS)
        self.assertTrue(screens[0]["primary"])
        for s in screens:
            self.assertEqual(set(s), {"w", "h", "hz", "scale", "primary"})
            self.assertGreater(s["w"], 0)
            self.assertGreater(s["h"], 0)
            self.assertGreaterEqual(s["scale"], 100)

    def test_screens_failure_sends_an_empty_list(self):
        import ctypes
        with mock.patch.object(ctypes, "WinDLL", side_effect=OSError("no user32")):
            self.assertEqual(self.tel._screens(), [])


class TestWorkerMatchesTheClient(unittest.TestCase):

    def _worker(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "cloudflare", "telemetry-worker.js"),
                  encoding="utf-8") as f:
            return f.read()

    def test_worker_allow_list_is_exactly_the_documented_fields(self):
        worker = self._worker()
        block = worker[worker.index("const ALLOWED"):worker.index("];")]
        allowed = set(json.loads("[" + block.split("[", 1)[1].rstrip().rstrip(",") + "]"))
        self.assertEqual(allowed, DOCUMENTED)

    def test_worker_drops_session_fields_from_old_versions(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        tmp = tempfile.mkdtemp(prefix="pcw_worker_")
        try:
            with open(os.path.join(tmp, "w.mjs"), "w", encoding="utf-8") as f:
                f.write(self._worker())
            with open(os.path.join(tmp, "t.mjs"), "w", encoding="utf-8") as f:
                f.write(
                    "import w from './w.mjs';\n"
                    "const s=[];const env={TELEMETRY:{put:async(k,v)=>s.push(JSON.parse(v))}};\n"
                    "const b={install_id:'a',app_version:'1.9.8',kind:'heartbeat',"
                    "session_id:'x',session_min:90,ts:1,username:'u',cpu:'c'};\n"
                    "await w.fetch(new Request('https://x',{method:'POST',"
                    "body:JSON.stringify(b)}),env);\n"
                    "console.log(JSON.stringify(s[0]));\n")
            out = subprocess.run([node, os.path.join(tmp, "t.mjs")],
                                 capture_output=True, text=True, timeout=30)
            stored = json.loads(out.stdout.strip())
            self.assertEqual(set(stored),
                             {"install_id", "app_version", "cpu", "received"})
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class TestStartupUsesTheDailyReport(unittest.TestCase):

    def test_startup_calls_start_reporting(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "startup.py"), encoding="utf-8") as f:
            src = f.read()
        self.assertIn("start_reporting", src)
        self.assertNotIn("_telemetry_once", src)

    def test_startup_and_welcome_window_use_the_gate(self):
        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        with open(os.path.join(root, "startup.py"), encoding="utf-8") as f:
            self.assertIn("hold_for_welcome()", f.read())
        with open(os.path.join(root, "ui", "components", "welcome_window.py"), encoding="utf-8") as f:
            self.assertIn("welcome_closed()", f.read())


if __name__ == "__main__":
    unittest.main()
