import os
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from services import sync_runner  # noqa: E402
from services.sync_status import SyncStatus  # noqa: E402


class SyncRunnerTests(unittest.TestCase):
    def test_try_start_refuses_a_second_sync(self):
        status = SyncStatus()
        self.assertTrue(status.try_start())
        self.assertFalse(status.try_start())
        status.finish("done")
        self.assertTrue(status.try_start())

    def test_start_sync_runs_once_and_reports_the_result(self):
        status = SyncStatus()
        release = threading.Event()
        calls = []

        def fake_work():
            calls.append(1)
            release.wait(5)
            status.finish("ok")

        with mock.patch.object(sync_runner, "sync_status", status), mock.patch.object(sync_runner, "_work", fake_work):
            thread = sync_runner.start_sync()
            self.assertIsNotNone(thread)
            self.assertIsNone(sync_runner.start_sync())  # still running
            release.set()
            thread.join(5)
        self.assertEqual(len(calls), 1)
        self.assertEqual(status.snapshot()["state"], "finished")

    def test_a_failing_sync_is_reported_and_can_be_retried(self):
        status = SyncStatus()
        with mock.patch.object(sync_runner, "sync_status", status), mock.patch.dict(
            sys.modules, {"sync": mock.Mock(run_sync=mock.Mock(side_effect=RuntimeError("no token")), describe=str)}
        ):
            sync_runner.start_sync().join(5)
            self.assertEqual(status.snapshot()["state"], "failed")
            self.assertIn("no token", status.snapshot()["message"])
            self.assertIsNotNone(sync_runner.start_sync())


if __name__ == "__main__":
    unittest.main()
