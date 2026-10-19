"""Import legacy data/jobs.csv and data/analysis.csv into SQLite.

The import also runs automatically the first time the database is opened;
this script just runs it on demand and reports the result. Imported CSV files
are renamed to <name>.csv.migrated and never read again.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
os.chdir(ROOT)

from reporting import database  # noqa: E402
from reporting.analysis_repository import AnalysisRepository  # noqa: E402
from reporting.job_repository import JobRepository  # noqa: E402


def main() -> int:
    data_dir = Path(database.DEFAULT_DB_FILE).parent
    legacy = [
        path.name
        for path in (data_dir / "jobs.csv", data_dir / "analysis.csv")
        if path.exists()
    ]
    database.initialize()

    if legacy:
        print(f"Imported {', '.join(legacy)} (renamed to *.migrated).")
    else:
        print("No legacy CSV files found; nothing to import.")
    print(
        f"Database {database.DEFAULT_DB_FILE}: "
        f"{len(JobRepository().get_all_jobs())} jobs, "
        f"{len(AnalysisRepository().get_all())} analyses."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
