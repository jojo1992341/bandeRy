"""
services/audio_extraction_service.py

Extraction de la piste audio d'une vidéo via FFmpeg (traitement 100% local).
Le format de sortie (WAV mono 16kHz PCM 16 bits) correspond au format
attendu par Faster-Whisper / WhisperX pour un alignement optimal.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from app.core.config import get_settings
from app.domain.models import AudioAsset, VideoAsset


class AudioExtractionError(Exception):
    pass


class AudioExtractionService:
    """Extrait et normalise l'audio d'une vidéo à l'aide de FFmpeg."""

    TARGET_SAMPLE_RATE = 16000
    TARGET_CHANNELS = 1

    def __init__(self) -> None:
        self._settings = get_settings()

    def extract(self, project_id: str, video: VideoAsset) -> AudioAsset:
        """
        Extrait l'audio du fichier vidéo donné et l'enregistre en WAV mono 16kHz.

        :param project_id: identifiant du projet (utilisé pour le chemin de sortie)
        :param video: VideoAsset source, déjà importé sur disque
        :return: AudioAsset décrivant le fichier audio généré
        """
        if not video.has_audio:
            raise AudioExtractionError("La vidéo importée ne contient aucune piste audio.")

        project_media_dir = self._settings.media_dir / project_id
        project_media_dir.mkdir(parents=True, exist_ok=True)
        output_path = project_media_dir / "audio_16k_mono.wav"

        cmd = [
            self._settings.ffmpeg_binary,
            "-y",  # écrase le fichier existant
            "-i", video.stored_path,
            "-vn",  # pas de flux vidéo
            "-ac", str(self.TARGET_CHANNELS),
            "-ar", str(self.TARGET_SAMPLE_RATE),
            "-sample_fmt", "s16",
            "-acodec", "pcm_s16le",
            str(output_path),
        ]

        try:
            subprocess.run(cmd, capture_output=True, text=True, check=True)
        except FileNotFoundError as exc:
            raise AudioExtractionError(
                "ffmpeg est introuvable. Vérifiez que FFmpeg est installé et présent dans le PATH."
            ) from exc
        except subprocess.CalledProcessError as exc:
            raise AudioExtractionError(f"Échec de l'extraction audio: {exc.stderr}") from exc

        return AudioAsset(
            video_asset_id=video.id,
            stored_path=str(output_path),
            sample_rate=self.TARGET_SAMPLE_RATE,
            channels=self.TARGET_CHANNELS,
            duration_seconds=video.duration_seconds,
            is_denoised=False,
        )
