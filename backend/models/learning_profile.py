from typing import Literal

from pydantic import BaseModel, Field


class LearningInference(BaseModel):
    """One inferred statement about the user's preferences (generated, never typed)."""

    text: str
    kind: Literal["positive", "negative"]
    evidence: int = 0  # number of decisions supporting it


class LearningProfile(BaseModel):
    """What the system has inferred about the user so far.

    Why it exists: a persistent home for inferences. Today they come from the
    heuristic pattern detector; later AI-generated insights can be stored here
    without changing the API or the UI.
    """

    inferences: list[LearningInference] = Field(default_factory=list)
    based_on_decisions: int = 0
    updated_at: str | None = None


class LearningProfileStatus(LearningProfile):
    """The stored profile plus whether new decisions arrived since it was computed."""

    current_decisions: int = 0
    stale: bool = False
