from pydantic import BaseModel, Field

from models.job_feedback import Feedback, Reason
from models.pipeline import PipelineStage


class RankedJob(BaseModel):
    """One row of Job Rankings / one Kanban card. Computed on read, never stored."""

    job_id: str
    title: str
    company: str | None = None
    location: str | None = None
    url: str | None = None
    source: str = ""
    work_mode: str
    country: str
    # Keyword score from the extractor, preference score learned from feedback
    # (None until the first decision) and the blend used to sort.
    original_score: int | None = None
    preference_score: int | None = None
    score: int
    ai_score: int | None = None
    ai_evaluated: bool = False
    # Fit against the stored candidate profile (0-100).
    match_percentage: int
    recommendation: str
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    feedback: Feedback | None = None
    feedback_reasons: list[Reason] = Field(default_factory=list)
    stage: PipelineStage
    # Seconds spent in the current stage.
    stage_seconds: int = 0
    first_seen: str | None = None
