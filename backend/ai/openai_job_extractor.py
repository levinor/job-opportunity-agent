"""Extracts job opportunities from one email with the LLM, then verifies its links."""
import hashlib
import json
import os
from functools import lru_cache
from urllib.parse import urlparse

from dotenv import load_dotenv
from openai import OpenAI

from jobs import debug_trace
from jobs.content_classifier import classify_email_content
from jobs.email_links import find_matching_body_url
from models.email_model import Email
from models.job_opportunity import JobOpportunity

load_dotenv()


@lru_cache(maxsize=1)
def _client() -> OpenAI:
    # Built on first use: the app must start (and the tests run) without an API key.
    return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


def extract_jobs(email: Email) -> list[JobOpportunity]:
    html_links = "\n".join(
        f"- {label or '[no text]'} -> {url}"
        for label, url in email.html_links
    )

    response = _client().responses.create(
    model="gpt-4o-mini",
    input=f"""
        You are a job extraction system.

        Extract all job opportunities from the following email.
        Match each job to its own link using the link text and surrounding email
        content. If an HTML link below belongs to a job, return its exact URL,
        including any query string. Do not invent or alter URLs. Return an empty
        string when no matching job link is present.

        Return ONLY valid JSON.

        Schema:

        {{
        "jobs": [
            {{
            "title": "",
            "company": "",
            "location": "",
            "salary": "",
            "url": ""
            }}
        ]
        }}

        Email:

        {email.body[:10000]}

        HTML links (link text -> exact URL):
        {html_links}
        """
        )
    content = response.output_text

    content = content.replace(
        "```json",
        ""
    )

    content = content.replace(
        "```",
        ""
    )

    content = content.strip()
    
    payload = json.loads(
        content
    )
    jobs = []
    email_text = (email.body or "")[:10000].strip() or None
    content_type = classify_email_content(email_text, len(payload["jobs"]))
    evidence_urls = {url for _, url in email.html_links}
    for item in payload["jobs"]:
        raw_url = item.get("url")
        candidate_url = raw_url.strip() if isinstance(raw_url, str) else ""
        body_url = find_matching_body_url(
            item.get("title"),
            item.get("company"),
            email.body[:10000],
        )
        if body_url:
            candidate_url = body_url
        parsed_url = urlparse(candidate_url)
        if candidate_url and (
            parsed_url.scheme.lower() not in {"http", "https"}
            or not parsed_url.netloc
            or (
                candidate_url not in evidence_urls
                and candidate_url not in email.body
            )
        ):
            candidate_url = ""
        debug_trace.trace(
            "EMAIL EXTRACTION",
            message_id=email.message_id,
            title=item.get("title"),
            content_length=len(email_text or ""),
            content_type=content_type.value,
        )
        jobs.append(
            JobOpportunity(
                job_id=hashlib.sha256(
                    (
                        f"{item.get('title','')}"
                        f"{item.get('company','')}"
                        f"{item.get('location','')}"
                    ).lower().strip().encode()
                ).hexdigest(),
                source=email.sender,
                title=item.get("title"),
                company=item.get("company"),
                location=item.get("location"),
                salary=item.get("salary"),
                url=candidate_url or None,
                email_content=email_text,
                content_type=content_type,
            )
        )

    return jobs
