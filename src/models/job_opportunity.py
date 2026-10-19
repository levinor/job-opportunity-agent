from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class JobStatus(str, Enum):
    DISCOVERED = "DISCOVERED"
    SELECTED = "SELECTED"
    # Reserved for the future asynchronous analysis queue; not used yet.
    QUEUED_FOR_ANALYSIS = "QUEUED_FOR_ANALYSIS"
    ANALYZING = "ANALYZING"
    ANALYZED = "ANALYZED"
    APPLIED = "APPLIED"
    REJECTED = "REJECTED"
    # Reviewed by the user, who decided not to send it to AI.
    REVIEWED_OUT = "REVIEWED_OUT"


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

    status: JobStatus = JobStatus.DISCOVERED