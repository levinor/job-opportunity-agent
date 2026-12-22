"""Evidence of location restrictions in a job description, in three tiers.

Why it exists: a US company's offer is not "US only" just because it lists 401(k) or
pays in dollars. Only direct statements may restrict where the candidate can live:

1. explicit restrictions ("must reside in the US", "right to work in the UK", "Spain only"):
   high confidence, they can lower the score;
2. implicit hints (US benefits, salary in USD, EEO text): only observations, never a penalty;
3. nothing found: the location eligibility is unknown, and the score stays neutral.

The candidate lives in Spain, so a restriction to Spain / Europe is *eligible* and one to
the US, UK, Canada... is not.
"""
import re
from dataclasses import dataclass

MAX_QUOTE_CHARS = 90
MAX_DISTINCT_HINTS = 3
# The region must start right after the anchor ("reside in the United States"), not 40 words later.
MAX_REGION_OFFSET = 12

# (canonical region or None = use the matched text, pattern, can a candidate living in Spain take it?)
REGIONS: list[tuple[str | None, str, bool]] = [
    ("United States", r"(?-i:US|U\.S\.|USA)|United States(?: of America)?|Estados Unidos|"
                      r"(?<!Latin )(?<!North )(?<!South )America", False),
    ("North America", r"North America", False),
    ("Canada", r"Canada|Canad[aá]", False),
    ("United Kingdom", r"(?-i:UK)|United Kingdom|Reino Unido|Great Britain|Britain|England|Scotland|"
                       r"Wales|Northern Ireland", False),
    ("Latin America", r"LATAM|Latin America|Latinoam[eé]rica|Mexico|M[eé]xico|Brazil|Brasil|Argentina|"
                      r"Colombia|Chile|Peru|Per[uú]", False),
    ("Asia-Pacific", r"APAC|India|Australia|Singapore|Japan|China|Philippines|New Zealand", False),
    ("Spain", r"Spain|Espa[nñ]a", True),
    ("Europe", r"(?-i:EU|EEA)|European Union|Uni[oó]n Europea|Europe|Europa|EMEA", True),
    (None, r"Portugal|Germany|France|Italy|Ireland|Netherlands|Poland|Switzerland|Belgium|Sweden|Denmark|"
           r"Norway|Finland|Austria|Alemania|Francia|Italia|Irlanda|Pa[ií]ses Bajos", False),
]
_COMPILED_REGIONS = [
    (name, re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.IGNORECASE), eligible) for name, pattern, eligible in REGIONS
]
_REGION_ALT = "|".join(rf"(?<!\w)(?:{pattern})(?!\w)" for _, pattern, _ in REGIONS)

_TAIL = r"\s*(?:the\s+|el\s+|la\s+|los\s+)?(?P<tail>[^.;\n]{1,50})"
# (kind, anchor): the region must follow the anchor.
_ANCHORS: list[tuple[str, str]] = [
    ("residency", r"(?:must|need to|required to|have to|should)\s+(?:currently\s+|legally\s+)?"
                  r"(?:reside|live|be\s+(?:located|based|resident|residing|living))\s+(?:in|within)"),
    ("residency", r"(?:solo|s[oó]lo|[uú]nicamente|exclusivamente)\s+(?:para\s+)?"
                  r"(?:residentes|candidatos|personas)\s+(?:\w+\s+)?(?:en|de)"),
    ("residency", r"(?:residir|residencia|vivir)\s+en"),
    ("work_authorization", r"(?:authori[sz]ed|eligible|legally\s+(?:entitled|permitted)|permitted|"
                           r"(?:the\s+)?right|legal\s+right)\s+to\s+work\s+(?:legally\s+)?(?:in|within)"),
    ("work_authorization", r"work\s+(?:authori[sz]ation|permit|eligibility)\s+(?:in|for)"),
    ("work_authorization", r"(?:autorizaci[oó]n|permiso)\s+de\s+trabajo\s+(?:en|para)"),
    ("only", r"(?:open|available|restricted|limited)\s+(?:only\s+)?to\s+(?:candidates|applicants|residents|"
             r"people|professionals|individuals)\s+(?:(?:located|based|residing|living)\s+)?(?:in|within|from|of)"),
    ("only", r"(?:only|exclusively)\s+(?:considering|accepting|hiring|open\s+to)\s+(?:candidates|applicants)?"
             r"\s*(?:(?:located|based|residing|living)\s+)?(?:in|from|within)"),
    ("only", r"(?:available\s+)?only\s+(?:in|within)"),
    ("only", r"remote\s+(?:work\s+|position\s+|role\s+|opportunity\s+)?(?:within|across)"),
    ("only", r"(?:work|working)\s+from\s+anywhere\s+(?:in|within)"),
]
_COMPILED_ANCHORS = [(kind, re.compile(anchor + _TAIL, re.IGNORECASE)) for kind, anchor in _ANCHORS]
# "US only", "UK-based only", "US citizens only", "US Remote Only"
_ONLY_AFTER = re.compile(
    rf"\b(?P<r>{_REGION_ALT})(?:\s*[- ]?\s*(?:citizens?|residents?|nationals?))?\s*[- ]?\s*(?:remote\s+)?"
    r"(?:based\s+)?only\b",
    re.IGNORECASE,
)
# "must be a US citizen", "must be UK-based"
_MUST_BE = re.compile(
    rf"(?:must|need to|should)\s+be\s+(?:an?\s+)?(?P<r>{_REGION_ALT})\s*[- ]?\s*"
    r"(?:citizens?|residents?|nationals?|based)\b",
    re.IGNORECASE,
)
_NEGATION = re.compile(r"\b(?:no|not|without|never|sin|nor)\b|n't", re.IGNORECASE)

_WORDWIDE = re.compile(
    r"\b(?:work\s+from\s+anywhere|anywhere\s+in\s+the\s+world|worldwide|globally\s+remote|remote\s+globally)\b",
    re.IGNORECASE,
)

_TZ_BLOCK = r"(?:overlap|work(?:ing)?|available|availability|aligned|alignment|hours|schedule|core\s+hours)"
_TZ_US = re.compile(
    rf"{_TZ_BLOCK}\b[^.\n;]{{0,60}}?\b(?:(?-i:EST|EDT|PST|PDT|CST|CDT|MST|ET|PT)\b|Eastern|Pacific|"
    r"Central\s+(?:time|standard)|(?:US|U\.S\.|North American|American)\s+(?:time\s*zones?|business\s+hours|hours))",
    re.IGNORECASE,
)
_TZ_EUROPE = re.compile(
    rf"{_TZ_BLOCK}\b[^.\n;]{{0,60}}?\b(?:(?-i:CET|CEST|GMT|BST|WET|EET)\b|European\s+(?:time\s*zones?|hours)|"
    r"EMEA\s+(?:time\s*zones?|hours)|UK\s+(?:time|hours))",
    re.IGNORECASE,
)

_NO_SPONSORSHIP = re.compile(
    r"(?:\b(?:no|not|without|unable to|cannot|can't|does not|do not|will not|won't)\b[^.\n;]{0,25}"
    r"\b(?:visa|immigration)?\s*sponsorship)|(?:sponsorship\s+(?:is\s+)?(?:not\s+(?:available|offered|provided)|"
    r"unavailable))",
    re.IGNORECASE,
)
_SPONSORSHIP_OFFERED = re.compile(
    r"(?:visa|immigration|relocation)\s+(?:sponsorship|support|assistance)\s+(?:is\s+)?"
    r"(?:available|offered|provided|included)|(?:we|will)\s+(?:offer|provide|sponsor)\s+(?:visa|relocation)",
    re.IGNORECASE,
)

_US_BENEFITS = re.compile(
    r"401\s?\(?k\)?|\bHSA\b|\bFSA\b|\bdental\b|vision\s+(?:insurance|coverage)|workers'?\s+compensation|"
    r"\bFMLA\b|paid\s+time\s+off|\bPTO\b|health\s*(?:care)?\s+insurance|medical\s+insurance|"
    r"life\s+insurance|disability\s+insurance|tuition\s+reimbursement",
    re.IGNORECASE,
)
_US_LAW = re.compile(
    r"\bEEO\b|equal\s+opportunity\s+employer|protected\s+veteran|veteran\s+status|E-?Verify|\bI-9\b|"
    r"affirmative\s+action|\bat-will\b",
    re.IGNORECASE,
)
_USD = re.compile(r"\bUSD\b|US\$", re.IGNORECASE)
_DOLLAR = re.compile(r"\$\s?\d")
_GBP = re.compile(r"£\s?\d|\bGBP\b")


@dataclass
class Restriction:
    kind: str  # residency | work_authorization | only | timezone
    regions: list[str]
    eligible: bool  # can a candidate living in Spain take the job?
    quote: str
    source: str = "Description"  # "Description" | "Listing" | "AI evaluation"


@dataclass
class Hints:
    signals: list[str]  # human-readable observations; never a restriction
    region: str | None  # the foreign base they point to ("US", "UK", "Germany"...), if any


def _quote(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= MAX_QUOTE_CHARS else text[: MAX_QUOTE_CHARS - 1] + "…"


def _negated(text: str, start: int) -> bool:
    return bool(_NEGATION.search(text[max(0, start - 25) : start]))


def regions_in(text: str) -> list[tuple[int, str, bool]]:
    """(position, region, eligible) of every known region named in the text, in order."""
    found: dict[str, tuple[int, str, bool]] = {}
    for name, pattern, eligible in _COMPILED_REGIONS:
        for match in pattern.finditer(text):
            region = name or match.group(0).title()
            if region not in found or match.start() < found[region][0]:
                found[region] = (match.start(), region, eligible)
    return sorted(found.values())


def _from_regions(kind: str, found: list[tuple[int, str, bool]], quote: str) -> Restriction | None:
    if not found or found[0][0] > MAX_REGION_OFFSET:
        return None
    # "in Spain or Portugal": one eligible region is enough to apply.
    return Restriction(kind, [region for _, region, _ in found], any(ok for _, _, ok in found), _quote(quote))


def find_restrictions(text: str) -> list[Restriction]:
    """Direct statements about where the candidate must live or be allowed to work."""
    results: list[Restriction] = []
    for kind, pattern in _COMPILED_ANCHORS:
        for match in pattern.finditer(text):
            if _negated(text, match.start()):
                continue
            restriction = _from_regions(kind, regions_in(match.group("tail")), match.group(0))
            if restriction:
                results.append(restriction)
                break
    for pattern, kind in ((_ONLY_AFTER, "only"), (_MUST_BE, "residency")):
        for match in pattern.finditer(text):
            if _negated(text, match.start()):
                continue
            found = regions_in(match.group("r"))
            if found:
                results.append(Restriction(kind, [r for _, r, _ in found], any(ok for _, _, ok in found),
                                           _quote(match.group(0))))
                break
    for pattern, eligible, label in ((_TZ_US, False, "US time zones"), (_TZ_EUROPE, True, "European time zones")):
        match = next((m for m in pattern.finditer(text) if not _negated(text, m.start())), None)
        if match:
            results.append(Restriction("timezone", [label], eligible, _quote(match.group(0))))
    return results


def is_worldwide(text: str) -> str | None:
    """Quote of an explicit "work from anywhere" that is not followed by a region."""
    for match in _WORDWIDE.finditer(text):
        found = regions_in(text[match.end() : match.end() + 25])
        if not _negated(text, match.start()) and not (found and found[0][0] <= MAX_REGION_OFFSET):
            return _quote(match.group(0))
    return None


def sponsorship(text: str) -> str | None:
    """"not offered" | "offered" | None when the description does not say."""
    if match := _NO_SPONSORSHIP.search(text):
        return "not offered" if not _negated(text, match.start()) or "no" in match.group(0).lower() else None
    return "offered" if _SPONSORSHIP_OFFERED.search(text) else None


def _distinct(pattern: re.Pattern, text: str) -> list[str]:
    seen: dict[str, None] = {}
    for match in pattern.finditer(text):
        seen.setdefault(" ".join(match.group(0).split()), None)
        if len(seen) == MAX_DISTINCT_HINTS:
            break
    return list(seen)


def find_hints(text: str, listing_country: str) -> Hints:
    """Indirect signals of where the company is based. They never restrict the candidate."""
    signals: list[str] = []
    us = listing_country == "United States"
    uk = listing_country == "United Kingdom"
    if benefits := _distinct(_US_BENEFITS, text):
        signals.append(f"US-style benefits detected ({', '.join(benefits)})")
        us = True
    if law := _distinct(_US_LAW, text):
        signals.append(f"US employment-law references ({', '.join(law)})")
        us = True
    if _USD.search(text):
        signals.append("Salary listed in USD")
        us = True
    elif _DOLLAR.search(text):
        signals.append("Salary listed in dollars ($)")
        us = True
    if _GBP.search(text):
        signals.append("Salary listed in GBP")
        uk = True
    # Any other listed country is a hint about the company base too, not a candidate restriction.
    foreign = listing_country not in ("Spain", "Europe", "Worldwide", "Other")
    region = "US" if us else "UK" if uk else listing_country if foreign else None
    return Hints(signals, region)
