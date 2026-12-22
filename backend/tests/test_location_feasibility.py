"""Run from backend/: python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.location_feasibility import assess_location  # noqa: E402


def _assess(field_line: str, location: str = "Portugal"):
    description = f"We are growing.\n{field_line}Language: English\nRequirements: many."
    return assess_location(location, "Principal Engineer", description)


class ExplicitWorkModeFieldTests(unittest.TestCase):
    def test_location_remote_beats_listed_country(self):
        for location in ("Portugal", "Spain", "Germany"):
            result = _assess("Location: Remote\n", location)
            self.assertEqual(result.work_mode, "remote", location)
            self.assertGreaterEqual(result.score, 50, location)
            self.assertEqual(result.work_mode_evidence, "Location: Remote")
            self.assertEqual(result.work_mode_source, "Description field")
            self.assertIn('Description field: "Location: Remote"', result.evidence)

    def test_location_remote_glued_to_next_field(self):
        result = assess_location("Portugal", "Engineer", "Location: RemoteLanguage: English")
        self.assertEqual(result.work_mode, "remote")

    def test_other_remote_fields(self):
        for line in ("Work mode: Remote\n", "Modality: Remote\n", "Remote position\n", "Remote role\n"):
            result = _assess(line)
            self.assertEqual(result.work_mode, "remote", line)
            self.assertEqual(result.work_mode_source, "Description field", line)

    def test_location_hybrid(self):
        result = _assess("Location: Hybrid\n")
        self.assertEqual(result.work_mode, "hybrid")
        self.assertEqual(result.confidence, "high")
        self.assertEqual(result.work_mode_evidence, "Location: Hybrid")

    def test_location_onsite(self):
        for line in ("Location: Onsite\n", "Location: On-site\n"):
            result = _assess(line)
            self.assertEqual(result.work_mode, "onsite", line)
            self.assertEqual(result.confidence, "high")

    def test_negated_field_is_ignored(self):
        result = assess_location("Portugal", "Engineer", "This is not a remote position.")
        self.assertEqual(result.work_mode, "unknown_work_mode")

    def test_no_field_keeps_unknown_mode(self):
        result = assess_location("Portugal", "Engineer", "Great team, great culture.")
        self.assertEqual(result.work_mode, "unknown_work_mode")


class HybridNeedsWorkModeEvidenceTests(unittest.TestCase):
    def _mode(self, text: str, location: str = "Seattle") -> str:
        return assess_location(location, "Principal Engineer", text).work_mode

    def test_technical_hybrid_is_not_a_work_mode(self):
        for text in (
            "Background in event-driven, batch, hybrid processing, or service-oriented platform architectures.",
            "Experience with hybrid architecture.",
            "Hybrid storage and hybrid cloud platforms.",
            "You will design a hybrid platform and a hybrid data model.",
            "Support hybrid execution of workloads.",
        ):
            self.assertEqual(self._mode(text), "unknown_work_mode", text)

    def test_positive_hybrid_evidence(self):
        for text in (
            "This is a hybrid work environment.",
            "Hybrid role based in Seattle.",
            "Hybrid position.",
            "We offer a hybrid schedule.",
            "Hybrid working is available.",
            "A hybrid workplace.",
            "Our office follows a hybrid model with flexible attendance.",
            "This role is hybrid.",
            "Modalidad híbrida.",
        ):
            self.assertEqual(self._mode(text), "hybrid", text)

    def test_days_in_office_still_hybrid(self):
        self.assertEqual(self._mode("You will work 3 days in the office per week."), "hybrid")

    def test_listed_hybrid_still_applies(self):
        self.assertEqual(self._mode("Great team.", "Seattle (Hybrid)"), "hybrid")


if __name__ == "__main__":
    unittest.main()
