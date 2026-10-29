"""Builds JobEvaluatorAgent input (job + profile + feedback) from stored data.

Why it exists: keeps data gathering out of both the agent (pure LLM logic) and
the routes. ``evaluate_description`` backs the "Evaluate with AI" box of the job
detail page: it evaluates the description the user pasted and stores the result,
which the ranking then uses instead of the heuristic score. The description
otherwise comes from the email only when it was classified as a real
JOB_DESCRIPTION (newsletters contain no description).
"""
from agents.job_evaluator import (
    INSUFFICIENT,
    MIN_DESCRIPTION_CHARS,
    JobEvaluation,
    JobEvaluationInput,
    JobEvaluatorAgent,
)
from agents.trace_context import trace_run
from models.job_opportunity import ContentType
from models.stored_evaluation import StoredEvaluation
from repositories.evaluation_repository import EvaluationRepository
from repositories.job_repository import JobRepository
from services.candidate_context_service import CandidateContextService


class EvaluationRejected(ValueError):
    """The pasted text cannot be evaluated (too short / not a job description)."""


class JobEvaluationService:
    def __init__(
        self,
        agent: JobEvaluatorAgent,
        job_repository: JobRepository,
        context_service: CandidateContextService,
        evaluation_repository: EvaluationRepository,
    ) -> None:
        self.agent = agent
        self.job_repository = job_repository
        self.context_service = context_service
        self.evaluation_repository = evaluation_repository

    def build_input(self, job_id: str, description: str | None = None) -> JobEvaluationInput:
        job = self.job_repository.get_by_job_id(job_id)
        if job is None:
            raise KeyError(f"Job not found: {job_id}")
        if description is None:
            description = (
                job.email_content if job.content_type == ContentType.JOB_DESCRIPTION else None
            )
        return JobEvaluationInput(
            title=job.title,
            company=job.company,
            location=job.location,
            job_description=description,
            context=self.context_service.build_candidate_context(exclude_job_id=job_id),
        )

    def evaluate(self, job_id: str) -> JobEvaluation:
        return self.agent.evaluate(self.build_input(job_id))

    def evaluate_description(self, job_id: str, description: str) -> StoredEvaluation:
        """Evaluates a description pasted by the user and stores the result.

        Raises ``EvaluationRejected`` when the text is too short or the model says
        it is not a real job description (nothing is stored in that case), and
        ``KeyError`` for an unknown job.
        """
        description = description.strip()
        if len(description) < MIN_DESCRIPTION_CHARS:
            raise EvaluationRejected(
                f"The description is too short (minimum {MIN_DESCRIPTION_CHARS} characters)."
            )
        input_data = self.build_input(job_id, description)
        with trace_run(str(job_id)) as run:
            result = self.agent.evaluate(input_data)
        if result.recommendation == INSUFFICIENT:
            raise EvaluationRejected(
                "The text does not look like a real job description, so it was not scored."
            )
        return self.evaluation_repository.save(
            StoredEvaluation(
                job_id=str(job_id),
                description=description,
                evaluated_at=self.evaluation_repository.now(),
                evaluation_id=run.evaluation_id,
                model=getattr(self.agent.client, "model", "") or "",
                **result.model_dump(),
            )
        )
