from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class JobAnalysis:

    job_id: str

    analysis_date: datetime

    deep_score: int | None = None

    summary: str | None = None

    pros: list[str] = field(default_factory=list)

    cons: list[str] = field(default_factory=list)

    technologies: list[str] = field(default_factory=list)

    responsibilities: list[str] = field(default_factory=list)

    analysis_version: str = "1"
