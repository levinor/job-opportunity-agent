"""Persistent AI configuration chosen in Settings → AI.

Why it exists: the provider, model and sampling parameters are user choices that must
survive restarts and be read by every agent at call time (not frozen in env vars).
"""
from pydantic import BaseModel, Field, field_validator

PRESETS = ("cheap", "balanced", "premium")


class AISettings(BaseModel):
    provider: str = "openai"
    # Manual model id; used when no preset is selected (advanced override).
    model: str = ""
    # "cheap" | "balanced" | "premium", or None to use ``model`` directly.
    preset: str | None = None
    temperature: float = Field(default=0.2, ge=0, le=2)
    max_tokens: int = Field(default=4000, ge=256, le=64000)
    # User overrides of the preset → model mapping, per provider.
    presets: dict[str, dict[str, str]] = Field(default_factory=dict)

    @field_validator("preset")
    @classmethod
    def _known_preset(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return None
        if value not in PRESETS:
            raise ValueError(f"preset must be one of {', '.join(PRESETS)}")
        return value


class ResolvedAIConfig(BaseModel):
    """What an agent actually uses for a call: the preset already mapped to a model."""

    provider: str
    model: str
    preset: str | None
    temperature: float
    max_tokens: int
