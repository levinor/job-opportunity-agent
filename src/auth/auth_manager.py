from google.oauth2.credentials import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly"
]


class AuthManager:

    @staticmethod
    def get_credentials():

        return Credentials.from_authorized_user_file(
            "src/auth/token.json",
            SCOPES
        )