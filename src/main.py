import json

from gmail.gmail_client import GmailClient
from ai.openai_job_extractor import test
from reporting.job_repository import JobRepository
from jobs.job_scorer import JobScorer
from services.job_selection_service import JobSelectionService


with open(
    "src/config/config.json",
    encoding="utf-8"
) as f:

    config = json.load(f)

gmail = GmailClient()
repository = JobRepository()
scorer = JobScorer()
selector = JobSelectionService(repository)

messages = gmail.get_messages(
    config["gmail"]["job_label"],
    config["gmail"]["max_results"]
)

for message in messages:

    email = gmail.get_email(
        message["id"]
    )

    jobs = test(email)

    for job in jobs:
        job.score = scorer.score(job)

    repository.save_many(jobs)

print("Jobs selected for deep analysis:")
for job in selector.select_for_deep_analysis():
    print(f"{job.score} - {job.title}")