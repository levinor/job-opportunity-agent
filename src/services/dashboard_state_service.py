from models.job_opportunity import JobOpportunity, JobStatus
from reporting.job_repository import JobRepository


class DashboardStateService:
    """Single source of the job lists shown by the generated pages."""

    def __init__(self, repository: JobRepository) -> None:
        self.repository = repository

    def get_discovered_jobs(self) -> list[JobOpportunity]:
        return self.repository.get_by_status(JobStatus.DISCOVERED)

    def get_selected_jobs(self) -> list[JobOpportunity]:
        return self.repository.get_by_status(JobStatus.SELECTED)

    def get_analyzed_jobs(self) -> list[JobOpportunity]:
        return self.repository.get_by_status(JobStatus.ANALYZED)

    def get_applied_jobs(self) -> list[JobOpportunity]:
        return self.repository.get_by_status(JobStatus.APPLIED)

    def get_rejected_jobs(self) -> list[JobOpportunity]:
        return self.repository.get_by_status(JobStatus.REJECTED)
