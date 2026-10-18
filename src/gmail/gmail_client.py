from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly"
]

creds = Credentials.from_authorized_user_file(
    "src/auth/token.json",
    SCOPES
)

service = build(
    "gmail",
    "v1",
    credentials=creds
)

results = service.users().messages().list(
    userId="me",
    labelIds=["Label_4961274221813533233"],
    maxResults=20
).execute()

messages = results.get("messages", [])

print(f"Correos encontrados: {len(messages)}")

for message in messages:

    msg = service.users().messages().get(
        userId="me",
        id=message["id"]
    ).execute()

    headers = msg["payload"]["headers"]

    subject = ""
    sender = ""

    for header in headers:
        if header["name"] == "Subject":
            subject = header["value"]

        if header["name"] == "From":
            sender = header["value"]

    print("\n----------------")
    print(f"From: {sender}")
    print(f"Subject: {subject}")
    print("----------------\n") 