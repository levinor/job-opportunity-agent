import json
import webbrowser

from gmail.gmail_client import GmailClient
from ai.openai_job_extractor import test
from reporting.job_repository import JobRepository
from jobs.job_scorer import JobScorer
from services.review_page_service import ReviewPageService


with open(
    "src/config/config.json",
    encoding="utf-8"
) as f:

    config = json.load(f)

gmail = GmailClient()
repository = JobRepository()
scorer = JobScorer()
review_page = ReviewPageService(repository)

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

review_page_path = review_page.generate_review_page()
webbrowser.open(review_page_path.resolve().as_uri())