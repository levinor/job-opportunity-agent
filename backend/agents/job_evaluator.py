"""JobEvaluatorAgent: scores one offer against the candidate (profile, CV, growth goals) and past feedback.

Why it exists: it is the single place where "evaluate a job with an LLM" lives.
Prompts come from ``/prompts`` and the model from ``llm_client`` (the provider and
model selected in Settings → AI),
so web routes never see prompts or providers. Job descriptions are frequently
unreachable, so the agent only runs on a description the user pasted: it
refuses to call the model when there is no real description (saves tokens and
avoids invented details).
"""
import json

from pydantic import BaseModel, Field

from agents.llm_client import LLMClient
from models.candidate_context import CandidateContext
from prompts.loader import load_prompt

MIN_DESCRIPTION_CHARS = 200
MAX_CV_CHARS = 12_000

INSUFFICIENT = "Insufficient information"


class JobEvaluationInput(BaseModel):
    title: str
    company: str | None = None
    location: str | None = None
    job_description: str | None = None
    # Everything known about the candidate, built by CandidateContextService.
    context: CandidateContext


class JobEvaluation(BaseModel):
    match_score: int = Field(ge=0, le=100)
    recommendation: str = ""
    strengths: list[str] = Field(default_factory=list)
    concerns: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    key_questions: list[str] = Field(default_factory=list)
    verdict: str = ""
    summary: str = ""


# Allowed values of JobEvaluation.recommendation (the career classification).
CLASSIFICATIONS = (
    "Strong Promotion",
    "Promotion",
    "Growth Opportunity",
    "Lateral Move",
    "Lateral Move With Concerns",
    "Step Backwards",
)


def insufficient(reason: str = "Insufficient job information available") -> JobEvaluation:
    return JobEvaluation(
        match_score=0,
        recommendation=INSUFFICIENT,
        concerns=[reason],
        summary="Job description could not be retrieved",
    )


def _lines(values: list[str]) -> str:
    return "\n".join(f"- {v}" for v in values) or "(not provided)"


def render_context(c: CandidateContext) -> str:
    """Turns the CandidateContext into the text block of the prompt."""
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
    feedback = "\n".join(
        f"- {i.feedback}: {i.title} @ {i.company or 'unknown'}"
        + (f" (reasons: {', '.join(i.reasons)})" if i.reasons else "")
        for i in c.historical_feedback
    )
    missing = (
        "Important profile data is missing (" + ", ".join(c.missing_important) + "). "
        "Mention in 'concerns' that precision is reduced because of it."
        if c.missing_important
        else "(profile complete enough)"
    )
    return "\n\n".join(
        [
            f"PROFILE COMPLETENESS: {c.completeness_percent}%\n{missing}",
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
            f"LEARNED PREFERENCES\n{_lines(c.learning_profile)}",
            f"HISTORICAL FEEDBACK (most recent first)\n{feedback or '(none yet)'}",
        ]
    )


class JobEvaluatorAgent:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def evaluate(self, data: JobEvaluationInput) -> JobEvaluation:
        description = (data.job_description or "").strip()
        if len(description) < MIN_DESCRIPTION_CHARS:
            return insufficient()

        system_prompt = load_prompt("job_evaluator_system")
        user_prompt = self.build_user_prompt(data, description)
        raw = self.client.complete_json(system_prompt, user_prompt)
        return self.parse(raw)

    @staticmethod
    def build_user_prompt(data: JobEvaluationInput, description: str) -> str:
        return load_prompt("job_evaluator_user").format(
            candidate=render_context(data.context),
            title=data.title,
            company=data.company or "unknown",
            location=data.location or "unknown",
            description=description,
        )

    @staticmethod
    def parse(raw: str) -> JobEvaluation:
        """Validate the model answer; anything malformed degrades to 'insufficient'."""
        try:
            payload = json.loads(raw)
            payload["match_score"] = max(0, min(100, int(payload.get("match_score", 0))))
            label = str(payload.get("recommendation", "")).strip()
            payload["recommendation"] = next(
                (c for c in (*CLASSIFICATIONS, INSUFFICIENT) if c.lower() == label.lower()), label
            )
            return JobEvaluation.model_validate(payload)
        except (ValueError, TypeError, AttributeError):
            return insufficient("The model returned an invalid answer")
