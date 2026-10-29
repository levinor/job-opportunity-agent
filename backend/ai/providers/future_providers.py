"""Placeholders for providers that will be added later (Azure OpenAI, Anthropic, Gemini).

Why they exist: they prove the abstraction and show up (disabled) in Settings → AI.
To implement one: fill in the three methods, set ``available = True`` and
``default_presets``; the UI and the agents need no change.
"""
from ai.providers.base import AIProvider, CompletionRequest, CompletionResult, NotConfiguredError


class _FutureProvider(AIProvider):
    available = False

    def is_configured(self) -> bool:
        return False

    def list_models(self) -> list[str]:
        raise NotConfiguredError(f"The {self.label} provider is not implemented yet.")

    def complete_json(self, request: CompletionRequest) -> CompletionResult:
        raise NotConfiguredError(f"The {self.label} provider is not implemented yet.")


class FutureAzureProvider(_FutureProvider):
    # Future: AZURE_OPENAI_ENDPOINT / _API_KEY; "models" are deployments, not model ids.
    name = "azure"
    label = "Azure OpenAI (coming soon)"


class FutureAnthropicProvider(_FutureProvider):
    # Future: ANTHROPIC_API_KEY, Claude models.
    name = "anthropic"
    label = "Anthropic (coming soon)"
