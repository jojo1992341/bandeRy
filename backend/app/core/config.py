"""
core/config.py

Configuration centrale de l'application Rythmo Studio.
Toutes les valeurs sont surchargeables via variables d'environnement (.env).
Aucun appel réseau distant : l'application est strictement locale.
"""

from __future__ import annotations

import os
from pathlib import Path
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Paramètres globaux de l'application, chargés depuis l'environnement."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_prefix="RYTHMO_",
        extra="ignore",
    )

    # --- Serveur ---
    host: str = Field(default="127.0.0.1", description="Adresse d'écoute du serveur")
    port: int = Field(default=8000, description="Port d'écoute du serveur")
    debug: bool = Field(default=True, description="Mode debug FastAPI")

    # --- Répertoires de données (100% local) ---
    base_dir: Path = Field(default=Path(__file__).resolve().parents[3])
    data_dir: Path | None = Field(default=None)  # calculé dans model_post_init
    projects_dir: Path | None = Field(default=None)
    media_dir: Path | None = Field(default=None)
    exports_dir: Path | None = Field(default=None)
    models_dir: Path | None = Field(default=None)

    # --- Base de données locale (SQLite) ---
    database_url: str = Field(default="")

    # --- Traitement média ---
    ffmpeg_binary: str = Field(default="ffmpeg", description="Chemin vers l'exécutable FFmpeg")
    ffprobe_binary: str = Field(default="ffprobe", description="Chemin vers l'exécutable FFprobe")

    # --- Reconnaissance vocale (locale) ---
    whisper_model_size: str = Field(default="medium", description="Taille du modèle Faster-Whisper")
    whisper_device: str = Field(default="auto", description="cpu | cuda | auto")
    whisper_compute_type: str = Field(default="int8", description="Type de calcul CTranslate2")

    # --- LLM local (llama.cpp uniquement) ---
    llama_cpp_model_path: str = Field(default="", description="Chemin local vers le modèle GGUF")
    llama_cpp_n_ctx: int = Field(default=4096)
    llama_cpp_n_threads: int = Field(default=os.cpu_count() or 4)

    # --- CORS (uniquement pour le frontend Electron local) ---
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "app://.",  # Electron packagé
        ]
    )

    def model_post_init(self, __context) -> None:
        # Calcule les chemins dérivés après le chargement des variables d'env.
        object.__setattr__(self, "data_dir", self.base_dir / "data")
        object.__setattr__(self, "projects_dir", self.data_dir / "projects")
        object.__setattr__(self, "media_dir", self.data_dir / "media")
        object.__setattr__(self, "exports_dir", self.data_dir / "exports")
        object.__setattr__(self, "models_dir", self.data_dir / "models")

        if not self.database_url:
            db_path = self.data_dir / "rythmo.db"
            object.__setattr__(self, "database_url", f"sqlite:///{db_path}")

        for d in (self.data_dir, self.projects_dir, self.media_dir, self.exports_dir, self.models_dir):
            d.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    """Retourne une instance unique (singleton) des paramètres."""
    return Settings()
