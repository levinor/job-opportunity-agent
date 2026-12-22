import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from models.email_model import Email  # noqa: E402
from models.job_opportunity import JobOpportunity  # noqa: E402
from services import job_sync_service  # noqa: E402


class FakeGmail:
    def __init__(self, email):
        self.email = email
        self.queries = []
        self.requested_messages = []

    def search_message_ids(self, label, query):
        self.queries.append((label, query))
        return ["message-1"]

    def get_email(self, message_id):
        self.requested_messages.append(message_id)
        return self.email


class FakeRepository:
    def __init__(self, jobs):
        self.jobs = jobs
        self.updated = []

    def get_jobs_missing_url(self):
        return self.jobs

    def update_url_if_missing(self, job_id, url):
        self.updated.append((job_id, url))
        return True


class LinkRepairTests(unittest.TestCase):
    def setUp(self):
        self.target = JobOpportunity(
            job_id="target-id",
            source="jobs@example.com",
            title="Principal Software Engineer/ Architect- AI",
            company="Avalara",
        )
        self.email = Email(
            message_id="message-1",
            sender="jobs@example.com",
            subject="A job for you",
            body="Principal Software Engineer/ Architect- AI at Avalara",
            html_links=[
                (
                    "Principal Software Engineer/ Architect- AI",
                    "https://jobs.example/avalara/123",
                )
            ],
        )
        self.gmail = FakeGmail(self.email)
        self.repository = FakeRepository([self.target])
        self.service = job_sync_service.JobSyncService(
            self.gmail,
            self.repository,
            scorer=mock.Mock(),
            processed_emails=mock.Mock(),
        )

    def test_repair_restores_url_only_for_matching_company_and_title(self):
        extracted = JobOpportunity(
            job_id="new-id",
            source="jobs@example.com",
            title="Principal Software Engineer/ Architect- AI",
            company="Avalara",
            url="https://jobs.example/avalara/123",
        )

        with mock.patch.object(
            job_sync_service, "extract_jobs", return_value=[extracted]
        ):
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(self.repository.updated, [("target-id", extracted.url)])
        self.assertEqual(result.restored, 1)
        self.assertEqual(result.searched_messages, 1)
        self.assertEqual(self.gmail.requested_messages, ["message-1"])
        self.assertEqual(self.gmail.queries[0][0], "JobSearch")
        self.assertIn('"Avalara"', self.gmail.queries[0][1])

    def test_repair_does_not_assign_a_different_job_url(self):
        extracted = JobOpportunity(
            job_id="other-id",
            source="jobs@example.com",
            title="Staff Engineer",
            company="Avalara",
            url="https://jobs.example/other",
        )

        with mock.patch.object(
            job_sync_service, "extract_jobs", return_value=[extracted]
        ):
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(self.repository.updated, [])
        self.assertEqual(result.restored, 0)

    def test_repairs_glassdoor_job_from_matching_anchor_without_ai(self):
        self.target.title = "Principal AI Engineer"
        self.target.company = "Ozone Motors"
        url = "https://www.glassdoor.es/partner/jobListing.htm?job=123&source=email"
        self.email.html_links = [
            ("Ozone Motors 5.0 ★ Principal AI Engineer Remote Solicitud rápida", url),
            ("Other Company Principal AI Engineer Remote", "https://jobs.example/other"),
        ]
        with mock.patch.object(job_sync_service, "extract_jobs") as extract:
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(self.repository.updated, [("target-id", url)])
        self.assertEqual(result.restored, 1)
        extract.assert_not_called()

    def test_repairs_from_plain_text_job_url_without_ai(self):
        self.email.body = (
            "Principal Software Engineer/ Architect- AI\n"
            "Avalara\nVer anuncio de empleo: "
            "https://jobs.example/avalara/123?source=email"
        )
        self.email.html_links = []

        with mock.patch.object(job_sync_service, "extract_jobs") as extract:
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(
            self.repository.updated,
            [("target-id", "https://jobs.example/avalara/123?source=email")],
        )
        self.assertEqual(result.restored, 1)
        extract.assert_not_called()

    def test_ambiguous_matching_anchors_do_not_assign_arbitrary_url(self):
        self.email.html_links = [
            ("Avalara Principal Software Engineer/ Architect- AI", "https://jobs.example/1"),
            ("Avalara Principal Software Engineer/ Architect- AI", "https://jobs.example/2"),
        ]
        with mock.patch.object(job_sync_service, "extract_jobs") as extract:
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(self.repository.updated, [])
        self.assertEqual(result.restored, 0)
        extract.assert_not_called()

    def test_matching_requires_complete_title_and_company(self):
        self.target.title = "Engineer"
        self.target.company = "Example"
        self.email.html_links = [
            ("Engineering at Example", "https://jobs.example/1"),
            ("Engineer at ExampleCorp", "https://jobs.example/2"),
        ]
        with mock.patch.object(job_sync_service, "extract_jobs", return_value=[]):
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(self.repository.updated, [])
        self.assertEqual(result.restored, 0)

    def test_one_anchor_matching_multiple_distinct_jobs_is_ambiguous(self):
        self.target.title = "Engineer"
        self.target.company = "Example"
        other = JobOpportunity(
            job_id="other-id", source="jobs@example.com",
            title="Senior Engineer", company="Example",
        )
        self.repository.jobs.append(other)
        self.email.html_links = [
            ("Senior Engineer at Example", "https://jobs.example/1"),
        ]
        with mock.patch.object(job_sync_service, "extract_jobs") as extract:
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(self.repository.updated, [])
        self.assertEqual(result.restored, 0)
        extract.assert_not_called()

    def test_does_not_reprocess_other_messages_after_repair(self):
        self.target.title = "Principal AI Engineer"
        self.target.company = "Ozone Motors"
        self.email.html_links = [
            ("Ozone Motors Principal AI Engineer", "https://jobs.example/1"),
        ]
        self.gmail.search_message_ids = mock.Mock(return_value=["message-1", "message-2"])
        with mock.patch.object(job_sync_service, "extract_jobs") as extract:
            result = self.service.repair_missing_urls("JobSearch")

        self.assertEqual(result.restored, 1)
        self.assertEqual(result.searched_messages, 1)
        self.assertEqual(self.gmail.requested_messages, ["message-1"])
        extract.assert_not_called()


if __name__ == "__main__":
    unittest.main()
