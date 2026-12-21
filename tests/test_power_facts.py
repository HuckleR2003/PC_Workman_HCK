"""2.0.0 (2026-12-08): what woke the PC, battery wear, and the 211-question
pool those two came from (tests/hck_gpt_pool_2026_12_08.json, our own
phrasings; the frozen blind bank is not used here).

Nothing runs powercfg or PowerShell here: the runner is replaced."""
import json
import os
import unittest
from unittest import mock

from core import power_facts as pf

_HERE = os.path.dirname(os.path.abspath(__file__))

_XML_LAPTOP = """<?xml version="1.0" encoding="utf-8"?>
<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <SystemInformation><PlatformRole>Mobile</PlatformRole></SystemInformation>
  <Batteries>
    <Battery>
      <Id>5B10W13930</Id><Manufacturer>LGC</Manufacturer>
      <DesignCapacity>57000</DesignCapacity><FullChargeCapacity>41040</FullChargeCapacity>
      <CycleCount>412</CycleCount>
    </Battery>
  </Batteries>
</BatteryReport>"""

_XML_DESKTOP = """<?xml version="1.0" encoding="utf-8"?>
<BatteryReport xmlns="http://schemas.microsoft.com/battery/2012">
  <SystemInformation><PlatformRole>Desktop</PlatformRole></SystemInformation>
  <Batteries>
  </Batteries>
</BatteryReport>"""


class Battery(unittest.TestCase):
    def test_laptop_wear(self):
        rep = pf.parse_battery_xml(_XML_LAPTOP)
        self.assertTrue(rep["present"])
        b = rep["batteries"][0]
        self.assertEqual(b["health_pct"], 72)
        self.assertEqual(b["cycles"], 412)
        self.assertEqual(pf.health_verdict(72), "worn")
        self.assertEqual(pf.health_verdict(85), "good")
        self.assertEqual(pf.health_verdict(50), "replace")

    def test_desktop_has_no_battery(self):
        rep = pf.parse_battery_xml(_XML_DESKTOP)
        self.assertFalse(rep["present"])
        self.assertEqual(rep["platform"], "Desktop")

    def test_garbage_never_raises(self):
        self.assertFalse(pf.parse_battery_xml("<<not xml")["present"])

    def test_report_file_is_deleted(self):
        seen = {}

        def runner(args):
            path = args[-1]
            seen["path"] = path
            with open(path, "w", encoding="utf-8") as f:
                f.write(_XML_LAPTOP)
            return True, ""
        rep = pf.battery_report(runner=runner)
        self.assertEqual(rep["batteries"][0]["health_pct"], 72)
        self.assertFalse(os.path.exists(seen["path"]), "the report holds the computer name")


class Wakes(unittest.TestCase):
    def test_history_is_parsed_and_classified(self):
        rows = [
            {"sleep": "2026-12-07T01:00:00Z", "wake": "2026-12-07T03:10:00Z",
             "source": "Unknown", "text": "", "timer": ""},
            {"sleep": "2026-12-06T21:00:00Z", "wake": "2026-12-06T22:00:00Z",
             "source": "Device -USB Composite Device", "text": "", "timer": ""},
            {"sleep": "2026-12-06T10:00:00Z", "wake": "2026-12-06T11:00:00Z",
             "source": "Wake Timer", "text": "", "timer": "\\Microsoft\\Windows\\UpdateOrchestrator\\Reboot"},
        ]
        out = pf.wake_history(runner=lambda a: (True, json.dumps(rows)))
        self.assertEqual([r["kind"] for r in out], ["unknown", "device", "timer"])
        self.assertTrue(out[0]["wake"])

    def test_single_object_and_empty(self):
        one = {"sleep": "", "wake": "", "source": "Power Button", "text": "", "timer": ""}
        self.assertEqual(pf.wake_history(runner=lambda a: (True, json.dumps(one)))[0]["kind"], "button")
        self.assertEqual(pf.wake_history(runner=lambda a: (False, "")), [])

    def test_armed_devices(self):
        out = "Realtek PCIe GbE Family Controller\nHID-compliant mouse\n\n"
        self.assertEqual(pf.wake_armed_devices(runner=lambda a: (True, out)),
                         ["Realtek PCIe GbE Family Controller", "HID-compliant mouse"])
        self.assertEqual(pf.wake_armed_devices(runner=lambda a: (True, "NONE\n")), [])


class Answers(unittest.TestCase):
    def _reply(self, q):
        from hck_gpt.chat_handler import ChatHandler
        return "\n".join(ChatHandler().process_message(q))

    def test_wake_answer_names_the_source(self):
        rows = [{"sleep": "07.12 01:00", "wake": "07.12 03:10", "wake_hour": 3,
                 "source": "Wake Timer", "timer": "UpdateOrchestrator", "kind": "timer"}]
        with mock.patch.object(pf, "wake_history", lambda n=10: rows), \
                mock.patch.object(pf, "wake_armed_devices", lambda: ["HID-compliant mouse"]):
            out = self._reply("why did my pc wake up at night")
        self.assertIn("UpdateOrchestrator", out)
        self.assertIn("wake timers", out)
        self.assertIn("HID-compliant mouse", out)

    def test_battery_answer_on_a_laptop(self):
        rep = pf.parse_battery_xml(_XML_LAPTOP)
        with mock.patch.object(pf, "battery_report", lambda: rep):
            out = self._reply("jaka kondycja baterii")
        self.assertIn("72%", out)
        self.assertIn("412", out)


class Pool20261208(unittest.TestCase):
    """Every phrasing of the 2026-12-08 pool reaches one of its intents."""

    @unittest.skipUnless(os.path.exists(os.path.join(_HERE, "hck_gpt_pool_2026_12_08.json")), "the pool is not in this checkout")
    def test_pool(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        with open(os.path.join(_HERE, "hck_gpt_pool_2026_12_08.json"), encoding="utf-8") as f:
            pool = json.load(f)
        self.assertGreaterEqual(len(pool), 200)
        miss = [(it["q"], p.parse(it["q"]).intent) for it in pool
                if p.parse(it["q"]).intent not in it["expect"]]
        self.assertEqual(miss, [])

    def test_windows_and_driver_updates_stay_theirs(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        self.assertEqual(p.parse("how to stop windows updates").intent, "windows_update_off")
        self.assertNotEqual(p.parse("check for driver updates").intent, "version_check")
        self.assertNotEqual(p.parse("czy jest aktualizacja sterownika nvidia").intent, "version_check")

    def test_neighbours_stay_out(self):
        """A service or app turning itself back on is not a wake from sleep;
        "zużycie baterii" alone is drain, with a health word it is wear."""
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        self.assertNotEqual(p.parse("usługa windows update sama się włącza").intent, "wake_reason")
        self.assertNotEqual(p.parse("aplikacja sama się włącza przy starcie").intent, "wake_reason")
        self.assertEqual(p.parse("zużycie baterii i jej kondycja").intent, "battery_health")
        self.assertEqual(p.parse("zużycie baterii laptopa").intent, "battery_drain")


if __name__ == "__main__":
    unittest.main()
