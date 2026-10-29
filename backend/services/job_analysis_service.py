from models.job_analysis import JobAnalysis
from models.job_opportunity import JobStatus
from repositories.analysis_repository import AnalysisRepository
from repositories.job_repository import JobRepository


class JobAnalysisService:

    def __init__(
        self,
        job_repository: JobRepository,
        analysis_repository: AnalysisRepository,
    ) -> None:
        self.job_repository = job_repository
        self.analysis_repository = analysis_repository

    def record_analysis(self, analysis: JobAnalysis) -> None:
        """Store an analysis and move its job to ANALYZED (atomically)."""
        with self.job_repository.transaction():
            if not self.job_repository.exists(analysis.job_id):
                raise KeyError(f"Job '{analysis.job_id}' was not found.")

            if self.analysis_repository.get_by_job_id(analysis.job_id) is None:
                self.analysis_repository.save(analysis)
            else:
                self.analysis_repository.update(analysis)

            self.job_repository.update_status(analysis.job_id, JobStatus.ANALYZED)
