"""CareerCoachAgent (stage 3 + 4): StructuredJobProfile + StructuredCandidateProfile → judgement.

Why it exists: this is where the trade-offs are reasoned. It never sees the raw description,
only the evidence-backed job profile, so it cannot be swayed by wording, and low-confidence
signals reach it explicitly labelled as unknowns. It writes its reasoning first and then the
six dimension scores plus the overall score and classification, so every number is explainable.
Extra context (feedback, liked/disliked offers, comparables) arrives through ``EvaluationSignals``;
adding personalisation never changes this class's contract.
"""
from agents.candidate_rendering import render_signals
from agents.common import StageOutputError, clamp_int, parse_json_object, parse_traced, string_list
from agents.llm_client import LLMClient
from models.evaluation_pipeline import (
    FIT_DIMENSIONS,
    ApplyDecision,
    CareerPathAlignment,
    CoachInput,
    CoachOutput,
    CoachReasoning,
    LeverageAssessment,
)
from prompts.loader import load_prompt

LEVERAGE_CATEGORIES = {
    "A": "Mainly technical implementation",
    "B": "Balanced mix of implementation and influence",
    "C": "Transversal and organisational technical influence",
}

CLASSIFICATIONS = (
    "Strong Promotion",
    "Promotion",
    "Growth Opportunity",
    "Lateral Move",
    "Lateral Move With Concerns",
    "Step Backwards",
)


class CareerCoachAgent:
    def __init__(self, client: LLMClient) -> None:
        self.client = client

    def coach(self, data: CoachInput) -> CoachOutput:
        raw = self.client.complete_json(
            load_prompt("career_coach_system"),
            self.build_prompt(data),
            stage="career_coach",
            raw_input=data.model_dump_json(indent=1),
        )
        return parse_traced(self.client, lambda: self.parse(raw))

    @staticmethod
    def build_prompt(data: CoachInput) -> str:
        return "\n\n".join(
            [
                f"OFFER\nTitle: {data.title}\nCompany: {data.company or 'unknown'}\n"
                f"Location: {data.location or 'unknown'}",
                "JOB PROFILE (JSON)\n" + data.job.model_dump_json(indent=1),
                "CANDIDATE PROFILE (JSON)\n" + data.candidate.model_dump_json(indent=1),
                "SIGNALS\n" + render_signals(data.signals),
            ]
        )

    @staticmethod
    def _leverage(raw: object) -> LeverageAssessment:
        data = raw if isinstance(raw, dict) else {}

        def text(key: str) -> str:
            return str(data.get(key) or "").strip()

        category = text("category").upper()[:1]
        category = category if category in LEVERAGE_CATEGORIES else ""
        return LeverageAssessment(
            category=category,
            category_label=LEVERAGE_CATEGORIES.get(category, ""),
            reasoning=text("reasoning"),
            evidence_for_influence=string_list(data.get("evidence_for_influence")),
            evidence_for_implementation=string_list(data.get("evidence_for_implementation")),
            operational_load_note=text("operational_load_note"),
            dominant_effect=text("dominant_effect"),
            career_direction=text("career_direction"),
            deepens=text("deepens"),
        )

    @staticmethod
    def parse(raw: str) -> CoachOutput:
        payload = parse_json_object(raw, "Career coach")
        score = clamp_int(payload.get("match_score"), 0, 100)

        raw_dimensions = payload.get("dimension_scores")
        if not isinstance(raw_dimensions, dict) or not any(k in raw_dimensions for k in FIT_DIMENSIONS):
            raise StageOutputError("Career coach: the dimension scores are missing")
        dimension_scores = {name: clamp_int(raw_dimensions.get(name), 0, 100, default=score) for name in FIT_DIMENSIONS}

        label = str(payload.get("recommendation", "")).strip()
        recommendation = next((c for c in CLASSIFICATIONS if c.lower() == label.lower()), label)

        raw_reasoning = payload.get("reasoning") if isinstance(payload.get("reasoning"), dict) else {}
        notes = raw_reasoning.get("dimension_notes")
        path = raw_reasoning.get("career_path_alignment")
        path = path if isinstance(path, dict) else {}
        apply = raw_reasoning.get("would_i_apply")
        apply = apply if isinstance(apply, dict) else {}

        def text(source: dict, key: str) -> str:
            return str(source.get(key) or "").strip()

        reasoning = CoachReasoning(
            leverage_assessment=CareerCoachAgent._leverage(raw_reasoning.get("leverage_assessment")),
            career_path_alignment=CareerPathAlignment(
                strong_alignment=string_list(path.get("strong_alignment")),
                potential_misalignment=string_list(path.get("potential_misalignment")),
                fit_with_path=text(path, "fit_with_path"),
                skills_developed=string_list(path.get("skills_developed")),
                influence_vs_depth=text(path, "influence_vs_depth"),
                breadth_vs_specialization=text(path, "breadth_vs_specialization"),
                leadership_vs_individual=text(path, "leadership_vs_individual"),
                platform_vs_consulting=text(path, "platform_vs_consulting"),
                outlook_3_5_years=text(path, "outlook_3_5_years"),
                trajectory_assessment=text(path, "trajectory_assessment"),
            ),
            would_i_apply=ApplyDecision(
                reasons_to_apply=string_list(apply.get("reasons_to_apply")),
                reasons_not_to_apply=string_list(apply.get("reasons_not_to_apply")),
                unknowns=string_list(apply.get("unknowns")),
            ),
            trajectory=str(raw_reasoning.get("trajectory", "")).strip(),
            trade_offs=string_list(raw_reasoning.get("trade_offs")),
            hands_on_assessment=str(raw_reasoning.get("hands_on_assessment", "")).strip(),
            scope_vs_title=str(raw_reasoning.get("scope_vs_title", "")).strip(),
            management_assessment=str(raw_reasoning.get("management_assessment", "")).strip(),
            uncertainties=string_list(raw_reasoning.get("uncertainties")),
            dimension_notes={str(k): str(v) for k, v in notes.items()} if isinstance(notes, dict) else {},
        )
        return CoachOutput(
            reasoning=reasoning,
            dimension_scores=dimension_scores,
            match_score=score,
            recommendation=recommendation,
            summary=str(payload.get("summary", "")).strip(),
            strengths=string_list(payload.get("strengths")),
            concerns=string_list(payload.get("concerns")),
            red_flags=string_list(payload.get("red_flags")),
            key_questions=string_list(payload.get("key_questions")),
            verdict=str(payload.get("verdict", "")).strip(),
        )
