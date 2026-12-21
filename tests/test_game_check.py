"""hck_gpt/game_check.py and data/game_requirements.json (2026-12-13)."""
import json
import os
import unittest

from hck_gpt import game_check as G

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestData(unittest.TestCase):

    def setUp(self):
        with open(os.path.join(ROOT, "data", "game_requirements.json"), encoding="utf-8") as f:
            self.games = json.load(f)["games"]

    def test_size_and_shape(self):
        self.assertGreaterEqual(len(self.games), 750)
        for g in self.games:
            with self.subTest(name=g["name"]):
                self.assertTrue(g.get("min") or g.get("rec"))
                for side in (g.get("min") or {}, g.get("rec") or {}):
                    self.assertLessEqual(side.get("ram", 8), 64)
                    self.assertLessEqual(side.get("vram", 4), 24)
                    self.assertLessEqual(side.get("disk", 50), 400)

    def test_a_short_name_belongs_to_one_game(self):
        seen = {}
        for g in self.games:
            for n in {G.fold_name(x) for x in [g["name"], *g.get("aka", [])]}:
                self.assertNotIn(n, seen, f"{n}: {seen.get(n)} / {g['name']}")
                seen[n] = g["name"]


class TestFindGame(unittest.TestCase):

    def test_names_people_type(self):
        for q, want in {"czy pójdzie mi gta 5": "Grand Theft Auto V Legacy", "can i run bg3": "Baldur's Gate 3",
                        "wiedźmin 3 na ultra": "The Witcher 3: Wild Hunt", "czy pociągnę cyberpunka": "Cyberpunk 2077",
                        "rdr2 na moim pc": "Red Dead Redemption 2", "stalker 2": "S.T.A.L.K.E.R. 2: Heart of Chornobyl",
                        "battlefield": "Battlefield 6", "battlefield 2042": "Battlefield 2042", "lol": "League of Legends",
                        "kingdom come 2": "Kingdom Come: Deliverance II"}.items():
            with self.subTest(q=q):
                self.assertEqual((G.find_game(q) or {}).get("name"), want)

    def test_another_part_of_a_series_is_not_the_same_game(self):
        self.assertIsNone(G.find_game("czy uruchomię half-life 3"))
        self.assertIsNone(G.find_game("can i run mafia 4"))

    def test_routing_needs_a_game_and_a_verb(self):
        self.assertTrue(G.asks_if_runs("czy odpalę rust"))
        self.assertTrue(G.asks_if_runs("system requirements for arc raiders"))
        for q in ("dlaczego rust tak tnie", "cpu control panel", "can i run windows 11", "cyberpunk wywala do pulpitu", "poco mi to"):
            with self.subTest(q=q):
                self.assertFalse(G.asks_if_runs(q))


class TestPower(unittest.TestCase):

    def test_order_of_cards(self):
        names = ["Intel(R) UHD Graphics 620", "NVIDIA GeForce GTX 1050 Ti", "NVIDIA GeForce GTX 1060 6GB", "NVIDIA GeForce RTX 3060",
                 "NVIDIA GeForce RTX 4070", "NVIDIA GeForce RTX 4090"]
        p = [G.gpu_power(n) for n in names]
        self.assertEqual(p, sorted(p))
        self.assertGreater(p[0], 0)

    def test_laptop_chip_is_weaker_and_spellings_agree(self):
        self.assertLess(G.gpu_power("NVIDIA GeForce RTX 4080 Laptop GPU"), G.gpu_power("NVIDIA GeForce RTX 4080"))
        self.assertEqual(G.gpu_power("GTX1060"), G.gpu_power("NVIDIA GeForce GTX 1060 6GB"))
        self.assertEqual([n for n, _p in G.gpu_powers("Nvidia GTX 970 / RX 480 (4GB+ of VRAM)")], ["gtx 970", "rx 480"])

    def test_integrated(self):
        self.assertTrue(G.is_integrated("AMD Radeon 780M Graphics"))
        self.assertFalse(G.is_integrated("NVIDIA GeForce RTX 3050"))


class TestJudge(unittest.TestCase):

    GAME = {"name": "X", "min": {"ram": 8, "gpu": "GTX 1060 or RX 580", "cpu": "Core i5-8400"},
            "rec": {"ram": 16, "gpu": "RTX 3060", "cpu": "Core i7-12700"}}

    def v(self, *hw):
        return G.judge(self.GAME, *hw)["verdict"]

    def test_verdicts(self):
        self.assertEqual(self.v(16, "NVIDIA GeForce RTX 3060", 12, "Intel Core i5-12400F"), "rec")
        self.assertEqual(self.v(16, "NVIDIA GeForce GTX 1060", 6, "Intel Core i5-8400"), "min")
        self.assertEqual(self.v(7.85, "NVIDIA GeForce RTX 4070", 12, "Intel Core i5-12400F"), "min")
        self.assertEqual(self.v(4, "NVIDIA GeForce RTX 4070", 12, ""), "low")
        self.assertEqual(self.v(16, "Intel(R) UHD Graphics 620", 0, ""), "low")

    def test_no_card_data_is_not_a_promise(self):
        self.assertEqual(self.v(16, "", None, ""), "unknown")


class TestAnswer(unittest.TestCase):

    def build(self, q, lang="pl"):
        from hck_gpt.intents.parser import ParseResult
        from hck_gpt.responses.builder import response_builder
        return response_builder.build(ParseResult("game_can_run", 0.9, raw_text=q), lang)

    def test_the_card_from_the_question_counts(self):
        out = "\n".join(self.build("can i run cyberpunk on rtx 5070", "en"))
        self.assertIn("RTX 5070", out)
        self.assertIn("from your question", out)

    def test_unknown_game_says_so(self):
        self.assertIn("Nie znam wymagań tej gry", self.build("czy uruchomię half-life 3")[0])

    def test_gta6(self):
        self.assertIn("GTA 6", self.build("czy pójdzie gta 6")[0])


if __name__ == "__main__":
    unittest.main()
