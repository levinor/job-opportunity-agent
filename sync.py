"""Sync entry point (future scheduled use): Gmail -> extract -> score -> persist.

It never starts a review or an analysis.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)

from gmail.gmail_client import GmailClient  # noqa: E402
from jobs.job_scorer import JobScorer  # noqa: E402
from reporting.job_repository import JobRepository  # noqa: E402
from services.job_sync_service import JobSyncService  # noqa: E402


def run_sync() -> int:
    with open("src/config/config.json", encoding="utf-8") as f:
        config = json.load(f)

    service = JobSyncService(GmailClient(), JobRepository(), JobScorer())
    return service.sync(
        config["gmail"]["job_label"],
        config["gmail"]["max_results"],
    )


def main() -> None:
    processed = run_sync()
    print(f"Sync finished: {processed} jobs processed.")


if __name__ == "__main__":
    main()
