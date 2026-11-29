"""Marcin's chat on the 1.9.3 build, 22.11.2026: 90 questions, about half
answered "I did not understand" or with the wrong topic. Each one routes
where it belongs now; the answers are built from this PC's data."""
import os
import tempfile
import unittest

from hck_gpt.intents.parser import IntentParser

CASES = {
    "gdzie dowiem się więcej o procesach": "background_overview",
    "czy dużo aplikacji chodzi w tle?": "background_overview",
    "mam wrażenie że za dużo procesów chodzi w tle": "background_overview",
    "co mogę robić w programie?": "app_capabilities",
    "czy komputer jest ok": "pc_status",
    "czy mam podejrzane procesy w tle?": "virus_check",
    "co mi da zainstalowanie na nowo windowsa?": "reinstall_advice",
    "czy by przyspieszyć komputer zainstalować na nowo windowsa?": "reinstall_advice",
    "czy instalować na nowo system?": "reinstall_advice",
    "reinstall systemu": "reinstall_advice",
    "reinstall os": "reinstall_advice",
    "jak przenieść dane przed reinstalacją windowsa": "data_export",
    "czy pójdzie mi windows 12?": "windows_next",
    "jaki mam system?": "os_info",
    "jaką mam aktualizacje windowsa?": "os_info",
    "czy linux będzie lepiej chodził?": "linux_question",
    "czy jest poradnik programu?": "program_tour",
    "czy znajde poradnik programu?": "program_tour",
    "samouczek": "program_tour",
    "przewodnik": "program_tour",
    "guide": "program_tour",
    "wytłumacz mi program": "program_tour",
    "o co chodzi w tym programie?": "program_tour",
    "zacina mi filmy": "video_stutter",
    "przerywa mi filmy": "video_stutter",
    "zacina mi seriale": "video_stutter",
    "z czego najczęściej korzystam?": "usage_top",
    "co najczęściej jest włączone?": "usage_top",
    "w co mógłbym zagrać": "game_suggest",
    "w co gram?": "game_suggest",
    "Co proponujesz zrobić?": "suggest_actions",
    "Czy coś byś naprawił w moim komputerze?": "suggest_actions",
    "czy mogę coś wyłączyć by komputer szybciej chodził?": "suggest_actions",
    "nie wymieniam sprzętu, chodzi o programy": "suggest_actions",
    "co proponujesz wyłączyć z autostartu? lista": "startup_cleanup",
    "oczyścisz mi autostart?": "startup_cleanup",
    "jak cofnąć zmiany": "undo_help",
    "cofnij ostatnią zmianę": "undo_help",
    "co zmieniłeś na moim komputerze": "undo_help",
    "co mam wyłączone w autostarcie": "disabled_list",
    "pokaż historię czatu": "chat_history",
    "wyczyść historię rozmów": "chat_history",
    "gdzie zapisujesz nasze rozmowy?": "chat_history",
    "czy coś byś wymienił w moim komputerze?": "bottleneck",
    "czy mój komputer jest słaby?": "bottleneck",
    "wyłącz opera gx browser assistant": "startup_disable_ask",
    "wyłącz teams": "startup_disable_ask",
    "nie wyłączasz": "startup_disable_ask",
    "jaką mamy datę?": "date_time",
    "nie to": "negative_feedback",
    "źle": "negative_feedback",
    "czym jest Scaling Laws?": "about_scaling_laws",
    "mam wirusa chyba": "virus_check",
    "nie działa mi internet chyba": "network_down",
    "jak przyspieszyć internet": "network_slow",
    "jak moje połączenie": "network_check",
    "mam lagi internetu": "network_check",
    "słuchasz?": "presence",
    "żyjesz?": "presence",
    "co robisz?": "presence",
    "jesteś google?": "about_assistant",
    ":)": "compliment",
    "o, dobrze odpowiedziałeś :)": "compliment",
    "co monitorujesz?": "app_capabilities",
    # untouched, must stay where they were
    "zaktualizuj sterowniki": "driver_status",
    "czy wszystko działa prawidłowo?": "pc_status",
    "zoptymalizuj komputer": "optimize_guide",
    "mam wolny internet": "network_slow",
    "jaką mam wersje?": "version_check",
    "wyłącz nagrywanie": "observe_stop",
}


class RoutingTest(unittest.TestCase):
    def test_every_question_of_the_log(self):
        p = IntentParser()
        wrong = [(q, p.parse(q).intent, want) for q, want in CASES.items() if p.parse(q).intent != want]
        self.assertEqual(wrong, [])


class AnswersTest(unittest.TestCase):
    def test_new_answers_build(self):
        from hck_gpt.responses.builder import ResponseBuilder
        b = ResponseBuilder()
        p = IntentParser()
        for q in ("co mi da zainstalowanie na nowo windowsa?", "czy pójdzie mi windows 12?", "jaki mam system?",
                  "czy linux będzie lepiej chodził?", "czy jest poradnik programu?", "zacina mi filmy",
                  "z czego najczęściej korzystam?", "w co mógłbym zagrać", "czy dużo aplikacji chodzi w tle?",
                  "Co proponujesz zrobić?", "wyłącz teams", "jaką mamy datę?", "nie to", "czym jest Scaling Laws?"):
            r = p.parse(q)
            for lang in ("pl", "en"):
                lines = getattr(b, "_resp_" + r.intent)(r, lang)
                self.assertTrue(lines and lines[0], (q, lang))

    def test_windows_12_is_called_an_estimate(self):
        from hck_gpt.responses.builder import ResponseBuilder
        r = IntentParser().parse("czy pójdzie mi windows 12?")
        text = "\n".join(ResponseBuilder()._resp_windows_next(r, "pl"))
        self.assertIn("szacunek", text)
        self.assertIn("nie jest ogłoszony", text)


class FootprintTest(unittest.TestCase):
    def test_leftovers(self):
        from core.system_footprint import leftovers
        progs = [{"name": "Discord", "publisher": "Discord Inc."}, {"name": "Steam", "publisher": "Valve Corporation"}]
        folders = [("r", "discord"), ("r", "Valve"), ("r", "OldGameStudio"), ("r", "Microsoft"),
                   ("r", "gtk-2.0"), ("r", "Packages"), ("r", "zoom")]
        self.assertEqual(leftovers(folders, progs, {"Zoom.exe"}), ["OldGameStudio"])

    def test_appdata_scan_skips_hidden(self):
        from core.system_footprint import appdata_folders
        d = tempfile.mkdtemp()
        os.makedirs(os.path.join(d, "RealApp"))
        self.assertEqual(appdata_folders([d]), [(d, "RealApp")])

    def test_reinstall_score(self):
        from core.system_footprint import reinstall_score
        fresh = {"programs": 80, "leftovers": [], "windows": {"age_days": 60}, "free_pct": 40}
        old = {"programs": 220, "leftovers": ["x"] * 90, "windows": {"age_days": 1500}, "free_pct": 8}
        self.assertEqual(reinstall_score(fresh)[0], "no")
        self.assertEqual(reinstall_score(old)[0], "yes")

    def test_win11_cpu(self):
        from core.system_footprint import cpu_win11_ok, has_npu
        self.assertTrue(cpu_win11_ok("12th Gen Intel(R) Core(TM) i5-12400F"))
        self.assertFalse(cpu_win11_ok("Intel(R) Core(TM) i7-6700K CPU @ 4.00GHz"))
        self.assertTrue(cpu_win11_ok("AMD Ryzen 5 3600 6-Core Processor"))
        self.assertFalse(cpu_win11_ok("AMD Ryzen 7 1700 Eight-Core Processor"))
        self.assertTrue(has_npu("Intel(R) Core(TM) Ultra 7 155H"))
        self.assertFalse(has_npu("12th Gen Intel(R) Core(TM) i5-12400F"))

    def test_health_part(self):
        from core.health_score import score
        s = score({"findings": [], "footprint": {"programs": 200, "leftovers": ["x"] * 70,
                                                  "windows": {"age_days": 2000}}})
        part = [p for p in s["parts"] if p["key"] == "software"][0]
        self.assertEqual(part["score"], 50)
        self.assertEqual(part["go"], "cleanup")


if __name__ == "__main__":
    unittest.main()
