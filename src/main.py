"""Job opportunity agent: entry point."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
JOBS_FILE = ROOT / "data" / "jobs.csv"
REPORTS_DIR = ROOT / "reports"


def load_jobs(path=JOBS_FILE):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main():
    jobs = load_jobs()
    REPORTS_DIR.mkdir(exist_ok=True)
    print(f"Loaded {len(jobs)} job opportunities from {JOBS_FILE}")


if __name__ == "__main__":
    main()
