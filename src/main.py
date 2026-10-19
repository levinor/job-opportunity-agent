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

        email = gmail.get_email(
            message["id"]
        )

        print(email.subject)

        print(email.body[:1000])

        print("-" * 50)