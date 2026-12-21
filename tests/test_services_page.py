"""The Services page, clicked from "Stop" to "Start" (2026-12-21). `sc` and
the questions are faked: no service of this computer is touched."""
import os
import tempfile
import time
import tkinter as tk
import unittest
from unittest import mock

import ui.pages.services_manager as sm


class StopAndStart(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.dir = tempfile.mkdtemp()
        self.now = {n: "running" for n in (e[0] for e in sm._CATALOGUE)}
        self.sent = []
        for name, value in (("_SVC_LOG", os.path.join(self.dir, "logs", "service_changes.log")),
                            ("_SVC_PREFS_PATH", os.path.join(self.dir, "prefs.json")), ("_sc_run", self._sc)):
            p = mock.patch.object(sm, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(sm.messagebox, "askyesno", return_value=True)
        self.ask = p.start()
        self.addCleanup(p.stop)
        from ui import bg
        p = mock.patch.object(bg, "run", lambda _w, work, done, name="": done(work()))
        p.start()
        self.addCleanup(p.stop)

    def _sc(self, args):
        self.sent.append(tuple(args))
        self.now[args[1]] = "running" if args[0] == "start" else "stopped"
        return True, ""

    def _page(self, admin=True):
        page = tk.Frame(self.root)
        page.pack()
        held = {}
        real = sm.OperatorDrawer

        def drawer(*a, **kw):
            held["d"] = real(*a, **kw)
            return held["d"]
        with mock.patch.object(sm, "OperatorDrawer", drawer):
            sm._render(page, dict(self.now), admin)
        self.root.update()
        return page, held["d"]

    def _search(self, page, words):
        """Print Spooler is behind "Show more": people find it by typing."""
        box = next(w for f in page.winfo_children() for w in f.winfo_children() if isinstance(w, tk.Entry))
        box.delete(0, "end")
        box.insert(0, words)
        end = time.time() + 3
        while time.time() < end and not any(str(x.cget("text")).strip() == "spooler" for x in self._labels(page)):
            self.root.update()
            time.sleep(0.02)

    def _click(self, page, service):
        """The Stop/Start text of the row that shows *service*."""
        todo = [page]
        while todo:
            w = todo.pop()
            todo.extend(w.winfo_children())
            if isinstance(w, tk.Label) and str(w.cget("text")).strip() == service:
                row = w.master.master.master
                for b in self._labels(row):
                    if str(b.cget("cursor")) == "hand2" and str(b.cget("padx")) == "12":
                        b.event_generate("<Button-1>")
                        self.root.update()
                        return str(b.cget("text"))
        self.fail(f"{service} has no button")

    def _labels(self, w):
        for c in w.winfo_children():
            if isinstance(c, tk.Label):
                yield c
            yield from self._labels(c)

    def test_a_stopped_service_can_be_started_again(self):
        page, d = self._page()
        self._search(page, "print spooler")
        self._click(page, "spooler")
        self.assertTrue(d.is_queued("spooler"))
        d._confirm()
        self.root.update()
        self.assertEqual(self.sent, [("stop", "spooler")])
        self._click(page, "spooler")
        d._confirm()
        self.root.update()
        self.assertEqual(self.sent, [("stop", "spooler"), ("start", "spooler")])
        self.assertEqual(self.now["spooler"], "running")
        with open(sm._SVC_LOG, encoding="utf-8") as f:
            self.assertEqual(len(f.readlines()), 2)

    def test_a_no_changes_nothing(self):
        self.ask.return_value = False
        page, d = self._page()
        self._search(page, "print spooler")
        self._click(page, "spooler")
        d._confirm()
        self.root.update()
        self.assertEqual(self.sent, [])
        self.assertFalse(os.path.exists(sm._SVC_LOG))


if __name__ == "__main__":
    unittest.main()
