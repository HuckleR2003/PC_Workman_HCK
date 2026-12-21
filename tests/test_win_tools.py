"""utils/win_tools.py: Windows' tools by full path, no shell, no way to
smuggle a command in a file name (2026-12-12)."""
import ast
import glob
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

from utils import win_tools as wt

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _sources():
    files = ["startup.py", "import_core.py"]
    for d in ("core", "ui", "hck_gpt", "utils", "hck_stats_engine"):
        files += glob.glob(d + "/**/*.py", root_dir=_ROOT, recursive=True)
    for rel in files:
        with open(os.path.join(_ROOT, rel), encoding="utf-8") as f:
            yield rel, ast.parse(f.read())


class TestNobodyGoesAround(unittest.TestCase):

    def test_no_shell_and_no_short_names(self):
        bad = []
        for rel, tree in _sources():
            for n in ast.walk(tree):
                if not isinstance(n, ast.Call):
                    continue
                fn = ast.unparse(n.func)
                where = f"{rel}:{n.lineno}"
                if fn in ("os.system", "os.popen"):
                    bad.append(f"{where} {fn}")
                for k in n.keywords:
                    if k.arg == "shell" and not (isinstance(k.value, ast.Constant) and k.value.value is False):
                        bad.append(f"{where} shell=")
                if fn.rsplit(".", 1)[-1] in ("run", "Popen", "call", "check_output", "check_call") and n.args:
                    a = n.args[0]
                    first = a.elts[0] if isinstance(a, (ast.List, ast.Tuple)) and a.elts else a
                    if isinstance(first, ast.BinOp) and isinstance(first.left, ast.List) and first.left.elts:
                        first = first.left.elts[0]
                    if isinstance(first, (ast.Constant, ast.JoinedStr)) and "subprocess" in ast.unparse(tree):
                        if isinstance(getattr(first, "value", ""), str) or isinstance(first, ast.JoinedStr):
                            bad.append(f"{where} {ast.unparse(first)[:40]}")
            # command lists built first and started later
            for n in ast.walk(tree):
                if isinstance(n, ast.List) and len(n.elts) > 1 and isinstance(n.elts[0], ast.Constant):
                    v, second = n.elts[0].value, n.elts[1]
                    if isinstance(v, str) and v.lower().removesuffix(".exe") in (
                            "sc", "powercfg", "powershell", "cmd", "wmic", "dism", "schtasks", "pnputil", "reg"):
                        if isinstance(second, ast.Constant) and str(second.value)[:1] not in ("/", "-") \
                                and v.lower() != "sc":
                            continue                   # a list of program names, not a command
                        bad.append(f"{rel}:{n.lineno} [{v!r}, ...]")
        self.assertEqual(bad, [], "use utils/win_tools.win_tool()")


class TestPaths(unittest.TestCase):

    def test_full_paths_that_exist(self):
        for name in ("sc", "powercfg", "wevtutil", "ipconfig", "pnputil", "schtasks", "dism", "taskmgr",
                     "control", "powershell", "explorer", "devmgmt.msc", "services.msc", "taskschd.msc",
                     "msinfo32", "msconfig"):
            p = wt.win_tool(name)
            self.assertTrue(os.path.isabs(p), p)
            self.assertTrue(os.path.isfile(p), p)

    def test_unknown_names_are_refused(self):
        with self.assertRaises(ValueError):
            wt.win_tool("format")

    def test_environment_cannot_move_them(self):
        with mock.patch.dict(os.environ, {"SystemRoot": r"C:\evil", "WINDIR": r"C:\evil"}), \
                mock.patch.dict(wt._CACHE, clear=True):
            self.assertNotIn("evil", wt.win_tool("sc"))


class TestQuotes(unittest.TestCase):

    def test_a_file_name_cannot_run_a_command(self):
        """One real PowerShell: the whole name comes back as text."""
        mark = os.path.join(tempfile.mkdtemp(), "ran.txt")
        names = ["plain.exe", "it's.exe", f"a'; Set-Content '{mark}' x; 'b.exe",
                 f"a\u2019; Set-Content \u2018{mark}\u2019 x; \u2019b.exe", "$env:USERNAME `n.exe"]
        script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                  + "; ".join(f"[Console]::WriteLine({wt.ps_quote(n)})" for n in names))
        r = subprocess.run([wt.win_tool("powershell"), "-NoProfile", "-NonInteractive", "-Command", script],
                           capture_output=True, timeout=60, creationflags=_NO_WINDOW)
        self.assertEqual(r.stdout.decode("utf-8").splitlines(), names)
        self.assertFalse(os.path.exists(mark), "the name was run as a command")

    def test_signature_check_uses_it(self):
        from core import process_guard as pg
        seen = {}

        def _run(cmd, **kw):
            seen["cmd"] = cmd
            return mock.Mock(stdout="Valid|CN=X")
        owner = next(c for c in vars(pg).values()
                     if isinstance(c, type) and hasattr(c, "_powershell_authenticode"))
        with mock.patch.object(pg.subprocess, "run", _run):
            owner._powershell_authenticode("C:\\a'; calc; '.exe")
        self.assertIn("'C:\\a''; calc; ''.exe'", seen["cmd"][-1])


class TestRestart(unittest.TestCase):

    def test_waits_for_the_copy_before_it(self):
        with mock.patch.object(sys, "argv", ["startup.py", "--x", wt.WAIT_FLAG, "1"]):
            cmd = wt.restart_command(["--page", "cleanup"])
        self.assertEqual(cmd.count(wt.WAIT_FLAG), 1, "the old one is not carried over")
        self.assertEqual(cmd[-5:], ["--x", "--page", "cleanup", wt.WAIT_FLAG, str(os.getpid())])
        c = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(1.2)"], creationflags=_NO_WINDOW)
        with mock.patch("psutil.Process.create_time", return_value=1.0):
            t = time.time()
            wt.wait_for_previous(["x", wt.WAIT_FLAG, str(c.pid)], timeout=10)
        self.assertGreater(time.time() - t, 0.5)
        c.wait(timeout=5)

    def test_nothing_to_wait_for(self):
        t = time.time()
        wt.wait_for_previous(["x"])
        wt.wait_for_previous(["x", wt.WAIT_FLAG, "abc"])
        wt.wait_for_previous(["x", wt.WAIT_FLAG, "999999"])
        self.assertLess(time.time() - t, 1)


if __name__ == "__main__":
    unittest.main()
