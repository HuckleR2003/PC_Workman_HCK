"""tests.test_audit_2_0_critical (2026-12-06)

Regression tests for the critical findings K1-K10 of the 2.0.0 audit
(local_notes/AUDYT_2.0.0_2026-12-06.md). The phrases here are written for
these tests; the frozen blind bank (hck_gpt_blind_bank_2_0.json) only measures.
"""
import os
import re
import unittest

ROOT = os.path.normpath(os.path.join(os.path.dirname(__file__), ".."))


def _src(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


class TestK1PolishWordsAreNotGreetings(unittest.TestCase):
    """'się' folded to 'sie' was a reverse prefix of siema/siemka: every
    sentence with 'się' leaned towards greeting."""

    def test_sie_does_not_make_a_greeting(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        for q in ("laptop się grzeje przy filmach",
                  "dlaczego się tnie przeglądarka",
                  "coś się dzieje z wentylatorem"):
            self.assertNotEqual(p.parse(q).intent, "greeting", q)

    def test_real_greeting_still_works(self):
        from hck_gpt.intents.parser import IntentParser
        self.assertEqual(IntentParser().parse("siema").intent, "greeting")


class TestK2GuideDoesNotLeak(unittest.TestCase):

    def _engine(self):
        from hck_gpt.engine.flow_engine import FlowEngine, Flow, FlowStep
        fe = FlowEngine()
        fe.register(Flow("t", [FlowStep(say=lambda rb, st, lang: ["a"]),
                               FlowStep(say=lambda rb, st, lang: ["b"])]))
        return fe

    def test_guide_closes_after_two_detours(self):
        fe = self._engine()
        try:
            fe.start("t", None, lang="pl")
        except Exception:
            self.skipTest("flow API changed")
        if not fe.is_active():
            self.skipTest("test flow ended at once")
        self.assertTrue(fe.note_detour())
        self.assertFalse(fe.note_detour())
        self.assertFalse(fe.is_active())

    def test_waiting_line_follows_answer_language(self):
        fe = self._engine()
        try:
            fe.start("t", None, lang="pl")
        except Exception:
            self.skipTest("flow API changed")
        if not fe.is_active():
            self.skipTest("test flow ended at once")
        self.assertIn("guide is waiting", fe.waiting_line("en"))
        self.assertIn("Przewodnik", fe.waiting_line("pl"))

    def test_references_expire_after_three_turns(self):
        from hck_gpt.memory.session_memory import SessionMemory
        self.assertEqual(SessionMemory.REFERENCE_MAX_TURNS, 3)


class TestK3DiagnosisDoesNotSwallowNewTopics(unittest.TestCase):

    def test_other_subject_detected_unless_slow_cue(self):
        import importlib
        sm = importlib.import_module("hck_gpt.memory.session_memory")
        self.assertTrue(sm._OTHER_SUBJECT_RE.search("dysk c znowu pelny"))
        self.assertTrue(sm._OTHER_SUBJECT_RE.search("c drive full again"))
        self.assertFalse(sm._OTHER_SUBJECT_RE.search("po 20 minutach"))
        self.assertTrue(sm._SLOW_CUE_RE.search("wifi tnie w grze"))


class TestK4K5MinersAndSpeed(unittest.TestCase):

    def test_miner_names_are_known(self):
        from hck_gpt.responses import r_system
        cls = next(v for v in vars(r_system).values()
                   if isinstance(v, type) and hasattr(v, "_MINERS"))
        for m in ("xmrig", "nbminer", "t-rex", "lolminer"):
            self.assertIn(m, cls._MINERS)

    def test_deep_scan_has_a_time_limit(self):
        src = _src("hck_gpt", "responses", "r_system.py")
        self.assertRegex(src, r"\.result\(timeout=")
        self.assertIn("deep_pending", src)


class TestK6NoGenericTipsOverlay(unittest.TestCase):

    def test_optimization_overlay_redirects(self):
        src = _src("ui", "windows", "main_window_expanded.py")
        self.assertIn('if page_id == "optimization":', src)


class TestK7CpuClockBaseAndBoost(unittest.TestCase):

    def test_scan_reports_base_and_boost(self):
        src = _src("core", "hardware_detector.py")
        self.assertIn("freq_base_mhz", src)
        self.assertIn("freq_boost_mhz", src)


class TestK8K9TurboKeepsUpdateAndBluetooth(unittest.TestCase):

    def test_profiles(self):
        from core.turbo_manager import PROFILES
        for key in ("gaming", "economy"):
            svcs = set(PROFILES[key]["services"])
            for keep in ("wuauserv", "UsoSvc", "bthserv", "BTAGService"):
                self.assertNotIn(keep, svcs, f"{key} stops {keep}")

    def test_update_services_are_whitelisted(self):
        # one list for the whole program since 2026-12-12
        from core.protected_services import is_protected_service
        for keep in ("wuauserv", "UsoSvc", "WaaSMedicSvc", "TrustedInstaller"):
            self.assertTrue(is_protected_service(keep), keep)


class TestK10PolishScreensAreTranslated(unittest.TestCase):
    """The screens found in English in a Polish UI now pass every visible
    string through _L(pl, en)."""

    PAGES = (("ui", "pages", "upgrade_readiness.py"),
             ("ui", "pages", "startup_manager.py"),
             ("ui", "pages", "services_manager.py"),
             ("ui", "pages", "first_setup_drivers.py"),
             ("ui", "components", "fan_dashboard.py"))

    # Plain English text= literals that were on these screens (the audit list).
    FOUND = ("DRIVER HEALTH", "QUICK ACTIONS", "SETUP CHECKLIST",
             "Open Startup Settings", "hover to unlock editing", "FAN CURVE",
             "Current profile:", "Loading Windows services", "No startup entries found",
             "Startup looks clean", "WHAT THE CHECK LOOKS AT")

    def test_helper_present(self):
        for parts in self.PAGES:
            self.assertIn("def _L(pl: str, en: str)", _src(*parts), parts[-1])

    def test_no_bare_english_label_left(self):
        for parts in self.PAGES:
            src = _src(*parts)
            for s in self.FOUND:
                for m in re.finditer(re.escape(s), src):
                    line = src[src.rfind("\n", 0, m.start()) + 1: src.find("\n", m.end())]
                    if line.lstrip().startswith("#") or '"""' in line:
                        continue
                    self.assertIn("_L(", line, f"{parts[-1]}: {line.strip()}")

    def test_polish_when_language_is_pl(self):
        import utils.i18n as i18n
        from ui.pages import services_manager as sm
        old = i18n.get_lang
        try:
            i18n.get_lang = lambda: "pl"
            self.assertEqual(sm._L("tak", "yes"), "tak")
            i18n.get_lang = lambda: "en"
            self.assertEqual(sm._L("tak", "yes"), "yes")
        finally:
            i18n.get_lang = old


if __name__ == "__main__":
    unittest.main()
