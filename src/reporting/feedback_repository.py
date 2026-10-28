import json
from datetime import datetime

from models.job_feedback import (
    Feedback,
    FeedbackEntry,
    Reason,
    valid_reasons,
)
from reporting import database


class FeedbackRepository:
    """At most one active feedback per job (job_id is the primary key)."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def set_feedback(
        self,
        job_id: str,
        feedback: Feedback,
        reasons: list[Reason] | None = None,
    ) -> FeedbackEntry:
        feedback = Feedback(feedback)
        kept = valid_reasons(feedback, [Reason(reason) for reason in reasons or []])
        with database.transaction(self.db_path) as connection:
            if connection.execute(
                "SELECT 1 FROM jobs WHERE job_id = ?", (str(job_id),)
            ).fetchone() is None:
                raise KeyError(f"Job not found: {job_id}")
            connection.execute(
                "INSERT INTO job_feedback (job_id, feedback, reasons, created_at) "
                "VALUES (?, ?, ?, ?) "
                "ON CONFLICT(job_id) DO UPDATE SET "
                "feedback = excluded.feedback, reasons = excluded.reasons, "
                "created_at = excluded.created_at",
                (
                    str(job_id),
                    feedback.value,
                    json.dumps([reason.value for reason in kept]),
                    datetime.now().astimezone().isoformat(),
                ),
            )
        return FeedbackEntry(feedback, tuple(kept))

    def clear_feedback(self, job_id: str) -> None:
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "DELETE FROM job_feedback WHERE job_id = ?", (str(job_id),)
            )

    def get_feedback(self, job_id: str) -> Feedback | None:
        return self.get_all().get(str(job_id))

    def get_all(self) -> dict[str, Feedback]:
        return {job_id: entry.feedback for job_id, entry in self.get_all_entries().items()}

    def get_all_entries(self) -> dict[str, FeedbackEntry]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                "SELECT job_id, feedback, reasons FROM job_feedback"
            ).fetchall()
        entries = {}
        for row in rows:
            feedback = Feedback(row["feedback"])
            reasons = []
            for value in json.loads(row["reasons"] or "[]"):
                try:
                    reasons.append(Reason(value))
                except ValueError:
                    continue
            entries[row["job_id"]] = FeedbackEntry(feedback, tuple(reasons))
        return entries
