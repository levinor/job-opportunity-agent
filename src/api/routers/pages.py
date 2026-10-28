from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse, RedirectResponse

from api.dependencies import (
    get_preferences_page_service,
    get_review_page_service,
)
from services.preferences_page_service import PreferencesPageService
from services.review_page_service import ReviewPageService

router = APIRouter(tags=["pages"])


@router.get("/review", response_class=HTMLResponse)
def review_page(
    service: ReviewPageService = Depends(get_review_page_service),
) -> HTMLResponse:
    return HTMLResponse(service.render_review_page(), headers={"Cache-Control": "no-store"})


@router.get("/", include_in_schema=False)
def index() -> RedirectResponse:
    return RedirectResponse("/review")


@router.get("/preferences", response_class=HTMLResponse)
def preferences_page(
    service: PreferencesPageService = Depends(get_preferences_page_service),
) -> HTMLResponse:
    return HTMLResponse(service.render_preferences_page(), headers={"Cache-Control": "no-store"})
