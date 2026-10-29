from collections.abc import Iterable
from dataclasses import dataclass, field

from models.job_opportunity import JobOpportunity, JobStatus
from repositories.job_repository import JobRepository


@dataclass
class ReviewResult:

    selected: int = 0

    reviewed_out: int = 0

    # Ids that were not DISCOVERED (already decided, or unknown).
    ignored: list[str] = field(default_factory=list)


class JobSelectionService:

    def __init__(self, repository: JobRepository) -> None:
        self.repository = repository

    def select_for_deep_analysis(self) -> list[JobOpportunity]:
        return self.repository.get_selected_jobs()

    def complete_review(
        self,
        selected_job_ids: Iterable[str],
        reviewed_job_ids: Iterable[str] | None = None,
    ) -> ReviewResult:
        """Close a human review.

        Selected DISCOVERED jobs become SELECTED. The remaining DISCOVERED jobs
        become REVIEWED_OUT, so they never show up in a review again.

        reviewed_job_ids limits the closed-out jobs to the ones the reviewer
        actually saw: jobs discovered after the page was generated stay
        DISCOVERED. When omitted, every other DISCOVERED job is closed out.
        """
        selected = {str(job_id) for job_id in selected_job_ids}
        reviewed = (
            None
            if reviewed_job_ids is None
            else {str(job_id) for job_id in reviewed_job_ids}
        )
        result = ReviewResult()

        with self.repository.transaction():
            discovered = {
                str(job.job_id)
                for job in self.repository.get_by_status(JobStatus.DISCOVERED)
            }
            changes: dict[str, JobStatus] = {}

            for job_id in selected & discovered:
                changes[job_id] = JobStatus.SELECTED

            for job_id in discovered - selected:
                if reviewed is None or job_id in reviewed:
                    changes[job_id] = JobStatus.REVIEWED_OUT

            result.selected = sum(
                status == JobStatus.SELECTED for status in changes.values()
            )
            result.reviewed_out = len(changes) - result.selected
            result.ignored = sorted(selected - discovered)

            if changes:
                self.repository.update_statuses(changes)

        return result
