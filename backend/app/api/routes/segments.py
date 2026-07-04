"""
api/routes/segments.py

Endpoints REST pour l'édition manuelle de la bande rythmo :
- modification du texte/timing des mots d'un segment
- déplacement d'un segment (drag & drop)
- division / fusion de segments
- recherche/remplacement global

Chaque opération recalcule automatiquement les timings concernés et
persiste immédiatement le projet mis à jour.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.domain.models import TranscriptWord
from app.infrastructure.database import get_session
from app.infrastructure.project_repository import ProjectRepository, ProjectNotFoundError
from app.services.segment_editing_service import SegmentEditingService, SegmentEditingError
from app.api.schemas import (
    SegmentUpdateWordsIn,
    SegmentShiftIn,
    SegmentSplitIn,
    SegmentMergeIn,
    FindReplaceIn,
    FindReplaceOut,
    RythmoSegmentOut,
    TranscriptWordOut,
)

router = APIRouter(prefix="/api/projects/{project_id}/segments", tags=["segments"])

_editing_service = SegmentEditingService()


def _find_segment(project, segment_id: str):
    segment = next((s for s in project.segments if s.id == segment_id), None)
    if segment is None:
        raise HTTPException(status_code=404, detail=f"Segment introuvable: {segment_id}")
    return segment


def _to_out(segment) -> RythmoSegmentOut:
    return RythmoSegmentOut(
        id=segment.id,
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
            for w in segment.words
        ],
        start=segment.start,
        end=segment.end,
        line_index=segment.line_index,
        locked=segment.locked,
    )


@router.patch("/{segment_id}/words", response_model=RythmoSegmentOut)
def update_segment_words(
    project_id: str,
    segment_id: str,
    payload: SegmentUpdateWordsIn,
    session: Session = Depends(get_session),
) -> RythmoSegmentOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    segment = _find_segment(project, segment_id)
    new_words = [
        TranscriptWord(
            text=w.text,
            start=w.start,
            end=w.end,
            confidence=w.confidence,
            speaker=w.speaker,
        )
        for w in payload.words
    ]

    try:
        _editing_service.update_words(segment, new_words)
    except SegmentEditingError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    repo.save(project)
    return _to_out(segment)


@router.patch("/{segment_id}/shift", response_model=RythmoSegmentOut)
def shift_segment(
    project_id: str,
    segment_id: str,
    payload: SegmentShiftIn,
    session: Session = Depends(get_session),
) -> RythmoSegmentOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    segment = _find_segment(project, segment_id)

    try:
        _editing_service.shift_segment(segment, payload.delta_seconds)
    except SegmentEditingError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    repo.save(project)
    return _to_out(segment)


@router.post("/{segment_id}/split", response_model=list[RythmoSegmentOut])
def split_segment(
    project_id: str,
    segment_id: str,
    payload: SegmentSplitIn,
    session: Session = Depends(get_session),
) -> list[RythmoSegmentOut]:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    segment = _find_segment(project, segment_id)

    try:
        first, second = _editing_service.split_segment(segment, payload.split_word_id)
    except SegmentEditingError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    project.segments = sorted(
        [s for s in project.segments if s.id != segment.id] + [first, second],
        key=lambda s: s.start,
    )
    repo.save(project)
    return [_to_out(first), _to_out(second)]


@router.post("/merge", response_model=RythmoSegmentOut)
def merge_segments(
    project_id: str,
    payload: SegmentMergeIn,
    session: Session = Depends(get_session),
) -> RythmoSegmentOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    first = _find_segment(project, payload.first_segment_id)
    second = _find_segment(project, payload.second_segment_id)

    try:
        merged = _editing_service.merge_segments(first, second)
    except SegmentEditingError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

    project.segments = sorted(
        [s for s in project.segments if s.id not in (first.id, second.id)] + [merged],
        key=lambda s: s.start,
    )
    repo.save(project)
    return _to_out(merged)


@router.post("/find-replace", response_model=FindReplaceOut)
def find_replace(
    project_id: str,
    payload: FindReplaceIn,
    session: Session = Depends(get_session),
) -> FindReplaceOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    count = _editing_service.find_and_replace(
        project.segments, payload.search, payload.replace, payload.case_sensitive
    )
    repo.save(project)
    return FindReplaceOut(words_modified=count)
