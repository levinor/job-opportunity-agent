from dataclasses import dataclass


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