"""Sync entry point (future scheduled use): Gmail -> extract -> score -> persist.

It never starts a review or an analysis.
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT)

from gmail.gmail_client import GmailClient  # noqa: E402
from jobs.job_scorer import JobScorer  # noqa: E402
from repositories.job_repository import JobRepository  # noqa: E402
from services.job_sync_service import JobSyncService, LinkRepairResult, SyncResult  # noqa: E402


def run_sync(on_progress=None, on_step=None) -> SyncResult:
    with open("backend/config/config.json", encoding="utf-8") as f:
        config = json.load(f)

    service = JobSyncService(GmailClient(), JobRepository(), JobScorer())
    # max_results is the cap of NEW emails per run; older ones wait for the next.
    return service.sync(
        config["gmail"]["job_label"],
        config["gmail"]["max_results"],
        on_progress,
        on_step=on_step,
    )


def repair_missing_urls(on_progress=None, on_step=None) -> LinkRepairResult:
    with open("backend/config/config.json", encoding="utf-8") as f:
        config = json.load(f)

    service = JobSyncService(GmailClient(), JobRepository(), JobScorer())
    return service.repair_missing_urls(
        config["gmail"]["job_label"],
        on_progress,
        on_step,
    )


def describe(result: SyncResult) -> str:
    text = (
        f"Sync finished: {result.new_emails} new email(s), {result.jobs} job(s) "
        f"extracted, {result.skipped} already processed"
    )
    if result.failed:
        text += f", {len(result.failed)} failed (retried next run)"
    if result.pending:
        text += f", {result.pending} new email(s) left for the next run"
    if result.mark_read_error:
        text += (
            ". Emails could not be marked as read; regenerate the Gmail token "
            f"with python backend/auth/getToken.py ({result.mark_read_error})"
        )
    return text + "."


def describe_link_repair(result: LinkRepairResult) -> str:
    text = (
        f"Link repair finished: {result.restored} URL(s) restored "
        f"for {result.missing_jobs} job(s) missing a URL"
    )
    if result.searched_messages:
        text += f", {result.searched_messages} email(s) checked"
    if result.failed:
        failures = "; ".join(
            f"{item}: {reason}" for item, reason in result.failed[:3]
        )
        remaining = len(result.failed) - 3
        if remaining > 0:
            failures += f"; and {remaining} more"
        text += f", {len(result.failed)} lookup(s) failed ({failures})"
    return text + "."


def main() -> None:
    print(describe(run_sync(print)))


if __name__ == "__main__":
    main()
