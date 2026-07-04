"""
Plugin d'exemple : Normalisation typographique française.

Ajoute une espace insécable avant les ponctuations doubles (! ? : ;),
règle typographique française standard en doublage/sous-titrage.
Ce fichier sert d'exemple pour quiconque souhaite écrire son propre
plugin : copiez ce fichier dans data/plugins/ et adaptez-le.
"""

from app.plugins.base import RythmoPlugin, PluginMetadata
from app.domain.models import Project, RythmoSegment

DOUBLE_PUNCTUATION = {"!", "?", ":", ";"}


class FrenchTypographyPlugin(RythmoPlugin):
    metadata = PluginMetadata(
        name="french_typography",
        version="1.0.0",
        author="Rythmo Studio",
        description="Normalise les espaces avant la ponctuation double (règle typographique française).",
    )

    def on_segments_generated(self, project: Project, segments: list[RythmoSegment]) -> list[RythmoSegment]:
        for segment in segments:
            for word in segment.words:
                stripped = word.text.rstrip()
                if stripped and stripped[-1] in DOUBLE_PUNCTUATION:
                    # Espace insécable Unicode (U+00A0) avant la ponctuation.
                    word.text = stripped[:-1] + "\u00a0" + stripped[-1]
        return segments
