"""False sensors (core/sensor_sanity.py) and where they are kept out, 2026-11-21."""
import unittest

from core.sensor_sanity import SensorSanity, gpu_fan_state, plausible_temp, reason_text


class RulesTest(unittest.TestCase):
    def setUp(self):
        self.s = SensorSanity(stuck_s=600)

    def test_board_at_110_to_127_is_false(self):
        for v in (110, 118, 127, 128):
            self.assertEqual(self.s.check(f"t{v}", v, "temp"), "impossible")
        self.assertIsNone(self.s.check("t_ok", 45, "temp"))

    def test_jumps_between_0_and_125(self):
        for i, v in enumerate((40, 0, 125, 0)):
            r = self.s.check("aux", v, "temp", now=1000 + i)
        self.assertIn(r, ("jumps", "impossible"))
        s = SensorSanity()
        for i, v in enumerate((3, 102, 4)):
            r = s.check("aux", v, "temp", now=1000 + i)
        self.assertEqual(r, "jumps")

    def test_stuck_only_when_load_moves(self):
        for i in range(0, 700, 10):
            self.s.note_load(5 if i < 300 else 90, now=1000 + i)
            r = self.s.check("chip", 41.0, "temp", now=1000 + i)
        self.assertEqual(r, "stuck")
        quiet = SensorSanity(stuck_s=600)
        for i in range(0, 700, 10):
            quiet.note_load(5, now=1000 + i)
            r = quiet.check("chip", 41.0, "temp", now=1000 + i)
        self.assertIsNone(r, "an idle PC may keep a board temperature still")

    def test_flag_clears_when_reading_is_sane_again(self):
        self.s.check("x", 120, "temp")
        self.assertTrue(self.s.is_false("x"))
        for i in range(12):
            self.s.check("x", 40 + i % 2, "temp", now=2000 + i)
        self.assertFalse(self.s.is_false("x"))

    def test_rails(self):
        self.assertIsNone(self.s.check("mb_volt_12v", 12.1, "volt"))
        self.assertEqual(self.s.check("mb_volt_12v", 2.0, "volt"), "impossible")
        self.assertEqual(self.s.check("mb_volt_5v", 8.0, "volt"), "impossible")
        self.assertIsNone(self.s.check("mb_volt_33v", 3.34, "volt"))
        self.assertIsNone(self.s.check("mb_volt_vcore", 1.21, "volt"))
        self.assertEqual(self.s.check("mb_volt_vcore", 3.3, "volt"), "impossible")

    def test_fans(self):
        self.assertIsNone(self.s.check("fan1", 1200, "fan"))
        self.assertEqual(self.s.check("fan2", 65535, "fan"), "impossible")

    def test_missing_values_are_not_judged(self):
        self.assertIsNone(self.s.check("y", -1, "temp"))
        self.assertIsNone(self.s.check("y", None, "temp"))

    def test_gpu_zero_rpm(self):
        self.assertEqual(gpu_fan_state(0, 5, 42), "zero_rpm")
        self.assertEqual(gpu_fan_state(0, 95, 80), "stopped_hot")
        self.assertIsNone(gpu_fan_state(35, 60, 66))
        self.assertIsNone(gpu_fan_state(-1, 5, 42))

    def test_texts_both_languages(self):
        for r in ("impossible", "jumps", "stuck", "zero_rpm", "stopped_hot"):
            self.assertTrue(reason_text(r, "pl"))
            self.assertTrue(reason_text(r, "en"))

    def test_plausible(self):
        self.assertTrue(plausible_temp(65))
        self.assertFalse(plausible_temp(115))
        self.assertFalse(plausible_temp(-1))


class CollectorTest(unittest.TestCase):
    def test_flagged_reading_written_as_missing(self):
        from core.live_collector import LiveCollector
        from core.sensor_sanity import sanity
        sanity.reset()
        patch = {"cpu_load": 20.0, "cpu_temp": 55.0, "cpu_temp_src": "sensor",
                 "mb_temp_sys": 118.0, "mb_temp_vrm": 48.0, "mb_volt_12v": 12.1,
                 "mb_volt_5v": 1.2, "mb_volt_33v": 3.3, "mb_volt_vcore": 1.1, "mb_volt_gpu": -1.0,
                 "mb_temps": [{"name": "Temperature #3", "c": 125.0}, {"name": "CPU", "c": 50.0}]}
        LiveCollector._sanity(patch, {})
        self.assertEqual(patch["mb_temp_sys"], -1.0)
        self.assertEqual(patch["mb_volt_5v"], -1.0)
        self.assertEqual(patch["mb_temp_vrm"], 48.0)
        self.assertEqual(patch["cpu_temp"], 55.0)
        self.assertEqual(patch["mb_raw"]["mb_temp_sys"], 118.0)
        self.assertEqual(patch["mb_temps"][0]["flag"], "impossible")
        self.assertIsNone(patch["mb_temps"][1]["flag"])
        self.assertIn("mb_temp_sys", patch["sensor_flags"])
        sanity.reset()

    def test_cpu_temp_impossible_is_dropped(self):
        from core.live_collector import LiveCollector
        from core.sensor_sanity import sanity
        sanity.reset()
        patch = {"cpu_load": 10.0, "cpu_temp": 127.0, "cpu_temp_src": "sensor"}
        LiveCollector._sanity(patch, {})
        self.assertEqual(patch["cpu_temp"], -1.0)
        self.assertEqual(patch["cpu_temp_src"], "flagged")
        sanity.reset()

    def test_board_temperatures_collected_from_lhm_tree(self):
        from core.live_collector import _walk_sensor_tree
        tree = {"Text": "Sensor", "Children": [
            {"Text": "Temperature #3", "Value": "127,0 °C", "Type": "Temperature",
             "SensorId": "/lpc/nct6798d/0/temperature/2"},
            {"Text": "System", "Value": "34,0 °C", "Type": "Temperature",
             "SensorId": "/lpc/nct6798d/0/temperature/0"},
            {"Text": "CPU Package", "Value": "52,0 °C", "Type": "Temperature",
             "SensorId": "/intelcpu/0/temperature/6"}]}
        acc = {}
        _walk_sensor_tree(tree, acc)
        names = [t["name"] for t in acc.get("mb_temps", [])]
        self.assertEqual(names, ["Temperature #3", "System"])
        self.assertEqual(acc["temp_sys"], 34.0)
        self.assertEqual(acc["cpu_temp"], 52.0)

    def test_baseline_never_learns_110(self):
        from core import thermal_baseline as tb
        self.assertLess(tb.TEMP_MAX, 110.0)


class ChatTest(unittest.TestCase):
    def test_routing(self):
        from hck_gpt.intents.semantic_rules import route_semantic
        for q in ("która temperatura procesora jest prawdziwa",
                  "płyta pokazuje 118 stopni",
                  "which CPU temperature is the real one",
                  "motherboard sensor shows 127 C",
                  "tctl czy tdie"):
            self.assertEqual(route_semantic(q), "sensor_truth", q)
        self.assertNotEqual(route_semantic("jaka temperatura procesora"), "sensor_truth")

    def test_answer_names_flagged_sensor(self):
        from hck_gpt.data import live_sensors as ls
        from hck_gpt.responses.builder import ResponseBuilder
        old = ls.snapshot()
        try:
            ls.update({"cpu_temp": 61.0, "cpu_temp_src": "sensor", "mb_source": "lhm",
                       "mb_temps": [{"name": "Temperature #3", "c": 125.0, "flag": "impossible"}],
                       "sensor_flags": {"mbt:Temperature #3": "impossible"}})
            b = ResponseBuilder()
            for lang, word in (("pl", "fałszywy"), ("en", "false")):
                text = "\n".join(b._resp_sensor_truth(None, lang))
                self.assertIn("Temperature #3 (125)", text)
                self.assertIn(word, text)
                self.assertIn("61", text)
                self.assertIn("[-> DeepMonitor]", text)
        finally:
            ls.update(old)


if __name__ == "__main__":
    unittest.main()
