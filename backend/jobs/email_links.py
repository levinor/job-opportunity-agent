import re
from urllib.parse import urlparse

_URL_PATTERN = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)


def find_matching_body_url(
    title: str | None,
    company: str | None,
    body: str | None,
) -> str | None:
    if not title or not company or not body:
        return None

    normalized_title = _normalize_text(title)
    normalized_company = _normalize_text(company)
    if not normalized_title or not normalized_company:
        return None

    matches: set[str] = set()
    previous_end = 0
    for match in _URL_PATTERN.finditer(body):
        url = match.group().rstrip(".,;:!?)]}")
        context = _normalize_text(body[previous_end:match.start()])
        previous_end = match.end()

        parsed = urlparse(url)
        if (
            _contains_phrase(context, normalized_title)
            and _contains_phrase(context, normalized_company)
            and parsed.scheme.lower() in {"http", "https"}
            and parsed.netloc
        ):
            matches.add(url)

    return next(iter(matches)) if len(matches) == 1 else None


def _normalize_text(value: str) -> str:
    return re.sub(r"\W+", " ", value.casefold()).strip()


def _contains_phrase(text: str, phrase: str) -> bool:
    return f" {phrase} " in f" {text} "
