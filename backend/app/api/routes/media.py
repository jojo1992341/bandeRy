"""
api/routes/media.py

Endpoints REST pour l'import vidéo et l'extraction audio.
Le fichier uploadé est reçu en streaming, écrit temporairement sur disque
local, puis traité par les services métier (aucun envoi réseau externe).
"""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.domain.models import ProjectStatus
from app.infrastructure.database import get_session
from app.infrastructure.project_repository import ProjectRepository, ProjectNotFoundError
from app.services.video_import_service import VideoImportService, UnsupportedVideoFormatError, FFprobeError
from app.services.audio_extraction_service import AudioExtractionService, AudioExtractionError
from app.api.schemas import VideoAssetOut, AudioAssetOut

router = APIRouter(prefix="/api/projects", tags=["media"])

_video_import_service = VideoImportService()
_audio_extraction_service = AudioExtractionService()


@router.post("/{project_id}/video", response_model=VideoAssetOut, status_code=201)
async def upload_video(
    project_id: str,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> VideoAssetOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    project.status = ProjectStatus.IMPORTING
    repo.save(project)

    # Écriture du flux uploadé dans un fichier temporaire local avant traitement.
    suffix = Path(file.filename or "video.mp4").suffix
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)

    try:
        video_asset = _video_import_service.import_video(
            project_id=project_id,
            source_path=tmp_path,
            original_filename=file.filename or "video.mp4",
        )
    except (UnsupportedVideoFormatError, FFprobeError) as exc:
        project.status = ProjectStatus.ERROR
        project.error_message = str(exc)
        repo.save(project)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        tmp_path.unlink(missing_ok=True)

    project.video = video_asset
    project.status = ProjectStatus.CREATED
    repo.save(project)

    return VideoAssetOut(
        id=video_asset.id,
        original_filename=video_asset.original_filename,
        duration_seconds=video_asset.duration_seconds,
        width=video_asset.width,
        height=video_asset.height,
        fps=video_asset.fps,
        codec=video_asset.codec,
        has_audio=video_asset.has_audio,
    )


@router.get("/{project_id}/video/stream")
def stream_video(project_id: str, session: Session = Depends(get_session)) -> FileResponse:
    """
    Sert le fichier vidéo source directement depuis le disque local pour
    lecture dans le frontend (lecteur HTML5 <video>). Le navigateur/Electron
    gère nativement les requêtes Range pour le seek, FileResponse les honore.
    """
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if project.video is None:
        raise HTTPException(status_code=404, detail="Aucune vidéo importée pour ce projet.")

    video_path = Path(project.video.stored_path)
    if not video_path.exists():
        raise HTTPException(status_code=404, detail="Fichier vidéo introuvable sur le disque.")

    return FileResponse(path=str(video_path), media_type="video/mp4")


@router.get("/{project_id}/audio/stream")
def stream_audio(project_id: str, session: Session = Depends(get_session)) -> FileResponse:
    """Sert le fichier audio extrait, pour décodage waveform côté frontend (Web Audio API)."""
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if project.audio is None:
        raise HTTPException(status_code=404, detail="Aucun audio extrait pour ce projet.")

    audio_path = Path(project.audio.stored_path)
    if not audio_path.exists():
        raise HTTPException(status_code=404, detail="Fichier audio introuvable sur le disque.")

    return FileResponse(path=str(audio_path), media_type="audio/wav")


@router.post("/{project_id}/extract-audio", response_model=AudioAssetOut, status_code=201)
def extract_audio(project_id: str, session: Session = Depends(get_session)) -> AudioAssetOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if project.video is None:
        raise HTTPException(status_code=400, detail="Aucune vidéo importée pour ce projet.")

    project.status = ProjectStatus.EXTRACTING_AUDIO
    repo.save(project)

    try:
        audio_asset = _audio_extraction_service.extract(project_id, project.video)
    except AudioExtractionError as exc:
        project.status = ProjectStatus.ERROR
        project.error_message = str(exc)
        repo.save(project)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    project.audio = audio_asset
    project.status = ProjectStatus.CREATED
    repo.save(project)

    return AudioAssetOut(
        id=audio_asset.id,
        stored_path=audio_asset.stored_path,
        sample_rate=audio_asset.sample_rate,
        channels=audio_asset.channels,
        duration_seconds=audio_asset.duration_seconds,
        is_denoised=audio_asset.is_denoised,
    )
