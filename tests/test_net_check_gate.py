"""The connection test obeys Network Access (2026-12-11): with the switch off,
nothing leaves the PC. The hck_GPT internet test (pings to google.com and
1.1.1.1, a Cloudflare download) checks the switch before anything else."""
import unittest
from unittest import mock

from core import net_check


class TestNetCheckGate(unittest.TestCase):
    def test_check_sends_nothing_when_off(self):
        with mock.patch.object(net_check, "allowed", return_value=False), \
                mock.patch.object(net_check, "ping") as p, \
                mock.patch.object(net_check, "gateway") as g, \
                mock.patch.object(net_check, "_dns_ms") as d:
            r = net_check.check()
        self.assertTrue(r.get("network_off"))
        p.assert_not_called()
        g.assert_not_called()
        d.assert_not_called()

    def test_speed_test_downloads_nothing_when_off(self):
        with mock.patch.object(net_check, "allowed", return_value=False), \
                mock.patch("urllib.request.urlopen") as u:
            r = net_check.speed_test()
        self.assertTrue(r.get("network_off"))
        self.assertFalse(r["ok"])
        u.assert_not_called()

    def test_allowed_follows_the_settings_switch(self):
        from core import network
        with mock.patch.object(network, "network_allowed", return_value=False):
            self.assertFalse(net_check.allowed())
        with mock.patch.object(network, "network_allowed", return_value=True):
            self.assertTrue(net_check.allowed())

    def test_hck_gpt_explains_instead_of_testing(self):
        from hck_gpt.responses import r_network
        for lang in ("pl", "en"):
            state = {"mode": "slow"}
            with mock.patch.object(net_check, "allowed", return_value=False), \
                    mock.patch.object(net_check, "ping") as p:
                out = r_network._n0_test(None, state, lang)
            p.assert_not_called()
            text = " ".join(out)
            self.assertIn("1.1.1.1", text)
            self.assertTrue(state.get("done"))


if __name__ == "__main__":
    unittest.main()
