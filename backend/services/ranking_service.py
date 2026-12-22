"""Heuristic job ranking built from the candidate profile and the learned preferences.

Why it exists: scores and explanations are needed even without any AI call
(descriptions are often unreachable). Later, ``JobEvaluatorAgent`` output can
replace or complement ``strengths / concerns / red_flags`` for the same ``RankedJob``
shape, so the API and UI do not change.
"""
from dataclasses import dataclass
from datetime import datetime
import re

from models.candidate_profile import CandidateProfile
from models.job_feedback import Feedback
from models.job_opportunity import ContentType, JobOpportunity
from models.pipeline import DEFAULT_STAGE, PipelineStage
from models.ranked_job import RankedJob
from models.stored_evaluation import StoredEvaluation
from repositories.evaluation_repository import EvaluationRepository
from repositories.job_repository import JobRepository
from repositories.pipeline_repository import PipelineRepository
from repositories.profile_repository import ProfileRepository
from services.career_projection import assess_career
from services.hard_constraints import assess_constraints, constraint_risk
from services.location_feasibility import assess_location
from services.location_utils import REMOTE, country_of
from services.score_blend import blend, blend_without_location, breakdown
from services.preference_learning_service import (
    JobInsight,
    PreferenceLearningService,
    _has_consulting_signal,
    _in_europe,
)

JUNIOR_MARKERS = ("junior", "intern", "trainee", "graduate")


@dataclass
class RankingFilters:
    q: str | None = None
    work_mode: str | None = None
    country: str | None = None
    company: str | None = None
    stage: PipelineStage | None = None
    min_score: int | None = None
    max_score: int | None = None
    feedback: str | None = None  # "unrated" | "not_disliked" | "INTERESTING" | "NOT_INTERESTING"


def _title_has_role(title_words: list[str], role: str) -> bool:
    """Every word of the role appears in the title (prefix match, so
    'Architect' also matches 'Architecture'): 'Staff Engineer' fits
    'Staff Software Engineer (Architecture)'."""
    role_words = re.findall(r"[a-z0-9#+]+", role.lower())
    return bool(role_words) and all(
        any(word.startswith(role_word[:6]) for word in title_words) for role_word in role_words
    )


def profile_match(
    job: JobOpportunity, profile: CandidateProfile, mode: str, country: str
) -> tuple[int, list[str], list[str]]:
    """(match percentage, strengths, red flags) of a job against the stored profile."""
    title = (job.title or "").lower()
    title_words = re.findall(r"[a-z0-9#+]+", title)
    location = (job.location or "").lower()
    haystack = f"{title} {(job.company or '').lower()} {location}"
    strengths: list[str] = []
    red_flags: list[str] = []
    points = 0

    role = next((r for r in profile.desired_roles if _title_has_role(title_words, r)), None)
    if role:
        points += 50
        strengths.append(f"Title matches desired role: {role}")

    wants_remote = any("remote" in item.lower() for item in profile.preferred_work_style)
    place = next(
        (
            p
            for p in profile.preferred_locations
            if p.strip()
            and (
                p.lower() in location
                or country.lower() in p.lower()
                or ("europe" in p.lower() and _in_europe(job))
            )
        ),
        None,
    )
    if wants_remote and mode == REMOTE:
        points += 15
        strengths.append("Remote, as preferred")
    if place:
        points += 15
        strengths.append(f"Location fits preference: {place}")
    if not wants_remote and not place:
        points += 10  # nothing to contradict

    hard = [s for s in profile.hard_red_flags if s.lower() in haystack]
    soft = [s for s in profile.soft_red_flags if s.lower() in haystack]
    red_flags.extend(f"Hard red flag: {flag}" for flag in hard)
    red_flags.extend(f"Soft red flag: {flag}" for flag in soft)
    # Only the heuristic score is penalised; AI scores already see the flags in the prompt.
    penalty = min(50, 30 * len(hard)) + min(20, 8 * len(soft))
    if _has_consulting_signal(job) and not any("consult" in f.lower() for f in red_flags):
        red_flags.append("Consultancy / staff-augmentation signal")
    if any(marker in title for marker in JUNIOR_MARKERS):
        red_flags.append("Junior-level title")
    if not red_flags:
        points += 20
    return max(0, min(100, points) - penalty), strengths, red_flags


def recommend(score: int, red_flags: list[str]) -> str:
    if score >= 75 and not red_flags:
        return "Strong match: prioritise"
    if score >= 55:
        return "Worth reviewing"
    if score >= 35:
        return "Low priority"
    return "Skip"


class JobRankingService:
    def __init__(
        self,
        job_repository: JobRepository,
        learning: PreferenceLearningService,
        pipeline_repository: PipelineRepository,
        profile_repository: ProfileRepository,
        evaluation_repository: EvaluationRepository,
    ) -> None:
        self.job_repository = job_repository
        self.learning = learning
        self.pipeline_repository = pipeline_repository
        self.profile_repository = profile_repository
        self.evaluation_repository = evaluation_repository

    def rank_all(self) -> list[RankedJob]:
        jobs = self.job_repository.get_all_jobs()
        learned = self.learning.build_profile()
        profile = self.profile_repository.get()
        insights = self.learning.insights_for(jobs, learned)
        stages = self.pipeline_repository.get_all_stages()
        evaluations = self.evaluation_repository.get_all()
        now = datetime.now().astimezone()
        ranked = [
            self._rank(
                job, profile, insights[str(job.job_id)], stages, now,
                evaluations.get(str(job.job_id)),
            )
            for job in jobs
        ]
        ranked.sort(key=lambda item: (-item.score, item.title.lower()))
        return ranked

    def rank_one(self, job_id: str) -> RankedJob | None:
        return next((job for job in self.rank_all() if job.job_id == str(job_id)), None)

    def score_of(self, job_id: str) -> int | None:
        ranked = self.rank_one(job_id)
        return ranked.score if ranked else None

    def _rank(
        self,
        job: JobOpportunity,
        profile: CandidateProfile,
        insight: JobInsight,
        stages: dict,
        now: datetime,
        evaluation: StoredEvaluation | None = None,
    ) -> RankedJob:
        country = country_of(job.location)
        # Only a description that belongs to this job can say anything about presence.
        description = (
            evaluation.description
            if evaluation is not None
            else job.email_content if job.content_type == ContentType.JOB_DESCRIPTION else None
        )
        assessment = assess_location(
            job.location, job.title, description,
            evaluation.job_analysis.get("location_eligibility") if evaluation is not None else None,
        )
        # Single source of truth: the work mode shown and filtered is the one scored.
        mode = assessment.work_mode
        match, profile_strengths, red_flags = profile_match(job, profile, mode, country)
        strengths = list(dict.fromkeys([*profile_strengths, *insight.reasons]))
        career = assess_career(
            job.title, profile,
            evaluation.dimension_scores.get("career_progression") if evaluation is not None else None,
        )
        professional = evaluation.match_score if evaluation is not None else (job.score or 0)
        location_part = None if assessment.neutral else assessment.score
        constraints = (
            assess_constraints(evaluation.job_analysis.get("hard_constraints")) if evaluation is not None else []
        )
        risk = constraint_risk(constraints)
        score = max(0, blend(professional, location_part, career.score, insight.preference_score) - risk)
        assessment.score_without_location = max(0, blend_without_location(
            professional, career.score, insight.preference_score
        ) - risk)
        assessment.impact = score - assessment.score_without_location
        recommendation = recommend(score, red_flags)
        concerns = insight.cautions
        if evaluation is not None:
            # The AI judged the real description against CV and goals: its score
            # replaces the keyword score as the professional fit (the heuristic
            # values stay visible as original_score / preference_score).
            recommendation = evaluation.recommendation or recommend(score, evaluation.red_flags)
            strengths, concerns, red_flags = (
                evaluation.strengths, evaluation.concerns, evaluation.red_flags,
            )
        stage, entered = stages.get(str(job.job_id), (DEFAULT_STAGE, None))
        entered = entered or job.first_seen
        if entered is not None and entered.tzinfo is None:
            entered = entered.astimezone()
        return RankedJob(
            job_id=str(job.job_id),
            title=job.title,
            company=job.company,
            location=job.location,
            url=job.url,
            source=job.source,
            work_mode=mode,
            country=country,
            original_score=job.score,
            preference_score=insight.preference_score,
            score=score,
            ai_score=evaluation.match_score if evaluation else None,
            ai_evaluated=evaluation is not None,
            match_percentage=match,
            recommendation=recommendation,
            strengths=strengths,
            concerns=concerns,
            red_flags=red_flags,
            feedback=insight.feedback,
            feedback_reasons=list(insight.feedback_reasons),
            stage=stage,
            location_assessment=assessment,
            career_projection=career,
            score_breakdown=breakdown(
                professional, location_part, career.score, insight.preference_score, evaluation is not None
            ),
            constraint_risk=risk,
            hard_constraints=constraints,
            stage_seconds=max(0, int((now - entered).total_seconds())) if entered else 0,
            first_seen=job.first_seen.isoformat() if job.first_seen else None,
        )


def apply_filters(jobs: list[RankedJob], filters: RankingFilters) -> list[RankedJob]:
    query = (filters.q or "").strip().lower()
    company = (filters.company or "").strip().lower()
    result = []
    for job in jobs:
        if query and query not in f"{job.title} {job.company or ''} {job.location or ''}".lower():
            continue
        if filters.work_mode and job.work_mode != filters.work_mode:
            continue
        if filters.country and job.country != filters.country:
            continue
        if company and company not in (job.company or "").lower():
            continue
        if filters.stage and job.stage != filters.stage:
            continue
        if filters.min_score is not None and job.score < filters.min_score:
            continue
        if filters.max_score is not None and job.score > filters.max_score:
            continue
        if filters.feedback == "unrated" and job.feedback is not None:
            continue
        if filters.feedback == "not_disliked" and job.feedback == Feedback.NOT_INTERESTING:
            continue
        if filters.feedback in ("INTERESTING", "NOT_INTERESTING") and (
            job.feedback is None or job.feedback.value != filters.feedback
        ):
            continue
        result.append(job)
    return result


SORT_KEYS = {
    "score": lambda job: job.score,
    "match": lambda job: job.match_percentage,
    "job": lambda job: job.title.lower(),
    "location": lambda job: (job.location or "").lower(),
    "recommendation": lambda job: job.recommendation.lower(),
    "stage": lambda job: list(PipelineStage).index(job.stage),
    "feedback": lambda job: job.feedback.value if job.feedback else "",
}


def sort_jobs(jobs: list[RankedJob], key: str, descending: bool) -> list[RankedJob]:
    """Stable sort; ties keep the default order (best score first)."""
    return sorted(jobs, key=SORT_KEYS[key], reverse=descending)

