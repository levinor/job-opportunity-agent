from pydantic import BaseModel, Field


class StoredEvaluation(BaseModel):
    """An AI evaluation saved for one job, together with the description it was based on.

    Why it exists: evaluations are expensive and descriptions are pasted by hand,
    so both are persisted. The ranking reads this to replace its heuristic score.
    """

    job_id: str
    description: str
    match_score: int = Field(ge=0, le=100)
    recommendation: str = ""  # the Career Classification (Strong Promotion ... Step Backwards)
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    key_questions: list[str] = Field(default_factory=list)
    verdict: str = ""
    summary: str = ""
    # Explainability artifact of the multi-stage pipeline (empty for old evaluations).
    dimension_scores: dict[str, int] = Field(default_factory=dict)
    job_analysis: dict = Field(default_factory=dict)
    candidate_profile: dict = Field(default_factory=dict)
    evaluation_reasoning: dict = Field(default_factory=dict)
    evaluation_id: str = ""  # ties this evaluation to its traces (Diagnostics) and feedback
    model: str = ""
    evaluated_at: str
