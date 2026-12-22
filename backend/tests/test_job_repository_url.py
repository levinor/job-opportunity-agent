import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from models.job_opportunity import JobOpportunity  # noqa: E402
from repositories import database  # noqa: E402
from repositories.job_repository import JobRepository  # noqa: E402


class JobRepositoryUrlTests(unittest.TestCase):
    def test_existing_job_gains_a_url_without_replacing_existing_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = os.path.join(directory, "jobs.db")
            database.initialize(db_path)
            repository = JobRepository(db_path)
            original = JobOpportunity(
                job_id="same-job",
                source="jobs@example.com",
                title="Engineer",
                company="Example",
                url="  ",
            )
            repository.save_many([original])

            repaired = JobOpportunity(
                job_id="same-job",
                source="jobs@example.com",
                title="Engineer",
                company="Example",
                url="https://jobs.example/123",
            )
            repository.save_many([repaired])
            self.assertEqual(
                repository.get_by_job_id("same-job").url,
                "https://jobs.example/123",
            )

            later_link = JobOpportunity(
                job_id="same-job",
                source="jobs@example.com",
                title="Engineer",
                company="Example",
                url="https://jobs.example/456",
            )
            repository.save_many([later_link])
            self.assertEqual(
                repository.get_by_job_id("same-job").url,
                "https://jobs.example/123",
            )

    def test_explicit_repair_only_updates_blank_urls(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = os.path.join(directory, "jobs.db")
            database.initialize(db_path)
            repository = JobRepository(db_path)
            repository.save_many(
                [
                    JobOpportunity(
                        job_id="job",
                        source="jobs@example.com",
                        title="Engineer",
                        url="https://jobs.example/123",
                    )
                ]
            )

            self.assertFalse(
                repository.update_url_if_missing("job", "https://jobs.example/456")
            )
            self.assertEqual(
                repository.get_by_job_id("job").url,
                "https://jobs.example/123",
            )


if __name__ == "__main__":
    unittest.main()
