"""Feedback Learning view: what the system has learned from Like / Dislike decisions."""
from models.job_feedback import Feedback, reason_label
from repositories.feedback_repository import FeedbackRepository
from repositories.job_repository import JobRepository
from services.learning_patterns import detect_patterns
from services.preference_learning_service import (
    HANDS_ON_FAMILIES,
    PreferenceLearningService,
    PreferenceProfile,
)


def _pairs(items: list[tuple[str, int]]) -> list[dict]:
    return [{"name": name, "count": count} for name, count in items]


class FeedbackLearningService:
    def __init__(
        self,
        learning: PreferenceLearningService,
        job_repository: JobRepository,
        feedback_repository: FeedbackRepository,
    ) -> None:
        self.learning = learning
        self.job_repository = job_repository
        self.feedback_repository = feedback_repository

    def summary(self) -> dict:
        profile = self.learning.build_profile()
        return {
            "metrics": {**self._metrics(profile), "avg_score_when_rated": self.calibration()},
            "patterns": [
                {"kind": p.kind, "text": p.text, "evidence": p.evidence}
                for p in detect_patterns(profile)
            ],
            "liked_titles": _pairs(profile.top_titles(profile.liked_jobs)),
            "rejected_titles": _pairs(profile.top_titles(profile.rejected_jobs)),
            "liked_companies": _pairs(profile.top_liked("company")),
            "rejected_companies": _pairs(profile.top_rejected("company")),
            "preferred_locations": _pairs(profile.top_liked("location")),
            "liked_reasons": _pairs(
                [(reason_label(r, Feedback.INTERESTING), n) for r, n in profile.top_reasons(False)]
            ),
            "rejected_reasons": _pairs(
                [(reason_label(r, Feedback.NOT_INTERESTING), n) for r, n in profile.top_reasons(True)]
            ),
            "role_families": [
                {"family": family, "liked": liked, "rejected": rejected}
                for family, liked, rejected in profile.family_distribution()
            ],
            "recent": self._recent(),
        }

    @staticmethod
    def _metrics(profile: PreferenceProfile) -> dict:
        families = profile.family_distribution()
        return {
            "total": profile.total_decisions,
            "interesting": profile.interesting_count,
            "rejected": profile.rejected_count,
            "accepted_pct": round(profile.accepted_pct),
            "rejected_pct": round(profile.rejected_pct),
            "remote_ratio_pct": round(100 * profile.remote_ratio),
            "hands_on_rejections": sum(
                rejected for name, _liked, rejected in families if name in HANDS_ON_FAMILIES
            ),
        }

    def _recent(self) -> list[dict]:
        titles = {str(job.job_id): job for job in self.job_repository.get_all_jobs()}
        recent = []
        for row in self.feedback_repository.get_recent(30):
            job = titles.get(row["job_id"])
            if job is None:
                continue
            recent.append({**row, "title": job.title, "company": job.company})
        return recent

    def calibration(self) -> dict:
        """Average score the jobs had when rated, per decision (needs the snapshot)."""
        sums: dict[str, list[int]] = {"INTERESTING": [], "NOT_INTERESTING": []}
        for row in self.feedback_repository.get_recent(100000):
            if row["score_when_rated"] is not None:
                sums[row["feedback"]].append(row["score_when_rated"])
        return {
            key: round(sum(values) / len(values)) if values else None
            for key, values in sums.items()
        }
