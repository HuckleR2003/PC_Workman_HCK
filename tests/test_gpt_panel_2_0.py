"""The chat panel and the settings groups (2026-12-19).

Ready questions get real answers, answers are short first, the chat stands
beside the page and leaves the window as it found it, and a setting in a
closed group is still found by the search.
"""
import os
import re
import sys
import tkinter as tk
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from hck_gpt import topics
from hck_gpt.answer_shape import MOST, shape
from ui.windows import chat_dock


class TestTopics(unittest.TestCase):
    def test_every_question_has_an_answer(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        for lang in ("pl", "en"):
            for _i, _ic, _ac, _t, qs in topics.topics(lang):
                for q in qs:
                    self.assertNotIn(p.parse(q).intent, ("", None, "unknown"), q)

    def test_both_languages_and_no_repeats(self):
        for lang in ("pl", "en"):
            qs = [q for t in topics.topics(lang) for q in t[4]]
            self.assertEqual(len(qs), len(set(qs)))
            self.assertTrue(all(t[4] for t in topics.topics(lang)))
            self.assertFalse([q for q in qs if len(q) > 48], "fits its row")

    def test_typing_brings_the_close_ones(self):
        self.assertIn("temperat", " ".join(topics.closest("temperat", "pl")).lower())
        self.assertEqual(topics.closest("czy", "pl"), [])
        self.assertEqual(topics.closest("", "en"), [])
        self.assertLessEqual(len(topics.closest("how do i clean disk", "en", 3)), 3)

    def test_help_is_one_screen(self):
        for lang in ("pl", "en"):
            h = topics.help_lines(lang)
            self.assertLessEqual(len(h), 6)
            self.assertIn({"pl": "O co zapytać?", "en": "What can I ask?"}[lang], " ".join(h))


class TestShape(unittest.TestCase):
    def test_short_answers_stay_whole(self):
        a = ["hck_GPT: one", "  two", "", "  three"]
        self.assertEqual((shape(a).head, shape(a).rest), (a, []))

    def test_long_ones_fold_and_lose_nothing(self):
        a = [f"  line {n}" for n in range(30)]
        s = shape(a)
        self.assertLessEqual(len(s.head), MOST)
        self.assertEqual(s.head + s.rest, a)
        self.assertEqual(shape(a, whole=True).rest, [])

    def test_a_question_is_never_hidden(self):
        for last in ("  Wpisz 'tak', aby potwierdzić.", "  Type 'yes' to confirm."):
            self.assertEqual(shape([f"  line {n}" for n in range(30)] + [last]).rest, [], last)


class TestDockNumbers(unittest.TestCase):
    def test_the_window_grows_when_there_is_room(self):
        p = chat_dock.plan(1300, 0, 1920, 600, 440, 988, 1250, False)
        self.assertEqual((p["grown"], p["x"], p["beside"]), (440, 180, True))

    def test_maximized_gives_its_right_part(self):
        p = chat_dock.plan(1920, 0, 1920, 0, 440, 988, 1870, True)
        self.assertEqual((p["grown"], p["beside"]), (0, True))

    def test_a_small_screen_is_never_left(self):
        p = chat_dock.plan(1300, 0, 1366, 40, 440, 988, 1250, False)
        self.assertLessEqual(p["x"] + 1300 + p["grown"], 1366)
        self.assertFalse(p["beside"])

    def test_second_monitor_on_the_left(self):
        p = chat_dock.plan(1300, -1920, 0, -1500, 440, 988, 1250, False)
        self.assertGreaterEqual(p["x"], -1920)
        self.assertLessEqual(p["x"] + 1740, 0)


class TestLinks(unittest.TestCase):
    def test_names_follow_the_language(self):
        from hck_gpt.panel_view import LINK_NAMES, link_text
        for name, pl in LINK_NAMES.items():
            self.assertTrue(link_text(name, "pl").startswith(pl), name)
            self.assertTrue(link_text(name, "en").endswith("\u00a0›"), name)
            self.assertNotIn(" ›", link_text(name, "pl"))        # the sign does not wrap alone


class TestHelpRoutes(unittest.TestCase):
    def test_help_is_short_and_the_list_is_there(self):
        from hck_gpt.chat_handler import ChatHandler
        h = ChatHandler()
        for lang, word, whole in (("pl", "pomoc", "wszystkie komendy"), ("en", "help", "all commands")):
            self.assertEqual(h.process_message(word, ui_lang=lang), topics.help_lines(lang))
            out = h.process_message(whole, ui_lang=lang)
            self.assertGreater(len(out), 20)
            self.assertFalse([x for x in out if "<- " in x or x.startswith("━")])


class TestOptimizationChoice(unittest.TestCase):
    """The button "Optimization": pick a method, or take the whole guide."""

    def chat(self):
        from hck_gpt.chat_handler import ChatHandler
        return ChatHandler()

    def test_the_choice_and_what_is_under_it(self):
        from hck_gpt import optimize_menu as om
        from hck_gpt.engine.flow_engine import flow_engine
        h = self.chat()
        for n, lang in enumerate(("pl", "en")):
            for said in (("Optymalizacja", "Optimization")[n], ("metody optymalizacji", "optimization methods")[n]):
                self.assertIn(om.MARK, h.process_message(said, ui_lang=lang), said)
            chips = [c[2] for c in h.suggestions()]
            self.assertEqual(chips, [om.ALL_STEPS[n], om.MORE[n]])
            self.assertEqual(h.process_message(om.MORE[n], ui_lang=lang), om.more_lines(lang))
            out = " ".join(h.process_message(om.ALL_STEPS[n], ui_lang=lang))
            self.assertIn("1/", out)
            flow_engine.abort()

    def test_tell_me_more_elsewhere_is_not_about_guides(self):
        from hck_gpt import optimize_menu as om
        h = self.chat()
        h.process_message("Optymalizacja", ui_lang="pl")
        h.process_message("ile mam ramu", ui_lang="pl")
        self.assertNotEqual(h.process_message("powiedz mi więcej", ui_lang="pl"), om.more_lines("pl"))

    def test_ram_first_and_every_card_leads_somewhere(self):
        from hck_gpt import optimize_menu as om
        from hck_gpt.panel_view import LINK_NAMES
        from ui.components import app_icons, banner_tile
        src = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ui", "windows",
                                "main_window_expanded.py"), encoding="utf-8").read()
        for lang in ("pl", "en"):
            rows = om.methods(lang)
            self.assertEqual(rows[0][0], "ram")
            for _i, icon, _c, art, go, name, line in rows:
                self.assertIn(icon, app_icons.DRAW)
                self.assertIn(art, banner_tile.MOTIFS)
                self.assertIn(go, LINK_NAMES)
                self.assertTrue(name and line)
        for go in [r[4] for r in om.methods("pl", live=False)] + ["Step guides", *om.STRONGEST]:
            self.assertIn(f'"{go}"', src, go)


class TestTheBar(unittest.TestCase):
    """Questions are picked on a screen of their own: one way back, one line."""

    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)
        self.root.geometry("1200x700+0+0")
        from hck_gpt.panel import HCKGPTPanel
        self.g = HCKGPTPanel(self.root, 1200, 34, 320, 480)
        self.root.update()

    def shown(self):
        g = self.g
        return {n for n, b in (("talk", g._talk_btn), ("topics", g._topics_btn), ("back", g._back_btn), ("wide", g.expand_btn),
                               *g._acts.items()) if b.winfo_manager()}

    def test_topics_only_after_the_question_button(self):
        g = self.g
        self.assertEqual(self.shown(), {"talk", "topics", "wide", "optimize", "services", "today", "record"})
        self.assertIsNone(g._topics_view)
        g._topics_btn.command()
        self.root.update()
        self.assertEqual(self.shown(), {"back"})
        self.assertTrue(g._topics_view.row.winfo_manager())
        ys = {c.winfo_y() for c in g._topics_view.row.winfo_children()}
        self.assertEqual(ys, {0})
        g._back_btn.command()
        self.assertEqual(self.shown(), {"talk", "topics", "wide", "optimize", "services", "today", "record"})
        self.assertFalse(g._topics_view.row.winfo_manager())

    def test_two_words_without_icons(self):
        self.assertEqual([self.g._acts[k].name for k in ("services", "today")], ["", ""])

    def test_one_line_also_in_a_narrow_place(self):
        from ui.components.gpt_bar import BarButton, OneLine
        row = OneLine(self.root)
        kids = [BarButton(row, "ram", f"a longer word {n}") for n in range(8)]
        kids[2].set(on=True)
        row.lay(420)
        self.assertEqual([c.words for c in kids], [n == 2 for n in range(8)])
        self.assertLessEqual(sum(c.wish() + row.gap for c in kids), 420)
        row.lay(2000)
        self.assertTrue(all(c.words for c in kids))


class TestSettingsGroups(unittest.TestCase):
    def setUp(self):
        from ui.pages import settings_page as sp
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        self.sp, self.kept = sp, {}
        for p in (mock.patch.object(sp, "_load_settings", lambda: dict(self.kept)),
                  mock.patch.object(sp, "_save_settings", lambda d: self.kept.update(d))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.root.destroy)

    def page(self):
        p = self.sp.SettingsPage(self.root)
        p.frame.pack(fill="both", expand=True)
        self.root.update()
        return p

    def test_groups_open_one_by_one_and_stay(self):
        p = self.page()
        self.assertEqual(set(p.folds), {"advanced", "data", "gpt", "toasts"})
        self.assertFalse([k for k, f in p.folds.items() if f.opened])
        p.folds["gpt"].flip()
        p.folds["data"].flip()
        self.assertEqual(self.kept["settings_open"], ["gpt", "data"])
        p.frame.destroy()
        q = self.page()
        self.assertEqual({k for k, f in q.folds.items() if f.opened}, {"gpt", "data"})
        q.folds["gpt"].flip()
        self.assertEqual(self.kept["settings_open"], ["data"])

    def test_the_search_opens_the_group(self):
        from ui.components.fold import reveal
        p = self.page()
        hidden = [w for w in self.rows(p.folds["advanced"].body)]
        self.assertGreaterEqual(len(hidden), 4)
        self.assertTrue(reveal(hidden[-1]))
        self.assertTrue(p.folds["advanced"].opened)
        self.assertFalse(reveal(hidden[-1]))

    def rows(self, w):
        for c in w.winfo_children():
            if isinstance(getattr(c, "find", None), tuple):
                yield c
            yield from self.rows(c)

    def test_what_is_used_most_is_in_view(self):
        from utils.i18n import get_lang
        p = self.page()
        said = " ".join(r.find[0] for r in self.rows(p._main)) + " ".join(r.find[0] for r in self.rows(p._speaks))
        for want in (("Język", "Windows", "temperatury", "Czułość") if get_lang() == "pl"
                     else ("anguage", "Windows", "emperature", "ensitivity")):
            self.assertTrue(re.search(want, said), want)


if __name__ == "__main__":
    unittest.main(verbosity=2)
