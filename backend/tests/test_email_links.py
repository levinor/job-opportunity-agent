import base64
import json
import os
import sys
import unittest
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from ai import openai_job_extractor  # noqa: E402
from gmail.gmail_client import GmailClient  # noqa: E402
from models.email_model import Email  # noqa: E402


class EmailLinkTests(unittest.TestCase):
    def setUp(self):
        self.client = mock.Mock()
        patch = mock.patch.object(openai_job_extractor, "_client", return_value=self.client)
        patch.start()
        self.addCleanup(patch.stop)

    def test_get_email_keeps_html_links_when_plain_text_part_exists(self):
        encode = lambda value: base64.urlsafe_b64encode(value.encode()).decode()
        message = {
            "payload": {
                "headers": [
                    {"name": "From", "value": "jobs@example.com"},
                    {"name": "Subject", "value": "New role"},
                ],
                "mimeType": "multipart/alternative",
                "parts": [
                    {
                        "mimeType": "text/plain",
                        "body": {"data": encode("Engineer at Example")},
                    },
                    {
                        "mimeType": "text/html",
                        "body": {
                            "data": encode(
                                '<a href="https://jobs.example/123">Engineer</a>'
                            )
                        },
                    },
                ],
            }
        }
        client = GmailClient.__new__(GmailClient)
        client.service = mock.Mock()
        client.service.users.return_value.messages.return_value.get.return_value.execute.return_value = message

        email = client.get_email("message")

        self.assertEqual(email.body, "Engineer at Example")
        self.assertEqual(
            email.html_links,
            [("Engineer", "https://jobs.example/123")],
        )

    def test_extract_html_links_preserves_anchor_text_and_exact_url(self):
        links = GmailClient._extract_html_links(
            '<a href="https://jobs.example/123?source=email">Apply now</a>'
            '<a href="https://jobs.example/123?source=email">duplicate</a>'
            '<a href="mailto:jobs@example.com">Email</a>'
        )

        self.assertEqual(
            links,
            [
                ("Apply now", "https://jobs.example/123?source=email"),
                ("duplicate", "https://jobs.example/123?source=email"),
            ],
        )

    def test_extract_html_links_retains_job_text_after_image_with_same_url(self):
        url = "https://jobs.example/123"
        links = GmailClient._extract_html_links(
            f'<a href="{url}"><img src="logo.png"></a>'
            f'<a href="{url}">Ozone Motors Principal AI Engineer</a>'
            f'<a href="{url}">Ozone Motors Principal AI Engineer</a>'
        )
        self.assertEqual(links, [("", url), ("Ozone Motors Principal AI Engineer", url)])

    def test_extractor_supplies_html_links_and_keeps_model_url(self):
        url = "https://jobs.example/123?source=email"
        response = SimpleNamespace(
            output_text=json.dumps(
                {
                    "jobs": [
                        {
                            "title": "Engineer",
                            "company": "Example",
                            "location": "Remote",
                            "salary": "",
                            "url": url,
                        }
                    ]
                }
            )
        )
        email = Email(
            message_id="message",
            sender="jobs@example.com",
            subject="New role",
            body="Engineer at Example",
            html_links=[("Engineer", url)],
        )

        with mock.patch.object(
            self.client.responses,
            "create",
            return_value=response,
        ) as create:
            jobs = openai_job_extractor.extract_jobs(email)

        self.assertEqual(jobs[0].url, url)
        prompt = create.call_args.kwargs["input"]
        self.assertIn("Engineer -> " + url, prompt)
        self.assertIn("Do not invent or alter URLs", prompt)

    def test_extractor_discards_a_url_not_present_in_email(self):
        response = SimpleNamespace(
            output_text=json.dumps(
                {
                    "jobs": [
                        {
                            "title": "Engineer",
                            "company": "Example",
                            "location": "Remote",
                            "salary": "",
                            "url": "https://made-up.example/job",
                        }
                    ]
                }
            )
        )
        email = Email(
            message_id="message",
            sender="jobs@example.com",
            subject="New role",
            body="Engineer at Example",
        )

        with mock.patch.object(
            self.client.responses,
            "create",
            return_value=response,
        ):
            jobs = openai_job_extractor.extract_jobs(email)

        self.assertIsNone(jobs[0].url)

    def test_extractor_matches_plain_text_job_urls_to_their_offers(self):
        jobs_payload = [
            {
                "title": "Principal Software Engineer",
                "company": "Northrop Grumman UK",
                "location": "UK",
                "salary": "",
                "url": "",
            },
            {
                "title": "Principal Software Engineer",
                "company": "Breakthrough Talent",
                "location": "UK",
                "salary": "",
                "url": "",
            },
            {
                "title": "Principal Engineer / Solutions Architect",
                "company": "OpenSource",
                "location": "UK",
                "salary": "",
                "url": "",
            },
        ]
        email = Email(
            message_id="message",
            sender="jobs@example.com",
            subject="New roles",
            body=(
                "Principal Software Engineer\nNorthrop Grumman UK\n"
                "Ver anuncio de empleo: https://jobs.example/4487170836?tracking=first\n"
                "Principal Software Engineer\nBreakthrough Talent\n"
                "Ver anuncio de empleo: https://jobs.example/4487934506?tracking=second\n"
                "Principal Engineer / Solutions Architect\nOpenSource\n"
                "Ver anuncio de empleo: https://jobs.example/4488852259?tracking=third"
            ),
        )

        with mock.patch.object(
            self.client.responses,
            "create",
            return_value=SimpleNamespace(output_text=json.dumps({"jobs": jobs_payload})),
        ):
            jobs = openai_job_extractor.extract_jobs(email)

        self.assertEqual(
            [job.url for job in jobs],
            [
                "https://jobs.example/4487170836?tracking=first",
                "https://jobs.example/4487934506?tracking=second",
                "https://jobs.example/4488852259?tracking=third",
            ],
        )


if __name__ == "__main__":
    unittest.main()
