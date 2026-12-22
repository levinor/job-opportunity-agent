import threading
from dataclasses import asdict, dataclass


@dataclass
class SyncState:
    # idle: no sync in this process; running; finished; failed
    state: str = "idle"
    done: int = 0
    total: int = 0
    new_jobs: int = 0
    message: str = ""


class SyncStatus:
    """In-memory status of the background sync, read by the dashboard.

    Lives in the process that runs run.py (API and sync thread share it).
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._state = SyncState()

    def start(self) -> None:
        with self._lock:
            self._state = SyncState(state="running", message="Reading Gmail...")

    def try_start(self) -> bool:
        """Atomically claims the sync; False when one is already running."""
        with self._lock:
            if self._state.state == "running":
                return False
            self._state = SyncState(state="running", message="Reading Gmail...")
            return True

    def step(self, done: int, total: int, new_jobs: int) -> None:
        with self._lock:
            self._state.done = done
            self._state.total = total
            self._state.new_jobs = new_jobs
            self._state.message = f"Processing emails {done}/{total}"

    def finish(self, message: str) -> None:
        with self._lock:
            self._state.state = "finished"
            self._state.message = message

    def fail(self, message: str) -> None:
        with self._lock:
            self._state.state = "failed"
            self._state.message = message

    def snapshot(self) -> dict:
        with self._lock:
            return asdict(self._state)


sync_status = SyncStatus()
