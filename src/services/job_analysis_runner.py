from dataclasses import dataclass, field

from ai.openai_job_analyzer import JobAnalyzer
from jobs.job_description_fetcher import JobDescriptionFetcher
from models.job_opportunity import JobStatus
from reporting.job_repository import JobRepository
from services.job_analysis_service import JobAnalysisService


@dataclass
class AnalysisRunResult:

    analyzed: int = 0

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

        # Jobs left in ANALYZING were interrupted by a crash: retry them.
        for job in self.repository.get_by_status(JobStatus.ANALYZING):
            self.repository.update_status(str(job.job_id), JobStatus.SELECTED)

        for job in self.repository.get_selected_jobs():
            job_id = str(job.job_id)
            self.repository.update_status(job_id, JobStatus.ANALYZING)
            try:
                description = self.fetcher.fetch(job.url) if job.url else None
                if description is None:
                    raise RuntimeError("could not download the job description")

                analysis = self.analyzer.analyze(job, description)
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
    from reporting.analysis_repository import AnalysisRepository

    with open("src/config/config.json", encoding="utf-8") as f:
        model = json.load(f).get("ai", {}).get("model")

    repository = JobRepository()
    return JobAnalysisRunner(
        repository,
        JobAnalysisService(repository, AnalysisRepository()),
        JobDescriptionFetcher(),
        OpenAIJobAnalyzer(model=model),
    )
