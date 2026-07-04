"""
services/video_export_service.py

Export final : génère la vidéo avec la bande rythmo incrustée (burn-in),
via FFmpeg et son filtre natif `ass` (sous-titres avancés). Traitement
100% local, aucun envoi réseau.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from app.core.config import get_settings
from app.domain.models import Project
from app.services.ass_subtitle_service import AssSubtitleService, AssStyleConfig


class VideoExportError(Exception):
    pass


class VideoExportService:
    """Grave la bande rythmo dans la vidéo source et produit un export final."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._ass_service = AssSubtitleService()

    def export(self, project: Project, style: AssStyleConfig | None = None) -> Path:
        """
        Génère la vidéo finale avec bande rythmo incrustée.

        :param project: projet complet (vidéo + segments requis)
        :param style: configuration visuelle de la bande rythmo incrustée
        :return: chemin du fichier vidéo exporté
        """
        if project.video is None:
            raise VideoExportError("Aucune vidéo importée pour ce projet.")
        if not project.segments:
            raise VideoExportError("Aucun segment de bande rythmo à incruster.")

        effective_style = style or AssStyleConfig(
            video_width=project.video.width or 1920,
            video_height=project.video.height or 1080,
        )

        project_export_dir = self._settings.exports_dir / project.id
        project_export_dir.mkdir(parents=True, exist_ok=True)

        ass_path = project_export_dir / "rythmo_band.ass"
        self._ass_service.write_to_file(project.segments, effective_style, ass_path)

        output_path = project_export_dir / f"{self._safe_filename(project.name)}_export.mp4"

        # Le filtre `ass` de FFmpeg attend un chemin échappé pour les
        # caractères spéciaux (notamment ':' sous Windows) ; on échappe
        # systématiquement pour rester portable multi-OS.
        escaped_ass_path = str(ass_path).replace("\\", "\\\\").replace(":", "\\:")

        cmd = [
            self._settings.ffmpeg_binary,
            "-y",
            "-i", project.video.stored_path,
            "-vf", f"ass={escaped_ass_path}",
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", "20",
            "-c:a", "copy",
            str(output_path),
        ]

        try:
            subprocess.run(cmd, capture_output=True, text=True, check=True)
        except FileNotFoundError as exc:
            raise VideoExportError(
                "ffmpeg est introuvable. Vérifiez que FFmpeg est installé et présent dans le PATH."
            ) from exc
        except subprocess.CalledProcessError as exc:
            raise VideoExportError(f"Échec de l'export vidéo: {exc.stderr}") from exc

        return output_path

    @staticmethod
    def _safe_filename(name: str) -> str:
        safe = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in name)
        return safe or "export"
