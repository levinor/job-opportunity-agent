import re
from collections.abc import Callable
from dataclasses import dataclass, field
from urllib.parse import urlparse

from ai.openai_job_extractor import extract_jobs
from auth.auth_manager import GmailAuthorizationError
from gmail.gmail_client import GmailClient
from jobs.email_links import find_matching_body_url
from jobs.job_scorer import JobScorer
from models.job_opportunity import JobOpportunity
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


@dataclass
class LinkRepairResult:
    missing_jobs: int = 0
    searched_messages: int = 0
    restored: int = 0
    failed: list[tuple[str, str]] = field(default_factory=list)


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
            except GmailAuthorizationError:
                raise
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
                except GmailAuthorizationError:
                    raise
                except Exception as error:
                    result.mark_read_error = f"{type(error).__name__}: {error}"
                    if on_progress:
                        on_progress(f"Could not mark emails as read: {error}")

        return result

    def repair_missing_urls(
        self,
        label: str,
        on_progress: Callable[[str], None] | None = None,
        on_step: Callable[[int, int, int], None] | None = None,
    ) -> LinkRepairResult:
        targets = self.repository.get_jobs_missing_url()
        result = LinkRepairResult(missing_jobs=len(targets))
        if not targets:
            return result

        message_targets: dict[str, dict[str, JobOpportunity]] = {}
        for target in targets:
            if not target.title or not target.company:
                continue
            query = f"{_gmail_phrase(target.title)} {_gmail_phrase(target.company)}"
            try:
                message_ids = self.gmail.search_message_ids(label, query)
            except GmailAuthorizationError:
                raise
            except Exception as error:
                result.failed.append(
                    (str(target.job_id), f"{type(error).__name__}: {error}")
                )
                if on_progress:
                    on_progress(
                        f"Link search failed for job {target.job_id}: {error}"
                    )
                continue
            for message_id in message_ids:
                message_targets.setdefault(message_id, {})[
                    str(target.job_id)
                ] = target

        total = len(message_targets)
        if on_step:
            on_step(0, total, 0)

        resolved: set[str] = set()
        for index, (message_id, message_target_map) in enumerate(
            message_targets.items(), start=1
        ):
            message_target_map = {
                job_id: target for job_id, target in message_target_map.items()
                if job_id not in resolved
            }
            if not message_target_map:
                if on_step:
                    on_step(index, total, result.restored)
                continue
            result.searched_messages += 1
            try:
                email = self.gmail.get_email(message_id)
                for job_id, target in message_target_map.items():
                    url = find_matching_body_url(
                        target.title, target.company, email.body
                    )
                    if url:
                        if self.repository.update_url_if_missing(job_id, url):
                            result.restored += 1
                        resolved.add(job_id)
                message_target_map = {
                    job_id: target
                    for job_id, target in message_target_map.items()
                    if job_id not in resolved
                }
                if not message_target_map:
                    if on_step:
                        on_step(index, total, result.restored)
                    if on_progress:
                        on_progress(f"Link repair checked email {message_id}")
                    continue

                fallback_targets: list[JobOpportunity] = []
                candidates = {
                    job_id: _matching_link_urls(target, email.html_links)
                    for job_id, target in message_target_map.items()
                }
                url_targets: dict[str, set[tuple[str, str]]] = {}
                for job_id, urls in candidates.items():
                    target = message_target_map[job_id]
                    key = (_match_text(target.title), _match_text(target.company))
                    for url in urls:
                        url_targets.setdefault(url, set()).add(key)
                for target in message_target_map.values():
                    urls = candidates[str(target.job_id)]
                    if len(urls) == 1:
                        url = next(iter(urls))
                        if len(url_targets[url]) == 1:
                            if self.repository.update_url_if_missing(str(target.job_id), url):
                                result.restored += 1
                            resolved.add(str(target.job_id))
                    elif not urls:
                        fallback_targets.append(target)

                extracted_jobs = extract_jobs(email) if fallback_targets else []
                for target in fallback_targets:
                    target_key = (_match_text(target.title), _match_text(target.company))
                    match = next(
                        (
                            job for job in extracted_jobs
                            if (_match_text(job.title), _match_text(job.company)) == target_key
                            and job.url
                        ),
                        None,
                    )
                    if match:
                        if self.repository.update_url_if_missing(str(target.job_id), match.url):
                            result.restored += 1
                        resolved.add(str(target.job_id))
            except GmailAuthorizationError:
                raise
            except Exception as error:
                result.failed.append(
                    (message_id, f"{type(error).__name__}: {error}")
                )
                if on_progress:
                    on_progress(f"Link repair failed for email {message_id}: {error}")
            if on_step:
                on_step(index, total, result.restored)
            if on_progress:
                on_progress(f"Link repair checked email {message_id}")

        return result


def _match_text(value: str | None) -> str:
    return re.sub(r"\W+", " ", (value or "").casefold()).strip()


def _matching_link_urls(
    target: JobOpportunity, links: list[tuple[str, str]]
) -> set[str]:
    title = _match_text(target.title)
    company = _match_text(target.company)
    if not title or not company:
        return set()
    urls: set[str] = set()
    for label, url in links:
        text = f" {_match_text(label)} "
        parsed = urlparse(url)
        if (
            f" {title} " in text
            and f" {company} " in text
            and parsed.scheme.lower() in {"http", "https"}
            and parsed.netloc
        ):
            urls.add(url)
    return urls


def _gmail_phrase(value: str) -> str:
    escaped = value.replace('"', '\\"')
    return f'"{escaped}"'
