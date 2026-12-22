from pydantic import BaseModel


class CareerProjection(BaseModel):
    """Does the role move the candidate towards their target level? (computed on read)"""

    score: int  # 0-100
    label: str
    source: str = "title"  # "title" (heuristic) | "ai" (career_progression dimension)
