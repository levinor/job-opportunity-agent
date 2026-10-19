"""Analysis entry point (placeholder for the next iteration).

Future flow: SELECTED -> QUEUED_FOR_ANALYSIS -> ANALYZING -> ANALYZED using
OpenAIJobAnalyzer. No OpenAI call is made yet.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)

from reporting.job_repository import JobRepository  # noqa: E402
from services.job_selection_service import JobSelectionService  # noqa: E402


def main() -> int:
    pending = JobSelectionService(JobRepository()).select_for_deep_analysis()
    print(f"{len(pending)} selected job(s) waiting for deep analysis.")
    print("AI analysis is not implemented yet; nothing was changed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
