"""
services/ass_subtitle_service.py

Génère un fichier de sous-titres au format ASS (Advanced SubStation Alpha)
à partir des segments de la bande rythmo. FFmpeg sait nativement "graver"
(burn-in) ce format dans une vidéo via le filtre `ass`, avec un contrôle
fin du style (police, taille, couleur, position) — c'est la technique
standard utilisée par les logiciels professionnels pour incruster du
texte synchronisé au pixel près, bien plus fiable que `drawtext` pour de
grands volumes de texte défilant.

Aucune dépendance externe : format texte simple, généré manuellement.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.domain.models import RythmoSegment


@dataclass(slots=True)
class AssStyleConfig:
    """Paramètres visuels de la bande rythmo incrustée."""

    font_name: str = "Arial"
    font_size: int = 42
    primary_color_bgr_hex: str = "&H00FFFFFF"  # blanc (format ASS: AABBGGRR)
    outline_color_bgr_hex: str = "&H00000000"  # contour noir
    back_color_bgr_hex: str = "&H80000000"  # fond semi-transparent
    outline_width: float = 2.0
    shadow: float = 0.0
    alignment: int = 2  # 2 = centré en bas (numpad ASS convention)
    margin_vertical: int = 40
    video_width: int = 1920
    video_height: int = 1080


class AssSubtitleService:
    """Génère un fichier .ass à partir des segments d'un projet."""

    def build(self, segments: list[RythmoSegment], style: AssStyleConfig) -> str:
        """Retourne le contenu texte complet du fichier .ass."""
        header = self._build_header(style)
        events = "\n".join(self._build_event(seg, style) for seg in sorted(segments, key=lambda s: s.start))
        return f"{header}\n{events}\n"

    def write_to_file(self, segments: list[RythmoSegment], style: AssStyleConfig, output_path: Path) -> Path:
        content = self.build(segments, style)
        output_path.write_text(content, encoding="utf-8")
        return output_path

    def _build_header(self, style: AssStyleConfig) -> str:
        return (
            "[Script Info]\n"
            "Title: Rythmo Studio Export\n"
            "ScriptType: v4.00+\n"
            f"PlayResX: {style.video_width}\n"
            f"PlayResY: {style.video_height}\n"
            "WrapStyle: 2\n"
            "ScaledBorderAndShadow: yes\n"
            "\n"
            "[V4+ Styles]\n"
            "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
            "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
            "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
            "Alignment, MarginL, MarginR, MarginV, Encoding\n"
            f"Style: Rythmo,{style.font_name},{style.font_size},"
            f"{style.primary_color_bgr_hex},&H000000FF,{style.outline_color_bgr_hex},"
            f"{style.back_color_bgr_hex},0,0,0,0,100,100,0,0,1,"
            f"{style.outline_width},{style.shadow},{style.alignment},20,20,"
            f"{style.margin_vertical},1\n"
            "\n"
            "[Events]\n"
            "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        ).rstrip("\n") + "\n"

    def _build_event(self, segment: RythmoSegment, style: AssStyleConfig) -> str:
        start = self._format_timestamp(segment.start)
        end = self._format_timestamp(segment.end)
        text = self._assemble_text(segment)
        return f"Dialogue: 0,{start},{end},Rythmo,,0,0,0,,{text}"

    @staticmethod
    def _assemble_text(segment: RythmoSegment) -> str:
        ordered = sorted(segment.words, key=lambda w: w.start)
        # Échappe les caractères spéciaux du format ASS (accolades réservées).
        text = " ".join(w.text for w in ordered).strip()
        return text.replace("{", "(").replace("}", ")")

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        """Convertit des secondes en timestamp ASS: H:MM:SS.CC (centièmes)."""
        if seconds < 0:
            seconds = 0.0
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        secs = int(seconds % 60)
        centiseconds = int(round((seconds - int(seconds)) * 100))
        if centiseconds == 100:
            centiseconds = 0
            secs += 1
        return f"{hours}:{minutes:02d}:{secs:02d}.{centiseconds:02d}"
