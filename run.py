"""Single entry point: python run.py

1. Starts the FastAPI backend (unless it is already running).
2. Regenerates the pages under reports/ and opens
   http://127.0.0.1:8000/review in the browser right away.
3. Runs the incremental Gmail sync in a background thread; refresh the page
   to see the new jobs.
"""
import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)

import uvicorn  # noqa: E402

HOST = "127.0.0.1"
PORT = 8000
BASE_URL = f"http://{HOST}:{PORT}"
REVIEW_URL = f"{BASE_URL}/review"
STARTUP_TIMEOUT_SECONDS = 15


def probe_server() -> str:
    """Return 'ours', 'foreign' or 'down' for whatever listens on the port."""
    try:
        with urllib.request.urlopen(f"{BASE_URL}/health", timeout=2) as response:
            payload = json.load(response)
        return "ours" if payload.get("app") == "job-opportunity-agent" else "foreign"
    except urllib.error.URLError as error:
        # Connection refused/timed out: nothing listens. An HTTP error means
        # some other server answered.
        return "foreign" if isinstance(error, urllib.error.HTTPError) else "down"
    except (ValueError, OSError):
        return "foreign"


def start_server() -> tuple[uvicorn.Server, threading.Thread]:
    from api.main import app

    server = uvicorn.Server(
        uvicorn.Config(app, host=HOST, port=PORT, log_level="warning")
    )
    thread = threading.Thread(target=server.run, name="uvicorn", daemon=True)
    thread.start()

    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while not server.started:
        if not thread.is_alive() or time.monotonic() > deadline:
            raise RuntimeError(f"The API did not start on {BASE_URL}.")
        time.sleep(0.1)
    return server, thread


def sync_in_background() -> threading.Thread:
    # Runs while the dashboard is already open. A failed sync (credentials,
    # network) is only reported: the stored jobs stay reviewable, and every
    # email is committed on its own, so stopping midway loses nothing.
    def work() -> None:
        from services.sync_status import sync_status

        sync_status.start()
        try:
            from sync import describe, run_sync

            text = describe(run_sync(print, sync_status.step))
            sync_status.finish(text)
            print(text)
            print("Refresh the page to see new jobs.")
        except Exception as error:
            text = f"Sync failed ({type(error).__name__}: {error}); stored jobs are unaffected."
            sync_status.fail(text)
            print(text)

    thread = threading.Thread(target=work, name="gmail-sync", daemon=True)
    thread.start()
    return thread


def regenerate_pages() -> None:
    from api.dependencies import get_analysis_page_service, get_review_page_service

    print(f"Page written: {get_review_page_service().generate_review_page()}")
    print(f"Page written: {get_analysis_page_service().generate_analysis_page()}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the job opportunity agent.")
    parser.add_argument("--no-sync", action="store_true", help="skip the Gmail sync")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args()

    state = probe_server()
    if state == "foreign":
        print(f"Port {PORT} is used by another application; cannot start the API.")
        return 1

    server = thread = None
    if state == "down":
        server, thread = start_server()
        print(f"API started on {BASE_URL}")
    else:
        print(f"API already running on {BASE_URL}")

    if not args.no_sync:
        print("Gmail sync running in the background...")
    regenerate_pages()
    if not args.no_browser:
        webbrowser.open(REVIEW_URL)
    print(f"Review page: {REVIEW_URL}")

    sync_thread = None if args.no_sync else sync_in_background()

    if server is None or thread is None:
        # The API belongs to another process; just wait for our own sync.
        if sync_thread is not None:
            sync_thread.join()
        return 0

    print("Press Ctrl+C to stop the API.")
    try:
        while thread.is_alive():
            thread.join(timeout=0.5)
    except KeyboardInterrupt:
        pass
    finally:
        server.should_exit = True
        thread.join(timeout=5)
    return 0


if __name__ == "__main__":
    sys.exit(main())
