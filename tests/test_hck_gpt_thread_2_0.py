"""hck_GPT follows a topic over short messages (hck_gpt/thread.py) and answers
the questions of the real chat log (intents/everyday6_rules.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from hck_gpt.thread import FIX, NEXT, PAGE, PLAIN, Thread, closest, family, fold  # noqa: E402


def opened(q, intent, *lines):
    t = Thread()
    t.after(q, intent, list(lines) or ["hck_GPT: x 40%"])
    return t


class TestScraps(unittest.TestCase):
    """A scrap becomes the full question it stands for."""

    CASES = (
        ("ile ramu bierze opera?", "process_usage", "a discord?", "ile ramu bierze discord.exe?"),
        ("jaka temperatura karty?", "temperature", "a procesora?", "jaka temperatura procesora?"),
        ("jaka temperatura procesora?", "temperature", "a wczoraj?", "jaka była temperatura procesora wczoraj?"),
        ("w co grałem w tym tygodniu?", "history_games", "a wczoraj?", "w co grałem wczoraj?"),
        ("co robił komputer wczoraj?", "history_window", "a w poniedziałek?", "co robił komputer w poniedzialek?"),
        ("czy rtx 4070 wejdzie na moją płytę?", "upgrade_compat", "a 4060?", "czy rtx 4060 wejdzie na moją płytę?"),
        ("czy rtx 4070 wejdzie na moją płytę?", "upgrade_compat", "a zasilacz wystarczy?", "jaki zasilacz do rtx 4070?"),
        ("ile mam wolnego na dysku?", "free_space", "a na D?", "ile wolnego miejsca na dysku d?"),
        ("w co grałem wczoraj?", "history_games", "która najbardziej grzeje?", "która gra najbardziej grzeje?"),
        ("co ulepszyć?", "upgrade_advice", "a karta?", "czy warto wymienić kartę graficzną?"),
        ("co startuje z windows?", "startup_check", "które wyłączyć?", "co mogę wyłączyć z autostartu?"),
    )

    def test_one_thing_changed(self):
        for q, intent, scrap, want in self.CASES:
            with self.subTest(scrap=scrap):
                got = opened(q, intent).before(scrap, "pl")
                self.assertIsNotNone(got)
                self.assertEqual(got[0], "ask")
                self.assertEqual(fold(got[1]), fold(want))

    def test_a_full_question_is_left_alone(self):
        t = opened("jaka temperatura karty?", "temperature")
        for q in ("jaki mam procesor?", "ile kosztuje prąd?", "co to jest svchost.exe?", "czy mam wirusa?",
                  "otwórz menedżer zadań", "dlaczego mój komputer jest taki wolny dzisiaj?", "dzięki", "hej"):
            with self.subTest(q=q):
                self.assertIsNone(t.before(q, "pl"))

    def test_nothing_without_a_topic(self):
        for q in ("a discord?", "czemu?", "tak", "pokaż", "co jeszcze?"):
            self.assertIsNone(Thread().before(q, "pl"), q)

    def test_an_old_topic_is_closed(self):
        t = opened("jaka temperatura karty?", "temperature")
        t.ts -= 3600
        self.assertIsNone(t.before("a wczoraj?", "pl"))

    def test_yes_takes_what_the_last_answer_offered(self):
        t = opened("czy mam wirusa?", "virus_check", "hck_GPT: Czysto.")
        rows = t.before("na pewno?", "pl")[1]
        t.said(rows)
        self.assertEqual(t.before("tak", "pl"), ("ask", "jak zrobić pełny skan"))

    def test_yes_with_nothing_offered_shows_what_is_next(self):
        kind, rows = opened("ile mam ramu?", "hw_ram", "hck_GPT: 16 GB.").before("tak", "pl")
        self.assertEqual(kind, "say")
        self.assertGreater(len(rows), 1)

    def test_yes_to_a_question_of_the_engine_stays_with_the_engine(self):
        self.assertIsNone(opened("wolny", "why_slow", "hck_GPT: Kiedy zwalnia, w grze?").before("tak", "pl"))

    def test_price_is_never_made_up(self):
        for lang, q in (("pl", "ile to kosztuje?"), ("en", "how much is it?")):
            kind, rows = opened("co ulepszyć?", "upgrade_advice").before(q, lang)
            self.assertEqual(kind, "say")
            self.assertNotRegex(" ".join(rows), r"\d+ ?(zł|pln|usd|\$|€)")

    def test_a_chat_word_does_not_close_the_topic(self):
        t = opened("jaka temperatura karty?", "temperature")
        t.after("dzięki", "thanks", ["hck_GPT: :)"])
        self.assertEqual(t.intent, "temperature")

    def test_did_you_mean(self):
        self.assertEqual(closest("wolnego miejsca zostalo ile dyskowo", "pl"), "Ile wolnego miejsca na dysku?")
        self.assertEqual(closest("qwzx plorkt", "pl"), "")


class TestTables(unittest.TestCase):
    def test_every_family_has_next_steps(self):
        for fam in NEXT:
            self.assertIn(fam, PAGE.keys() | {"gamerun", "net"}, fam)
            for pl, en in NEXT[fam]:
                self.assertTrue(pl and en and pl != en, (pl, en))

    def test_every_page_link_opens_something(self):
        src = Path(__file__).resolve().parent.parent.joinpath("hck_gpt")
        text = "".join(p.read_text(encoding="utf-8") for p in src.glob("responses/*.py"))
        for fam, page in PAGE.items():
            self.assertIn(f"[-> {page}]", text, fam)

    def test_every_suggestion_gets_a_real_answer(self):
        """The chips, "co z tym zrobić?" and "did you mean" never lead to
        "I do not understand"."""
        from hck_gpt import thread as th
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        pairs = {x for group in NEXT.values() for x in group} | set(FIX.values()) | set(th._KNOWN)
        for pair in sorted(pairs):
            for q in pair:
                r = p.parse(q)
                self.assertNotIn(r.intent, ("unknown", ""), q)
                self.assertGreaterEqual(r.confidence, 0.5, q)


class TestEveryday6(unittest.TestCase):
    def test_real_questions(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        for q, want in (
                ("mam już librehardwaremonitor", "lhm_status"), ("ile godzin działa komputer", "uptime"),
                ("how long has my pc been on", "uptime"), ("co robił komputer dzisiaj", "history_window"),
                ("jak zwiększyć fps", "fps_up"), ("how do i get more fps", "fps_up"),
                ("jak wyciszyć wentylatory", "fan_quiet"), ("jak obniżyć temperaturę", "cooling_advice"),
                ("czy warto włączyć xmp", "xmp_check"), ("zrób pełny skan antywirusem", "defender_scan"),
                ("czy warto wymienić procesor", "part_verdict"), ("ram at 91%, what should I close?", "closable_apps"),
                ("co dzisiaj gramy", "game_suggest"), ("gpu co to", "what_is_part"),
                ("will a 5800X3D work on my board?", "upgrade_compat"),
                ("jaka była temperatura karty wczoraj?", "history_window"),
                ("która gra najbardziej grzeje?", "game_hardware_stress"),
                ("co to jest wąskie gardło", "bottleneck"), ("jaki mam komputer?", "hw_all"),
                ("jaki mam laptop", "hw_all"), ("what pc do i have", "hw_all"), ("jaki mam monitor?", "refresh_rate"),
                ("ile hz ma mój monitor", "refresh_rate"), ("jaką mam pamięć", "hw_ram"),
                ("jak otworzyć rejestr?", "knowledge"), ("jaka jest prędkość mojej pamięci?", "ram_speed"),
                ("Czy GPU ma wystarczająco dużo VRAM-u?", "vram_check")):
            with self.subTest(q=q):
                self.assertEqual(p.parse(q).intent, want)

    def test_every_rule_has_an_answer(self):
        from hck_gpt.intents.everyday6_rules import RULES
        from hck_gpt.responses.builder import ResponseBuilder
        for intent, _rx in RULES:
            self.assertTrue(hasattr(ResponseBuilder, f"_resp_{intent}"), intent)

    def test_a_processor_named_without_its_family(self):
        from core.hardware_compat import identify_cpu
        self.assertIn("5800x3d", str(identify_cpu("will a 5800X3D work")).lower())
        self.assertIsNone(identify_cpu("rx 5700xt"))

    def test_settings_path_is_not_a_run_command(self):
        from hck_gpt import knowledge
        for e in getattr(knowledge, "ENTRIES", []):
            self.assertNotIn("> Win+", str(e.get("path", "")))


class TestProcessLinks(unittest.TestCase):
    def test_the_underline_sits_on_the_name(self):
        """Badges and emoji above a line moved the link to the left."""
        import tkinter as tk
        from types import SimpleNamespace
        from hck_gpt.panel import HCKGPTPanel
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        try:
            root.withdraw()
            log = tk.Text(root)
            log.insert("end", "\U0001F4AC tip\n")
            for name in ("svchost.exe", "opera.exe"):
                log.window_create("end", window=tk.Label(log, text="USER"))
                log.insert("end", f" czy mogę zamknąć {name}?\n")
            HCKGPTPanel._bind_process_tooltips(SimpleNamespace(
                log=log, _process_card=None, _open_process=None))
            marked = [log.get(*log.tag_ranges(t)[:2]) for t in log.tag_names() if t.startswith("process_")]
            self.assertEqual(sorted(marked), ["opera.exe", "svchost.exe"])
        finally:
            root.destroy()


if __name__ == "__main__":
    unittest.main()
