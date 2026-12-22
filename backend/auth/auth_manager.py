import os
import tempfile
from pathlib import Path

from google.auth.credentials import Credentials as BaseCredentials
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

AUTH_DIR = Path(__file__).resolve().parent
TOKEN_PATH = AUTH_DIR / "token.json"
CLIENT_SECRETS_PATH = AUTH_DIR / "credentials.json"
SCOPES = ["https://www.googleapis.com/auth/gmail.modify"]


class GmailAuthorizationError(RuntimeError):
    """Gmail authorization failed and the current operation must stop."""


def _is_invalid_grant(error: RefreshError) -> bool:
    if len(error.args) > 1 and isinstance(error.args[1], dict):
        return error.args[1].get("error") == "invalid_grant"
    return bool(error.args) and str(error.args[0]).split(":", 1)[0] == "invalid_grant"


def _authorize() -> Credentials:
    try:
        print("Gmail authorization required; opening the browser...")
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS_PATH), SCOPES)
        credentials = flow.run_local_server(port=0)
        if not isinstance(credentials, Credentials):
            raise TypeError("Expected Google OAuth user credentials")
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=TOKEN_PATH.parent, delete=False
        ) as token_file:
            temp_path = Path(token_file.name)
            try:
                token_file.write(credentials.to_json())
                token_file.close()
                os.replace(temp_path, TOKEN_PATH)
            finally:
                token_file.close()
                temp_path.unlink(missing_ok=True)
        return credentials
    except Exception as error:
        raise GmailAuthorizationError(f"Gmail authorization failed: {error}") from error


class _RecoveringCredentials(BaseCredentials):
    def __init__(self, credentials: Credentials) -> None:
        super().__init__()
        self._credentials = credentials

    def before_request(self, request, method, url, headers) -> None:
        try:
            self._credentials.before_request(request, method, url, headers)
        except RefreshError as error:
            if not _is_invalid_grant(error):
                raise
            self._credentials = _authorize()
            try:
                self._credentials.before_request(request, method, url, headers)
            except RefreshError as retry_error:
                if _is_invalid_grant(retry_error):
                    raise GmailAuthorizationError(
                        f"New Gmail credentials were rejected: {retry_error}"
                    ) from retry_error
                raise

    def refresh(self, request) -> None:
        try:
            self._credentials.refresh(request)
        except RefreshError as error:
            if not _is_invalid_grant(error):
                raise
            self._credentials = _authorize()


class AuthManager:
    @staticmethod
    def get_credentials() -> BaseCredentials:
        if TOKEN_PATH.exists():
            credentials = Credentials.from_authorized_user_file(str(TOKEN_PATH), SCOPES)
        else:
            credentials = _authorize()
        return _RecoveringCredentials(credentials)
