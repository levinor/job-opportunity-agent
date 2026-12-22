from fastapi import APIRouter, HTTPException

from services.sync_runner import start_link_repair, start_sync
from services.sync_status import sync_status

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.get("/status")
def get_sync_status() -> dict:
    return sync_status.snapshot()


@router.post("/run", status_code=202)
def run_sync_now() -> dict:
    """Manual "Sync now": starts a Gmail sync in the background and returns at once."""
    if start_sync() is None:
        raise HTTPException(status_code=409, detail="A sync is already running.")
    return sync_status.snapshot()


@router.post("/repair-links", status_code=202)
def repair_missing_links() -> dict:
    """Search Gmail for URLs missing from stored jobs and restore them."""
    if start_link_repair() is None:
        raise HTTPException(status_code=409, detail="A sync is already running.")
    return sync_status.snapshot()
