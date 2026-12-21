"""One test started on its own (`python -m unittest tests.test_x`) gets the same
empty data folder as a whole run (2026-12-21): without this it wrote into the
developer's files and into the chat's memory."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_000_isolation  # noqa: E402,F401  (sets PCW_APP_DIR and PCW_LOG_DIR)
