from datetime import datetime

from models.evaluation_trace import EvaluationFeedback, EvaluationFeedbackInput
from repositories import database


class EvaluationFeedbackRepository:
    """"Was this evaluation helpful?" answers: one per evaluation run, editable."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    @staticmethod
    def _from_row(row) -> EvaluationFeedback:
        return EvaluationFeedback(
            evaluation_id=row["evaluation_id"],
            job_id=row["job_id"],
            helpful=bool(row["helpful"]),
            comment=row["comment"],
            match_score=row["match_score"],
            model=row["model"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get(self, evaluation_id: str) -> EvaluationFeedback | None:
        with database.reader(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM evaluation_feedback WHERE evaluation_id = ?", (evaluation_id,)
            ).fetchone()
        return self._from_row(row) if row else None

    def save(
        self,
        evaluation_id: str,
        job_id: str,
        body: EvaluationFeedbackInput,
        match_score: int | None,
        model: str,
    ) -> EvaluationFeedback:
        now = datetime.now().astimezone().isoformat()
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO evaluation_feedback (evaluation_id, job_id, helpful, comment, "
                "match_score, model, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(evaluation_id) DO UPDATE SET helpful = excluded.helpful, "
                "comment = excluded.comment, updated_at = excluded.updated_at",
                (evaluation_id, job_id, int(body.helpful), body.comment.strip(), match_score, model, now, now),
            )
        saved = self.get(evaluation_id)
        assert saved is not None
        return saved

    def delete(self, evaluation_id: str) -> None:
        with database.transaction(self.db_path) as connection:
            connection.execute("DELETE FROM evaluation_feedback WHERE evaluation_id = ?", (evaluation_id,))

    def list_all(self) -> list[EvaluationFeedback]:
        """For future learning systems: every rated evaluation, newest first."""
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                "SELECT * FROM evaluation_feedback ORDER BY updated_at DESC"
            ).fetchall()
        return [self._from_row(row) for row in rows]
