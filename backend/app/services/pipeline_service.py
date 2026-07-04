"""
services/pipeline_service.py

Orchestre le pipeline complet de traitement vocal d'un projet :
transcription (Faster-Whisper) -> alignement forcé (WhisperX) ->
segmentation (heuristique) -> RythmoSegment prêts pour l'éditeur.

Ce service ne connaît pas les détails d'implémentation de chaque étape :
il compose les services dédiés (principe SOLID de responsabilité unique).
"""

from __future__ import annotations

from app.domain.models import RythmoSegment
from app.services.transcription_service import TranscriptionService, TranscriptionError
from app.services.alignment_service import ForcedAlignmentService, AlignmentError
from app.services.segmentation_service import SegmentationService
from app.plugins.loader import PluginManager
from app.core.config import get_settings


class PipelineError(Exception):
    pass


class TranscriptionPipeline:
    """Pipeline complet : audio local -> segments de bande rythmo."""

    def __init__(
        self,
        transcription_service: TranscriptionService | None = None,
        alignment_service: ForcedAlignmentService | None = None,
        segmentation_service: SegmentationService | None = None,
        plugin_manager: PluginManager | None = None,
    ) -> None:
        self._transcription_service = transcription_service or TranscriptionService()
        self._alignment_service = alignment_service or ForcedAlignmentService()
        self._segmentation_service = segmentation_service or SegmentationService()
        settings = get_settings()
        self._plugin_manager = plugin_manager or PluginManager(settings.data_dir / "plugins")

    def run(self, audio_path: str, language: str | None = "fr", project=None) -> list[RythmoSegment]:
        """
        Exécute le pipeline complet sur un fichier audio local.

        :param audio_path: chemin vers l'audio extrait (WAV mono 16kHz)
        :param language: code langue ISO ; 'fr' par défaut (le projet cible
                          des studios de doublage francophones), None pour
                          activer la détection automatique de Whisper.
        :param project: projet associé, transmis aux plugins (contexte).
        :return: liste de RythmoSegment prêts à être persistés et édités.
        """
        try:
            raw_segments = self._transcription_service.transcribe(audio_path, language=language)
        except TranscriptionError as exc:
            raise PipelineError(f"Échec de la transcription: {exc}") from exc

        if not raw_segments:
            return []

        try:
            words = self._alignment_service.align(
                audio_path=audio_path,
                segments=raw_segments,
                language=language or "fr",
            )
        except AlignmentError as exc:
            raise PipelineError(f"Échec de l'alignement forcé: {exc}") from exc

        segments = self._segmentation_service.segment(words)

        self._plugin_manager.discover_and_load()
        segments = self._plugin_manager.run_on_segments_generated(project, segments)

        return segments
