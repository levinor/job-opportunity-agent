"""Application-tracking ("Job Pipeline") domain model.

Why it exists: the original ``JobStatus`` describes how far a job got through the
*review/AI* workflow. Tracking a real application (applied, interviews, offer...)
is a different concern, so it lives in its own stage + history tables and does
not interact with ``JobStatus``.
"""
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class PipelineStage(str, Enum):
    DISCOVERED = "DISCOVERED"
    SAVED = "SAVED"
    APPLIED = "APPLIED"
    FIRST_INTERVIEW = "FIRST_INTERVIEW"
    TECHNICAL_INTERVIEW = "TECHNICAL_INTERVIEW"
    FINAL_INTERVIEW = "FINAL_INTERVIEW"
    OFFER = "OFFER"
    # The company turned the application down.
    REJECTED = "REJECTED"
    # The user dismissed the job (e.g. 👎); no application involved.
    DISCARDED = "DISCARDED"
    ACCEPTED = "ACCEPTED"


DEFAULT_STAGE = PipelineStage.DISCOVERED

# Kanban columns group the fine-grained stages shown in the stage selector.
KANBAN_COLUMNS: tuple[tuple[str, str, tuple[PipelineStage, ...]], ...] = (
    ("discovered", "Discovered", (PipelineStage.DISCOVERED,)),
    ("saved", "Saved", (PipelineStage.SAVED,)),
    ("applied", "Applied", (PipelineStage.APPLIED,)),
    (
        "interviewing",
        "Interviewing",
        (
            PipelineStage.FIRST_INTERVIEW,
            PipelineStage.TECHNICAL_INTERVIEW,
            PipelineStage.FINAL_INTERVIEW,
        ),
    ),
    ("offer", "Offer", (PipelineStage.OFFER, PipelineStage.ACCEPTED)),
    ("rejected", "Rejected", (PipelineStage.REJECTED,)),
    ("discarded", "Discarded", (PipelineStage.DISCARDED,)),
)


@dataclass
class StageChange:
    job_id: str
    from_stage: PipelineStage | None
    to_stage: PipelineStage
    changed_at: datetime
    note: str | None = None
    # Time spent in from_stage before this change (None for the first entry).
    duration_seconds: int | None = None
