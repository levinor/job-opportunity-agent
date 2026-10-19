from reporting.job_repository import JobRepository
from models.job_opportunity import JobOpportunity


class JobSelectionService:

    def __init__(self, repository: JobRepository) -> None:
        self.repository = repository

    def select_for_deep_analysis(self) -> list[JobOpportunity]:
        return self.repository.get_jobs_pending_analysis(limit=25)
