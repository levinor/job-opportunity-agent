from pydantic import BaseModel


class ScoreComponent(BaseModel):
    """One part of the final score: its 0-100 value and the weight (%) really applied."""

    key: str
    label: str
    score: int
    weight: int
