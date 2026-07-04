"""
services/transcription_service.py

Transcription vocale 100% locale via Faster-Whisper (CTranslate2).
Aucun appel réseau : le modèle est téléchargé une seule fois puis mis en
cache localement par la bibliothèque (~/.cache/huggingface par défaut,
redirigeable via la variable d'environnement HF_HOME si l'on veut un
cache strictement dans le dossier data/models de l'application).

Sortie : une liste de segments bruts (texte + timestamps approximatifs),
qui seront ensuite affinés au niveau du mot par le ForcedAlignmentService
(WhisperX) dans l'étape suivante du pipeline.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.core.config import get_settings


class TranscriptionError(Exception):
    pass


class WhisperModelUnavailableError(TranscriptionError):
    """Levée si faster-whisper n'est pas installé ou si le modèle est inaccessible."""


@dataclass(slots=True)
class RawTranscriptSegment:
    """Segment brut retourné par Whisper, avant alignement mot-à-mot précis."""

    text: str
    start: float
    end: float
    avg_logprob: float = 0.0


class TranscriptionService:
    """Encapsule Faster-Whisper pour la transcription locale de l'audio."""

    def __init__(self) -> None:
        self._settings = get_settings()
        self._model = None  # chargement paresseux (lazy) au premier appel

    def _load_model(self):
        if self._model is not None:
            return self._model

        try:
            from faster_whisper import WhisperModel
        except ImportError as exc:
            raise WhisperModelUnavailableError(
                "Le paquet 'faster-whisper' n'est pas installé. "
                "Installez-le avec: pip install faster-whisper"
            ) from exc

        device = self._settings.whisper_device
        if device == "auto":
            device = self._detect_best_device()

        try:
            self._model = WhisperModel(
                self._settings.whisper_model_size,
                device=device,
                compute_type=self._settings.whisper_compute_type,
                download_root=str(self._settings.models_dir / "whisper"),
            )
        except Exception as exc:  # noqa: BLE001 — on veut envelopper toute erreur de chargement
            raise WhisperModelUnavailableError(
                f"Impossible de charger le modèle Whisper "
                f"'{self._settings.whisper_model_size}': {exc}"
            ) from exc

        return self._model

    @staticmethod
    def _detect_best_device() -> str:
        """Détecte si un GPU CUDA local est disponible, sinon retombe sur le CPU."""
        try:
            import torch

            return "cuda" if torch.cuda.is_available() else "cpu"
        except ImportError:
            return "cpu"

    def transcribe(self, audio_path: str, language: str | None = None) -> list[RawTranscriptSegment]:
        """
        Transcrit un fichier audio local.

        :param audio_path: chemin vers le fichier WAV mono 16kHz
        :param language: code langue ISO (ex: 'fr'). None = détection automatique.
        :return: liste de segments bruts avec texte et timings approximatifs
        """
        model = self._load_model()

        segments_iter, info = model.transcribe(
            audio_path,
            language=language,
            beam_size=5,
            word_timestamps=True,  # utile même en amont de WhisperX, pour comparaison/fallback
            vad_filter=True,  # filtre les silences via détection d'activité vocale locale
        )

        results: list[RawTranscriptSegment] = []
        for seg in segments_iter:
            results.append(
                RawTranscriptSegment(
                    text=seg.text.strip(),
                    start=float(seg.start),
                    end=float(seg.end),
                    avg_logprob=float(getattr(seg, "avg_logprob", 0.0)),
                )
            )

        return results
