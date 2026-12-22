"""Career projection: how much a role moves the candidate towards their target level.

Why it exists: remote-only ranking favours jobs that are easy to take, not the
ones that are worth taking. Score 0-100 from the seniority in the title versus
the target seniority of the profile; an AI evaluation's ``career_progression``
dimension replaces it when one exists (it read the real description).
"""
import re

from models.candidate_profile import CandidateProfile
from models.career_projection import CareerProjection

# Seniority ladder; the title is matched from the highest level down.
LEVELS: list[tuple[int, str, re.Pattern]] = [
    (7, "Director / VP", re.compile(r"\b(director|vp|vice president|cto|chief)\b|\bhead of\b", re.I)),
    (6, "Principal", re.compile(r"\bprincipal\b|\bdistinguished\b", re.I)),
    (5, "Staff", re.compile(r"\bstaff\b", re.I)),
    (4, "Lead / Architect", re.compile(r"\b(lead|architect\w*|arquitect\w*|manager)\b|\bl[ií]der\b", re.I)),
    (3, "Senior", re.compile(r"\b(senior|sr|sênior)\b", re.I)),
    (0, "Junior", re.compile(r"\b(junior|jr|intern|internship|trainee|graduate|becari\w*)\b", re.I)),
]
SENIORITY_LEVELS = {"Senior": 3, "Lead": 4, "Staff": 5, "Principal": 6, "Director": 7}
DEFAULT_TARGET = 5
UNKNOWN_SCORE = 50
STEP_BELOW = 25
STEP_ABOVE = 10


def level_of(text: str | None) -> tuple[int, str] | None:
    for level, name, pattern in LEVELS:
        if text and pattern.search(text):
            return level, name
    return None


def _target_level(profile: CandidateProfile) -> int:
    if profile.target_role.desired_seniority:
        return SENIORITY_LEVELS[profile.target_role.desired_seniority]
    levels = [found[0] for role in profile.desired_roles if (found := level_of(role))]
    # Any desired role counts as "on target", so the lowest desired level is the bar.
    return min(levels) if levels else DEFAULT_TARGET


def assess_career(title: str | None, profile: CandidateProfile, ai_score: int | None = None) -> CareerProjection:
    if ai_score is not None:
        return CareerProjection(score=ai_score, label="Career progression judged by the AI evaluation", source="ai")
    found = level_of(title)
    if found is None:
        return CareerProjection(score=UNKNOWN_SCORE, label="Seniority not stated in the title")
    level, name = found
    target = _target_level(profile)
    diff = level - target
    score = 100 - STEP_ABOVE * diff if diff >= 0 else 100 + STEP_BELOW * diff
    if diff == 0:
        label = f"{name}: matches your target level"
    elif diff > 0:
        label = f"{name}: above your target level"
    else:
        label = f"{name}: {-diff} level{'s' if diff < -1 else ''} below your target"
    return CareerProjection(score=max(0, min(100, score)), label=label)
