import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from repositories.csv_migration import import_legacy_csv

DEFAULT_DB_FILE = "data/job_opportunities.db"

BUSY_TIMEOUT_SECONDS = 30

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    job_id            TEXT PRIMARY KEY,
    source            TEXT NOT NULL DEFAULT '',
    title             TEXT NOT NULL DEFAULT '',
    company           TEXT,
    location          TEXT,
    salary            TEXT,
    score             INTEGER,
    url               TEXT,
    extraction_source TEXT NOT NULL DEFAULT 'llm',
    first_seen        TEXT,
    last_seen         TEXT,
    status            TEXT NOT NULL DEFAULT 'DISCOVERED',
    email_content     TEXT,
    content_type      TEXT
);

CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status);

CREATE TABLE IF NOT EXISTS analysis (
    job_id           TEXT PRIMARY KEY,
    analysis_date    TEXT NOT NULL,
    deep_score       INTEGER,
    summary          TEXT,
    pros             TEXT NOT NULL DEFAULT '[]',
    cons             TEXT NOT NULL DEFAULT '[]',
    technologies     TEXT NOT NULL DEFAULT '[]',
    responsibilities TEXT NOT NULL DEFAULT '[]',
    analysis_version TEXT NOT NULL DEFAULT '1'
);

CREATE TABLE IF NOT EXISTS job_feedback (
    job_id     TEXT PRIMARY KEY,
    feedback   TEXT NOT NULL CHECK (feedback IN ('INTERESTING', 'NOT_INTERESTING')),
    reasons    TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    ai_score_when_rated INTEGER
);

CREATE TABLE IF NOT EXISTS pipeline_stage (
    job_id     TEXT PRIMARY KEY,
    stage      TEXT NOT NULL,
    entered_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS pipeline_history (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id     TEXT NOT NULL,
    from_stage TEXT,
    to_stage   TEXT NOT NULL,
    changed_at TEXT NOT NULL,
    note       TEXT
);

CREATE INDEX IF NOT EXISTS idx_pipeline_history_job ON pipeline_history(job_id);

CREATE TABLE IF NOT EXISTS job_evaluation (
    job_id         TEXT PRIMARY KEY,
    description    TEXT NOT NULL,
    match_score    INTEGER NOT NULL,
    recommendation TEXT NOT NULL DEFAULT '',
    strengths      TEXT NOT NULL DEFAULT '[]',
    concerns       TEXT NOT NULL DEFAULT '[]',
    red_flags      TEXT NOT NULL DEFAULT '[]',
    summary        TEXT NOT NULL DEFAULT '',
    key_questions  TEXT NOT NULL DEFAULT '[]',
    verdict        TEXT NOT NULL DEFAULT '',
    dimension_scores     TEXT NOT NULL DEFAULT '{}',
    job_analysis         TEXT NOT NULL DEFAULT '{}',
    candidate_profile    TEXT NOT NULL DEFAULT '{}',
    evaluation_reasoning TEXT NOT NULL DEFAULT '{}',
    evaluation_id  TEXT NOT NULL DEFAULT '',
    model          TEXT NOT NULL DEFAULT '',
    evaluated_at   TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS structured_candidate_profile (
    id          INTEGER PRIMARY KEY CHECK (id = 1),
    source_hash TEXT NOT NULL,
    data        TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

-- One row per LLM call. ``evaluation_id`` groups the calls (stages) of one evaluation run.
CREATE TABLE IF NOT EXISTS evaluation_traces (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    evaluation_id TEXT NOT NULL,
    job_id        TEXT,
    stage         TEXT NOT NULL DEFAULT '',
    timestamp     TEXT NOT NULL,
    provider      TEXT NOT NULL DEFAULT '',
    model         TEXT NOT NULL DEFAULT '',
    system_prompt TEXT NOT NULL DEFAULT '',
    user_prompt   TEXT NOT NULL DEFAULT '',
    raw_input     TEXT NOT NULL DEFAULT '',
    raw_output    TEXT NOT NULL DEFAULT '',
    parsed_output TEXT,
    input_tokens  INTEGER,
    output_tokens INTEGER,
    duration_ms   INTEGER NOT NULL DEFAULT 0,
    success       INTEGER NOT NULL DEFAULT 1,
    error_message TEXT
);

CREATE INDEX IF NOT EXISTS idx_evaluation_traces_eval ON evaluation_traces(evaluation_id);

CREATE TABLE IF NOT EXISTS diagnostics_settings (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    data       TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

-- "Was this evaluation helpful?" answers, kept even if the evaluation or its traces are deleted.
CREATE TABLE IF NOT EXISTS evaluation_feedback (
    evaluation_id TEXT PRIMARY KEY,
    job_id        TEXT NOT NULL,
    helpful       INTEGER NOT NULL,
    comment       TEXT NOT NULL DEFAULT '',
    match_score   INTEGER,
    model         TEXT NOT NULL DEFAULT '',
    created_at    TEXT NOT NULL,
    updated_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS learning_profile (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    data       TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS candidate_profile (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    data       TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_settings (
    id         INTEGER PRIMARY KEY CHECK (id = 1),
    data       TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS processed_emails (
    message_id   TEXT PRIMARY KEY,
    processed_at TEXT NOT NULL
);
"""

_local = threading.local()
_initialized: set[str] = set()
_init_lock = threading.Lock()


def _key(path: str) -> str:
    return str(Path(path).resolve())


def _active() -> dict[str, sqlite3.Connection]:
    return _local.__dict__.setdefault("active", {})


def _open(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    # Autocommit mode: transactions are controlled explicitly below.
    connection = sqlite3.connect(
        path,
        timeout=BUSY_TIMEOUT_SECONDS,
        isolation_level=None,
    )
    connection.row_factory = sqlite3.Row
    return connection


def _backfill_content_type(connection: sqlite3.Connection) -> None:
    """Classify stored emails; jobs sharing one email_content came from the same email."""
    from jobs.content_classifier import classify_email_content

    rows = connection.execute(
        "SELECT email_content, COUNT(*) AS job_count FROM jobs "
        "WHERE content_type IS NULL AND email_content IS NOT NULL AND email_content != '' "
        "GROUP BY email_content"
    ).fetchall()
    for row in rows:
        content_type = classify_email_content(row["email_content"], row["job_count"])
        connection.execute(
            "UPDATE jobs SET content_type = ? WHERE content_type IS NULL AND email_content = ?",
            (content_type.value, row["email_content"]),
        )


def _convert_rejected_to_discarded(connection: sqlite3.Connection) -> None:
    """One-off: before the DISCARDED stage existed, REJECTED meant "I dismissed it".

    Guarded by user_version because REJECTED now means "the company said no" and
    must not be converted again.
    """
    if connection.execute("PRAGMA user_version").fetchone()[0] >= 1:
        return
    connection.execute("BEGIN IMMEDIATE")
    try:
        connection.execute("UPDATE pipeline_stage SET stage = 'DISCARDED' WHERE stage = 'REJECTED'")
        connection.execute(
            "UPDATE pipeline_history SET from_stage = 'DISCARDED' WHERE from_stage = 'REJECTED'"
        )
        connection.execute(
            "UPDATE pipeline_history SET to_stage = 'DISCARDED' WHERE to_stage = 'REJECTED'"
        )
        connection.execute("PRAGMA user_version = 1")
        connection.execute("COMMIT")
    except Exception:
        connection.execute("ROLLBACK")
        raise


def initialize(path: str = DEFAULT_DB_FILE) -> None:
    """Create the schema and import legacy CSV files once per process."""
    key = _key(path)
    if key in _initialized and Path(path).exists():
        return

    with _init_lock:
        if key in _initialized and Path(path).exists():
            return

        connection = _open(path)
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.executescript(SCHEMA)
            columns = {row["name"] for row in connection.execute("PRAGMA table_info(jobs)")}
            if "email_content" not in columns:
                connection.execute("ALTER TABLE jobs ADD COLUMN email_content TEXT")
            if "content_type" not in columns:
                connection.execute("ALTER TABLE jobs ADD COLUMN content_type TEXT")
            feedback_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(job_feedback)")
            }
            if "reasons" not in feedback_columns:
                connection.execute(
                    "ALTER TABLE job_feedback ADD COLUMN reasons TEXT NOT NULL DEFAULT '[]'"
                )
            if "ai_score_when_rated" not in feedback_columns:
                connection.execute(
                    "ALTER TABLE job_feedback ADD COLUMN ai_score_when_rated INTEGER"
                )
            evaluation_columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(job_evaluation)")
            }
            if "key_questions" not in evaluation_columns:
                connection.execute(
                    "ALTER TABLE job_evaluation ADD COLUMN key_questions TEXT NOT NULL DEFAULT '[]'"
                )
            if "verdict" not in evaluation_columns:
                connection.execute(
                    "ALTER TABLE job_evaluation ADD COLUMN verdict TEXT NOT NULL DEFAULT ''"
                )
            for column in (
                "dimension_scores", "job_analysis", "candidate_profile", "evaluation_reasoning"
            ):
                if column not in evaluation_columns:
                    connection.execute(
                        f"ALTER TABLE job_evaluation ADD COLUMN {column} TEXT NOT NULL DEFAULT '{{}}'"
                    )
            if "evaluation_id" not in evaluation_columns:
                connection.execute(
                    "ALTER TABLE job_evaluation ADD COLUMN evaluation_id TEXT NOT NULL DEFAULT ''"
                )
            _backfill_content_type(connection)
            _convert_rejected_to_discarded(connection)
            import_legacy_csv(connection, Path(path).parent)
        finally:
            connection.close()
        _initialized.add(key)


@contextmanager
def transaction(path: str = DEFAULT_DB_FILE) -> Iterator[sqlite3.Connection]:
    """Write transaction (reentrant within a thread).

    BEGIN IMMEDIATE takes the write lock up front, so a read-decide-write
    sequence cannot interleave with another process (API vs. sync).
    """
    active = _active()
    key = _key(path)
    if key in active:
        yield active[key]
        return

    initialize(path)
    connection = _open(path)
    try:
        connection.execute("BEGIN IMMEDIATE")
        active[key] = connection
        try:
            yield connection
            connection.execute("COMMIT")
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            del active[key]
    finally:
        connection.close()


@contextmanager
def reader(path: str = DEFAULT_DB_FILE) -> Iterator[sqlite3.Connection]:
    """Read connection; reuses the open transaction of the current thread."""
    active = _active()
    key = _key(path)
    if key in active:
        yield active[key]
        return

    initialize(path)
    connection = _open(path)
    try:
        yield connection
    finally:
        connection.close()
