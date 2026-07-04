"""
services/video_import_service.py

Service métier responsable de l'import d'une vidéo dans un projet :
- copie du fichier source dans le stockage local du projet
- extraction des métadonnées techniques via ffprobe (durée, résolution, fps, codec)

Aucun traitement n'est envoyé vers un service distant : ffprobe est invoqué
en local via subprocess.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

from app.core.config import get_settings
from app.domain.models import VideoAsset

SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".mkv", ".avi", ".webm"}


class UnsupportedVideoFormatError(Exception):
    pass


class FFprobeError(Exception):
    pass


class VideoImportService:
    """Gère l'import physique et l'analyse d'un fichier vidéo."""

    def __init__(self) -> None:
        self._settings = get_settings()

    def import_video(self, project_id: str, source_path: Path, original_filename: str) -> VideoAsset:
        """
        Copie le fichier vidéo source dans le répertoire média du projet,
        puis extrait ses métadonnées techniques.

        :param project_id: identifiant du projet cible
        :param source_path: chemin du fichier temporairement uploadé
        :param original_filename: nom de fichier original fourni par l'utilisateur
        :return: VideoAsset renseigné avec toutes ses métadonnées
        """
        extension = Path(original_filename).suffix.lower()
        if extension not in SUPPORTED_EXTENSIONS:
            raise UnsupportedVideoFormatError(
                f"Format non supporté: '{extension}'. Formats acceptés: {sorted(SUPPORTED_EXTENSIONS)}"
            )

        project_media_dir = self._settings.media_dir / project_id
        project_media_dir.mkdir(parents=True, exist_ok=True)

        destination = project_media_dir / f"source{extension}"
        shutil.copyfile(source_path, destination)

        metadata = self._probe(destination)

        asset = VideoAsset(
            original_filename=original_filename,
            stored_path=str(destination),
            duration_seconds=metadata["duration"],
            width=metadata["width"],
            height=metadata["height"],
            fps=metadata["fps"],
            codec=metadata["codec"],
            has_audio=metadata["has_audio"],
        )
        return asset

    def _probe(self, path: Path) -> dict:
        """Exécute ffprobe localement et retourne un dictionnaire de métadonnées."""
        cmd = [
            self._settings.ffprobe_binary,
            "-v", "error",
            "-print_format", "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, check=True)
        except FileNotFoundError as exc:
            raise FFprobeError(
                "ffprobe est introuvable. Vérifiez que FFmpeg est installé et présent dans le PATH."
            ) from exc
        except subprocess.CalledProcessError as exc:
            raise FFprobeError(f"Échec de ffprobe: {exc.stderr}") from exc

        payload = json.loads(result.stdout)

        video_stream = next((s for s in payload.get("streams", []) if s.get("codec_type") == "video"), None)
        audio_stream = next((s for s in payload.get("streams", []) if s.get("codec_type") == "audio"), None)

        if video_stream is None:
            raise FFprobeError("Aucun flux vidéo détecté dans le fichier importé.")

        duration = float(payload.get("format", {}).get("duration", 0.0))
        width = int(video_stream.get("width", 0))
        height = int(video_stream.get("height", 0))
        codec = str(video_stream.get("codec_name", ""))

        fps = self._parse_frame_rate(video_stream.get("avg_frame_rate", "0/1"))

        return {
            "duration": duration,
            "width": width,
            "height": height,
            "fps": fps,
            "codec": codec,
            "has_audio": audio_stream is not None,
        }

    @staticmethod
    def _parse_frame_rate(raw: str) -> float:
        """Convertit une fraction ffprobe type '30000/1001' en float."""
        try:
            num, den = raw.split("/")
            den_f = float(den)
            return float(num) / den_f if den_f != 0 else 0.0
        except (ValueError, ZeroDivisionError):
            return 0.0
