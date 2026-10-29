"""build_candidate_context(): the single input object for the AI agents.

Why it exists: every agent (job evaluator today, career coach / CV advisor
later) needs the same picture of the candidate: CV, story, priorities,
direction, target roles, learned inferences and past feedback. Building it in
one place keeps prompts free of data-gathering and lets the context evolve
without touching agents or routes.
"""
from models.candidate_context import CandidateContext, FeedbackExample
from models.candidate_profile import PRIORITIES
from models.job_feedback import Feedback, Reason, reason_label
from repositories.feedback_repository import FeedbackRepository
from repositories.job_repository import JobRepository
from repositories.profile_repository import ProfileRepository
from services.learning_profile_service import LearningProfileService
from services.profile_completeness import compute_completeness

MAX_EXAMPLES = 40


class CandidateContextService:
    def __init__(
        self,
        profile_repository: ProfileRepository,
        feedback_repository: FeedbackRepository,
        job_repository: JobRepository,
        learning_profile: LearningProfileService,
    ) -> None:
        self.profile_repository = profile_repository
        self.feedback_repository = feedback_repository
        self.job_repository = job_repository
        self.learning_profile = learning_profile

    def build_candidate_context(self, exclude_job_id: str | None = None) -> CandidateContext:
        profile = self.profile_repository.get()
        completeness = compute_completeness(profile)
        jobs = {str(job.job_id): job for job in self.job_repository.get_all_jobs()}
        examples = []
        for row in self.feedback_repository.get_recent(MAX_EXAMPLES + 1):
            rated = jobs.get(row["job_id"])
            if rated is None or row["job_id"] == str(exclude_job_id):
                continue
            feedback = Feedback(row["feedback"])
            examples.append(
                FeedbackExample(
                    title=rated.title,
                    company=rated.company,
                    feedback=feedback.value,
                    reasons=[reason_label(Reason(r), feedback) for r in row["reasons"]],
                )
            )
        priorities = sorted(
            ((PRIORITIES[key], weight) for key, weight in profile.priorities.items()),
            key=lambda item: -item[1],
        )
        return CandidateContext(
            cv=profile.cv_text.strip(),
            professional_story=profile.professional_story,
            current_position=profile.current_position,
            desired_roles=profile.desired_roles,
            target_role=profile.target_role,
            career_goals=profile.career_goals,
            growth_expectations=profile.growth_expectations,
            career_priorities=priorities,
            career_direction=profile.career_direction,
            preferred_responsibilities=profile.preferred_responsibilities,
            preferred_company_types=profile.preferred_company_types,
            preferred_work_style=profile.preferred_work_style,
            preferred_locations=profile.preferred_locations,
            company_preferences=profile.company_preferences,
            hard_red_flags=profile.hard_red_flags,
            soft_red_flags=profile.soft_red_flags,
            compensation=profile.compensation,
            learning_profile=[i.text for i in self.learning_profile.status().inferences],
            historical_feedback=examples[:MAX_EXAMPLES],
            completeness_percent=completeness.percent,
            missing_important=completeness.missing_important,
        )
