import json

from gmail.gmail_client import GmailClient
from ai.openai_job_extractor import test
from reporting.job_repository import JobRepository


with open(
    "src/config/config.json",
    encoding="utf-8"
) as f:

    config = json.load(f)

gmail = GmailClient()
repository = JobRepository()

messages = gmail.get_messages(
    config["gmail"]["job_label"],
    config["gmail"]["max_results"]
)

for message in messages:

        email = gmail.get_email(
            message["id"]
        )

        jobs = test(email)
        repository.save_many(jobs)