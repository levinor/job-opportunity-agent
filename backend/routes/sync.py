from fastapi import APIRouter

from services.sync_status import sync_status

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.get("/status")
def get_sync_status() -> dict:
    return sync_status.snapshot()
