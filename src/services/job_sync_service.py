from ai.openai_job_extractor import test as extract_jobs
from gmail.gmail_client import GmailClient
from jobs.job_scorer import JobScorer
from reporting.job_repository import JobRepository


class JobSyncService:
    """Daily sync: Gmail -> extraction -> scoring -> persistence (SQLite).

    It never starts a review or an analysis.
    """

    def __init__(
        self,
        gmail: GmailClient,
        repository: JobRepository,
        scorer: JobScorer,
    ) -> None:
        self.gmail = gmail
        self.repository = repository
        self.scorer = scorer

    def sync(self, label: str, max_results: int) -> int:
        processed = 0
        for message in self.gmail.get_messages(label, max_results):
            email = self.gmail.get_email(message["id"])
            jobs = extract_jobs(email)
            for job in jobs:
                job.score = self.scorer.score(job)
            self.repository.save_many(jobs)
            processed += len(jobs)
        return processed
