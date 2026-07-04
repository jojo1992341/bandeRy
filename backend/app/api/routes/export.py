"""
api/routes/export.py

Endpoints REST pour l'export final : génération de la vidéo avec bande
rythmo incrustée, et téléchargement du fichier résultant.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.domain.models import ProjectStatus
from app.infrastructure.database import get_session
from app.infrastructure.project_repository import ProjectRepository, ProjectNotFoundError
from app.services.video_export_service import VideoExportService, VideoExportError
from app.services.ass_subtitle_service import AssStyleConfig
from app.api.schemas import ExportStyleIn, ExportOut

router = APIRouter(prefix="/api/projects", tags=["export"])

_export_service = VideoExportService()


@router.post("/{project_id}/export", response_model=ExportOut, status_code=201)
def export_video(
    project_id: str,
    payload: ExportStyleIn,
    session: Session = Depends(get_session),
) -> ExportOut:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if project.video is None:
        raise HTTPException(status_code=400, detail="Aucune vidéo importée pour ce projet.")
    if not project.segments:
        raise HTTPException(status_code=400, detail="Aucun segment de bande rythmo à incruster.")

    project.status = ProjectStatus.EXPORTING
    repo.save(project)

    style = AssStyleConfig(
        font_name=payload.font_name,
        font_size=payload.font_size,
        outline_width=payload.outline_width,
        video_width=project.video.width or 1920,
        video_height=project.video.height or 1080,
    )

    try:
        output_path = _export_service.export(project, style)
    except VideoExportError as exc:
        project.status = ProjectStatus.ERROR
        project.error_message = str(exc)
        repo.save(project)
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    project.status = ProjectStatus.READY
    repo.save(project)

    return ExportOut(
        project_id=project.id,
        file_size_bytes=output_path.stat().st_size,
        download_url=f"/api/projects/{project.id}/export/download",
    )


@router.get("/{project_id}/export/download")
def download_export(project_id: str, session: Session = Depends(get_session)) -> FileResponse:
    repo = ProjectRepository(session)
    try:
        project = repo.get(project_id)
    except ProjectNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    from app.core.config import get_settings

    settings = get_settings()
    export_dir = settings.exports_dir / project.id
    if not export_dir.exists():
        raise HTTPException(status_code=404, detail="Aucun export disponible pour ce projet.")

    matches = list(export_dir.glob("*_export.mp4"))
    if not matches:
        raise HTTPException(status_code=404, detail="Aucun fichier d'export trouvé.")

    output_path: Path = matches[0]
    return FileResponse(
        path=str(output_path),
        media_type="video/mp4",
        filename=output_path.name,
    )
