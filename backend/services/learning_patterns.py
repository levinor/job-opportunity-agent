"""Detects human-readable preference patterns from the user's feedback.

Why it exists: raw counters are hard to act on. These statements ("Prefers
Principal Engineer roles", "Penalizes too much daily coding") are what the
ranking will use to personalise scoring, and what a future LLM can receive as
"historical feedback" in the JobEvaluatorAgent prompt.
"""
from collections import Counter
from dataclasses import dataclass

from models.job_feedback import Reason
from services.location_utils import REMOTE
from services.preference_learning_service import (
    PreferenceProfile,
    _title_tokens,
)

MIN_EVIDENCE = 2

# Title vocabularies for the themes the user cares about.
THEMES: dict[str, tuple[str, frozenset[str]]] = {
    "architecture": ("architecture", frozenset({"architect", "architecture", "architects"})),
    "leadership": (
        "technical leadership",
        frozenset({"lead", "leader", "leadership", "head", "principal", "staff"}),
    ),
    "influence": (
        "strategy and organizational influence",
        frozenset({"strategy", "strategic", "enterprise", "transformation", "influence"}),
    ),
}


@dataclass
class Pattern:
    kind: str  # "positive" | "negative"
    text: str
    evidence: int


def detect_patterns(profile: PreferenceProfile) -> list[Pattern]:
    patterns: list[Pattern] = []

    for family, liked, rejected in profile.family_distribution():
        if family == "Other":
            continue
        if liked >= MIN_EVIDENCE and liked > rejected:
            patterns.append(Pattern("positive", f"Prefers {family} roles", liked))
        elif rejected >= MIN_EVIDENCE and rejected > liked:
            patterns.append(Pattern("negative", f"Penalizes {family} roles", rejected))

    liked_tokens = _token_counts(profile.liked_jobs)
    rejected_tokens = _token_counts(profile.rejected_jobs)
    for _key, (label, vocabulary) in THEMES.items():
        liked = sum(liked_tokens[token] for token in vocabulary)
        rejected = sum(rejected_tokens[token] for token in vocabulary)
        if liked >= MIN_EVIDENCE and liked > rejected:
            patterns.append(Pattern("positive", f"Values {label}", liked))
        elif rejected >= MIN_EVIDENCE and rejected > liked:
            patterns.append(Pattern("negative", f"Penalizes {label}", rejected))

    hands_on = profile.rejected_reasons[Reason.HANDS_ON]
    if hands_on:
        patterns.append(
            Pattern("negative", "Penalizes too much daily coding (roles tagged hands-on)", hands_on)
        )
    consulting = profile.rejected_reasons[Reason.CONSULTING]
    if consulting:
        patterns.append(Pattern("negative", "Avoids consulting / staff augmentation", consulting))

    if len(profile.liked_jobs) >= MIN_EVIDENCE:
        remote_liked = sum(1 for job in profile.liked_jobs if profile.mode_of(job) == REMOTE)
        if remote_liked / len(profile.liked_jobs) >= 0.6:
            patterns.append(Pattern("positive", "Prefers remote roles", remote_liked))

    patterns.sort(key=lambda pattern: (-pattern.evidence, pattern.text))
    return patterns


def _token_counts(jobs) -> Counter:
    counter: Counter = Counter()
    for job in jobs:
        counter.update(_title_tokens(job.title))
    return counter
