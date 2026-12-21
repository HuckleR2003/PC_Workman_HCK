"""hck_GPT, week 3 (list item 24, 2026-12-13): Windows by its names, one answer
about temperatures, drivers, small repairs, and rules that took questions
which were not theirs. Our own phrasings only; none comes from the blind bank
(tests/hck_gpt_blind_bank_2_0.json), and one test keeps it that way."""
import json
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tests import _isolate  # noqa: F401
from core import windows_names as wn
from core import windows_state as ws
from hck_gpt import windows_texts as tx
from hck_gpt.intents import windows_rules as rules
from hck_gpt.intents.parser import IntentParser, ParseResult
from hck_gpt.responses import r_windows as rw

ASKED = {
    "windows_name": ["co to jest sysmain i czy mogę to wyłączyć", "what is DiagTrack", "usługa spooler do czego to",
                     "czy mogę usunąć folder windows.old", "what is hiberfil.sys and why is it so big", "co to jest winsxs",
                     "co znaczy irql not less or equal", "WHEA uncorrectable error co robić", "dpc watchdog violation",
                     "what does critical process died mean", "czy mogę skasować folder SoftwareDistribution", "superfetch",
                     "what is memory compression process", "folder temp można usunąć?", "VIDEO_TDR_FAILURE nvlddmkm.sys",
                     "can I delete the prefetch folder", "niebieski ekran page fault in nonpaged area"],
    "part_temp": ["75 stopni na procesorze to dużo?", "is 83 degrees too hot for a gpu", "dysk ma 52 stopnie, normalne?",
                  "is 45c ok for an ssd", "jaka jest temperatura dysku", "how hot is my graphics card", "ile stopni ma procesor",
                  "od jakiej temperatury zwalnia procesor", "what temperature is too high for a laptop",
                  "60 stopni w spoczynku to normalne?", "moja karta ma 91 stopni, to źle?", "cpu at 88c while rendering, is that bad"],
    "gpu_driver": ["jaki mam sterownik karty graficznej", "which nvidia driver version do I have", "is my gpu driver old",
                   "wersja sterownika nvidii"],
    "driver_rollback": ["how do I roll back a graphics driver", "jak cofnąć sterownik karty", "chcę wrócić do starszego sterownika"],
    "driver_booster": ["czy potrzebuję driver boostera", "jaki program do aktualizacji sterowników polecasz"],
    "bios_version": ["jaką mam wersję biosu", "od kiedy jest mój bios i czy go aktualizować", "what bios version do I have"],
    "windows_security": ["czy defender jest włączony", "czy zapora jest włączona", "is my firewall on", "czy antywirus działa"],
    "safe_banking": ["is this pc safe to bank on", "czy mogę bezpiecznie zalogować się do banku"],
    "defender_scan": ["uruchom skanowanie defenderem", "run a defender scan"],
    "windows_steps": ["opróżnij kosz", "restart my computer", "zrestartuj eksplorator", "zrób punkt przywracania", "empty the recycle bin"],
    "restart_needed": ["czy muszę zrestartować komputer", "jak często restartować komputer", "do I need to reboot", "kiedy ostatnio restartowałem komputer"],
    "slow_shutdown": ["windows długo się wyłącza", "my pc takes forever to shut down"],
    "fix_device": ["nie działa drukarka", "my sound is gone", "bluetooth nie widzi słuchawek", "kamera nie działa w teams",
                   "ekran miga", "usb not recognized", "nie mogę usunąć pliku bo jest używany", "mikrofon nie działa",
                   "windows update się zawiesił", "nie słychać dźwięku", "no audio from my speakers", "słuchawki bluetooth się nie łączą", "my mouse is not working", "printer won't print", "webcam not working"],
    "pc_for_work": ["czy mój komputer wystarczy do nagrywania filmów", "is this pc good enough for photoshop",
                    "czy mój laptop wystarczy do programowania", "can my pc handle video editing", "will blender run on this machine", "czy dam radę streamować na tym komputerze"],
    "program_slow": ["czemu obs tnie", "davinci resolve laguje przy montażu", "chrome wolno otwiera strony",
                     "explorer plików długo się otwiera", "photoshop is so slow"],
    "fps_over_time": ["dlaczego fps spadają po godzinie grania", "after an hour the game starts to stutter"],
    "history_window": ["co się działo wczoraj w nocy", "what happened last night on my pc"],
    "history_games": ["how much did I play this week"],
    "bottleneck": ["will a better gpu help or is my cpu the limit"],
    "stale_apps": ["which apps do I never use"],
    "network_usage": ["który program zużywa najwięcej internetu", "what is using my bandwidth right now"],
    "ram_flush": ["free up some memory"],
    "free_space": ["zwolnij miejsce na dysku"],
}
# close neighbours that belong to somebody else
NOT_OURS = ["ile mam ramu", "jaki mam procesor", "co spowalnia mój komputer", "czy pójdzie mi cyberpunk", "how are my temperatures today",
            "dlaczego karta się grzeje", "wolny internet", "gra laguje", "ile ramu bierze chrome", "zamknij discord", "wyłącz autostart steam",
            "jaka jest pogoda", "dziękuję", "czy conhost.exe jest bezpieczny", "jak dbać o baterię", "dźwięk trzeszczy", "myszka tnie",
            "włącz turbo", "porównaj dziś z wczoraj", "co wyłączyć", "co mam wyłączone w autostarcie", "jaki zasilacz do mojego kompa", "jak wgrać nowy bios", "should i update bios", "czy warto dokupić ssd", "jak wyłączyć aktualizacje windows"]


def _say(intent, text, lang="pl"):
    from hck_gpt.responses.builder import response_builder
    return response_builder.build(ParseResult(intent, .9, raw_text=text), lang=lang) or []


class Routes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p = IntentParser()

    def test_every_question_reaches_its_subject(self):
        wrong = [(q, want, self.p.parse(q).intent) for want, qs in ASKED.items() for q in qs if self.p.parse(q).intent != want]
        self.assertEqual(wrong, [])

    def test_neighbours_stay_where_they_were(self):
        new = {n for n in rules.INTENTS if n not in ("ram_flush", "free_space", "stale_apps", "bottleneck",
                                                     "history_window", "history_games", "restart_check", "ram_enough", "upgrade_feasibility")}
        self.assertEqual([(q, self.p.parse(q).intent) for q in NOT_OURS if self.p.parse(q).intent in new], [])

    def test_why_is_about_the_thing_that_was_named(self):
        """Every "why ... slow" got the check of the whole PC."""
        from hck_gpt.chat_handler import ChatHandler
        h = ChatHandler()
        self.assertIn("Jeden program zwalnia", h.process_message("dlaczego excel tak wolno działa", ui_lang="pl")[0])
        with mock.patch("hck_gpt.responses.builder.response_builder._resp_network_slow", return_value=["net"]):
            self.assertIn("net", h.process_message("czemu internet wolno działa wieczorem", ui_lang="pl")[0])

    def test_games_by_the_week_are_not_todays_split(self):
        from hck_gpt.responses.builder import ResponseBuilder
        self.assertEqual(ResponseBuilder._redirect("gaming_vs_work_time", "Ile grałem w tym tygodniu"), "history_games")

    @unittest.skipUnless(os.path.exists(os.path.join(ROOT, "tests", "hck_gpt_blind_bank_2_0.json")), "the bank is not in this checkout")
    def test_no_question_was_copied_from_the_blind_bank(self):
        with open(os.path.join(ROOT, "tests", "hck_gpt_blind_bank_2_0.json"), encoding="utf-8") as f:
            bank = json.load(f)
        rows = bank if isinstance(bank, list) else bank.get("questions", [])
        theirs = {re.sub(r"\W+", " ", str(x["q"]).lower()).strip() for x in rows}
        ours = {re.sub(r"\W+", " ", q.lower()).strip() for qs in ASKED.values() for q in qs}
        self.assertLess(len(ours & theirs), 4, ours & theirs)          # short everyday ones may meet by chance


class Answers(unittest.TestCase):
    def test_every_name_has_both_languages_and_is_found_by_its_own_name(self):
        for e in wn.NAMES:
            self.assertTrue(all(e["pl"]) and all(e["en"]), e["name"])
            if e["kind"] == "stop":
                self.assertEqual(wn.find(rw._fold(e["name"]))["name"], e["name"])

    def test_folders_nobody_may_delete_say_so(self):
        for word in ("winsxs", "system volume information", "folder installer"):
            e = wn.find(word)
            self.assertRegex(e["pl"][1], r"[Nn]ie usuwaj|[Nn]igdy nie usuwaj")
            self.assertRegex(e["en"][1], r"[Dd]o not delete|[Nn]ever delete")

    def test_degrees(self):
        self.assertEqual([rw.judge_degrees("cpu", d, False) for d in (75, 90, 97)], ["ok", "warm", "hot"])
        self.assertEqual(rw.judge_degrees("cpu", 60, True), "warm")
        self.assertEqual(rw.judge_degrees("hdd", 56, False), "hot")
        self.assertIn("w normie", _say("part_temp", "75 stopni na procesorze to dużo?")[0])
        self.assertIn("too hot", _say("part_temp", "is 95 degrees ok for my gpu", "en")[0])

    def test_the_reading_comes_first_when_that_is_the_question(self):
        with mock.patch.object(rw.WindowsResponses, "_temps_now", return_value={"gpu": 71.0}):
            self.assertIn("71", _say("part_temp", "ile stopni ma karta")[0])
            self.assertNotIn("71", _say("part_temp", "od jakiej temperatury zwalnia karta")[0])

    def test_no_sensor_is_said_and_never_guessed(self):
        with mock.patch.object(rw.WindowsResponses, "_temps_now", return_value={}):
            text = " ".join(_say("part_temp", "ile stopni ma procesor"))
        self.assertIn("nie zmierzę", text)
        self.assertNotIn("sprawdź za chwilę", text)

    def test_security_tells_what_windows_tells(self):
        for av, fw, word in (("on", "on", None), ("on", "off", "Zapora jest wyłączona"), ("off", "on", "Ochrona przed wirusami nie działa")):
            with mock.patch.object(ws, "security", return_value={"antivirus": av, "firewall": fw}):
                text = " ".join(_say("windows_security", "czy zapora działa"))
                bank = " ".join(_say("safe_banking", "czy mogę bezpiecznie wejść do banku"))
            self.assertEqual("§WARN" in text, word is not None)
            if word:
                self.assertIn(word, text)
            self.assertEqual("Podstawy są w porządku" in bank, word is None)
            self.assertIn("Gwarancji nie dam", bank)

    def test_restart(self):
        with mock.patch.object(ws, "restart_waiting", return_value=True):
            self.assertIn("Tak", _say("restart_needed", "czy muszę zrestartować")[0])
        with mock.patch.object(ws, "restart_waiting", return_value=False), mock.patch("psutil.boot_time", return_value=__import__("time").time() - 3600):
            self.assertIn("Nie musisz", _say("restart_needed", "czy muszę zrestartować")[0])

    def test_a_blocked_microphone_is_named_first(self):
        with mock.patch.object(ws, "allowed", return_value=False):
            self.assertIn("nie daje programom dostępu", _say("fix_device", "mikrofon nie działa")[1])
        with mock.patch.object(ws, "allowed", return_value=True):
            self.assertNotIn("§WARN", " ".join(_say("fix_device", "mikrofon nie działa")))

    def test_the_right_steps_for_the_right_device(self):
        for q, first in (("nie działa drukarka", "Drukarka"), ("ekran miga", "Ekran"), ("nie ma dźwięku", "Nie ma dźwięku"),
                         ("pendrive nie działa", "Komputer nie widzi"), ("nie mogę usunąć pliku", "Plik jest")):
            self.assertIn(first, _say("fix_device", q)[0], q)

    def test_enough_for_the_work(self):
        mem = mock.Mock(total=8 * 1024 ** 3, percent=50)
        with mock.patch("psutil.virtual_memory", return_value=mem):
            self.assertIn("za mało RAM", _say("pc_for_work", "czy wystarczy do davinci resolve")[0])
            self.assertIn("tak, wystarczy", _say("pc_for_work", "czy wystarczy do excela")[0])

    def test_nothing_is_run_from_an_answer(self):
        with mock.patch("subprocess.Popen") as popen, mock.patch("subprocess.run") as run, mock.patch("os.startfile", create=True) as start:
            for q in ASKED["windows_steps"] + ASKED["defender_scan"]:
                intent = IntentParser().parse(q).intent
                self.assertTrue(_say(intent, q), q)
        for m in (popen, run, start):
            m.assert_not_called()

    def test_both_languages(self):
        pl_letters = re.compile(r"[ąćęłńóśźż]")
        for intent, qs in ASKED.items():
            if intent not in rules.INTENTS or intent in ("history_window", "history_games", "bottleneck", "stale_apps", "network_usage", "free_space"):
                continue
            for q in qs[:2]:
                text = " ".join(_say(intent, q, "en"))
                self.assertTrue(text, q)
                self.assertNotRegex(text, pl_letters, q)
                self.assertNotIn("—", text)


class Links(unittest.TestCase):
    def test_a_path_in_windows_is_not_a_link_to_our_settings(self):
        from hck_gpt.panel import _not_our_settings as no
        for before, after in (("by hand: ", " > System > S"), ("w ", " Windows > Pr"), ("Windows ", " and then"), ("Steam > ", " > Storage")):
            self.assertTrue(no(before, after), before + after)
        self.assertFalse(no("The switch is in ", ", section Au"))
        self.assertFalse(no("Włączysz to w ", "."))

    def test_every_windows_page_opens_something_of_windows(self):
        for name, target in tx.WIN_PAGES.items():
            self.assertRegex(target, r"^(ms-settings:|windowsdefender:|sysdm\.cpl)", name)
        self.assertTrue(set(tx.WIN_PAGES_FOR.values()) <= set(tx.WIN_PAGES))
        self.assertFalse(tx.open_win_page("no such page"))


if __name__ == "__main__":
    unittest.main()
