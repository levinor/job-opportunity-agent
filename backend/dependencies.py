"""Dependency wiring (composition root): builds services from repositories.

Routes depend on these functions only, which keeps them thin and lets tests
override any piece.
"""
from agents.job_evaluator import JobEvaluatorAgent
from agents.llm_client import build_llm_client
from repositories.feedback_repository import FeedbackRepository
from repositories.evaluation_repository import EvaluationRepository
from repositories.job_repository import JobRepository
from repositories.pipeline_repository import PipelineRepository
from repositories.profile_repository import ProfileRepository
from repositories.learning_profile_repository import LearningProfileRepository
from services.candidate_context_service import CandidateContextService
from services.feedback_learning_service import FeedbackLearningService
from services.learning_profile_service import LearningProfileService
from services.profile_history_service import ProfileHistoryService
from services.job_evaluation_service import JobEvaluationService
from services.job_selection_service import JobSelectionService
from services.pipeline_service import PipelineService
from services.preference_learning_service import PreferenceLearningService
from services.ranking_service import JobRankingService


def get_feedback_repository() -> FeedbackRepository:
    return FeedbackRepository()


def get_profile_repository() -> ProfileRepository:
    return ProfileRepository()


def get_learning_service() -> PreferenceLearningService:
    return PreferenceLearningService(JobRepository(), FeedbackRepository())


def get_selection_service() -> JobSelectionService:
    return JobSelectionService(JobRepository())


def get_ranking_service() -> JobRankingService:
    return JobRankingService(
        JobRepository(),
        get_learning_service(),
        PipelineRepository(),
        ProfileRepository(),
        EvaluationRepository(),
    )


def get_pipeline_service() -> PipelineService:
    return PipelineService(PipelineRepository(), get_ranking_service())


def get_feedback_learning_service() -> FeedbackLearningService:
    return FeedbackLearningService(get_learning_service(), JobRepository(), FeedbackRepository())


def get_job_evaluation_service() -> JobEvaluationService:
    return JobEvaluationService(
        JobEvaluatorAgent(build_llm_client()),
        JobRepository(),
        get_candidate_context_service(),
        EvaluationRepository(),
    )


def get_learning_profile_service() -> LearningProfileService:
    return LearningProfileService(
        LearningProfileRepository(), get_learning_service(), FeedbackRepository()
    )


def get_candidate_context_service() -> CandidateContextService:
    return CandidateContextService(
        ProfileRepository(), FeedbackRepository(), JobRepository(), get_learning_profile_service()
    )


def get_profile_history_service() -> ProfileHistoryService:
    return ProfileHistoryService(FeedbackRepository(), PipelineRepository())


def get_evaluation_repository() -> EvaluationRepository:
    return EvaluationRepository()
