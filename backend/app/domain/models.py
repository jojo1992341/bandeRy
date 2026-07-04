"""
domain/models.py

Entités du domaine métier (Domain-Driven Design).
Ces classes représentent les concepts métier indépendamment
de toute technologie de stockage ou de framework web.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return str(uuid.uuid4())


class ProjectStatus(str, Enum):
    CREATED = "created"
    IMPORTING = "importing"
    EXTRACTING_AUDIO = "extracting_audio"
    TRANSCRIBING = "transcribing"
    ALIGNING = "aligning"
    READY = "ready"
    EXPORTING = "exporting"
    ERROR = "error"


@dataclass(slots=True)
class VideoAsset:
    """Représente le fichier vidéo source importé dans un projet."""

    id: str = field(default_factory=_new_id)
    original_filename: str = ""
    stored_path: str = ""
    duration_seconds: float = 0.0
    width: int = 0
    height: int = 0
    fps: float = 0.0
    codec: str = ""
    has_audio: bool = True
    created_at: datetime = field(default_factory=_now)


@dataclass(slots=True)
class AudioAsset:
    """Représente la piste audio extraite d'une vidéo."""

    id: str = field(default_factory=_new_id)
    video_asset_id: str = ""
    stored_path: str = ""
    sample_rate: int = 16000
    channels: int = 1
    duration_seconds: float = 0.0
    is_denoised: bool = False
    created_at: datetime = field(default_factory=_now)


@dataclass(slots=True)
class TranscriptWord:
    """
    Un mot individuel issu de la transcription + alignement forcé.
    start / end sont exprimés en secondes, avec précision décimale.
    """

    id: str = field(default_factory=_new_id)
    text: str = ""
    start: float = 0.0
    end: float = 0.0
    confidence: float = 1.0
    speaker: str | None = None
    is_edited_manually: bool = False


@dataclass(slots=True)
class RythmoSegment:
    """
    Segment de bande rythmo : regroupement de mots affichés ensemble
    sur la bande, avec ses propres bornes temporelles (modifiables par l'utilisateur).
    """

    id: str = field(default_factory=_new_id)
    words: list[TranscriptWord] = field(default_factory=list)
    start: float = 0.0
    end: float = 0.0
    line_index: int = 0  # position verticale sur la bande rythmo (multi-lignes)
    locked: bool = False

    def recompute_bounds(self) -> None:
        """Recalcule start/end du segment à partir de ses mots."""
        if not self.words:
            return
        self.start = min(w.start for w in self.words)
        self.end = max(w.end for w in self.words)


@dataclass(slots=True)
class Project:
    """Agrégat racine représentant un projet de bande rythmo."""

    id: str = field(default_factory=_new_id)
    name: str = "Nouveau projet"
    status: ProjectStatus = ProjectStatus.CREATED
    video: VideoAsset | None = None
    audio: AudioAsset | None = None
    segments: list[RythmoSegment] = field(default_factory=list)
    created_at: datetime = field(default_factory=_now)
    updated_at: datetime = field(default_factory=_now)
    error_message: str | None = None

    def touch(self) -> None:
        self.updated_at = _now()

    def all_words(self) -> list[TranscriptWord]:
        return [w for seg in self.segments for w in seg.words]
