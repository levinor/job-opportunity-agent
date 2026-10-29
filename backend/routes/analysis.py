import threading

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from services.job_analysis_runner import build_runner

router = APIRouter(prefix="/api/analysis", tags=["analysis"])

# One run at a time (no queue in this phase).
_run_lock = threading.Lock()


class AnalysisRunResponse(BaseModel):
    analyzed: int
    skipped_listing: int = 0
    failed: list[str]


@router.post("/run", response_model=AnalysisRunResponse)
def run_analysis(request: Request) -> AnalysisRunResponse:
    # Blocks until every SELECTED job is processed (may take minutes).
    # Refuse requests that a foreign website triggered from the browser.
    if request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(status_code=403, detail="Cross-site request refused.")

    if not _run_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="An analysis is already running.")
    try:
        result = build_runner().run()
    finally:
        _run_lock.release()

    return AnalysisRunResponse(
        analyzed=result.analyzed,
        skipped_listing=result.skipped_listing,
        failed=[f"{title}: {reason}" for title, reason in result.failed],
    )
