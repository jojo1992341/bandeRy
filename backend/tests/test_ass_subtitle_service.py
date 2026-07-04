"""
tests/test_ass_subtitle_service.py

Tests unitaires du service de génération de sous-titres ASS.
"""

from __future__ import annotations

from app.domain.models import TranscriptWord, RythmoSegment
from app.services.ass_subtitle_service import AssSubtitleService, AssStyleConfig


def _segment(words):
    seg = RythmoSegment(words=words)
    seg.recompute_bounds()
    return seg


def test_build_contains_header_and_style():
    service = AssSubtitleService()
    content = service.build([], AssStyleConfig())

    assert "[Script Info]" in content
    assert "[V4+ Styles]" in content
    assert "[Events]" in content
    assert "Style: Rythmo" in content


def test_build_contains_dialogue_line_with_text():
    service = AssSubtitleService()
    seg = _segment([TranscriptWord(text="Bonjour", start=0.0, end=0.5)])

    content = service.build([seg], AssStyleConfig())

    assert "Dialogue: 0,0:00:00.00,0:00:00.50,Rythmo,,0,0,0,,Bonjour" in content


def test_timestamp_formatting_handles_minutes_and_hours():
    service = AssSubtitleService()
    assert service._format_timestamp(65.5) == "0:01:05.50"
    assert service._format_timestamp(3661.25) == "1:01:01.25"
    assert service._format_timestamp(0.0) == "0:00:00.00"


def test_escapes_curly_braces_in_text():
    service = AssSubtitleService()
    seg = _segment([TranscriptWord(text="{test}", start=0.0, end=0.5)])

    content = service.build([seg], AssStyleConfig())

    assert "{test}" not in content
    assert "(test)" in content


def test_events_are_sorted_by_start_time():
    service = AssSubtitleService()
    seg_late = _segment([TranscriptWord(text="second", start=5.0, end=5.5)])
    seg_early = _segment([TranscriptWord(text="first", start=0.0, end=0.5)])

    content = service.build([seg_late, seg_early], AssStyleConfig())

    first_pos = content.index("first")
    second_pos = content.index("second")
    assert first_pos < second_pos
