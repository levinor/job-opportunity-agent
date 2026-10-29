import json
from datetime import datetime

from models.evaluation_trace import (
    DiagnosticsSettings,
    RunSummary,
    TraceRecord,
    TraceStats,
)
from repositories import database

_RUN_SELECT = (
    "SELECT t.evaluation_id, MAX(t.job_id) AS job_id, MIN(t.timestamp) AS timestamp, "
    "MAX(t.provider) AS provider, MAX(t.model) AS model, COUNT(*) AS stages, "
    "SUM(t.duration_ms) AS duration_ms, SUM(COALESCE(t.input_tokens, 0)) AS input_tokens, "
    "SUM(COALESCE(t.output_tokens, 0)) AS output_tokens, MIN(t.success) AS success, "
    "f.helpful AS helpful "
    "FROM evaluation_traces t LEFT JOIN evaluation_feedback f ON f.evaluation_id = t.evaluation_id "
)


def _summary(row) -> RunSummary:
    return RunSummary(
        evaluation_id=row["evaluation_id"],
        job_id=row["job_id"],
        timestamp=row["timestamp"],
        provider=row["provider"],
        model=row["model"],
        stages=row["stages"],
        duration_ms=row["duration_ms"] or 0,
        input_tokens=row["input_tokens"] or 0,
        output_tokens=row["output_tokens"] or 0,
        success=bool(row["success"]),
        helpful=None if row["helpful"] is None else bool(row["helpful"]),
    )


def _trace(row) -> TraceRecord:
    parsed = row["parsed_output"]
    return TraceRecord(
        id=row["id"],
        evaluation_id=row["evaluation_id"],
        job_id=row["job_id"],
        stage=row["stage"],
        timestamp=row["timestamp"],
        provider=row["provider"],
        model=row["model"],
        system_prompt=row["system_prompt"],
        user_prompt=row["user_prompt"],
        raw_input=row["raw_input"],
        raw_output=row["raw_output"],
        parsed_output=json.loads(parsed) if parsed else None,
        input_tokens=row["input_tokens"],
        output_tokens=row["output_tokens"],
        duration_ms=row["duration_ms"],
        success=bool(row["success"]),
        error_message=row["error_message"],
    )


class EvaluationTraceRepository:
    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def add(self, trace: TraceRecord) -> int:
        with database.transaction(self.db_path) as connection:
            cursor = connection.execute(
                "INSERT INTO evaluation_traces (evaluation_id, job_id, stage, timestamp, provider, "
                "model, system_prompt, user_prompt, raw_input, raw_output, parsed_output, "
                "input_tokens, output_tokens, duration_ms, success, error_message) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    trace.evaluation_id,
                    trace.job_id,
                    trace.stage,
                    trace.timestamp,
                    trace.provider,
                    trace.model,
                    trace.system_prompt,
                    trace.user_prompt,
                    trace.raw_input,
                    trace.raw_output,
                    json.dumps(trace.parsed_output) if trace.parsed_output is not None else None,
                    trace.input_tokens,
                    trace.output_tokens,
                    trace.duration_ms,
                    int(trace.success),
                    trace.error_message,
                ),
            )
            return int(cursor.lastrowid)

    def annotate(
        self, trace_id: int, parsed_output: dict | list | None, error_message: str | None
    ) -> None:
        """Adds the parsed result (or the parsing error) once the agent has interpreted the answer."""
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "UPDATE evaluation_traces SET parsed_output = ?, "
                "success = CASE WHEN ? IS NULL THEN success ELSE 0 END, "
                "error_message = COALESCE(?, error_message) WHERE id = ?",
                (
                    json.dumps(parsed_output) if parsed_output is not None else None,
                    error_message,
                    error_message,
                    trace_id,
                ),
            )

    def list_runs(self, limit: int, offset: int, only_failed: bool) -> tuple[int, list[RunSummary]]:
        having = "HAVING MIN(t.success) = 0 " if only_failed else ""
        with database.reader(self.db_path) as connection:
            total = connection.execute(
                "SELECT COUNT(*) FROM (SELECT evaluation_id FROM evaluation_traces t "
                f"GROUP BY evaluation_id {having})"
            ).fetchone()[0]
            rows = connection.execute(
                f"{_RUN_SELECT}GROUP BY t.evaluation_id {having}"
                "ORDER BY MAX(t.id) DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return total, [_summary(row) for row in rows]

    def get_run(self, evaluation_id: str) -> tuple[RunSummary, list[TraceRecord]] | None:
        with database.reader(self.db_path) as connection:
            summary = connection.execute(
                f"{_RUN_SELECT}WHERE t.evaluation_id = ? GROUP BY t.evaluation_id", (evaluation_id,)
            ).fetchone()
            if summary is None:
                return None
            rows = connection.execute(
                "SELECT * FROM evaluation_traces WHERE evaluation_id = ? ORDER BY id", (evaluation_id,)
            ).fetchall()
        return _summary(summary), [_trace(row) for row in rows]

    def keep_last_runs(self, keep: int) -> int:
        """Deletes every run except the ``keep`` most recent ones; returns the deleted rows."""
        with database.transaction(self.db_path) as connection:
            cursor = connection.execute(
                "DELETE FROM evaluation_traces WHERE evaluation_id NOT IN ("
                "SELECT evaluation_id FROM evaluation_traces GROUP BY evaluation_id "
                "ORDER BY MAX(id) DESC LIMIT ?)",
                (keep,),
            )
            return cursor.rowcount

    def clear(self) -> int:
        with database.transaction(self.db_path) as connection:
            return connection.execute("DELETE FROM evaluation_traces").rowcount

    def stats(self) -> TraceStats:
        with database.reader(self.db_path) as connection:
            row = connection.execute(
                "SELECT COUNT(DISTINCT evaluation_id) AS runs, COUNT(*) AS traces, "
                "COALESCE(SUM(LENGTH(system_prompt) + LENGTH(user_prompt) + LENGTH(raw_input) "
                "+ LENGTH(raw_output) + LENGTH(COALESCE(parsed_output, ''))), 0) AS size "
                "FROM evaluation_traces"
            ).fetchone()
        return TraceStats(runs=row["runs"], traces=row["traces"], size_bytes=row["size"])


class DiagnosticsSettingsRepository:
    """Single-row store (id = 1) for the trace retention settings."""

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def get(self) -> DiagnosticsSettings:
        with database.reader(self.db_path) as connection:
            row = connection.execute("SELECT data FROM diagnostics_settings WHERE id = 1").fetchone()
        if row is None:
            return DiagnosticsSettings()
        return DiagnosticsSettings.model_validate(json.loads(row["data"]))

    def save(self, settings: DiagnosticsSettings) -> DiagnosticsSettings:
        with database.transaction(self.db_path) as connection:
            connection.execute(
                "INSERT INTO diagnostics_settings (id, data, updated_at) VALUES (1, ?, ?) "
                "ON CONFLICT(id) DO UPDATE SET data = excluded.data, updated_at = excluded.updated_at",
                (settings.model_dump_json(), datetime.now().astimezone().isoformat()),
            )
        return settings
