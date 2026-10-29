"""Records and serves evaluation traces, enforcing the retention settings.

Why it exists: it is the one place that decides what is stored for each LLM call and how long
it is kept. Recording must never break an evaluation, so every write failure is swallowed here;
diagnostics are best-effort, the evaluation is not.
"""
import logging

from models.evaluation_trace import (
    DiagnosticsSettings,
    RunDetail,
    RunPage,
    TraceRecord,
    TraceStats,
)
from repositories.evaluation_trace_repository import (
    DiagnosticsSettingsRepository,
    EvaluationTraceRepository,
)
from repositories.job_repository import JobRepository

logger = logging.getLogger(__name__)


class EvaluationTraceService:
    def __init__(
        self,
        traces: EvaluationTraceRepository,
        settings: DiagnosticsSettingsRepository,
        jobs: JobRepository | None = None,
    ) -> None:
        self.traces = traces
        self.settings = settings
        self.jobs = jobs

    # --- recording (called by the LLM client) -------------------------------------------
    def record(self, trace: TraceRecord) -> int | None:
        try:
            trace_id = self.traces.add(trace)
            settings = self.settings.get()
            if settings.auto_cleanup:
                self.traces.keep_last_runs(settings.keep_last)
            return trace_id
        except Exception:  # diagnostics must never break an evaluation
            logger.exception("Could not record the evaluation trace")
            return None

    def annotate(self, trace_id: int | None, parsed: dict | list | None, error: str | None) -> None:
        if trace_id is None:
            return
        try:
            self.traces.annotate(trace_id, parsed, error)
        except Exception:
            logger.exception("Could not annotate the evaluation trace")

    # --- diagnostics API ----------------------------------------------------------------
    def _with_title(self, summary):
        if self.jobs is not None and summary.job_id:
            job = self.jobs.get_by_job_id(summary.job_id)
            summary.job_title = job.title if job else None
        return summary

    def list_runs(self, limit: int, offset: int, only_failed: bool) -> RunPage:
        total, runs = self.traces.list_runs(limit, offset, only_failed)
        return RunPage(total=total, runs=[self._with_title(run) for run in runs])

    def get_run(self, evaluation_id: str) -> RunDetail | None:
        found = self.traces.get_run(evaluation_id)
        if found is None:
            return None
        summary, traces = found
        return RunDetail(summary=self._with_title(summary), traces=traces)

    def get_settings(self) -> DiagnosticsSettings:
        return self.settings.get()

    def save_settings(self, settings: DiagnosticsSettings) -> DiagnosticsSettings:
        saved = self.settings.save(settings)
        if saved.auto_cleanup:
            self.traces.keep_last_runs(saved.keep_last)
        return saved

    def cleanup(self) -> int:
        return self.traces.keep_last_runs(self.settings.get().keep_last)

    def clear(self) -> int:
        return self.traces.clear()

    def stats(self) -> TraceStats:
        return self.traces.stats()
