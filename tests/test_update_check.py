"""2.0.0: "is there a newer PC Workman?" asks GitHub only after a click.

Never goes online here: the fetch is replaced, and settings go to a temp dir.
"""
import os
import shutil
import tempfile
import time
import unittest
import urllib.request      # here, not inside a test: the hardware scan of a ChatHandler imports it on its own thread
from unittest import mock

from core import update_check as uc


class _TmpSettings(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self._p = mock.patch.object(uc, "_path",
                                    lambda: os.path.join(self.tmp, "update_check.json"))
        self._p.start()
        self._net = mock.patch("core.network.network_allowed", lambda: True)
        self._net.start()

    def tearDown(self):
        self._p.stop()
        self._net.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)


class VersionCompare(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(uc.parse_version("v2.0.1"), (2, 0, 1))
        self.assertEqual(uc.parse_version("2.0.0"), (2,))
        self.assertEqual(uc.parse_version("PC Workman 1.9.8 beta"), (1, 9, 8))
        self.assertEqual(uc.parse_version(""), ())

    def test_compare(self):
        self.assertEqual(uc.compare("2.0.0", "2.0.1"), "newer")
        self.assertEqual(uc.compare("2.0.0", "v2.0"), "same")
        self.assertEqual(uc.compare("2.0.0", "1.9.8"), "ahead")
        self.assertEqual(uc.compare("1.9.10", "1.9.9"), "ahead")
        self.assertEqual(uc.compare("2.0.0", "nightly"), "unknown")


class CheckNow(_TmpSettings):
    def test_newer_is_reported_and_remembered(self):
        fake = lambda t: {"latest": "9.9.9", "url": "https://x/r", "published": "2027-01-01"}
        res = uc.check_now(fetch=fake)
        self.assertEqual(res["status"], "newer")
        self.assertIn("9.9.9", uc.describe(res, "pl"))
        last = uc.last_result()
        self.assertEqual(last["latest"], "9.9.9")
        self.assertEqual(last["status"], "newer")

    def test_network_off_sends_nothing(self):
        called = []
        with mock.patch("core.network.network_allowed", lambda: False):
            res = uc.check_now(fetch=lambda t: called.append(1))
        self.assertEqual(res["status"], "network_off")
        self.assertEqual(called, [])
        self.assertIsNone(uc.last_result())

    def test_error_never_raises_and_is_not_cached(self):
        def boom(t):
            raise OSError("no route")
        res = uc.check_now(fetch=boom)
        self.assertEqual(res["status"], "error")
        self.assertIsNone(uc.last_result())

    def test_last_result_recomputes_after_update(self):
        uc.check_now(fetch=lambda t: {"latest": "2.0.0"})
        with mock.patch.object(uc, "installed_version", lambda: "2.0.0"):
            self.assertEqual(uc.last_result()["status"], "same")

    def test_old_result_expires(self):
        uc._update(last={"latest": "9.0", "checked_at": "2020-01-01 10:00"})
        self.assertIsNone(uc.last_result())

    def test_async_calls_back_off_thread(self):
        got = []
        t = uc.check_async(got.append, fetch=lambda tt: {"latest": "0.1"})
        t.join(5)
        self.assertEqual(got[0]["status"], "ahead")

    def test_consent_is_stored(self):
        self.assertFalse(uc.consent_given())
        uc.set_consent(True)
        self.assertTrue(uc.consent_given())


class NetworkGate(unittest.TestCase):
    def test_get_json_is_noop_when_off(self):
        from core import network
        with mock.patch.object(network, "network_allowed", lambda: False), \
                mock.patch("urllib.request.urlopen") as uo:
            self.assertIsNone(network.get_json("https://example.invalid"))
            uo.assert_not_called()


class HckGptAnswer(_TmpSettings):
    def test_without_check_offers_link_and_does_not_go_online(self):
        import urllib.request
        from hck_gpt.chat_handler import ChatHandler
        with mock.patch.object(urllib.request, "urlopen",
                               side_effect=AssertionError("went online")):
            h = ChatHandler()
            out = "\n".join(h.process_message("czy mam najnowszą wersję programu"))
        self.assertIn("[-> Sprawdź online]", out)

    def test_after_check_gives_the_real_answer(self):
        uc.check_now(fetch=lambda t: {"latest": "9.9.9"})
        from hck_gpt.chat_handler import ChatHandler
        h = ChatHandler()
        out = "\n".join(h.process_message("is there a newer version of pc workman"))
        self.assertIn("9.9.9", out)
        self.assertIn("[-> Check online]", out)


if __name__ == "__main__":
    unittest.main()
