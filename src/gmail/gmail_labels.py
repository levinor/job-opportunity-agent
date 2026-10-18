from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly"
]

creds = Credentials.from_authorized_user_file(
    "src/auth/token.json",
    SCOPES
)

service = build("gmail", "v1", credentials=creds)

labels = service.users().labels().list(
    userId="me"
).execute()

for label in labels["labels"]:
    print(f"{label['id']} -> {label['name']}")