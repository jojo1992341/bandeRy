"""
api/routes/rythmo_band.py

Endpoint exposant la représentation de bande rythmo prête pour l'affichage
(le lecteur vidéo synchronisé et l'éditeur du frontend consomment ce format).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.infrastructure.database import get_session
from app.infrastructure.project_repository import ProjectRepository, ProjectNotFoundError
from app.services.rythmo_band_service import RythmoBandService
from app.api.schemas import RythmoBandOut, RythmoBandCue

router = APIRouter(prefix="/api/projects", tags=["rythmo-band"])

_band_service = RythmoBandService()


@router.get("/{project_id}/rythmo-band", response_model=RythmoBandOut)
def get_rythmo_band(project_id: str, session: Session = Depends(get_session)) -> RythmoBandOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    cues = _band_service.build_cues(project.segments)
    duration = project.video.duration_seconds if project.video else 0.0

    return RythmoBandOut(
        project_id=project.id,
        duration_seconds=duration,
        cues=[
            RythmoBandCue(
                segment_id=c.segment_id,
                text=c.text,
                start=c.start,
                end=c.end,
                line_index=c.line_index,
                word_count=c.word_count,
            )
            for c in cues
        ],
    )
