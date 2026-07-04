"""
api/routes/llm.py

Endpoint REST pour la correction linguistique locale d'un segment via
llama.cpp. Ne modifie PAS automatiquement le segment : retourne une
suggestion que l'utilisateur applique explicitement dans l'éditeur
(l'IA locale assiste, elle ne décide jamais à la place de l'utilisateur).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.infrastructure.database import get_session
from app.infrastructure.project_repository import ProjectRepository, ProjectNotFoundError
from app.services.llm_service import LocalLlmService, LlmError
from app.api.schemas import CorrectSegmentIn, CorrectSegmentOut

router = APIRouter(prefix="/api/projects/{project_id}/segments", tags=["llm"])

_llm_service = LocalLlmService()


@router.post("/{segment_id}/correct", response_model=CorrectSegmentOut)
def correct_segment_text(
    project_id: str,
    segment_id: str,
    payload: CorrectSegmentIn,
    session: Session = Depends(get_session),
) -> CorrectSegmentOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    segment = next((s for s in project.segments if s.id == segment_id), None)
    if segment is None:
        raise HTTPException(status_code=404, detail=f"Segment introuvable: {segment_id}")

    original_text = " ".join(w.text for w in sorted(segment.words, key=lambda w: w.start))

    try:
        corrected_text = _llm_service.correct_text(original_text, payload.language)
    except LlmError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    return CorrectSegmentOut(
        segment_id=segment_id,
        original_text=original_text,
        corrected_text=corrected_text,
    )
