"""Models of the evaluation trace system (Settings → Diagnostics) and of evaluation feedback.

Why it exists: every LLM call is recorded so a bad evaluation can be debugged (what prompt, what
raw answer, how many tokens, how long) and so future quality work and learning can replay and
analyse real runs. ``evaluation_id`` ties together the calls (stages) of one evaluation run, the
stored evaluation, and the user's "was this helpful?" answer.
"""
from pydantic import BaseModel, Field


class TraceRecord(BaseModel):
    id: int | None = None
    evaluation_id: str
    job_id: str | None = None
    stage: str = ""  # job_analysis | candidate_profile | career_coach | cv_extraction ...
    timestamp: str
    provider: str = ""
    model: str = ""
    system_prompt: str = ""
    user_prompt: str = ""
    raw_input: str = ""  # the stage's source data before it was wrapped into the prompt
    raw_output: str = ""
    parsed_output: dict | list | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    duration_ms: int = 0
    success: bool = True
    error_message: str | None = None


class RunSummary(BaseModel):
    """One evaluation run (all its stage calls) as a row of the timeline."""

    evaluation_id: str
    job_id: str | None = None
    job_title: str | None = None
    timestamp: str
    provider: str = ""
    model: str = ""
    stages: int
    duration_ms: int
    input_tokens: int
    output_tokens: int
    success: bool
    helpful: bool | None = None  # the user's feedback, when given


class RunPage(BaseModel):
    total: int
    runs: list[RunSummary]


class RunDetail(BaseModel):
    summary: RunSummary
    traces: list[TraceRecord]


class DiagnosticsSettings(BaseModel):
    # Retention counts evaluation runs (all the stage calls of an evaluation count as one).
    keep_last: int = Field(default=200, ge=1, le=10_000)
    auto_cleanup: bool = True


class TraceStats(BaseModel):
    runs: int
    traces: int
    size_bytes: int


class EvaluationFeedbackInput(BaseModel):
    helpful: bool
    comment: str = Field(default="", max_length=2000)


class EvaluationFeedback(EvaluationFeedbackInput):
    evaluation_id: str
    job_id: str
    match_score: int | None = None  # AI score of the evaluation when it was rated
    model: str = ""
    created_at: str
    updated_at: str
