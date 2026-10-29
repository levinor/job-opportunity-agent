"""Renders candidate data as prompt text for the stages that need it.

Why it exists: the *stable* profile (who the candidate is and wants to be) is separated from
the *volatile signals* (feedback, learned preferences). The profile feeds the CandidateProfileAgent
and is hashed to cache its result; signals go straight to the CareerCoachAgent. Keeping them
apart means new feedback never changes the normalised profile, only the final judgement.
"""
from models.candidate_context import CandidateContext
from models.evaluation_pipeline import EvaluationSignals, FeedbackSignal

MAX_CV_CHARS = 12_000


def _lines(values: list[str]) -> str:
    return "\n".join(f"- {v}" for v in values) or "(not provided)"


def render_profile(c: CandidateContext) -> str:
    """The stable part of the candidate context as text."""
    pos, role, comp, dirn = c.current_position, c.target_role, c.compensation, c.career_direction
    company = c.company_preferences
    answers = [
        ("Feels like a promotion", dirn.promotion_signals),
        ("Feels lateral", dirn.lateral_signals),
        ("Feels like a step backwards", dirn.backward_signals),
        ("Wants to do more of", dirn.more_of),
        ("Wants to do less of", dirn.less_of),
        ("Wants to be known for (5 years)", dirn.known_for_in_five_years),
    ]
    salary = (
        f"{comp.expected_min or '?'}-{comp.expected_max or '?'} {comp.currency}"
        if comp.expected_min or comp.expected_max
        else "(not provided)"
    )
    return "\n\n".join(
        [
            "CURRENT POSITION\n"
            f"Title: {pos.title or '?'}; years of experience: {pos.years_of_experience or '?'}\n"
            f"Responsibilities: {pos.responsibilities or '?'}\n"
            f"Leadership: {pos.leadership_experience or '?'}\n"
            f"Architecture: {pos.architecture_experience or '?'}\n"
            f"People management: {pos.people_management_experience or '?'}",
            "TARGET ROLE\n"
            f"Titles: {', '.join(c.desired_roles) or '(not provided)'}; "
            f"seniority: {role.desired_seniority or '?'}; timeline: {role.desired_timeline or '?'}",
            "CAREER PRIORITIES (weight 1-10)\n"
            + ("\n".join(f"- {label}: {w}" for label, w in c.career_priorities) or "(not provided)"),
            "CAREER DIRECTION\n"
            + "\n".join(f"- {label}: {text or '(not answered)'}" for label, text in answers),
            f"CAREER GOALS\n{_lines(c.career_goals)}\nGrowth expectations: {c.growth_expectations or '(not provided)'}",
            "PREFERENCES\n"
            f"Responsibilities: {', '.join(c.preferred_responsibilities) or '?'}\n"
            f"Company types: {', '.join(c.preferred_company_types) or '?'}; "
            f"stages: {', '.join(company.stages) or '?'}; sizes: {', '.join(company.sizes) or '?'}; "
            f"industries: {', '.join(company.industries) or '?'}\n"
            f"Work style: {', '.join(c.preferred_work_style) or '?'}; "
            f"locations: {', '.join(c.preferred_locations) or '?'}",
            f"HARD RED FLAGS (strong penalty)\n{_lines(c.hard_red_flags)}\n"
            f"SOFT RED FLAGS (moderate penalty)\n{_lines(c.soft_red_flags)}",
            f"COMPENSATION\nExpected: {salary}; nice-to-have: {comp.nice_to_have or '?'}; "
            f"dream: {comp.dream or '?'}; bonus importance: {comp.bonus_importance or '?'}/10",
            f"PROFESSIONAL STORY\n{c.professional_story or '(not provided)'}",
            f"CV\n{c.cv[:MAX_CV_CHARS] or '(not provided)'}",
        ]
    )


def signals_from_context(c: CandidateContext) -> EvaluationSignals:
    """The volatile part of the context, as typed signals for the coach."""
    return EvaluationSignals(
        historical_feedback=[
            FeedbackSignal(title=i.title, company=i.company, feedback=i.feedback, reasons=i.reasons)
            for i in c.historical_feedback
        ],
        learned_preferences=list(c.learning_profile),
        missing_profile_data=list(c.missing_important),
    )


def render_signals(signals: EvaluationSignals) -> str:
    feedback = "\n".join(
        f"- {i.feedback}: {i.title} @ {i.company or 'unknown'}"
        + (f" (reasons: {', '.join(i.reasons)})" if i.reasons else "")
        for i in signals.historical_feedback
    )
    parts = [
        f"LEARNED PREFERENCES\n{_lines(signals.learned_preferences)}",
        f"HISTORICAL FEEDBACK (most recent first)\n{feedback or '(none yet)'}",
        "MISSING PROFILE DATA\n"
        + (", ".join(signals.missing_profile_data) or "(profile complete enough)"),
    ]
    for label, values in (
        ("LIKED OFFERS", signals.liked_examples),
        ("DISLIKED OFFERS", signals.disliked_examples),
        ("OTHER OPPORTUNITIES TO COMPARE", signals.comparables),
    ):
        if values:
            parts.append(f"{label}\n{_lines(values)}")
    return "\n\n".join(parts)
