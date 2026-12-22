"""Opt-in debugging aid (JOB_AGENT_DEBUG=1): console traces plus one folder of dumps per run.

Off by default because the dumps hold email bodies and prompts in plain text.
"""
import os
from datetime import datetime
from pathlib import Path

DEBUG_DIR = Path("debug")

_run_dir: Path | None = None


def enabled() -> bool:
    return os.getenv("JOB_AGENT_DEBUG") == "1"


def start_run() -> Path:
    global _run_dir
    _run_dir = DEBUG_DIR / datetime.now().strftime("%Y%m%d_%H%M%S")
    return _run_dir


def trace(stage: str, **fields: object) -> None:
    if not enabled():
        return
    details = "\n".join(f"{key}={value}" for key, value in fields.items())
    print(f"[{stage}]\n{details}", flush=True)


def write(job_id: object, kind: str, text: str | None) -> None:
    if not enabled():
        return
    run_dir = _run_dir or start_run()
    safe_id = "".join(c if c.isalnum() or c in "-_" else "_" for c in str(job_id))
    try:
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / f"{safe_id}_{kind}.txt").write_text(text or "", encoding="utf-8")
    except OSError:
        pass
