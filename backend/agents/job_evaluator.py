"""JobEvaluatorAgent: orchestrates the multi-stage evaluation of one offer.

    description ──▶ JobAnalysisAgent ──▶ StructuredJobProfile ──┐
    candidate   ──▶ CandidateProfileAgent ──▶ StructuredCandidateProfile ─┼─▶ CareerCoachAgent ─▶ JobEvaluation
    feedback & learned preferences ──▶ EvaluationSignals ───────┘

Why it exists: it is the single place that knows the order of the stages; each stage is an
independent agent with a typed input/output (``models/evaluation_pipeline.py``). Reasoning
quality comes from separating *reading the offer* (evidence-backed), *understanding the candidate*
(normalised, cached) and *judging the trade-offs* (coach). Prompts live in ``/prompts``, the model
comes from ``llm_client`` (Settings → AI), and routes never see any of it.

Job descriptions are frequently unreachable, so the agent only runs on a description the user
pasted, and returns "Insufficient information" without any model call when it is too short, or
after stage 1 when the text turns out not to be a job description.
"""
from typing import Callable

from pydantic import BaseModel, Field

from agents.candidate_profile_agent import CandidateProfileAgent
from agents.candidate_rendering import render_profile, signals_from_context
from agents.career_coach_agent import CLASSIFICATIONS, CareerCoachAgent
from agents.job_analysis_agent import JobAnalysisAgent
from agents.llm_client import LLMClient
from models.candidate_context import CandidateContext
from models.evaluation_pipeline import CoachInput, EvaluationSignals, StructuredCandidateProfile
from services.hard_constraints import assess_constraints, verdict_note

MIN_DESCRIPTION_CHARS = 200
PIPELINE_VERSION = 2

INSUFFICIENT = "Insufficient information"

__all__ = ["CLASSIFICATIONS", "INSUFFICIENT", "MIN_DESCRIPTION_CHARS", "JobEvaluation", "JobEvaluationInput", "JobEvaluatorAgent"]

# Turns the candidate context into its normalised profile. The service layer injects a cached
# implementation; the default regenerates it on every call.
CandidateProfileProvider = Callable[[CandidateContext], StructuredCandidateProfile]


class JobEvaluationInput(BaseModel):
    title: str
    company: str | None = None
    location: str | None = None
    job_description: str | None = None
    # Everything known about the candidate, built by CandidateContextService.
    context: CandidateContext


class JobEvaluation(BaseModel):
    """The explainability artifact: the verdict plus everything that led to it."""

    match_score: int = Field(ge=0, le=100)
    recommendation: str = ""  # the Career Classification (Strong Promotion ... Step Backwards)
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    key_questions: list[str] = Field(default_factory=list)
    verdict: str = ""
    summary: str = ""
    dimension_scores: dict[str, int] = Field(default_factory=dict)
    job_analysis: dict = Field(default_factory=dict)  # stage 1: StructuredJobProfile
    candidate_profile: dict = Field(default_factory=dict)  # stage 2: StructuredCandidateProfile
    evaluation_reasoning: dict = Field(default_factory=dict)  # stage 3: coach reasoning


def insufficient(reason: str = "Insufficient job information available") -> JobEvaluation:
    return JobEvaluation(
        match_score=0,
        recommendation=INSUFFICIENT,
        concerns=[reason],
        summary="Job description could not be retrieved",
    )


class JobEvaluatorAgent:
    def __init__(
        self, client: LLMClient, candidate_profile_provider: CandidateProfileProvider | None = None
    ) -> None:
        self.client = client
        self.job_agent = JobAnalysisAgent(client)
        self.candidate_agent = CandidateProfileAgent(client)
        self.coach = CareerCoachAgent(client)
        self.candidate_profile_provider = candidate_profile_provider or (
            lambda context: self.candidate_agent.build(render_profile(context))
        )

    def evaluate(
        self, data: JobEvaluationInput, extra_signals: EvaluationSignals | None = None
    ) -> JobEvaluation:
        """``extra_signals`` lets future features add context (comparables, liked offers...)."""
        description = (data.job_description or "").strip()
        if len(description) < MIN_DESCRIPTION_CHARS:
            return insufficient()

        job = self.job_agent.analyze(data.title, data.company, data.location, description)
        if not job.is_job_description:
            return insufficient(job.insufficient_reason or "Insufficient job information available")

        candidate = self.candidate_profile_provider(data.context)
        signals = signals_from_context(data.context)
        if extra_signals:
            signals = _merge(signals, extra_signals)

        result = self.coach.coach(
            CoachInput(
                title=data.title,
                company=data.company,
                location=data.location,
                job=job,
                candidate=candidate,
                signals=signals,
            )
        )
        reasoning = result.reasoning.model_dump()
        reasoning["pipeline_version"] = PIPELINE_VERSION
        reasoning["signals_used"] = {
            "historical_feedback": len(signals.historical_feedback),
            "learned_preferences": len(signals.learned_preferences),
            "liked_examples": len(signals.liked_examples),
            "disliked_examples": len(signals.disliked_examples),
            "comparables": len(signals.comparables),
        }
        constraints = assess_constraints(job.hard_constraints)
        verdict = "\n\n".join(part for part in (result.verdict, verdict_note(constraints)) if part)
        return JobEvaluation(
            match_score=result.match_score,
            recommendation=result.recommendation,
            strengths=result.strengths,
            concerns=result.concerns,
            red_flags=result.red_flags,
            key_questions=result.key_questions,
            verdict=verdict,
            summary=result.summary,
            dimension_scores=result.dimension_scores,
            job_analysis=job.model_dump(),
            candidate_profile=candidate.model_dump(),
            evaluation_reasoning=reasoning,
        )


def _merge(base: EvaluationSignals, extra: EvaluationSignals) -> EvaluationSignals:
    merged = base.model_copy(deep=True)
    for field in EvaluationSignals.model_fields:
        getattr(merged, field).extend(getattr(extra, field))
    return merged
