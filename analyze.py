"""Deep analysis of SELECTED jobs.

SELECTED -> ANALYZING -> ANALYZED (back to SELECTED if a job fails).
Synchronous and sequential: it can take several minutes.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "backend"))
os.chdir(ROOT)

from services.job_analysis_runner import AnalysisRunResult, build_runner  # noqa: E402


def run_analysis() -> AnalysisRunResult:
    return build_runner().run()


def main() -> int:
    result = run_analysis()
    print(f"Analyzed: {result.analyzed}")
    print(f"Skipped (listing email only, no OpenAI): {result.skipped_listing}")
    for title, reason in result.failed:
        print(f"Failed (back to SELECTED): {title} - {reason}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
