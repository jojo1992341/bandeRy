"""
infrastructure/database.py

Persistance locale SQLite via SQLAlchemy 2.0.
Aucune dépendance réseau : le fichier .db vit entièrement sur disque local.
"""

from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import create_engine, String, Float, Boolean, DateTime, Text, ForeignKey, Integer
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
    sessionmaker,
    Session,
)

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


class ProjectORM(Base):
    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255), default="Nouveau projet")
    status: Mapped[str] = mapped_column(String(32), default="created")
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    updated_at: Mapped[datetime] = mapped_column(DateTime)

    video: Mapped["VideoAssetORM"] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    audio: Mapped["AudioAssetORM"] = relationship(
        back_populates="project", uselist=False, cascade="all, delete-orphan"
    )
    segments: Mapped[list["RythmoSegmentORM"]] = relationship(
        back_populates="project", cascade="all, delete-orphan", order_by="RythmoSegmentORM.start"
    )


class VideoAssetORM(Base):
    __tablename__ = "video_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    original_filename: Mapped[str] = mapped_column(String(512))
    stored_path: Mapped[str] = mapped_column(String(1024))
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    fps: Mapped[float] = mapped_column(Float, default=0.0)
    codec: Mapped[str] = mapped_column(String(64), default="")
    has_audio: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime)

    project: Mapped["ProjectORM"] = relationship(back_populates="video")


class AudioAssetORM(Base):
    __tablename__ = "audio_assets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    video_asset_id: Mapped[str] = mapped_column(String(36), default="")
    stored_path: Mapped[str] = mapped_column(String(1024))
    sample_rate: Mapped[int] = mapped_column(Integer, default=16000)
    channels: Mapped[int] = mapped_column(Integer, default=1)
    duration_seconds: Mapped[float] = mapped_column(Float, default=0.0)
    is_denoised: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime)

    project: Mapped["ProjectORM"] = relationship(back_populates="audio")


class RythmoSegmentORM(Base):
    __tablename__ = "rythmo_segments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"))
    start: Mapped[float] = mapped_column(Float, default=0.0)
    end: Mapped[float] = mapped_column(Float, default=0.0)
    line_index: Mapped[int] = mapped_column(Integer, default=0)
    locked: Mapped[bool] = mapped_column(Boolean, default=False)
    # Les mots sont stockés en JSON sérialisé pour simplifier la V1.
    # (Une table dédiée `transcript_words` pourra être extraite en V2
    # si des requêtes fines par mot deviennent nécessaires.)
    words_json: Mapped[str] = mapped_column(Text, default="[]")

    project: Mapped["ProjectORM"] = relationship(back_populates="segments")

    def words_as_list(self) -> list[dict]:
        return json.loads(self.words_json) if self.words_json else []

    def set_words(self, words: list[dict]) -> None:
        self.words_json = json.dumps(words, ensure_ascii=False)


_engine = None
_SessionLocal: sessionmaker | None = None


def init_db() -> None:
    """Initialise le moteur SQLAlchemy et crée les tables si nécessaire."""
    global _engine, _SessionLocal
    settings = get_settings()
    _engine = create_engine(
        settings.database_url,
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=_engine)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False)


def get_session() -> Session:
    """Dependency FastAPI : fournit une session DB par requête."""
    if _SessionLocal is None:
        init_db()
    assert _SessionLocal is not None
    session = _SessionLocal()
    try:
        yield session
    finally:
        session.close()
