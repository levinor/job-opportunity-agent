import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from jobs.job_scorer import JobScorer  # noqa: E402
from models.job_opportunity import JobOpportunity  # noqa: E402


class JobScorerTests(unittest.TestCase):
    def score(self, title):
        return JobScorer().score(JobOpportunity(job_id="job", source="jobs@example.com", title=title))

    def test_keywords_add_up_and_the_score_is_clamped(self):
        self.assertEqual(self.score("Developer"), 50)
        self.assertEqual(self.score("Cloud Developer"), 60)
        self.assertEqual(self.score("Principal Engineer"), 90)
        self.assertEqual(self.score("Principal Software Architect"), 100)
        self.assertEqual(self.score("Sales Director"), 0)

    def test_tech_lead_does_not_also_count_as_lead(self):
        self.assertEqual(self.score("Tech Lead"), 70)
        self.assertEqual(self.score("Lead Developer"), 60)


if __name__ == "__main__":
    unittest.main()
