"""tests.test_hckgpt_k11_k14 (2026-12-07): the four critical hck_GPT bugs
from the 2.0.0 blind check (local_notes/AUDYT_2.0.0_2026-12-06.md).

K11  RAM advice follows the board's own DDR generation (LGA1700 DDR4 board).
K12  An open diagnosis does not swallow other subjects or a new conversation.
K13  Restartable Windows processes are not refused as "protected".
K14  Task Manager display names map to the right exe (Defender, not services).

Every phrasing here is our own; none comes from the blind question bank.
Nothing is ended or changed: the chat never kills processes."""
import unittest
from unittest import mock

from core import hardware_compat as hc
from hck_gpt.intents.parser import ParseResult


def _ddr4_board():
    return hc.make_platform(cpu="Intel Core i5-12400F", board="PRO B760M-E DDR4 (MS-7D48)",
                            gpu="NVIDIA GeForce RTX 3050", ram_speed=3200)


def _ask(handler, text, lang):
    return "\n".join(handler.process_message(text, ui_lang=lang))


class TestK11RamFollowsBoard(unittest.TestCase):

    def setUp(self):
        self.plat = _ddr4_board()
        self.assertEqual(self.plat.get("ram_actual"), "DDR4")

    def test_core_check_and_suggestions_use_ddr4(self):
        v = hc.check_ram_upgrade("", platform=self.plat)
        self.assertIn("DDR4", v["headline"])
        self.assertFalse(any("DDR5" in n for n in v["notes"]), v["notes"])
        self.assertTrue(any("DDR4-3600" in n for n in v["notes"]), v["notes"])
        self.assertEqual(hc.suggest_upgrades(self.plat)["ram"], ["DDR4 3600"])

    def test_chat_never_recommends_ddr5_for_a_ddr4_board(self):
        from hck_gpt.chat_handler import ChatHandler
        with mock.patch.object(hc, "current_platform", lambda force=False: self.plat):
            for text, lang in (("jaką pamięć mam kupić do tego kompa", "pl"),
                               ("chcę dołożyć ramu, co brać", "pl"),
                               ("which ram should i buy for my pc", "en"),
                               ("recommend me some memory sticks", "en")):
                out = _ask(ChatHandler(), text, lang)
                self.assertIn("DDR4", out, text)
                self.assertNotIn("DDR5-6000", out, text)
                self.assertNotIn("DDR4/DDR5", out, text)

    def test_ddr5_on_ddr4_board_names_the_board_not_the_socket(self):
        from hck_gpt.chat_handler import ChatHandler
        with mock.patch.object(hc, "current_platform", lambda force=False: self.plat):
            out = _ask(ChatHandler(), "will ddr5 fit in my motherboard", "en")
        self.assertIn("your board is the DDR4 version", out)


class TestK12DiagnosisStaysOnTopic(unittest.TestCase):

    LEAK = ("adding that detail", "Dopisuję ten szczegół")

    def _leaks(self, out):
        return any(k in out for k in self.LEAK)

    def test_other_subjects_after_a_lag_complaint(self):
        from hck_gpt.chat_handler import ChatHandler
        h = ChatHandler()
        _ask(h, "my laptop lags like crazy", "en")
        for text in ("my wifi is really slow this evening",
                     "where do i find the gaming tab",
                     "the network is soooo slow"):
            self.assertFalse(self._leaks(_ask(h, text, "en")), text)

    def test_short_answer_after_another_topic_starts_nothing_old(self):
        from hck_gpt.chat_handler import ChatHandler
        h = ChatHandler()
        _ask(h, "komp strasznie mi przycina", "pl")
        _ask(h, "jak zmienić język aplikacji", "pl")
        self.assertFalse(self._leaks(_ask(h, "w grze", "pl")))

    def test_short_answers_still_join_right_after_the_question(self):
        from hck_gpt.chat_handler import ChatHandler
        h = ChatHandler()
        _ask(h, "komp strasznie mi przycina", "pl")
        self.assertTrue(self._leaks(_ask(h, "w grze", "pl")))
        self.assertTrue(self._leaks(_ask(h, "po jakichś 15 minutach", "pl")))

    def test_a_new_conversation_drops_the_old_frame(self):
        from hck_gpt.chat_handler import ChatHandler
        _ask(ChatHandler(), "my game stutters a lot", "en")
        out = _ask(ChatHandler(), "in a game", "en")
        self.assertFalse(self._leaks(out))

    def test_slow_wifi_routes_to_the_network_check(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        for text in ("my wifi is super slow", "slow internet all day", "the connection is crawling"):
            self.assertEqual(p.parse(text).intent, "network_slow", text)


class TestK13K14ProcessAnswers(unittest.TestCase):

    def setUp(self):
        from hck_gpt.responses.builder import ResponseBuilder
        self.b = ResponseBuilder()

    def _kill(self, text, lang="en"):
        r = ParseResult(intent="process_kill", confidence=1.0, entities={}, raw_text=text)
        return "\n".join(self.b._resp_process_kill(r, lang))

    def test_restartable_windows_processes_get_a_yes(self):
        for text, exe in (("can i close runtime broker", "runtimebroker.exe"),
                          ("is it safe to end explorer.exe", "explorer.exe"),
                          ("can i kill the com surrogate", "dllhost.exe")):
            out = self._kill(text)
            self.assertIn(f"Yes, you can end {exe}", out, text)
            self.assertNotIn("sign you out", out, text)

    def test_polish_display_name_of_explorer(self):
        out = self._kill("czy mogę zakończyć eksplorator windows", "pl")
        self.assertIn("explorer.exe możesz zakończyć", out)

    def test_truly_critical_ones_stay_refused(self):
        for text in ("can i close lsass.exe", "can i end csrss.exe", "can i kill the service host"):
            self.assertIn("Do not close", self._kill(text), text)

    def test_antimalware_service_executable_is_defender(self):
        from hck_gpt.responses.r_system import SystemResponses
        for text in ("antimalware service executable eats my cpu",
                     "co robi antimalware service executable",
                     "windows defender process"):
            self.assertEqual(SystemResponses._running_named(text.lower()), "msmpeng.exe", text)
        out = self._kill("can i end antimalware service executable")
        self.assertIn("Microsoft Defender", out)
        self.assertNotIn("services.exe", out)

    def test_the_word_service_alone_is_not_services_exe(self):
        from hck_gpt.responses.r_system import SystemResponses
        self.assertNotEqual(SystemResponses._running_named("this update service is weird"), "services.exe")


if __name__ == "__main__":
    unittest.main()
