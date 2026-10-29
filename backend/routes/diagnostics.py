"""Diagnostics endpoints (Settings → Diagnostics) and evaluation helpfulness feedback.

Why it exists: exposes the evaluation traces (every LLM call), their retention settings and the
"was this evaluation helpful?" answers, so evaluation quality can be inspected and learned from.
"""
from fastapi import APIRouter, HTTPException, Query

from agents.llm_client import build_trace_service
from models.evaluation_trace import (
    DiagnosticsSettings,
    EvaluationFeedback,
    EvaluationFeedbackInput,
    RunDetail,
    RunPage,
    TraceStats,
)
from repositories.evaluation_feedback_repository import EvaluationFeedbackRepository
from repositories.evaluation_repository import EvaluationRepository

router = APIRouter(prefix="/api", tags=["diagnostics"])


@router.get("/diagnostics/runs", response_model=RunPage)
def list_runs(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    only_failed: bool = False,
) -> RunPage:
    return build_trace_service().list_runs(limit, offset, only_failed)


@router.get("/diagnostics/runs/{evaluation_id}", response_model=RunDetail)
def get_run(evaluation_id: str) -> RunDetail:
    run = build_trace_service().get_run(evaluation_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found (it may have been cleaned up)")
    return run


@router.get("/diagnostics/settings", response_model=DiagnosticsSettings)
def get_settings() -> DiagnosticsSettings:
    return build_trace_service().get_settings()


@router.put("/diagnostics/settings", response_model=DiagnosticsSettings)
def save_settings(body: DiagnosticsSettings) -> DiagnosticsSettings:
    return build_trace_service().save_settings(body)


@router.get("/diagnostics/stats", response_model=TraceStats)
def stats() -> TraceStats:
    return build_trace_service().stats()


@router.post("/diagnostics/cleanup")
def cleanup() -> dict[str, int]:
    return {"deleted": build_trace_service().cleanup()}


@router.delete("/diagnostics/traces")
def clear() -> dict[str, int]:
    return {"deleted": build_trace_service().clear()}


@router.get("/evaluations/{evaluation_id}/feedback", response_model=EvaluationFeedback | None)
def get_feedback(evaluation_id: str) -> EvaluationFeedback | None:
    return EvaluationFeedbackRepository().get(evaluation_id)


@router.put("/evaluations/{evaluation_id}/feedback", response_model=EvaluationFeedback)
def save_feedback(evaluation_id: str, body: EvaluationFeedbackInput) -> EvaluationFeedback:
    # The feedback is tied to the exact evaluation run; its score and model are snapshotted.
    evaluation = next(
        (e for e in EvaluationRepository().get_all().values() if e.evaluation_id == evaluation_id),
        None,
    )
    if evaluation is None:
        raise HTTPException(status_code=404, detail="Evaluation not found (it was re-evaluated or deleted)")
    return EvaluationFeedbackRepository().save(
        evaluation_id, evaluation.job_id, body, evaluation.match_score, evaluation.model
    )
