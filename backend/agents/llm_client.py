"""LLM access for agents: they depend on ``LLMClient`` only, never on a vendor SDK.

Why it exists: ``ConfiguredLLMClient`` reads the AI configuration saved in Settings → AI
(provider, model or preset, temperature, max tokens) on every call and forwards the
request to the matching ``AIProvider`` (see ``ai/providers``). Changing model or vendor
is therefore a settings change, effective immediately, with no agent changes.

Every call is also recorded as an evaluation trace (prompts, raw answer, tokens, duration,
errors) under the current ``trace_run``; agents then ``annotate`` the call with what they
parsed from the answer. Tracing is best-effort and never breaks the call.
"""
import time
from datetime import datetime
from typing import Protocol

from agents.trace_context import current_run, new_evaluation_id
from ai.providers import CompletionRequest, NotConfiguredError, get_provider
from models.evaluation_trace import TraceRecord
from repositories.ai_settings_repository import AISettingsRepository
from repositories.evaluation_trace_repository import (
    DiagnosticsSettingsRepository,
    EvaluationTraceRepository,
)
from repositories.job_repository import JobRepository
from services.ai_settings_service import AISettingsService
from services.evaluation_trace_service import EvaluationTraceService

__all__ = ["LLMClient", "NotConfiguredError", "ConfiguredLLMClient", "build_llm_client", "ai_configured"]


class LLMClient(Protocol):
    model: str  # model used by the latest call (stored with each evaluation)

    def complete_json(
        self, system_prompt: str, user_prompt: str, *, stage: str = "", raw_input: str = ""
    ) -> str:
        """Return the raw JSON text answer of the model.

        ``stage`` names the pipeline step and ``raw_input`` is its source data before it was
        wrapped into the prompt; both only enrich the trace.
        """

    def annotate(self, parsed: dict | list | None = None, error: str | None = None) -> None:
        """Attach the parsed result (or the parsing error) to the latest call's trace."""


class ConfiguredLLMClient:
    def __init__(self, settings: AISettingsService, traces: EvaluationTraceService | None = None) -> None:
        self.settings = settings
        self.traces = traces
        self.model = settings.resolve().model
        self._last_trace_id: int | None = None

    def complete_json(
        self, system_prompt: str, user_prompt: str, *, stage: str = "", raw_input: str = ""
    ) -> str:
        config = self.settings.resolve()  # always the currently saved selection
        self.model = config.model
        run = current_run()
        started = time.perf_counter()
        result, error = None, None
        try:
            result = get_provider(config.provider).complete_json(
                CompletionRequest(
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    model=config.model,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                )
            )
            return result.text
        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"
            raise
        finally:
            self._record(
                TraceRecord(
                    evaluation_id=run.evaluation_id if run else new_evaluation_id(),
                    job_id=run.job_id if run else None,
                    stage=stage,
                    timestamp=datetime.now().astimezone().isoformat(),
                    provider=config.provider,
                    model=config.model,
                    system_prompt=system_prompt,
                    user_prompt=user_prompt,
                    raw_input=raw_input,
                    raw_output=result.text if result else "",
                    input_tokens=result.input_tokens if result else None,
                    output_tokens=result.output_tokens if result else None,
                    duration_ms=round((time.perf_counter() - started) * 1000),
                    success=error is None,
                    error_message=error,
                )
            )

    def _record(self, trace: TraceRecord) -> None:
        self._last_trace_id = self.traces.record(trace) if self.traces else None

    def annotate(self, parsed: dict | list | None = None, error: str | None = None) -> None:
        if self.traces:
            self.traces.annotate(self._last_trace_id, parsed, error)


def _settings_service() -> AISettingsService:
    return AISettingsService(AISettingsRepository())


def build_trace_service() -> EvaluationTraceService:
    return EvaluationTraceService(
        EvaluationTraceRepository(), DiagnosticsSettingsRepository(), JobRepository()
    )


def ai_configured() -> bool:
    return _settings_service().is_configured()


def build_llm_client() -> LLMClient:
    return ConfiguredLLMClient(_settings_service(), build_trace_service())
