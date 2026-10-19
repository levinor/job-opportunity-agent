from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from api.dependencies import get_selection_service
from services.job_selection_service import JobSelectionService

router = APIRouter(prefix="/review", tags=["review"])


class ReviewCompleteRequest(BaseModel):
    selected: list[str] = Field(default_factory=list)
    # Optional: ids shown on the page. When omitted, every other DISCOVERED
    # job is closed out as REVIEWED_OUT.
    reviewed: list[str] | None = None


class ReviewCompleteResponse(BaseModel):
    selected: int
    reviewed_out: int
    ignored: list[str]


@router.post("/complete", response_model=ReviewCompleteResponse)
def complete_review(
    request: ReviewCompleteRequest,
    service: JobSelectionService = Depends(get_selection_service),
) -> ReviewCompleteResponse:
    result = service.complete_review(request.selected, request.reviewed)
    return ReviewCompleteResponse(
        selected=result.selected,
        reviewed_out=result.reviewed_out,
        ignored=result.ignored,
    )
