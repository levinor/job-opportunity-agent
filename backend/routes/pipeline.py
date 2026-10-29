from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from dependencies import get_pipeline_service
from models.pipeline import PipelineStage
from models.ranked_job import RankedJob
from services.pipeline_service import PipelineService

router = APIRouter(prefix="/api", tags=["pipeline"])


class StageChangeRequest(BaseModel):
    stage: PipelineStage
    note: str | None = None


class StageChangeResponse(BaseModel):
    job_id: str
    from_stage: PipelineStage | None
    to_stage: PipelineStage
    changed_at: str
    note: str | None
    duration_seconds: int | None


@router.get("/pipeline")
def get_board(service: PipelineService = Depends(get_pipeline_service)) -> dict:
    return service.board()


@router.put("/pipeline/{job_id}", response_model=StageChangeResponse)
def change_stage(
    job_id: str,
    request: StageChangeRequest,
    service: PipelineService = Depends(get_pipeline_service),
) -> StageChangeResponse:
    try:
        change = service.change_stage(job_id, request.stage, request.note)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error
    return _to_response(change)


@router.get("/pipeline/{job_id}/history", response_model=list[StageChangeResponse])
def get_history(
    job_id: str,
    service: PipelineService = Depends(get_pipeline_service),
) -> list[StageChangeResponse]:
    return [_to_response(change) for change in service.history(job_id)]


@router.get("/offers", response_model=list[RankedJob])
def get_offers(service: PipelineService = Depends(get_pipeline_service)) -> list[RankedJob]:
    return service.offers()


def _to_response(change) -> StageChangeResponse:
    return StageChangeResponse(
        job_id=change.job_id,
        from_stage=change.from_stage,
        to_stage=change.to_stage,
        changed_at=change.changed_at.isoformat(),
        note=change.note,
        duration_seconds=change.duration_seconds,
    )
