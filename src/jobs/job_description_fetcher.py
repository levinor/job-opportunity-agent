import re

import requests
from bs4 import BeautifulSoup

from services.page_utils import safe_http_url

REQUEST_TIMEOUT_SECONDS = 20
MAX_CHARS = 15000
# Login walls and error pages return very little text; not a job description.
MIN_CHARS = 200

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "en,es;q=0.8",
}

IRRELEVANT_TAGS = [
    "script", "style", "noscript", "svg", "iframe", "nav", "header",
    "footer", "aside", "form", "button", "template",
]


class JobDescriptionFetcher:

    def fetch(self, url: str) -> str | None:
        """Download the page and return its visible text, or None on failure."""
        safe_url = safe_http_url(url)
        if safe_url is None:
            return None

        try:
            response = requests.get(safe_url, headers=HEADERS, timeout=REQUEST_TIMEOUT_SECONDS)
            response.raise_for_status()
        except requests.RequestException:
            return None

        return self.extract_text(response.text)

    @staticmethod
    def extract_text(html_content: str) -> str | None:
        soup = BeautifulSoup(html_content, "html.parser")
        for tag in soup(IRRELEVANT_TAGS):
            tag.decompose()

        text = soup.get_text("\n")
        lines = (re.sub(r"[ \t\xa0]+", " ", line).strip() for line in text.splitlines())
        text = "\n".join(line for line in lines if line)

        if len(text) < MIN_CHARS:
            return None
        return text[:MAX_CHARS]
