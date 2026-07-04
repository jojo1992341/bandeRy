"""
infrastructure/project_repository.py

Implémente le pattern Repository pour l'agrégat Project.
Isole le reste de l'application des détails de SQLAlchemy.
"""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.domain.models import (
    Project,
    ProjectStatus,
    VideoAsset,
    AudioAsset,
    RythmoSegment,
    TranscriptWord,
)
from app.infrastructure.database import (
    ProjectORM,
    VideoAssetORM,
    AudioAssetORM,
    RythmoSegmentORM,
)


class ProjectNotFoundError(Exception):
    """Levée lorsqu'un projet demandé n'existe pas."""


class ProjectRepository:
    """Repository pour la persistance des projets Rythmo Studio."""

    def __init__(self, session: Session):
        self._session = session

    # ------------------------------------------------------------------ #
    # Lecture
    # ------------------------------------------------------------------ #

    def get(self, project_id: str) -> Project:
        orm_project = self._session.get(ProjectORM, project_id)
        if orm_project is None:
            raise ProjectNotFoundError(f"Projet introuvable: {project_id}")
        return self._to_domain(orm_project)

    def list_all(self) -> list[Project]:
        orm_projects = self._session.query(ProjectORM).order_by(ProjectORM.updated_at.desc()).all()
        return [self._to_domain(p) for p in orm_projects]

    # ------------------------------------------------------------------ #
    # Écriture
    # ------------------------------------------------------------------ #

    def create(self, project: Project) -> Project:
        orm_project = ProjectORM(
            id=project.id,
            name=project.name,
            status=project.status.value,
            error_message=project.error_message,
            created_at=project.created_at,
            updated_at=project.updated_at,
        )
        self._session.add(orm_project)
        self._session.commit()
        return project

    def save(self, project: Project) -> Project:
        """Met à jour un projet existant (upsert des sous-entités)."""
        orm_project = self._session.get(ProjectORM, project.id)
        if orm_project is None:
            raise ProjectNotFoundError(f"Projet introuvable: {project.id}")

        project.touch()
        orm_project.name = project.name
        orm_project.status = project.status.value
        orm_project.error_message = project.error_message
        orm_project.updated_at = project.updated_at

        if project.video is not None:
            self._upsert_video(orm_project, project.video)

        if project.audio is not None:
            self._upsert_audio(orm_project, project.audio)

        if project.segments:
            self._replace_segments(orm_project, project.segments)

        self._session.commit()
        return project

    def delete(self, project_id: str) -> None:
        orm_project = self._session.get(ProjectORM, project_id)
        if orm_project is None:
            raise ProjectNotFoundError(f"Projet introuvable: {project_id}")
        self._session.delete(orm_project)
        self._session.commit()

    # ------------------------------------------------------------------ #
    # Helpers privés
    # ------------------------------------------------------------------ #

    def _upsert_video(self, orm_project: ProjectORM, video: VideoAsset) -> None:
        if orm_project.video is not None:
            v = orm_project.video
        else:
            v = VideoAssetORM(id=video.id, project_id=orm_project.id, created_at=video.created_at)
            self._session.add(v)
            orm_project.video = v

        v.original_filename = video.original_filename
        v.stored_path = video.stored_path
        v.duration_seconds = video.duration_seconds
        v.width = video.width
        v.height = video.height
        v.fps = video.fps
        v.codec = video.codec
        v.has_audio = video.has_audio

    def _upsert_audio(self, orm_project: ProjectORM, audio: AudioAsset) -> None:
        if orm_project.audio is not None:
            a = orm_project.audio
        else:
            a = AudioAssetORM(id=audio.id, project_id=orm_project.id, created_at=audio.created_at)
            self._session.add(a)
            orm_project.audio = a

        a.video_asset_id = audio.video_asset_id
        a.stored_path = audio.stored_path
        a.sample_rate = audio.sample_rate
        a.channels = audio.channels
        a.duration_seconds = audio.duration_seconds
        a.is_denoised = audio.is_denoised

    def _replace_segments(self, orm_project: ProjectORM, segments: list[RythmoSegment]) -> None:
        # Stratégie simple et sûre pour la V1 : on remplace l'ensemble des
        # segments à chaque sauvegarde complète (le volume de données par
        # projet reste faible : quelques milliers de mots au maximum).
        for existing in list(orm_project.segments):
            self._session.delete(existing)

        new_orm_segments = []
        for seg in segments:
            words_payload = [
                {
                    "id": w.id,
                    "text": w.text,
                    "start": w.start,
                    "end": w.end,
                    "confidence": w.confidence,
                    "speaker": w.speaker,
                    "is_edited_manually": w.is_edited_manually,
                }
                for w in seg.words
            ]
            orm_seg = RythmoSegmentORM(
                id=seg.id,
                project_id=orm_project.id,
                start=seg.start,
                end=seg.end,
                line_index=seg.line_index,
                locked=seg.locked,
            )
            orm_seg.set_words(words_payload)
            new_orm_segments.append(orm_seg)

        orm_project.segments = new_orm_segments

    def _to_domain(self, orm_project: ProjectORM) -> Project:
        video = None
        if orm_project.video is not None:
            v = orm_project.video
            video = VideoAsset(
                id=v.id,
                original_filename=v.original_filename,
                stored_path=v.stored_path,
                duration_seconds=v.duration_seconds,
                width=v.width,
                height=v.height,
                fps=v.fps,
                codec=v.codec,
                has_audio=v.has_audio,
                created_at=v.created_at,
            )

        audio = None
        if orm_project.audio is not None:
            a = orm_project.audio
            audio = AudioAsset(
                id=a.id,
                video_asset_id=a.video_asset_id,
                stored_path=a.stored_path,
                sample_rate=a.sample_rate,
                channels=a.channels,
                duration_seconds=a.duration_seconds,
                is_denoised=a.is_denoised,
                created_at=a.created_at,
            )

        segments = []
        for s in orm_project.segments:
            words = [
                TranscriptWord(
                    id=w["id"],
                    text=w["text"],
                    start=w["start"],
                    end=w["end"],
                    confidence=w.get("confidence", 1.0),
                    speaker=w.get("speaker"),
                    is_edited_manually=w.get("is_edited_manually", False),
                )
                for w in s.words_as_list()
            ]
            segments.append(
                RythmoSegment(
                    id=s.id,
                    words=words,
                    start=s.start,
                    end=s.end,
                    line_index=s.line_index,
                    locked=s.locked,
                )
            )

        return Project(
            id=orm_project.id,
            name=orm_project.name,
            status=ProjectStatus(orm_project.status),
            video=video,
            audio=audio,
            segments=segments,
            created_at=orm_project.created_at,
            updated_at=orm_project.updated_at,
            error_message=orm_project.error_message,
        )
