import csv
import os
import tempfile
from datetime import datetime
from pathlib import Path

from jobs.url_cleaner import normalize_url
from models.job_opportunity import JobOpportunity


class JobRepository:

    FILE = "data/jobs.csv"

    FIELDS = [
        "job_id",
        "source",
        "title",
        "company",
        "location",
        "salary",
        "score",
        "url",
        "extraction_source",
        "first_seen",
        "last_seen",
        "deep_analyzed",
        "deep_score",
        "deep_summary",
    ]

    def exists(self, job_id: str) -> bool:
        return self.get_by_job_id(job_id) is not None

    def get_by_job_id(self, job_id: str) -> JobOpportunity | None:
        for job in self._read_jobs():
            if job.job_id == job_id:
                return job
        return None

    def get_all_jobs(self) -> list[JobOpportunity]:
        return self._read_jobs()

    def upsert(self, job: JobOpportunity) -> JobOpportunity:
        jobs = self._read_jobs()
        jobs_by_id = {existing.job_id: existing for existing in jobs}
        stored_job = self._upsert_job(
            job,
            jobs,
            jobs_by_id,
            datetime.now().astimezone(),
        )
        self._write_jobs(jobs)
        return stored_job

    def save_many(self, jobs: list[JobOpportunity]) -> None:
        records = self._read_jobs()
        records_by_id = {job.job_id: job for job in records}
        now = datetime.now().astimezone()

        for job in jobs:
            self._upsert_job(job, records, records_by_id, now)

        self._write_jobs(records)

    def get_top_jobs(
        self,
        limit: int = 25,
        min_score: int = 80,
    ) -> list[JobOpportunity]:
        jobs = [
            job
            for job in self._read_jobs()
            if job.score is not None and job.score >= min_score
        ]
        jobs.sort(
            key=lambda job: job.score if job.score is not None else -1,
            reverse=True,
        )
        return jobs[:max(0, limit)]

    def get_jobs_pending_analysis(
        self,
        limit: int = 25,
    ) -> list[JobOpportunity]:
        jobs = [
            job
            for job in self._read_jobs()
            if job.score is not None
            and job.score >= 80
            and not job.deep_analyzed
        ]
        jobs.sort(
            key=lambda job: job.score if job.score is not None else -1,
            reverse=True,
        )
        return jobs[:max(0, limit)]

    def mark_analyzed(
        self,
        job_id: str,
        deep_score: int | None,
        deep_summary: str | None,
    ) -> None:
        jobs = self._read_jobs()
        for job in jobs:
            if job.job_id == job_id:
                job.deep_analyzed = True
                job.deep_score = deep_score
                job.deep_summary = deep_summary
                self._write_jobs(jobs)
                return

        raise KeyError(f"Job '{job_id}' was not found.")

    def _read_jobs(self) -> list[JobOpportunity]:
        path = Path(self.FILE)
        if not path.exists():
            return []

        with path.open(newline="", encoding="utf-8") as file:
            return [
                self._job_from_row(row)
                for row in csv.DictReader(file)
            ]

    def _write_jobs(self, jobs: list[JobOpportunity]) -> None:
        path = Path(self.FILE)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp_path: str | None = None

        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                newline="",
                encoding="utf-8",
                dir=path.parent,
                delete=False,
            ) as file:
                temp_path = file.name
                writer = csv.DictWriter(file, fieldnames=self.FIELDS)
                writer.writeheader()
                writer.writerows(self._row_from_job(job) for job in jobs)

            if temp_path is None:
                raise RuntimeError("Failed to create a temporary CSV file.")
            os.replace(temp_path, path)
        finally:
            if temp_path is not None and os.path.exists(temp_path):
                os.unlink(temp_path)

    @staticmethod
    def _job_from_row(row: dict[str, str | None]) -> JobOpportunity:
        first_seen = row.get("first_seen") or None
        last_seen = row.get("last_seen") or None
        deep_analyzed = row.get("deep_analyzed") or ""

        return JobOpportunity(
            job_id=row["job_id"] or "",
            source=row.get("source") or "",
            title=row.get("title") or "",
            company=row.get("company") or None,
            location=row.get("location") or None,
            salary=row.get("salary") or None,
            score=JobRepository._parse_optional_int(row.get("score")),
            url=row.get("url") or None,
            extraction_source=row.get("extraction_source") or "llm",
            first_seen=datetime.fromisoformat(first_seen) if first_seen else None,
            last_seen=datetime.fromisoformat(last_seen) if last_seen else None,
            deep_analyzed=JobRepository._parse_bool(deep_analyzed),
            deep_score=JobRepository._parse_optional_int(row.get("deep_score")),
            deep_summary=row.get("deep_summary") or None,
        )

    @staticmethod
    def _parse_optional_int(value: str | None) -> int | None:
        if value is None or value == "":
            return None
        return int(value)

    @staticmethod
    def _parse_bool(value: str) -> bool:
        normalized = value.lower()
        if normalized in ("", "false"):
            return False
        if normalized == "true":
            return True
        raise ValueError(f"Invalid boolean value in jobs.csv: {value!r}")

    @staticmethod
    def _upsert_job(
        job: JobOpportunity,
        records: list[JobOpportunity],
        records_by_id: dict[object, JobOpportunity],
        now: datetime,
    ) -> JobOpportunity:
        stored_job = records_by_id.get(job.job_id)
        if stored_job is None and job.url:
            # The LLM can vary fields like location between runs and change
            # the hash, so the cleaned URL acts as a second identity.
            url_key = normalize_url(job.url)
            stored_job = next(
                (
                    record
                    for record in records
                    if record.url and normalize_url(record.url) == url_key
                ),
                None,
            )
        if stored_job is None:
            job.first_seen = now
            job.last_seen = now
            job.deep_analyzed = False
            job.deep_score = None
            job.deep_summary = None
            records.append(job)
            records_by_id[job.job_id] = job
            return job

        stored_job.last_seen = now
        if stored_job.score != job.score:
            stored_job.score = job.score
        return stored_job

    @staticmethod
    def _row_from_job(job: JobOpportunity) -> dict[str, str | int | None]:
        return {
            "job_id": str(job.job_id),
            "source": job.source,
            "title": job.title,
            "company": job.company,
            "location": job.location,
            "salary": job.salary,
            "score": job.score,
            "url": job.url,
            "extraction_source": job.extraction_source,
            "first_seen": job.first_seen.isoformat() if job.first_seen else None,
            "last_seen": job.last_seen.isoformat() if job.last_seen else None,
            "deep_analyzed": job.deep_analyzed,
            "deep_score": job.deep_score,
            "deep_summary": job.deep_summary,
        }
