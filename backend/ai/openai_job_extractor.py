import json
import os
import hashlib
from urllib import response
from jobs.url_cleaner import normalize_url

from dotenv import load_dotenv
from openai import OpenAI

from jobs import debug_trace
from jobs.content_classifier import classify_email_content
from models.job_opportunity import JobOpportunity

load_dotenv()

client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY")
)
    

def test(email):

    response = client.responses.create(
    model="gpt-4o-mini",
    input=f"""
        You are a job extraction system.

        Extract all job opportunities from the following email.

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
    for item in payload["jobs"]:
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
                url= item.get("url"),
                email_content=email_text,
                content_type=content_type,
            )
        )

    return jobs