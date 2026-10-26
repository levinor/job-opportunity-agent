from datetime import datetime
from pathlib import Path

# TEMPORARY debug helpers: one timestamped folder per run, never cleaned up.
DEBUG_DIR = Path("debug")

_run_dir: Path | None = None


def start_run() -> Path:
    global _run_dir
    _run_dir = DEBUG_DIR / datetime.now().strftime("%Y%m%d_%H%M%S")
    return _run_dir


def trace(stage: str, **fields: object) -> None:
    details = "\n".join(f"{key}={value}" for key, value in fields.items())
    print(f"[{stage}]\n{details}", flush=True)


def write(job_id: object, kind: str, text: str | None) -> None:
    run_dir = _run_dir or start_run()
    safe_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(job_id))
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / f"{safe_id}_{kind}.txt").write_text(text or "", encoding="utf-8")
    except OSError:
        pass
