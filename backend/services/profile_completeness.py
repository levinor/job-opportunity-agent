"""Profile completeness: how much of the profile is filled in, and what is missing.

Why it exists: the AI evaluator is only as good as the profile it receives. This
service gives the UI a progress indicator and gives the agents a list of
important gaps, so evaluations can state that their precision is reduced.
"""
from pydantic import BaseModel

from models.candidate_profile import CandidateProfile

MIN_PRIORITIES = 6


class SectionCompleteness(BaseModel):
    key: str
    label: str
    percent: int


class Completeness(BaseModel):
    percent: int
    sections: list[SectionCompleteness]
    missing_important: list[str]


def _checks(p: CandidateProfile) -> list[tuple[str, str, str, bool, bool]]:
    """(section, label, ..., filled, important) for every tracked item."""
    d = p.career_direction
    c = p.compensation
    return [
        ("current_position", "Current position", "Current title", bool(p.current_position.title), True),
        ("current_position", "Current position", "Current responsibilities", bool(p.current_position.responsibilities), False),
        ("current_position", "Current position", "Years of experience", p.current_position.years_of_experience is not None, False),
        ("goals", "Career goals", "Target role titles", bool(p.desired_roles), True),
        ("goals", "Career goals", "Desired seniority", bool(p.target_role.desired_seniority), False),
        ("goals", "Career goals", f"Career priorities (at least {MIN_PRIORITIES} weighted)", len(p.priorities) >= MIN_PRIORITIES, True),
        ("goals", "Career goals", "Career goals", bool(p.career_goals), False),
        ("preferences", "Preferences", "Preferred locations", bool(p.preferred_locations), False),
        ("preferences", "Preferences", "Preferred work style", bool(p.preferred_work_style), False),
        ("preferences", "Preferences", "Red flags", bool(p.hard_red_flags or p.soft_red_flags), False),
        ("compensation", "Compensation", "Expected salary range", bool(c.expected_min or c.expected_max), True),
        ("direction", "Career direction", "What would feel like a promotion", bool(d.promotion_signals), True),
        ("direction", "Career direction", "What would feel lateral", bool(d.lateral_signals), True),
        ("direction", "Career direction", "What would feel like a step backwards", bool(d.backward_signals), True),
        ("direction", "Career direction", "Work you want to do more of", bool(d.more_of), False),
        ("direction", "Career direction", "Work you want to do less of", bool(d.less_of), False),
        ("direction", "Career direction", "What you want to be known for", bool(d.known_for_in_five_years), False),
        ("cv", "CV and story", "CV", bool(p.cv_text.strip()), True),
        ("cv", "CV and story", "Professional story", bool(p.professional_story.strip()), True),
    ]


def compute_completeness(profile: CandidateProfile) -> Completeness:
    # Items are weighted: important ones count double.
    totals: dict[str, list[int]] = {}
    labels: dict[str, str] = {}
    missing: list[str] = []
    for section, label, item, filled, important in _checks(profile):
        weight = 2 if important else 1
        done, total = totals.setdefault(section, [0, 0])
        totals[section] = [done + (weight if filled else 0), total + weight]
        labels[section] = label
        if important and not filled:
            missing.append(item)
    overall_done = sum(done for done, _ in totals.values())
    overall_total = sum(total for _, total in totals.values())
    return Completeness(
        percent=round(100 * overall_done / overall_total),
        sections=[
            SectionCompleteness(key=key, label=labels[key], percent=round(100 * done / total))
            for key, (done, total) in totals.items()
        ],
        missing_important=missing,
    )
