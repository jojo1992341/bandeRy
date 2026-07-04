"""
api/routes/transcription.py

Endpoint REST déclenchant le pipeline complet : transcription (Faster-Whisper)
-> alignement forcé (WhisperX) -> segmentation -> RythmoSegment persistés.
"""

from __future__ import annotations

from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.domain.models import ProjectStatus
from app.infrastructure.database import get_session
from app.infrastructure.project_repository import ProjectRepository, ProjectNotFoundError
from app.services.pipeline_service import TranscriptionPipeline, PipelineError
from app.api.schemas import RythmoSegmentOut, TranscriptWordOut

router = APIRouter(prefix="/api/projects", tags=["transcription"])

_pipeline = TranscriptionPipeline()


class TranscribeRequestIn(BaseModel):
    language: str | None = "fr"


@router.post("/{project_id}/transcribe", response_model=list[RythmoSegmentOut], status_code=201)
def transcribe_project(
    project_id: str,
    payload: TranscribeRequestIn,
    session: Session = Depends(get_session),
) -> list[RythmoSegmentOut]:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if project.audio is None:
        raise HTTPException(
            status_code=400,
            detail="Aucun audio extrait pour ce projet. Appelez d'abord /extract-audio.",
        )

    project.status = ProjectStatus.TRANSCRIBING
    repo.save(project)

    try:
        segments = _pipeline.run(project.audio.stored_path, language=payload.language)
    except PipelineError as exc:
        project.status = ProjectStatus.ERROR
        project.error_message = str(exc)
        repo.save(project)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    project.segments = segments
    project.status = ProjectStatus.READY
    repo.save(project)

    return [
        RythmoSegmentOut(
            id=s.id,
            words=[
                TranscriptWordOut(
                    id=w.id,
                    text=w.text,
                    start=w.start,
                    end=w.end,
                    confidence=w.confidence,
                    speaker=w.speaker,
                    is_edited_manually=w.is_edited_manually,
                )
                for w in s.words
            ],
            start=s.start,
            end=s.end,
            line_index=s.line_index,
            locked=s.locked,
        )
        for s in segments
    ]
