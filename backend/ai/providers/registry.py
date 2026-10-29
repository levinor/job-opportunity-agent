"""Registry of the known providers: the only place that lists them.

Adding Gemini (or anything else) = write the class and add it to ``_PROVIDERS``.
"""
from ai.providers.base import AIProvider
from ai.providers.future_providers import FutureAnthropicProvider, FutureAzureProvider
from ai.providers.openai_provider import OpenAIProvider

_PROVIDERS: dict[str, AIProvider] = {
    provider.name: provider
    for provider in (OpenAIProvider(), FutureAzureProvider(), FutureAnthropicProvider())
}


def list_providers() -> list[AIProvider]:
    return list(_PROVIDERS.values())


def get_provider(name: str) -> AIProvider:
    """Raises ``KeyError`` for an unknown provider name."""
    return _PROVIDERS[name]
