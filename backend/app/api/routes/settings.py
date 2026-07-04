"""
api/routes/settings.py

Endpoints REST pour le panneau de paramètres de l'application
(taille du modèle Whisper, device, chemin du modèle GGUF llama.cpp...).
"""

from __future__ import annotations

from fastapi import APIRouter

from app.services.user_settings_service import UserSettingsService
from app.api.schemas import AppSettingsIn, AppSettingsOut

router = APIRouter(prefix="/api/settings", tags=["settings"])

_settings_service = UserSettingsService()


@router.get("", response_model=AppSettingsOut)
def get_settings_endpoint() -> AppSettingsOut:
    effective = _settings_service.get_effective_settings()
    return AppSettingsOut(**effective)


@router.put("", response_model=AppSettingsOut)
def update_settings_endpoint(payload: AppSettingsIn) -> AppSettingsOut:
    _settings_service.save_overrides(payload.model_dump(exclude_none=True))
    effective = _settings_service.get_effective_settings()
    return AppSettingsOut(**effective)
