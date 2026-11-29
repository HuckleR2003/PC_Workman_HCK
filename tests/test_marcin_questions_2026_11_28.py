"""tests.test_marcin_questions_2026_11_28

21 of the 96 questions in Marcin's own chat log (22-27.11.2026) got
"I did not recognise the question". Each one must now reach an answer.
The parser only: nothing here builds an answer or runs an action.
"""
import unittest


CASES = [
    ("czy coś jeszcze do wyłączenia?", "startup_cleanup"),
    ("czy mam coś do wyłączenia?", "startup_cleanup"),
    ("co wyłączyć", "startup_cleanup"),
    ("co wyłączyć w tle?", "closable_apps"),
    ("czy znasz mój komputer?", "ai_context"),
    ("czy poznałeś już mój komputer?", "ai_context"),
    ("czy znasz mój okmputer?", "ai_context"),
    ("chciałbym zgłosić błąd", "report_bug"),
    ("czy moge zglosic blad?", "report_bug"),
    ("feedback", "report_bug"),
    ("zglos problem", "report_bug"),
    ("sieć", "network_check"),
    ("zacina mi neta", "network_slow"),
    ("jak zrobić testy obciążenia", "feature_info"),
    ("czy są testy obciążeń?", "feature_info"),
    ("czym jest hck gpt", "about_assistant"),
    ("czym jesteś?", "about_assistant"),
    ("z kim gadam?", "about_assistant"),
    ("gdzie są zmiany", "undo_help"),
]


class TestMarcinsMissedQuestions(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        from hck_gpt.intents.parser import IntentParser
        cls.p = IntentParser()

    def test_each_reaches_its_answer(self):
        for q, want in CASES:
            with self.subTest(q=q):
                self.assertEqual(self.p.parse(q).intent, want)

    def test_report_bug_has_an_answer(self):
        from hck_gpt.responses.builder import ResponseBuilder
        self.assertTrue(hasattr(ResponseBuilder, "_resp_report_bug"))

    def test_load_tests_find_the_stability_feature(self):
        from hck_gpt.intents.insight_rules import fold
        from hck_gpt.responses.r_features import find_feature
        self.assertEqual(find_feature(fold("jak zrobić testy obciążenia"))["id"], "stability")

    def test_specific_startup_question_is_not_swallowed(self):
        """"wyłącz opera" names a program: still the per-program card."""
        self.assertEqual(self.p.parse("wyłącz opera").intent, "startup_disable_ask")


if __name__ == "__main__":
    unittest.main()
