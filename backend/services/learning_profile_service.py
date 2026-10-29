"""Learning profile service: what the system has inferred about the user.

Why it exists: Profile shows (read-only) the preferences the system deduced from
the user's decisions. Today the inferences come from the heuristic pattern
detector; the store and API are ready for AI-written insights later.
The first read computes them lazily; the profile is flagged ``stale`` when new
decisions have arrived since, and the user can refresh it on demand.
"""
from models.learning_profile import LearningInference, LearningProfile, LearningProfileStatus
from repositories.feedback_repository import FeedbackRepository
from repositories.learning_profile_repository import LearningProfileRepository
from services.learning_patterns import detect_patterns
from services.preference_learning_service import PreferenceLearningService


class LearningProfileService:
    def __init__(
        self,
        repository: LearningProfileRepository,
        learning: PreferenceLearningService,
        feedback_repository: FeedbackRepository,
    ) -> None:
        self.repository = repository
        self.learning = learning
        self.feedback_repository = feedback_repository

    def _decisions(self) -> int:
        return len(self.feedback_repository.get_all())

    def refresh(self) -> LearningProfile:
        patterns = detect_patterns(self.learning.build_profile())
        return self.repository.save(
            LearningProfile(
                inferences=[
                    LearningInference(text=p.text, kind=p.kind, evidence=p.evidence)
                    for p in patterns
                ],
                based_on_decisions=self._decisions(),
            )
        )

    def status(self) -> LearningProfileStatus:
        stored = self.repository.get()
        current = self._decisions()
        if stored.updated_at is None and current > 0:
            stored = self.refresh()
        return LearningProfileStatus(
            **stored.model_dump(),
            current_decisions=current,
            stale=current != stored.based_on_decisions,
        )
