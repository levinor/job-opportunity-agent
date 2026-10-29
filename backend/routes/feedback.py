from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from dependencies import (
    get_feedback_learning_service,
    get_feedback_repository,
    get_ranking_service,
)
from models.job_feedback import Feedback, Reason
from repositories.feedback_repository import FeedbackRepository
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


@router.post("/feedback/{job_id}", response_model=FeedbackResponse)
def set_feedback(
    job_id: str,
    request: FeedbackRequest,
    repository: FeedbackRepository = Depends(get_feedback_repository),
    ranking: JobRankingService = Depends(get_ranking_service),
) -> FeedbackResponse:
    if request.feedback is None:
        repository.clear_feedback(job_id)
        return FeedbackResponse(job_id=job_id, feedback=None)

    # Snapshot the score only when the decision itself is new or flipped, not
    # when the user just edits the reason tags.
    previous = repository.get_feedback(job_id)
    score = ranking.score_of(job_id) if previous != request.feedback else None
    try:
        entry = repository.set_feedback(job_id, request.feedback, request.reasons, score)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return FeedbackResponse(
        job_id=job_id, feedback=entry.feedback, reasons=list(entry.reasons)
    )


@router.get("/learning")
def get_learning(
    service: FeedbackLearningService = Depends(get_feedback_learning_service),
) -> dict:
    return service.summary()
