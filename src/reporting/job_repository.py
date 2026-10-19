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
                        "source",
                        "title",
                        "company",
                        "location",
                        "salary",
                        "url",
                        "score"
                    ]
                )

            for job in jobs:

                writer.writerow(
                    [
                        job.source,
                        job.title,
                        job.company,
                        job.location,
                        job.salary,
                        job.url,
                        job.score
                    ]
                )