"""OpenAI (api.openai.com) provider. Reads OPENAI_API_KEY from the environment / .env."""
import os

from ai.providers.base import (
    AIProvider,
    CompletionRequest,
    CompletionResult,
    NotConfiguredError,
    ProviderError,
)

# Ids that are not chat models and would only clutter the dropdown.
_EXCLUDED = (
    "embedding", "whisper", "tts", "audio", "realtime", "transcribe", "moderation",
    "image", "dall-e", "search", "instruct", "davinci", "babbage", "codex", "computer-use",
)
_CHAT_PREFIXES = ("gpt-", "chatgpt-", "o1", "o3", "o4")


class OpenAIProvider(AIProvider):
    name = "openai"
    label = "OpenAI"
    default_presets = {"cheap": "gpt-4o-mini", "balanced": "gpt-4o", "premium": "gpt-5"}

    @property
    def default_model(self) -> str:  # type: ignore[override]
        return os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def is_configured(self) -> bool:
        return bool(os.getenv("OPENAI_API_KEY"))

    def _client(self):
        if not self.is_configured():
            raise NotConfiguredError("Set OPENAI_API_KEY in .env and restart.")
        from openai import OpenAI  # imported lazily: only needed when enabled

        return OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

    def list_models(self) -> list[str]:
        try:
            ids = [model.id for model in self._client().models.list()]
        except NotConfiguredError:
            raise
        except Exception as error:
            raise ProviderError(f"Could not list OpenAI models ({type(error).__name__}): {error}") from None
        return sorted(
            id_
            for id_ in ids
            if id_.startswith(_CHAT_PREFIXES) and not any(word in id_ for word in _EXCLUDED)
        )

    def complete_json(self, request: CompletionRequest) -> CompletionResult:
        from openai import BadRequestError

        client = self._client()
        arguments = {
            "model": request.model,
            "response_format": {"type": "json_object"},
            # Accepted by every current chat model, unlike the legacy max_tokens.
            "max_completion_tokens": request.max_tokens,
            "temperature": request.temperature,
            "messages": [
                {"role": "system", "content": request.system_prompt},
                {"role": "user", "content": request.user_prompt},
            ],
        }
        try:
            response = client.chat.completions.create(**arguments)
        except BadRequestError as error:
            # Reasoning models (gpt-5, o-series) only accept their default temperature.
            if "temperature" not in str(error).lower():
                raise
            del arguments["temperature"]
            response = client.chat.completions.create(**arguments)
        content = response.choices[0].message.content
        usage = response.usage
        if not content:
            raise ProviderError(
                "The model returned an empty answer; if it is a reasoning model, raise max_tokens in Settings → AI."
            )
        return CompletionResult(
            text=content,
            input_tokens=getattr(usage, "prompt_tokens", None),
            output_tokens=getattr(usage, "completion_tokens", None),
        )
