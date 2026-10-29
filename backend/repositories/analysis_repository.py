import json
import sqlite3
from datetime import datetime

from models.job_analysis import JobAnalysis
from repositories import database

_COLUMNS = (
    "job_id, analysis_date, deep_score, summary, pros, cons, "
    "technologies, responsibilities, analysis_version"
)


class AnalysisRepository:

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get_by_job_id(self, job_id: str) -> JobAnalysis | None:
        with database.reader(self.db_path) as connection:
            row = connection.execute(
                f"SELECT {_COLUMNS} FROM analysis WHERE job_id = ?",
                (job_id,),
            ).fetchone()
        return self._analysis_from_row(row) if row else None

    def get_all(self) -> list[JobAnalysis]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM analysis ORDER BY rowid"
            ).fetchall()
        return [self._analysis_from_row(row) for row in rows]

    def save(self, analysis: JobAnalysis) -> None:
        with database.transaction(self.db_path) as connection:
            try:
                connection.execute(
                    f"INSERT INTO analysis ({_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?)",
                    self._values(analysis),
                )
            except sqlite3.IntegrityError:
                raise ValueError(
                    f"Analysis for job '{analysis.job_id}' already exists; use update()."
                ) from None

    def update(self, analysis: JobAnalysis) -> None:
        with database.transaction(self.db_path) as connection:
            cursor = connection.execute(
                """
                UPDATE analysis SET analysis_date = ?, deep_score = ?, summary = ?,
                    pros = ?, cons = ?, technologies = ?, responsibilities = ?,
                    analysis_version = ?
                WHERE job_id = ?
                """,
                self._values(analysis)[1:] + (analysis.job_id,),
            )
            if cursor.rowcount == 0:
                raise KeyError(f"Analysis for job '{analysis.job_id}' was not found.")

    @staticmethod
    def _values(analysis: JobAnalysis) -> tuple:
        return (
            analysis.job_id,
            analysis.analysis_date.isoformat(),
            analysis.deep_score,
            analysis.summary,
            json.dumps(analysis.pros, ensure_ascii=False),
            json.dumps(analysis.cons, ensure_ascii=False),
            json.dumps(analysis.technologies, ensure_ascii=False),
            json.dumps(analysis.responsibilities, ensure_ascii=False),
            analysis.analysis_version,
        )

    @staticmethod
    def _analysis_from_row(row: sqlite3.Row) -> JobAnalysis:
        return JobAnalysis(
            job_id=row["job_id"],
            analysis_date=datetime.fromisoformat(row["analysis_date"]),
            deep_score=row["deep_score"],
            summary=row["summary"],
            pros=json.loads(row["pros"]),
            cons=json.loads(row["cons"]),
            technologies=json.loads(row["technologies"]),
            responsibilities=json.loads(row["responsibilities"]),
            analysis_version=row["analysis_version"],
        )
