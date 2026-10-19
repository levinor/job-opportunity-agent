from dataclasses import dataclass
from datetime import datetime


@dataclass
class JobOpportunity:

    job_id: object

    source: str

    title: str

    company: str | None = None

    location: str | None = None

    salary: str | None = None

    url: str | None = None    

    score: int | None = None

    extraction_source: str = "llm"

    first_seen: datetime | None = None

    last_seen: datetime | None = None

    deep_analyzed: bool = False

    deep_score: int | None = None

    deep_summary: str | None = None