from reporting.analysis_repository import AnalysisRepository
from reporting.job_repository import JobRepository
from services.analysis_page_service import AnalysisPageService
from services.dashboard_state_service import DashboardStateService
from services.job_selection_service import JobSelectionService
from services.review_page_service import ReviewPageService


def get_dashboard() -> DashboardStateService:
    return DashboardStateService(JobRepository())


def get_selection_service() -> JobSelectionService:
    return JobSelectionService(JobRepository())


def get_review_page_service() -> ReviewPageService:
    return ReviewPageService(get_dashboard())


def get_analysis_page_service() -> AnalysisPageService:
    return AnalysisPageService(get_dashboard(), AnalysisRepository())
