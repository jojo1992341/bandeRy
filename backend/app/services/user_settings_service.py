"""
services/user_settings_service.py

Persiste les paramètres modifiables par l'utilisateur via le panneau de
paramètres du frontend (taille du modèle Whisper, device, chemin du
modèle GGUF local...). Stocké dans un simple fichier JSON local — ces
réglages sont peu nombreux et modifiés rarement, un fichier suffit
largement (pas besoin d'une table SQL dédiée).

Ces valeurs surchargent les défauts issus de l'environnement (.env) au
démarrage de l'application.
"""

from __future__ import annotations

import json
from pathlib import Path

from app.core.config import get_settings

_ALLOWED_KEYS = {"whisper_model_size", "whisper_device", "llama_cpp_model_path"}


class UserSettingsService:
    """Lit/écrit les surcharges de paramètres utilisateur en JSON local."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._path: Path = self._settings.data_dir / "user_settings.json"

    def load_overrides(self) -> dict:
        if not self._path.exists():
            return {}
        try:
            return json.loads(self._path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def save_overrides(self, updates: dict) -> dict:
        current = self.load_overrides()
        for key, value in updates.items():
            if key in _ALLOWED_KEYS and value is not None:
                current[key] = value
        self._path.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")
        return current

    def get_effective_settings(self) -> dict:
        """Retourne les paramètres effectifs : défauts .env + surcharges utilisateur."""
        overrides = self.load_overrides()
        return {
            "whisper_model_size": overrides.get("whisper_model_size", self._settings.whisper_model_size),
            "whisper_device": overrides.get("whisper_device", self._settings.whisper_device),
            "whisper_compute_type": self._settings.whisper_compute_type,
            "llama_cpp_model_path": overrides.get("llama_cpp_model_path", self._settings.llama_cpp_model_path),
            "llama_cpp_n_ctx": self._settings.llama_cpp_n_ctx,
            "ffmpeg_binary": self._settings.ffmpeg_binary,
        }
