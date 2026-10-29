from google.oauth2.credentials import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify"
]


class AuthManager:

    @staticmethod
    def get_credentials():

        return Credentials.from_authorized_user_file(
            "backend/auth/token.json",
            SCOPES
        )