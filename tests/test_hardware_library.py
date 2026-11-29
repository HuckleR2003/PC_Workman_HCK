"""tests.test_hardware_library - the hardware library grown (2026-11-28).

+68 CPUs, +63 GPUs (laptop chips named as laptop chips), 78 motherboards
with their RAM slots, a RAM part-number decoder checked against 63 known
kits, and the advice they make possible on a real PC (Marcin's: one
DDR4-3200 stick at 2133 on a two-slot MSI PRO B760M-E DDR4).
"""
import unittest

from core import hardware_compat_db as db
from core.hardware_compat import (identify_cpu, identify_gpu, make_platform,
                                  check_ram_upgrade, ram_facts)


class TestSizes(unittest.TestCase):

    def test_at_least_sixty_more_of_each(self):
        c = db.db_counts()
        self.assertGreaterEqual(c["cpus"], 196 + 60)
        self.assertGreaterEqual(c["gpus"], 84 + 60)
        self.assertGreaterEqual(c["boards"], 60)
        self.assertGreaterEqual(c["ram_kits"], 60)


class TestRecordsAreConsistent(unittest.TestCase):

    def test_cpus(self):
        for k, (socket, gen, cores, threads, tdp, igpu) in db.CPUS.items():
            with self.subTest(k=k):
                self.assertIn(socket, db.SOCKETS)
                self.assertGreaterEqual(threads, cores)
                self.assertTrue(15 <= tdp <= 260)
                self.assertIsInstance(igpu, bool)
                self.assertIsNotNone(db.cpu_record(k))

    def test_gpus(self):
        for k, (vram, tdp, psu, perf, year) in db.GPUS.items():
            with self.subTest(k=k):
                self.assertTrue(1 <= vram <= 32 and 15 <= tdp <= 600 and 1 <= perf <= 100)
                self.assertTrue(2010 <= year <= 2026)
                r = db.gpu_record(k)
                if r["laptop"]:
                    self.assertEqual(psu, 0)
                    self.assertTrue(r["note"])
                else:
                    self.assertGreaterEqual(psu, 300)

    def test_boards(self):
        for k, (chipset, form, slots, ddr) in db.BOARDS.items():
            with self.subTest(k=k):
                self.assertIn(chipset, db.CHIPSETS)
                self.assertIn(ddr, db.SOCKETS[db.CHIPSETS[chipset]["socket"]]["ram"])
                self.assertIn(slots, (2, 4))
                self.assertIn(form, ("ATX", "mATX", "ITX"))
                self.assertEqual(k, db.fold_board(k).strip())


class TestRamDecoder(unittest.TestCase):

    def test_every_known_kit_decodes_exactly(self):
        for pn, want in db.RAM_KITS.items():
            with self.subTest(pn=pn):
                d = db.decode_ram_part(pn)
                self.assertIsNotNone(d)
                self.assertEqual((d["brand"], d["ddr"], d["speed"], d["cl"], d["gb"], d["sticks"]), want)

    def test_series_names(self):
        self.assertEqual(db.decode_ram_part("F4-3200C16-8GTZRX")["series"], "Trident Z RGB")
        self.assertEqual(db.decode_ram_part("CMK16GX4M2B3200C16")["series"], "Vengeance LPX")
        self.assertEqual(db.decode_ram_part("KF432C16BBK2/16")["series"], "FURY Beast")

    def test_unknown_is_none(self):
        for pn in ("", "   ", "NOT-A-PART", "1234"):
            self.assertIsNone(db.decode_ram_part(pn))


class TestNamesWindowsGives(unittest.TestCase):

    def test_gpus(self):
        cases = {
            "NVIDIA GeForce RTX 4060 Laptop GPU": "rtx 4060 laptop",
            "NVIDIA GeForce RTX 4060": "rtx 4060",
            "NVIDIA GeForce GTX 1660 Ti with Max-Q Design": "gtx 1660 ti laptop",
            "NVIDIA GeForce MX550": "mx 550 laptop",
            "NVIDIA GeForce GT 1030": "gt 1030",
            "AMD Radeon RX 6600M": "rx 6600m",
            "AMD Radeon RX 6850M XT": "rx 6850m xt",
            "AMD Radeon RX 6600 XT": "rx 6600 xt",
            "AMD Radeon RX Vega 56": "rx vega 56",
            "AMD Radeon VII": "radeon vii",
            "Intel(R) Arc(TM) A770 Graphics": "arc a770",
            "Intel(R) Arc(TM) A770M Graphics": "arc a770m",
        }
        for name, key in cases.items():
            with self.subTest(name=name):
                self.assertEqual((identify_gpu(name) or {}).get("key"), key)

    def test_cpus(self):
        cases = {
            "AMD Athlon 3000G with Radeon Vega Graphics": "athlon 3000g",
            "Intel(R) Celeron(R) G6900": "celeron g6900",
            "Intel(R) Pentium(R) Gold G7400": "pentium g7400",
            "AMD Ryzen 5 5600X3D 6-Core Processor": "ryzen 5 5600x3d",
            "Intel(R) Core(TM) i9-14900F": "i9-14900f",
        }
        for name, key in cases.items():
            with self.subTest(name=name):
                self.assertEqual((identify_cpu(name) or {}).get("key"), key)

    def test_boards(self):
        self.assertEqual(db.board_record("PRO B760M-E DDR4 (MS-7D48)")["slots"], 2)
        self.assertEqual(db.board_record("B450M DS3H-CF")["key"], "b450m ds3h")
        self.assertEqual(db.board_record("ROG STRIX B550-F GAMING")["chipset"], "B550")
        self.assertIsNone(db.board_record("SOME UNKNOWN BOARD 9000"))


class TestAdviceOnMarcinsPc(unittest.TestCase):

    def _plat(self):
        return make_platform(cpu="12th Gen Intel(R) Core(TM) i5-12400F",
                             board="PRO B760M-E DDR4 (MS-7D48) 2.0", ram_speed=2133,
                             modules=[{"capacity_gb": 8, "speed_mhz": 2133, "configured_mhz": 2133,
                                       "part_number": "F4-3200C16-8GTZRX"}])

    def test_facts(self):
        f = ram_facts(self._plat())
        self.assertTrue(f["xmp_off"])
        self.assertEqual((f["rated"], f["running"], f["slots"], f["used"]), (3200, 2133, 2, 1))

    def test_advice(self):
        r = check_ram_upgrade("", self._plat())
        notes = " ".join(r["notes"])
        self.assertEqual(r["headline"], "Your board takes DDR4")
        self.assertIn("XMP/EXPO is off", notes)
        self.assertIn("single channel", notes)
        self.assertIn("2 RAM slots (1 in use)", notes)

    def test_ddr5_does_not_fit_a_ddr4_lga1700_board(self):
        r = check_ram_upgrade("ddr5 6000", self._plat())
        self.assertEqual(r["verdict"], "incompatible")

    def test_kit_running_at_its_speed_is_not_flagged(self):
        p = make_platform(cpu="ryzen 5 5600", board="MAG B550 TOMAHAWK (MS-7C91)",
                          modules=[{"capacity_gb": 8, "configured_mhz": 3600,
                                    "part_number": "F4-3600C16D-16GTZNC"}] * 2)
        f = ram_facts(p)
        self.assertFalse(f["xmp_off"])
        self.assertTrue(f["dual"])
        self.assertEqual(f["free"], 2)


class TestTwoGraphics(unittest.TestCase):
    """rows[0] of Win32_VideoController was taken: often the integrated one."""

    def _pick(self, rows, name=""):
        from core.hardware_detector import pick_gpu_row
        return pick_gpu_row(rows, name)["name"]

    def test_dedicated_card_beats_integrated(self):
        rows = [{"name": "Intel(R) UHD Graphics 770", "adapterram": 1073741824},
                {"name": "AMD Radeon RX 6600", "adapterram": 4293918720}]
        self.assertEqual(self._pick(rows), "AMD Radeon RX 6600")

    def test_nvidia_smi_name_finds_its_row(self):
        rows = [{"name": "Intel(R) UHD Graphics", "driverversion": "31.0.101.4502"},
                {"name": "NVIDIA GeForce RTX 4060 Laptop GPU", "driverversion": "32.0.15.6094"}]
        self.assertEqual(self._pick(rows, "NVIDIA GeForce RTX 4060 Laptop GPU"),
                         "NVIDIA GeForce RTX 4060 Laptop GPU")

    def test_virtual_adapters_last(self):
        rows = [{"name": "Microsoft Basic Display Adapter"}, {"name": "Parsec Virtual Display Adapter"},
                {"name": "AMD Radeon(TM) Graphics"}]
        self.assertEqual(self._pick(rows), "AMD Radeon(TM) Graphics")

    def test_one_row_and_none(self):
        from core.hardware_detector import pick_gpu_row
        self.assertEqual(self._pick([{"name": "NVIDIA GeForce RTX 3050"}]), "NVIDIA GeForce RTX 3050")
        self.assertEqual(pick_gpu_row([]), {})


class TestLaptopGpuAdvice(unittest.TestCase):

    def test_laptop_gpu_cannot_be_swapped(self):
        from core.hardware_compat import check_gpu_upgrade
        p = make_platform(cpu="Intel(R) Core(TM) i7-12700H", gpu="NVIDIA GeForce RTX 3060 Laptop GPU")
        r = check_gpu_upgrade("rtx 4070", p)
        self.assertEqual(r["verdict"], "incompatible")
        self.assertIn("soldered", " ".join(r["reasons"]))

    def test_laptop_chip_is_not_a_card(self):
        from core.hardware_compat import check_gpu_upgrade
        p = make_platform(cpu="ryzen 5 5600", gpu="NVIDIA GeForce GTX 1060 6GB")
        r = check_gpu_upgrade("NVIDIA GeForce RTX 4060 Laptop GPU", p)
        self.assertEqual(r["verdict"], "incompatible")

    def test_desktop_swap_unchanged(self):
        from core.hardware_compat import check_gpu_upgrade
        p = make_platform(cpu="ryzen 5 5600", gpu="NVIDIA GeForce GTX 1060 6GB")
        self.assertEqual(check_gpu_upgrade("rtx 4060", p)["verdict"], "compatible")


if __name__ == "__main__":
    unittest.main()
