from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from api.dependencies import get_analysis_page_service, get_review_page_service
from services.analysis_page_service import AnalysisPageService
from services.review_page_service import ReviewPageService

router = APIRouter(tags=["pages"])


@router.get("/review", response_class=HTMLResponse)
def review_page(
    service: ReviewPageService = Depends(get_review_page_service),
) -> HTMLResponse:
    return HTMLResponse(service.render_review_page(), headers={"Cache-Control": "no-store"})


@router.get("/analysis", response_class=HTMLResponse)
def analysis_page(
    service: AnalysisPageService = Depends(get_analysis_page_service),
) -> HTMLResponse:
    return HTMLResponse(service.render_analysis_page(), headers={"Cache-Control": "no-store"})
