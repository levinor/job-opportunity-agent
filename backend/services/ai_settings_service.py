"""Reads, validates and resolves the AI configuration.

Why it exists: it is the single place that turns "provider + preset/model" into the
concrete model an agent must call, so presets stay configurable and providers stay
interchangeable. ``resolve()`` hits the database every time, which is what makes a
change in Settings → AI effective for the very next evaluation without a restart.
"""
from ai.providers import get_provider, list_providers
from models.ai_settings import PRESETS, AISettings, ResolvedAIConfig
from repositories.ai_settings_repository import AISettingsRepository


class InvalidAISettings(ValueError):
    pass


class AISettingsService:
    def __init__(self, repository: AISettingsRepository) -> None:
        self.repository = repository

    def get(self) -> AISettings:
        return self.repository.get()

    def preset_models(self, provider_name: str, settings: AISettings | None = None) -> dict[str, str]:
        """Preset → model for a provider: the vendor defaults overridden by the user's choices."""
        settings = settings or self.get()
        merged = dict(get_provider(provider_name).default_presets)
        merged.update(settings.presets.get(provider_name, {}))
        return {preset: merged[preset] for preset in PRESETS if merged.get(preset)}

    def resolve(self) -> ResolvedAIConfig:
        settings = self.get()
        provider = get_provider(settings.provider)
        model = (
            self.preset_models(settings.provider, settings).get(settings.preset or "")
            or settings.model
            or provider.default_model
        )
        return ResolvedAIConfig(
            provider=settings.provider,
            model=model,
            preset=settings.preset,
            temperature=settings.temperature,
            max_tokens=settings.max_tokens,
        )

    def save(self, settings: AISettings) -> AISettings:
        try:
            provider = get_provider(settings.provider)
        except KeyError:
            raise InvalidAISettings(f"Unknown provider '{settings.provider}'.") from None
        if not provider.available:
            raise InvalidAISettings(f"The {provider.label} provider is not available yet.")
        settings.model = settings.model.strip()
        # Keep only known presets with non-blank models.
        settings.presets = {
            name: {k: v.strip() for k, v in mapping.items() if k in PRESETS and v.strip()}
            for name, mapping in settings.presets.items()
        }
        if settings.preset is None and not settings.model:
            raise InvalidAISettings("Choose a quality preset or enter a model.")
        return self.repository.save(settings)

    def is_configured(self) -> bool:
        return get_provider(self.get().provider).is_configured()

    def overview(self) -> dict:
        """Everything the settings screen needs; the UI hardcodes no provider, preset or model."""
        settings = self.get()
        return {
            "settings": settings.model_dump(),
            "resolved": self.resolve().model_dump(),
            "presets": list(PRESETS),
            "providers": [
                {
                    "name": provider.name,
                    "label": provider.label,
                    "available": provider.available,
                    "configured": provider.is_configured(),
                    "preset_models": self.preset_models(provider.name, settings),
                    "default_preset_models": provider.default_presets,
                }
                for provider in list_providers()
            ],
        }
