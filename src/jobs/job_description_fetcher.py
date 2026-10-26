import re
from dataclasses import dataclass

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


# (reason, lowercase markers); the first rule with any marker present wins.
INVALID_PAGE_RULES = [
    ("linkedin_login", (
        "sign in with a passkey", "linkedin login", "join linkedin",
        "agree & join linkedin", "sign in to linkedin",
    )),
    ("login_required", (
        "login required", "please log in to continue", "sign in to view",
        "sign in to continue", "join now", "sign in",
    )),
    ("access_denied", ("access denied", "403 forbidden", "request blocked")),
    ("cookie_policy", ("cookie policy", "accept all cookies", "cookie consent")),
]

# Markers this generic only count when the page has little real content.
WEAK_MARKERS = {"sign in", "join now", "cookie policy"}
LONG_PAGE_CHARS = 3000


@dataclass
class FetchResult:

    text: str | None
    success: bool
    reason: str | None = None


class JobDescriptionFetcher:

    def fetch(self, url: str) -> FetchResult:
        """Download the page; never raises. success=False carries a reason."""
        safe_url = safe_http_url(url)
        if safe_url is None:
            return FetchResult(None, False, "invalid_url")

        try:
            response = requests.get(safe_url, headers=HEADERS, timeout=REQUEST_TIMEOUT_SECONDS)
        except requests.RequestException:
            return FetchResult(None, False, "request_failed")
        if response.status_code in (401, 403):
            return FetchResult(None, False, "access_denied")
        if not response.ok:
            return FetchResult(None, False, f"http_{response.status_code}")

        text = self.extract_text(response.text)
        if text is None:
            return FetchResult(None, False, "too_little_content")
        reason = self.detect_invalid_page(text)
        if reason:
            return FetchResult(None, False, reason)
        return FetchResult(text, True)

    @staticmethod
    def detect_invalid_page(text: str) -> str | None:
        lowered = text.lower()
        is_long = len(text) >= LONG_PAGE_CHARS
        for reason, markers in INVALID_PAGE_RULES:
            for marker in markers:
                if marker in lowered and not (is_long and marker in WEAK_MARKERS):
                    return reason
        return None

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
