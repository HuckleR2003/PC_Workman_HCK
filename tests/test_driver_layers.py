"""tests.test_driver_layers (2.0.0, 2026-12-07): Driver Center layers 2 and 3.

Layer 2: the installed NVIDIA driver against the newest one NVIDIA lists for
this card. Layer 3: the BIOS version and age. The network is replaced:
nothing here contacts NVIDIA; prefs, log and cache are temporary files."""
import gc
import json
import os
import tempfile
import unittest
from unittest import mock

import core.driver_updates as du

PRODUCTS = b"""<?xml version="1.0"?><LookupValueSearch><LookupValues>
<LookupValue ParentID="120"><Name>GeForce RTX 3050</Name><Value>975</Value></LookupValue>
<LookupValue ParentID="123"><Name>GeForce RTX 3050 Laptop GPU</Name><Value>963</Value></LookupValue>
<LookupValue ParentID="120"><Name>GeForce RTX 3050 Ti</Name><Value>999</Value></LookupValue>
</LookupValues></LookupValueSearch>"""

LOOKUP = json.dumps({"Success": "1", "IDS": [{"downloadInfo": {
    "Version": "621.47", "ReleaseDateTime": "Tue Dec 01, 2026",
    "Name": "GeForce%20Game%20Ready%20Driver",
    "DetailsURL": "https://www.nvidia.com/en-us/drivers/details/288950/"}}]}).encode()


class _Base(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        p = mock.patch.multiple(du, PREFS_PATH=os.path.join(self.tmp, "user_prefs.json"),
                                LOG_PATH=os.path.join(self.tmp, "driver_updates.jsonl"),
                                NV_CACHE=os.path.join(self.tmp, "nvidia_products.xml"),
                                network_on=lambda: True)   # not the real settings/network.json
        p.start()
        self.addCleanup(p.stop)
        self.urls = []

        def fake_get(url, timeout=0):
            self.urls.append(url)
            return PRODUCTS if "lookupValueSearch" in url else LOOKUP
        p2 = mock.patch.object(du, "_http_get", fake_get)
        p2.start()
        self.addCleanup(p2.stop)


class TestNvidia(_Base):

    def test_versions(self):
        self.assertEqual(du.nvidia_display_version("32.0.16.1088"), "610.88")
        self.assertEqual(du.nvidia_display_version("32.0.15.6109"), "561.09")
        self.assertEqual(du.nvidia_display_version("31.0.15.0500"), "505.00")
        self.assertGreater(du.version_tuple("621.47"), du.version_tuple("610.88"))

    def test_exact_model_only(self):
        prods = du.nvidia_products(PRODUCTS)
        self.assertEqual(du.nvidia_match(prods, "NVIDIA GeForce RTX 3050"), ("120", "975"))
        self.assertEqual(du.nvidia_match(prods, "NVIDIA GeForce RTX 3050", laptop=True), ("123", "963"))
        self.assertIsNone(du.nvidia_match(prods, "NVIDIA GeForce RTX 3060"))   # never a neighbour

    def test_no_network_without_consent(self):
        r = du.nvidia_latest("NVIDIA GeForce RTX 3050", "32.0.16.1088")
        self.assertEqual(r["error"], "no_consent")
        self.assertEqual(self.urls, [])

    def test_newer_found_and_logged(self):
        du.set_online_allowed(True)
        with mock.patch.object(du, "_is_laptop", return_value=False):
            r = du.nvidia_latest("NVIDIA GeForce RTX 3050", "32.0.16.1088")
        self.assertTrue(r["ok"] and r["newer"])
        self.assertEqual((r["version"], r["installed"]), ("621.47", "610.88"))
        self.assertIn("psid=120&pfid=975", self.urls[-1])
        self.assertTrue(os.path.exists(du.NV_CACHE))                 # the list is cached
        with mock.patch.object(du, "_is_laptop", return_value=False):
            r2 = du.nvidia_latest("NVIDIA GeForce RTX 3050", "32.0.16.2147")
        self.assertFalse(r2["newer"])
        self.assertEqual(sum("lookupValueSearch" in u for u in self.urls), 1)
        self.assertEqual(du.history(), [])                           # checks are not "updates"

    def test_unknown_card_and_network_error(self):
        du.set_online_allowed(True)
        self.assertEqual(du.nvidia_latest("NVIDIA Quadro Z9")["error"], "unknown_model")
        with mock.patch.object(du, "_http_get", side_effect=OSError("down")):
            os.remove(du.NV_CACHE)
            self.assertTrue(du.nvidia_latest("NVIDIA GeForce RTX 3050")["error"].startswith("network"))


class TestPage(_Base):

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
        gc.collect()   # free Tk cycles HERE, not later in another thread (Tcl_AsyncDelete)

    def _texts(self, w):
        out = []
        for c in w.winfo_children():
            try:
                out.append(str(c.cget("text")))
            except Exception:
                pass
            out += self._texts(c)
        return out

    def _page(self, latest=None, bios=None):
        import tkinter as tk
        from ui.pages import driver_center as dc
        gpu = {"name": "NVIDIA GeForce RTX 3050", "version": "32.0.16.1088",
               "date": "7-22-2026", "provider": "NVIDIA"}
        patches = [mock.patch.object(dc, "_first_driver", return_value=gpu),
                   mock.patch.object(dc, "_board_drivers", return_value=[]),
                   mock.patch.object(du, "board_info", return_value={
                       "manufacturer": "Micro-Star International Co., Ltd.",
                       "product": "PRO B760M-E DDR4 (MS-7D48)"}),
                   mock.patch.object(du, "bios_info", return_value=bios or {"version": "B.00",
                                                                           "date": "09/08/2022"})]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)
        holder = tk.Frame(self.root)
        holder.pack()
        self.addCleanup(gc.collect)
        self.addCleanup(holder.destroy)

        class Win:
            pass
        ui = dc.build_driver_center_page(Win(), holder)
        if latest is not None:
            ui["state"]["gpu_latest"] = latest
            ui["draw_gpu"]()                       # what the end of a search runs
        self.root.update()
        return " | ".join(self._texts(holder))

    def test_before_play(self):
        txt = self._page()
        self.assertIn("610.88", txt)
        self.assertTrue("PLAY" in txt, txt)
        self.assertIn("BIOS B.00", txt)
        self.assertTrue("ponad 2 lata" in txt or "over 2 years" in txt)

    def test_newer_driver(self):
        txt = self._page({"ok": True, "version": "621.47", "date": "Tue Dec 01, 2026", "installed": "610.88",
                          "newer": True, "url": "https://www.nvidia.com/en-us/drivers/details/288950/"})
        self.assertIn("621.47", txt)
        self.assertIn("01.12.2026", txt)

    def test_up_to_date_and_young_bios(self):
        txt = self._page({"ok": True, "version": "610.88", "date": "Tue Jul 21, 2026", "installed": "610.88",
                          "newer": False}, bios={"version": "7D48v1J", "date": "11/01/2026"})
        self.assertTrue("Masz najnowszy" in txt or "You have NVIDIA's newest" in txt, txt)
        self.assertFalse("ponad 2 lata" in txt or "over 2 years" in txt)


class TestNvidiaNetworkOff(_Base):

    def test_no_request_with_network_access_off(self):
        du.set_online_allowed(True)
        with mock.patch.object(du, "network_on", return_value=False):
            r = du.nvidia_latest("NVIDIA GeForce RTX 3050", "32.0.16.1088")
        self.assertEqual(r["error"], "network_off")
        self.assertEqual(self.urls, [])


if __name__ == "__main__":
    unittest.main()
