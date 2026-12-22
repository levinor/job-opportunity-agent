import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agents.career_coach_agent import CareerCoachAgent  # noqa: E402
from models.evaluation_pipeline import FIT_DIMENSIONS  # noqa: E402


def _coach_json(reasoning: dict) -> str:
    return json.dumps(
        {
            "reasoning": reasoning,
            "dimension_scores": {name: 50 for name in FIT_DIMENSIONS},
            "match_score": 60,
            "recommendation": "Lateral Move",
        }
    )


class LeverageAssessmentTests(unittest.TestCase):
    def test_category_label_and_evidence_are_parsed(self):
        output = CareerCoachAgent.parse(
            _coach_json(
                {
                    "leverage_assessment": {
                        "category": "c",
                        "reasoning": "Owns platform direction across teams.",
                        "evidence_for_influence": ["Define the technical roadmap"],
                        "evidence_for_implementation": [],
                        "dominant_effect": "organizational_influence",
                        "career_direction": "Principal Architect",
                    },
                    "career_path_alignment": {"strong_alignment": ["Multi-team influence"]},
                }
            )
        )
        leverage = output.reasoning.leverage_assessment
        self.assertEqual(leverage.category, "C")
        self.assertTrue(leverage.category_label)
        self.assertEqual(leverage.evidence_for_influence, ["Define the technical roadmap"])
        self.assertEqual(leverage.dominant_effect, "organizational_influence")
        self.assertEqual(output.reasoning.career_path_alignment.strong_alignment, ["Multi-team influence"])

    def test_invalid_category_is_left_empty(self):
        output = CareerCoachAgent.parse(_coach_json({"leverage_assessment": {"category": "Z"}}))
        self.assertEqual(output.reasoning.leverage_assessment.category, "")
        self.assertEqual(output.reasoning.leverage_assessment.category_label, "")

    def test_missing_section_does_not_break_old_outputs(self):
        output = CareerCoachAgent.parse(_coach_json({}))
        self.assertEqual(output.reasoning.leverage_assessment.category, "")


if __name__ == "__main__":
    unittest.main()
