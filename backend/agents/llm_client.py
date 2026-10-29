"""LLM access for agents: they depend on ``LLMClient`` only, never on a vendor SDK.

Why it exists: ``ConfiguredLLMClient`` reads the AI configuration saved in Settings → AI
(provider, model or preset, temperature, max tokens) on every call and forwards the
request to the matching ``AIProvider`` (see ``ai/providers``). Changing model or vendor
is therefore a settings change, effective immediately, with no agent changes.
"""
from typing import Protocol

from ai.providers import CompletionRequest, NotConfiguredError, get_provider
from repositories.ai_settings_repository import AISettingsRepository
from services.ai_settings_service import AISettingsService

__all__ = ["LLMClient", "NotConfiguredError", "ConfiguredLLMClient", "build_llm_client", "ai_configured"]


class LLMClient(Protocol):
    model: str  # model used by the latest call (stored with each evaluation)

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        """Return the raw JSON text answer of the model."""


class ConfiguredLLMClient:
    def __init__(self, settings: AISettingsService) -> None:
        self.settings = settings
        self.model = settings.resolve().model

    def complete_json(self, system_prompt: str, user_prompt: str) -> str:
        config = self.settings.resolve()  # always the currently saved selection
        self.model = config.model
        return get_provider(config.provider).complete_json(
            CompletionRequest(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=config.model,
                temperature=config.temperature,
                max_tokens=config.max_tokens,
            )
        )


def _settings_service() -> AISettingsService:
    return AISettingsService(AISettingsRepository())


def ai_configured() -> bool:
    return _settings_service().is_configured()


def build_llm_client() -> LLMClient:
    return ConfiguredLLMClient(_settings_service())
