"""Single entry point: python run.py

1. Starts the FastAPI backend, which also serves the built React frontend
   (unless it is already running).
2. Opens http://127.0.0.1:8000 in the browser right away.
3. Runs the incremental Gmail sync in a background thread; refresh the page
   to see the new jobs.
"""
import argparse
import json
import os
import shutil
import sys
import subprocess
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT)

import uvicorn  # noqa: E402

HOST = "127.0.0.1"
PORT = 8000
BASE_URL = f"http://{HOST}:{PORT}"
APP_URL = BASE_URL
STARTUP_TIMEOUT_SECONDS = 15


def frontend_needs_build() -> bool:
    frontend = ROOT / "frontend"
    build_index = frontend / "dist" / "index.html"
    if not build_index.exists():
        return True

    inputs = [
        frontend / "package.json",
        frontend / "package-lock.json",
        frontend / "tsconfig.json",
        frontend / "vite.config.ts",
        frontend / "index.html",
        *[path for path in (frontend / "src").rglob("*") if path.is_file()],
    ]
    return any(
        path.exists() and path.stat().st_mtime_ns > build_index.stat().st_mtime_ns
        for path in inputs
    )


def prepare_frontend() -> None:
    if not frontend_needs_build():
        print("Frontend is already built.")
        return

    npm = shutil.which("npm")
    if npm is None:
        raise RuntimeError(
            "The frontend needs to be built, but npm was not found. "
            "Install Node.js (which includes npm) and run python run.py again."
        )

    frontend = ROOT / "frontend"
    modules = frontend / "node_modules"
    installed_lock = modules / ".package-lock.json"
    manifests = [frontend / "package.json", frontend / "package-lock.json"]
    dependencies_changed = (
        not modules.exists()
        or not installed_lock.exists()
        or any(
            manifest.exists()
            and manifest.stat().st_mtime_ns > installed_lock.stat().st_mtime_ns
            for manifest in manifests
        )
    )

    if dependencies_changed:
        install_command = "npm ci" if (frontend / "package-lock.json").exists() else "npm install"
        print(f"Installing frontend dependencies with `{install_command}`...")
        subprocess.run(install_command, cwd=frontend, check=True, shell=True)

    print("Building frontend...")
    subprocess.run("npm run build", cwd=frontend, check=True, shell=True)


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
    from app import app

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


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the job opportunity agent.")
    parser.add_argument("--no-sync", action="store_true", help="skip the Gmail sync")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args()

    try:
        prepare_frontend()
    except (RuntimeError, subprocess.CalledProcessError) as error:
        print(f"Startup preparation failed: {error}")
        return 1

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
    if not args.no_browser:
        webbrowser.open(APP_URL)
    print(f"App: {APP_URL}")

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
