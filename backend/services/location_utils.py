"""Best-effort work-mode and country detection from the free-text location.

Locations come from email newsletters in several languages ("España",
"Reino Unido", "Dallas, TX", "Remote from the U.S."), so this is a small alias
table rather than a geocoder. Unknown places map to "Other".
"""
import re

REMOTE = "remote"
HYBRID = "hybrid"
ONSITE = "onsite"

_REMOTE_RE = re.compile(
    r"remote|remoto|teletrabajo|anywhere|work from home|home office", re.IGNORECASE
)
_HYBRID_RE = re.compile(r"hybrid|h[ií]brido", re.IGNORECASE)

_COUNTRY_ALIASES: tuple[tuple[str, str], ...] = (
    ("Spain", r"spain|españa|espana|madrid|barcelona|girona|murcia|valencia|sevilla|tres cantos|bilbao"),
    ("United Kingdom", r"united kingdom|reino unido|\buk\b|londres|london|england|scotland"),
    ("United States", r"united states|estados unidos|\busa\b|\bu\.s\.|\bus\b|nueva york|new york"),
    ("Canada", r"canad[aá]"),
    ("Ireland", r"ireland|irlanda|dublin"),
    ("Germany", r"germany|alemania|berlin"),
    ("Portugal", r"portugal|lisbon|lisboa"),
    ("France", r"france|francia|paris"),
    ("Netherlands", r"netherlands|pa[ií]ses bajos|amsterdam"),
    ("Europe", r"europe|europa|emea"),
    ("Worldwide", r"anywhere|worldwide|global"),
)
_COMPILED = tuple((name, re.compile(pattern, re.IGNORECASE)) for name, pattern in _COUNTRY_ALIASES)
_US_STATE_RE = re.compile(r",\s*[A-Z]{2}$")


def work_mode(location: str | None, title: str | None = None) -> str:
    text = f"{title or ''} {location or ''}"
    if _HYBRID_RE.search(text):
        return HYBRID
    if _REMOTE_RE.search(text):
        return REMOTE
    return ONSITE


def country_of(location: str | None) -> str:
    text = (location or "").strip()
    if not text:
        return "Other"
    earliest: tuple[int, str] | None = None
    for name, pattern in _COMPILED:
        match = pattern.search(text)
        if match and (earliest is None or match.start() < earliest[0]):
            earliest = (match.start(), name)
    if earliest:
        return earliest[1]
    if _US_STATE_RE.search(text):
        return "United States"
    return "Other"
