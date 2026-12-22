import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from jobs import debug_trace
from jobs.url_cleaner import normalize_url
from models.job_opportunity import ContentType, JobOpportunity, JobStatus
from repositories import database

_COLUMNS = (
    "job_id, source, title, company, location, salary, score, url, "
    "extraction_source, first_seen, last_seen, status, email_content, content_type"
)

# Highest score first; unscored jobs last; ties keep insertion order.
_BEST_FIRST = "ORDER BY COALESCE(score, -1) DESC, rowid"


class JobRepository:

    def __init__(self, db_path: str = database.DEFAULT_DB_FILE) -> None:
        self.db_path = db_path

    def exists(self, job_id: str) -> bool:
        return self.get_by_job_id(job_id) is not None

    def get_by_job_id(self, job_id: str) -> JobOpportunity | None:
        with database.reader(self.db_path) as connection:
            row = connection.execute(
                f"SELECT {_COLUMNS} FROM jobs WHERE job_id = ?",
                (str(job_id),),
            ).fetchone()
        return self._job_from_row(row) if row else None

    def get_all_jobs(self) -> list[JobOpportunity]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM jobs ORDER BY rowid"
            ).fetchall()
        return [self._job_from_row(row) for row in rows]

    def get_jobs_missing_url(self) -> list[JobOpportunity]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM jobs "
                "WHERE url IS NULL OR TRIM(url) = '' ORDER BY rowid"
            ).fetchall()
        return [self._job_from_row(row) for row in rows]

    def update_url_if_missing(self, job_id: str, url: str) -> bool:
        if not url.strip():
            return False
        with database.transaction(self.db_path) as connection:
            cursor = connection.execute(
                "UPDATE jobs SET url = ? WHERE job_id = ? "
                "AND (url IS NULL OR TRIM(url) = '')",
                (url.strip(), str(job_id)),
            )
        return cursor.rowcount == 1

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Hold the write lock across a read-decide-write sequence."""
        with database.transaction(self.db_path):
            yield

    def upsert(self, job: JobOpportunity) -> JobOpportunity:
        with database.transaction(self.db_path) as connection:
            return self._upsert_job(
                connection,
                job,
                self._url_index(connection),
                datetime.now().astimezone(),
            )

    def save_many(self, jobs: list[JobOpportunity]) -> None:
        with database.transaction(self.db_path) as connection:
            url_index = self._url_index(connection)
            now = datetime.now().astimezone()
            for job in jobs:
                self._upsert_job(connection, job, url_index, now)

    def get_top_jobs(
        self,
        limit: int = 25,
        min_score: int = 80,
    ) -> list[JobOpportunity]:
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM jobs "
                f"WHERE score IS NOT NULL AND score >= ? {_BEST_FIRST} LIMIT ?",
                (min_score, max(0, limit)),
            ).fetchall()
        return [self._job_from_row(row) for row in rows]

    def get_by_status(
        self,
        status: JobStatus,
        limit: int | None = None,
    ) -> list[JobOpportunity]:
        # SQLite treats a negative LIMIT as "no limit".
        sql_limit = -1 if limit is None else max(0, limit)
        with database.reader(self.db_path) as connection:
            rows = connection.execute(
                f"SELECT {_COLUMNS} FROM jobs WHERE status = ? {_BEST_FIRST} LIMIT ?",
                (JobStatus(status).value, sql_limit),
            ).fetchall()
        return [self._job_from_row(row) for row in rows]

    def get_selected_jobs(self, limit: int | None = None) -> list[JobOpportunity]:
        jobs = self.get_by_status(JobStatus.SELECTED, limit)
        for job in jobs:
            debug_trace.trace(
                "SQLITE LOAD",
                job_id=job.job_id,
                content_length=len(job.email_content or ""),
            )
        return jobs

    def get_analyzed_jobs(self, limit: int | None = None) -> list[JobOpportunity]:
        return self.get_by_status(JobStatus.ANALYZED, limit)

    def update_status(self, job_id: str, status: JobStatus) -> None:
        self.update_statuses({job_id: status})

    def update_statuses(self, changes: dict[str, JobStatus]) -> None:
        with database.transaction(self.db_path) as connection:
            missing = [
                job_id
                for job_id in changes
                if connection.execute(
                    "SELECT 1 FROM jobs WHERE job_id = ?", (str(job_id),)
                ).fetchone()
                is None
            ]
            if missing:
                raise KeyError(f"Jobs not found: {', '.join(map(str, missing))}")

            connection.executemany(
                "UPDATE jobs SET status = ? WHERE job_id = ?",
                [
                    (JobStatus(status).value, str(job_id))
                    for job_id, status in changes.items()
                ],
            )

    @staticmethod
    def _url_index(connection: sqlite3.Connection) -> dict[str, str]:
        # The LLM can vary fields like location between runs and change the
        # hash, so the cleaned URL acts as a second identity.
        index: dict[str, str] = {}
        rows = connection.execute(
            "SELECT job_id, url FROM jobs WHERE url IS NOT NULL AND url != '' "
            "ORDER BY rowid"
        )
        for row in rows:
            index.setdefault(normalize_url(row["url"]), row["job_id"])
        return index

    @classmethod
    def _upsert_job(
        cls,
        connection: sqlite3.Connection,
        job: JobOpportunity,
        url_index: dict[str, str],
        now: datetime,
    ) -> JobOpportunity:
        job_id = str(job.job_id)
        stored_id = None
        if connection.execute(
            "SELECT 1 FROM jobs WHERE job_id = ?", (job_id,)
        ).fetchone():
            stored_id = job_id
        elif job.url:
            stored_id = url_index.get(normalize_url(job.url))

        if stored_id is None:
            job.first_seen = now
            job.last_seen = now
            job.status = JobStatus.DISCOVERED
            connection.execute(
                f"INSERT INTO jobs ({_COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    job_id,
                    job.source or "",
                    job.title or "",
                    job.company,
                    job.location,
                    job.salary,
                    job.score,
                    job.url,
                    job.extraction_source,
                    now.isoformat(),
                    now.isoformat(),
                    job.status.value,
                    job.email_content,
                    job.content_type.value if job.content_type else None,
                ),
            )
            if job.url:
                url_index.setdefault(normalize_url(job.url), job_id)
            cls._trace_save(connection, job_id)
            return job

        # Preserve user-managed fields while filling previously missing data.
        connection.execute(
            "UPDATE jobs SET last_seen = ?, score = ?, "
            "url = CASE WHEN url IS NULL OR TRIM(url) = '' THEN ? ELSE url END, "
            "email_content = COALESCE(NULLIF(email_content, ''), ?), "
            "content_type = COALESCE(content_type, ?) WHERE job_id = ?",
            (
                now.isoformat(),
                job.score,
                job.url,
                job.email_content,
                job.content_type.value if job.content_type else None,
                stored_id,
            ),
        )
        cls._trace_save(connection, stored_id)
        row = connection.execute(
            f"SELECT {_COLUMNS} FROM jobs WHERE job_id = ?", (stored_id,)
        ).fetchone()
        return cls._job_from_row(row)

    @staticmethod
    def _trace_save(connection: sqlite3.Connection, job_id: str) -> None:
        # Reads the value back so the log shows what SQLite really holds.
        stored = connection.execute(
            "SELECT length(email_content) FROM jobs WHERE job_id = ?", (job_id,)
        ).fetchone()[0]
        debug_trace.trace("SQLITE SAVE", job_id=job_id, content_length=stored or 0)

    @staticmethod
    def _job_from_row(row: sqlite3.Row) -> JobOpportunity:
        first_seen = row["first_seen"]
        last_seen = row["last_seen"]
        return JobOpportunity(
            job_id=row["job_id"],
            source=row["source"],
            title=row["title"],
            company=row["company"],
            location=row["location"],
            salary=row["salary"],
            score=row["score"],
            url=row["url"],
            extraction_source=row["extraction_source"],
            first_seen=datetime.fromisoformat(first_seen) if first_seen else None,
            last_seen=datetime.fromisoformat(last_seen) if last_seen else None,
            status=JobStatus(row["status"]),
            email_content=row["email_content"],
            content_type=ContentType(row["content_type"]) if row["content_type"] else None,
        )
