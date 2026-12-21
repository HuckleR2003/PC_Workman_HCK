# tests/test_findings.py
"""Findings that open, and IGNORE (2026-12-18): core/ignored.py,
core/hw_events.py, core/finding_info.py, ui/components/finding_window.py.
What must never break:

  * one event is ignored, never a kind of event: the next one counts again,
    and so does the one that was ignored;
  * memory, drives, temperatures and security holes cannot be ignored;
  * the score never says 100 while something is ignored, and says that it is;
  * every finding has an explanation in both languages and its buttons lead
    somewhere.
"""
import os
import re
import sys
import tempfile
import time
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from core import finding_info as FI
from core import hw_events as H
from core import ignored as I
from core.health_score import IGNORED_PART, IGNORED_TOTAL, score

NOW = 1_800_000_000.0
DAY = 86400.0
# the one record of the PC this was written for (26.11.2026), shortened
CPER = ("435045521002FFFFFFFF03000100000002000000E00D00000F1F0C001A0B1A14" + "00" * 32 +
        "BDC407CF89B7184EB3C41F732CB5713166A4613D40AB9A40A698F362D464B38F" + "00" * 32 +
        "58010000200A00000003000000000000962A2181ED09964994718D729C8E69ED" + "00" * 40)


def hw(*ago, kind="whea", **more):
    """A hw_errors finding with events that many days ago."""
    ev = [{"ts": NOW - a * DAY, "kind": kind, "id": 1} for a in ago]
    d = {"whea": 0, "bsod": 0, "disk": 0, "ntfs": 0, "restart": 0, "ok": True, "events": ev, **more}
    d[kind] = len(ago)
    return {"sev": 2, "code": "hw_errors", "data": d}


def restarts(*ago):
    ev = [{"ts": NOW - a * DAY, "kind": "restart", "id": 41} for a in ago]
    return {"sev": 1, "code": "restarts", "data": {"restart": len(ago), "events": ev, "ok": True}}


class _Clean(unittest.TestCase):
    """A file of its own and a log without surprises."""

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        for p in (mock.patch.object(I, "_path", lambda: os.path.join(self.dir.name, "ignored.json")),
                  mock.patch.object(H, "details", lambda days=30: [])):
            p.start()
            self.addCleanup(p.stop)


class TestRecord(unittest.TestCase):

    def test_the_record_of_a_real_pc(self):
        r = H.parse_record(bytes.fromhex(CPER))
        self.assertEqual(r, {"severity": 1, "area": "board", "boot": True})

    def test_the_event_around_it(self):
        xml = ("<Event><System><Provider Name='Microsoft-Windows-WHEA-Logger'/><EventID>1</EventID><Level>2</Level>"
               "<TimeCreated SystemTime='2026-11-26T12:31:27.5798210Z'/></System><EventData>"
               f"<Data Name='RawData'>{CPER}</Data></EventData></Event>")
        e = H.parse(xml)
        self.assertTrue(e["fatal"] and e["boot"])
        self.assertEqual((e["id"], e["area"]), (1, "board"))
        self.assertAlmostEqual(e["ts"], 1795696287.58, delta=0.1)

    def test_a_corrected_error_named_by_its_number(self):
        xml = ("<Event><System><EventID>17</EventID><Level>3</Level>"
               "<TimeCreated SystemTime='2026-11-26T12:31:27Z'/></System></Event>")
        e = H.parse(xml)
        self.assertEqual((e["fatal"], e["area"]), (False, "pcie"))

    def test_nonsense_is_not_an_error(self):
        for raw in (b"", b"CPER", b"x" * 400, bytes.fromhex(CPER)[:130]):
            self.assertIn(H.parse_record(raw)["area"], ("", "board"))
        self.assertIsNone(H.parse("<Event/>"))


class TestIgnore(_Clean):

    def test_one_error_goes_and_comes_back_with_the_next(self):
        f = hw(20)
        self.assertTrue(I.ignore(f, NOW))
        got = I.apply([f], NOW)[0]
        self.assertEqual((got["sev"], got["was"], got["ignored"]), (0, 2, "hw_errors"))
        two = I.apply([hw(20, 0.1)], NOW)[0]
        self.assertEqual(two["sev"], 2, "a second one: both count")
        self.assertNotIn("ignored", two)

    def test_another_single_error_is_not_the_ignored_one(self):
        I.ignore(hw(20), NOW)
        self.assertNotIn("ignored", I.apply([hw(3)], NOW)[0])

    def test_errors_that_repeat_cannot_be_ignored(self):
        self.assertFalse(I.can_ignore(hw(1, 5)))
        self.assertFalse(I.ignore(hw(1, 5), NOW))
        self.assertEqual(I.items(NOW), [])

    def test_an_error_of_the_memory_cannot_be_ignored(self):
        at = NOW - 3 * DAY
        self.assertFalse(I.can_ignore(hw(3), [{"ts": at + .6, "id": 47, "fatal": False, "area": "memory", "boot": False}]))
        self.assertTrue(I.can_ignore(hw(3), [{"ts": at, "id": 1, "fatal": True, "area": "board", "boot": True}]))

    def test_an_error_that_cannot_be_read_cannot_be_ignored(self):
        with mock.patch.object(H, "details", lambda days=30: None):
            self.assertFalse(I.can_ignore(hw(3)))

    def test_what_can_never_be_ignored(self):
        for code in ("ram_small", "xmp_off", "c_full", "no_pagefile", "gpu_hot", "cpu_limited", "disk_errors",
                     "disk_health", "system_hdd", "old_sensor_driver", "usage_up", "guide_step", "no_errors", "ram_ok"):
            f = {"sev": 2, "code": code, "data": {}}
            self.assertFalse(I.can_ignore(f), code)
            self.assertFalse(I.ignore(f, NOW), code)

    def test_restarts_one_of_two(self):
        self.assertTrue(I.ignore(restarts(2, 9), NOW))
        self.assertEqual(I.apply([restarts(2, 9)], NOW)[0]["sev"], 0)
        self.assertEqual(I.apply([restarts(1, 2, 9)], NOW)[0]["sev"], 1)
        self.assertFalse(I.can_ignore(restarts(1, 2, 9)))

    def test_the_log_forgets_after_thirty_days(self):
        I.ignore(hw(20), NOW)
        self.assertEqual(len(I.items(NOW)), 1)
        self.assertEqual(I.items(NOW + 11 * DAY), [])

    def test_a_driver_kept_on_purpose_asks_again(self):
        f = {"sev": 1, "code": "gpu_driver", "data": {"months": 14}}
        I.ignore(f, NOW)
        self.assertEqual(I.apply([f], NOW + 100 * DAY)[0]["sev"], 0)
        self.assertEqual(I.apply([f], NOW + 181 * DAY)[0]["sev"], 1)

    def test_startup_comes_back_with_one_more_program(self):
        f = lambda n: {"sev": 1, "code": "startup_heavy", "data": {"n": n, "total": 12}}  # noqa: E731
        I.ignore(f(4), NOW)
        self.assertEqual(I.apply([f(4)], NOW)[0]["sev"], 0)
        self.assertEqual(I.apply([f(5)], NOW)[0]["sev"], 1)

    def test_a_program_comes_back_when_it_takes_half_as_much_again(self):
        f = lambda now, comp="ram", name="Chrome.exe": {  # noqa: E731
            "sev": 1, "code": "process_up", "data": {"name": name, "comp": comp, "now": now, "usual": 100}}
        I.ignore(f(400), NOW)
        self.assertEqual(I.apply([f(550)], NOW)[0]["sev"], 0)
        self.assertEqual(I.apply([f(650)], NOW)[0]["sev"], 1)
        self.assertEqual(I.apply([f(400, "cpu")], NOW)[0]["sev"], 1, "ignored for its memory only")
        self.assertEqual(I.apply([f(400, name="other.exe")], NOW)[0]["sev"], 1)
        self.assertEqual(I.apply([f(400)], NOW + 31 * DAY)[0]["sev"], 1)

    def test_restore_and_a_broken_file(self):
        I.ignore(hw(20), NOW)
        I.restore("hw_errors")
        self.assertEqual(I.apply([hw(20)], NOW)[0]["sev"], 2)
        # a file of the wrong shape is read from its copy (2026-12-21); here there is none
        if os.path.exists(I._path() + ".bak"):
            os.remove(I._path() + ".bak")
        for text in ("[]", '{"items": 5}', '{"items": {"hw_errors": 3}}'):
            with open(I._path(), "w", encoding="utf-8") as fh:
                fh.write(text)
            self.assertEqual(I.apply([hw(20)], NOW)[0]["sev"], 2, text)
        self.assertTrue(I.ignore(hw(20), NOW))

    def test_the_finding_itself_is_not_changed(self):
        f = hw(20)
        I.ignore(f, NOW)
        I.apply([f], NOW)
        self.assertEqual(f["sev"], 2)


class TestScore(_Clean):

    GOOD = [{"sev": 0, "code": "ram_ok", "data": {"gb": 32, "avg": 30}}]

    def _score(self, *found):
        return score({"findings": [*self.GOOD, *found], "disks": [{"name": "C"}]})

    def test_never_a_hundred(self):
        I.ignore(hw(20), NOW)
        before, after = self._score(hw(20)), self._score(*I.apply([hw(20)], NOW))
        st = {p["key"]: p for p in after["parts"]}["stability"]
        self.assertEqual((st["score"], st["why"]), (IGNORED_PART, "ignored"))
        self.assertGreater(after["total"], before["total"])
        self.assertLessEqual(after["total"], IGNORED_TOTAL)
        self.assertEqual((after["ignored"], before["ignored"]), (["hw_errors"], []))

    def test_a_worse_problem_behind_it_still_counts(self):
        I.ignore(hw(20), NOW)
        disk = {"sev": 2, "code": "disk_errors", "data": {"disk": 4, "ntfs": 0}}
        s = self._score(*I.apply([hw(20)], NOW), disk)
        st = {p["key"]: p for p in s["parts"]}["stability"]
        self.assertEqual((st["score"], st["why"]), (40, "disk_errors"))

    def test_a_choice_gives_back_a_part_of_the_points(self):
        f = {"sev": 1, "code": "gpu_driver", "data": {"months": 30}}
        I.ignore(f, NOW)
        p = {x["key"]: x for x in self._score(*I.apply([f], NOW))["parts"]}["drivers"]
        self.assertEqual((p["score"], p["why"]), (70, "ignored"))

    def test_findings_look_behind_an_ignored_error(self):
        from core import pc_insight as p
        err = {**hw(20)["data"], "disk": 2, "closing": 0}
        none = mock.patch.object(p, "hardware_errors", return_value=err)
        I.ignore({"sev": 2, "code": "hw_errors", "data": err}, NOW)
        real = I.apply
        with none, mock.patch.object(p, "disks", return_value=[]), mock.patch.object(p, "_from_the_guides", return_value=[]), \
                mock.patch.object(p, "cpu_clock", return_value={}), mock.patch.object(p, "system_disk", return_value={}), \
                mock.patch.object(I, "apply", lambda fs, now=None: real(fs, NOW)):
            got = {f["code"]: f for f in p.findings(deep=True)}
        self.assertTrue(got["hw_errors"]["ignored"])
        self.assertEqual(got["disk_errors"]["sev"], 2)
        self.assertNotIn("no_errors", got)

    def test_the_report_says_where_the_jump_came_from(self):
        from ui.pages.health_report import build_report, to_html
        I.ignore(hw(20), NOW)
        found = I.apply([hw(20)], NOW)
        s = self._score(*found)
        r = build_report(s, [(0, "x")], {"ts": NOW, "total": 60, "parts": {}, "ignored": 0}, "pl", now=NOW, found=found)
        self.assertTrue(any("zignorowan" in c for c in r["changes"]), r["changes"])
        self.assertIn("1 rzecz zignorowana", to_html(r, "pl"))
        self.assertNotIn("stability", [t["key"] for t in r["todo"]], "ignored is not on the list to do")


class TestWords(unittest.TestCase):

    DATA = {"gb": 8, "avg": 81, "mhz": 2133, "rated": 3200, "free_gb": 9, "name": "x.exe", "health": "Warning", "months": 14,
            "gpu_temp_max": 86, "limit_pct": 70, "comp": "ram", "now": 700, "usual": 120, "recent_avg": 60, "usual_avg": 30,
            "n": 5, "total": 9, "app": "LHM", "version": "0.9", "pl": "zdanie", "en": "a sentence", "step": "gpu.hz",
            "whea": 3, "bsod": 1, "disk": 2, "ntfs": 1, "restart": 3, "closing": 2}

    def test_every_finding_opens_in_both_languages(self):
        from core.guides import OPENS, load
        src = open(os.path.join(os.path.dirname(FI.__file__), "pc_insight.py"), encoding="utf-8").read()
        codes = set(re.findall(r'"code": "(\w+)"', src)) | {"hw_errors", "disk_errors", "restarts", "no_errors"}
        self.assertEqual(codes - set(FI.CODES), set(), "a finding without an explanation")
        steps = {s["id"] for g in load().values() for s in g["steps"]}
        for code in FI.CODES:
            both = [FI.info({"code": code, "data": self.DATA}, lang) for lang in ("pl", "en")]
            for i in both:
                self.assertTrue(i["title"] and i["what"] and i["todo"], code)
                self.assertNotRegex(str(i), "[\u2013\u2014]")
                for _text, a in i["todo"]:
                    if a:
                        self.assertTrue(a[1] in OPENS if a[0] == "win" else a[1] in FI.ACTIONS[a[0]], (code, a))
                if i["guide"]:
                    self.assertIn(i["guide"][0], FI.ACTIONS["guide"])
                    self.assertTrue(i["guide"][1] is None or i["guide"][1] in steps, i["guide"])
            self.assertNotEqual(both[0]["title"], both[1]["title"], code)
            self.assertEqual(len(both[0]["todo"]), len(both[1]["todo"]), code)

    def test_a_record_after_a_shutdown_is_not_called_a_fault(self):
        f, ts = hw(20), NOW - 20 * DAY
        x = [{"ts": ts + .5, "id": 1, "fatal": True, "area": "board", "boot": True}]
        i = FI.info(f, "pl", x, [ts - 12])
        self.assertIn("po nagłym wyłączeniu", i["what"])
        self.assertIn("płyta główna", i["events"][0][1])
        # without that shutdown the window does not claim it
        self.assertNotIn("po nagłym wyłączeniu", FI.info(f, "pl", x, [])["what"])

    def test_every_button_has_a_name(self):
        from ui.components.finding_window import _GO, _TIP
        for k in FI.ACTIONS["page"] | FI.ACTIONS["window"] | {"guide", "win"}:
            self.assertTrue(_GO[k]["pl"] and _GO[k]["en"], k)
        for k in ("event", "gpu_driver", "startup_heavy", "process_up"):
            self.assertEqual(len(_TIP[k]["pl"]), len(_TIP[k]["en"]))

    def test_counting_in_polish(self):
        from ui.components.finding_window import count_text
        self.assertEqual([count_text(n, "pl") for n in (1, 2, 5, 12, 22)],
                         ["1 rzecz zignorowana", "2 rzeczy zignorowane", "5 rzeczy zignorowanych",
                          "12 rzeczy zignorowanych", "22 rzeczy zignorowane"])


class TestChat(_Clean):

    def test_who_is_asking_about_what(self):
        from hck_gpt.intents.parser import IntentParser
        p = IntentParser()
        for q in ("co zignorowałem", "pokaż zignorowane rzeczy", "zignoruj ten błąd", "przywróć zignorowane",
                  "what did i ignore", "ignore this error"):
            self.assertEqual(p.parse(q).intent, "ignored_items", q)
        for q in ("jak zignorować kolegę", "czy mogę ignorować aktualizacje windows"):
            self.assertNotEqual(p.parse(q).intent, "ignored_items", q)

    def test_the_answer_tells_what_is_ignored_and_links_it(self):
        from hck_gpt.intents.parser import ParseResult
        from hck_gpt.responses.builder import response_builder as rb
        I.ignore(hw(20), NOW)
        fs = [*I.apply([hw(20)], NOW), {"sev": 1, "code": "xmp_off", "data": {"mhz": 2133, "rated": 3200}}]
        with mock.patch("core.pc_insight.findings", lambda deep=True: fs):
            out = "\n".join(rb._resp_ignored_items(ParseResult("ignored_items", 1.0, raw_text=""), "pl"))
            check = "\n".join(rb._resp_pc_checkup(ParseResult("pc_checkup", 1.0, raw_text=""), "pl"))
        self.assertIn("{{act:finding|hw_errors|", out)
        self.assertIn("1 rzecz zignorowana", check)
        self.assertIn("{{act:finding|xmp_off|", check)
        self.assertNotIn("✓ Dziennik Windows", check, "ignored is not the same as fine")

    def test_the_forum_report_still_tells_it(self):
        from core import forum_report as fr
        I.ignore(hw(20), NOW)
        with mock.patch("core.pc_insight.findings", lambda deep=True: I.apply([hw(20)], NOW)):
            self.assertTrue(any("WHEA" in x for x in fr._wrong("pl")))


class TestWindow(_Clean):

    def setUp(self):
        super().setUp()
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.addCleanup(self.root.destroy)
        self.went = []
        self.app = types.SimpleNamespace(
            root=self.root, gpt_panel=types.SimpleNamespace(ask=lambda q: self.went.append(("ask", q))),
            open_process_center=lambda name=None: self.went.append(("process", name)),
            _open_page_fresh=lambda p: self.went.append(("page", p)))

    def _pump(self, until=lambda: False, s=4.0):
        end = time.time() + s
        while time.time() < end and not until():
            self.root.update()
            time.sleep(0.01)

    def _open(self, f, on_change=None):
        from ui.components import finding_window as fw
        with mock.patch("core.shutdown_story.stories", lambda days=60: []):
            w = fw.open_finding(self.app, f, on_change)
            seen = []
            real = w._got
            self._pump(lambda: seen or (w.can or not w.w.winfo_exists()), 1.5)
            self.assertTrue(callable(real))
        return w

    def test_ignore_and_bring_back_from_the_window(self):
        f = hw(0)
        f["data"]["events"][0]["ts"] = time.time() - 3 * DAY
        calls = []
        w = self._open(f, lambda: calls.append(1))
        self.assertTrue(w.can)
        w.ignore_btn.event_generate("<Button-1>")
        self.root.update()
        self.assertEqual([i["key"] for i in I.items()], ["hw_errors"])
        w.restore()
        self.assertEqual(I.items(), [])
        self.assertEqual((w.f["sev"], len(calls)), (2, 2))
        w.close()

    def test_no_ignore_for_memory(self):
        w = self._open({"sev": 1, "code": "ram_small", "data": {"gb": 8, "avg": 81}})
        self.assertFalse(w.can or hasattr(w, "ignore_btn"))
        w.do(("page", "process"))
        self.assertEqual(self.went, [("process", None)])
        self.assertFalse(w.w.winfo_exists())

    def test_one_window_at_a_time(self):
        f = {"sev": 1, "code": "xmp_off", "data": {"mhz": 2133}}
        a = self._open(f)
        b = self._open(f)
        self.assertFalse(a.w.winfo_exists())
        b.ask()
        self.assertEqual(self.went[-1][0], "ask")

    def test_a_row_lights_up_and_opens(self):
        from ui.components import finding_window as fw
        f = {"sev": 1, "code": "xmp_off", "data": {"mhz": 2133}}
        row = fw.finding_row(self.root, self.app, f, "RAM chodzi wolniej")
        self.root.update()
        row.event_generate("<Enter>")
        self.assertEqual(str(row.cget("bg")), fw.HOVER)
        row.event_generate("<Leave>")
        self.assertEqual(str(row.cget("bg")), fw.PANEL)
        with mock.patch.object(fw, "open_finding") as op:
            for c in row.winfo_children():
                c.event_generate("<Button-1>")
        self.assertEqual(op.call_count, len(row.winfo_children()))

    def test_a_link_to_something_gone_opens_nothing(self):
        from ui.components import finding_window as fw
        with mock.patch("core.pc_insight.findings", lambda deep=True: [{"sev": 1, "code": "xmp_off", "data": {"mhz": 2133}}]), \
                mock.patch.object(fw, "open_finding") as op:
            fw.open_by_key(self.app, "hw_errors")
            self._pump(s=0.6)
            self.assertFalse(op.called)
            fw.open_by_key(self.app, "xmp_off")
            self._pump(lambda: op.called)
            self.assertTrue(op.called)


if __name__ == "__main__":
    unittest.main()
