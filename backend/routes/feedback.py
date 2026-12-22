from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from dependencies import (
    get_feedback_learning_service,
    get_feedback_repository,
    get_pipeline_repository,
    get_ranking_service,
)
from models.job_feedback import Feedback, Reason
from models.pipeline import DEFAULT_STAGE, PipelineStage
from repositories.feedback_repository import FeedbackRepository
from repositories.pipeline_repository import PipelineRepository
from services.feedback_learning_service import FeedbackLearningService
from services.ranking_service import JobRankingService

router = APIRouter(prefix="/api", tags=["feedback"])


class FeedbackRequest(BaseModel):
    # null clears the active feedback.
    feedback: Feedback | None = None
    # Optional tags explaining the decision; tags that do not apply are dropped.
    reasons: list[Reason] = Field(default_factory=list)


class FeedbackResponse(BaseModel):
    job_id: str
    feedback: Feedback | None
    reasons: list[Reason] = Field(default_factory=list)
    # Set only when this call moved the job to another pipeline stage.
    stage: PipelineStage | None = None


def _sync_stage(
    pipeline: PipelineRepository,
    job_id: str,
    previous: Feedback | None,
    current: Feedback | None,
) -> PipelineStage | None:
    """👎 discards the job; undoing the 👎 reopens a job that is still discarded."""
    if current == previous:
        return None
    stages = pipeline.get_all_stages()
    stage = stages[job_id][0] if job_id in stages else DEFAULT_STAGE
    if current == Feedback.NOT_INTERESTING and stage != PipelineStage.DISCARDED:
        return pipeline.set_stage(job_id, PipelineStage.DISCARDED, "Marked not interesting").to_stage
    if previous == Feedback.NOT_INTERESTING and stage == PipelineStage.DISCARDED:
        return pipeline.set_stage(job_id, DEFAULT_STAGE, "Not interesting removed").to_stage
    return None


@router.post("/feedback/{job_id}", response_model=FeedbackResponse)
def set_feedback(
    job_id: str,
    request: FeedbackRequest,
    repository: FeedbackRepository = Depends(get_feedback_repository),
    ranking: JobRankingService = Depends(get_ranking_service),
    pipeline: PipelineRepository = Depends(get_pipeline_repository),
) -> FeedbackResponse:
    previous = repository.get_feedback(job_id)
    if request.feedback is None:
        repository.clear_feedback(job_id)
        stage = _sync_stage(pipeline, job_id, previous, None)
        return FeedbackResponse(job_id=job_id, feedback=None, stage=stage)

    # Snapshot the score only when the decision itself is new or flipped, not
    # when the user just edits the reason tags.
    score = ranking.score_of(job_id) if previous != request.feedback else None
    try:
        entry = repository.set_feedback(job_id, request.feedback, request.reasons, score)
        stage = _sync_stage(pipeline, job_id, previous, request.feedback)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return FeedbackResponse(
        job_id=job_id, feedback=entry.feedback, reasons=list(entry.reasons), stage=stage
    )


@router.get("/learning")
def get_learning(
    service: FeedbackLearningService = Depends(get_feedback_learning_service),
) -> dict:
    return service.summary()
