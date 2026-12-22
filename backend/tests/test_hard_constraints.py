import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agents.job_analysis_agent import JobAnalysisAgent  # noqa: E402
from services.hard_constraints import (  # noqa: E402
    MAX_CONSTRAINT_RISK,
    assess_constraints,
    constraint_risk,
    verdict_note,
)

DESCRIPTION = (
    "Senior platform role. Participate in on-call rotation. Authorization to work permanently in the "
    "United States is required. Travel up to 10% of the time. Some travel up to 40% for customer visits."
)


def _payload(items: list[dict]) -> str:
    import json

    return json.dumps({"is_job_description": True, "hard_constraints": items})


class HardConstraintTests(unittest.TestCase):
    def test_unquoted_or_unknown_constraints_are_dropped(self):
        raw = _payload(
            [
                {"category": "on_call", "evidence": "Participate in on-call rotation"},
                {"category": "night_shifts", "evidence": "Overnight shifts every month are mandatory"},
                {"category": "teleportation", "evidence": "Participate in on-call rotation"},
            ]
        )
        found = JobAnalysisAgent.parse(raw, DESCRIPTION).hard_constraints
        self.assertEqual([c["category"] for c in found], ["on_call"])
        self.assertEqual(found[0]["evidence"], "Participate in on-call rotation")

    def test_penalties_and_cap(self):
        constraints = assess_constraints(
            [
                {"category": "on_call", "evidence": "q"},
                {"category": "work_authorization", "evidence": "q", "region": "United States"},
                {"category": "security_clearance", "evidence": "q", "region": "United States"},
                {"category": "relocation", "evidence": "q"},
            ]
        )
        self.assertEqual(sum(c.penalty for c in constraints), 4 + 8 + 8 + 6)
        self.assertEqual(constraint_risk(constraints), MAX_CONSTRAINT_RISK)
        self.assertEqual(constraints[1].severity, "blocking")

    def test_authorization_for_an_open_region_is_not_penalised(self):
        constraints = assess_constraints(
            [{"category": "work_authorization", "evidence": "q", "region": "European Union"}]
        )
        self.assertEqual(constraint_risk(constraints), 0)
        self.assertEqual(constraints[0].severity, "verify")

    def test_light_travel_and_duplicates_are_ignored(self):
        constraints = assess_constraints(
            [
                {"category": "travel", "evidence": "q", "value": 10},
                {"category": "travel", "evidence": "q", "value": 40},
                {"category": "travel", "evidence": "q", "value": 50},
            ]
        )
        self.assertEqual([c.value for c in constraints], [40])

    def test_office_attendance_and_language_are_listed_without_penalty(self):
        constraints = assess_constraints(
            [{"category": "office_attendance", "evidence": "q"}, {"category": "language", "evidence": "q"}]
        )
        self.assertEqual(len(constraints), 2)
        self.assertEqual(constraint_risk(constraints), 0)

    def test_verdict_note(self):
        self.assertEqual(verdict_note([]), "")
        note = verdict_note(assess_constraints([{"category": "on_call", "evidence": "q"}]))
        self.assertIn("on-call requirement", note)
        self.assertIn("-4", note)
        self.assertIn("verify eligibility and willingness", note)


if __name__ == "__main__":
    unittest.main()
