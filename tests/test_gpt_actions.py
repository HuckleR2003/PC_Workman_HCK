"""hck_GPT decision cards and UNDO (core/gpt_actions.py), 2026-11-22.
A fake backend only: no test touches the real startup list or services."""
import os
import tempfile
import time
import unittest
from unittest import mock

from core import gpt_actions as ga


class FakeBackend:
    def __init__(self, admin=True):
        self.admin = admin
        self.entries = [
            {"id": "HKCU:opera gx browser assistant", "name": "Opera GX Browser Assistant",
             "value": '"C:\\x\\browser_assistant.exe"', "exe": "browser_assistant.exe", "hive": "HKCU",
             "impact": "medium", "rec": "disable", "desc": "Browser helper.", "_enabled": True},
            {"id": "HKCU:discord", "name": "Discord", "value": "C:\\d\\Update.exe", "exe": "update.exe",
             "hive": "HKCU", "impact": "high", "rec": "disable", "desc": "", "_enabled": True},
            {"id": "HKLM:vendortool", "name": "VendorTool", "value": "", "exe": "vt.exe", "hive": "HKLM",
             "impact": "low", "rec": "keep", "desc": "", "_enabled": False},
        ]
        self.services = {"diagtrack": {"start": "auto", "running": True, "display": "Telemetria"}}
        self.calls = []
        self.fail = False

    def startup_entries(self):
        return [dict(e) for e in self.entries]

    def startup_set(self, entry, enable):
        self.calls.append(("startup_set", entry["id"], enable))
        if self.fail:
            return False
        for e in self.entries:
            if e["id"] == entry["id"]:
                e["_enabled"] = enable
        return True

    def startup_note(self, entry, disabled):
        self.calls.append(("note", entry["id"], disabled))

    def is_admin(self):
        return self.admin

    def service_state(self, name):
        return dict(self.services.get(name, {"start": "?", "running": False, "display": name}))

    plans = [("381b-bal", "Balanced", True), ("8c5e-high", "High performance", False)]

    def power_plans(self):
        return list(self.plans)

    def power_set(self, guid):
        self.calls.append(("power_set", guid))
        self.plans = [(g, n, g == guid) for g, n, _a in self.plans]
        return True

    def service_set(self, name, start, run):
        self.calls.append(("service_set", name, start, run))
        s = self.services[name]
        s["start"] = start
        if run is not None:
            s["running"] = run
        return True


class ActionsTest(unittest.TestCase):
    def setUp(self):
        self.p = os.path.join(tempfile.mkdtemp(), "gpt_actions.json")
        self.m1 = mock.patch.object(ga, "_path", lambda: self.p)
        self.m2 = mock.patch.object(ga, "program_info", lambda exe, path="", deep=True: {
            "known": exe == "update.exe", "verified": exe == "update.exe", "publisher": "", "path": path})
        self.m3 = mock.patch.object(ga, "_receipt", lambda *a, **k: None)
        for m in (self.m1, self.m2, self.m3):
            m.start()
        self.b = FakeBackend()
        ga.set_backend(self.b)

    def tearDown(self):
        for m in (self.m1, self.m2, self.m3):
            m.stop()
        ga.set_backend(ga.Backend())

    def test_find_by_name_word(self):
        self.assertEqual(ga.find_startup("opera", self.b.entries)["id"], "HKCU:opera gx browser assistant")
        self.assertEqual(ga.find_startup("HKCU:discord", self.b.entries)["name"], "Discord")
        self.assertIsNone(ga.find_startup("nothinglikethis", self.b.entries))

    def test_startup_apply_and_undo(self):
        p = ga.propose("startup", "opera")
        self.assertTrue(p["reversible"])
        self.assertFalse(p["info"]["verified"], "not in the library: the card shows it as unverified")
        rec = ga.apply(p)
        self.assertEqual(rec["status"], "applied")
        self.assertFalse(self.b.entries[0]["_enabled"])
        self.assertEqual(ga.history()[0]["id"], rec["id"])
        self.assertIn(("note", "HKCU:opera gx browser assistant", True), self.b.calls)
        self.assertTrue(ga.undo(rec["id"]))
        self.assertTrue(self.b.entries[0]["_enabled"])
        h = ga.history()[0]
        self.assertEqual(h["status"], "undone")
        self.assertIn("undone_ts", h)
        self.assertFalse(ga.undo(rec["id"]), "undone once, not twice")

    def test_failed_write_is_recorded_not_applied(self):
        self.b.fail = True
        rec = ga.apply(ga.propose("startup", "discord"))
        self.assertEqual(rec["status"], "failed")
        self.assertIsNone(ga.last_applied())

    def test_service_needs_admin_and_undo_restores_start_type(self):
        self.b.admin = False
        rec = ga.apply(ga.propose("service", "diagtrack"))
        self.assertEqual((rec["status"], rec["error"]), ("failed", "admin"))
        self.b.admin = True
        rec = ga.apply(ga.propose("service", "diagtrack"))
        self.assertEqual(rec["status"], "applied")
        self.assertEqual(self.b.services["diagtrack"], {"start": "demand", "running": False, "display": "Telemetria"})
        self.assertTrue(ga.undo(rec["id"]))
        self.assertEqual(self.b.services["diagtrack"]["start"], "auto")
        self.assertTrue(self.b.services["diagtrack"]["running"])

    def test_power_plan_switch_and_undo(self):
        p = ga.propose("power", "8c5e-high")
        self.assertEqual((p["label"], p["from"]["name"]), ("High performance", "Balanced"))
        rec = ga.apply(p)
        self.assertEqual(rec["status"], "applied")
        self.assertTrue(dict((g, a) for g, _n, a in self.b.plans)["8c5e-high"])
        self.assertTrue(ga.undo(rec["id"]))
        self.assertTrue(dict((g, a) for g, _n, a in self.b.plans)["381b-bal"])
        self.assertIsNone(ga.propose("power", "nope"))

    def test_history_survives_and_sorts_newest_first(self):
        r1 = ga.apply(ga.propose("startup", "opera"))
        time.sleep(0.01)
        r2 = ga.apply(ga.propose("startup", "discord"))
        self.assertEqual([a["id"] for a in ga.history()], [r2["id"], r1["id"]])

    def test_disabled_list_covers_every_source(self):
        ga.apply(ga.propose("startup", "discord"))
        with mock.patch("ui.pages.startup_manager._load_prefs", lambda: {}):
            items = {i["name"]: i["source"] for i in ga.disabled_startup()}
        self.assertEqual(items, {"Discord": "hck_GPT", "VendorTool": "Windows"})

    def test_enable_from_the_list_marks_the_gpt_record_undone(self):
        rec = ga.apply(ga.propose("startup", "discord"))
        self.assertTrue(ga.enable_startup(dict(self.b.entries[1])))
        self.assertEqual(ga.history()[0]["status"], "undone")
        self.assertEqual(ga.history()[0]["id"], rec["id"])


class ChatTest(unittest.TestCase):
    def test_marker_and_card_line(self):
        from hck_gpt.responses.builder import ResponseBuilder
        from hck_gpt.intents.parser import IntentParser
        b = ResponseBuilder()
        ents = FakeBackend().entries
        with mock.patch("ui.pages.startup_manager._read_startup_entries", lambda: [dict(e) for e in ents]),                 mock.patch.object(ga, "program_info", lambda exe, path="", deep=True: {
                    "known": exe == "update.exe", "verified": exe == "update.exe"}):
            r = IntentParser().parse("oczyścisz mi autostart?")
            text = "\n".join(b._resp_startup_cleanup(r, "pl"))
            self.assertIn("{{act:startup|HKCU:discord|Discord}}", text)
            self.assertIn("{{act:startup|HKCU:opera gx browser assistant|?Opera", text)
            r = IntentParser().parse("wyłącz discord")
            lines = b._resp_startup_disable_ask(r, "pl")
            self.assertIn("§CARD startup|HKCU:discord", lines)

    def test_panel_turns_markers_into_links(self):
        import tkinter as tk
        from hck_gpt.panel import HCKGPTPanel
        root = tk.Tk()
        root.withdraw()
        try:
            p = HCKGPTPanel(root, width=600)
            opened = []
            p.open_action_card = lambda k, t: opened.append((k, t))
            p.add_message("hck_GPT: 1. {{act:startup|HKCU:discord|Discord}} · duży wpływ")
            p.add_message("§CARD startup|HKCU:discord")
            text = p.log.get("1.0", "end")
            self.assertNotIn("{{act:", text)
            self.assertIn("Discord", text)
            self.assertNotIn("§CARD", text)
            tags = [t for t in p.log.tag_names() if t.startswith("_act_")]
            self.assertTrue(tags)
            end = time.time() + 1
            while time.time() < end and not opened:
                root.update()
                time.sleep(0.02)
            self.assertEqual(opened, [("startup", "HKCU:discord")])
        finally:
            root.destroy()


def _texts(w):
    out = [str(w.cget("text"))] if w.winfo_class() == "Label" else []
    for c in w.winfo_children():
        out += _texts(c)
    return out


class CardTest(unittest.TestCase):
    def test_card_and_changes_window_build(self):
        import tkinter as tk
        from ui.components import action_card, changes_window
        root = tk.Tk()
        root.withdraw()
        d = tempfile.mkdtemp()
        b = FakeBackend()
        ga.set_backend(b)
        try:
            with mock.patch.object(ga, "_path", lambda: os.path.join(d, "a.json")), \
                    mock.patch.object(ga, "_receipt", lambda *a, **k: None), \
                    mock.patch.object(ga, "program_info", lambda exe, path="", deep=True: {
                        "known": False, "verified": False, "publisher": "X", "path": path}):
                c = action_card.open_card(root, "startup", "opera")
                end = time.time() + 3
                while time.time() < end and not hasattr(c, "p"):
                    root.update()
                    time.sleep(0.02)
                self.assertEqual(c.p["label"], "Opera GX Browser Assistant")
                c._agree()
                end = time.time() + 3
                while time.time() < end and not hasattr(c, "rec"):
                    root.update()
                    time.sleep(0.02)
                self.assertEqual(c.rec["status"], "applied")

                def until(cond, sec=3):
                    stop = time.time() + sec
                    while time.time() < stop and not cond():
                        root.update()
                        time.sleep(0.02)
                    return cond()

                # UNDO on the card works beside the window and says what it did
                def undone(rid):
                    return next(a for a in ga.history() if a["id"] == rid)["status"] == "undone"
                c._undo()
                self.assertTrue(until(lambda: undone(c.rec["id"])))
                self.assertTrue(until(lambda: any("Undone" in t or "Cofnięte" in t for t in _texts(c.body))))
                # the same from the list of changes
                rec = ga.apply(ga.propose("startup", "opera"))
                self.assertEqual(rec["status"], "applied")
                w = changes_window.open_changes(root, "gpt")
                root.update()
                w._undo(rec["id"])
                self.assertTrue(until(lambda: undone(rec["id"])))
                until(lambda: False, 0.3)
                w.show("startup")
                end = time.time() + 2
                while time.time() < end:
                    root.update()
                    time.sleep(0.02)
                w._close()
                c._close()
        finally:
            ga.set_backend(ga.Backend())
            root.destroy()


if __name__ == "__main__":
    unittest.main()


class DataViewerTest(unittest.TestCase):
    def test_every_section_and_cleanup(self):
        import tkinter as tk
        from ui.components import data_viewer as dv
        d = tempfile.mkdtemp()
        log = os.path.join(d, "hck_gpt_chat.jsonl")
        with open(log, "w", encoding="utf-8") as f:
            for i in range(412):
                f.write('{"time": "t", "question": "q%d", "answer": ["a"]}\n' % i)
        self.assertEqual(dv.count_lines(log), 412)
        root = tk.Tk()
        root.withdraw()
        try:
            with mock.patch.object(dv, "chat_log_path", lambda: log), \
                    mock.patch.object(dv, "proactive_log_path", lambda: os.path.join(d, "p.jsonl")):
                v = dv.open_viewer(root, "chat")
                for sec in ("gpt", "chat", "proactive", "learning", "db", "startup", "files"):
                    v.show(sec)
                    root.update()
                self.assertTrue(dv.cleanup_log(log))
                self.assertEqual(dv.count_lines(log), 0)
                v._close()
        finally:
            root.destroy()
