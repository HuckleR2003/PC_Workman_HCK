"""tests/run_all.py - every test file in its own Python process.

    python tests/run_all.py                       all files
    python tests/run_all.py test_text_fits.py     only these
    python tests/run_all.py --screen 1024x768     as on a small screen (the GitHub runner has one)

Why not one process (2026-12-13): over a thousand tests open and close real windows. In one process the
leftovers of one file reach the next: Tk objects of a closed window freed by a background thread end Python
with "Tcl_AsyncDelete: async handler deleted by the wrong thread", in a different test every time. A file on
its own starts clean, and gets an empty data folder of its own.

A file whose Python process dies (not a failed test) is run once more, and the summary says so.
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIMIT = 600          # seconds for one file

CHILD = r"""
import os, sys, unittest, warnings
pattern, screen = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.getcwd())
if screen != "-":
    import tkinter as tk
    w, h = (int(x) for x in screen.split("x"))
    tk.Misc.winfo_screenwidth = lambda self: w
    tk.Misc.winfo_screenheight = lambda self: h
warnings.simplefilter("ignore")
sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
import test_000_main_thread_gc            # every file runs alone, so the guard is loaded for each of them
suite = unittest.defaultTestLoader.discover("tests", pattern=pattern)
r = unittest.TextTestRunner(verbosity=1, stream=sys.stderr, warnings="ignore").run(suite)
print("@@", r.testsRun, len(r.failures) + len(r.errors) + len(r.unexpectedSuccesses), len(r.skipped), flush=True)
sys.stderr.flush()
os._exit(0 if r.wasSuccessful() else 1)      # no interpreter shutdown: daemon threads of the app are still alive
"""


def run(name, screen):
    with tempfile.TemporaryDirectory(prefix="pcw_tests_", ignore_cleanup_errors=True) as data:
        env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", MPLBACKEND="Agg", PCW_APP_DIR=data)
        try:
            p = subprocess.run([sys.executable, "-c", CHILD, name, screen], cwd=ROOT, env=env, timeout=LIMIT,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
            code, out = p.returncode, p.stdout or ""
        except subprocess.TimeoutExpired as e:
            raw = e.stdout or b""
            code, out = -1, (raw if isinstance(raw, str) else raw.decode("utf-8", "replace")) + f"\nstopped after {LIMIT} s"
    line = next((ln for ln in reversed(out.splitlines()) if ln.startswith("@@ ")), "")
    return code, out, tuple(int(x) for x in line.split()[1:]) if line else None


def main(argv):
    screen = "-"
    if "--screen" in argv:
        i = argv.index("--screen")
        screen = argv[i + 1]
        del argv[i:i + 2]
    files = argv or sorted(f for f in os.listdir(HERE) if f.startswith("test_") and f.endswith(".py"))
    total = skipped = 0
    bad, again, t0 = [], [], time.time()
    for name in files:
        t = time.time()
        code, out, n = run(name, screen)
        if n is None:                         # the process died before its summary
            again.append(name)
            code, out, n = run(name, screen)
        total += n[0] if n else 0
        skipped += n[2] if n else 0
        ok = code == 0 and n is not None
        print(f"{'ok  ' if ok else 'FAIL'} {name:<46} {n[0] if n else '?':>4} tests {time.time() - t:6.1f} s", flush=True)
        if not ok:
            bad.append(name)
            print(out[-12000:], flush=True)
    print("-" * 70)
    print(f"{total} tests in {len(files)} files, {skipped} skipped, {time.time() - t0:.0f} s")
    if again:
        print("Python stopped and the file was run again:", ", ".join(again))
    print("FAILED: " + ", ".join(bad) if bad else "OK")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
