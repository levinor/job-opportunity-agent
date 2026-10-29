"""TEMPORARY testing utility: reopen jobs so /review lists them for feedback.

Only changes jobs.status (REVIEWED_OUT / ANALYZED / REJECTED / APPLIED ->
DISCOVERED). Scores, feedback, analyses and processed_emails are untouched,
so Gmail is not reprocessed.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT)

from repositories import database  # noqa: E402

REOPEN = ("REVIEWED_OUT", "ANALYZED", "REJECTED", "APPLIED")


def main() -> None:
    placeholders = ",".join("?" for _ in REOPEN)
    with database.transaction() as connection:
        cursor = connection.execute(
            f"UPDATE jobs SET status = 'DISCOVERED' WHERE status IN ({placeholders})",
            REOPEN,
        )
        print(f"Reopened {cursor.rowcount} job(s) as DISCOVERED.")
        for row in connection.execute(
            "SELECT status, COUNT(*) AS n FROM jobs GROUP BY status ORDER BY status"
        ):
            print(f"  {row['status']}: {row['n']}")


if __name__ == "__main__":
    main()
