"""The search box in Settings, and the last English words of the Polish
interface (list item 31, 2026-12-13)."""
import os
import re
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from tests import _isolate  # noqa: F401
from ui.components import settings_search as s
from utils import i18n

ROWS = [{"title": t, "desc": d, "section": c, "row": None} for c, t, d in (
    ("Ogólne", "Uruchamiaj przy starcie Windows", "Program włącza się po zalogowaniu"),
    ("Ogólne", "Pokazuj konsolę diagnostyczną przy starcie", ""),
    ("Ogólne", "Jednostka temperatury", "Celsjusz albo Fahrenheit"),
    ("Powiadomienia", "Skok temperatury", "Gdy procesor nagle się nagrzeje"),
    ("Dane i prywatność", "Resetuj statystyki", "Usuwa historię"))]


def titles(q):
    return [r["title"] for r in s.match(ROWS, q)]


class Match(unittest.TestCase):
    def test_without_polish_letters_and_in_another_form(self):
        self.assertEqual(titles("konsola")[0], ROWS[1]["title"])
        self.assertEqual(titles("KONSOLĘ")[0], ROWS[1]["title"])
        self.assertEqual(titles("historia"), ["Resetuj statystyki"])

    def test_all_words_narrow_it(self):
        self.assertEqual(titles("temperatura skok"), ["Skok temperatury"])
        self.assertEqual(len(titles("temperatura")), 2)

    def test_the_word_people_use(self):
        self.assertEqual(titles("autostart")[0], ROWS[0]["title"])

    def test_the_section_is_a_word_too(self):
        self.assertIn("Skok temperatury", titles("powiadomienia"))

    def test_nothing_from_nothing(self):
        for q in ("", " ", "a", "x9q"):
            self.assertEqual(titles(q), [])


class RealPage(unittest.TestCase):
    def test_every_row_is_found_by_its_title_and_gone_to(self):
        import tkinter as tk
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        root.withdraw()
        before = i18n.get_lang()
        try:
            from ui.pages.settings_page import SettingsPage
            for lang in ("pl", "en"):
                i18n.set_lang(lang)
                page = SettingsPage(root)
                page.frame.pack(fill="both", expand=True)
                root.update()
                page.search.show()
                items = page.search.items
                self.assertGreaterEqual(len(items), 30)
                for it in items:
                    self.assertTrue(it["section"], it["title"])
                    self.assertIn(it["title"], [h["title"] for h in s.match(items, it["title"])], lang)
                page.search.var.set(items[-1]["title"])
                page.search.show()
                page.search.go(0)
                self.assertEqual(page.search.var.get(), "")
                self.assertTrue(page.search._mark.winfo_exists())
                page.frame.destroy()
        finally:
            i18n.set_lang(before)
            root.destroy()


class PolishEverywhere(unittest.TestCase):
    def test_the_wizard_asks_in_the_language_of_the_interface(self):
        from hck_gpt.service_setup_wizard import ServiceSetupWizard
        said = {}
        for lang in ("pl", "en"):
            with mock.patch("utils.i18n.get_lang", return_value=lang):
                w = ServiceSetupWizard()
                out = w.start() + w.process_input("tak")
                for _ in w.questions:
                    out += w.process_input("tak")          # uses everything: nothing to turn off
                self.assertEqual(w.state, "confirmation")
                out += w.process_input("nie")
                said[lang] = {x.strip() for x in out if re.search(r"[a-z]{3}", x)}
        self.assertEqual(said["pl"] & said["en"], set())

    def test_the_buttons_above_the_chat(self):
        from hck_gpt.panel import HCKGPTPanel as P
        for pl, en in P._BAR.values():
            self.assertNotEqual(pl, en)

    def test_windows_own_service_names_only_in_polish(self):
        from ui.pages import services_manager as sm
        fake = mock.Mock()
        fake.win_service_get.return_value.display_name.return_value = "Bufor wydruku"
        with mock.patch.dict(sm._WIN_NAMES, {}, clear=True), mock.patch.dict(sys.modules, {"psutil": fake}):
            sm._read_windows_names(["spooler"])
            self.assertEqual(sm._WIN_NAMES, {"spooler": "Bufor wydruku"})


class ServicesSearch(unittest.TestCase):
    """Every word used to hide the whole list, and it stayed hidden."""

    def test_words_people_know(self):
        from ui.pages.services_manager import search_entries
        rows = [{"name": "Spooler", "display": "Bufor wydruku", "english": "Print Spooler", "desc": "Kolejka drukowania"},
                {"name": "Themes", "display": "Kompozycje", "english": "Themes", "desc": "Wygląd Windows"}]
        for q in ("bufor", "print", "spool", "drukow", "Wydruku kolejka"):
            self.assertEqual([e["name"] for e in search_entries(rows, q)], ["Spooler"], q)
        self.assertEqual(search_entries(rows, "wyglad")[0]["name"], "Themes")
        self.assertEqual(search_entries(rows, "  "), [])

    def test_on_the_page_found_and_back_again(self):
        import time
        import tkinter as tk
        from ui.pages import services_manager as sm
        try:
            root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        root.geometry("1100x700+4000+4000")
        page = tk.Frame(root)
        page.pack(fill="both", expand=True)

        def pump(sec):
            end = time.time() + sec
            while time.time() < end:
                root.update()
                time.sleep(.01)

        def walk(w):
            yield w
            for c in w.winfo_children():
                yield from walk(c)

        def names():                   # the key stands in the row as "  Spooler"
            return {w.cget("text").strip() for w in walk(page)
                    if isinstance(w, tk.Label) and w.cget("text").startswith("  ")
                    and w.cget("text").strip() in known and w.winfo_ismapped() and w.master.winfo_viewable()}
        known = {n for n, *_ in sm._CATALOGUE}
        try:
            with mock.patch.object(sm, "_show_only_if_fits", lambda *a, **k: None):
                sm._render(page, {n: "stopped" for n, *_ in sm._CATALOGUE}, False)
                pump(.4)
                before = names()
                box = next(w for w in walk(page) if isinstance(w, tk.Entry))
                box.delete(0, "end")
                box.insert(0, "print spooler")
                pump(.5)
                self.assertEqual(names(), {"spooler"})
                box.delete(0, "end")
                pump(.5)
                self.assertEqual(names(), before)
                self.assertGreater(len(before), 3)
        finally:
            root.destroy()


class TodayWithoutData(unittest.TestCase):
    def test_no_zeros_when_nothing_was_measured(self):
        from hck_gpt.panel import HCKGPTPanel as P
        p = P.__new__(P)
        p._ui_lang, said = "pl", []
        p.clear_chat = lambda: None
        p.add_line = lambda *a: None
        p.add_colored = lambda text, *a: said.append(text)
        p._gather_report_data = lambda: {"data_points": 0, "session_uptime": 5}
        p._run_today_report()
        self.assertNotIn("0.0%", "".join(said))
        self.assertIn("Pierwsze pomiary", "".join(said))


if __name__ == "__main__":
    unittest.main()
