"""TURBO and Remote Desktop: the service that carries the screen stays."""
import unittest
from unittest import mock

from core import turbo_manager as t


class TestRemote(unittest.TestCase):

    def _stopped(self, remote):
        cls = next(v for v in vars(t).values() if isinstance(v, type) and hasattr(v, "stop_profile"))
        m, asked = cls(), []
        with mock.patch.object(t, "_remote_session", return_value=remote), \
                mock.patch.object(m, "get_service_statuses", side_effect=lambda s: {x: "running" for x in s}), \
                mock.patch.object(m, "_sc", side_effect=lambda verb, s: (asked.append(s), (True, ""))[1]), \
                mock.patch.object(t.journal, "begin", return_value="x"), \
                mock.patch.object(t.journal, "close"):
            m.stop_profile("gaming")
        return asked

    def test_stays_while_somebody_works_over_it(self):
        self.assertNotIn("TermService", self._stopped(True))
        self.assertIn("Fax", self._stopped(True))

    def test_is_stopped_otherwise(self):
        self.assertIn("TermService", self._stopped(False))


if __name__ == "__main__":
    unittest.main()
