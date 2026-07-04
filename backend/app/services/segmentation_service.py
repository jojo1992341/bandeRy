"""
services/segmentation_service.py

Regroupe une liste plate de mots alignés (TranscriptWord) en segments de
bande rythmo (RythmoSegment) exploitables par l'éditeur.

Règles de segmentation (V1, heuristique simple et déterministe) :
- Un nouveau segment démarre si le silence entre deux mots dépasse
  `max_silence_gap` secondes (respiration/pause naturelle).
- Un segment ne dépasse jamais `max_words_per_segment` mots, pour rester
  lisible à l'écran (bande rythmo = lecture rapide en studio).
- Un segment ne dépasse jamais `max_segment_duration` secondes.

Ces heuristiques constituent la V1 ; l'étape IA locale (llama.cpp) pourra
ensuite proposer une segmentation sémantique plus fine (coupures aux
frontières de phrases/propositions plutôt que purement temporelles).
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import TranscriptWord, RythmoSegment


@dataclass(slots=True)
class SegmentationConfig:
    max_silence_gap: float = 0.6
    max_words_per_segment: int = 12
    max_segment_duration: float = 6.0


class SegmentationService:
    """Construit des RythmoSegment à partir d'une liste plate de mots alignés."""

    def __init__(self, config: SegmentationConfig | None = None) -> None:
        self._config = config or SegmentationConfig()

    def segment(self, words: list[TranscriptWord]) -> list[RythmoSegment]:
        if not words:
            return []

        ordered_words = sorted(words, key=lambda w: w.start)

        segments: list[RythmoSegment] = []
        current_words: list[TranscriptWord] = [ordered_words[0]]

        for previous, current in zip(ordered_words, ordered_words[1:]):
            gap = current.start - previous.end
            duration_if_added = current.end - current_words[0].start

            should_break = (
                gap > self._config.max_silence_gap
                or len(current_words) >= self._config.max_words_per_segment
                or duration_if_added > self._config.max_segment_duration
            )

            if should_break:
                segments.append(self._build_segment(current_words, len(segments)))
                current_words = [current]
            else:
                current_words.append(current)

        if current_words:
            segments.append(self._build_segment(current_words, len(segments)))

        return segments

    @staticmethod
    def _build_segment(words: list[TranscriptWord], index: int) -> RythmoSegment:
        segment = RythmoSegment(words=list(words), line_index=0)
        segment.recompute_bounds()
        return segment
