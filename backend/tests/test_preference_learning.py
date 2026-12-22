"""Run from backend/: python -m unittest discover -s tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from models.job_opportunity import ContentType, JobOpportunity  # noqa: E402
from services.preference_learning_service import (  # noqa: E402
    GENERIC_TOKENS,
    job_features,
    resolve_work_mode,
)


def _job(title="Principal Engineer AI Platform Architecture", location="Portugal", content=None):
    return JobOpportunity(
        job_id="1", source="test", title=title, company="Acme", location=location,
        email_content=content, content_type=ContentType.JOB_DESCRIPTION if content else ContentType.JOB_LIST,
    )


class PreferenceFeatureTests(unittest.TestCase):
    def test_remote_feature_uses_resolved_work_mode(self):
        job = _job(content="Intro.\nLocation: Remote\nLanguage: English")
        mode = resolve_work_mode(job)
        self.assertEqual(mode, "remote")
        self.assertIn(("remote", "remote"), job_features(job, mode))
        self.assertNotIn(("remote", "onsite"), job_features(job, mode))

    def test_unknown_mode_is_not_guessed_as_onsite(self):
        job = _job()
        self.assertEqual(resolve_work_mode(job), "unknown_work_mode")
        self.assertFalse([f for f in job_features(job, "unknown_work_mode") if f[0] == "remote"])
        self.assertFalse([f for f in job_features(job) if f[0] == "remote"])

    def test_generic_tokens_are_not_learned(self):
        tokens = {value for kind, value in job_features(_job("Senior Staff Lead Developer Engineer Principal Platform")) if kind == "token"}
        self.assertEqual(tokens, {"platform"})
        self.assertFalse(tokens & GENERIC_TOKENS)


if __name__ == "__main__":
    unittest.main()
