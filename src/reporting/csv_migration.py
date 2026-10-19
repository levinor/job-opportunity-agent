import csv
import sqlite3
from pathlib import Path

JOBS_CSV = "jobs.csv"
ANALYSIS_CSV = "analysis.csv"
MIGRATED_SUFFIX = ".migrated"


def import_legacy_csv(connection: sqlite3.Connection, data_dir: Path) -> dict[str, int]:
    """Import jobs.csv / analysis.csv into SQLite, if they exist.

    Rows already present in the database are kept (INSERT OR IGNORE), so the
    import is safe to repeat. After a successful import the CSV files are
    renamed to <name>.csv.migrated: SQLite is the only source of truth and a
    CSV is never read again.
    """
    jobs_path = data_dir / JOBS_CSV
    analysis_path = data_dir / ANALYSIS_CSV
    imported = {"jobs": 0, "analysis": 0}
    if not jobs_path.exists() and not analysis_path.exists():
        return imported

    connection.execute("BEGIN IMMEDIATE")
    try:
        if jobs_path.exists():
            imported["jobs"] = _import_jobs(connection, jobs_path)
        if analysis_path.exists():
            imported["analysis"] = _import_analysis(connection, analysis_path)
        connection.execute("COMMIT")
    except BaseException:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise

    for path in (jobs_path, analysis_path):
        _mark_migrated(path)
    return imported


def _mark_migrated(path: Path) -> None:
    try:
        path.replace(path.with_name(path.name + MIGRATED_SUFFIX))
    except FileNotFoundError:
        # Another process finished the same import first.
        pass


def _import_jobs(connection: sqlite3.Connection, path: Path) -> int:
    count = 0
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if not row.get("job_id"):
                continue
            status = row.get("status") or (
                # Rows written before the status column existed.
                "ANALYZED"
                if (row.get("deep_analyzed") or "").lower() == "true"
                else "DISCOVERED"
            )
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO jobs (
                    job_id, source, title, company, location, salary, score,
                    url, extraction_source, first_seen, last_seen, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["job_id"],
                    row.get("source") or "",
                    row.get("title") or "",
                    row.get("company") or None,
                    row.get("location") or None,
                    row.get("salary") or None,
                    int(row["score"]) if row.get("score") else None,
                    row.get("url") or None,
                    row.get("extraction_source") or "llm",
                    row.get("first_seen") or None,
                    row.get("last_seen") or None,
                    status,
                ),
            )
            count += cursor.rowcount
    return count


def _import_analysis(connection: sqlite3.Connection, path: Path) -> int:
    count = 0
    with path.open(newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            if not row.get("job_id") or not row.get("analysis_date"):
                continue
            cursor = connection.execute(
                """
                INSERT OR IGNORE INTO analysis (
                    job_id, analysis_date, deep_score, summary, pros, cons,
                    technologies, responsibilities, analysis_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["job_id"],
                    row["analysis_date"],
                    int(row["deep_score"]) if row.get("deep_score") else None,
                    row.get("summary") or None,
                    row.get("pros") or "[]",
                    row.get("cons") or "[]",
                    row.get("technologies") or "[]",
                    row.get("responsibilities") or "[]",
                    row.get("analysis_version") or "1",
                ),
            )
            count += cursor.rowcount
    return count
