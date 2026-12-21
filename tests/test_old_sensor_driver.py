"""core/fan_sensors.old_driver: an old LibreHardwareMonitor is told, politely."""
import unittest
from unittest import mock

from core import fan_sensors as fs
from ui.components import fan_rpm_guide as g

LHM = ("LibreHardwareMonitor.exe", r"C:\x\LibreHardwareMonitor.exe")


def old(v, apps=(LHM,), service=""):
    return fs.old_driver(apps=list(apps), version=lambda p: v, service=lambda: service)


class TestOldDriver(unittest.TestCase):

    def test_versions(self):
        self.assertEqual(old((0, 9, 4)), {"app": "LibreHardwareMonitor", "version": "0.9.4"})
        self.assertIsNone(old((0, 9, 5)))
        self.assertIsNone(old((0, 10, 0)))
        self.assertIsNone(old((0, 9, 4), apps=()))

    def test_open_hardware_monitor_is_always_old(self):
        self.assertEqual(old((0, 9, 6), apps=[("OpenHardwareMonitor.exe", "")])["app"], "OpenHardwareMonitor")

    def test_unknown_version_is_not_blamed(self):
        def fail(p):
            raise OSError
        self.assertIsNone(fs.old_driver(apps=[LHM], version=fail, service=lambda: ""))

    def test_driver_left_in_windows(self):
        self.assertEqual(old((), apps=(), service="LibreHardwareMonitor"), {"app": "LibreHardwareMonitor", "version": ""})

    def test_version_of_a_real_file(self):
        self.assertEqual(fs._file_version(r"C:\Windows\explorer.exe")[0], 10)

    def test_guide_says_it_even_when_fans_are_measured(self):
        o = old((0, 9, 4))
        with mock.patch.object(fs, "old_driver", return_value=o), mock.patch.object(fs, "measured", return_value=[{"name": "a", "rpm": 1}]):
            res = fs.diagnose()
        self.assertEqual((res["state"], res["old"]), ("measuring", o))
        text, color = g.headline(res)
        self.assertIn("WinRing0", text)
        self.assertEqual(color, g.AMBER)
        self.assertEqual(len(g.steps(res)), 4)
        self.assertEqual(g.steps({"state": "measuring"}), [])

    def test_finding_and_chat(self):
        from hck_gpt.intents.parser import intent_parser as p
        from hck_gpt.responses.builder import response_builder as rb
        for q in ("co to jest WinRing0", "czy mój LibreHardwareMonitor jest aktualny", "is my LibreHardwareMonitor outdated"):
            self.assertEqual(p.parse(q).intent, "sensor_driver", q)
        r = p.parse("co to jest WinRing0")
        with mock.patch.object(fs, "old_driver", return_value=None):
            self.assertIn("Nie widzę", rb.build(r, "pl")[0])
        with mock.patch.object(fs, "old_driver", return_value=old((0, 9, 4))):
            out = "\n".join(rb.build(r, "en"))
        self.assertIn("0.9.4", out)
        self.assertIn("4. ", out)
        self.assertIn("WinRing0", rb._finding_text({"code": "old_sensor_driver", "data": old((0, 9, 4))}, "pl"))


if __name__ == "__main__":
    unittest.main()
