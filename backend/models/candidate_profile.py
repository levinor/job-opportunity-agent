"""Candidate Profile Engine: the persistent, rich description of what the user wants.

Why it exists: offers must be evaluated against *this* candidate the way a career
coach would: where they start from (current position), where they want to go
(target role, priorities, direction) and what they refuse (red flags). The same
data feeds the heuristic ranking today and, through ``CandidateContext``, the
AI agents (OpenAI / Azure OpenAI) when they judge an offer.

Storage: the whole profile is one JSON document (``candidate_profile`` table).
Every new field has a default, so profiles saved by older versions still load,
and the legacy ``avoid_signals`` list is migrated into hard/soft red flags by
``_migrate_legacy`` (no information is lost).
"""
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)


def _clean_tags(values: list[str]) -> list[str]:
    """Trim, drop empties and case-insensitive duplicates, keeping the first spelling."""
    unique: dict[str, str] = {}
    for value in values:
        tag = value.strip()
        if tag:
            unique.setdefault(tag.lower(), tag)
    return list(unique.values())


Tags = Annotated[list[str], AfterValidator(_clean_tags)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)]
LongText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=10000)]

Seniority = Literal["", "Senior", "Lead", "Staff", "Principal", "Director"]
Timeline = Literal["", "Immediately", "6 months", "1 year", "2 years"]
CompanyStage = Literal["Startup", "Scale-up", "Product company", "Enterprise", "Consulting"]
CompanySize = Literal["1-50", "50-200", "200-1000", "1000+"]

# Career priorities: key -> label. Weights are 1-10 and only the ones the user
# has set are stored (an absent key means "not decided yet", not "5").
PRIORITIES: dict[str, str] = {
    "technical_impact": "Technical impact",
    "architecture_ownership": "Architecture ownership",
    "technical_leadership": "Technical leadership",
    "people_leadership": "People leadership",
    "mentoring": "Mentoring",
    "hands_on_coding": "Hands-on coding",
    "innovation": "Innovation",
    "business_influence": "Business influence",
    "compensation": "Compensation",
    "work_life_balance": "Work-life balance",
    "remote_flexibility": "Remote flexibility",
}

# Legacy "avoid signals" containing these are migrated as hard red flags.
HARD_HINTS = ("staff augment", "body shop", "bodyshop", "outsourc", "staffing")


class CurrentPosition(BaseModel):
    title: Text = ""
    responsibilities: Text = ""
    years_of_experience: int | None = Field(None, ge=0, le=60)
    leadership_experience: Text = ""
    architecture_experience: Text = ""
    people_management_experience: Text = ""


class TargetRole(BaseModel):
    # The target role *titles* are ``CandidateProfile.desired_roles`` (kept as is
    # because the ranking already uses it); the profile page shows them here.
    desired_seniority: Seniority = ""
    desired_timeline: Timeline = ""


class CompanyPreferences(BaseModel):
    stages: list[CompanyStage] = Field(default_factory=list)
    sizes: list[CompanySize] = Field(default_factory=list)
    industries: Tags = Field(default_factory=list)


class Compensation(BaseModel):
    expected_min: int | None = Field(None, ge=0)
    expected_max: int | None = Field(None, ge=0)
    currency: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8)] = "EUR"
    nice_to_have: int | None = Field(None, ge=0)
    dream: int | None = Field(None, ge=0)
    bonus_importance: int | None = Field(None, ge=1, le=10)


class CareerDirection(BaseModel):
    """Open questions. Their answers are the most valuable context for the AI."""

    promotion_signals: Text = ""  # what would make a role feel like a promotion
    lateral_signals: Text = ""  # ... like a lateral move
    backward_signals: Text = ""  # ... like a step backwards
    more_of: Text = ""  # work I want to do more of
    less_of: Text = ""  # work I want to do less of
    known_for_in_five_years: Text = ""


class CandidateProfile(BaseModel):
    # Original fields (unchanged names, used by the ranking).
    desired_roles: Tags = Field(default_factory=list)
    preferred_responsibilities: Tags = Field(default_factory=list)
    preferred_company_types: Tags = Field(default_factory=list)
    preferred_work_style: Tags = Field(default_factory=list)
    preferred_locations: Tags = Field(default_factory=list)
    career_goals: Tags = Field(default_factory=list)
    growth_expectations: Text = ""
    # ``cv_text`` is managed only through the CV endpoints (extracted from an
    # uploaded file), never through PUT /profile.
    cv_text: str = ""

    # Avoid signals, split by severity: hard = strong score penalty, soft = moderate.
    hard_red_flags: Tags = Field(default_factory=list)
    soft_red_flags: Tags = Field(default_factory=list)

    current_position: CurrentPosition = Field(default_factory=CurrentPosition)
    target_role: TargetRole = Field(default_factory=TargetRole)
    priorities: dict[str, int] = Field(default_factory=dict)
    company_preferences: CompanyPreferences = Field(default_factory=CompanyPreferences)
    compensation: Compensation = Field(default_factory=Compensation)
    career_direction: CareerDirection = Field(default_factory=CareerDirection)
    professional_story: LongText = ""

    @model_validator(mode="before")
    @classmethod
    def _migrate_legacy(cls, data):
        """Profiles saved before red flags were split carry a flat ``avoid_signals``."""
        if isinstance(data, dict) and "avoid_signals" in data:
            data = dict(data)
            legacy = [str(item) for item in (data.pop("avoid_signals") or [])]
            if not data.get("hard_red_flags") and not data.get("soft_red_flags"):
                data["hard_red_flags"] = [i for i in legacy if any(h in i.lower() for h in HARD_HINTS)]
                data["soft_red_flags"] = [i for i in legacy if i not in data["hard_red_flags"]]
        return data

    @field_validator("priorities")
    @classmethod
    def _valid_priorities(cls, value: dict[str, int]) -> dict[str, int]:
        for key, weight in value.items():
            if key in PRIORITIES and not 1 <= weight <= 10:
                raise ValueError(f"Priority {key} must be between 1 and 10")
        return {key: weight for key, weight in value.items() if key in PRIORITIES}

    @property
    def avoid_signals(self) -> list[str]:
        """Compatibility view for code that does not care about severity."""
        return [*self.hard_red_flags, *self.soft_red_flags]


# Used until the user saves their own profile (taken from the stated career goals).
DEFAULT_PROFILE = CandidateProfile(
    desired_roles=["Principal Engineer", "Staff Engineer", "Principal Architect"],
    preferred_responsibilities=[
        "Technical strategy",
        "Cross-cutting architecture",
        "Mentoring",
        "Organizational influence",
        "Technical leadership",
    ],
    preferred_company_types=["Product company"],
    preferred_work_style=["Remote"],
    preferred_locations=["Europe", "Remote Europe"],
    career_goals=["Principal / Staff level technical leadership"],
    hard_red_flags=["Staff augmentation", "Body shopping"],
    soft_red_flags=["Senior Developer", "Hands-on only"],
)
