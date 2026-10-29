"""Provider contract shared by every AI backend (OpenAI, Azure OpenAI, Anthropic, Gemini...).

Why it exists: agents and routes talk to ``AIProvider`` only. Supporting a new vendor
means writing one subclass and registering it in ``registry.py``; neither the agents,
the settings API nor the frontend change, because the model list, the presets and the
"is it configured" check are all answered by the provider itself.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass


class ProviderError(RuntimeError):
    """The provider was reachable but the request failed."""


class NotConfiguredError(ProviderError):
    """Credentials are missing, or the provider is not implemented yet."""


@dataclass(frozen=True)
class CompletionRequest:
    system_prompt: str
    user_prompt: str
    model: str
    temperature: float
    max_tokens: int


@dataclass(frozen=True)
class CompletionResult:
    text: str
    input_tokens: int | None = None
    output_tokens: int | None = None


class AIProvider(ABC):
    name: str  # stable identifier stored in the settings (e.g. "openai")
    label: str  # human-readable name shown in the UI
    available: bool = True  # False for placeholders that are not implemented yet
    default_model: str = ""
    # Model used by each quality preset unless the user overrides it in the settings.
    default_presets: dict[str, str] = {}

    @abstractmethod
    def is_configured(self) -> bool:
        """True when credentials are present and a call can be attempted."""

    @abstractmethod
    def list_models(self) -> list[str]:
        """Model ids currently offered by the vendor, retrieved dynamically."""

    @abstractmethod
    def complete_json(self, request: CompletionRequest) -> CompletionResult:
        """Return the model's raw JSON text answer plus the token usage, when reported."""
