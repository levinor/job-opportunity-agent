"""Location feasibility: how realistic is an offer for a candidate living in Valencia?

Why it exists: professional fit alone ranks "Principal Engineer, 3 days/week in
London" at the top. This module turns the listed location plus the description
(when a real one exists) into a 0-100 viability score that the final score
combines with the professional fit (see ``score_blend``).

Description text only counts when it belongs to this one job (a pasted
description or a JOB_DESCRIPTION email); newsletters mix many jobs.
"""
import re
from dataclasses import dataclass, field

from models.location_assessment import LocationAssessment
from services.location_evidence import (
    Hints,
    Restriction,
    find_hints,
    find_restrictions,
    is_worldwide,
    regions_in,
    sponsorship,
)
from services.location_utils import HYBRID, ONSITE, REMOTE, country_of, explicit_work_mode

# Scores per situation, from the candidate's preferences.
REMOTE_SCORE = 100
REMOTE_TRAVEL_SCORE = 90
# Only an explicit statement ("must reside in the US") may lower a remote job this much.
RESTRICTED_SCORE = 15
TIMEZONE_US_SCORE = 50
NEUTRAL_SCORE = 50
UNKNOWN_ELIGIBILITY = "Location eligibility cannot be determined from the job description."
NO_RESTRICTION = "No explicit location restriction found"
HYBRID_HOME_SCORE = 90
HYBRID_MADRID_BARCELONA_SCORE = 60
HYBRID_SPAIN_OTHER_SCORE = 40
HYBRID_ABROAD_SCORE = 25
ONSITE_HOME_SCORE = 85
ONSITE_SPAIN_SCORE = 12
ONSITE_ABROAD_SCORE = 3

# UNKNOWN_WORK_MODE: neutral score by region, never an assumed onsite job.
UNKNOWN_WORK_MODE = "unknown_work_mode"
UNKNOWN_NO_LOCATION_SCORE = 50
UNKNOWN_HOME_SCORE = 75
UNKNOWN_MADRID_BARCELONA_SCORE = 55
UNKNOWN_SPAIN_SCORE = 45
UNKNOWN_EUROPE_SCORE = 60
UNKNOWN_ABROAD_SCORE = 25

# Four or more office days a week is a presential job in practice.
ONSITE_DAYS = 4
MAX_DESCRIPTION_CHARS = 20_000
MAX_QUOTE_CHARS = 90

COUNTRY_ONLY = re.compile(
    r"(spain|españa|espana|united kingdom|reino unido|uk|europe|europa|emea|germany|alemania|"
    r"france|francia|portugal|ireland|irlanda|netherlands|pa[ií]ses bajos|united states|"
    r"estados unidos|usa|us|canada|canad[aá])",
    re.IGNORECASE,
)

_HOME_RE = re.compile(
    r"val[eè]ncia|alicante|alacant|castell[oó]n|elche|elx|comunitat valenciana|comunidad valenciana",
    re.IGNORECASE,
)
_MADRID_RE = re.compile(r"madrid|alcobendas|pozuelo|las rozas|tres cantos", re.IGNORECASE)
_BARCELONA_RE = re.compile(r"barcelona|sant cugat|l'hospitalet|catalu[nñ]a|catalonia", re.IGNORECASE)
_MODE_WORDS_RE = re.compile(
    r"remote|remoto|teletrabajo|hybrid|h[ií]brido|on-?\s?site|presencial|in[- ]office", re.IGNORECASE
)

_WORD_NUMBERS = {"one": 1, "un": 1, "uno": 1, "two": 2, "dos": 2, "three": 3, "tres": 3,
                 "four": 4, "cuatro": 4, "five": 5, "cinco": 5}
_NUM = r"(?P<n>\d(?:\s*(?:-|–|to|a)\s*\d)?|one|two|three|four|five|uno|un|dos|tres|cuatro|cinco)"
_DAYS = r"(?:days?|d[ií]as?)"
_WEEK = r"(?:(?:per|a|each|every|/)\s*(?:week|wk)|a la semana|por semana|semanales?|weekly)"
_OFFICE = r"(?:office|on-?\s?site|in[- ]person|oficina|presencial\w*)"
# The filler holds no digit ("2 days remote, 3 days in office" counts 3) and no remote word
# ("3 days remote per week, office in London" is not 3 office days).
_FILLER = r"(?:(?!remote|home|wfh|remoto|casa)[^.\n;\d]){0,45}?"
_DAYS_THEN_OFFICE = re.compile(rf"\b{_NUM}\s*{_DAYS}\s*(?:{_WEEK})?{_FILLER}\b{_OFFICE}", re.IGNORECASE)
_OFFICE_THEN_DAYS = re.compile(rf"\b{_OFFICE}{_FILLER}\b{_NUM}\s*{_DAYS}\s*{_WEEK}", re.IGNORECASE)
_ATTENDANCE = re.compile(
    r"office attendance\b[^.\n]{0,20}(?:required|mandatory)"
    r"|(?:must|required to|need to|expected to|have to) (?:be|work)\b[^.\n]{0,25}"
    r"\b(?:in|from|at) (?:the |our |an )?(?:office|on-?\s?site)"
    r"|mandatory (?:office )?(?:presence|attendance)"
    r"|(?:office|on-?\s?site) presence\b[^.\n]{0,15}(?:required|mandatory)"
    r"|return[- ]to[- ]office"
    r"|presencia (?:en (?:la )?oficina )?(?:obligatoria|requerida)"
    r"|(?:debes|deber[aá]s|se requiere|es necesario)\b[^.\n]{0,25}(?:oficina|presencial)",
    re.IGNORECASE,
)
# "hybrid" alone never means a work arrangement ("hybrid processing", "hybrid cloud"): it needs
# positive evidence, i.e. the word attached to a work-arrangement noun, a predicate about the role
# ("this role is hybrid"), or "hybrid model" in the same sentence as office/work/location words.
_WORK_CONTEXT = r"(?:office|on-?\s?site|in[- ]person|work(?:ing|place)?|location|oficina|trabajo|presencial\w*)"
_HYBRID = re.compile(
    r"\bhybrid[- ](?:work(?:ing|place|[- ]?(?:model|schedule|arrangement|setup|policy))?|role|position|job"
    r"|schedule|arrangement|set-?up|policy|basis|office|remote|on-?\s?site)\b"
    r"|\b(?:is|are|be|will be|works?|working|offers?|offering|operates?|follows?)\s+(?:a\s+|an\s+|fully\s+)?hybrid"
    r"(?=\s*(?:[.,;:)\n]|$|with\b|from\b))"
    rf"|\b{_WORK_CONTEXT}\b[^.\n]{{0,60}}?\bhybrid model\b"
    rf"|\bhybrid model\b(?=[^.\n]{{0,60}}\b{_WORK_CONTEXT}\b)"
    r"|\b(?:modalidad|trabajo|modelo|r[eé]gimen|esquema|jornada|puesto)\s+(?:de trabajo\s+)?h[ií]brid[oa]s?\b"
    r"|\bh[ií]brid[oa]s?\s+(?:de trabajo|presencial|remot[oa])\b"
    r"|\bmodelo (?:de trabajo )?mixto\b",
    re.IGNORECASE,
)
_ONSITE = re.compile(
    r"(?<!occasional )(?<!occasionally )(?<!entrevista )"
    r"(?:\bon-?\s?site\b|\bin[- ]office\b|\boffice[- ]based\b|\bpresencial\w*)"
    r"(?!\s+(?:interviews?|events?|meet\w*|visits?|training|sessions?|team[- ]?building|retreats?))",
    re.IGNORECASE,
)
_REMOTE_STRONG = re.compile(
    r"fully[- ]remote|full[- ]remote|100\s?%\s*(?:remote|remoto)|remote[- ]first|"
    r"work from anywhere|(?:totalmente|completamente) remoto",
    re.IGNORECASE,
)
_TRAVEL = re.compile(
    r"(?:occasional\w*|ocasional\w*|puntual\w*|periodic\w*|quarterly|trimestral\w*)"
    r"[^.\n]{0,40}(?:travel|trips?|offsites?|meet-?ups?|viaj\w*|visit\w*|desplaz\w*)"
    r"|(?:travel|viajes?|viajar)\b[^.\n]{0,25}"
    r"(?:occasional\w*|ocasional\w*|puntual\w*|from time to time|de vez en cuando)",
    re.IGNORECASE,
)
_BASED_IN = re.compile(
    r"(?i:based in|office (?:is )?(?:located )?in|offices? in|oficinas? en|located in|ubicad[oa] en|sede en)"
    r"\s+(?:(?i:the )\s*)?"
    r"(?P<place>[A-ZÁÉÍÓÚÑ][\wáéíóúñ'’-]*(?:[ -][A-ZÁÉÍÓÚÑ][\wáéíóúñ'’-]*){0,2})"
)
# Labelled field in the description ("Location: Remote", "Work mode: Hybrid"). No trailing \b:
# scraped text often glues the next field on ("Location: RemoteLanguage: English").
_MODE_FIELD = re.compile(
    r"\b(?:location|work(?:ing)?[ -]?(?:mode|model|arrangement|type|setup)|modality|modalidad)\s*:\s*"
    r"(?P<mode>remote|remoto|hybrid|h[ií]brido|on-?\s?site|presencial|in[- ]office)",
    re.IGNORECASE,
)
_REMOTE_PHRASE = re.compile(r"\bremote (?:position|role)\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(?:no|not|without|never|sin|nunca)\b[^.\n]*$", re.IGNORECASE)


@dataclass
class _Signals:
    days: int | None = None
    attendance: bool = False
    hybrid: bool = False
    onsite: bool = False
    remote_strong: bool = False
    travel: bool = False
    field_mode: str | None = None
    remote_phrase: bool = False
    place: str | None = None
    quotes: dict[str, str] = field(default_factory=dict)


def _first(pattern: re.Pattern, text: str) -> re.Match | None:
    """First match not preceded by a negation ("not required to be in the office")."""
    for match in pattern.finditer(text):
        if not _NEGATION.search(text[max(0, match.start() - 25) : match.start()]):
            return match
    return None


def _quote(match: re.Match) -> str:
    text = " ".join(match.group(0).split())
    return text if len(text) <= MAX_QUOTE_CHARS else text[: MAX_QUOTE_CHARS - 1] + "…"


def _days_of(value: str) -> int:
    numbers = [int(digit) for digit in re.findall(r"\d", value)]
    return max(numbers) if numbers else _WORD_NUMBERS.get(value.lower(), 0)


def _scan(description: str, listed: str | None) -> _Signals:
    text = description[:MAX_DESCRIPTION_CHARS]
    signals = _Signals()
    if not text.strip():
        return signals

    days_matches = [
        m
        for pattern in (_DAYS_THEN_OFFICE, _OFFICE_THEN_DAYS)
        for m in pattern.finditer(text)
        if not _NEGATION.search(text[max(0, m.start() - 25) : m.start()])
    ]
    if days_matches:
        match = max(days_matches, key=lambda m: _days_of(m.group("n")))
        signals.days = _days_of(match.group("n"))
        signals.quotes["days"] = _quote(match)
    if match := _first(_ATTENDANCE, text):
        signals.attendance = True
        signals.quotes["attendance"] = _quote(match)
    if match := _first(_HYBRID, text):
        signals.hybrid = True
        signals.quotes["hybrid"] = _quote(match)
    # "onsite" next to a remote listing is usually "no onsite required" or events.
    if listed != REMOTE and (match := _first(_ONSITE, text)):
        signals.onsite = True
        signals.quotes["onsite"] = _quote(match)
    if match := _first(_REMOTE_STRONG, text):
        signals.remote_strong = True
        signals.quotes["remote"] = _quote(match)
    if match := _first(_MODE_FIELD, text):
        word = match.group("mode").lower()
        signals.field_mode = REMOTE if word in ("remote", "remoto") else HYBRID if word.startswith("h") else ONSITE
        signals.quotes["field"] = _quote(match)
    if match := _first(_REMOTE_PHRASE, text):
        signals.remote_phrase = True
        signals.quotes["remote_phrase"] = _quote(match)
    if match := _first(_TRAVEL, text):
        signals.travel = True
        signals.quotes["travel"] = _quote(match)
    if match := _first(_BASED_IN, text):
        signals.place = match.group("place").strip(" .,-")
        signals.quotes["place"] = _quote(match)
    return signals


def _place_name(location: str | None) -> str:
    """The city/region of a listed location, without the work-mode words."""
    cleaned = _MODE_WORDS_RE.sub(" ", location or "")
    for part in re.split(r"[,/|·()\-–]+", cleaned):
        part = part.strip()
        if part:
            return part
    return ""


def _verdict(score: int) -> str:
    return "good" if score >= 75 else "warn" if score >= 40 else "bad"


def _result(
    score: int, label: str, evidence: list[str], verdict: str | None = None, **extra
) -> LocationAssessment:
    return LocationAssessment(
        score=score, verdict=verdict or _verdict(score), label=label,
        evidence=list(dict.fromkeys(evidence)), **extra,
    )


@dataclass
class _Evidence:
    geo: list[Restriction]
    tz: list[Restriction]
    worldwide: str | None
    hints: Hints
    sponsor: str | None
    country: str


def _from_ai(ai_eligibility: dict | None) -> list[Restriction]:
    """The AI's verified restriction (it only counts when it quoted the description)."""
    if not ai_eligibility or ai_eligibility.get("restriction") != "explicit":
        return []
    regions = [str(r) for r in ai_eligibility.get("regions") or []]
    found = regions_in(" ".join(regions))
    quotes = ai_eligibility.get("evidence") or []
    if not found or not quotes:
        return []
    kind = ai_eligibility.get("type") or "only"
    names = [name for _, name, _ in found]
    return [Restriction(kind, names, any(ok for _, _, ok in found), str(quotes[0]), "AI evaluation")]


def _gather(location: str | None, listed: str | None, text: str, country: str, ai: dict | None) -> _Evidence:
    restrictions = find_restrictions(text) + _from_ai(ai)
    # "Remote - US" / "Remote, Europe": the listing itself says where candidates may live.
    if listed == REMOTE and re.search(r"remote|remoto|teletrabajo", location or "", re.IGNORECASE) and (
        found := regions_in(location or "")
    ):
        restrictions.append(
            Restriction("only", [r for _, r, _ in found], any(ok for _, _, ok in found), (location or "").strip(), "Listing")
        )
    return _Evidence(
        geo=[r for r in restrictions if r.kind != "timezone"],
        tz=[r for r in restrictions if r.kind == "timezone"],
        worldwide=is_worldwide(text),
        hints=find_hints(text, country),
        sponsor=sponsorship(text),
        country=country,
    )


def _cite(restriction: Restriction) -> str:
    return f'{restriction.source}: "{restriction.quote}"'


def _cap_by_restriction(assessment: LocationAssessment, found: _Evidence) -> LocationAssessment:
    """An explicit "must live/work in <elsewhere>" caps hybrid and onsite jobs too."""
    bad = None
    for restriction in found.geo:
        if not restriction.eligible and restriction.kind in ("residency", "work_authorization"):
            bad = restriction
            break
    if bad and assessment.score > RESTRICTED_SCORE:
        assessment.score = RESTRICTED_SCORE
        assessment.verdict = "bad"
        assessment.restriction = ", ".join(bad.regions)
        assessment.evidence.append(_cite(bad))
        assessment.label = f"{assessment.label} · requires {assessment.restriction} residency/authorization"
    return assessment


def _resolve_mode(listed: str | None, signals: _Signals, evidence: list[str]) -> str | None:
    """Work mode from the description first (it can contradict the listing), then the listing."""
    if signals.days is not None:
        evidence.append(f'Description: "{signals.quotes["days"]}"')
        return ONSITE if signals.days >= ONSITE_DAYS else HYBRID
    # An explicit field beats the geographic listing and loose mentions elsewhere.
    if signals.field_mode:
        evidence.append(f'Description field: "{signals.quotes["field"]}"')
        return signals.field_mode
    if signals.hybrid:
        evidence.append(f'Description: "{signals.quotes["hybrid"]}"')
        return HYBRID
    if signals.attendance or signals.onsite:
        evidence.append(f'Description: "{signals.quotes.get("attendance") or signals.quotes["onsite"]}"')
        return HYBRID if listed == HYBRID else ONSITE
    if signals.remote_phrase and listed in (None, REMOTE):
        evidence.append(f'Description field: "{signals.quotes["remote_phrase"]}"')
        return REMOTE
    if listed:
        if listed == REMOTE and signals.remote_strong:
            evidence.append(f'Description: "{signals.quotes["remote"]}"')
        return listed
    if signals.remote_strong:
        evidence.append(f'Description: "{signals.quotes["remote"]}"')
        return REMOTE
    return None


def _explicit_quote(signals: _Signals, mode: str | None) -> str | None:
    """The labelled description field that decided the mode, if one did."""
    if signals.days is not None or mode is None:
        return None
    if signals.field_mode == mode:
        return signals.quotes["field"]
    if mode == REMOTE and signals.remote_phrase and not signals.field_mode:
        return signals.quotes["remote_phrase"]
    return None


def assess_location(
    location: str | None,
    title: str | None = None,
    description: str | None = None,
    ai_eligibility: dict | None = None,
) -> LocationAssessment:
    listed = explicit_work_mode(location, title)
    text = (description or "")[:MAX_DESCRIPTION_CHARS]
    signals = _scan(text, listed)
    evidence: list[str] = []
    if (location or "").strip():
        evidence.append(f'Listed location: "{location.strip()}"')

    mode = _resolve_mode(listed, signals, evidence)
    if listed == REMOTE and mode not in (None, REMOTE):
        evidence.append("Listed as remote, but the description asks for office presence")

    country = country_of(location)
    place = _place_name(location)
    if not place and signals.place:
        place = signals.place
        country = country_of(place)
        evidence.append(f'Description: "{signals.quotes["place"]}"')

    found = _gather(location, listed, text, country, ai_eligibility)
    assessment = _classify(mode, signals, country, place, location, evidence, found)
    assessment.work_mode = mode or UNKNOWN_WORK_MODE
    explicit = _explicit_quote(signals, mode)
    if explicit:
        assessment.work_mode_evidence = explicit
        assessment.work_mode_source = "Description field"
        if assessment.confidence != "low":
            assessment.confidence = "high"
    if mode in (HYBRID, ONSITE):
        # A lone "on-site" word is a weaker signal than a day count, an attendance rule or a field.
        weak = (
            mode == ONSITE and signals.days is None and not signals.attendance
            and not signals.field_mode and not listed
        )
        assessment.confidence = "medium" if weak else "high"
        if mode == HYBRID or not weak:
            _cap_by_restriction(assessment, found)
    return assessment


def _classify(
    mode: str | None,
    signals: _Signals,
    country: str,
    place: str,
    location: str | None,
    evidence: list[str],
    found: _Evidence,
) -> LocationAssessment:
    days = signals.days
    if mode == REMOTE:
        return _remote(country, signals, evidence, found)
    if mode is None:
        return _unclear(location, country, place, evidence)

    home = bool(_HOME_RE.search(place))
    madrid_barcelona = bool(_MADRID_RE.search(place) or _BARCELONA_RE.search(place))
    in_spain = country == "Spain"
    # A bare country ("España") says nothing about the city.
    if (not place or COUNTRY_ONLY.fullmatch(place)) and country != "Other":
        where = country
    else:
        where = place or "an unknown place"

    if mode == HYBRID:
        if home:
            return _result(HYBRID_HOME_SCORE, f"Hybrid in {where}{_days(days)}", evidence)
        if in_spain and madrid_barcelona:
            return _result(HYBRID_MADRID_BARCELONA_SCORE, f"Hybrid in {where}{_days(days)}", evidence)
        if in_spain:
            return _result(HYBRID_SPAIN_OTHER_SCORE, f"Hybrid in {where}{_days(days)}", evidence)
        label = f"Requires {days} days/week in {where} office" if days else f"Hybrid in {where}"
        return _result(HYBRID_ABROAD_SCORE, label, evidence)

    if home:
        return _result(ONSITE_HOME_SCORE, f"Onsite in {where}", evidence)
    if in_spain:
        return _result(ONSITE_SPAIN_SCORE, f"Onsite in {where}", evidence)
    return _result(ONSITE_ABROAD_SCORE, f"Onsite role in {where}", evidence)


def _days(days: int | None) -> str:
    return f" ({days} days/week)" if days else ""


def _remote(country: str, signals: _Signals, evidence: list[str], found: _Evidence) -> LocationAssessment:
    """Remote job. Only explicit statements lower the score; indirect hints are observations."""
    notes: list[str] = []
    if found.sponsor == "not offered":
        notes.append("Visa sponsorship not offered (only matters if the role requires working abroad)")
    eligible = next((r for r in found.geo if r.eligible), None)
    blocked = None if eligible else next((r for r in found.geo if not r.eligible), None)
    us_hours = next((r for r in found.tz if not r.eligible), None)

    if blocked:
        regions = ", ".join(blocked.regions)
        return _result(
            RESTRICTED_SCORE, f"Remote restricted to {regions}", evidence + [_cite(blocked)],
            "bad", confidence="high", restriction=regions, inferred_signals=notes,
        )
    if eligible:
        regions = ", ".join(eligible.regions)
        label = "Remote within Spain" if "Spain" in eligible.regions else f"Remote within {regions}"
        return _result(
            REMOTE_SCORE, label, evidence + [_cite(eligible)], "good", confidence="high",
            restriction=regions, inferred_signals=notes,
        )
    if us_hours:
        return _result(
            TIMEZONE_US_SCORE, "Remote with US time-zone overlap", evidence + [_cite(us_hours)],
            "warn", confidence="high", restriction=us_hours.regions[0], inferred_signals=notes,
        )
    if found.worldwide:
        return _result(
            REMOTE_SCORE, "Fully remote (work from anywhere)", evidence + [f'Description: "{found.worldwide}"'],
            "good", confidence="high", inferred_signals=notes,
        )
    if signals.travel:
        evidence.append(f'Description: "{signals.quotes["travel"]}"')
        return _result(
            REMOTE_TRAVEL_SCORE, "Remote with occasional travel", evidence, confidence="medium", inferred_signals=notes
        )

    base = found.hints.region
    if base:
        # Company or listing point abroad, but nobody said candidates must live there.
        if found.hints.signals:
            observations = [f"The company appears {_base_name(base)}-based, but the job description does not "
                            "explicitly restrict candidate location."] + found.hints.signals
        else:
            observations = [f"The job is listed in {base}, but the description does not explicitly "
                            "restrict candidate location."]
        return _result(
            NEUTRAL_SCORE, "Remote, eligibility not confirmed", evidence + [NO_RESTRICTION], "unknown",
            confidence="low", inferred_signals=observations + notes, uncertainty=UNKNOWN_ELIGIBILITY, neutral=True,
        )
    label = "Remote within Europe" if country == "Europe" else "Fully remote"
    return _result(
        REMOTE_SCORE, label, evidence + [NO_RESTRICTION], "good", confidence="medium", inferred_signals=notes
    )


def _base_name(region: str) -> str:
    return region


def _unclear(location: str | None, country: str, place: str, evidence: list[str]) -> LocationAssessment:
    """UNKNOWN_WORK_MODE: nothing says how much presence is needed, so the score is a
    neutral value for the region instead of assuming an onsite job."""
    if not (location or "").strip() or not place:
        return _result(
            UNKNOWN_NO_LOCATION_SCORE, "Location not specified", evidence, "unknown", uncertainty=UNKNOWN_ELIGIBILITY
        )
    where = country if COUNTRY_ONLY.fullmatch(place) and country != "Other" else place
    if _HOME_RE.search(place):
        score = UNKNOWN_HOME_SCORE
    elif country == "Spain" and (_MADRID_RE.search(place) or _BARCELONA_RE.search(place)):
        score = UNKNOWN_MADRID_BARCELONA_SCORE
    elif country == "Spain":
        score = UNKNOWN_SPAIN_SCORE
    elif country == "Europe":
        score = UNKNOWN_EUROPE_SCORE
    else:
        score = UNKNOWN_ABROAD_SCORE
    return _result(
        score, f"Work mode not stated ({where})", evidence, "unknown", uncertainty=UNKNOWN_ELIGIBILITY
    )
