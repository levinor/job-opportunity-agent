import csv
from pathlib import Path

from models.job_opportunity import JobOpportunity

class JobRepository:

    FILE = "data/jobs.csv"

    def save_many(
        self,
        jobs: list[JobOpportunity]
    ):

        file_exists = Path(
            self.FILE
        ).exists()

        with open(
            self.FILE,
            "a",
            newline="",
            encoding="utf-8"
        ) as file:

            writer = csv.writer(file)

            if not file_exists:

                writer.writerow(
                    [
                        "job_id",
                        "source",
                        "title",
                        "company",
                        "location",
                        "salary",
                        "score",
                        "url"
                    ]
                )

            existing_jobs_ids = set()
            if file_exists:
                with open(
                    self.FILE,
                    "r",
                    encoding="utf-8"
                ) as file:
                    reader = csv.DictReader(file)
                    for row in reader:
                        existing_jobs_ids.add(row["job_id"])

            for job in jobs:

                if job.job_id in existing_jobs_ids:
                    continue

                writer.writerow(
                    [
                        job.job_id,
                        job.source,
                        job.title,
                        job.company,
                        job.location,
                        job.salary,
                        job.score,
                        job.url
                    ]
                )