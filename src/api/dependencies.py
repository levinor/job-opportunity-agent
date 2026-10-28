from reporting.feedback_repository import FeedbackRepository
from reporting.job_repository import JobRepository
from services.dashboard_state_service import DashboardStateService
from services.job_selection_service import JobSelectionService
from services.preference_learning_service import PreferenceLearningService
from services.preferences_page_service import PreferencesPageService
from services.review_page_service import ReviewPageService


def get_dashboard() -> DashboardStateService:
    return DashboardStateService(JobRepository())


def get_feedback_repository() -> FeedbackRepository:
    return FeedbackRepository()


def get_learning_service() -> PreferenceLearningService:
    return PreferenceLearningService(JobRepository(), FeedbackRepository())


def get_selection_service() -> JobSelectionService:
    return JobSelectionService(JobRepository())


def get_review_page_service() -> ReviewPageService:
    return ReviewPageService(get_dashboard(), get_learning_service())


def get_preferences_page_service() -> PreferencesPageService:
    return PreferencesPageService(get_learning_service())
