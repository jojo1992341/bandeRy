"""
api/schemas.py

Schémas Pydantic utilisés par l'API REST (validation des entrées,
sérialisation des sorties). Séparés strictement des entités du domaine
pour respecter la Clean Architecture.
"""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class VideoAssetOut(BaseModel):
    id: str
    original_filename: str
    duration_seconds: float
    width: int
    height: int
    fps: float
    codec: str
    has_audio: bool

    model_config = {"from_attributes": True}


class AudioAssetOut(BaseModel):
    id: str
    stored_path: str
    sample_rate: int
    channels: int
    duration_seconds: float
    is_denoised: bool

    model_config = {"from_attributes": True}


class TranscriptWordOut(BaseModel):
    id: str
    text: str
    start: float
    end: float
    confidence: float
    speaker: str | None = None
    is_edited_manually: bool = False


class TranscriptWordIn(BaseModel):
    text: str
    start: float
    end: float
    confidence: float = 1.0
    speaker: str | None = None
    is_edited_manually: bool = False


class RythmoSegmentOut(BaseModel):
    id: str
    words: list[TranscriptWordOut]
    start: float
    end: float
    line_index: int
    locked: bool


class RythmoSegmentIn(BaseModel):
    words: list[TranscriptWordIn]
    line_index: int = 0
    locked: bool = False


class ProjectCreateIn(BaseModel):
    name: str = Field(default="Nouveau projet", max_length=255)


class ProjectOut(BaseModel):
    id: str
    name: str
    status: str
    video: VideoAssetOut | None = None
    audio: AudioAssetOut | None = None
    segments: list[RythmoSegmentOut] = []
    created_at: datetime
    updated_at: datetime
    error_message: str | None = None


class ProjectSummaryOut(BaseModel):
    """Version allégée pour les listes de projets (sans segments)."""

    id: str
    name: str
    status: str
    created_at: datetime
    updated_at: datetime


class SegmentUpdateWordsIn(BaseModel):
    words: list[TranscriptWordIn]


class SegmentShiftIn(BaseModel):
    delta_seconds: float


class SegmentSplitIn(BaseModel):
    split_word_id: str


class SegmentMergeIn(BaseModel):
    first_segment_id: str
    second_segment_id: str


class FindReplaceIn(BaseModel):
    search: str
    replace: str
    case_sensitive: bool = False


class FindReplaceOut(BaseModel):
    words_modified: int


class RythmoBandCue(BaseModel):
    """
    Une 'cue' de la bande rythmo : représentation prête à l'affichage
    pour le frontend (texte de la ligne + timing + position verticale).
    Distincte de RythmoSegmentOut : ce modèle est pensé pour le rendu
    visuel (le texte est déjà assemblé), pas pour l'édition mot-à-mot.
    """

    segment_id: str
    text: str
    start: float
    end: float
    line_index: int
    word_count: int


class RythmoBandOut(BaseModel):
    project_id: str
    duration_seconds: float
    cues: list[RythmoBandCue]


class ExportStyleIn(BaseModel):
    font_name: str = "Arial"
    font_size: int = 42
    outline_width: float = 2.0


class ExportOut(BaseModel):
    project_id: str
    file_size_bytes: int
    download_url: str


class CorrectSegmentIn(BaseModel):
    language: str = "fr"


class CorrectSegmentOut(BaseModel):
    segment_id: str
    original_text: str
    corrected_text: str


class AppSettingsOut(BaseModel):
    whisper_model_size: str
    whisper_device: str
    whisper_compute_type: str
    llama_cpp_model_path: str
    llama_cpp_n_ctx: int
    ffmpeg_binary: str


class AppSettingsIn(BaseModel):
    whisper_model_size: str | None = None
    whisper_device: str | None = None
    llama_cpp_model_path: str | None = None


class PluginOut(BaseModel):
    name: str
    version: str
    author: str
    description: str
