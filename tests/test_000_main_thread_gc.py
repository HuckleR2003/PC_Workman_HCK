"""tests.test_000_main_thread_gc (2026-12-07): the suite collects garbage on
the main thread only.

The full suite aborted now and then with "Tcl_AsyncDelete: async handler
deleted by the wrong thread", each time in a different test (test_sidebar,
test_phase2_process_center, test_remembers...). Cause: hundreds of tests
create and destroy their own tk.Tk(). A destroyed root's Python objects sit
in reference cycles, and Python's automatic garbage collector frees them in
whichever thread happens to allocate next - often a background thread of
the code under test. Freeing a Tcl interpreter outside its own thread
aborts the whole process.

The app does not hit this: its main window lives until exit and the splash
root is created and destroyed in its own thread. So the fix belongs to the
suite: automatic collection is off (reference counting still frees almost
everything), and the cycles are collected right after every root is
destroyed, on the main thread.

unittest discover imports every test module before running any test, and
this one sorts first, so it is in place for the whole run.
"""
import gc
import threading
import tkinter
import unittest

gc.disable()

_orig_destroy = tkinter.Tk.destroy


def _destroy_then_collect(self):
    _orig_destroy(self)
    if threading.current_thread() is threading.main_thread():
        gc.collect()


if not getattr(tkinter.Tk.destroy, "_pcw_collects", False):
    _destroy_then_collect._pcw_collects = True
    tkinter.Tk.destroy = _destroy_then_collect


class TestMainThreadGC(unittest.TestCase):

    def test_guard_in_place(self):
        self.assertFalse(gc.isenabled())
        self.assertTrue(getattr(tkinter.Tk.destroy, "_pcw_collects", False))


if __name__ == "__main__":
    unittest.main()
