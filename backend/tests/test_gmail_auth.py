import os
import sys
import tempfile
import unittest
from contextlib import nullcontext
from pathlib import Path
from unittest import mock

import google_auth_httplib2
import httplib2
from google.auth.exceptions import RefreshError

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from auth import auth_manager  # noqa: E402
from services.job_sync_service import JobSyncService  # noqa: E402


class GmailAuthTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.token_path = Path(self.directory.name) / "token.json"
        self.token_path.write_text("original", encoding="utf-8")
        self.credentials_path = Path(self.directory.name) / "credentials.json"
        self.patches = [
            mock.patch.object(auth_manager, "TOKEN_PATH", self.token_path),
            mock.patch.object(auth_manager, "CLIENT_SECRETS_PATH", self.credentials_path),
        ]
        for patch in self.patches:
            patch.start()
            self.addCleanup(patch.stop)

    def test_revoked_token_reauthorizes_and_retries_the_request(self):
        old = mock.Mock()
        old.before_request.side_effect = RefreshError(
            "invalid_grant: Token has been expired or revoked.",
            {"error": "invalid_grant"},
        )
        new = mock.Mock(spec=auth_manager.Credentials)
        new.to_json.return_value = "new token"
        flow = mock.Mock()
        flow.run_local_server.return_value = new
        with mock.patch.object(auth_manager.Credentials, "from_authorized_user_file", return_value=old), \
             mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file", return_value=flow) as create_flow:
            credentials = auth_manager.AuthManager.get_credentials()
            headers = {}
            credentials.before_request(mock.sentinel.request, "GET", "https://gmail.test", headers)

        create_flow.assert_called_once_with(str(self.credentials_path), auth_manager.SCOPES)
        flow.run_local_server.assert_called_once_with(port=0)
        new.before_request.assert_called_once_with(mock.sentinel.request, "GET", "https://gmail.test", headers)
        self.assertEqual(self.token_path.read_text(encoding="utf-8"), "new token")

    def test_explicit_refresh_recovers_from_invalid_grant(self):
        old = mock.Mock()
        old.refresh.side_effect = RefreshError("invalid_grant: revoked", {"error": "invalid_grant"})
        new = mock.Mock(spec=auth_manager.Credentials)
        new.to_json.return_value = "new token"
        flow = mock.Mock()
        flow.run_local_server.return_value = new
        with mock.patch.object(auth_manager.Credentials, "from_authorized_user_file", return_value=old), \
             mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file", return_value=flow):
            credentials = auth_manager.AuthManager.get_credentials()
            credentials.refresh(mock.sentinel.request)
            credentials.before_request(mock.sentinel.request, "GET", "https://gmail.test", {})
        new.before_request.assert_called_once()
        self.assertEqual(self.token_path.read_text(encoding="utf-8"), "new token")

    def test_other_refresh_errors_do_not_open_browser(self):
        old = mock.Mock()
        old.before_request.side_effect = RefreshError("server_error", {"error": "server_error"})
        with mock.patch.object(auth_manager.Credentials, "from_authorized_user_file", return_value=old), \
             mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file") as create_flow:
            credentials = auth_manager.AuthManager.get_credentials()
            with self.assertRaises(RefreshError):
                credentials.before_request(mock.sentinel.request, "GET", "https://gmail.test", {})
        create_flow.assert_not_called()
        self.assertEqual(self.token_path.read_text(encoding="utf-8"), "original")

    def test_failed_authorization_preserves_existing_token(self):
        old = mock.Mock()
        old.before_request.side_effect = RefreshError("invalid_grant: revoked", {"error": "invalid_grant"})
        flow = mock.Mock()
        flow.run_local_server.side_effect = RuntimeError("authorization cancelled")
        with mock.patch.object(auth_manager.Credentials, "from_authorized_user_file", return_value=old), \
             mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file", return_value=flow):
            credentials = auth_manager.AuthManager.get_credentials()
            with self.assertRaisesRegex(RuntimeError, "authorization cancelled"):
                credentials.before_request(mock.sentinel.request, "GET", "https://gmail.test", {})
        self.assertEqual(self.token_path.read_text(encoding="utf-8"), "original")

    def test_missing_token_starts_authorization(self):
        self.token_path.unlink()
        new = mock.Mock(spec=auth_manager.Credentials)
        new.to_json.return_value = "new token"
        flow = mock.Mock()
        flow.run_local_server.return_value = new
        with mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file", return_value=flow):
            credentials = auth_manager.AuthManager.get_credentials()
            credentials.before_request(mock.sentinel.request, "GET", "https://gmail.test", {})
        new.before_request.assert_called_once()
        self.assertEqual(self.token_path.read_text(encoding="utf-8"), "new token")

    def test_valid_credentials_are_used_without_authorization(self):
        old = mock.Mock(spec=auth_manager.Credentials)
        with mock.patch.object(auth_manager.Credentials, "from_authorized_user_file", return_value=old), \
             mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file") as create_flow:
            credentials = auth_manager.AuthManager.get_credentials()
            credentials.before_request(mock.sentinel.request, "GET", "https://gmail.test", {})
        create_flow.assert_not_called()
        old.before_request.assert_called_once()

    def test_google_authorized_http_sends_request_after_reauthorization(self):
        old = mock.Mock(spec=auth_manager.Credentials)
        old.before_request.side_effect = RefreshError("invalid_grant: revoked")
        new = mock.Mock(spec=auth_manager.Credentials)
        new.to_json.return_value = "new token"
        new.before_request.side_effect = lambda request, method, url, headers: headers.update(
            {"authorization": "Bearer renewed"}
        )
        flow = mock.Mock()
        flow.run_local_server.return_value = new
        http = mock.Mock()
        http.request.return_value = (httplib2.Response({"status": "200"}), b"ok")
        with mock.patch.object(auth_manager.Credentials, "from_authorized_user_file", return_value=old), \
             mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file", return_value=flow):
            credentials = auth_manager.AuthManager.get_credentials()
            response, content = google_auth_httplib2.AuthorizedHttp(credentials, http=http).request(
                "https://gmail.test", "GET"
            )
        self.assertEqual(response.status, 200)
        self.assertEqual(content, b"ok")
        self.assertEqual(http.request.call_args.kwargs["headers"]["authorization"], "Bearer renewed")

    def test_rejected_new_credentials_do_not_start_another_flow(self):
        old = mock.Mock(spec=auth_manager.Credentials)
        old.before_request.side_effect = RefreshError("invalid_grant: revoked")
        new = mock.Mock(spec=auth_manager.Credentials)
        new.before_request.side_effect = RefreshError("invalid_grant: rejected")
        new.to_json.return_value = "new token"
        flow = mock.Mock()
        flow.run_local_server.return_value = new
        with mock.patch.object(auth_manager.Credentials, "from_authorized_user_file", return_value=old), \
             mock.patch.object(auth_manager.InstalledAppFlow, "from_client_secrets_file", return_value=flow):
            credentials = auth_manager.AuthManager.get_credentials()
            with self.assertRaises(auth_manager.GmailAuthorizationError):
                credentials.before_request(mock.sentinel.request, "GET", "https://gmail.test", {})
        flow.run_local_server.assert_called_once()


class GmailAuthorizationPropagationTests(unittest.TestCase):
    def setUp(self):
        self.gmail = mock.Mock()
        self.repository = mock.Mock()
        self.repository.transaction.return_value = nullcontext()
        self.processed = mock.Mock()
        self.processed.get_all_ids.return_value = set()
        self.service = JobSyncService(
            self.gmail, self.repository, mock.Mock(), self.processed
        )

    def test_sync_reports_authorization_failure_during_message_or_mark_read(self):
        self.gmail.get_all_message_ids.return_value = ["one"]
        with mock.patch("services.job_sync_service.extract_jobs", return_value=[]):
            for operation in ("get_email", "mark_as_read"):
                with self.subTest(operation=operation):
                    self.gmail.reset_mock(side_effect=True)
                    getattr(self.gmail, operation).side_effect = auth_manager.GmailAuthorizationError("cancelled")
                    with self.assertRaisesRegex(auth_manager.GmailAuthorizationError, "cancelled"):
                        self.service.sync("jobs", 1)

    def test_link_repair_reports_authorization_failure_during_search_or_fetch(self):
        target = mock.Mock(job_id="1", title="Engineer", company="Company")
        self.repository.get_jobs_missing_url.return_value = [target]
        self.gmail.search_message_ids.return_value = ["one"]
        for operation in ("search_message_ids", "get_email"):
            with self.subTest(operation=operation):
                self.gmail.reset_mock(side_effect=True)
                getattr(self.gmail, operation).side_effect = auth_manager.GmailAuthorizationError("cancelled")
                with self.assertRaisesRegex(auth_manager.GmailAuthorizationError, "cancelled"):
                    self.service.repair_missing_urls("jobs")


if __name__ == "__main__":
    unittest.main()
