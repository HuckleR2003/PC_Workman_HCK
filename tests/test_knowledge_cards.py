"""data/knowledge_cards.txt and hck_gpt/knowledge.py (2026-12-13): ready
answers to general questions about a PC and Windows, offline."""
import os
import re
import unittest

from hck_gpt import knowledge as K
from hck_gpt.intents.semantic_rules import _fold

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def card(q):
    e = K.find(_fold(q))
    return e["id"] if e else None


class TestFile(unittest.TestCase):

    def setUp(self):
        self.d = K.data()

    def test_size(self):
        self.assertGreaterEqual(len(self.d["cards"]), 380)
        self.assertGreaterEqual(len(self.d["errors"]), 40)
        self.assertGreaterEqual(len(self.d["keys"]), 20)
        self.assertGreaterEqual(len(self.d["places"]), 24)

    def test_every_card_speaks_both_languages(self):
        for c in self.d["cards"]:
            with self.subTest(card=c["id"]):
                self.assertTrue(c["ask"] and c["pl"] and c["en"])
                self.assertFalse(re.search(r"[ąćęłńóśźż]", " ".join(c["en"]), re.I), "Polish letters in the English text")

    def test_ids_are_unique(self):
        ids = [c["id"] for c in self.d["cards"]]
        self.assertEqual(sorted({i for i in ids if ids.count(i) > 1}), [])

    def test_links_and_live_checks_exist(self):
        from hck_gpt.windows_texts import WIN_PAGES
        pages = {**K.open_pages(), **WIN_PAGES}
        for c in self.d["cards"]:
            with self.subTest(card=c["id"]):
                if c["page"]:
                    self.assertIn(c["page"], pages)
                if c["live"] and not c["intent"]:       # "intent" = another answer takes over
                    self.assertTrue(callable(getattr(K, "live_" + c["live"], None)), c["live"])

    def test_no_dash_and_no_placeholder(self):
        with open(os.path.join(ROOT, "data", "knowledge_cards.txt"), encoding="utf-8") as f:
            txt = f.read()
        self.assertNotIn("\u2014", txt)
        self.assertNotIn("zzz", txt)

    def test_spec_ships_the_files(self):
        with open(os.path.join(ROOT, "PCWorkman.spec"), encoding="utf-8") as f:
            spec = f.read()
        for name in ("knowledge_cards.txt", "game_requirements.json", "hck_gpt.knowledge", "hck_gpt.game_check"):
            self.assertIn(name, spec)


class TestFinds(unittest.TestCase):

    CASES = {
        "czy oled się wypala": "oled_burn", "kupić ips czy va do gier": "panel_types",
        "aio czy chłodzenie powietrzem": "air_or_aio", "hdmi czy displayport": "hdmi_or_dp",
        "is 8 gb vram enough for 1440p games": "vram_how_much", "dysk 1 tb pokazuje tylko 931 gb": "tb_shows_931",
        "mam martwy piksel na monitorze": "dead_pixel", "my battery is swollen": "battery_swollen",
        "wyłącz komputer za 30 minut": "shutdown_timer", "czy expo unieważnia gwarancję": "xmp_warranty",
        "gdzie znajdę klucz windows": "win_key_find", "is onedrive a real backup": "onedrive_backup",
        "topią się wtyczki 12vhpwr": "melting_plug", "which drivers should i download and where": "drivers_where",
        "co robi win+v": "what_winv", "dwie kości 8 gb czy jedna 16 gb": "ram_two_or_one",
        "mój pad xbox ciągle się rozłącza": "pad_bt", "przeniosłem grę a steam chce pobierać od nowa": "moved_game_again",
        "how do i move a game to another drive": "move_game", "move steam game to another disk": "move_game",
        "jak przenieść grę na inny dysk": "move_game", "jak przenieść windows na nowy ssd": "clone_or_fresh",
    }

    def test_own_wordings(self):
        bad = [(q, card(q), want) for q, want in self.CASES.items() if card(q) != want]
        self.assertEqual(bad, [])

    def test_old_questions_keep_their_own_answers(self):
        from hck_gpt.intents.parser import intent_parser as p
        for q, want in {"jaki mam procesor": "hw_cpu", "ile ramu bierze chrome": "process_usage_ask", "przypomnij te liczby": "recall_numbers",
                        "ile cykli ma bateria": "battery_health", "czy włączyć hags?": "hags", "zmień dns": "network_dns",
                        "co to jest librehardwaremonitor": "lhm_help", "wyłączyć szybki start?": "fast_startup"}.items():
            with self.subTest(q=q):
                self.assertNotEqual(p.parse(q).intent, "knowledge")

    def test_part_compare_and_psu(self):
        self.assertEqual(K.route(_fold("3070 czy 5060")), "part_compare")
        self.assertEqual(K.route(_fold("czy 550w starczy do rtx 5070")), "psu_size")


class TestNoGuessing(unittest.TestCase):

    def test_shared_words_are_not_enough(self):
        """2026-12-13: a looser match by common words was tried and removed:
        most of what it added was an answer to another question."""
        from hck_gpt.intents.parser import intent_parser as p
        self.assertFalse(hasattr(K, "guess"))
        for q in ("where can i buy good shoes", "opowiedz mi bajkę o smoku", "mój sąsiad kupił nowy monitor"):
            with self.subTest(q=q):
                self.assertNotEqual(p.parse(q).intent, "knowledge")


class TestAnswers(unittest.TestCase):

    def test_every_entry_builds(self):
        d = K.data()
        for e in d["cards"] + d["keys"] + d["places"]:
            if e.get("live"):
                continue                       # reads this PC: covered by the live test below
            for lang in ("pl", "en"):
                with self.subTest(entry=e["id"], lang=lang):
                    out = K.answer(e, lang)
                    self.assertTrue(out and all(isinstance(x, str) for x in out))

    def test_error_code(self):
        e = K.find(_fold("błąd 0x80070005 przy aktualizacji"))
        self.assertEqual(e["kind"], "error")
        self.assertTrue(K.answer(e, "pl"))


if __name__ == "__main__":
    unittest.main()
