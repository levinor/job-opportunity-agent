"""CandidateContext: the single object the AI agents receive about the candidate.

Why it exists: judging an offer "like a career coach" needs the CV, the story,
the career priorities and direction, the target roles, what the system has
learned and the decisions made so far. Gathering them here (instead of in each
agent or prompt) means every future agent consumes the same, versionable input.
"""
from pydantic import BaseModel, Field

from models.candidate_profile import (
    CareerDirection,
    CompanyPreferences,
    Compensation,
    CurrentPosition,
    TargetRole,
)


class FeedbackExample(BaseModel):
    title: str
    company: str | None = None
    feedback: str  # INTERESTING | NOT_INTERESTING
    reasons: list[str] = Field(default_factory=list)


class CandidateContext(BaseModel):
    cv: str = ""
    professional_story: str = ""
    current_position: CurrentPosition = Field(default_factory=CurrentPosition)
    desired_roles: list[str] = Field(default_factory=list)
    target_role: TargetRole = Field(default_factory=TargetRole)
    career_goals: list[str] = Field(default_factory=list)
    growth_expectations: str = ""
    # Only the priorities the user has set, as (label, weight 1-10), highest first.
    career_priorities: list[tuple[str, int]] = Field(default_factory=list)
    career_direction: CareerDirection = Field(default_factory=CareerDirection)
    preferred_responsibilities: list[str] = Field(default_factory=list)
    preferred_company_types: list[str] = Field(default_factory=list)
    preferred_work_style: list[str] = Field(default_factory=list)
    preferred_locations: list[str] = Field(default_factory=list)
    company_preferences: CompanyPreferences = Field(default_factory=CompanyPreferences)
    hard_red_flags: list[str] = Field(default_factory=list)
    soft_red_flags: list[str] = Field(default_factory=list)
    compensation: Compensation = Field(default_factory=Compensation)
    learning_profile: list[str] = Field(default_factory=list)
    historical_feedback: list[FeedbackExample] = Field(default_factory=list)
    completeness_percent: int = 0
    # Important profile data that is still empty: the AI must flag the lower precision.
    missing_important: list[str] = Field(default_factory=list)
