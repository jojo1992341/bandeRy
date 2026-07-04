"""
services/rythmo_band_service.py

Transforme les RythmoSegment (données d'édition, mot par mot) en une
représentation "cues" prête pour le rendu visuel côté frontend :
texte assemblé, timing, ligne verticale.

Cette séparation permet à l'éditeur (édition fine mot-à-mot) et au moteur
de rendu (affichage temps réel synchronisé) de consommer chacun le format
qui leur convient, sans dupliquer la logique de recalcul de timing.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.models import RythmoSegment


@dataclass(slots=True)
class RythmoCue:
    segment_id: str
    text: str
    start: float
    end: float
    line_index: int
    word_count: int


class RythmoBandService:
    """Construit la représentation de bande rythmo prête à l'affichage."""

    def build_cues(self, segments: list[RythmoSegment]) -> list[RythmoCue]:
        ordered = sorted(segments, key=lambda s: s.start)
        cues: list[RythmoCue] = []

        for segment in ordered:
            text = self._assemble_text(segment)
            cues.append(
                RythmoCue(
                    segment_id=segment.id,
                    text=text,
                    start=segment.start,
                    end=segment.end,
                    line_index=segment.line_index,
                    word_count=len(segment.words),
                )
            )

        return cues

    @staticmethod
    def _assemble_text(segment: RythmoSegment) -> str:
        ordered_words = sorted(segment.words, key=lambda w: w.start)
        return " ".join(w.text for w in ordered_words).strip()
