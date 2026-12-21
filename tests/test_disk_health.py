"""tests.test_disk_health (2026-12-07): drive health and temperature without
admin rights (core/disk_health.py), in DeepMonitor, the history and hck_GPT.

The Windows calls are replaced by fixed bytes and fixed drives: nothing real
is read, written or queried. live_sensors is restored after each test."""
import gc
import json
import os
import sqlite3
import struct
import tempfile
import time
import unittest

NOW = time.time()

NVME = {"num": 2, "name": "Samsung SSD 980 1TB", "media": "SSD", "bus": "NVMe",
        "health": "Healthy", "size_gb": 1000, "letters": ["C:", "E:"], "temp": 46.0,
        "temp_warn": 82.0, "temp_crit": 85.0, "crit_warn": 0, "spare_pct": 100, "spare_thr": 10,
        "used_pct": 7, "power_on_h": 9865, "unsafe": 103, "media_err": 0}
SATA = {"num": 1, "name": "Lexar 240GB SSD", "media": "SSD", "bus": "SATA",
        "health": "Healthy", "size_gb": 240, "letters": ["D:"], "temp": None,
        "temp_warn": None, "temp_crit": None}


def _with_verdict(d):
    from core.disk_health import verdict
    d = dict(d)
    d["level"], d["reasons"] = verdict(d)
    return d


class TestParsing(unittest.TestCase):

    def test_temperature_descriptor(self):
        from core.disk_health import parse_temperature
        raw = struct.pack("<IIhhH", 1, 72, 85, 82, 3) + b"\0" * 10
        for i, t in enumerate((37, 37, 46)):
            raw += struct.pack("<Hhhh", i, t, 0, 0) + b"\0" * 8
        self.assertEqual(parse_temperature(raw), (46.0, 82.0, 85.0))
        no_thr = struct.pack("<IIhhH", 1, 40, -32768, 70, 1) + b"\0" * 10 + struct.pack("<Hhhh", 0, 27, 0, 0) + b"\0" * 8
        self.assertEqual(parse_temperature(no_thr), (27.0, 70.0, None))
        self.assertIsNone(parse_temperature(b""))

    def test_nvme_health_log(self):
        from core.disk_health import parse_nvme_log
        log = bytearray(512)
        log[0] = 0
        log[1:3] = (273 + 41).to_bytes(2, "little")
        log[3], log[4], log[5] = 100, 10, 7
        log[128:144] = (9865).to_bytes(16, "little")
        log[144:160] = (103).to_bytes(16, "little")
        log[160:176] = (2).to_bytes(16, "little")
        h = parse_nvme_log(bytes(log))
        self.assertEqual((h["temp"], h["used_pct"], h["power_on_h"], h["unsafe"], h["media_err"]),
                         (41.0, 7, 9865, 103, 2))


class TestVerdict(unittest.TestCase):

    def test_levels(self):
        from core.disk_health import verdict
        self.assertEqual(verdict(NVME), ("ok", []))
        self.assertEqual(verdict(SATA), ("ok", []))                       # Windows says healthy
        self.assertEqual(verdict(dict(NVME, media_err=3))[0], "bad")
        self.assertEqual(verdict(dict(NVME, crit_warn=0x8))[1][0], "read_only")
        self.assertEqual(verdict(dict(NVME, spare_pct=5)), ("bad", ["spare"]))
        self.assertEqual(verdict(dict(NVME, used_pct=85)), ("warn", ["wear_high"]))
        self.assertEqual(verdict(dict(NVME, temp=83.0)), ("warn", ["hot"]))       # its own threshold 82
        self.assertEqual(verdict(dict(SATA, temp=72.0)), ("warn", ["hot"]))      # SSD default 70
        self.assertEqual(verdict(dict(SATA, health="Unhealthy"))[0], "bad")
        self.assertEqual(verdict({"num": 5}), ("unknown", []))

    def test_texts(self):
        from core.disk_health import detail_lines, reason_text, state_text
        lines = " | ".join(detail_lines(NVME, "pl"))
        for part in ("46 °C", "82 °C", "Zużycie 7%", "9865 h", "Nagłe wyłączenia: 103"):
            self.assertIn(part, lines)
        self.assertIn("kopię", reason_text("media_errors", dict(NVME, media_err=3), "pl"))
        self.assertEqual(state_text("warn", "en"), "caution")


class TestDrives(unittest.TestCase):

    def test_combined_without_touching_windows(self):
        import core.disk_health as dh
        import core.pc_insight as pi
        saved = (pi.disks, dh.temperature, dh.nvme_health, dh.letters, dh.reliability)
        pi.disks = lambda: [{"num": 2, "name": "Samsung SSD 980 1TB", "media": "SSD", "bus": "NVMe",
                             "health": "Healthy", "size_gb": 1000},
                            {"num": 1, "name": "Lexar", "media": "SSD", "bus": "SATA",
                             "health": "Warning", "size_gb": 240}]
        dh.temperature = lambda n: (46.0, 82.0, 85.0) if n == 2 else None
        dh.nvme_health = lambda n: {"used_pct": 7, "power_on_h": 9865, "unsafe": 103,
                                    "media_err": 0, "crit_warn": 0, "spare_pct": 100, "spare_thr": 10}
        dh.letters = lambda: {2: ["C:"], 1: ["D:"]}
        dh.reliability = lambda: {}
        try:
            ds = dh.drives()
        finally:
            pi.disks, dh.temperature, dh.nvme_health, dh.letters, dh.reliability = saved
        self.assertEqual([d["letters"] for d in ds], [["C:"], ["D:"]])   # sorted by letter
        self.assertEqual((ds[0]["temp"], ds[0]["used_pct"], ds[0]["level"]), (46.0, 7, "ok"))
        self.assertEqual((ds[1]["level"], ds[1]["reasons"]), ("warn", ["windows_warning"]))


class _Live(unittest.TestCase):

    def setUp(self):
        from hck_gpt.data import live_sensors as ls
        self.ls = ls
        self._live = dict(ls.LIVE)
        ls.update({"drives": [_with_verdict(NVME), _with_verdict(SATA)]})
        import core.time_travel as tt
        path = os.path.join(tempfile.mkdtemp(), "hck_stats.db")
        c = sqlite3.connect(path)
        c.execute("CREATE TABLE deepmonitor_snapshots (id INTEGER PRIMARY KEY, ts REAL, date_str TEXT, "
                  "gpu_temp REAL, disk_json TEXT)")
        for ts, t in ((NOW - 3 * 86400, 39.0), (NOW - 86400, 58.0), (NOW - 600, 44.0)):
            c.execute("INSERT INTO deepmonitor_snapshots (ts, date_str, gpu_temp, disk_json) VALUES (?,?,?,?)",
                      (ts, "", 50, json.dumps({"C:\\": {"pct": 60.0, "free_gb": 300.0, "temp": t}})))
        c.commit()
        c.close()
        self._orig = tt._db_path
        tt._db_path = lambda: path

    def tearDown(self):
        import core.time_travel as tt
        tt._db_path = self._orig
        self.ls.LIVE.clear()
        self.ls.LIVE.update(self._live)


class TestHistoryAndAnswer(_Live):

    def test_temperature_in_history(self):
        from core.time_travel import stats, series
        t = stats("7d")["disks"]["C:\\"]["temp"]
        self.assertEqual((t["min"], t["max"]), (39.0, 58.0))
        self.assertEqual(series(("disk", "C:\\", "temp"), "7d")["n"], 3)

    def test_chat_answer(self):
        from hck_gpt.intents.parser import ParseResult
        from hck_gpt.responses.builder import ResponseBuilder
        out = "\n".join(ResponseBuilder()._resp_disk_health(
            ParseResult(intent="disk_health", confidence=1.0, raw_text="czy mój dysk umiera"), "pl"))
        self.assertIn("Samsung SSD 980 1TB (C:, E:): dobry", out)
        self.assertIn("Nagłe wyłączenia: 103", out)
        self.assertIn("max z 7 dni 58 °C", out)
        self.assertIn("administrator", out)              # SATA without admin says why
        self.assertNotIn("CrystalDiskInfo", out)

    def test_ssd_health_answer_uses_the_real_data(self):
        import core.pc_insight as pi
        from hck_gpt.intents.parser import ParseResult
        from hck_gpt.responses.builder import ResponseBuilder
        saved = (pi.disks, pi.hardware_errors)
        pi.disks = lambda: []
        pi.hardware_errors = lambda: {"ok": True, "disk": 0, "ntfs": 0}
        try:
            out = "\n".join(ResponseBuilder()._resp_ssd_health(
                ParseResult(intent="ssd_health", confidence=1.0, raw_text="stan dysku"), "pl"))
        finally:
            pi.disks, pi.hardware_errors = saved
        self.assertIn("Zużycie 7%", out)
        self.assertIn("Błędy dysku w dzienniku (30 dni): 0", out)

    def test_routing(self):
        from hck_gpt.intents.semantic_rules import route_semantic
        for q in ("smart dysku", "ssd wear", "ile godzin pracuje mój dysk"):
            self.assertEqual(route_semantic(q), "disk_health", q)
        self.assertEqual(route_semantic("jaka jest temperatura dysku"), "part_temp")   # its degrees beside its own limit
        self.assertEqual(route_semantic("zużycie dysku 100%"), "disk_100")   # activity, not wear

    def test_routing_old(self):
        from hck_gpt.intents.semantic_rules import route_semantic
        for q in ("czy mój dysk umiera", "is my ssd dying", "czy dysk jest w dobrym stanie"):
            self.assertEqual(route_semantic(q), "disk_health", q)


class TestWindow(_Live):

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.root = tk.Tk()
            cls.root.withdraw()
        except tk.TclError:
            raise unittest.SkipTest("no display")

    @classmethod
    def tearDownClass(cls):
        cls.root.destroy()
        gc.collect()

    def test_rows_history_and_message(self):
        import ui.components.pro_info_table as pit
        orig = pit.PREFS_PATH
        pit.PREFS_PATH = os.path.join(tempfile.mkdtemp(), "user_prefs.json")
        self.addCleanup(setattr, pit, "PREFS_PATH", orig)
        t = pit.DeepMonitorTable(self.root)
        t._paused = True
        self.addCleanup(gc.collect)
        self.addCleanup(t.destroy)
        t._set_period("7d")
        for _ in range(100):
            self.root.update()
            if t._hist:
                break
            time.sleep(0.02)
        t._upd_drives()
        from core.disk_health import state_text
        lang = pit._lang()
        self.assertEqual(t._tree.item("dsk2", "values")[0], state_text("ok", lang))
        self.assertIn("green", t._tree.item("dsk2", "tags"))
        self.assertIn("9865 h", t._tree.item("dsk2", "text"))
        self.assertEqual(t._tree.item("dsk1", "values")[0], state_text("ok", lang))
        self.assertFalse(t._tree.exists("dsk1_temp"))                  # no sensor, no row
        now, lo, hi, avg, _tag = t._row_values("dsk2_temp")
        self.assertEqual((now, lo, hi), ("46.0 C", "39.0 C", "58.0 C"))
        self.assertEqual(t._graph_key("dsk2_temp"), ("disk", "C:\\", "temp"))
        t._open_graph("dsk2")
        self.assertIn("103", t._graph._msg)


if __name__ == "__main__":
    unittest.main()
