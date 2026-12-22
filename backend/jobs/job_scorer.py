"""Keyword score of a job title: the cheap first pass, before any AI evaluation."""
from models.job_opportunity import JobOpportunity

BASE_SCORE = 50

# Points for each keyword found in the title; they add up.
KEYWORD_POINTS: dict[str, int] = {
    # Closer to the target roles and stack
    "principal": 30,
    "staff": 30,
    "architect": 25,
    "architecture": 25,
    ".net": 10,
    "azure": 10,
    "cloud": 10,
    "software engineer": 5,
    "principal engineer": 10,
    "staff engineer": 10,
    # Further away
    "manager": -20,
    "director": -30,
    "sales": -50,
    "payroll": -50,
    "account": -30,
    "procurement": -40,
}
TECH_LEAD_POINTS = 20
LEAD_POINTS = 10


class JobScorer:
    def score(self, job: JobOpportunity) -> int:
        title = (job.title or "").lower()
        score = BASE_SCORE + sum(
            points for keyword, points in KEYWORD_POINTS.items() if keyword in title
        )
        if "tech lead" in title:
            score += TECH_LEAD_POINTS
        elif "lead" in title:
            score += LEAD_POINTS
        return max(0, min(score, 100))
