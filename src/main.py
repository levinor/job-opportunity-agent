import json

from gmail.gmail_client import GmailClient

with open(
    "src/config/config.json",
    encoding="utf-8"
) as f:

    config = json.load(f)

gmail = GmailClient()

messages = gmail.get_messages(
    config["gmail"]["job_label"],
    config["gmail"]["max_results"]
)

for message in messages:

    headers = gmail.get_message_headers(
        message["id"]
    )

    print(headers.get("From"))
    print(headers.get("Subject"))