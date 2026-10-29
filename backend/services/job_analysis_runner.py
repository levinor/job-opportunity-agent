from dataclasses import dataclass, field
from datetime import datetime

from ai.openai_job_analyzer import JobAnalyzer
from jobs import debug_trace
from jobs.content_classifier import classify_email_content
from jobs.job_description_fetcher import FetchResult, JobDescriptionFetcher
from models.job_analysis import LISTING_ONLY_MESSAGE, LISTING_ONLY_VERSION, JobAnalysis
from models.job_opportunity import ContentType, JobStatus
from repositories.job_repository import JobRepository
from services.job_analysis_service import JobAnalysisService


def build_analysis_context(email_content: str | None, web: FetchResult) -> str:
    """Email content, plus web content only when the page is a valid one."""
    email_text = (email_content or "").strip()
    parts = []
    if email_text:
        parts.append(f"EMAIL CONTENT:\n{email_text}")
    if web.success and web.text:
        parts.append(f"WEB CONTENT:\n{web.text}")
    return "\n\n".join(parts) or "(no job information available)"


@dataclass
class AnalysisRunResult:

    analyzed: int = 0

    # Jobs closed without calling OpenAI (listing emails only).
    skipped_listing: int = 0

    # (title, reason) of jobs that went back to SELECTED.
    failed: list[tuple[str, str]] = field(default_factory=list)


class JobAnalysisRunner:
    """Analyze every SELECTED job, one after another (synchronous)."""

    def __init__(
        self,
        repository: JobRepository,
        analysis_service: JobAnalysisService,
        fetcher: JobDescriptionFetcher,
        analyzer: JobAnalyzer,
    ) -> None:
        self.repository = repository
        self.analysis_service = analysis_service
        self.fetcher = fetcher
        self.analyzer = analyzer

    def run(self) -> AnalysisRunResult:
        result = AnalysisRunResult()
        debug_trace.start_run()

        # Jobs left in ANALYZING were interrupted by a crash: retry them.
        for job in self.repository.get_by_status(JobStatus.ANALYZING):
            self.repository.update_status(str(job.job_id), JobStatus.SELECTED)

        for job in self.repository.get_selected_jobs():
            job_id = str(job.job_id)
            self.repository.update_status(job_id, JobStatus.ANALYZING)
            try:
                content_type = job.content_type or classify_email_content(job.email_content)
                # A listing email has no real description: never spend tokens on it.
                web = (
                    FetchResult(None, False, "job_list_email")
                    if content_type == ContentType.JOB_LIST
                    else self.fetcher.fetch(job.url) if job.url else FetchResult(None, False, "no_url")
                )
                analysis_context = build_analysis_context(job.email_content, web)

                email_len = len(job.email_content or "")
                web_len = len(web.text or "") if web.success else 0
                web_note = "" if web.success else f" ({web.reason})"
                print(
                    f"\nAnalyzing Job: {job.title}\n"
                    f"Content type: {content_type.value}\n"
                    f"Email content: {email_len} chars\n"
                    f"Web content: {web_len} chars{web_note}\n"
                    f"Analysis context: {len(analysis_context)} chars",
                    flush=True,
                )
                debug_trace.trace(
                    "ANALYSIS INPUT",
                    job_id=job_id,
                    content_type=content_type.value,
                    email_content_length=email_len,
                    web_content_length=web_len,
                    final_context_length=len(analysis_context),
                )
                debug_trace.write(job_id, "email_content", job.email_content)
                debug_trace.write(job_id, "web_content", web.text if web.success else f"NOT USED: {web.reason}")
                debug_trace.write(job_id, "analysis_input", analysis_context)

                # Without a real description in the email, only a valid web page justifies AI.
                has_real_content = content_type == ContentType.JOB_DESCRIPTION or web.success
                if not has_real_content:
                    print("Skipped OpenAI: only job listing email available", flush=True)
                    analysis = JobAnalysis(
                        job_id=job_id,
                        analysis_date=datetime.now().astimezone(),
                        summary=LISTING_ONLY_MESSAGE,
                        analysis_version=LISTING_ONLY_VERSION,
                    )
                    self.analysis_service.record_analysis(analysis)
                    result.skipped_listing += 1
                    continue

                analysis = self.analyzer.analyze(job, analysis_context)
                # Stores the analysis and sets ANALYZED in one transaction.
                self.analysis_service.record_analysis(analysis)
                result.analyzed += 1
            except Exception as error:
                self.repository.update_status(job_id, JobStatus.SELECTED)
                result.failed.append((job.title, f"{type(error).__name__}: {error}"))

        return result


def build_runner() -> JobAnalysisRunner:
    import json

    from ai.openai_job_analyzer import OpenAIJobAnalyzer
    from repositories.analysis_repository import AnalysisRepository

    with open("backend/config/config.json", encoding="utf-8") as f:
        model = json.load(f).get("ai", {}).get("model")

    repository = JobRepository()
    return JobAnalysisRunner(
        repository,
        JobAnalysisService(repository, AnalysisRepository()),
        JobDescriptionFetcher(),
        OpenAIJobAnalyzer(model=model),
    )
