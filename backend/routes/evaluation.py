"""AI evaluation endpoints: evaluate a pasted description against CV, goals and feedback.

Why it exists: job sites block automatic description downloads, so the user pastes
the description by hand. The prompt and provider live in agents/ and prompts/;
this layer only translates their outcomes to HTTP.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from agents.llm_client import ai_configured
from dependencies import get_evaluation_repository, get_job_evaluation_service
from models.stored_evaluation import StoredEvaluation
from repositories.evaluation_repository import EvaluationRepository
from services.job_evaluation_service import EvaluationRejected, JobEvaluationService

router = APIRouter(prefix="/api", tags=["evaluation"])


class DescriptionBody(BaseModel):
    description: str


@router.get("/jobs/{job_id}/evaluation", response_model=StoredEvaluation | None)
def get_evaluation(
    job_id: str, repository: EvaluationRepository = Depends(get_evaluation_repository)
) -> StoredEvaluation | None:
    return repository.get(job_id)


@router.post("/jobs/{job_id}/evaluation", response_model=StoredEvaluation)
def evaluate(
    job_id: str,
    body: DescriptionBody,
    service: JobEvaluationService = Depends(get_job_evaluation_service),
) -> StoredEvaluation:
    if not ai_configured():
        raise HTTPException(
            status_code=503,
            detail="The AI provider is not configured. Check Settings → AI and the API key in .env.",
        )
    try:
        return service.evaluate_description(job_id, body.description)
    except KeyError:
        raise HTTPException(status_code=404, detail="Job not found") from None
    except EvaluationRejected as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    except Exception as error:  # provider/network failures: report, never crash the API
        raise HTTPException(
            status_code=502, detail=f"The AI request failed ({type(error).__name__}): {error}"
        ) from None


@router.delete("/jobs/{job_id}/evaluation", status_code=204)
def delete_evaluation(
    job_id: str, repository: EvaluationRepository = Depends(get_evaluation_repository)
) -> None:
    repository.delete(job_id)
