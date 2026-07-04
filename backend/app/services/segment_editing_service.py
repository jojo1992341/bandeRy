"""
services/segment_editing_service.py

Logique métier de l'édition manuelle de la bande rythmo :
- modification du texte/timing d'un mot
- déplacement d'un segment entier (drag & drop dans l'éditeur)
- fusion / division de segments
- recalcul systématique et automatique des bornes (start/end) après
  toute modification, pour garantir la cohérence de la timeline.

Toutes les opérations sont pures (aucun accès disque/DB ici) : ce service
manipule uniquement les entités de domaine en mémoire. La persistance est
gérée séparément par ProjectRepository, dans la couche API.
"""

from __future__ import annotations

from app.domain.models import RythmoSegment, TranscriptWord


class SegmentEditingError(Exception):
    pass


class SegmentNotFoundError(SegmentEditingError):
    pass


class SegmentEditingService:
    """Applique des opérations d'édition sur une liste de RythmoSegment."""

    # ------------------------------------------------------------------ #
    # Édition du texte / timing d'un mot
    # ------------------------------------------------------------------ #

    def update_words(
        self,
        segment: RythmoSegment,
        new_words: list[TranscriptWord],
    ) -> RythmoSegment:
        """
        Remplace la liste des mots d'un segment (édition texte et/ou timing
        manuel dans l'éditeur), puis recalcule automatiquement les bornes
        du segment.
        """
        if segment.locked:
            raise SegmentEditingError(f"Le segment {segment.id} est verrouillé et ne peut pas être modifié.")

        for w in new_words:
            w.is_edited_manually = True

        segment.words = new_words
        segment.recompute_bounds()
        return segment

    # ------------------------------------------------------------------ #
    # Déplacement d'un segment entier (drag & drop sur la timeline)
    # ------------------------------------------------------------------ #

    def shift_segment(self, segment: RythmoSegment, delta_seconds: float) -> RythmoSegment:
        """
        Décale un segment entier (et tous ses mots) de `delta_seconds`,
        en conservant les durées relatives de chaque mot.
        """
        if segment.locked:
            raise SegmentEditingError(f"Le segment {segment.id} est verrouillé et ne peut pas être déplacé.")

        for word in segment.words:
            word.start = max(0.0, word.start + delta_seconds)
            word.end = max(word.start, word.end + delta_seconds)
            word.is_edited_manually = True

        segment.recompute_bounds()
        return segment

    # ------------------------------------------------------------------ #
    # Fusion de deux segments adjacents
    # ------------------------------------------------------------------ #

    def merge_segments(self, first: RythmoSegment, second: RythmoSegment) -> RythmoSegment:
        """Fusionne deux segments en un seul, trié par timing de mot."""
        if first.locked or second.locked:
            raise SegmentEditingError("Impossible de fusionner un segment verrouillé.")

        merged_words = sorted(first.words + second.words, key=lambda w: w.start)
        merged = RythmoSegment(
            words=merged_words,
            line_index=first.line_index,
            locked=False,
        )
        merged.recompute_bounds()
        return merged

    # ------------------------------------------------------------------ #
    # Division d'un segment en deux, au niveau d'un mot donné
    # ------------------------------------------------------------------ #

    def split_segment(self, segment: RythmoSegment, split_word_id: str) -> tuple[RythmoSegment, RythmoSegment]:
        """
        Divise un segment en deux au niveau du mot `split_word_id`
        (ce mot devient le premier mot du second segment).
        """
        if segment.locked:
            raise SegmentEditingError(f"Le segment {segment.id} est verrouillé et ne peut pas être divisé.")

        ordered = sorted(segment.words, key=lambda w: w.start)
        split_index = next((i for i, w in enumerate(ordered) if w.id == split_word_id), None)

        if split_index is None:
            raise SegmentEditingError(f"Mot introuvable dans le segment: {split_word_id}")
        if split_index == 0:
            raise SegmentEditingError("Impossible de diviser au premier mot du segment.")

        first_words = ordered[:split_index]
        second_words = ordered[split_index:]

        first_segment = RythmoSegment(words=first_words, line_index=segment.line_index)
        second_segment = RythmoSegment(words=second_words, line_index=segment.line_index)
        first_segment.recompute_bounds()
        second_segment.recompute_bounds()

        return first_segment, second_segment

    # ------------------------------------------------------------------ #
    # Recherche / remplacement de texte
    # ------------------------------------------------------------------ #

    def find_and_replace(
        self,
        segments: list[RythmoSegment],
        search: str,
        replace: str,
        case_sensitive: bool = False,
    ) -> int:
        """
        Remplace toutes les occurrences de `search` par `replace` dans le
        texte des mots. Retourne le nombre de mots modifiés.
        Ne modifie jamais les timings : seul le texte change.
        """
        count = 0
        needle = search if case_sensitive else search.lower()

        for segment in segments:
            if segment.locked:
                continue
            for word in segment.words:
                haystack = word.text if case_sensitive else word.text.lower()
                if needle in haystack:
                    if case_sensitive:
                        word.text = word.text.replace(search, replace)
                    else:
                        # Remplacement insensible à la casse en préservant
                        # le reste du texte tel quel.
                        idx = haystack.find(needle)
                        word.text = word.text[:idx] + replace + word.text[idx + len(needle):]
                    word.is_edited_manually = True
                    count += 1

        return count
