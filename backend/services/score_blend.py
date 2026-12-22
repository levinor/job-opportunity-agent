"""Final score = professional fit + geographic viability + career projection + learned preferences.

Why it exists: a perfect Principal Engineer title is worthless when the job
requires being in a London office, so viability weighs in. Career projection
(does the role move the candidate towards their target level?) keeps remote
jobs from winning on location alone. A component without data (no 👍 / 👎 yet)
is left out and the remaining weights are scaled up proportionally instead of
padding with a fake neutral 50.
"""

from models.score_component import ScoreComponent

PROFESSIONAL_WEIGHT = 0.4
LOCATION_WEIGHT = 0.2
CAREER_WEIGHT = 0.2
PREFERENCE_WEIGHT = 0.2


def _weighted(parts: list[tuple[int | None, float]]) -> int:
    present = [(value, weight) for value, weight in parts if value is not None]
    total = sum(weight for _, weight in present)
    return round(sum(value * weight for value, weight in present) / total)


def blend_without_location(professional: int, career: int | None, preference: int | None) -> int:
    """The score ignoring geography; the reference for the location impact."""
    return _weighted([(professional, PROFESSIONAL_WEIGHT), (career, CAREER_WEIGHT), (preference, PREFERENCE_WEIGHT)])


def blend(professional: int, location: int | None, career: int | None, preference: int | None) -> int:
    """A None location (neutral: nothing reliable known) is left out like any missing part."""
    return _weighted([
        (professional, PROFESSIONAL_WEIGHT),
        (location, LOCATION_WEIGHT),
        (career, CAREER_WEIGHT),
        (preference, PREFERENCE_WEIGHT),
    ])


def breakdown(
    professional: int, location: int | None, career: int | None, preference: int | None, ai_evaluated: bool
) -> list[ScoreComponent]:
    """The parts of the final score with the weights actually applied (a missing part
    hands its weight to the others), so the displayed numbers add up to the score."""
    parts = [
        ("professional", "AI fit" if ai_evaluated else "Keyword fit", professional, PROFESSIONAL_WEIGHT),
        ("location", "Location feasibility", location, LOCATION_WEIGHT),
        ("career", "Career projection", career, CAREER_WEIGHT),
        ("preference", "Learned preferences", preference, PREFERENCE_WEIGHT),
    ]
    present = [part for part in parts if part[2] is not None]
    total = sum(part[3] for part in present)
    return [
        ScoreComponent(key=key, label=label, score=score, weight=round(weight / total * 100))
        for key, label, score, weight in present
    ]
