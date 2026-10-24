from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials

import json

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify"
]

from pathlib import Path

AUTH_DIR = Path(__file__).resolve().parent

flow = InstalledAppFlow.from_client_secrets_file(
    str(AUTH_DIR / "credentials.json"),
    SCOPES
)

creds = flow.run_local_server(port=0)

with open(AUTH_DIR / "token.json", "w") as token:
    token.write(creds.to_json())

print("Token guardado correctamente")