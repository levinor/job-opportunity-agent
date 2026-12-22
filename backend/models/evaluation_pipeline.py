"""Data contracts of the multi-stage evaluation pipeline.

Why it exists: each stage (job analysis → candidate profile → career coach) exchanges
a typed, versionable object instead of free text. That is what lets future features
(feedback history, liked/disliked comparables, comparison between offers, personalised
learning) plug in as extra *inputs* (``EvaluationSignals``) without touching the stages.
"""
from typing import Literal

from pydantic import BaseModel, Field

Confidence = Literal["high", "medium", "low"]
Scope = Literal["single_team", "multi_team", "organizational", "unknown"]

# The dimensions the job analysis scores (0-10), each with evidence and confidence.
JOB_DIMENSIONS = (
    "hands_on_level",
    "architecture_ownership",
    "technical_leadership",
    "people_management",
    "business_influence",
    "mentoring_expectation",
    "delivery_focus",
    "operational_load",
    "strategic_influence",
    "cross_team_influence",
    "remote_flexibility",
)

# The fit dimensions the career coach scores (0-100).
FIT_DIMENSIONS = (
    "career_progression",
    "architecture_fit",
    "technical_leadership_fit",
    "organizational_influence_fit",
    "business_impact_fit",
    "lifestyle_fit",
)

NO_EVIDENCE = "No explicit evidence found"


class ScoredSignal(BaseModel):
    """One 0-10 reading of the job description, always with its evidence and confidence."""

    score: int = Field(default=0, ge=0, le=10)
    confidence: Confidence = "low"
    reason: str = NO_EVIDENCE
    # Short verbatim quotes from the job description (verified by the pipeline).
    evidence: list[str] = Field(default_factory=list)


class StructuredJobProfile(BaseModel):
    """Stage 1 output: what the offer really says, separated from what it is called."""

    is_job_description: bool = True
    insufficient_reason: str = ""
    role_summary: str = ""
    title_level: str = ""  # level suggested by the title alone
    career_level: str = ""  # level suggested by the responsibilities (title vs scope)
    scope: Scope = "unknown"
    scope_evidence: list[str] = Field(default_factory=list)
    signals: dict[str, ScoredSignal] = Field(default_factory=dict)
    # Where the candidate must live / be allowed to work. Only explicit, quoted statements:
    # {"restriction": "explicit"|"none_found", "type", "regions", "evidence", "inferred_signals", "visa_sponsorship"}
    location_eligibility: dict = Field(default_factory=dict)
    # Requirements that can discard the offer (on-call, work authorization...), each with a
    # verified quote: [{"category", "requirement", "evidence", "region", "value"}].
    hard_constraints: list[dict] = Field(default_factory=list)
    # What the description does not say but a decision would need.
    unknowns: list[str] = Field(default_factory=list)


class StructuredCandidateProfile(BaseModel):
    """Stage 2 output: the stored profile normalised into stable, comparable facts."""

    desired_level: str = ""
    current_level: str = ""
    target_titles: list[str] = Field(default_factory=list)
    prefers_architecture: bool = False
    prefers_cross_team_scope: bool = False
    prefers_people_management: bool = False
    accepts_hands_on_when_combined_with_leadership: bool = True
    values_business_impact: bool = False
    values_remote_flexibility: bool = False
    # What this person said feels like a promotion / lateral move / step backwards.
    promotion_criteria: list[str] = Field(default_factory=list)
    lateral_criteria: list[str] = Field(default_factory=list)
    regression_criteria: list[str] = Field(default_factory=list)
    hard_red_flags: list[str] = Field(default_factory=list)
    soft_red_flags: list[str] = Field(default_factory=list)
    career_narrative: str = ""
    # Which profile data justified each boolean (auditable normalisation).
    rationale: dict[str, str] = Field(default_factory=dict)


class FeedbackSignal(BaseModel):
    title: str
    company: str | None = None
    feedback: str
    reasons: list[str] = Field(default_factory=list)


class EvaluationSignals(BaseModel):
    """Optional, growing context for the coach. New personalisation = new fields here."""

    historical_feedback: list[FeedbackSignal] = Field(default_factory=list)
    learned_preferences: list[str] = Field(default_factory=list)
    missing_profile_data: list[str] = Field(default_factory=list)
    # Reserved for future work: summaries of previously liked / disliked offers and
    # of other opportunities to compare against.
    liked_examples: list[str] = Field(default_factory=list)
    disliked_examples: list[str] = Field(default_factory=list)
    comparables: list[str] = Field(default_factory=list)


class CoachInput(BaseModel):
    title: str
    company: str | None = None
    location: str | None = None
    job: StructuredJobProfile
    candidate: StructuredCandidateProfile
    signals: EvaluationSignals = Field(default_factory=EvaluationSignals)


class CareerPathAlignment(BaseModel):
    """Does this offer move the candidate toward the career path they want?"""

    strong_alignment: list[str] = Field(default_factory=list)
    potential_misalignment: list[str] = Field(default_factory=list)
    fit_with_path: str = ""  # how the offer fits the candidate's professional path
    skills_developed: list[str] = Field(default_factory=list)
    influence_vs_depth: str = ""  # widens organisational influence or deepens one domain?
    breadth_vs_specialization: str = ""
    leadership_vs_individual: str = ""
    platform_vs_consulting: str = ""
    outlook_3_5_years: str = ""  # does it bring the candidate closer to their goals in 3-5 years?
    trajectory_assessment: str = ""  # where it pushes the career, door it opens, door it closes


class ApplyDecision(BaseModel):
    """Decision support: reasons on both sides and what is still unknown (never a bare yes/no)."""

    reasons_to_apply: list[str] = Field(default_factory=list)
    reasons_not_to_apply: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)


class LeverageAssessment(BaseModel):
    """Where the candidate adds most value in the role: implementation or organisational influence."""

    # "A" implementation, "B" balanced, "C" transversal / organisational influence.
    category: str = ""
    category_label: str = ""
    reasoning: str = ""
    evidence_for_influence: list[str] = Field(default_factory=list)
    evidence_for_implementation: list[str] = Field(default_factory=list)
    operational_load_note: str = ""  # share of debugging / ops / support and whether it wastes experience
    dominant_effect: str = ""  # "organizational_influence" | "individual_implementation" | "mixed"
    career_direction: str = ""  # path advanced: Principal Architect, Staff, Strategy... or depth in stack/product/domain/infra
    deepens: str = ""  # "stack" | "product" | "domain" | "infrastructure" | "none"


class CoachReasoning(BaseModel):
    """Stage 3 reasoning, written *before* the scores so the numbers follow from it."""

    leverage_assessment: LeverageAssessment = Field(default_factory=LeverageAssessment)
    career_path_alignment: CareerPathAlignment = Field(default_factory=CareerPathAlignment)
    would_i_apply: ApplyDecision = Field(default_factory=ApplyDecision)
    trajectory: str = ""  # step forward / sideways / backwards, and why
    trade_offs: list[str] = Field(default_factory=list)
    hands_on_assessment: str = ""  # vehicle for influence, or pure implementation?
    scope_vs_title: str = ""
    management_assessment: str = ""
    uncertainties: list[str] = Field(default_factory=list)
    dimension_notes: dict[str, str] = Field(default_factory=dict)


class CoachOutput(BaseModel):
    reasoning: CoachReasoning = Field(default_factory=CoachReasoning)
    dimension_scores: dict[str, int] = Field(default_factory=dict)
    match_score: int = Field(default=0, ge=0, le=100)
    recommendation: str = ""
    summary: str = ""
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    key_questions: list[str] = Field(default_factory=list)
    verdict: str = ""
