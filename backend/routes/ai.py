"""AI configuration endpoints (Settings → AI).

Why it exists: the frontend discovers providers, presets and models from here, so it
never hardcodes a vendor or model name. Provider specifics stay in ``ai/providers``.
"""
from fastapi import APIRouter, Depends, HTTPException

from ai.providers import NotConfiguredError, ProviderError, get_provider
from models.ai_settings import AISettings
from repositories.ai_settings_repository import AISettingsRepository
from services.ai_settings_service import AISettingsService, InvalidAISettings

router = APIRouter(prefix="/api/ai", tags=["ai"])


def get_ai_settings_service() -> AISettingsService:
    return AISettingsService(AISettingsRepository())


@router.get("/status")
def ai_status(service: AISettingsService = Depends(get_ai_settings_service)) -> dict[str, bool]:
    return {"configured": service.is_configured()}


@router.get("/settings")
def get_settings(service: AISettingsService = Depends(get_ai_settings_service)) -> dict:
    return service.overview()


@router.put("/settings")
def put_settings(
    body: AISettings, service: AISettingsService = Depends(get_ai_settings_service)
) -> dict:
    try:
        service.save(body)
    except InvalidAISettings as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    return service.overview()


@router.get("/models")
def list_models(
    provider: str | None = None, service: AISettingsService = Depends(get_ai_settings_service)
) -> dict:
    """Models offered right now by the provider (the selected one by default).

    Failures are reported in ``error`` with an empty list so the UI can still offer
    the manual override instead of breaking.
    """
    name = provider or service.get().provider
    try:
        instance = get_provider(name)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"Unknown provider '{name}'") from None
    try:
        return {"provider": name, "models": instance.list_models(), "error": None}
    except (NotConfiguredError, ProviderError) as error:
        return {"provider": name, "models": [], "error": str(error)}
