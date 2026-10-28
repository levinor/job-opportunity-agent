from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from api.dependencies import get_feedback_repository
from models.job_feedback import Feedback, Reason
from reporting.feedback_repository import FeedbackRepository

router = APIRouter(prefix="/feedback", tags=["feedback"])


class FeedbackRequest(BaseModel):
    # null clears the active feedback.
    feedback: Feedback | None = None
    # Optional tags explaining the decision; tags that do not apply are dropped.
    reasons: list[Reason] = Field(default_factory=list)


class FeedbackResponse(BaseModel):
    job_id: str
    feedback: Feedback | None
    reasons: list[Reason] = Field(default_factory=list)


@router.post("/{job_id}", response_model=FeedbackResponse)
def set_feedback(
    job_id: str,
    request: FeedbackRequest,
    repository: FeedbackRepository = Depends(get_feedback_repository),
) -> FeedbackResponse:
    if request.feedback is None:
        repository.clear_feedback(job_id)
        return FeedbackResponse(job_id=job_id, feedback=None)
    try:
        entry = repository.set_feedback(job_id, request.feedback, request.reasons)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return FeedbackResponse(
        job_id=job_id, feedback=entry.feedback, reasons=list(entry.reasons)
    )
