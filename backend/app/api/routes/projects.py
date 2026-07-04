"""
api/routes/projects.py

Endpoints REST pour la gestion des projets (CRUD de base).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.domain.models import Project
from app.infrastructure.database import get_session
from app.infrastructure.project_repository import ProjectRepository, ProjectNotFoundError
from app.api.schemas import ProjectCreateIn, ProjectOut, ProjectSummaryOut

router = APIRouter(prefix="/api/projects", tags=["projects"])


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(payload: ProjectCreateIn, session: Session = Depends(get_session)) -> ProjectOut:
    repo = ProjectRepository(session)
    project = Project(name=payload.name)
    repo.create(project)
    return ProjectOut(**_serialize(project))


@router.get("", response_model=list[ProjectSummaryOut])
def list_projects(session: Session = Depends(get_session)) -> list[ProjectSummaryOut]:
    repo = ProjectRepository(session)
    projects = repo.list_all()
    return [
        ProjectSummaryOut(
            id=p.id,
            name=p.name,
            status=p.status.value,
            created_at=p.created_at,
            updated_at=p.updated_at,
        )
        for p in projects
    ]


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: str, session: Session = Depends(get_session)) -> ProjectOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ProjectOut(**_serialize(project))


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: str, session: Session = Depends(get_session)) -> None:
    repo = ProjectRepository(session)
    try:
        repo.delete(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _serialize(project: Project) -> dict:
    """Convertit l'entité de domaine Project en dictionnaire compatible ProjectOut."""
    return {
        "id": project.id,
        "name": project.name,
        "status": project.status.value,
        "video": _serialize_video(project.video) if project.video else None,
        "audio": _serialize_audio(project.audio) if project.audio else None,
        "segments": [_serialize_segment(s) for s in project.segments],
        "created_at": project.created_at,
        "updated_at": project.updated_at,
        "error_message": project.error_message,
    }


def _serialize_video(video) -> dict:
    return {
        "id": video.id,
        "original_filename": video.original_filename,
        "duration_seconds": video.duration_seconds,
        "width": video.width,
        "height": video.height,
        "fps": video.fps,
        "codec": video.codec,
        "has_audio": video.has_audio,
    }


def _serialize_audio(audio) -> dict:
    return {
        "id": audio.id,
        "stored_path": audio.stored_path,
        "sample_rate": audio.sample_rate,
        "channels": audio.channels,
        "duration_seconds": audio.duration_seconds,
        "is_denoised": audio.is_denoised,
    }


def _serialize_segment(segment) -> dict:
    return {
        "id": segment.id,
        "words": [
            {
                "id": w.id,
                "text": w.text,
                "start": w.start,
                "end": w.end,
                "confidence": w.confidence,
                "speaker": w.speaker,
                "is_edited_manually": w.is_edited_manually,
            }
            for w in segment.words
        ],
        "start": segment.start,
        "end": segment.end,
        "line_index": segment.line_index,
        "locked": segment.locked,
    }
