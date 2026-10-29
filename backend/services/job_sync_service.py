from collections.abc import Callable
from dataclasses import dataclass, field

from ai.openai_job_extractor import test as extract_jobs
from gmail.gmail_client import GmailClient
from jobs.job_scorer import JobScorer
from repositories.job_repository import JobRepository
from repositories.processed_email_repository import ProcessedEmailRepository


@dataclass
class SyncResult:

    # Messages of the label already processed in earlier runs.
    skipped: int = 0

    new_emails: int = 0

    jobs: int = 0

    # (message_id, reason); these stay unprocessed and are retried next run.
    failed: list[tuple[str, str]] = field(default_factory=list)

    # New messages left for the next run because of max_new_emails.
    pending: int = 0

    # Set when Gmail refused to mark an email as read (marking then stops).
    mark_read_error: str | None = None


class JobSyncService:
    """Incremental sync: Gmail -> extraction -> scoring -> persistence (SQLite).

    Messages already stored in processed_emails are ignored without being
    downloaded. It never starts a review or an analysis.
    """

    def __init__(
        self,
        gmail: GmailClient,
        repository: JobRepository,
        scorer: JobScorer,
        processed_emails: ProcessedEmailRepository | None = None,
    ) -> None:
        self.gmail = gmail
        self.repository = repository
        self.scorer = scorer
        self.processed_emails = processed_emails or ProcessedEmailRepository()

    def sync(
        self,
        label: str,
        max_new_emails: int,
        on_progress: Callable[[str], None] | None = None,
        mark_as_read: bool = True,
        on_step: Callable[[int, int, int], None] | None = None,
    ) -> SyncResult:
        result = SyncResult()
        known_ids = self.processed_emails.get_all_ids()
        all_ids = self.gmail.get_all_message_ids(label)
        new_ids = [message_id for message_id in all_ids if message_id not in known_ids]

        result.skipped = len(all_ids) - len(new_ids)
        batch = new_ids[:max_new_emails]
        result.pending = len(new_ids) - len(batch)

        if on_step:
            on_step(0, len(batch), 0)

        for index, message_id in enumerate(batch, start=1):
            try:
                email = self.gmail.get_email(message_id)
                jobs = extract_jobs(email)
                for job in jobs:
                    job.score = self.scorer.score(job)

                # Jobs and message_id are committed together: a crash can
                # neither lose the jobs of a "processed" email nor skip it.
                with self.repository.transaction():
                    self.repository.save_many(jobs)
                    self.processed_emails.mark_processed(message_id)
            except Exception as error:
                result.failed.append((message_id, f"{type(error).__name__}: {error}"))
                if on_progress:
                    on_progress(f"Email {message_id} failed: {error}")
                if on_step:
                    on_step(index, len(batch), result.jobs)
                continue

            result.new_emails += 1
            result.jobs += len(jobs)
            if on_step:
                on_step(index, len(batch), result.jobs)
            if on_progress:
                on_progress(f"Email {message_id}: {len(jobs)} job(s)")

            # Best effort and after the commit: a failure here (e.g. the token
            # still has the old read-only scope) never undoes the processing.
            if mark_as_read and not result.mark_read_error:
                try:
                    self.gmail.mark_as_read(message_id)
                except Exception as error:
                    result.mark_read_error = f"{type(error).__name__}: {error}"
                    if on_progress:
                        on_progress(f"Could not mark emails as read: {error}")

        return result
