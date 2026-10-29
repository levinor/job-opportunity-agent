from fastapi import APIRouter, Depends, HTTPException, Query

from dependencies import get_ranking_service
from models.pipeline import PipelineStage
from models.ranked_job import RankedJob
from services.ranking_service import JobRankingService, RankingFilters, apply_filters

router = APIRouter(prefix="/api/jobs", tags=["jobs"])

MAX_PAGE_SIZE = 500


@router.get("")
def list_jobs(
    q: str | None = None,
    work_mode: str | None = Query(None, pattern="^(remote|hybrid|onsite)$"),
    country: str | None = None,
    company: str | None = None,
    stage: PipelineStage | None = None,
    min_score: int | None = Query(None, ge=0, le=100),
    max_score: int | None = Query(None, ge=0, le=100),
    feedback: str | None = Query(None, pattern="^(unrated|INTERESTING|NOT_INTERESTING)$"),
    limit: int = Query(100, ge=1, le=MAX_PAGE_SIZE),
    offset: int = Query(0, ge=0),
    ranking: JobRankingService = Depends(get_ranking_service),
) -> dict:
    """Jobs sorted by score (best first), filtered; ``facets`` feed the filter dropdowns."""
    everything = ranking.rank_all()
    filtered = apply_filters(
        everything,
        RankingFilters(q, work_mode, country, company, stage, min_score, max_score, feedback),
    )
    countries = sorted({job.country for job in everything})
    return {
        "total": len(filtered),
        "items": filtered[offset : offset + limit],
        "facets": {"countries": countries},
    }


@router.get("/{job_id}", response_model=RankedJob)
def get_job(
    job_id: str,
    ranking: JobRankingService = Depends(get_ranking_service),
) -> RankedJob:
    job = ranking.rank_one(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return job
