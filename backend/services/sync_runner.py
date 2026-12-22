"""Starts the Gmail sync in a background thread (at startup and from the "Sync now" button).

Why it exists: both entry points must share one guard, so two syncs never run at once, and
one status object, so the dashboard reports either of them the same way.
"""
import sys
import threading
from pathlib import Path

from services.sync_status import sync_status

ROOT = Path(__file__).resolve().parents[2]


def _work(repair_links: bool = False) -> None:
    try:
        # sync.py lives in the project root, outside the backend package path.
        if str(ROOT) not in sys.path:
            sys.path.append(str(ROOT))
        from sync import describe, describe_link_repair, repair_missing_urls, run_sync

        if repair_links:
            result = repair_missing_urls(print, sync_status.step)
            text = describe_link_repair(result)
        else:
            text = describe(run_sync(print, sync_status.step))
        sync_status.finish(text)
        print(text)
    except Exception as error:
        text = f"Sync failed ({type(error).__name__}: {error}); stored jobs are unaffected."
        sync_status.fail(text)
        print(text)


def start_sync() -> threading.Thread | None:
    """Launches a sync unless one is running; returns its thread, or None when it was refused."""
    if not sync_status.try_start():
        return None
    thread = threading.Thread(target=_work, name="gmail-sync", daemon=True)
    thread.start()
    return thread


def start_link_repair() -> threading.Thread | None:
    """Starts an explicit repair pass for stored jobs without a URL."""
    if not sync_status.try_start():
        return None
    thread = threading.Thread(
        target=_work,
        kwargs={"repair_links": True},
        name="gmail-link-repair",
        daemon=True,
    )
    thread.start()
    return thread
