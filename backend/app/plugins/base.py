"""
plugins/base.py

Interface stable que tout plugin Rythmo Studio doit implémenter.
Un plugin est un module Python placé dans le dossier `plugins/` de
l'utilisateur (data/plugins/), chargé dynamiquement au démarrage.

Points d'extension exposés (hooks) :
- on_segments_generated : appelé juste après la segmentation automatique
  (permet par exemple un plugin de correction orthographique tierce, ou
  un export vers un format propriétaire de studio).
- on_before_export : appelé juste avant l'export vidéo (permet de
  modifier le style ASS, ou d'injecter un filigrane).
- on_word_edited : appelé après chaque édition manuelle d'un mot.

Chaque hook est optionnel : un plugin n'implémente que ce dont il a
besoin, les autres méthodes gardent leur comportement par défaut (no-op).
"""

from __future__ import annotations

from abc import ABC
from dataclasses import dataclass

from app.domain.models import Project, RythmoSegment, TranscriptWord


@dataclass(slots=True)
class PluginMetadata:
    name: str
    version: str
    author: str = "Inconnu"
    description: str = ""


class RythmoPlugin(ABC):
    """Classe de base à hériter pour créer un plugin Rythmo Studio."""

    metadata: PluginMetadata

    def on_segments_generated(self, project: Project, segments: list[RythmoSegment]) -> list[RythmoSegment]:
        """Appelé après la segmentation automatique. Doit retourner la liste
        de segments (modifiée ou non)."""
        return segments

    def on_before_export(self, project: Project) -> None:
        """Appelé juste avant le lancement de l'export vidéo."""
        return None

    def on_word_edited(self, project: Project, word: TranscriptWord) -> TranscriptWord:
        """Appelé après chaque édition manuelle d'un mot. Doit retourner
        le mot (modifié ou non)."""
        return word
