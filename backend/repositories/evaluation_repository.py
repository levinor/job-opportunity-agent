import json
from datetime import datetime

from models.stored_evaluation import StoredEvaluation
from repositories import database


class EvaluationRepository:
    """One AI evaluation per job (re-evaluating overwrites the previous one)."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    @staticmethod
    def _from_row(row) -> StoredEvaluation:
        return StoredEvaluation(
            job_id=row["job_id"],
            description=row["description"],
            match_score=row["match_score"],
            recommendation=row["recommendation"],
            strengths=json.loads(row["strengths"]),
            concerns=json.loads(row["concerns"]),
            red_flags=json.loads(row["red_flags"]),
            summary=row["summary"],
            key_questions=json.loads(row["key_questions"]),
            verdict=row["verdict"],
            dimension_scores=json.loads(row["dimension_scores"]),
            job_analysis=json.loads(row["job_analysis"]),
            candidate_profile=json.loads(row["candidate_profile"]),
            evaluation_reasoning=json.loads(row["evaluation_reasoning"]),
            evaluation_id=row["evaluation_id"],
            model=row["model"],
            evaluated_at=row["evaluated_at"],
        )

    def get(self, job_id: str) -> StoredEvaluation | None:
        with database.reader(self.db_path) as connection:
            row = connection.execute(
                "SELECT * FROM job_evaluation WHERE job_id = ?", (str(job_id),)
            ).fetchone()
        return self._from_row(row) if row else None

    def get_all(self) -> dict[str, StoredEvaluation]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute("SELECT * FROM job_evaluation").fetchall()
        return {row["job_id"]: self._from_row(row) for row in rows}

    def save(self, evaluation: StoredEvaluation) -> StoredEvaluation:
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO job_evaluation (job_id, description, match_score, recommendation, "
                "strengths, concerns, red_flags, summary, key_questions, verdict, dimension_scores, "
                "job_analysis, candidate_profile, evaluation_reasoning, evaluation_id, model, evaluated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(job_id) DO UPDATE SET description = excluded.description, "
                "match_score = excluded.match_score, recommendation = excluded.recommendation, "
                "strengths = excluded.strengths, concerns = excluded.concerns, "
                "red_flags = excluded.red_flags, summary = excluded.summary, "
                "key_questions = excluded.key_questions, verdict = excluded.verdict, "
                "dimension_scores = excluded.dimension_scores, job_analysis = excluded.job_analysis, "
                "candidate_profile = excluded.candidate_profile, "
                "evaluation_reasoning = excluded.evaluation_reasoning, "
                "evaluation_id = excluded.evaluation_id, "
                "model = excluded.model, evaluated_at = excluded.evaluated_at",
                (
                    evaluation.job_id,
                    evaluation.description,
                    evaluation.match_score,
                    evaluation.recommendation,
                    json.dumps(evaluation.strengths),
                    json.dumps(evaluation.concerns),
                    json.dumps(evaluation.red_flags),
                    evaluation.summary,
                    json.dumps(evaluation.key_questions),
                    evaluation.verdict,
                    json.dumps(evaluation.dimension_scores),
                    json.dumps(evaluation.job_analysis),
                    json.dumps(evaluation.candidate_profile),
                    json.dumps(evaluation.evaluation_reasoning),
                    evaluation.evaluation_id,
                    evaluation.model,
                    evaluation.evaluated_at,
                ),
            )
        return evaluation

    def delete(self, job_id: str) -> None:
        with database.transaction(self.db_path) as connection:
            connection.execute("DELETE FROM job_evaluation WHERE job_id = ?", (str(job_id),))

    @staticmethod
    def now() -> str:
        return datetime.now().astimezone().isoformat()
