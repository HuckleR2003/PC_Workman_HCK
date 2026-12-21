"""core/shutdown_story.py: what Windows wrote down, and what may be said about it."""
import json
import os
import struct
import sys
import time
import unittest
from datetime import datetime, timezone
from unittest import mock

from core import shutdown_story as s

BOOT = datetime(2026, 11, 24, 13, 55, 53).timestamp()


def _xml(eid, prov, ts, data="", level=1):
    when = datetime.fromtimestamp(ts, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.1234567Z")
    return (f"<Event xmlns='http://schemas.microsoft.com/win/2004/08/events/event'><System><Provider Name='{prov}' Guid='{{0}}'/>"
            f"<EventID>{eid}</EventID><Level>{level}</Level><TimeCreated SystemTime='{when}'/></System><EventData>{data}</EventData></Event>")


def kp41(boot=BOOT, code=0, going=0, button=None, whea=0):
    ft = int((button + 11644473600) * 1e7) if button else 0
    return s.parse(_xml(41, "Microsoft-Windows-Kernel-Power", boot,
                        f"<Data Name='BugcheckCode'>{code}</Data><Data Name='SleepInProgress'>{going}</Data>"
                        f"<Data Name='PowerButtonTimestamp'>{ft}</Data><Data Name='ConnectedStandbyInProgress'>false</Data>"
                        f"<Data Name='WHEABootErrorCount'>{whea}</Data>"))


def e6008(alive, boot=BOOT):
    d = datetime.fromtimestamp(alive)
    st = struct.pack("<8H", d.year, d.month, d.isoweekday() % 7, d.day, d.hour, d.minute, d.second, 0)
    return s.parse(_xml(6008, "EventLog", boot + 12,
                        f"<Data>13:17:38</Data><Data>24.11.2026</Data><Binary>{(st * 2).hex().upper()}</Binary>"))


def one(*events, rows=(), changes=()):
    got = s.build(list(events), minutes=lambda a, b: [r for r in rows if a <= r[0] <= b], changes=lambda ev, t: list(changes))
    assert len(got) == 1, got
    return got[0]


class TestReading(unittest.TestCase):

    def test_time_of_the_last_sign_does_not_depend_on_the_language(self):
        self.assertEqual(s._last_alive(e6008(BOOT - 2295)), BOOT - 2295)

    def test_log_that_cannot_be_read_is_not_a_clean_bill(self):
        with mock.patch.object(s, "_read", return_value=None), mock.patch.dict(s._CACHE, {"events": None, "t": 0.0}):
            self.assertIsNone(s.stories())

    def test_one_start_is_one_story(self):
        self.assertEqual(one(kp41(), e6008(BOOT - 600))["boot"], s.build([kp41()], lambda a, b: [], lambda e, t: [])[0]["boot"])

    def test_6008_alone_still_counts(self):
        self.assertEqual(one(e6008(BOOT - 600))["last"], BOOT - 600)


class TestKinds(unittest.TestCase):
    BUSY = [(BOOT - 900 + 60 * i, 55.0, 96.0, 60.0, 70.0, 78.0) for i in range(5)]

    def test_blue_screen_wins_and_names_the_code(self):
        x = one(kp41(code=0x116, whea=1, going=6))
        self.assertEqual(x["kind"], "bluescreen")
        self.assertIn("VIDEO_TDR_FAILURE", " ".join(s.tell(x, "en")["facts"]))
        self.assertIn("karta graficzna", s.tell(x, "pl")["head"])

    def test_code_is_taken_from_the_report_when_41_has_none(self):
        rep = s.parse(_xml(1001, "Microsoft-Windows-WER-SystemErrorReporting", BOOT + 40,
                           "<Data Name='param1'>0x0000009f (0x3, 0x4, 0x5, 0x6)</Data><Data Name='param2'>C:\\x.dmp</Data>"))
        self.assertEqual(one(kp41(), rep)["code"], 0x9F)

    def test_cut_while_closing_is_not_a_power_supply_problem(self):
        x = one(kp41(going=6, button=BOOT - 1800), e6008(BOOT - 2295))
        self.assertEqual(x["kind"], "closing")
        self.assertEqual(x["last"], BOOT - 1800, "the button is later than the last note of Windows")
        told = s.tell(x, "pl")
        self.assertEqual(told["sure"], "likely", "Microsoft does not describe this value")
        self.assertIn("13:25:53", " ".join(told["facts"]))

    def test_the_press_that_started_the_pc_is_not_the_one_that_stopped_it(self):
        self.assertIsNone(one(kp41(button=BOOT + 1))["button"])

    def test_load_heat_quiet_unknown(self):
        self.assertEqual(one(kp41(), e6008(BOOT - 900), rows=self.BUSY)["kind"], "load")
        hot = [r[:5] + (93.0,) for r in self.BUSY]
        self.assertEqual(one(kp41(), e6008(BOOT - 900), rows=hot)["kind"], "heat")
        calm = [(r[0], 4.0, 2.0, 40.0, None, None) for r in self.BUSY]
        x = one(kp41(), e6008(BOOT - 900), rows=calm)
        self.assertEqual((x["kind"], x["exact"], x["last"]), ("quiet", True, calm[-1][0] + 60))
        self.assertEqual(one(kp41())["kind"], "unknown")

    def test_hardware_error_at_the_start(self):
        self.assertEqual(one(kp41(whea=1))["kind"], "hardware")

    def test_sleep(self):
        self.assertEqual(one(kp41(going=4))["kind"], "asleep")


class TestWords(unittest.TestCase):

    def test_every_kind_in_both_languages(self):
        base = one(kp41())
        for kind in ("bluescreen", "hardware", "closing", "asleep", "button", "heat", "load", "quiet", "unknown"):
            for lang in ("pl", "en"):
                told = s.tell(dict(base, kind=kind, code=0xFFF if kind == "bluescreen" else 0), lang)
                self.assertTrue(told["head"] and told["todo"], kind)
                self.assertNotIn("—", json.dumps(told, ensure_ascii=False))
                if lang == "en":
                    self.assertFalse(set(json.dumps(told, ensure_ascii=False)) & set("ąćęłńóśźż"), kind)

    def test_pattern_only_when_there_is_one(self):
        mk = lambda *k: [{"kind": x} for x in k]  # noqa: E731
        self.assertIn("8 z 10", s.pattern(mk(*["closing"] * 8, "button", "hardware")))
        self.assertEqual(s.pattern(mk("closing", "button", "load")), "")
        self.assertEqual(s.pattern(mk("load", "load")), "")
        self.assertEqual(s.pattern(mk(*["unknown"] * 5)), "", "not knowing is not a pattern")

    def test_who_asked_for_the_ordinary_one(self):
        def ev(path, reason):
            return s.parse(_xml(1074, "User32", BOOT, f"<Data Name='param1'>{path} (MY-PC)</Data><Data Name='param4'>{reason}</Data>"))
        self.assertEqual(s.last_normal([ev(r"C:\Windows\servicing\TrustedInstaller.exe", "0x80020003")])["by"], "update")
        self.assertEqual(s.last_normal([ev(r"C:\Windows\system32\winlogon.exe", "0x500ff")])["by"], "user")
        app = s.last_normal([ev(r"C:\Program Files (x86)\Some App\setup.exe", "0x0")])
        self.assertEqual((app["by"], app["name"]), ("app", "setup.exe"))
        self.assertNotIn("MY-PC", s.normal_text(app))

    def test_noise_is_not_a_change(self):
        def up(title, ago):
            return s.parse(_xml(19, "Microsoft-Windows-WindowsUpdateClient", BOOT - ago, f"<Data Name='updateTitle'>{title}</Data>"))
        ev = [up("Defender KB2267602 (1.2)", 100), up("9WZDNCRFJBMP-MICROSOFT.WINDOWSSTORE", 100),
              up("2026-11 Cumulative Update (KB5135566)", 3600), up("Old one (KB1)", 9 * 86400)]
        rows = [(BOOT - 7200, "Game - Map Pack"), (BOOT - 7200, "Game"), (BOOT - 7200, "Other")]
        with mock.patch.object(s, "_installed", return_value=rows), mock.patch("core.system_changes.history", return_value=[]), \
                mock.patch("core.gpt_actions.history", return_value=[]):
            got = [c[2] for c in s._changes(ev, BOOT)]
        self.assertEqual(got[0], "2026-11 Cumulative Update (KB5135566)")
        self.assertEqual(sorted(got[1:]), ["Installed: Game", "Installed: Other"])


class TestToldOnce(unittest.TestCase):

    def setUp(self):
        self.addCleanup(lambda: os.path.exists(s._told_path()) and os.remove(s._told_path()))
        if os.path.exists(s._told_path()):
            os.remove(s._told_path())

    def test_once_per_shutdown_and_only_when_it_matters(self):
        x = one(kp41(whea=1))
        self.assertIsNotNone(s.fresh(BOOT + 60, [x]))
        s.told(x)
        self.assertIsNone(s.fresh(BOOT + 60, [x]))
        self.assertIsNone(s.fresh(BOOT + 60, [one(kp41(going=6))]), "an ordinary shutdown cut short")
        self.assertIsNone(s.fresh(BOOT + 3 * 86400, [dict(x, boot=BOOT + 1)]), "three days old")
        self.assertIsNone(s.fresh(BOOT, None if sys.platform != "win32" else []))


class TestWindow(unittest.TestCase):

    def setUp(self):
        import tkinter as tk
        try:
            self.root = tk.Tk()
        except tk.TclError:
            self.skipTest("no display")
        self.root.withdraw()
        self.addCleanup(self.root.destroy)

    def _open(self, items, boot=None):
        from ui.components import shutdown_window as w
        with mock.patch.object(s, "stories", return_value=items), mock.patch.object(s, "last_normal", return_value=None):
            win = w.ShutdownWindow(self.root, boot)
            end = time.time() + 5
            while not win._box.get("done") or "…" in win.note.cget("text"):
                self.root.update()
                if time.time() > end:
                    break
        self.addCleanup(win._close)
        return win

    def _texts(self, w):
        out = [w.cget("text")] if w.winfo_class() == "Label" else []
        for c in w.winfo_children():
            out += self._texts(c)
        return out

    def test_shows_the_asked_one_open(self):
        a, b = one(kp41(whea=1)), one(kp41(boot=BOOT - 86400, going=6))
        win = self._open([a, b], b["boot"] + 30)
        self.assertEqual(win.open_boot, b["boot"])
        text = " ".join(self._texts(win.body))
        self.assertIn(s.tell(b, win.lang)["todo"], text)
        self.assertNotIn(s.tell(a, win.lang)["todo"], text, "the others stay folded")

    def test_nothing_found_and_not_readable_are_two_answers(self):
        none, unread = self._open([]).note.cget("text"), self._open(None).note.cget("text")
        self.assertNotEqual(none, unread)


class TestHealth(unittest.TestCase):

    def test_a_strip_switched_off_early_does_not_lower_the_score(self):
        import datetime as dt
        from core import pc_insight as p
        now = time.time()
        ev = [kp41(boot=now - 86400 * i, going=6) for i in (1, 2, 3)] + [kp41(boot=now - 86400 * 4)]
        log = [(dt.datetime.fromtimestamp(e["ts"]), 41, "microsoft-windows-kernel-power") for e in ev]
        with mock.patch.object(s, "_events", return_value=ev), mock.patch.object(s, "_minutes", return_value=[]), \
                mock.patch.object(p, "system_events", return_value=log), mock.patch.object(p, "_cached", lambda k, t, f: f()):
            e = p.hardware_errors()
        self.assertEqual((e["restart"], e["closing"]), (1, 3))


class TestBand(unittest.TestCase):

    def test_a_click_on_the_red_band_opens_that_shutdown(self):
        from types import SimpleNamespace as NS
        from ui.pages.activity_memory import TimelineChart as C
        got, kinds = [], iter(("crash", "off"))
        me = NS(shift=0.0, start=0, end=100, _drag_x0=5, cv=NS(config=lambda **k: None, winfo_toplevel=lambda: "top"),
                draw=lambda: None, on_pan=got.append, _geom=lambda: (500, 200, 48, 18, 16, 30),
                _gap_for=lambda x, pl: {"kind": next(kinds), "end": 77.0})
        with mock.patch("ui.components.shutdown_window.open_shutdowns", lambda root, boot=None: got.append((root, boot))):
            C._release(me, NS(x=60))
            C._release(me, NS(x=60))
        self.assertEqual(got, [("top", 77.0)], "only a sudden shutdown opens the window")


class TestHckGpt(unittest.TestCase):

    def _ask(self, items, lang):
        from hck_gpt.intents.parser import intent_parser
        from hck_gpt.responses.builder import response_builder
        with mock.patch.object(s, "stories", return_value=items), mock.patch.object(s, "last_normal", return_value=None):
            r = intent_parser.parse("dlaczego komputer sam się wyłączył" if lang == "pl" else "why did my pc shut down")
            self.assertEqual(r.intent, "restart_check")
            return "\n".join(response_builder._resp_restart_check(r, lang))

    def test_the_question_is_understood_and_its_neighbours_are_not_taken(self):
        from hck_gpt.intents.parser import intent_parser as p
        for q in ("dlaczego komputer sam się wyłączył", "czemu komputer się wyłączył", "dlaczego się wyłączył",
                  "czemu mi zgasł komputer", "komputer nagle zgasł", "czemu pc się zresetował w nocy",
                  "kto wyłączył komputer", "why did my computer turn off", "why did it turn off",
                  "my pc turned off by itself", "why does my pc keep shutting down", "pc shut off randomly"):
            self.assertEqual(p.parse(q).intent, "restart_check", q)
        for q in ("jak wyłączyć komputer o 22", "wyłącz komputer", "dlaczego wyłączyłeś usługę", "dlaczego ekran się wyłączył",
                  "dlaczego internet się wyłączył", "czemu gra się wyłączyła", "turn off my pc", "why did it turn off the service",
                  "why did you turn off the service", "how to turn off startup apps"):
            self.assertNotEqual(p.parse(q).intent, "restart_check", q)

    def test_says_why_and_links_to_the_window(self):
        item = one(kp41(going=6, button=BOOT - 1800))
        for lang in ("pl", "en"):
            text = self._ask([item], lang)
            self.assertIn(s.tell(item, lang)["head"], text)
            self.assertIn("{{act:shutdown|last|", text)
        self.assertNotIn("{{act", self._ask([], "pl"))
        self.assertNotIn("nie wyłączył", self._ask(None, "pl"))


if __name__ == "__main__":
    unittest.main()
