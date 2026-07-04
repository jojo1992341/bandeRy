"""
services/alignment_service.py

Forced Alignment via WhisperX : à partir du texte transcrit et de l'audio,
calcule le timing précis de chaque mot individuel (et non plus seulement
par segment de phrase comme Whisper seul).

Fonctionne 100% en local : le modèle d'alignement (wav2vec2 selon la langue)
est téléchargé une seule fois puis mis en cache local.
"""

from __future__ import annotations

from app.core.config import get_settings
from app.domain.models import TranscriptWord
from app.services.transcription_service import RawTranscriptSegment


class AlignmentError(Exception):
    pass


class WhisperXUnavailableError(AlignmentError):
    """Levée si whisperx/torch ne sont pas installés dans l'environnement."""


class ForcedAlignmentService:
    """Encapsule WhisperX pour l'alignement forcé mot-à-mot."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._align_model = None
        self._align_metadata = None
        self._loaded_language: str | None = None

    def align(
        self,
        audio_path: str,
        segments: list[RawTranscriptSegment],
        language: str,
    ) -> list[TranscriptWord]:
        """
        Aligne précisément chaque mot des segments transcrits sur l'audio.

        :param audio_path: chemin vers le fichier audio local (WAV mono 16kHz)
        :param segments: segments bruts issus de TranscriptionService
        :param language: code langue ISO détecté/fourni (ex: 'fr')
        :return: liste plate de TranscriptWord avec start/end précis
        """
        try:
            import whisperx
        except ImportError as exc:
            raise WhisperXUnavailableError(
                "Le paquet 'whisperx' n'est pas installé. "
                "Installez-le avec: pip install whisperx torch torchaudio"
            ) from exc

        device = self._detect_best_device()

        self._ensure_align_model_loaded(whisperx, language, device)

        whisperx_segments = [
            {"text": s.text, "start": s.start, "end": s.end} for s in segments
        ]

        audio = whisperx.load_audio(audio_path)

        aligned_result = whisperx.align(
            whisperx_segments,
            self._align_model,
            self._align_metadata,
            audio,
            device,
            return_char_alignments=False,
        )

        words: list[TranscriptWord] = []
        for seg in aligned_result.get("segments", []):
            for w in seg.get("words", []):
                # WhisperX peut omettre start/end pour certains mots peu fiables
                # (ex: ponctuation isolée) : on les ignore proprement plutôt que
                # de planter, conformément à un traitement robuste en production.
                if "start" not in w or "end" not in w:
                    continue
                words.append(
                    TranscriptWord(
                        text=w.get("word", "").strip(),
                        start=float(w["start"]),
                        end=float(w["end"]),
                        confidence=float(w.get("score", 1.0)),
                    )
                )

        return words

    def _ensure_align_model_loaded(self, whisperx_module, language: str, device: str) -> None:
        if self._align_model is not None and self._loaded_language == language:
            return

        try:
            model, metadata = whisperx_module.load_align_model(
                language_code=language,
                device=device,
                model_dir=str(self._settings.models_dir / "whisperx"),
            )
        except Exception as exc:  # noqa: BLE001
            raise WhisperXUnavailableError(
                f"Impossible de charger le modèle d'alignement pour la langue '{language}': {exc}"
            ) from exc

        self._align_model = model
        self._align_metadata = metadata
        self._loaded_language = language

    @staticmethod
    def _detect_best_device() -> str:
        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            return "cpu"
