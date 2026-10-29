"""Job Pipeline: stage changes, Kanban board, per-stage counts and timing.

Why it exists: ranking answers "which offers are worth my time"; the pipeline
answers "where is each application". Stages live in their own tables and never
touch the review/AI ``JobStatus``.
"""
from collections import defaultdict

from models.pipeline import KANBAN_COLUMNS, PipelineStage, StageChange
from models.ranked_job import RankedJob
from repositories.pipeline_repository import PipelineRepository
from services.ranking_service import JobRankingService

# The DISCOVERED column can hold hundreds of jobs; the board shows the best ones.
MAX_CARDS_PER_COLUMN = 60


class PipelineService:
    def __init__(self, repository: PipelineRepository, ranking: JobRankingService) -> None:
        self.repository = repository
        self.ranking = ranking

    def change_stage(self, job_id: str, stage: PipelineStage, note: str | None = None) -> StageChange:
        return self.repository.set_stage(job_id, stage, note)

    def history(self, job_id: str) -> list[StageChange]:
        return self.repository.get_history(job_id)

    def board(self) -> dict:
        jobs = self.ranking.rank_all()
        counts = {stage.value: 0 for stage in PipelineStage}
        for job in jobs:
            counts[job.stage.value] += 1

        columns = []
        for key, label, stages in KANBAN_COLUMNS:
            members = [job for job in jobs if job.stage in stages]
            columns.append(
                {
                    "key": key,
                    "label": label,
                    "stages": [stage.value for stage in stages],
                    "count": len(members),
                    "jobs": [job.model_dump(mode="json") for job in members[:MAX_CARDS_PER_COLUMN]],
                }
            )
        return {
            "counts": counts,
            "columns": columns,
            "average_seconds_per_stage": self._average_seconds_per_stage(jobs),
        }

    def offers(self) -> list[RankedJob]:
        return [
            job
            for job in self.ranking.rank_all()
            if job.stage in (PipelineStage.OFFER, PipelineStage.ACCEPTED)
        ]

    def _average_seconds_per_stage(self, jobs: list[RankedJob]) -> dict[str, int]:
        """Average time spent per stage: completed phases from the history, plus
        the open phase of jobs currently sitting in each stage."""
        samples: dict[str, list[int]] = defaultdict(list)
        for change in self.repository.get_all_history():
            if change.from_stage is not None and change.duration_seconds is not None:
                samples[change.from_stage.value].append(change.duration_seconds)
        for job in jobs:
            if job.stage != PipelineStage.DISCOVERED or job.stage_seconds:
                samples[job.stage.value].append(job.stage_seconds)
        return {stage: round(sum(values) / len(values)) for stage, values in samples.items() if values}
