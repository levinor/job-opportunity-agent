from datetime import datetime

from models.pipeline import DEFAULT_STAGE, PipelineStage, StageChange
from repositories import database


class PipelineRepository:
    """Current stage per job plus the full history of changes.

    A job without a row is implicitly DISCOVERED since its ``first_seen``.
    """

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get_all_stages(self) -> dict[str, tuple[PipelineStage, datetime]]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                "SELECT job_id, stage, entered_at FROM pipeline_stage"
            ).fetchall()
        return {
            row["job_id"]: (PipelineStage(row["stage"]), datetime.fromisoformat(row["entered_at"]))
            for row in rows
        }

    def set_stage(self, job_id: str, stage: PipelineStage, note: str | None = None) -> StageChange:
        """Move a job to a stage, recording the change. Raises KeyError for unknown jobs."""
        now = datetime.now().astimezone()
        with database.transaction(self.db_path) as connection:
            job = connection.execute(
                "SELECT first_seen FROM jobs WHERE job_id = ?", (str(job_id),)
            ).fetchone()
            if job is None:
                raise KeyError(f"Job not found: {job_id}")
            current = connection.execute(
                "SELECT stage, entered_at FROM pipeline_stage WHERE job_id = ?",
                (str(job_id),),
            ).fetchone()
            previous = PipelineStage(current["stage"]) if current else DEFAULT_STAGE
            entered = (
                _parse(current["entered_at"]) if current else _parse(job["first_seen"]) or now
            )
            if previous == stage:
                return StageChange(str(job_id), previous, stage, now, note, 0)
            connection.execute(
                "INSERT INTO pipeline_stage (job_id, stage, entered_at) VALUES (?, ?, ?) "
                "ON CONFLICT(job_id) DO UPDATE SET stage = excluded.stage, "
                "entered_at = excluded.entered_at",
                (str(job_id), stage.value, now.isoformat()),
            )
            connection.execute(
                "INSERT INTO pipeline_history (job_id, from_stage, to_stage, changed_at, note) "
                "VALUES (?, ?, ?, ?, ?)",
                (str(job_id), previous.value, stage.value, now.isoformat(), note),
            )
        return StageChange(
            str(job_id), previous, stage, now, note, max(0, int((now - entered).total_seconds()))
        )

    def get_history(self, job_id: str) -> list[StageChange]:
        """Oldest first; each change carries the time spent in the stage it left."""
        with database.reader(self.db_path) as connection:
            job = connection.execute(
                "SELECT first_seen FROM jobs WHERE job_id = ?", (str(job_id),)
            ).fetchone()
            rows = connection.execute(
                "SELECT from_stage, to_stage, changed_at, note FROM pipeline_history "
                "WHERE job_id = ? ORDER BY id",
                (str(job_id),),
            ).fetchall()
        entered = _parse(job["first_seen"]) if job else None
        changes = []
        for row in rows:
            changed_at = datetime.fromisoformat(row["changed_at"])
            duration = (
                max(0, int((changed_at - entered).total_seconds())) if entered else None
            )
            changes.append(
                StageChange(
                    str(job_id),
                    PipelineStage(row["from_stage"]) if row["from_stage"] else None,
                    PipelineStage(row["to_stage"]),
                    changed_at,
                    row["note"],
                    duration,
                )
            )
            entered = changed_at
        return changes

    def get_all_history(self) -> list[StageChange]:
        """Every change of every job, used for the aggregated time-per-stage metric."""
        with database.reader(self.db_path) as connection:
            job_ids = [
                row["job_id"]
                for row in connection.execute("SELECT DISTINCT job_id FROM pipeline_history")
            ]
        return [change for job_id in job_ids for change in self.get_history(job_id)]


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(value)
    return parsed if parsed.tzinfo else parsed.astimezone()
