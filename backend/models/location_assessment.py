from pydantic import BaseModel, Field


class LocationAssessment(BaseModel):
    """How realistic an offer is for a candidate living in Valencia (computed on read)."""

    # 0-100: 100 = fully viable (remote), 0 = impossible (onsite far away).
    score: int
    # "good" | "warn" | "bad" | "unknown": drives the ✅ / ⚠️ / ❌ / ❔ marker.
    verdict: str
    label: str
    # "remote" | "hybrid" | "onsite" | "unknown_work_mode" (nothing says how much presence is needed).
    work_mode: str = "unknown_work_mode"
    # Debug trace when an explicit description field ("Location: Remote") decided the mode.
    work_mode_evidence: str | None = None
    work_mode_source: str | None = None
    # Explicit facts: the listed location and verbatim fragments of the description.
    evidence: list[str] = Field(default_factory=list)
    # Indirect hints (US benefits, USD salary...). Observations only, never a penalty.
    inferred_signals: list[str] = Field(default_factory=list)
    # What cannot be determined from the text.
    uncertainty: str | None = None
    # "high" = explicit statement, "medium" = reasonable reading, "low" = not enough information.
    confidence: str = "low"
    # Explicit region the candidate would have to live in / be allowed to work in.
    restriction: str | None = None
    # True when location says nothing reliable: it is left out of the final score.
    neutral: bool = False
    # Final score minus the score that ignores geography (positive for remote jobs).
    impact: int = 0
    score_without_location: int | None = None
