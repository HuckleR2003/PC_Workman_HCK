"""The offline libraries after the December growth (2026-12-13)."""
import json
import os
import unittest
from collections import Counter

from core import hardware_compat as H

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    with open(os.path.join(ROOT, "data", name), encoding="utf-8") as f:
        return json.load(f)


class TestSizes(unittest.TestCase):

    def test_processes(self):
        lib = load("process_library.json")
        self.assertGreaterEqual(len(lib), 1300)
        self.assertEqual([k for k in lib if k != k.lower()], [])

    def test_games(self):
        games = load("games.json")["games"]
        self.assertGreaterEqual(len(games), 740)
        c = Counter(e for g in games for e in g["exe"])
        self.assertEqual([e for e, n in c.items() if n > 1], [])
        for g in games:
            self.assertTrue(set(g.get("generic", [])) <= set(g["exe"]), g["name"])

    def test_no_program_is_taken_for_a_game(self):
        lib = load("process_library.json")
        clash = [e for g in load("games.json")["games"] for e in g["exe"] if e not in g.get("generic", [])
                 and isinstance(lib.get(e), dict) and str(lib[e].get("category", "")).lower() not in ("gaming", "")]
        self.assertEqual(clash, [])

    def test_hardware(self):
        s = H.db_stats()
        self.assertGreaterEqual(s["cpus"], 340)
        self.assertGreaterEqual(s["gpus"], 170)


class TestNames(unittest.TestCase):

    def test_named_parts_in_a_sentence(self):
        self.assertEqual([r["key"] for r in H.named_gpus("3070 vs 5060")], ["rtx 3070", "rtx 5060"])
        self.assertEqual([r["key"] for r in H.named_cpus("14600k or 7800x3d")], ["i5-14600k", "ryzen 7 7800x3d"])
        self.assertEqual(H.named_gpus("ile mam ramu"), [])

    def test_new_and_old_cards(self):
        for n in ("RX 9060 XT", "RTX 5050", "GTX 760", "Radeon HD 7850", "Arc B580"):
            with self.subTest(n=n):
                self.assertIsNotNone(H.identify_gpu(n))


class TestPairs(unittest.TestCase):
    """A card and a processor by name."""

    def test_old_processor_holds_a_strong_card_back(self):
        for cpu, gpu, want in (("ryzen 5 1600", "rtx 5070", True), ("i7-7700k", "rtx 4070", True), ("i5-4460", "rtx 4060", True),
                               ("ryzen 5 5600", "rtx 5070", False), ("i5-12400f", "rx 9070 xt", False), ("ryzen 5 3600", "rtx 4060", False),
                               ("ryzen 7 7800x3d", "rtx 4090", False)):
            with self.subTest(cpu=cpu, gpu=gpu):
                self.assertEqual(H.check_gpu_upgrade(gpu, H.make_platform(cpu=cpu))["bottleneck"], want)

    def test_questions_reach_the_answer(self):
        from hck_gpt.intents.parser import intent_parser as p
        for q, want in {"czy ryzen 5 1600 uciągnie rtx 5070": "upgrade_compat", "czy warto rtx 5070 do mojego procesora": "upgrade_compat",
                        "czy mój procesor nie będzie hamował rtx 5070": "upgrade_compat", "is an rtx 5070 worth it with my cpu": "upgrade_compat",
                        "czy pójdzie mi cyberpunk na rtx 3060": "game_can_run", "ile fps w gta na rtx 4070 i ryzen 5 5600": "game_can_run",
                        "jaki zasilacz do rtx 4070 i ryzen 5 5600": "psu_size"}.items():
            with self.subTest(q=q):
                self.assertEqual(p.parse(q).intent, want)


if __name__ == "__main__":
    unittest.main()
