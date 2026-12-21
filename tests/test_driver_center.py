"""tests.test_driver_center (2026-12-06, 2.0.0 Driver Center)

Nothing here reaches Windows Update or installs anything: PowerShell is mocked.
"""
import json
import os
import tempfile
import unittest
from unittest import mock


class _Base(unittest.TestCase):

    def setUp(self):
        import core.driver_updates as d
        self.d = d
        self.tmp = tempfile.mkdtemp()
        self._p = mock.patch.multiple(
            d, PREFS_PATH=os.path.join(self.tmp, "user_prefs.json"),
            LOG_PATH=os.path.join(self.tmp, "driver_updates.jsonl"),
            network_on=lambda: True)     # not the real settings/network.json
        self._p.start()

    def tearDown(self):
        self._p.stop()


class TestConsent(_Base):

    def test_no_network_without_consent(self):
        with mock.patch.object(self.d, "_ps") as ps:
            r = self.d.search_windows_update()
        self.assertEqual(r["error"], "no_consent")
        ps.assert_not_called()

    def test_install_needs_consent_too(self):
        with mock.patch.object(self.d, "_ps") as ps:
            r = self.d.install_windows_update(["12345678-1234-1234-1234-123456789abc"])
        self.assertEqual(r["error"], "no_consent")
        ps.assert_not_called()

    def test_consent_is_remembered(self):
        self.assertFalse(self.d.online_allowed())
        self.d.set_online_allowed(True)
        self.assertTrue(self.d.online_allowed())


class TestSearch(_Base):

    def test_parses_powershell_json_with_noise_before_it(self):
        self.d.set_online_allowed(True)
        one = {"id": "a" * 8 + "-1111-2222-3333-" + "b" * 12, "title": "Realtek - Net - 10.70",
               "cls": "Net", "maker": "Realtek", "date": "2025-03-01", "mb": 2.1}
        out = "WARNING: x\n" + json.dumps({"ok": True, "seconds": 9, "updates": one})
        with mock.patch.object(self.d, "_ps", return_value=(True, out)):
            r = self.d.search_windows_update()
        self.assertTrue(r["ok"])
        self.assertEqual(len(r["updates"]), 1)          # single object -> list
        self.assertEqual(r["updates"][0]["maker"], "Realtek")

    def test_failure_is_reported_not_raised(self):
        self.d.set_online_allowed(True)
        with mock.patch.object(self.d, "_ps", return_value=(False, "timeout")):
            r = self.d.search_windows_update()
        self.assertFalse(r["ok"])
        self.assertEqual(r["updates"], [])


class TestInstall(_Base):

    def test_only_guids_reach_the_script(self):
        self.d.set_online_allowed(True)
        with mock.patch.object(self.d, "_ps") as ps:
            r = self.d.install_windows_update(["'; Remove-Item C:\\ -Recurse; '"])
        self.assertEqual(r["error"], "nothing_chosen")
        ps.assert_not_called()

    def test_needs_admin(self):
        self.d.set_online_allowed(True)
        with mock.patch("utils.admin.is_admin", return_value=False), \
                mock.patch.object(self.d, "_ps") as ps:
            r = self.d.install_windows_update(["12345678-1234-1234-1234-123456789abc"])
        self.assertEqual(r["error"], "needs_admin")
        ps.assert_not_called()

    def test_result_is_logged(self):
        self.d.set_online_allowed(True)
        gid = "12345678-1234-1234-1234-123456789abc"
        out = json.dumps({"ok": True, "code": 2, "reboot": True,
                          "items": {"id": gid, "title": "Intel - System", "code": 2, "hresult": 0}})
        with mock.patch("utils.admin.is_admin", return_value=True), \
                mock.patch.object(self.d, "_ps", return_value=(True, out)) as ps:
            r = self.d.install_windows_update([gid])
        self.assertIn(gid, ps.call_args[0][0])
        self.assertTrue(r["reboot"])
        self.assertEqual(r["items"][0]["code"], 2)
        h = self.d.history()
        self.assertEqual(h[-1]["items"][0]["result"], "succeeded")


class TestBattery(_Base):

    def test_a_low_battery_asks_for_the_charger(self):
        import psutil
        B = psutil._ntuples.sbattery if hasattr(psutil, "_ntuples") else type(psutil.sensors_battery())
        for battery, want in ((None, None), (B(39, 900, False), 39), (B(40, 900, False), None),
                              (B(5, 900, True), None), (B(5, 900, None), None)):
            with mock.patch("psutil.sensors_battery", return_value=battery):
                self.assertEqual(self.d.battery_low(), want, battery)
        with mock.patch("psutil.sensors_battery", side_effect=OSError):
            self.assertIsNone(self.d.battery_low())


class TestLinks(unittest.TestCase):

    def test_gpu_vendor(self):
        from core.driver_updates import gpu_link
        self.assertEqual(gpu_link("NVIDIA GeForce RTX 3050")["maker"], "NVIDIA")
        self.assertEqual(gpu_link("AMD Radeon RX 7800 XT")["maker"], "AMD")
        self.assertEqual(gpu_link("Intel(R) UHD Graphics 770")["maker"], "Intel")
        self.assertIsNone(gpu_link("Microsoft Basic Display Adapter"))

    def test_msi_board_goes_to_its_support_page(self):
        from core.driver_updates import board_link
        r = board_link("Micro-Star International Co., Ltd.", "PRO B760M-E DDR4 (MS-7D48)")
        self.assertEqual(r["url"], "https://www.msi.com/Motherboard/PRO-B760M-E-DDR4/support")

    def test_unknown_maker_falls_back_to_a_search(self):
        from core.driver_updates import board_link
        r = board_link("Foo Boards", "X1")
        self.assertIn("X1", r["url"])
        self.assertIsNone(board_link("Foo", ""))


class TestNetworkSwitchWins(_Base):
    """2.0.0, 11.12: the master Network Access switch wins over the Driver
    Center's own consent. With it off, nothing here goes online."""

    def setUp(self):
        super().setUp()
        self.d.set_online_allowed(True)
        self._off = mock.patch.object(self.d, "network_on", return_value=False)
        self._off.start()

    def tearDown(self):
        self._off.stop()
        super().tearDown()

    def test_search_stays_offline(self):
        with mock.patch.object(self.d, "_ps") as ps:
            r = self.d.search_windows_update()
        self.assertEqual(r["error"], "network_off")
        ps.assert_not_called()

    def test_install_stays_offline(self):
        with mock.patch.object(self.d, "_ps") as ps:
            r = self.d.install_windows_update(["12345678-1234-1234-1234-123456789abc"])
        self.assertEqual(r["error"], "network_off")
        ps.assert_not_called()

    def test_http_refuses(self):
        with mock.patch("urllib.request.urlopen") as op:
            with self.assertRaises(ConnectionRefusedError):
                self.d._http_get("https://www.nvidia.com/")
        op.assert_not_called()


class TestNetworkOnHelper(unittest.TestCase):

    def test_network_on_reads_the_master_switch(self):
        import core.driver_updates as d
        from core import network
        with mock.patch.object(network, "network_allowed", return_value=False):
            self.assertFalse(d.network_on())
        with mock.patch.object(network, "network_allowed", return_value=True):
            self.assertTrue(d.network_on())


if __name__ == "__main__":
    unittest.main()
