from fastapi import APIRouter, Depends

from dependencies import get_ranking_service
from models.pipeline import PipelineStage
from repositories import database
from repositories.ai_settings_repository import AISettingsRepository
from services.ai_settings_service import AISettingsService
from services.preference_learning_service import NEUTRAL_PREFERENCE
from services.score_blend import CAREER_WEIGHT, LOCATION_WEIGHT, PREFERENCE_WEIGHT, PROFESSIONAL_WEIGHT
from services.ranking_service import JobRankingService
from services.sync_status import sync_status

router = APIRouter(prefix="/api", tags=["overview"])

STRONG_MATCH_SCORE = 75
DASHBOARD_JOBS = 25
ACTIVE_STAGES = {
    PipelineStage.APPLIED,
    PipelineStage.FIRST_INTERVIEW,
    PipelineStage.TECHNICAL_INTERVIEW,
    PipelineStage.FINAL_INTERVIEW,
    PipelineStage.OFFER,
}


@router.get("/stats")
def get_stats(ranking: JobRankingService = Depends(get_ranking_service)) -> dict:
    """Numbers for the persistent header."""
    jobs = ranking.rank_all()
    return {
        "total": len(jobs),
        "strong_matches": sum(1 for job in jobs if job.score >= STRONG_MATCH_SCORE),
        "unrated": sum(1 for job in jobs if job.feedback is None),
        "liked": sum(1 for job in jobs if job.feedback and job.feedback.value == "INTERESTING"),
        "disliked": sum(
            1 for job in jobs if job.feedback and job.feedback.value == "NOT_INTERESTING"
        ),
        "active_applications": sum(1 for job in jobs if job.stage in ACTIVE_STAGES),
    }


@router.get("/dashboard")
def get_dashboard(ranking: JobRankingService = Depends(get_ranking_service)) -> dict:
    jobs = ranking.rank_all()
    stage_counts: dict[str, int] = {}
    for job in jobs:
        stage_counts[job.stage.value] = stage_counts.get(job.stage.value, 0) + 1
    return {
        "top_jobs": [
            job.model_dump(mode="json")
            for job in jobs
            if job.feedback is None and job.stage != PipelineStage.DISCARDED
        ][:DASHBOARD_JOBS],
        "stage_counts": stage_counts,
        "sync": sync_status.snapshot(),
    }


@router.get("/settings")
def get_settings() -> dict:
    ai = AISettingsService(AISettingsRepository()).resolve()
    return {
        "database": database.DEFAULT_DB_FILE,
        "score_weights": {
            "professional": PROFESSIONAL_WEIGHT,
            "location": LOCATION_WEIGHT,
            "career": CAREER_WEIGHT,
            "preference": PREFERENCE_WEIGHT,
        },
        "ai_provider": ai.provider,
        "ai_model": ai.model,
        "sync": sync_status.snapshot(),
    }
