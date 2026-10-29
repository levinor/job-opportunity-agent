"""CandidateProfileAgent (stage 2): stored profile → normalised StructuredCandidateProfile.

Why it exists: the stored profile is free text and sliders; comparing it with a structured job
profile needs stable, explicit facts ("prefers cross-team scope: yes, because ..."). The result
is cached by ``StructuredCandidateProfileService`` and only regenerated when the profile changes,
which is what makes it consistent between evaluations.
"""
from agents.common import parse_json_object, parse_traced, string_list
from agents.llm_client import LLMClient
from models.evaluation_pipeline import StructuredCandidateProfile
from prompts.loader import load_prompt

_BOOLEANS = (
    "prefers_architecture",
    "prefers_cross_team_scope",
    "prefers_people_management",
    "accepts_hands_on_when_combined_with_leadership",
    "values_business_impact",
    "values_remote_flexibility",
)


def _bool(value, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str) and value.strip().lower() in ("true", "false"):
        return value.strip().lower() == "true"
    return default


class CandidateProfileAgent:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def build(self, profile_text: str) -> StructuredCandidateProfile:
        raw = self.client.complete_json(
            load_prompt("candidate_profile_system"),
            profile_text,
            stage="candidate_profile",
            raw_input=profile_text,
        )
        return parse_traced(self.client, lambda: self.parse(raw))

    @staticmethod
    def parse(raw: str) -> StructuredCandidateProfile:
        payload = parse_json_object(raw, "Candidate profile")
        rationale = payload.get("rationale") if isinstance(payload.get("rationale"), dict) else {}
        return StructuredCandidateProfile(
            desired_level=str(payload.get("desired_level", "")).strip(),
            current_level=str(payload.get("current_level", "")).strip(),
            target_titles=string_list(payload.get("target_titles")),
            promotion_criteria=string_list(payload.get("promotion_criteria")),
            lateral_criteria=string_list(payload.get("lateral_criteria")),
            regression_criteria=string_list(payload.get("regression_criteria")),
            hard_red_flags=string_list(payload.get("hard_red_flags")),
            soft_red_flags=string_list(payload.get("soft_red_flags")),
            career_narrative=str(payload.get("career_narrative", "")).strip(),
            rationale={str(k): str(v) for k, v in rationale.items()},
            **{
                name: _bool(
                    payload.get(name), default=name == "accepts_hands_on_when_combined_with_leadership"
                )
                for name in _BOOLEANS
            },
        )
