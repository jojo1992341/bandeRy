"""
main.py

Point d'entrée de l'application backend Rythmo Studio.
Sert exclusivement en local sur 127.0.0.1:8000 — aucune exposition externe.

Lancement :
    uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.infrastructure.database import init_db
from app.api.routes import projects, media, transcription, segments, rythmo_band, export, llm, settings, plugins


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Initialisation de la base SQLite locale au démarrage.
    init_db()
    yield


def create_app() -> FastAPI:
    app_settings = get_settings()

    app = FastAPI(
        title="Rythmo Studio API",
        description="API locale de génération automatique de bande rythmo",
        version="0.1.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(projects.router)
    app.include_router(media.router)
    app.include_router(transcription.router)
    app.include_router(segments.router)
    app.include_router(rythmo_band.router)
    app.include_router(export.router)
    app.include_router(llm.router)
    app.include_router(settings.router)
    app.include_router(plugins.router)

    @app.get("/api/health", tags=["system"])
    def health_check() -> dict:
        return {"status": "ok", "service": "rythmo-studio-backend"}

    return app


app = create_app()
