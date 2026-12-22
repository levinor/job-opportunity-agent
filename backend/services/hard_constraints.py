"""Hard constraints: requirements that can discard an offer even when the technical fit is high.

Why it exists: the AI fit answers "is this a good job for me?"; it must not absorb "can I
actually take it?" (on-call duty, work authorization, clearance...). Stage 1 extracts the
quoted requirements; this module turns them into a visible list and a separate, capped
Constraint Risk that the ranking subtracts from the final score, so a good opportunity with
heavy constraints is distinguishable from a poor professional fit.
"""
from models.hard_constraint import HardConstraint
from services.location_evidence import regions_in

# category -> (label, penalty points, what the candidate should check)
CATEGORIES: dict[str, tuple[str, int, str]] = {
    "on_call": ("On-call requirement", 4, "Check that you accept a mandatory on-call rotation."),
    "weekend_on_call": ("Weekend on-call", 5, "Check that you accept weekend on-call duty."),
    "night_shifts": ("Night shifts", 5, "Check that you accept night or off-hours shifts."),
    "pager_duty": ("Pager duty", 4, "Check that you accept being paged outside working hours."),
    "work_authorization": ("Work authorization requirement", 8, "Check that you hold (or can obtain) this work authorization."),
    "citizenship": ("Citizenship requirement", 8, "Check that you meet the citizenship requirement."),
    "security_clearance": ("Security clearance requirement", 8, "Check that you can obtain this clearance."),
    "relocation": ("Mandatory relocation", 6, "Check that you are willing and able to relocate."),
    # Office presence is already priced by the location feasibility score: listed, not penalised twice.
    "office_attendance": ("Mandatory office attendance", 0, "Check the office days; location feasibility already scores it."),
    "travel": ("Heavy travel", 4, "Check that you accept this amount of travel."),
    # The candidate's languages are not modelled, so this one can only be flagged.
    "language": ("Language requirement", 0, "Check that your language level meets the requirement."),
}
# Requirements about the right to work somewhere: harmless when the region is open to a candidate in Spain.
AUTHORIZATION_CATEGORIES = {"work_authorization", "citizenship", "security_clearance"}
TRAVEL_THRESHOLD_PERCENT = 25
MAX_CONSTRAINT_RISK = 15
IMPACT = "Candidate should verify eligibility and willingness before investing time in this opportunity."


def _region_is_eligible(region: str) -> bool:
    found = regions_in(region)
    return bool(found) and all(eligible for _, _, eligible in found)


def assess_constraints(raw: list[dict] | None) -> list[HardConstraint]:
    """Stored stage-1 entries -> constraints with their severity and penalty (one per category)."""
    seen: set[str] = set()
    result: list[HardConstraint] = []
    for item in raw or []:
        category = item.get("category")
        if category not in CATEGORIES or category in seen or not item.get("evidence"):
            continue
        label, points, warning = CATEGORIES[category]
        value = item.get("value")
        region = str(item.get("region") or "")
        if category == "travel" and value is not None and value <= TRAVEL_THRESHOLD_PERCENT:
            continue
        if category in AUTHORIZATION_CATEGORIES and region and _region_is_eligible(region):
            points = 0
        seen.add(category)
        result.append(
            HardConstraint(
                category=category,
                label=label,
                requirement=str(item.get("requirement") or ""),
                evidence=str(item["evidence"]),
                region=region,
                value=value,
                severity=("blocking" if category in AUTHORIZATION_CATEGORIES else "serious") if points else "verify",
                penalty=points,
                warning=warning,
            )
        )
    return result


def constraint_risk(constraints: list[HardConstraint]) -> int:
    return min(MAX_CONSTRAINT_RISK, sum(c.penalty for c in constraints))


def verdict_note(constraints: list[HardConstraint]) -> str:
    """The sentence that makes the constraints visible in the Career Coach verdict."""
    if not constraints:
        return ""
    names = ", ".join(c.label.lower() for c in constraints)
    risk = constraint_risk(constraints)
    cost = f" A constraint risk of -{risk} points is applied to the final score." if risk else ""
    return f"🚧 Hard constraints detected: {names}. {IMPACT}{cost}"
