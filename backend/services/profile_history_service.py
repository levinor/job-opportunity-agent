"""Evaluation history: liked/disliked offers and the application funnel.

Why it exists: the Profile "History" card shows how the user's search is going
and gives future agents a quantitative view of past behaviour. Funnel counts
use the stage history, so a job that reached an interview and was later
rejected still counts as an interview reached.
"""
from collections import Counter
from datetime import date, datetime, timedelta

from pydantic import BaseModel

from models.job_feedback import Feedback
from models.pipeline import PipelineStage
from repositories.feedback_repository import FeedbackRepository
from repositories.pipeline_repository import PipelineRepository

WEEKS = 12
APPLIED = {
    PipelineStage.APPLIED, PipelineStage.FIRST_INTERVIEW, PipelineStage.TECHNICAL_INTERVIEW,
    PipelineStage.FINAL_INTERVIEW, PipelineStage.OFFER, PipelineStage.ACCEPTED,
}
INTERVIEW = {
    PipelineStage.FIRST_INTERVIEW, PipelineStage.TECHNICAL_INTERVIEW,
    PipelineStage.FINAL_INTERVIEW, PipelineStage.OFFER, PipelineStage.ACCEPTED,
}
OFFER = {PipelineStage.OFFER, PipelineStage.ACCEPTED}


class WeeklyFeedback(BaseModel):
    week: str  # ISO date of the Monday
    liked: int
    disliked: int


class EvaluationHistory(BaseModel):
    offers_liked: int
    offers_disliked: int
    applications_sent: int
    interviews_reached: int
    offers_received: int
    weekly_feedback: list[WeeklyFeedback]


class ProfileHistoryService:
    def __init__(self, feedback_repository: FeedbackRepository, pipeline_repository: PipelineRepository) -> None:
        self.feedback_repository = feedback_repository
        self.pipeline_repository = pipeline_repository

    def history(self) -> EvaluationHistory:
        entries = self.feedback_repository.get_all()
        reached: dict[str, set[PipelineStage]] = {}
        for job_id, (stage, _) in self.pipeline_repository.get_all_stages().items():
            reached.setdefault(job_id, set()).add(stage)
        for change in self.pipeline_repository.get_all_history():
            reached.setdefault(change.job_id, set()).add(change.to_stage)

        def count(stages: set[PipelineStage]) -> int:
            return sum(1 for seen in reached.values() if seen & stages)

        return EvaluationHistory(
            offers_liked=sum(1 for f in entries.values() if f == Feedback.INTERESTING),
            offers_disliked=sum(1 for f in entries.values() if f == Feedback.NOT_INTERESTING),
            applications_sent=count(APPLIED),
            interviews_reached=count(INTERVIEW),
            offers_received=count(OFFER),
            weekly_feedback=self._weekly(),
        )

    def _weekly(self) -> list[WeeklyFeedback]:
        monday = date.today() - timedelta(days=date.today().weekday())
        weeks = [monday - timedelta(weeks=n) for n in range(WEEKS - 1, -1, -1)]
        liked: Counter = Counter()
        disliked: Counter = Counter()
        for row in self.feedback_repository.get_recent(100_000):
            try:
                day = datetime.fromisoformat(row["timestamp"]).date()
            except (TypeError, ValueError):
                continue
            week = day - timedelta(days=day.weekday())
            (liked if row["feedback"] == Feedback.INTERESTING.value else disliked)[week] += 1
        return [WeeklyFeedback(week=w.isoformat(), liked=liked[w], disliked=disliked[w]) for w in weeks]
